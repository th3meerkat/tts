"""Tests for generation, transformation and the audio endpoints."""

import json
import os
import re
from datetime import datetime

import pytest
from conftest import voiced_samples, write_wav
from web_support import (
    assert_error,
    blocked,
    finish,
    make_profile,
)

from tts.speakers import SPEAKERS
from tts.web.repositories import audios as audio_repository

STAMP = "20261207-101112"


@pytest.fixture
def fixed_time(monkeypatch):
    """Freeze the local time used in output names."""

    class FixedDatetime(datetime):
        """Clock stopped at a fixed local time."""

        @classmethod
        def now(cls, tz=None):
            """Return the fixed time."""
            return cls(2026, 12, 7, 10, 11, 12, tzinfo=tz)

    monkeypatch.setattr(audio_repository, "datetime", FixedDatetime)


def generate(env, **body):
    """Run a generation job for profile ar and return the final job."""
    return finish(env, env.client.post("/api/generate", json={"profile": "ar", **body}))


def test_generate(web, fixed_time):
    """The output and its sidecar land in out/ with the default seed."""
    make_profile(web)
    job = generate(web, text="Hola, che.")
    assert job["kind"] == "generate" and job["status"] == "done"
    entry = job["result"]
    assert entry["path"] == f"ar-{STAMP}.wav"
    assert entry["folder"] == "" and entry["name"] == f"ar-{STAMP}.wav"
    assert entry["duration"] == pytest.approx(1.5, abs=0.01)
    assert entry["size"] == (web.out / entry["path"]).stat().st_size
    meta = entry["meta"]
    assert {k: meta[k] for k in ("profile", "text", "seed", "speaker")} == {
        "profile": "ar",
        "text": "Hola, che.",
        "seed": 42,
        "speaker": None,
    }
    assert meta["duration"] == 1.5 and meta["created_at"]
    sidecar = json.loads((web.out / f"ar-{STAMP}.json").read_text("utf-8"))
    assert sidecar == meta
    assert web.synth.calls == [("ar", "Hola, che.", 42, web.out / entry["path"])]
    assert web.synth.loads == 1


def test_generate_with_speaker_and_seed(web, fixed_time, tmp_path, monkeypatch):
    """A speaker transforms through a temp file that is removed."""
    import tempfile

    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    make_profile(web)
    job = generate(web, text="Hola", speaker="feminine", seed=7)
    entry = job["result"]
    assert entry["path"] == f"ar-{STAMP}-feminine.wav"
    assert entry["meta"]["speaker"] == "feminine" and entry["meta"]["seed"] == 7
    assert web.synth.calls[0][3].parent != web.out
    assert list(scratch.iterdir()) == []
    assert sorted(p.name for p in web.out.iterdir()) == [
        f"ar-{STAMP}-feminine.json",
        f"ar-{STAMP}-feminine.wav",
    ]


def test_generate_never_overwrites(web, fixed_time):
    """Name collisions get -2, -3... and the model loads once."""
    make_profile(web)
    paths = [generate(web, text="a")["result"]["path"] for _ in range(3)]
    assert paths == [f"ar-{STAMP}.wav", f"ar-{STAMP}-2.wav", f"ar-{STAMP}-3.wav"]
    assert web.synth.loads == 1


def test_generate_skips_names_taken_by_sidecars(web, fixed_time):
    """A leftover sidecar also reserves its name."""
    make_profile(web)
    web.out.mkdir()
    (web.out / f"ar-{STAMP}.json").write_text("{}")
    assert generate(web, text="a")["result"]["path"] == f"ar-{STAMP}-2.wav"


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        ({"text": " "}, 400, "text_blank"),
        ({"text": "x" * 401}, 400, "text_too_long"),
        ({"text": "a", "speaker": "opposite"}, 400, "unknown_speaker"),
        ({"text": "a", "speaker": "all"}, 400, "unknown_speaker"),
        ({"text": "a", "seed": -1}, 400, "invalid_seed"),
        ({"text": "a", "seed": 2**64}, 400, "invalid_seed"),
        ({"text": "a", "seed": "x"}, 422, "invalid_request"),
        ({"text": "a", "seed": 1.5}, 422, "invalid_request"),
        ({"text": "a", "profile": "nope"}, 404, "profile_not_found"),
        ({"text": "a", "profile": "../ar"}, 400, "invalid_profile_name"),
        ({"text": "a", "profile": "broken"}, 400, "profile_incomplete"),
        ({}, 422, "invalid_request"),
    ],
)
def test_generate_validation(web, body, status, code):
    """Invalid requests fail synchronously without loading the model."""
    make_profile(web)
    (make_profile(web, "broken") / "ref.txt").write_text(" ")
    response = web.client.post("/api/generate", json={"profile": "ar", **body})
    error = assert_error(response, status, code)
    if code == "text_too_long":
        assert error["params"] == {"length": 401, "max": 400}
    assert web.synth.loads == 0
    assert not web.out.exists()


