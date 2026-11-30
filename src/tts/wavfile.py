"""Rules shared by every module that writes WAV files."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from tts.errors import TtsError

MIN_PEAK = 0.001  # below this, float audio counts as silent


def is_wav(path: Path) -> bool:
    """Tell whether a path has the .wav extension."""
    return path.suffix.lower() == ".wav"


def validate_output(path: Path) -> None:
    """Reject output paths that are not WAV files."""
    if not is_wav(path):
        raise TtsError(f"output must end in .wav: {path}")
    if path.is_dir():
        raise TtsError(f"output is a directory: {path}")


@contextmanager
def atomic_wav(dest: Path) -> Iterator[Path]:
    """Yield a temp sibling that replaces dest on success, or is deleted."""
    temp = dest.with_name(f".{dest.stem}.{os.getpid()}.tmp.wav")
    try:
        yield temp
        os.replace(temp, dest)
    finally:
        temp.unlink(missing_ok=True)
