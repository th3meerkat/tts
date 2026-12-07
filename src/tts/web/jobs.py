"""Background jobs, one at a time."""

import logging
import threading
import uuid
from collections import OrderedDict
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from tts.errors import TtsError
from tts.web.errors import error_payload
from tts.web.models import JOB_DONE, JOB_ERROR, Job

logger = logging.getLogger(__name__)

HISTORY_SIZE = 20


def _now() -> str:
    """Return the current UTC time in ISO format."""
    return datetime.now(UTC).isoformat()


class JobManager:
    """Run at most one job in a background thread and remember recent ones."""

    def __init__(self, history: int = HISTORY_SIZE) -> None:
        """Create an idle manager that keeps `history` finished jobs."""
        self._history = history
        self._lock = threading.Lock()
        self._current: Job | None = None
        self._thread: threading.Thread | None = None
        self._finished: OrderedDict[str, Job] = OrderedDict()

    def ensure_idle(self) -> None:
        """Raise `busy` if a job is running."""
        with self._lock:
            self._ensure_idle_locked()

    def _ensure_idle_locked(self) -> None:
        """Raise `busy` if a job is running; the lock must be held."""
        if self._current is not None:
            raise TtsError(
                "another job is running",
                "busy",
                {"job_id": self._current.id, "kind": self._current.kind},
            )

    def start(
        self, kind: str, work: Callable[[], Any], profile: str | None = None
    ) -> Job:
        """Start `work` in the background; `profile` marks it as in use."""
        with self._lock:
            self._ensure_idle_locked()
            job = Job(id=uuid.uuid4().hex, kind=kind, started_at=_now())
            job.profile = profile
            self._current = job
            self._thread = threading.Thread(
                target=self._run, args=(job, work), name=f"job-{kind}", daemon=True
            )
            self._thread.start()
            return job

    def _run(self, job: Job, work: Callable[[], Any]) -> None:
        """Execute a job and record its outcome."""
        try:
            result, error = work(), None
        except TtsError as caught:
            result, error = None, error_payload(caught)
        except Exception:
            logger.exception("job %s (%s) failed unexpectedly", job.id, job.kind)
            unexpected = TtsError("unexpected server error", "internal_error")
            result, error = None, error_payload(unexpected)
        with self._lock:
            job.result, job.error = result, error
            job.status = JOB_ERROR if error else JOB_DONE
            job.finished_at = _now()
            self._finished[job.id] = job
            while len(self._finished) > self._history:
                self._finished.popitem(last=False)
            self._current = None

    def current(self) -> Job | None:
        """Return the running job, if any."""
        return self._current

    def get(self, job_id: str) -> Job:
        """Return a running or recently finished job."""
        with self._lock:
            current = self._current
            if current is not None and current.id == job_id:
                return current
            if job_id in self._finished:
                return self._finished[job_id]
        raise TtsError(f"job not found: {job_id}", "job_not_found", {"id": job_id})

    def uses_profile(self, name: str) -> bool:
        """Tell whether the running job works on a profile."""
        current = self._current
        return current is not None and current.profile == name

    def wait(self, timeout: float | None = None) -> bool:
        """Wait for the running job to finish; return False on timeout."""
        thread = self._thread
        if thread is not None:
            thread.join(timeout)
        return self._current is None