def test_generate_accepts_limit_and_null_seed(web):
    """400 characters and an explicit null seed are fine."""
    make_profile(web)
    job = generate(web, text="x" * 400, seed=None)
    assert job["result"]["meta"]["seed"] == 42


@pytest.mark.parametrize(
    ("error", "code"),
    [
        ("truncated", "output_truncated"),
        (RuntimeError("Metal exploded"), "internal_error"),
        (OSError("disk full"), "internal_error"),
    ],
)
def test_generate_job_errors(web, error, code):
    """Model failures end the job with an error and leave no files."""
    from tts.errors import TtsError

    make_profile(web)
    if error == "truncated":
        error = TtsError("output was truncated", "output_truncated")
    web.synth.error = error
    job = generate(web, text="a")
    assert job["status"] == "error"
    assert job["error"]["code"] == code
    assert job["result"] is None
    assert not web.out.exists() or list(web.out.iterdir()) == []
    assert web.client.get("/api/jobs/current").json() is None


def test_busy(web, make_audio):
    """Only one job runs at a time."""
    make_profile(web)
    gate = blocked(web)
    first = web.client.post("/api/generate", json={"profile": "ar", "text": "a"})
    assert first.status_code == 202
    current = web.client.get("/api/jobs/current").json()
    assert current["id"] == first.json()["id"] and current["status"] == "running"
    status = web.client.get("/api/status").json()
    assert status["job"] == current
    second = web.client.post("/api/generate", json={"profile": "ar", "text": "b"})
    assert_error(second, 409, "busy")
    web.out.mkdir(exist_ok=True)
    write_wav(web.out / "x.wav", voiced_samples(110))
    transform = web.client.post(
        "/api/transform", json={"path": "x.wav", "speaker": "deep"}
    )
    assert_error(transform, 409, "busy")
    with open(make_audio(), "rb") as file:
        create = web.client.post(
            "/api/profiles", data={"name": "co"}, files={"file": ("a.wav", file)}
        )
    assert_error(create, 409, "busy")
    gate.set()
    assert web.services.jobs.wait(10)
    assert web.client.get("/api/jobs/current").json() is None
    done = web.client.get(f"/api/jobs/{first.json()['id']}").json()
    assert done["status"] == "done"


def test_unknown_job(web):
    """Unknown job ids are 404."""
    assert_error(web.client.get("/api/jobs/nope"), 404, "job_not_found")


@pytest.fixture
def source(web):
    """Write out/sub/x.wav with a sidecar."""
    folder = web.out / "sub"
    folder.mkdir(parents=True)
    path = write_wav(folder / "x.wav", voiced_samples(160))
    meta = {"profile": "ar", "text": "hola", "seed": 3, "speaker": None}
    (folder / "x.json").write_text(json.dumps(meta), encoding="utf-8")
    return path


def test_transform(web, source):
    """A variant and its sidecar are written next to the source."""
    (source.parent / "x-deep.wav").write_bytes(b"old")
    job = finish(
        web,
        web.client.post(
            "/api/transform", json={"path": "sub/x.wav", "speaker": "deep"}
        ),
    )
    assert job["kind"] == "transform" and job["status"] == "done"
    (entry,) = job["result"]["audios"]
    assert entry["path"] == "sub/x-deep.wav" and entry["folder"] == "sub"
    assert (source.parent / "x-deep.wav").read_bytes()[:4] == b"RIFF"
    meta = entry["meta"]
    assert meta["speaker"] == "deep" and meta["transformed_from"] == "sub/x.wav"
    assert meta["seed"] == 3 and meta["text"] == "hola"
    assert meta["duration"] == pytest.approx(1.5, abs=0.05)
    assert json.loads((source.parent / "x-deep.json").read_text("utf-8")) == meta
    assert web.synth.loads == 0


