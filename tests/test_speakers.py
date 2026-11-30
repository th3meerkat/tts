"""Tests for the speaker transformations, using real parselmouth."""

import math
import os
import struct
import subprocess
import sys
import wave

import numpy as np
import parselmouth
import pytest
from conftest import voiced_samples, write_wav
from parselmouth.praat import call

from tts import speakers
from tts.errors import TtsError
from tts.speakers import SPEAKERS, plan_shift, transform

RATE = 24000


@pytest.fixture
def out(tmp_path):
    """Return a destination whose parent does not exist."""
    return tmp_path / "new" / "salida ñ.wav"


@pytest.fixture
def voice(tmp_path):
    """Return a 110 Hz voice file."""
    return write_wav(tmp_path / "voice.wav", voiced_samples(110))


@pytest.fixture
def patch_result(monkeypatch):
    """Return a function that alters the result of "Change gender"."""

    def _patch(alter):
        """Install the alteration."""

        def fake_call(target, command, *args):
            """Delegate to Praat, altering only the final sound."""
            result = call(target, command, *args)
            return alter(result) if command == "Change gender" else result

        monkeypatch.setattr(parselmouth.praat, "call", fake_call)

    return _patch


def median_pitch(path):
    """Measure the median pitch of a file."""
    pitch = call(parselmouth.Sound(str(path)), "To Pitch", 0, 50, 600)
    return call(pitch, "Get quantile", 0, 0, 0.5, "Hertz")


def semitones(ratio):
    """Convert a frequency ratio to semitones."""
    return 12 * math.log2(ratio)


@pytest.mark.parametrize(
    ("median", "speaker", "expected"),
    [
        (110, "deep", (-3, 0.93)),
        (200, "bright", (3, 1.07)),
        (200, "masculine", (-9, 0.87)),
        (160, "masculine", (semitones(110 / 160), 0.87)),
        (300, "masculine", (-9, 0.87)),
        (110, "masculine", (0, 1)),
        (80, "masculine", (0, 1)),
        (140, "feminine", (semitones(195 / 140), 1.13 ** (semitones(195 / 140) / 6))),
        (80, "feminine", (9, 1.13)),
        (195, "feminine", (0, 1)),
        (300, "feminine", (0, 1)),
        (110 * 2 ** (3 / 12), "masculine", (-3, 0.87**0.5)),
        (195 / 2 ** (3 / 12), "feminine", (3, 1.13**0.5)),
    ],
)
def test_plan_shift(median, speaker, expected):
    """Shifts follow the table: targets, caps and softened small shifts."""
    assert plan_shift(median, speaker) == pytest.approx(expected)


@pytest.mark.parametrize("median", range(60, 401, 5))
def test_direction(median):
    """Masculine never raises and feminine never lowers pitch or formants."""
    shift, formant = plan_shift(median, "masculine")
    assert -9 <= shift <= 0 and 0.87 <= formant <= 1
    shift, formant = plan_shift(median, "feminine")
    assert 0 <= shift <= 9 and 1 <= formant <= 1.13


@pytest.mark.parametrize("speaker", SPEAKERS)
def test_transform_is_deterministic(tmp_path, speaker):
    """Output bytes repeat within a process and in another one."""
    samples = voiced_samples(160)
    samples += np.random.default_rng(0).normal(0, 0.02, samples.size)
    source = write_wav(tmp_path / "v.wav", samples)
    dests = [tmp_path / f"{i}.wav" for i in range(3)]
    transform(source, dests[0], speaker)
    parselmouth.praat.run("random_initializeSafelyAndUnpredictably ()")
    transform(source, dests[1], speaker)
    code = (
        "import sys; from pathlib import Path; from tts.speakers import transform;"
        "transform(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])"
    )
    args = [str(source), str(dests[2]), speaker]
    subprocess.run([sys.executable, "-c", code, *args], check=True, cwd=tmp_path)
    assert len({dest.read_bytes() for dest in dests}) == 1


@pytest.mark.parametrize("rate", [24000, 44100])
@pytest.mark.parametrize("speaker", SPEAKERS)
@pytest.mark.parametrize("pitch", [80, 110, 140, 160, 200, 250])
def test_transform(tmp_path, out, pitch, speaker, rate):
    """Pitch moves as requested; format, length and source are preserved."""
    source = write_wav(tmp_path / "v.wav", voiced_samples(pitch, rate=rate), rate)
    before = source.read_bytes()
    duration = transform(source, out, speaker)
    expected = pitch * 2 ** (plan_shift(pitch, speaker)[0] / 12)
    assert abs(semitones(median_pitch(out) / expected)) < 1
    assert duration == pytest.approx(1.5, abs=0.05)
    with wave.open(str(out)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth()) == (1, 2)
        assert wav.getframerate() == rate
        assert wav.getnframes() / rate == pytest.approx(duration)
    assert source.read_bytes() == before
    assert list(out.parent.iterdir()) == [out]


def test_stereo_becomes_mono(tmp_path, out):
    """Stereo sources are mixed down."""
    mono = voiced_samples(110)
    source = write_wav(tmp_path / "stereo.wav", np.column_stack([mono, mono]))
    transform(source, out, "deep")
    with wave.open(str(out)) as wav:
        assert wav.getnchannels() == 1


def test_loud_result_is_scaled(voice, out, patch_result):
    """A result over full scale is brought down to 0.99."""
    patch_result(lambda s: parselmouth.Sound(s.values * 5, s.sampling_frequency))
    transform(voice, out, "deep")
    assert np.abs(parselmouth.Sound(str(out)).values).max() == pytest.approx(
        0.99, abs=0.001
    )


