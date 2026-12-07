"""App factory and entry point of the local web server."""

import argparse
import time
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from tts.profiles import DEFAULT_PROFILES_DIR
from tts.synth import Synthesizer
from tts.transcribe import transcribe
from tts.web.errors import install_error_handlers
from tts.web.jobs import JobManager
from tts.web.middleware import install_upload_limit
from tts.web.model_manager import IDLE_SECONDS, ModelManager, release_mlx_memory
from tts.web.repositories.audios import AudioRepository
from tts.web.repositories.profiles import ProfileRepository
from tts.web.routes import audios, frontend, jobs, profiles, status
from tts.web.services import Services
from tts.web.services.audios import AudioService
from tts.web.services.profiles import UPLOAD_MAX_BYTES, ProfileService
from tts.web.services.status import StatusService

HOST = "127.0.0.1"  # local only: the API has no authentication
DEFAULT_PORT = 8000
DEFAULT_OUT_DIR = Path("out")
DEFAULT_STATIC_DIR = Path("web/dist")


def create_app(
    profiles_dir: Path,
    out_dir: Path,
    static_dir: Path,
    synthesizer_factory: Callable[[], Synthesizer] = Synthesizer,
    transcriber: Callable[[Path], str] = transcribe,
    release_memory: Callable[[], None] = release_mlx_memory,
    clock: Callable[[], float] = time.monotonic,
    idle_seconds: float = IDLE_SECONDS,
    upload_max_bytes: int = UPLOAD_MAX_BYTES,
) -> FastAPI:
    """Build the app; models are only loaded when a job needs them."""
    models = ModelManager(
        synthesizer_factory, transcriber, idle_seconds, clock, release_memory
    )
    job_manager = JobManager()
    profile_repository = ProfileRepository(profiles_dir)
    services = Services(
        profiles=ProfileService(
            profile_repository, job_manager, models, upload_max_bytes
        ),
        audios=AudioService(
            profile_repository, AudioRepository(out_dir), job_manager, models
        ),
        status=StatusService(models, job_manager, upload_max_bytes),
        jobs=job_manager,
        models=models,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Watch for an idle model while the server runs."""
        models.start_watching()
        try:
            yield
        finally:
            models.stop_watching()

    app = FastAPI(title="tts", lifespan=lifespan)
    app.state.services = services
    app.state.static_dir = static_dir
    install_error_handlers(app)
    install_upload_limit(app, upload_max_bytes)
    for module in (status, jobs, profiles, audios, frontend):  # frontend last
        app.include_router(module.router)
    return app


def _port(text: str) -> int:
    """Parse a TCP port number."""
    port = int(text)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("must be between 1 and 65535")
    return port


def main(argv: Sequence[str] | None = None) -> None:
    """Run the web server on 127.0.0.1."""
    parser = argparse.ArgumentParser(
        prog="tts-web", description="Local web client for tts."
    )
    parser.add_argument("--port", type=_port, default=DEFAULT_PORT)
    args = parser.parse_args(argv)
    app = create_app(DEFAULT_PROFILES_DIR, DEFAULT_OUT_DIR, DEFAULT_STATIC_DIR)
    uvicorn.run(app, host=HOST, port=args.port)
