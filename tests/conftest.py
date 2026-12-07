"""Shared fixtures: synthetic audio and a fake transcriber."""

import subprocess
import wave
from pathlib import Path

import numpy as np
import pytest

pytest_plugins = ["web_support"]  # fixtures of the web tests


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


@pytest.fixture(autouse=True)
def isolated_cwd(tmp_path, monkeypatch):
    """Keep default relative paths such as ./out away from the real project."""
    monkeypatch.chdir(tmp_path)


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


def write_wav(path: Path, samples: np.ndarray, rate: int = 24000) -> Path:
    """Write float samples as 16-bit WAV; 2-D input has one column per channel."""
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1 if samples.ndim == 1 else samples.shape[1])
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes((samples * 32767).astype("<i2").tobytes())
    return path


def voiced_samples(pitch: float, seconds: float = 1.5, rate: int = 24000):
    """Return a harmonic-rich voiced signal with slight vibrato."""
    time = np.arange(int(seconds * rate)) / rate
    frequency = pitch * (1 + 0.01 * np.sin(2 * np.pi * 5 * time))
    phase = 2 * np.pi * np.cumsum(frequency) / rate
    harmonics = range(1, int(0.4 * rate / pitch))
    signal = sum(np.cos(k * phase) / k for k in harmonics)
    return 0.5 * signal / np.abs(signal).max()
