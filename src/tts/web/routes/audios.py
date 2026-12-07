"""Generation, transformation and audio file routes."""

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from tts.web.dependencies import get_services
from tts.web.models import GenerateRequest, TransformRequest
from tts.web.services import Services

router = APIRouter(prefix="/api")


@router.post("/generate", status_code=202)
def generate(body: GenerateRequest, services: Services = Depends(get_services)) -> dict:
    """Start a job that speaks a text with a profile."""
    return services.audios.start_generate(body).to_dict()


@router.post("/transform", status_code=202)
def transform(
    body: TransformRequest, services: Services = Depends(get_services)
) -> dict:
    """Start a job that writes speaker variants of a WAV under out/."""
    return services.audios.start_transform(body).to_dict()


@router.get("/audios")
def list_audios(services: Services = Depends(get_services)) -> list[dict]:
    """Return every WAV under out/, newest first."""
    return services.audios.list_audios()


@router.get("/audio-files/{path:path}")
def get_audio_file(
    path: str, download: bool = False, services: Services = Depends(get_services)
) -> FileResponse:
    """Serve a WAV under out/, inline or as an attachment."""
    file = services.audios.file(path)
    if download:
        return FileResponse(file, media_type="audio/wav", filename=file.name)
    return FileResponse(file, media_type="audio/wav")
