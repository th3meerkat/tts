"""Voice profiles stored on disk as <profiles_dir>/<name>/."""

import json
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from tts.audio import extract_segment
from tts.errors import TtsError

DEFAULT_PROFILES_DIR = Path("profiles")

_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")


@dataclass(frozen=True)
class Profile:
    """A reference voice: an audio clip plus its transcript."""

    name: str
    directory: Path

    @property
    def ref_audio(self) -> Path:
        """Return the path of the reference audio."""
        return self.directory / "ref.wav"

    @property
    def ref_text_path(self) -> Path:
        """Return the path of the reference transcript."""
        return self.directory / "ref.txt"

    @property
    def metadata_path(self) -> Path:
        """Return the path of the profile metadata."""
        return self.directory / "profile.json"

    def read_ref_text(self) -> str:
        """Read the current transcript from disk, rejecting unusable content."""
        try:
            text = self.ref_text_path.read_text(encoding="utf-8").strip()
        except UnicodeDecodeError as error:
            raise TtsError(f"{self.ref_text_path} is not valid UTF-8") from error
        if not text:
            raise TtsError(f"{self.ref_text_path} is blank")
        return text


def _get_profile(name: str, profiles_dir: Path) -> Profile:
    """Build the profile for a validated name, without touching the disk."""
    if _NAME.fullmatch(name) is None:
        raise TtsError(
            f"invalid profile name: {name!r} (use lowercase letters, digits, "
            "'-' and '_', starting with a letter or digit)"
        )
    return Profile(name, profiles_dir / name)


def _build(
    profile: Profile,
    audio: Path,
    start: float | None,
    end: float | None,
    transcriber: Callable[[Path], str],
) -> None:
    """Write all the files of a profile into its directory."""
    profile.directory.mkdir()
    duration = extract_segment(audio, profile.ref_audio, start, end)
    text = transcriber(profile.ref_audio).strip()
    if not text:
        raise TtsError(f"no speech was transcribed from {audio}")
    profile.ref_text_path.write_text(text + "\n", encoding="utf-8")
    start = start or 0.0
    metadata = {
        "name": profile.name,
        "source": str(audio.resolve()),
        "start": start,
        "end": round(start + duration, 3) if end is None else end,
        "duration": duration,
        "created_at": datetime.now(UTC).isoformat(),
    }
    profile.metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def _publish(staged: Path, target: Path, backup: Path) -> None:
    """Move staged to target, restoring any previous target on failure."""
    replacing = target.exists()
    if replacing:
        target.rename(backup)
    try:
        staged.rename(target)
    except BaseException:
        if replacing:
            backup.rename(target)
        raise


def create_profile(
    name: str,
    audio: Path,
    start: float | None,
    end: float | None,
    profiles_dir: Path,
    force: bool,
    transcriber: Callable[[Path], str],
) -> Profile:
    """Create a profile atomically from a segment of an audio file."""
    profile = _get_profile(name, profiles_dir)
    if profile.directory.exists() and not force:
        raise TtsError(f"profile already exists: {name} (use --force to replace it)")
    profiles_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".tmp-", dir=profiles_dir) as temp:
        staged = Profile(name, Path(temp) / "new")
        _build(staged, audio, start, end, transcriber)
        _publish(staged.directory, profile.directory, Path(temp) / "old")
    return profile


def load_profile(name: str, profiles_dir: Path) -> Profile:
    """Return an existing profile after checking that it is usable."""
    profile = _get_profile(name, profiles_dir)
    if not profile.directory.is_dir():
        raise TtsError(f"profile not found: {name}")
    for path in (profile.ref_audio, profile.ref_text_path):
        if not path.is_file():
            raise TtsError(f"profile {name} is missing {path.name}")
    profile.read_ref_text()
    return profile


def list_profiles(profiles_dir: Path) -> list[str]:
    """Return the sorted profile names, ignoring hidden and temp directories."""
    if not profiles_dir.is_dir():
        return []
    return sorted(
        path.name
        for path in profiles_dir.iterdir()
        if path.is_dir() and _NAME.fullmatch(path.name)
    )
