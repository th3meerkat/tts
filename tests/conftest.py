"""Shared fixtures: synthetic audio and a fake transcriber."""

import subprocess
from pathlib import Path

import pytest


class FakeTranscriber:
    """Callable transcriber that records its calls and returns fixed text."""

    def __init__(self, text: str = "  Hola, ¿cómo estás?  ") -> None:
        """Store the text to return."""
        self.text = text
        self.calls: list[Path] = []

    def __call__(self, path: Path) -> str:
        """Record the call and return the configured text."""
        assert Path(path).is_file()
        self.calls.append(Path(path))
        return self.text


@pytest.fixture
def transcriber():
    """Return a fresh fake transcriber."""
    return FakeTranscriber()


@pytest.fixture
def make_audio(tmp_path):
    """Return a factory that renders a stereo 48 kHz sine file."""

    def _make(name: str = "input.wav", seconds: float = 8) -> Path:
        """Render the sine file and return its path."""
        path = tmp_path / name
        source = f"sine=frequency=440:sample_rate=48000:duration={seconds}"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source]
            + ["-ac", "2", str(path)],
            check=True,
        )
        return path

    return _make
