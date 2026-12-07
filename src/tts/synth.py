"""Speech synthesis through Fish Audio S2-Pro on MLX."""

from pathlib import Path

from tts.errors import TtsError
from tts.profiles import Profile
from tts.files import atomic_path
from tts.wavfile import MIN_PEAK

TTS_MODEL = "mlx-community/fish-audio-s2-pro-8bit"
MAX_TOKENS = 1024  # about 21.5 tokens per second of audio
MAX_TEXT_CHARS = 400


def validate_text(text: str) -> None:
    """Reject blank text and text too long for a single generation."""
    if not text.strip():
        raise TtsError("text is blank", "text_blank")
    if len(text) > MAX_TEXT_CHARS:
        raise TtsError(
            f"text has {len(text)} characters; "
            f"split it into parts of at most {MAX_TEXT_CHARS}",
            "text_too_long",
            {"length": len(text), "max": MAX_TEXT_CHARS},
        )


def _token_budget(text_tokens: int) -> int:
    """Return the generation budget the library grants to a text."""
    return min(MAX_TOKENS, max(32, 12 * text_tokens))


class Synthesizer:
    """A loaded TTS model that speaks with the voice of a profile."""

    def __init__(self) -> None:
        """Load the model; this is slow, so reuse the instance."""
        from mlx_audio.tts.utils import load_model  # heavy, so imported lazily

        self._model = load_model(TTS_MODEL)

    def synthesize(self, profile: Profile, text: str, seed: int, dest: Path) -> float:
        """Write text spoken by the profile to dest; return its duration."""
        import mlx.core as mx
        import numpy as np
        from mlx_audio.audio_io import write
        from mlx_audio.utils import load_audio

        validate_text(text)
        ref_text = profile.read_ref_text()
        dest.parent.mkdir(parents=True, exist_ok=True)

        sample_rate = self._model.sample_rate
        mx.random.seed(seed)
        try:
            ref_audio = load_audio(str(profile.ref_audio), sample_rate=sample_rate)
        except Exception as error:  # decoders raise library-specific errors
            raise TtsError(
                f"could not read {profile.ref_audio}: {error}",
                "synthesis_failed",
                {"reason": "reference_unreadable"},
            ) from error
        results = list(
            self._model.generate(
                text=text,
                ref_audio=ref_audio,
                ref_text=ref_text,
                max_tokens=MAX_TOKENS,
            )
        )
        if any(r.token_count >= _token_budget(r.prompt["tokens"]) for r in results):
            raise TtsError(
                "output was truncated; rephrase the text or change the seed",
                "output_truncated",
            )
        chunks = [np.array(result.audio.astype(mx.float32)) for result in results]
        audio = np.concatenate(chunks) if chunks else np.array([])
        if audio.size == 0:
            raise TtsError(
                "the model produced no audio", "synthesis_failed", {"reason": "empty"}
            )
        if not np.isfinite(audio).all():
            raise TtsError(
                "the model produced invalid samples",
                "synthesis_failed",
                {"reason": "invalid_samples"},
            )
        if np.abs(audio).max() < MIN_PEAK:
            raise TtsError(
                "the model produced silent audio",
                "synthesis_failed",
                {"reason": "silent"},
            )

        with atomic_path(dest) as temp:
            write(str(temp), audio, sample_rate)
        return len(audio) / sample_rate
