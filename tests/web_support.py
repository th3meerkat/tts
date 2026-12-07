"""Fixtures and fakes shared by the web tests (no models are loaded)."""

import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import voiced_samples, write_wav
from fastapi.testclient import TestClient

from tts.web.server import create_app


class FakeClock:
    """Monotonic clock moved by hand."""

    def __init__(self) -> None:
        """Start at an arbitrary time."""
        self.now = 1000.0

    def __call__(self) -> float:
        """Return the current time."""
        return self.now


class FakeSynthesizer:
    """Stand-in for a loaded S2-Pro model."""

    def __init__(self, factory: "SynthesizerFactory") -> None:
        """Remember the factory that records the calls."""
        self.factory = factory

    def synthesize(self, profile, text, seed, dest):
        """Record the call, optionally wait or fail, then write a voice."""
        self.factory.calls.append((profile.name, text, seed, Path(dest)))
        if self.factory.gate is not None:
            assert self.factory.gate.wait(10)
        if self.factory.error is not None:
            raise self.factory.error
        write_wav(Path(dest), voiced_samples(110))
        return 1.5


class SynthesizerFactory:
    """Callable that builds fake synthesizers and counts the loads."""

    def __init__(self) -> None:
        """Start without loads or calls."""
        self.loads = 0
        self.calls = []
        self.error = None
        self.gate = None

    def __call__(self) -> FakeSynthesizer:
        """Load a fake model."""
        self.loads += 1
        return FakeSynthesizer(self)


class Transcriber:
    """Fake Whisper that records whether S2-Pro was loaded at call time."""

    def __init__(self) -> None:
        """Return a fixed Spanish text by default."""
        self.text = "Hola, ¿cómo andás?"
        self.models = None
        self.loaded_during_calls = []

    def __call__(self, path: Path) -> str:
        """Record the model state and return the text."""
        assert Path(path).is_file()
        self.loaded_during_calls.append(self.models.model_loaded)
        return self.text


def build_web(tmp_path, **options):
    """Create an app with fakes and return its parts (client not started)."""
    synth, transcriber, clock = SynthesizerFactory(), Transcriber(), FakeClock()
    released = []
    settings = dict(
        profiles_dir=tmp_path / "profiles",
        out_dir=tmp_path / "out",
        static_dir=tmp_path / "dist",
        synthesizer_factory=synth,
        transcriber=transcriber,
        release_memory=lambda: released.append(True),
        clock=clock,
    )
    app = create_app(**{**settings, **options})
    services = app.state.services
    transcriber.models = services.models
    return SimpleNamespace(
        app=app,
        services=services,
        synth=synth,
        transcriber=transcriber,
        clock=clock,
        released=released,
        root=tmp_path,
        out=tmp_path / "out",
        profiles=tmp_path / "profiles",
    )


@pytest.fixture
def web(tmp_path):
    """Return a started test client with fakes for every model."""
    env = build_web(tmp_path)
    with TestClient(env.app) as client:
        env.client = client
        yield env
        env.services.jobs.wait(10)


def make_profile(env, name="ar", text="Che, ¿vos sabés?"):
    """Create a usable profile directly on disk."""
    directory = env.profiles / name
    directory.mkdir(parents=True)
    write_wav(directory / "ref.wav", voiced_samples(110))
    (directory / "ref.txt").write_text(text + "\n", encoding="utf-8")
    metadata = {"name": name, "source": "/abs/entrevista.mp3", "duration": 1.5}
    metadata["created_at"] = "2026-12-01T10:00:00+00:00"
    (directory / "profile.json").write_text(json.dumps(metadata), encoding="utf-8")
    return directory


def finish(env, response):
    """Wait for the job started by a 202 response and return its final state."""
    assert response.status_code == 202, response.text
    job = response.json()
    assert env.services.jobs.wait(10)
    return env.client.get(f"/api/jobs/{job['id']}").json()


def assert_error(response, status, code):
    """Check an error response and return its body."""
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "detail", "params"}
    assert body["error"]["code"] == code
    assert body["error"]["detail"]
    return body["error"]


def blocked(env):
    """Make the fake synthesizer wait until the returned event is set."""
    env.synth.gate = threading.Event()
    return env.synth.gate
