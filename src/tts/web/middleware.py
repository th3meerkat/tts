"""HTTP middleware of the web server."""

from fastapi import FastAPI, Request

from tts.web.errors import error_response
from tts.web.services.profiles import upload_too_large

MULTIPART_OVERHEAD = 64 * 1024  # room for the form fields and boundaries
UPLOAD_PATH = "/api/profiles"


def install_upload_limit(app: FastAPI, max_bytes: int) -> None:
    """Reject oversized uploads from their Content-Length, before parsing."""

    @app.middleware("http")
    async def limit_upload_size(request: Request, call_next):
        """Answer 413 early when the declared body is clearly too large."""
        if request.method == "POST" and request.url.path == UPLOAD_PATH:
            declared = request.headers.get("content-length", "")
            if declared.isdigit() and int(declared) > max_bytes + MULTIPART_OVERHEAD:
                return error_response(upload_too_large(max_bytes))
        return await call_next(request)
