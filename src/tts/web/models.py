"""Request bodies (pydantic) and entities (dataclasses) of the web API."""

from dataclasses import asdict, dataclass, field
from typing import Any

from pydantic import BaseModel, StrictInt, StrictStr

JOB_RUNNING, JOB_DONE, JOB_ERROR = "running", "done", "error"


class TranscriptUpdate(BaseModel):
    """Body of PUT /api/profiles/{name}/transcript."""

    text: StrictStr


class GenerateRequest(BaseModel):
    """Body of POST /api/generate."""

    profile: StrictStr
    text: StrictStr
    speaker: StrictStr | None = None
    seed: StrictInt | None = None


class TransformRequest(BaseModel):
    """Body of POST /api/transform."""

    path: StrictStr
    speaker: StrictStr


@dataclass
class ProfileSummary:
    """A profile as listed by the API."""

    name: str
    ref_text: str | None
    duration: float | None
    source_name: str | None
    created_at: str | None


@dataclass
class AudioEntry:
    """A WAV file under out/ as listed by the API."""

    path: str
    folder: str
    name: str
    size: int
    duration: float | None
    modified: str
    meta: dict | None


@dataclass
class Job:
    """A background task and its outcome."""

    id: str
    kind: str
    started_at: str
    status: str = JOB_RUNNING
    finished_at: str | None = None
    result: Any = None
    error: dict | None = None
    profile: str | None = field(default=None, repr=False)  # internal lock

    def to_dict(self) -> dict:
        """Return the public representation (without internal fields)."""
        data = asdict(self)
        del data["profile"]
        return data
