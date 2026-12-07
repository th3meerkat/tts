"""Audio use cases: generate, transform, list and serve WAV files."""

from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from tts.errors import TtsError
from tts.pipeline import resolve_speakers, speak, variant_path
from tts.speakers import SPEAKERS, transform
from tts.synth import validate_text
from tts.web.jobs import JobManager
from tts.web.model_manager import ModelManager
from tts.web.models import GenerateRequest, Job, TransformRequest
from tts.web.repositories.audios import AudioRepository
from tts.web.repositories.profiles import ProfileRepository

DEFAULT_SEED = 42
MAX_SEED = 2**64 - 1


def _validate_seed(seed: int | None) -> int:
    """Return the seed to use, rejecting values MLX cannot take."""
    if seed is None:
        return DEFAULT_SEED
    if not 0 <= seed <= MAX_SEED:
        raise TtsError(
            f"seed must be between 0 and {MAX_SEED}",
            "invalid_seed",
            {"seed": seed, "max": MAX_SEED},
        )
    return seed


def _validate_speaker(speaker: str | None) -> str | None:
    """Accept no speaker or a single known one."""
    if speaker is not None and speaker not in SPEAKERS:
        raise TtsError(
            f"unknown speaker: {speaker} (use {', '.join(SPEAKERS)})",
            "unknown_speaker",
            {"speaker": speaker},
        )
    return speaker


class AudioService:
    """Produce and expose the audio files under out/."""

    def __init__(
        self,
        profiles: ProfileRepository,
        audios: AudioRepository,
        jobs: JobManager,
        models: ModelManager,
    ) -> None:
        """Wire the service to its collaborators."""
        self._profiles = profiles
        self._audios = audios
        self._jobs = jobs
        self._models = models

    def list_audios(self) -> list[dict]:
        """Return every WAV under out/, newest first."""
        return [asdict(entry) for entry in self._audios.entries()]

    def file(self, relative: str) -> Path:
        """Return the checked path of a WAV under out/."""
        return self._audios.resolve(relative)

    def start_generate(self, request: GenerateRequest) -> Job:
        """Validate a generation request and start the job."""
        validate_text(request.text)
        speaker = _validate_speaker(request.speaker)
        seed = _validate_seed(request.seed)
        profile = self._profiles.load(request.profile)

        def work() -> dict:
            """Synthesize, transform if asked, and write the sidecar."""
            dest = self._audios.new_output(profile.name, speaker)
            with self._models.synthesizer() as synthesizer:
                duration = speak(
                    synthesizer, profile, request.text, seed, speaker, dest
                )
            metadata = {
                "profile": profile.name,
                "text": request.text,
                "seed": seed,
                "speaker": speaker,
                "created_at": datetime.now(UTC).isoformat(),
                "duration": duration,
            }
            self._audios.write_sidecar(dest, metadata)
            return asdict(self._audios.entry(dest))

        return self._jobs.start("generate", work, profile=profile.name)

    def start_transform(self, request: TransformRequest) -> Job:
        """Validate a transform request and start the job."""
        speakers = resolve_speakers(request.speaker)
        source = self._audios.resolve(request.path)
        self._jobs.ensure_idle()

        def work() -> dict:
            """Write one variant per speaker, replacing existing ones."""
            return {"audios": [self._transform(source, s) for s in speakers]}

        return self._jobs.start("transform", work)

    def _transform(self, source: Path, speaker: str) -> dict:
        """Write one speaker variant and its sidecar; return its entry."""
        dest = variant_path(source, source.parent, speaker)
        duration = transform(source, dest, speaker)
        metadata = self._audios.read_sidecar(source)
        if metadata is None:
            self._audios.remove_sidecar(dest)
        else:
            metadata.update(
                speaker=speaker,
                transformed_from=self._audios.relative(source),
                created_at=datetime.now(UTC).isoformat(),
                duration=duration,
            )
            self._audios.write_sidecar(dest, metadata)
        return asdict(self._audios.entry(dest))
