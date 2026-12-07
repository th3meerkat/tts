"""Speech generation steps used by the web server."""

import tempfile
from collections.abc import Iterator
from pathlib import Path

from tts.errors import TtsError
from tts.profiles import Profile
from tts.speakers import SPEAKERS, transform
from tts.synth import Synthesizer

ALL_SPEAKERS = "all"
STAMP_FORMAT = "%Y%m%d-%H%M%S"  # local time, sortable


def speak(
    synthesizer: Synthesizer,
    profile: Profile,
    text: str,
    seed: int,
    speaker: str | None,
    dest: Path,
) -> float:
    """Synthesize text into dest, transforming the speaker if one is given.

    With a speaker, the raw synthesis goes to a temp file that is always
    deleted, so a failure leaves no output. Returns the output duration.
    """
    if speaker is None:
        return synthesizer.synthesize(profile, text, seed, dest)
    with tempfile.TemporaryDirectory(prefix="tts-") as temp:
        raw = Path(temp) / "raw.wav"
        synthesizer.synthesize(profile, text, seed, raw)
        return transform(raw, dest, speaker)


def resolve_speakers(speaker: str) -> list[str]:
    """Expand a speaker name, or ALL_SPEAKERS, into a list of speakers."""
    if speaker == ALL_SPEAKERS:
        return list(SPEAKERS)
    if speaker not in SPEAKERS:
        raise TtsError(
            f"unknown speaker: {speaker} (use {', '.join(SPEAKERS)} or {ALL_SPEAKERS})",
            "unknown_speaker",
            {"speaker": speaker},
        )
    return [speaker]


def variant_path(source: Path, directory: Path, speaker: str) -> Path:
    """Return the path of a speaker variant: `<directory>/<stem>-<speaker>.wav`."""
    return directory / f"{source.stem}-{speaker}.wav"


def numbered(base: str) -> Iterator[str]:
    """Yield base, base-2, base-3... to pick a name that is not taken."""
    yield base
    suffix = 2
    while True:
        yield f"{base}-{suffix}"
        suffix += 1
