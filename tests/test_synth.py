"""Tests for speech synthesis, using stubbed mlx modules."""

import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest

from tts.errors import TtsError
from tts.profiles import Profile
from tts.synth import MAX_TEXT_CHARS, MAX_TOKENS, Synthesizer, validate_text

SAMPLE_RATE = 1000


def chunk(samples, token_count=10, text_tokens=100):
    """Build a fake generation result."""
    return SimpleNamespace(
        audio=np.array(samples),
        token_count=token_count,
        prompt={"tokens": text_tokens},
    )


class FakeMlx:
    """Stub of every mlx function used; records the calls in order."""

    def __init__(self):
        """Configure a successful two-chunk generation."""
        self.sample_rate = SAMPLE_RATE
        self.events = []
        self.results = [chunk([0.5] * 1500), chunk([-0.25] * 500)]
        self.write_error = None

    def load_model(self, model_id):
        """Record the load and act as the model."""
        self.events.append(("load_model", model_id))
        return self

    def seed(self, value):
        """Record the random seed."""
        self.events.append(("seed", value))

    def load_audio(self, path, sample_rate):
        """Record the reference load."""
        self.events.append(("load_audio", path, sample_rate))
        return "REF"

    def generate(self, **kwargs):
        """Record the generation arguments and yield the results."""
        self.events.append(("generate", kwargs))
        yield from self.results

    def write(self, path, audio, sample_rate):
        """Write a marker file, optionally failing halfway."""
        self.events.append(("write", path, audio, sample_rate))
        with open(path, "w") as file:
            file.write("new")
        if self.write_error:
            raise self.write_error

    def named(self, name):
        """Return the recorded events with the given name."""
        return [event for event in self.events if event[0] == name]


@pytest.fixture
def mlx(monkeypatch):
    """Install the stub modules and return the fake."""
    fake = FakeMlx()
    contents = {
        "mlx": {},
        "mlx.core": {
            "float32": np.float32,
            "random": SimpleNamespace(seed=fake.seed),
        },
        "mlx_audio": {},
        "mlx_audio.tts": {},
        "mlx_audio.tts.utils": {"load_model": fake.load_model},
        "mlx_audio.utils": {"load_audio": fake.load_audio},
        "mlx_audio.audio_io": {"write": fake.write},
    }
    for name, attributes in contents.items():
        module = ModuleType(name)
        vars(module).update(attributes)
        monkeypatch.setitem(sys.modules, name, module)
    sys.modules["mlx"].core = sys.modules["mlx.core"]
    return fake


@pytest.fixture
def profile(tmp_path):
    """Return a profile with a transcript."""
    directory = tmp_path / "ar"
    directory.mkdir()
    result = Profile("ar", directory)
    result.ref_text_path.write_text(" ¿Qué tal? \n", encoding="utf-8")
    return result


@pytest.fixture
def out(tmp_path):
    """Return a destination whose parent does not exist."""
    return tmp_path / "deep" / "er" / "out.wav"


def test_synthesize(mlx, profile, out):
    """Every argument reaches the library and the file is published."""
    assert Synthesizer().synthesize(profile, "hola", 7, out) == 2.0
    assert mlx.events[:4] == [
        ("load_model", "mlx-community/fish-audio-s2-pro-8bit"),
        ("seed", 7),
        ("load_audio", str(profile.ref_audio), SAMPLE_RATE),
        (
            "generate",
            {
                "text": "hola",
                "ref_audio": "REF",
                "ref_text": "¿Qué tal?",
                "max_tokens": MAX_TOKENS,
            },
        ),
    ]
    ((_, path, audio, rate),) = mlx.named("write")
    assert path.endswith(".wav") and path != str(out)
    assert audio.dtype == np.float32
    assert audio.tolist() == [0.5] * 1500 + [-0.25] * 500
    assert rate == SAMPLE_RATE
    assert out.read_text() == "new"
    assert list(out.parent.iterdir()) == [out]


