"""Tests for the generation steps shared by the web server."""

import itertools
import tempfile
from pathlib import Path

import pytest
from conftest import voiced_samples, write_wav

from tts.errors import TtsError
from tts.pipeline import ALL_SPEAKERS, numbered, resolve_speakers, speak, variant_path
from tts.profiles import Profile
from tts.speakers import SPEAKERS


class Synthesizer:
    """Fake model that writes a voice (or silence) and records its calls."""

    def __init__(self, amplitude: float = 1.0, error: Exception | None = None):
        """Configure the written audio or a failure."""
        self.amplitude = amplitude
        self.error = error
        self.calls = []

    def synthesize(self, profile, text, seed, dest):
        """Record the call and write the audio."""
        self.calls.append((profile.name, text, seed, Path(dest)))
        if self.error:
            raise self.error
        write_wav(Path(dest), voiced_samples(110) * self.amplitude)
        return 9.9


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    """Redirect temporary files so leftovers can be detected."""
    directory = tmp_path / "scratch"
    directory.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(directory))
    return directory


@pytest.fixture
def profile(tmp_path):
    """Return a profile (its files are not needed by the fake model)."""
    return Profile("ar", tmp_path / "ar")


def test_speak_without_speaker(profile, tmp_path, scratch):
    """Without a speaker the model writes straight to the output."""
    synthesizer, dest = Synthesizer(), tmp_path / "o.wav"
    assert speak(synthesizer, profile, "hola", 7, None, dest) == 9.9
    assert synthesizer.calls == [("ar", "hola", 7, dest)]
    assert dest.is_file()


def test_speak_with_speaker(profile, tmp_path, scratch):
    """With a speaker, a temp synthesis is transformed and removed."""
    synthesizer, dest = Synthesizer(), tmp_path / "out" / "o.wav"
    assert speak(synthesizer, profile, "hola", 7, "deep", dest) == pytest.approx(
        1.5, abs=0.05
    )
    assert synthesizer.calls[0][3].parent != dest.parent
    assert list(dest.parent.iterdir()) == [dest]
    assert list(scratch.iterdir()) == []


@pytest.mark.parametrize(
    ("synthesizer", "error"),
    [
        (Synthesizer(error=TtsError("truncated", "output_truncated")), TtsError),
        (Synthesizer(error=RuntimeError("boom")), RuntimeError),
        (Synthesizer(amplitude=0), TtsError),  # silence: the transform fails
    ],
)
def test_speak_failure_leaves_nothing(profile, tmp_path, scratch, synthesizer, error):
    """A failed synthesis or transform leaves no output and no temp file."""
    dest = tmp_path / "o.wav"
    with pytest.raises(error):
        speak(synthesizer, profile, "hola", 7, "feminine", dest)
    assert not dest.exists()
    assert list(scratch.iterdir()) == []


def test_resolve_speakers():
    """`all` expands to every speaker in order; names pass through."""
    assert resolve_speakers(ALL_SPEAKERS) == list(SPEAKERS)
    assert resolve_speakers("deep") == ["deep"]
    for name in ("opposite", "ALL", ""):
        with pytest.raises(TtsError) as caught:
            resolve_speakers(name)
        assert caught.value.code == "unknown_speaker"
        assert caught.value.params == {"speaker": name}


def test_variant_path(tmp_path):
    """Variants are named after the source stem and the speaker."""
    source = Path("/somewhere/hola.chau.wav")
    assert variant_path(source, tmp_path, "deep") == tmp_path / "hola.chau-deep.wav"


def test_numbered():
    """Candidates are the base, then -2, -3..."""
    assert list(itertools.islice(numbered("x"), 4)) == ["x", "x-2", "x-3", "x-4"]
