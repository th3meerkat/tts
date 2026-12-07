"""Lifetime of the speech models: lazy loading and idle unloading."""

import gc
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from tts.synth import Synthesizer

IDLE_SECONDS = 120
CHECK_INTERVAL = 1.0


def release_mlx_memory() -> None:
    """Free unreferenced objects and the MLX buffer cache."""
    import mlx.core as mx  # heavy, so imported lazily

    gc.collect()
    mx.clear_cache()


class ModelManager:
    """Keep S2-Pro loaded while in use and never together with Whisper."""

    def __init__(
        self,
        synthesizer_factory: Callable[[], Synthesizer] = Synthesizer,
        transcriber: Callable[[Path], str] | None = None,
        idle_seconds: float = IDLE_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        release_memory: Callable[[], None] = release_mlx_memory,
        check_interval: float = CHECK_INTERVAL,
    ) -> None:
        """Configure the manager; nothing is loaded yet."""
        self._factory = synthesizer_factory
        self._transcriber = transcriber
        self._idle_seconds = idle_seconds
        self._clock = clock
        self._release_memory = release_memory
        self.check_interval = check_interval
        self._lock = threading.Lock()
        self._synthesizer: Synthesizer | None = None
        self._users = 0
        self._last_used = 0.0
        self._stop = threading.Event()
        self._watcher: threading.Thread | None = None

    @property
    def model_loaded(self) -> bool:
        """Tell whether S2-Pro is in memory."""
        return self._synthesizer is not None

    def idle_seconds_left(self) -> float | None:
        """Return the seconds until the model unloads, or None if not loaded."""
        with self._lock:
            if self._synthesizer is None:
                return None
            if self._users:
                return self._idle_seconds
            elapsed = self._clock() - self._last_used
            return max(0.0, self._idle_seconds - elapsed)

    @contextmanager
    def synthesizer(self) -> Iterator[Synthesizer]:
        """Yield the loaded S2-Pro model, loading it on first use."""
        with self._lock:
            self._users += 1
            synthesizer = self._synthesizer
        try:
            if synthesizer is None:
                # Loading is slow, so it happens outside the lock; the user
                # count already protects the model from the idle check.
                synthesizer = self._factory()
                with self._lock:
                    self._synthesizer = synthesizer
            yield synthesizer
        finally:
            with self._lock:
                self._users -= 1
                self._last_used = self._clock()

    def transcribe(self, path: Path) -> str:
        """Run Whisper after unloading S2-Pro, then free Whisper's memory."""
        self.unload()
        try:
            return self._transcriber(path)
        finally:
            self._release_memory()

    def unload(self) -> bool:
        """Drop S2-Pro if it is loaded and unused; return whether it was."""
        with self._lock:
            if self._synthesizer is None or self._users:
                return False
            self._synthesizer = None
        self._release_memory()
        return True

    def check_idle(self) -> bool:
        """Unload S2-Pro if it has been idle long enough; return whether it did."""
        with self._lock:
            idle = self._synthesizer is not None and not self._users
            expired = idle and self._clock() - self._last_used >= self._idle_seconds
        return expired and self.unload()

    def start_watching(self) -> None:
        """Start the background thread that unloads an idle model."""
        self._stop.clear()
        self._watcher = threading.Thread(
            target=self._watch, name="model-idle-watcher", daemon=True
        )
        self._watcher.start()

    def _watch(self) -> None:
        """Check for idleness until stopped."""
        while not self._stop.wait(self.check_interval):
            self.check_idle()

    def stop_watching(self) -> None:
        """Stop the background thread."""
        self._stop.set()
        if self._watcher is not None:
            self._watcher.join()
