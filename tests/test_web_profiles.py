"""Tests for the profile endpoints."""

import json
import tempfile

import pytest
from web_support import (
    assert_error,
    blocked,
    finish,
    make_profile,
)


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    """Redirect temporary files so leftovers can be detected."""
    directory = tmp_path / "scratch"
    directory.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(directory))
    return directory


def upload(env, name, path, **fields):
    """POST a profile creation form."""
    with open(path, "rb") as file:
        files = {"file": (path.name, file, "application/octet-stream")}
        data = {"name": name, **fields}
        return env.client.post("/api/profiles", data=data, files=files)


@pytest.mark.parametrize("filename", ["entrevista.wav", "Entrevista ñ.MP3"])
def test_create_profile(web, make_audio, scratch, filename):
    """A profile is created from an upload in a background job."""
    audio = make_audio(filename)
    job = finish(web, upload(web, "ar", audio, start="00:01", end="7.5"))
    assert job["kind"] == "create_profile"
    assert job["status"] == "done" and job["error"] is None
    assert job["started_at"] and job["finished_at"]
    profile = job["result"]
    assert profile["name"] == "ar"
    assert profile["ref_text"] == "Hola, ¿cómo andás?"
    assert profile["source_name"] == filename
    assert profile["duration"] == pytest.approx(6.5, abs=0.1)
    metadata = json.loads((web.profiles / "ar" / "profile.json").read_text("utf-8"))
    assert metadata["source"] == filename
    assert list(scratch.iterdir()) == []
    assert web.client.get("/api/profiles").json() == [profile]


def test_list_profiles(web):
    """Profiles are sorted and tolerate missing files."""
    make_profile(web, "zz")
    make_profile(web, "aa")
    (web.profiles / "zz" / "ref.txt").unlink()
    (web.profiles / "zz" / "profile.json").unlink()
    profiles = web.client.get("/api/profiles").json()
    assert [p["name"] for p in profiles] == ["aa", "zz"]
    assert profiles[0] == {
        "name": "aa",
        "ref_text": "Che, ¿vos sabés?",
        "duration": 1.5,
        "source_name": "entrevista.mp3",
        "created_at": "2026-12-01T10:00:00+00:00",
    }
    assert profiles[1]["ref_text"] is None and profiles[1]["duration"] is None


def test_list_without_directory(web):
    """No profiles directory means no profiles."""
    assert web.client.get("/api/profiles").json() == []


@pytest.mark.parametrize(
    ("name", "filename", "fields", "status", "code"),
    [
        ("../x", "a.wav", {}, 400, "invalid_profile_name"),
        ("Ar", "a.wav", {}, 400, "invalid_profile_name"),
        ("ar", "a.ogg", {}, 400, "unsupported_audio"),
        ("ar", "a", {}, 400, "unsupported_audio"),
        ("ar", "a.wav", {"start": "1:60"}, 400, "invalid_timestamp"),
        ("ar", "a.wav", {"end": "x"}, 400, "invalid_timestamp"),
        ("ar", "a.wav", {"start": "5", "end": "4"}, 400, "segment_out_of_range"),
        ("taken", "a.wav", {}, 409, "profile_exists"),
    ],
)
def test_create_validation(
    web, make_audio, scratch, name, filename, fields, status, code
):
    """Invalid requests fail synchronously without starting a job."""
    make_profile(web, "taken")
    audio = make_audio()
    audio = audio.rename(audio.with_name(filename))
    assert_error(upload(web, name, audio, **fields), status, code)
    assert web.client.get("/api/jobs/current").json() is None
    assert web.transcriber.loaded_during_calls == []
    assert list(scratch.iterdir()) == []


def test_create_missing_fields(web):
    """A form without a file is malformed."""
    response = web.client.post("/api/profiles", data={"name": "ar"})
    assert_error(response, 422, "invalid_request")


@pytest.mark.parametrize("size", [5_000, 300_000])
def test_upload_too_large(tmp_path, make_audio, scratch, size):
    """Uploads over the limit are refused, early or after parsing."""
    from fastapi.testclient import TestClient
    from web_support import build_web

    env = build_web(tmp_path, upload_max_bytes=1_000)
    path = tmp_path / "big.wav"
    path.write_bytes(b"\0" * size)
    with TestClient(env.app) as client:
        env.client = client
        error = assert_error(upload(env, "ar", path), 413, "upload_too_large")
    assert error["params"] == {"max_mb": pytest.approx(1_000 / 2**20)}
    assert list(scratch.iterdir()) == []
    assert not env.profiles.exists()


