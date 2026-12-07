"""Tests for the Whisper wrapper, using a stub mlx_audio."""

import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

from tts.transcribe import transcribe


def test_transcribe(monkeypatch):
    """The expected model and language are used and the text is stripped."""
    calls = []

    class Model:
        """Stub Whisper model."""

        def generate(self, path, language):
            """Record the call and return a padded transcript."""
            calls.append((path, language))
            return SimpleNamespace(text=" hola ")

    def load_model(model_id):
        """Record the model id."""
        calls.append(model_id)
        return Model()

    utils = ModuleType("mlx_audio.stt.utils")
    utils.load_model = load_model
    monkeypatch.setitem(sys.modules, "mlx_audio", ModuleType("mlx_audio"))
    monkeypatch.setitem(sys.modules, "mlx_audio.stt", ModuleType("mlx_audio.stt"))
    monkeypatch.setitem(sys.modules, "mlx_audio.stt.utils", utils)
    assert transcribe(Path("x.wav")) == "hola"
    assert calls == ["mlx-community/whisper-large-v3-turbo-asr-fp16", ("x.wav", "es")]


def test_imports_are_lazy():
    """Importing the server does not import mlx or parselmouth."""
    code = (
        "import sys, tts.web.server, tts.transcribe, tts.synth, tts.speakers;"
        "sys.exit(any(m.startswith(('mlx', 'parselmouth')) for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
