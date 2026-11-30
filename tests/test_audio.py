"""Tests for timestamp parsing and segment extraction."""

import subprocess
import wave

import pytest

from tts.audio import extract_segment, get_duration, parse_timestamp
from tts.errors import TtsError


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("42", 42.0),
        ("42.5", 42.5),
        ("00:42", 42.0),
        ("90:00", 5400.0),
        ("1:02:03", 3723.0),
        ("1:02:03.5", 3723.5),
    ],
)
def test_parse_timestamp(text, expected):
    """Every supported format is converted to seconds."""
    assert parse_timestamp(text) == expected


@pytest.mark.parametrize(
    "text", ["", "abc", "-5", "1:60", "1:60:00", "1:2:3:4", ":5", "5:", "1e3", "nan"]
)
def test_parse_timestamp_invalid(text):
    """Malformed timestamps are rejected."""
    with pytest.raises(TtsError):
        parse_timestamp(text)


@pytest.mark.parametrize("name", ["input.wav", "input.mp3", "INPUT.MP3"])
def test_extract_segment(make_audio, tmp_path, name):
    """The segment has the requested length and the target format."""
    dest = tmp_path / "out.wav"
    duration = extract_segment(make_audio(name), dest, 1.5, 4.25)
    assert duration == pytest.approx(2.75, abs=0.1)
    with wave.open(str(dest)) as wav:
        assert wav.getnchannels() == 1
        assert wav.getframerate() == 44100
        assert wav.getsampwidth() == 2
        assert wav.getnframes() / 44100 == pytest.approx(2.75, abs=0.1)


@pytest.mark.parametrize("name", ["input.wav", "input.mp3"])
def test_extract_segment_seeks_to_start(tmp_path, name):
    """The audio content, not just its length, starts at the requested time."""
    source, dest = tmp_path / name, tmp_path / "out.wav"
    # Silent for the first 3 seconds, then a tone.
    expr = "aevalsrc='if(lt(t,3),0,0.5*sin(2764*t))':s=44100:d=6"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", expr, str(source)], check=True
    )
    extract_segment(source, dest, 2.0, 5.0)
    with wave.open(str(dest)) as wav:
        samples = memoryview(wav.readframes(wav.getnframes())).cast("h")
    onset = next(i for i, value in enumerate(samples) if abs(value) > 3000) / 44100
    assert onset == pytest.approx(1.0, abs=0.1)


def test_extract_segment_defaults_to_whole_file(make_audio, tmp_path):
    """Omitted bounds cover the whole file."""
    duration = extract_segment(make_audio(), tmp_path / "out.wav", None, None)
    assert duration == pytest.approx(8, abs=0.1)


def test_end_within_tolerance(make_audio, tmp_path):
    """An end barely past the file duration is accepted."""
    source = make_audio()
    end = get_duration(source) + 0.04
    assert extract_segment(source, tmp_path / "out.wav", 6, end) == pytest.approx(
        2, abs=0.1
    )


@pytest.mark.parametrize(
    ("start", "end"), [(-1, 2), (3, 3), (4, 3), (0, 8.2), (9, None), (1, 1.99)]
)
def test_invalid_ranges(make_audio, tmp_path, start, end):
    """Invalid ranges are rejected before writing anything."""
    dest = tmp_path / "out.wav"
    with pytest.raises(TtsError):
        extract_segment(make_audio(), dest, start, end)
    assert not dest.exists()


def test_missing_file(tmp_path):
    """A missing source is reported."""
    with pytest.raises(TtsError, match="not found"):
        extract_segment(tmp_path / "no.wav", tmp_path / "out.wav", None, None)


def test_unsupported_extension(tmp_path):
    """Only wav and mp3 are accepted."""
    source = tmp_path / "a.ogg"
    source.touch()
    with pytest.raises(TtsError, match="unsupported"):
        extract_segment(source, tmp_path / "out.wav", None, None)


@pytest.mark.parametrize("content", [b"", b"this is not audio"])
def test_undecodable(tmp_path, content):
    """Garbage content is reported."""
    source = tmp_path / "bad.wav"
    source.write_bytes(content)
    with pytest.raises(TtsError, match="could not decode"):
        extract_segment(source, tmp_path / "out.wav", None, None)


@pytest.mark.parametrize("missing", ["ffmpeg", "ffprobe"])
def test_missing_binary(make_audio, tmp_path, monkeypatch, missing):
    """A missing external binary is reported by name."""
    source = make_audio()
    real_run = subprocess.run

    def fake_run(command, **kwargs):
        """Simulate the missing binary only."""
        if command[0] == missing:
            raise FileNotFoundError(missing)
        return real_run(command, **kwargs)

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(TtsError, match=missing):
        extract_segment(source, tmp_path / "out.wav", None, None)


@pytest.mark.parametrize(("start", "end"), [(1, 2), (3.3, 4.3)])
def test_minimum_segment_is_accepted(make_audio, tmp_path, start, end):
    """Exactly one second is enough, despite float rounding."""
    duration = extract_segment(make_audio(), tmp_path / "out.wav", start, end)
    assert duration == pytest.approx(1, abs=0.1)


@pytest.mark.parametrize(
    ("amplitude", "silent"), [(0, True), (0.002, True), (0.01, False)]
)
def test_silent_segment(tmp_path, amplitude, silent):
    """A segment without audible samples is rejected."""
    source = tmp_path / "quiet.wav"
    expr = f"aevalsrc='{amplitude}*sin(2764*t)':s=44100:d=3"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", expr, str(source)], check=True
    )
    if silent:
        with pytest.raises(TtsError, match="silent"):
            extract_segment(source, tmp_path / "out.wav", None, None)
    else:
        extract_segment(source, tmp_path / "out.wav", None, None)
