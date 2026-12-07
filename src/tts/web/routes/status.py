"""Status and reference data routes."""

from fastapi import APIRouter, Depends

from tts.errors import ERROR_CODES
from tts.web.dependencies import get_services
from tts.web.services import Services

router = APIRouter(prefix="/api")


@router.get("/status")
def get_status(services: Services = Depends(get_services)) -> dict:
    """Return the model state, the running job and the limits."""
    return services.status.status()


@router.get("/error-codes")
def get_error_codes() -> dict[str, str]:
    """Return every error code with its English meaning."""
    return ERROR_CODES
