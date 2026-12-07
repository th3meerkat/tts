"""Rules shared by every module that writes WAV files."""

from pathlib import Path

from tts.errors import TtsError

MIN_PEAK = 0.001  # below this, float audio counts as silent


def is_wav(path: Path) -> bool:
    """Tell whether a path has the .wav extension."""
    return path.suffix.lower() == ".wav"


def validate_output(path: Path) -> None:
    """Reject output paths that are not WAV files."""
    if not is_wav(path):
        raise TtsError(f"output must end in .wav: {path}", "invalid_output")
    if path.is_dir():
        raise TtsError(f"output is a directory: {path}", "invalid_output")
