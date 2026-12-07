"""Profile routes."""

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile

from tts.web.dependencies import get_services
from tts.web.models import TranscriptUpdate
from tts.web.services import Services

router = APIRouter(prefix="/api/profiles")


@router.get("")
def list_profiles(services: Services = Depends(get_services)) -> list[dict]:
    """Return every profile, sorted by name."""
    return services.profiles.list_profiles()


@router.post("", status_code=202)
def create_profile(
    name: str = Form(),
    file: UploadFile = File(),
    start: str | None = Form(None),
    end: str | None = Form(None),
    services: Services = Depends(get_services),
) -> dict:
    """Start a job that creates a profile from an uploaded WAV or MP3."""
    job = services.profiles.start_create(
        name, file.filename or "", file.file, start, end
    )
    return job.to_dict()


@router.put("/{name}/transcript")
def update_transcript(
    name: str, body: TranscriptUpdate, services: Services = Depends(get_services)
) -> dict:
    """Replace the transcript of a profile."""
    return services.profiles.update_transcript(name, body.text)


@router.delete("/{name}", status_code=204)
def delete_profile(name: str, services: Services = Depends(get_services)) -> Response:
    """Delete a profile directory."""
    services.profiles.delete(name)
    return Response(status_code=204)