def test_transform_all_without_sidecar(web, source):
    """`all` writes every speaker; without a source sidecar no sidecar is kept."""
    (source.parent / "x.json").unlink()
    (source.parent / "x-bright.json").write_text('{"stale": true}')
    job = finish(
        web,
        web.client.post("/api/transform", json={"path": "sub/x.wav", "speaker": "all"}),
    )
    names = [entry["name"] for entry in job["result"]["audios"]]
    assert names == [f"x-{speaker}.wav" for speaker in SPEAKERS]
    assert all(entry["meta"] is None for entry in job["result"]["audios"])
    assert not (source.parent / "x-bright.json").exists()


def test_transform_job_error(web):
    """An unvoiced source fails inside the job."""
    web.out.mkdir()
    write_wav(web.out / "click.wav", voiced_samples(110) * 0)
    job = finish(
        web,
        web.client.post(
            "/api/transform", json={"path": "click.wav", "speaker": "deep"}
        ),
    )
    assert job["status"] == "error" and job["error"]["code"] == "no_voice"
    assert sorted(p.name for p in web.out.iterdir()) == ["click.wav"]


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        ({"path": "sub/x.wav", "speaker": "robot"}, 400, "unknown_speaker"),
        ({"path": "sub/nope.wav", "speaker": "deep"}, 404, "audio_file_not_found"),
        ({"path": "../x.wav", "speaker": "deep"}, 400, "invalid_path"),
        ({"path": "sub/../../x.wav", "speaker": "deep"}, 400, "invalid_path"),
        ({"path": "/etc/x.wav", "speaker": "deep"}, 400, "invalid_path"),
        ({"path": "sub/x.json", "speaker": "deep"}, 400, "invalid_path"),
        ({"path": "", "speaker": "deep"}, 400, "invalid_path"),
        ({"path": "sub/x.wav"}, 422, "invalid_request"),
    ],
)
def test_transform_validation(web, source, body, status, code):
    """Invalid transform requests fail synchronously."""
    assert_error(web.client.post("/api/transform", json=body), status, code)
    assert web.client.get("/api/jobs/current").json() is None


def test_list_audios(web, source, tmp_path):
    """Every visible WAV under out/ is listed, newest first."""
    root = write_wav(web.out / "root.wav", voiced_samples(110))
    (web.out / ".root.123.tmp.wav").write_bytes(b"partial")
    (web.out / "notes.txt").write_text("x")
    outside = write_wav(tmp_path / "outside.wav", voiced_samples(110))
    (web.out / "link.wav").symlink_to(outside)
    (web.out / "linkdir").symlink_to(tmp_path, target_is_directory=True)
    os.utime(source, (1_000_000_000, 1_000_000_000))
    entries = web.client.get("/api/audios").json()
    assert [e["path"] for e in entries] == ["root.wav", "sub/x.wav"]
    first, second = entries
    assert first["folder"] == "" and first["meta"] is None
    assert second["folder"] == "sub" and second["meta"]["seed"] == 3
    assert second["size"] == source.stat().st_size
    assert second["duration"] == pytest.approx(1.5, abs=0.01)
    assert datetime.fromisoformat(second["modified"]).timestamp() == 1_000_000_000
    assert root.exists()


def test_list_audios_without_out(web):
    """A missing out/ is an empty list."""
    assert web.client.get("/api/audios").json() == []


def test_audio_file(web, source):
    """Files are served inline, by range and as a download."""
    data = source.read_bytes()
    response = web.client.get("/api/audio-files/sub/x.wav")
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.content == data
    assert "attachment" not in response.headers.get("content-disposition", "")
    partial = web.client.get(
        "/api/audio-files/sub/x.wav", headers={"Range": "bytes=0-9"}
    )
    assert partial.status_code == 206 and partial.content == data[:10]
    download = web.client.get("/api/audio-files/sub/x.wav?download=1")
    disposition = download.headers["content-disposition"]
    assert disposition.startswith("attachment") and "x.wav" in disposition


