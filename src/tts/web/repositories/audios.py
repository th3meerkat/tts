"""Generated audio files and their JSON sidecars under out/."""

import json
import os
import wave
from datetime import datetime
from pathlib import Path

from tts.errors import TtsError
from tts.files import write_text_atomically
from tts.pipeline import STAMP_FORMAT, numbered
from tts.wavfile import is_wav
from tts.web.models import AudioEntry
from tts.web.paths import resolve_inside


def _wav_duration(path: Path) -> float | None:
    """Return the duration from a WAV header, or None if unreadable."""
    try:
        with wave.open(str(path), "rb") as wav:
            return wav.getnframes() / wav.getframerate()
    except (OSError, EOFError, wave.Error, ZeroDivisionError):
        return None


def sidecar_path(audio: Path) -> Path:
    """Return the JSON sidecar that belongs to an audio file."""
    return audio.with_suffix(".json")


class AudioRepository:
    """Access the WAV files under one output directory."""

    def __init__(self, out_dir: Path) -> None:
        """Use out_dir as the storage root."""
        self._root = out_dir

    def _relative(self, path: Path) -> str:
        """Return a path relative to the root, in POSIX form."""
        return path.resolve().relative_to(self._root.resolve()).as_posix()

    def entries(self) -> list[AudioEntry]:
        """List every visible WAV under the root, newest first."""
        if not self._root.is_dir():
            return []
        found = []
        for directory, folders, files in os.walk(self._root):
            folders[:] = [name for name in folders if not name.startswith(".")]
            for name in files:
                path = Path(directory) / name
                if name.startswith(".") or not is_wav(path):
                    continue
                # Skip symlinks that point outside the root.
                if resolve_inside(self._root, path.relative_to(self._root).as_posix()):
                    found.append(path)
        entries = [self.entry(path) for path in found]
        return sorted(entries, key=lambda e: (e.modified, e.path), reverse=True)

    def entry(self, path: Path) -> AudioEntry:
        """Describe one WAV file."""
        relative = self._relative(path)
        stat = path.stat()
        folder = relative.rpartition("/")[0]
        return AudioEntry(
            path=relative,
            folder=folder,
            name=path.name,
            size=stat.st_size,
            duration=_wav_duration(path),
            modified=datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(),
            meta=self.read_sidecar(path),
        )

    def resolve(self, relative: str) -> Path:
        """Return an existing WAV file under the root, or raise."""
        resolved = resolve_inside(self._root, relative)
        # Hidden files are temporary outputs that may still be half written.
        hidden = any(part.startswith(".") for part in Path(relative).parts)
        if resolved is None or hidden or not is_wav(resolved):
            raise TtsError(
                f"invalid audio path: {relative!r}", "invalid_path", {"path": relative}
            )
        if not resolved.is_file():
            raise TtsError(
                f"audio file not found: {relative}",
                "audio_file_not_found",
                {"path": relative},
            )
        return resolved

    def relative(self, path: Path) -> str:
        """Return the POSIX path of a file relative to the root."""
        return self._relative(path)

    def new_output(self, profile: str, speaker: str | None) -> Path:
        """Return a free `<profile>-<stamp>[-<speaker>][-N].wav` path."""
        self._root.mkdir(parents=True, exist_ok=True)
        base = f"{profile}-{datetime.now().strftime(STAMP_FORMAT)}"
        if speaker:
            base += f"-{speaker}"
        for name in numbered(base):
            path = self._root / f"{name}.wav"
            if not path.exists() and not sidecar_path(path).exists():
                return path
        raise AssertionError("unreachable: numbered() never ends")

    def read_sidecar(self, audio: Path) -> dict | None:
        """Return the sidecar of an audio file, or None."""
        try:
            data = json.loads(sidecar_path(audio).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def write_sidecar(self, audio: Path, data: dict) -> None:
        """Write the sidecar of an audio file atomically."""
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        write_text_atomically(sidecar_path(audio), text)

    def remove_sidecar(self, audio: Path) -> None:
        """Delete the sidecar of an audio file, if any."""
        sidecar_path(audio).unlink(missing_ok=True)