def test_result_is_resampled(voice, out, patch_result):
    """A result with another sample rate goes back to the source rate."""
    patch_result(lambda s: s.resample(16000))
    transform(voice, out, "deep")
    with wave.open(str(out)) as wav:
        assert wav.getframerate() == RATE
        assert wav.getnframes() / RATE == pytest.approx(1.5, abs=0.05)


@pytest.mark.parametrize(
    ("alter", "message"),
    [
        (lambda s: parselmouth.Sound(s.values * np.nan, RATE), "invalid"),
        (lambda s: parselmouth.Sound(s.values * 0, RATE), "silent"),
        (lambda s: parselmouth.Sound(s.values[:, :-RATE], RATE), "duration"),
    ],
)
def test_bad_result(voice, out, patch_result, alter, message):
    """Unusable results are rejected without creating the parent."""
    patch_result(alter)
    with pytest.raises(TtsError, match=message):
        transform(voice, out, "deep")
    assert not out.parent.exists()


def impulse():
    """Return a signal that is audible but has no pitch."""
    samples = np.zeros(RATE)
    samples[RATE // 2] = 0.5
    return samples


@pytest.mark.parametrize(
    ("samples", "message"),
    [
        (np.zeros(RATE), "silent"),
        (voiced_samples(110) * 0.001, "silent"),
        (impulse(), "voice"),
        (np.zeros(0), "could not|silent"),
        (voiced_samples(110)[:100], "could not|voice"),
    ],
)
def test_bad_audio(tmp_path, out, samples, message):
    """Silent, unvoiced, empty and tiny sources are rejected."""
    source = write_wav(tmp_path / "bad.wav", samples)
    with pytest.raises(TtsError, match=message):
        transform(source, out, "deep")
    assert not out.parent.exists()


def test_non_finite_source(tmp_path, out):
    """A float WAV with NaN samples is rejected."""
    data = np.full(RATE, np.nan, dtype="<f4").tobytes()
    fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, 3, 1, RATE, RATE * 4, 4, 32)
    body = b"WAVE" + fmt + struct.pack("<4sI", b"data", len(data)) + data
    source = tmp_path / "nan.wav"
    source.write_bytes(struct.pack("<4sI", b"RIFF", len(body)) + body)
    with pytest.raises(TtsError):
        transform(source, out, "deep")
    assert not out.parent.exists()


def test_undecodable_source(tmp_path, out):
    """Garbage content is reported."""
    source = tmp_path / "bad.wav"
    source.write_bytes(b"not audio")
    with pytest.raises(TtsError, match="could not"):
        transform(source, out, "deep")
    assert not out.parent.exists()


def test_missing_and_non_wav_source(tmp_path, voice, out):
    """The source must be an existing .wav file."""
    other = voice.with_suffix(".mp3")
    other.write_bytes(voice.read_bytes())
    (tmp_path / "dir.wav").mkdir()
    for source in (tmp_path / "no.wav", tmp_path / "dir.wav", other):
        with pytest.raises(TtsError):
            transform(source, out, "deep")
    assert not out.parent.exists()


def test_bad_destination(tmp_path, voice):
    """The destination must be a .wav path that is not a directory."""
    (tmp_path / "dir.wav").mkdir()
    for dest in (tmp_path / "new" / "x.mp3", tmp_path / "dir.wav"):
        with pytest.raises(TtsError):
            transform(voice, dest, "deep")
    assert not (tmp_path / "new").exists()


@pytest.mark.parametrize("kind", ["same", "dots", "symlink", "hardlink", "source_link"])
def test_source_is_never_the_destination(tmp_path, voice, kind):
    """Every alias of the source is rejected as destination."""
    source, alias = voice, tmp_path / "alias.wav"
    if kind == "same":
        alias = voice
    elif kind == "dots":
        (tmp_path / "sub").mkdir()
        alias = tmp_path / "sub" / ".." / "voice.wav"
    elif kind == "symlink":
        alias.symlink_to(voice)
    elif kind == "hardlink":
        os.link(voice, alias)
    else:
        alias.symlink_to(voice)
        source, alias = alias, voice
    before = voice.read_bytes()
    with pytest.raises(TtsError, match="same file"):
        transform(source, alias, "deep")
    assert voice.read_bytes() == before


@pytest.mark.parametrize("speaker", ["robot", "opposite"])
def test_unknown_speaker(voice, out, speaker):
    """Unknown speakers are rejected."""
    with pytest.raises(TtsError, match="speaker"):
        transform(voice, out, speaker)
    assert not out.parent.exists()


def test_failed_replace_keeps_previous_output(voice, out, monkeypatch):
    """A failed write leaves the previous output and no temp file."""
    out.parent.mkdir()
    out.write_bytes(b"old")

    def fail(*args):
        """Simulate a full disk."""
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError, match="disk full"):
        transform(voice, out, "deep")
    assert out.read_bytes() == b"old"
    assert list(out.parent.iterdir()) == [out]


def test_overwrites_previous_output(voice, out):
    """An unrelated existing destination is replaced."""
    out.parent.mkdir()
    out.write_bytes(b"old")
    transform(voice, out, "deep")
    assert out.read_bytes()[:4] == b"RIFF"


def test_speakers():
    """The public list of speakers is stable."""
    assert list(speakers.SPEAKERS) == ["deep", "bright", "masculine", "feminine"]
    for description in speakers.SPEAKERS.values():
        assert description and "\n" not in description


def test_praat_error_is_one_line(tmp_path):
    """A multi-line Praat message is reported on a single line."""
    source = tmp_path / "corrupt.wav"
    source.write_bytes(b"not audio")
    with pytest.raises(TtsError, match="could not transform") as caught:
        transform(source, tmp_path / "out.wav", "deep")
    assert "\n" not in str(caught.value)
    assert not (tmp_path / "out.wav").exists()
