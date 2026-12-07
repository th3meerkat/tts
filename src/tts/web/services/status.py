"""Server status for the client: model state, current job and limits."""

from tts.speakers import SPEAKERS
from tts.synth import MAX_TEXT_CHARS
from tts.web.jobs import JobManager
from tts.web.model_manager import ModelManager


class StatusService:
    """Summarize the state of the server."""

    def __init__(
        self, models: ModelManager, jobs: JobManager, upload_max_bytes: int
    ) -> None:
        """Wire the service to its collaborators."""
        self._models = models
        self._jobs = jobs
        self._upload_max_mb = upload_max_bytes / 2**20

    def status(self) -> dict:
        """Return the model state, the running job and the limits."""
        job = self._jobs.current()
        return {
            "model_loaded": self._models.model_loaded,
            "idle_seconds_left": self._models.idle_seconds_left(),
            "job": job.to_dict() if job else None,
            "limits": {
                "max_text_chars": MAX_TEXT_CHARS,
                "speakers": [
                    {"name": name, "description": text}
                    for name, text in SPEAKERS.items()
                ],
                "upload_max_mb": self._upload_max_mb,
            },
        }
