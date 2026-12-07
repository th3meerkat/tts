"""Tests for the app shell: errors, jobs, frontend and entry point."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from web_support import assert_error, build_web

from tts.errors import ERROR_CODES, TtsError
from tts.web import server
from tts.web.jobs import JobManager

SRC = Path(__file__).parent.parent / "src" / "tts"


def raised_codes():
    """Return every literal error code passed to TtsError in src/."""
    codes = set()
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if (
                isinstance(node, ast.Call)
                and getattr(node.func, "id", "") == "TtsError"
            ):
                args = [
                    *node.args[1:2],
                    *(k.value for k in node.keywords if k.arg == "code"),
                ]
                assert args, f"{path}:{node.lineno} raises TtsError without a code"
                if isinstance(args[0], ast.Constant):  # else passed through
                    codes.add(args[0].value)
    return codes


def test_every_raise_site_has_a_known_code():
    """All codes used in src/ are documented, and every documented one is used."""
    codes = raised_codes()
    assert codes <= set(ERROR_CODES)
    implicit = {"invalid_request", "not_found", "method_not_allowed", "internal_error"}
    assert set(ERROR_CODES) - codes <= implicit


def test_error_codes_endpoint(web):
    """The full code list is exported."""
    assert web.client.get("/api/error-codes").json() == ERROR_CODES


def test_unknown_api_route(web):
    """Unknown API routes answer with a JSON error."""
    assert_error(web.client.get("/api/nope"), 404, "not_found")
    assert_error(web.client.delete("/api/status"), 405, "method_not_allowed")


def test_unexpected_error_is_500(tmp_path, monkeypatch, caplog):
    """Unexpected exceptions become internal_error and are logged."""
    env = build_web(tmp_path)

    def explode():
        """Fail unexpectedly."""
        raise RuntimeError("kaboom")

    monkeypatch.setattr(env.services.profiles, "list_profiles", explode)
    with TestClient(env.app, raise_server_exceptions=False) as client:
        error = assert_error(client.get("/api/profiles"), 500, "internal_error")
    assert "kaboom" not in error["detail"]
    assert "kaboom" in caplog.text


def test_missing_frontend(web):
    """Without a build, / explains how to make one."""
    response = web.client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "web/dist" in response.text and "build" in response.text
    assert web.client.get("/profiles").text == response.text


def test_frontend_with_spa_fallback(web, tmp_path):
    """Built files are served, and other paths fall back to index.html."""
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("secret")
    assert web.client.get("/").text == "<html>app</html>"
    assert web.client.get("/assets/app.js").text == "console.log(1)"
    assert web.client.get("/profiles/ar").text == "<html>app</html>"
    traversal = web.client.get("/%2e%2e/secret.txt")
    assert traversal.status_code == 404 and "secret" not in traversal.text
    missing = web.client.get("/assets/nope.js")
    assert missing.status_code == 404 and "app" not in missing.text
    assert_error(web.client.get("/api/unknown/x"), 404, "not_found")


def test_job_history_is_bounded():
    """Only the most recent finished jobs are kept."""
    jobs = JobManager(history=2)
    ids = []
    for value in range(3):
        ids.append(jobs.start("generate", lambda value=value: {"v": value}).id)
        assert jobs.wait(5)
    with pytest.raises(TtsError) as caught:
        jobs.get(ids[0])
    assert caught.value.code == "job_not_found"
    assert [jobs.get(i).result for i in ids[1:]] == [{"v": 1}, {"v": 2}]


def test_main_binds_localhost(monkeypatch):
    """The server listens on 127.0.0.1 only, on the chosen port."""
    calls = []
    monkeypatch.setattr(server.uvicorn, "run", lambda app, **kw: calls.append(kw))
    server.main([])
    server.main(["--port", "9001"])
    assert [(c["host"], c["port"]) for c in calls] == [
        ("127.0.0.1", 8000),
        ("127.0.0.1", 9001),
    ]
    for argv in (["--host", "0.0.0.0"], ["--port", "0"], ["--port", "x"]):
        with pytest.raises(SystemExit) as caught:
            server.main(argv)
        assert caught.value.code == 2


def test_server_import_does_not_load_models():
    """Building the app imports neither mlx nor parselmouth."""
    code = (
        "import sys; from pathlib import Path; from tts.web.server import create_app;"
        "create_app(Path('p'), Path('o'), Path('d'));"
        "sys.exit(any(m.startswith(('mlx', 'parselmouth')) for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