@pytest.mark.parametrize(
    ("fields", "content", "code"),
    [
        ({"start": "0", "end": "0.5"}, None, "segment_too_short"),
        ({"end": "99"}, None, "segment_out_of_range"),
        ({}, b"not audio", "undecodable_audio"),
        ({}, "blank-transcript", "no_speech"),
    ],
)
def test_create_job_errors(web, make_audio, scratch, fields, content, code):
    """Failures inside the job are reported on the job, leaving nothing."""
    audio = make_audio()
    if content == "blank-transcript":
        web.transcriber.text = "  "
    elif content is not None:
        audio.write_bytes(content)
    job = finish(web, upload(web, "ar", audio, **fields))
    assert job["status"] == "error" and job["result"] is None
    assert job["error"]["code"] == code
    assert job["error"]["detail"]
    assert web.client.get("/api/profiles").json() == []
    assert list(scratch.iterdir()) == []


def test_s2_is_unloaded_before_whisper(web, make_audio):
    """Both models are never in memory at the same time."""
    make_profile(web)
    finish(web, web.client.post("/api/generate", json={"profile": "ar", "text": "a"}))
    assert web.services.models.model_loaded
    released = len(web.released)
    finish(web, upload(web, "co", make_audio()))
    assert web.transcriber.loaded_during_calls == [False]
    assert not web.services.models.model_loaded
    assert len(web.released) >= released + 2  # after unloading and after Whisper


def test_update_transcript(web):
    """The transcript is replaced atomically and stripped."""
    make_profile(web)
    response = web.client.put(
        "/api/profiles/ar/transcript", json={"text": "  Vos sabés.\n"}
    )
    assert response.status_code == 200
    assert response.json()["ref_text"] == "Vos sabés."
    path = web.profiles / "ar" / "ref.txt"
    assert path.read_text("utf-8") == "Vos sabés.\n"
    assert sorted(p.name for p in path.parent.iterdir()) == [
        "profile.json",
        "ref.txt",
        "ref.wav",
    ]


@pytest.mark.parametrize(
    ("name", "body", "status", "code"),
    [
        ("ar", {"text": " \n"}, 400, "text_blank"),
        ("ar", {}, 422, "invalid_request"),
        ("ar", {"text": 5}, 422, "invalid_request"),
        ("nope", {"text": "hola"}, 404, "profile_not_found"),
        ("A_B", {"text": "hola"}, 400, "invalid_profile_name"),
    ],
)
def test_update_transcript_errors(web, name, body, status, code):
    """Invalid transcript updates change nothing."""
    make_profile(web)
    response = web.client.put(f"/api/profiles/{name}/transcript", json=body)
    assert_error(response, status, code)
    assert (web.profiles / "ar" / "ref.txt").read_text("utf-8") == "Che, ¿vos sabés?\n"


def test_delete_profile(web):
    """Only the profile directory is removed; out/ is untouched."""
    make_profile(web, "ar")
    make_profile(web, "co")
    web.out.mkdir()
    kept = web.out / "ar-20260101-000000.wav"
    kept.write_bytes(b"audio")
    assert web.client.delete("/api/profiles/ar").status_code == 204
    assert sorted(p.name for p in web.profiles.iterdir()) == ["co"]
    assert kept.read_bytes() == b"audio"
    assert_error(web.client.delete("/api/profiles/ar"), 404, "profile_not_found")
    assert_error(web.client.delete("/api/profiles/%2e%2e"), 400, "invalid_profile_name")


def test_delete_symlinked_profile_keeps_target(web, tmp_path):
    """A symlinked profile directory is unlinked, not emptied."""
    target = tmp_path / "elsewhere"
    target.mkdir()
    (target / "ref.txt").write_text("keep")
    web.profiles.mkdir()
    (web.profiles / "ar").symlink_to(target)
    assert web.client.delete("/api/profiles/ar").status_code == 204
    assert (target / "ref.txt").read_text() == "keep"


def test_delete_refused_while_in_use(web):
    """A profile used by the running job cannot be deleted."""
    make_profile(web, "ar")
    make_profile(web, "co")
    gate = blocked(web)
    response = web.client.post("/api/generate", json={"profile": "ar", "text": "a"})
    assert response.status_code == 202
    assert_error(web.client.delete("/api/profiles/ar"), 409, "busy")
    assert web.client.delete("/api/profiles/co").status_code == 204
    gate.set()
    assert web.services.jobs.wait(10)
    assert (web.profiles / "ar").is_dir()
