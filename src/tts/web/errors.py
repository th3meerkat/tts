"""Mapping of errors to HTTP responses with a stable JSON shape."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from tts.errors import TtsError

logger = logging.getLogger(__name__)

STATUS_BY_CODE = {
    "profile_not_found": 404,
    "audio_file_not_found": 404,
    "job_not_found": 404,
    "not_found": 404,
    "method_not_allowed": 405,
    "profile_exists": 409,
    "busy": 409,
    "upload_too_large": 413,
    "invalid_request": 422,
    "ffmpeg_missing": 500,
    "internal_error": 500,
}
DEFAULT_STATUS = 400
CODE_BY_HTTP_STATUS = {404: "not_found", 405: "method_not_allowed"}


def error_payload(error: TtsError) -> dict[str, Any]:
    """Return the `{code, detail, params}` dict of an error."""
    return {"code": error.code, "detail": str(error), "params": error.params}


def error_response(error: TtsError) -> JSONResponse:
    """Build the JSON response for an error."""
    status = STATUS_BY_CODE.get(error.code, DEFAULT_STATUS)
    content = jsonable_encoder({"error": error_payload(error)})
    return JSONResponse(content, status_code=status)


def _on_tts_error(request: Request, error: TtsError) -> JSONResponse:
    """Handle errors raised on purpose."""
    return error_response(error)


def _on_validation_error(request: Request, error: RequestValidationError):
    """Handle malformed request bodies and parameters."""
    problems = [
        {"location": list(item["loc"]), "message": item["msg"]}
        for item in error.errors()
    ]
    detail = "; ".join(f"{p['location']}: {p['message']}" for p in problems)
    return error_response(
        TtsError(f"invalid request: {detail}", "invalid_request", {"errors": problems})
    )


def _on_http_error(request: Request, error: HTTPException) -> JSONResponse:
    """Handle routing errors such as unknown paths or methods."""
    code = CODE_BY_HTTP_STATUS.get(error.status_code, "invalid_request")
    response = error_response(TtsError(str(error.detail), code))
    response.status_code = error.status_code
    return response


def _on_unexpected_error(request: Request, error: Exception) -> JSONResponse:
    """Log unexpected failures and hide their details from the client."""
    logger.error(
        "unexpected error on %s %s",
        request.method,
        request.url.path,
        exc_info=error,
    )
    return error_response(TtsError("unexpected server error", "internal_error"))


def install_error_handlers(app: FastAPI) -> None:
    """Register every error handler on the app."""
    app.add_exception_handler(TtsError, _on_tts_error)
    app.add_exception_handler(RequestValidationError, _on_validation_error)
    app.add_exception_handler(HTTPException, _on_http_error)
    app.add_exception_handler(Exception, _on_unexpected_error)
