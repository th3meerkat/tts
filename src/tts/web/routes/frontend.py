"""Single-page client served from the built frontend directory."""

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response

from tts.errors import TtsError
from tts.web.paths import resolve_inside

BUILD_HINT = (
    "The web client is not built yet.\n"
    "Run the frontend build so that web/dist/index.html exists (see README.md),\n"
    "then reload this page.\n"
    "The API is available under /api.\n"
)

router = APIRouter()


@router.get("/{path:path}", include_in_schema=False)
def serve_frontend(path: str, request: Request) -> Response:
    """Serve a built file, or index.html for client-side routes."""
    if path == "api" or path.startswith("api/"):
        raise TtsError(f"unknown API route: /{path}", "not_found")
    static_dir: Path = request.app.state.static_dir
    index = static_dir / "index.html"
    if not index.is_file():
        return PlainTextResponse(BUILD_HINT)
    file = resolve_inside(static_dir, path) if path else None
    if file is not None and file.is_file():
        return FileResponse(file)
    # Paths with an extension are files, so a miss is a 404, not the app.
    if Path(path).suffix:
        return PlainTextResponse("Not found\n", status_code=404)
    return FileResponse(index)
