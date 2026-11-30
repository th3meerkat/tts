"""Speech-to-text through Whisper on MLX."""

from pathlib import Path

WHISPER_MODEL = "mlx-community/whisper-large-v3-turbo-asr-fp16"
LANGUAGE = "es"


def transcribe(path: Path) -> str:
    """Return the Spanish transcript of an audio file."""
    from mlx_audio.stt.utils import load_model  # heavy, so imported lazily

    model = load_model(WHISPER_MODEL)
    return model.generate(str(path), language=LANGUAGE).text.strip()
