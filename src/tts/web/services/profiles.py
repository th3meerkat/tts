"""Profile use cases: list, create from an upload, edit and delete."""

import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path, PurePath
from typing import BinaryIO

from tts.audio import SUPPORTED_EXTENSIONS, parse_timestamp
from tts.errors import TtsError
from tts.web.jobs import JobManager
from tts.web.model_manager import ModelManager
from tts.web.models import Job, ProfileSummary
from tts.web.repositories.profiles import ProfileRepository

UPLOAD_MAX_BYTES = 200 * 2**20
CHUNK_BYTES = 2**20


def upload_too_large(max_bytes: int) -> TtsError:
    """Build the error for an upload over the limit."""
    max_mb = max_bytes / 2**20
    return TtsError(
        f"the upload exceeds {max_mb:g} MB", "upload_too_large", {"max_mb": max_mb}
    )


def _optional_timestamp(text: str | None) -> float | None:
    """Parse an optional form timestamp; blank means absent."""
    return parse_timestamp(text.strip()) if text and text.strip() else None


def _copy_limited(source: BinaryIO, dest: Path, max_bytes: int) -> None:
    """Copy a stream to a file, failing once it exceeds max_bytes."""
    copied = 0
    with dest.open("wb") as file:
        while chunk := source.read(CHUNK_BYTES):
            copied += len(chunk)
            if copied > max_bytes:
                raise upload_too_large(max_bytes)
            file.write(chunk)


class ProfileService:
    """Manage voice profiles."""

    def __init__(
        self,
        repository: ProfileRepository,
        jobs: JobManager,
        models: ModelManager,
        upload_max_bytes: int = UPLOAD_MAX_BYTES,
    ) -> None:
        """Wire the service to its collaborators."""
        self._repository = repository
        self._jobs = jobs
        self._models = models
        self.upload_max_bytes = upload_max_bytes

    def list_profiles(self) -> list[dict]:
        """Return every profile, sorted by name."""
        return [asdict(summary) for summary in self._repository.summaries()]

    def start_create(
        self,
        name: str,
        filename: str,
        upload: BinaryIO,
        start: str | None,
        end: str | None,
    ) -> Job:
        """Validate a creation request, store the upload and start the job."""
        self._repository.ensure_new(name)
        suffix = PurePath(filename).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise TtsError(
                f"unsupported audio extension: {filename!r} (use .wav or .mp3)",
                "unsupported_audio",
                {"extension": suffix, "supported": list(SUPPORTED_EXTENSIONS)},
            )
        start_seconds, end_seconds = _optional_timestamp(start), _optional_timestamp(
            end
        )
        if None not in (start_seconds, end_seconds) and start_seconds >= end_seconds:
            raise TtsError(
                f"start ({start_seconds:g}s) must be before end ({end_seconds:g}s)",
                "segment_out_of_range",
                {"start": start_seconds, "end": end_seconds},
            )
        self._jobs.ensure_idle()  # fail fast, before storing a large upload

        temp = Path(tempfile.mkdtemp(prefix="tts-upload-"))
        audio = temp / f"upload{suffix}"

        def work() -> dict:
            """Create the profile and always delete the upload."""
            try:
                summary = self._repository.create(
                    name,
                    audio,
                    start_seconds,
                    end_seconds,
                    self._models.transcribe,
                    PurePath(filename).name,
                )
                return asdict(summary)
            finally:
                shutil.rmtree(temp, ignore_errors=True)

        try:
            _copy_limited(upload, audio, self.upload_max_bytes)
            return self._jobs.start("create_profile", work, profile=name)
        except BaseException:
            shutil.rmtree(temp, ignore_errors=True)
            raise

    def update_transcript(self, name: str, text: str) -> dict:
        """Replace the transcript of a profile."""
        if not text.strip():
            raise TtsError("text is blank", "text_blank")
        summary: ProfileSummary = self._repository.write_transcript(name, text)
        return asdict(summary)

    def delete(self, name: str) -> None:
        """Delete a profile unless the running job uses it."""
        self._repository.summary(name)  # validates the name and existence
        if self._jobs.uses_profile(name):
            raise TtsError(
                f"profile {name} is used by the running job", "busy", {"name": name}
            )
        self._repository.delete(name)
