"""Job routes."""

from fastapi import APIRouter, Depends

from tts.web.dependencies import get_services
from tts.web.services import Services

router = APIRouter(prefix="/api/jobs")


@router.get("/current")
def get_current_job(services: Services = Depends(get_services)) -> dict | None:
    """Return the running job, or null."""
    job = services.jobs.current()
    return job.to_dict() if job else None


@router.get("/{job_id}")
def get_job(job_id: str, services: Services = Depends(get_services)) -> dict:
    """Return a running or recently finished job."""
    return services.jobs.get(job_id).to_dict()
