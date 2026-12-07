"""Profiles on disk, as seen by the web server."""

import shutil
from collections.abc import Callable
from pathlib import Path, PurePath

from tts.errors import TtsError
from tts.files import write_text_atomically
from tts.profiles import (
    Profile,
    create_profile,
    ensure_absent,
    find_profile,
    get_profile,
    list_profiles,
    load_profile,
)
from tts.web.models import ProfileSummary


class ProfileRepository:
    """Read and write the profiles under one directory."""

    def __init__(self, profiles_dir: Path) -> None:
        """Use profiles_dir as the storage root."""
        self._root = profiles_dir

    def summaries(self) -> list[ProfileSummary]:
        """Return every profile, sorted by name."""
        return [self.summary(name) for name in list_profiles(self._root)]

    def summary(self, name: str) -> ProfileSummary:
        """Describe a profile, tolerating missing or broken files."""
        profile = find_profile(name, self._root)
        metadata = profile.read_metadata() or {}
        try:
            ref_text = profile.read_ref_text()
        except (TtsError, OSError):
            ref_text = None
        source = metadata.get("source")
        return ProfileSummary(
            name=name,
            ref_text=ref_text,
            duration=metadata.get("duration"),
            source_name=PurePath(source).name if isinstance(source, str) else None,
            created_at=metadata.get("created_at"),
        )

    def ensure_new(self, name: str) -> None:
        """Reject an invalid or already used name."""
        ensure_absent(get_profile(name, self._root))

    def load(self, name: str) -> Profile:
        """Return a usable profile."""
        return load_profile(name, self._root)

    def create(
        self,
        name: str,
        audio: Path,
        start: float | None,
        end: float | None,
        transcriber: Callable[[Path], str],
        source_name: str,
    ) -> ProfileSummary:
        """Create a new profile from an audio file."""
        create_profile(
            name, audio, start, end, self._root, False, transcriber, source_name
        )
        return self.summary(name)

    def write_transcript(self, name: str, text: str) -> ProfileSummary:
        """Replace the transcript of an existing profile."""
        profile = find_profile(name, self._root)
        write_text_atomically(profile.ref_text_path, text.strip() + "\n")
        return self.summary(name)

    def delete(self, name: str) -> None:
        """Remove a profile directory (or only the link, if it is a symlink)."""
        directory = find_profile(name, self._root).directory
        if directory.is_symlink():
            directory.unlink()
        else:
            shutil.rmtree(directory)