@pytest.mark.parametrize(
    ("url", "status", "code"),
    [
        ("/api/audio-files/%2e%2e/secret.wav", 400, "invalid_path"),
        ("/api/audio-files/sub/%2e%2e/%2e%2e/secret.wav", 400, "invalid_path"),
        ("/api/audio-files/%2Ftmp%2Fsecret.wav", 400, "invalid_path"),
        ("/api/audio-files/link.wav", 400, "invalid_path"),
        ("/api/audio-files/sub/x.json", 400, "invalid_path"),
        ("/api/audio-files/sub/missing.wav", 404, "audio_file_not_found"),
        ("/api/audio-files/sub", 400, "invalid_path"),
    ],
)
def test_audio_file_guard(web, source, tmp_path, url, status, code):
    """Nothing outside out/ can be read."""
    secret = write_wav(tmp_path / "secret.wav", voiced_samples(110))
    (web.out / "link.wav").symlink_to(secret)
    assert_error(web.client.get(url), status, code)


def test_status_and_idle_unload(web):
    """The model unloads after the idle time; status reports it."""
    status = web.client.get("/api/status").json()
    assert status["model_loaded"] is False and status["idle_seconds_left"] is None
    assert status["job"] is None
    limits = status["limits"]
    assert limits["max_text_chars"] == 400 and limits["upload_max_mb"] == 200
    assert limits["speakers"] == [
        {"name": name, "description": text} for name, text in SPEAKERS.items()
    ]
    make_profile(web)
    generate(web, text="a")
    models = web.services.models
    web.clock.now += 100
    assert web.client.get("/api/status").json()["idle_seconds_left"] == 20
    web.clock.now += 19.9
    assert not models.check_idle() and models.model_loaded
    released = len(web.released)
    web.clock.now += 0.1
    assert models.check_idle()
    assert not models.model_loaded and len(web.released) == released + 1
    status = web.client.get("/api/status").json()
    assert status["model_loaded"] is False and status["idle_seconds_left"] is None
    generate(web, text="b")
    assert web.synth.loads == 2


def test_model_is_not_unloaded_while_in_use(web):
    """A long generation keeps the model even past the idle time."""
    make_profile(web)
    gate = blocked(web)
    web.client.post("/api/generate", json={"profile": "ar", "text": "a"})
    while not web.services.models.model_loaded:
        pass
    web.clock.now += 1000
    assert not web.services.models.check_idle()
    gate.set()
    assert web.services.jobs.wait(10)
    assert web.services.models.model_loaded


def test_idle_watcher_with_real_clock(tmp_path):
    """The background watcher unloads the model on its own."""
    import time

    from fastapi.testclient import TestClient
    from web_support import build_web

    env = build_web(tmp_path, clock=time.monotonic, idle_seconds=0.05)
    env.services.models.check_interval = 0.01
    make_profile(env)
    with TestClient(env.app) as client:
        env.client = client
        finish(env, client.post("/api/generate", json={"profile": "ar", "text": "a"}))
        deadline = time.monotonic() + 5
        while env.services.models.model_loaded and time.monotonic() < deadline:
            time.sleep(0.01)
        assert not env.services.models.model_loaded


def test_generated_names_use_local_time(web):
    """Without a frozen clock the stamp has the documented shape."""
    make_profile(web)
    path = generate(web, text="a")["result"]["path"]
    assert re.fullmatch(r"ar-\d{8}-\d{6}\.wav", path)


@pytest.mark.parametrize(
    "hidden", [".x.123.tmp.wav", "sub/.x.123.tmp.wav", ".tmp/x.wav"]
)
def test_hidden_files_are_not_served(web, source, hidden):
    """Temporary outputs cannot be fetched or transformed, even by exact path."""
    (web.out / hidden).parent.mkdir(parents=True, exist_ok=True)
    write_wav(web.out / hidden, voiced_samples(110))
    assert_error(web.client.get(f"/api/audio-files/{hidden}"), 400, "invalid_path")
    body = {"path": hidden, "speaker": "deep"}
    assert_error(web.client.post("/api/transform", json=body), 400, "invalid_path")
