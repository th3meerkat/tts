"""Tests for profile creation, loading and listing."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from tts import profiles
from tts.errors import TtsError
from tts.profiles import Profile, create_profile, list_profiles, load_profile


@pytest.fixture
def root(tmp_path):
    """Return the (not yet existing) profiles directory."""
    return tmp_path / "profiles"


def snapshot(directory):
    """Map every file below a directory to its content."""
    return {p: p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def test_create_profile(make_audio, root, transcriber):
    """A profile is written with audio, transcript and metadata."""
    source = make_audio("input.mp3")
    profile = create_profile("rio_1-a", source, 1.0, 7.0, root, False, transcriber)
    assert profile == Profile("rio_1-a", root / "rio_1-a")
    assert profile.ref_audio.is_file()
    text = profile.ref_text_path.read_text(encoding="utf-8")
    assert text.strip() == "Hola, ¿cómo estás?"
    data = json.loads((profile.directory / "profile.json").read_text("utf-8"))
    created = datetime.fromisoformat(data.pop("created_at"))
    assert created.utcoffset() == timedelta(0)
    assert data == {
        "name": "rio_1-a",
        "source": str(source.resolve()),
        "start": 1.0,
        "end": 7.0,
        "duration": pytest.approx(6.0, abs=0.1),
    }
    assert [p.name for p in root.iterdir()] == ["rio_1-a"]
    assert len(transcriber.calls) == 1
    assert load_profile("rio_1-a", root) == profile


def test_default_bounds_and_relative_source(
    make_audio, root, transcriber, tmp_path, monkeypatch
):
    """Default bounds are resolved and the source is stored as absolute."""
    make_audio()
    monkeypatch.chdir(tmp_path)
    profile = create_profile(
        "a", Path("input.wav"), None, None, root, False, transcriber
    )
    data = json.loads((profile.directory / "profile.json").read_text("utf-8"))
    assert data["start"] == 0
    assert data["end"] == pytest.approx(8, abs=0.1)
    assert Path(data["source"]).is_absolute()


@pytest.mark.parametrize(
    "name", ["", "..", "../x", "a/b", "A", "-a", "_a", ".a", "ñ", "a b", "a\n"]
)
def test_invalid_names(make_audio, root, transcriber, name):
    """Unsafe names are rejected on create and on load."""
    with pytest.raises(TtsError, match="name"):
        create_profile(name, make_audio(), None, None, root, False, transcriber)
    with pytest.raises(TtsError, match="name"):
        load_profile(name, root)
    assert not root.exists()


def test_existing_profile_checked_first(make_audio, root, transcriber, monkeypatch):
    """Without force, an existing profile fails before any expensive work."""
    source = make_audio()
    create_profile("a", source, None, None, root, False, transcriber)
    before = snapshot(root)
    monkeypatch.setattr(
        profiles, "extract_segment", lambda *a: pytest.fail("must not extract")
    )
    with pytest.raises(TtsError, match="exists"):
        create_profile("a", source, None, None, root, False, transcriber)
    assert len(transcriber.calls) == 1
    assert snapshot(root) == before


def test_force_replaces(make_audio, root, transcriber):
    """Force replaces the old profile and leaves no leftovers."""
    source = make_audio()
    create_profile("a", source, None, None, root, False, transcriber)
    (root / "a" / "stale").touch()
    transcriber.text = "nuevo"
    profile = create_profile("a", source, None, None, root, True, transcriber)
    assert profile.ref_text_path.read_text("utf-8").strip() == "nuevo"
    assert not (root / "a" / "stale").exists()
    assert [p.name for p in root.iterdir()] == ["a"]


@pytest.mark.parametrize("failure", ["blank", "raise", "bad_range"])
@pytest.mark.parametrize("existing", [False, True])
def test_failure_is_atomic(make_audio, root, transcriber, failure, existing):
    """A failed run leaves no partial profile and keeps the previous one."""
    source = make_audio()
    if existing:
        create_profile("a", source, None, None, root, False, transcriber)
    before = snapshot(root)
    end = 99 if failure == "bad_range" else None
    transcriber.text = " \n "

    def failing(path):
        """Raise or return blank text depending on the scenario."""
        if failure == "raise":
            raise RuntimeError("boom")
        return transcriber(path)

    with pytest.raises(RuntimeError if failure == "raise" else TtsError):
        create_profile("a", source, None, end, root, True, failing)
    assert snapshot(root) == before
    assert [p.name for p in root.iterdir()] == (["a"] if existing else [])


def test_failed_swap_restores_old_profile(make_audio, root, transcriber, monkeypatch):
    """If moving the new profile into place fails, the old one is restored."""
    source = make_audio()
    create_profile("a", source, None, None, root, False, transcriber)
    before = snapshot(root)
    real_rename = Path.rename

    def fake_rename(self, target):
        """Fail only when publishing the staged profile."""
        if self.name == "new":
            raise OSError("boom")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", fake_rename)
    with pytest.raises(OSError, match="boom"):
        create_profile("a", source, None, None, root, True, transcriber)
    assert snapshot(root) == before


def test_load_missing_profile(root):
    """An unknown profile is reported."""
    with pytest.raises(TtsError, match="not found"):
        load_profile("a", root)


@pytest.mark.parametrize("filename", ["ref.wav", "ref.txt"])
def test_load_missing_file(make_audio, root, transcriber, filename):
    """A profile lacking a required file is reported."""
    create_profile("a", make_audio(), None, None, root, False, transcriber)
    (root / "a" / filename).unlink()
    with pytest.raises(TtsError, match=filename):
        load_profile("a", root)


@pytest.mark.parametrize("content", [b"", b" \n", b"\xff\xfe"])
def test_load_bad_text(make_audio, root, transcriber, content):
    """A blank or non UTF-8 transcript is reported."""
    create_profile("a", make_audio(), None, None, root, False, transcriber)
    (root / "a" / "ref.txt").write_bytes(content)
    with pytest.raises(TtsError, match="ref.txt"):
        load_profile("a", root)


def test_list_profiles(root):
    """Names are sorted; hidden directories and files are skipped."""
    assert list_profiles(root) == []
    for name in ("b", "a", ".tmp-x"):
        (root / name).mkdir(parents=True)
    (root / "file").touch()
    assert list_profiles(root) == ["a", "b"]