def test_ref_text_is_read_every_time(mlx, profile, out):
    """The model loads once and transcript edits take effect between calls."""
    synthesizer = Synthesizer()
    synthesizer.synthesize(profile, "hola", 1, out)
    profile.ref_text_path.write_text("editado", encoding="utf-8")
    synthesizer.synthesize(profile, "hola", 1, out)
    texts = [event[1]["ref_text"] for event in mlx.named("generate")]
    assert texts == ["¿Qué tal?", "editado"]
    assert len(mlx.named("load_model")) == 1


@pytest.mark.parametrize(
    ("results", "message"),
    [
        ([], "no audio"),
        ([chunk([])], "no audio"),
        ([chunk([0.1, float("nan")])], "invalid"),
        ([chunk([0.1, float("inf")])], "invalid"),
        ([chunk([0.0009, -0.0009])], "silent"),
        ([chunk([0.5], MAX_TOKENS)], "truncated"),
        ([chunk([0.5]), chunk([0.5], MAX_TOKENS + 1)], "truncated"),
    ],
)
def test_bad_output(mlx, profile, out, results, message):
    """Unusable output is rejected and no file is left."""
    mlx.results = results
    with pytest.raises(TtsError, match=message):
        Synthesizer().synthesize(profile, "hola", 1, out)
    assert list(out.parent.iterdir()) == []


@pytest.mark.parametrize(
    ("text_tokens", "budget"), [(1, 32), (3, 36), (85, 1020), (86, MAX_TOKENS)]
)
def test_truncation_budget(mlx, profile, out, text_tokens, budget):
    """The budget depends on the text length and reaching it is truncation."""
    synthesizer = Synthesizer()
    mlx.results = [chunk([0.5], budget, text_tokens)]
    with pytest.raises(TtsError, match="truncated"):
        synthesizer.synthesize(profile, "hola", 1, out)
    assert not out.exists()
    mlx.results = [chunk([0.5], budget - 1, text_tokens)]
    synthesizer.synthesize(profile, "hola", 1, out)
    assert out.exists()


def test_negative_peak_is_not_silent(mlx, profile, out):
    """The peak uses absolute values."""
    mlx.results = [chunk([-0.5, 0.0])]
    Synthesizer().synthesize(profile, "hola", 1, out)
    assert out.exists()


def test_failed_write_keeps_previous_output(mlx, profile, out):
    """A failed write leaves the previous file and no temp file."""
    out.parent.mkdir(parents=True)
    out.write_text("old")
    mlx.write_error = OSError("disk full")
    with pytest.raises(OSError, match="disk full"):
        Synthesizer().synthesize(profile, "hola", 1, out)
    assert out.read_text() == "old"
    assert list(out.parent.iterdir()) == [out]


@pytest.mark.parametrize("text", ["", " \n", "x" * (MAX_TEXT_CHARS + 1)])
def test_synthesize_validates_text(mlx, profile, out, text):
    """Invalid text never reaches the model."""
    with pytest.raises(TtsError):
        Synthesizer().synthesize(profile, text, 1, out)
    assert mlx.named("generate") == []


def test_blank_ref_text(mlx, profile, out):
    """A transcript blanked after loading the profile is rejected."""
    profile.ref_text_path.write_text(" ")
    with pytest.raises(TtsError, match="blank"):
        Synthesizer().synthesize(profile, "hola", 1, out)
    assert mlx.named("generate") == []


def test_validate_text():
    """The limit is inclusive and the error suggests splitting."""
    validate_text("x" * MAX_TEXT_CHARS)
    with pytest.raises(TtsError, match="split"):
        validate_text("x" * (MAX_TEXT_CHARS + 1))


def test_unreadable_reference(mlx, profile, out, monkeypatch):
    """A decoder failure becomes a user-facing error and writes nothing."""

    def fail(path, sample_rate):
        raise ValueError("bad header")

    monkeypatch.setattr(sys.modules["mlx_audio.utils"], "load_audio", fail)
    with pytest.raises(TtsError, match="could not read .*bad header"):
        Synthesizer().synthesize(profile, "hola", 1, out)
    assert not out.exists()
    assert mlx.named("generate") == []
