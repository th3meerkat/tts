"""FastAPI dependencies that hand the injected services to the routes."""

from fastapi import Request

from tts.web.services import Services


def get_services(request: Request) -> Services:
    """Return the services stored on the app at creation time."""
    return request.app.state.services
