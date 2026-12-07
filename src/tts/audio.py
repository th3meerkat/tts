"""Timestamp parsing and audio extraction through ffmpeg."""

import re
import subprocess
import wave
from array import array
from pathlib import Path

from tts.errors import TtsError

SUPPORTED_EXTENSIONS = (".wav", ".mp3")
SAMPLE_RATE = 44100
END_TOLERANCE = 0.05
MIN_SEGMENT_SECONDS = 1.0
MIN_PEAK = 100  # of 32767

_TIMESTAMP = re.compile(r"(?:(?:([0-9]+):)?([0-9]+):)?([0-9]+(?:\.[0-9]+)?)")


def parse_timestamp(text: str) -> float:
    """Convert "SS[.s]", "MM:SS[.s]" or "HH:MM:SS[.s]" to seconds."""
    match = _TIMESTAMP.fullmatch(text)
    if match is None:
        raise TtsError(
            f"invalid timestamp: {text!r} (use SS, MM:SS or HH:MM:SS)",
            "invalid_timestamp",
            {"value": text},
        )
    hours, minutes, seconds = match.groups()
    if (minutes and float(seconds) >= 60) or (hours and int(minutes) >= 60):
        raise TtsError(
            f"invalid timestamp: {text!r} (component over 59)",
            "invalid_timestamp",
            {"value": text},
        )
    return int(hours or 0) * 3600 + int(minutes or 0) * 60 + float(seconds)


def _run_tool(command: list[str], path: Path) -> str:
    """Run ffmpeg or ffprobe on a file and return its stdout."""
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError as error:
        raise TtsError(
            f"{command[0]} not found; install ffmpeg first",
            "ffmpeg_missing",
            {"tool": command[0]},
        ) from error
    if result.returncode != 0:
        raise TtsError(
            f"could not decode {path}: {result.stderr.strip()}",
            "undecodable_audio",
            {"file": path.name},
        )
    return result.stdout


def get_duration(path: Path) -> float:
    """Return the duration of an audio file in seconds."""
    command = ["ffprobe", "-v", "error", "-show_entries", "format=duration"]
    command += ["-of", "default=noprint_wrappers=1:nokey=1", str(path.absolute())]
    output = _run_tool(command, path)
    try:
        return float(output)
    except ValueError as error:
        raise TtsError(
            f"could not decode {path}: unknown duration",
            "undecodable_audio",
            {"file": path.name},
        ) from error


def _get_peak(path: Path) -> int:
    """Return the peak absolute sample of a 16-bit WAV file."""
    with wave.open(str(path), "rb") as wav:
        samples = array("h", wav.readframes(wav.getnframes()))
    return max(max(samples, default=0), -min(samples, default=0))


def extract_segment(
    source: Path, dest: Path, start: float | None, end: float | None
) -> float:
    """Write source[start:end] to dest as mono 16-bit WAV; return its duration."""
    if not source.is_file():
        raise TtsError(
            f"audio file not found: {source}", "audio_not_found", {"file": source.name}
        )
    if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise TtsError(
            f"unsupported audio extension: {source} (use .wav or .mp3)",
            "unsupported_audio",
            {"extension": source.suffix, "supported": list(SUPPORTED_EXTENSIONS)},
        )
    total = get_duration(source)
    start = 0.0 if start is None else start
    end = total if end is None else end
    params = {"start": start, "end": end, "duration": round(total, 3)}
    if start < 0:
        raise TtsError(
            f"start must not be negative: {start:g}", "segment_out_of_range", params
        )
    if start >= end:
        raise TtsError(
            f"start ({start:g}s) must be before end ({end:g}s)",
            "segment_out_of_range",
            params,
        )
    if end > total + END_TOLERANCE:
        raise TtsError(
            f"end ({end:g}s) is past the audio duration ({total:.2f}s)",
            "segment_out_of_range",
            params,
        )
    if round(end - start, 6) < MIN_SEGMENT_SECONDS:
        raise TtsError(
            f"segment is too short: {end - start:.2f}s "
            f"(minimum {MIN_SEGMENT_SECONDS:g}s)",
            "segment_too_short",
            {"length": round(end - start, 3), "minimum": MIN_SEGMENT_SECONDS},
        )

    command = ["ffmpeg", "-nostdin", "-v", "error", "-y"]
    command += ["-i", str(source.absolute())]
    # Seeking on the output side decodes from the beginning, so it is accurate
    # even for VBR MP3 files without a seek table.
    command += ["-ss", f"{start:.6f}", "-t", f"{end - start:.6f}", "-map", "0:a:0"]
    command += ["-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le"]
    command += ["-f", "wav", str(dest.absolute())]
    _run_tool(command, source)
    if _get_peak(dest) < MIN_PEAK:
        raise TtsError(f"the selected segment of {source} is silent", "segment_silent")
    return get_duration(dest)
