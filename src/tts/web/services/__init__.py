"""Use cases of the web API."""

from dataclasses import dataclass

from tts.web.jobs import JobManager
from tts.web.model_manager import ModelManager
from tts.web.services.audios import AudioService
from tts.web.services.profiles import ProfileService
from tts.web.services.status import StatusService


@dataclass(frozen=True)
class Services:
    """Every service of the app, injected into the routes via app.state."""

    profiles: ProfileService
    audios: AudioService
    status: StatusService
    jobs: JobManager
    models: ModelManager
