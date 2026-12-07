"""Atomic file writing shared by every module that produces files."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def atomic_path(dest: Path) -> Iterator[Path]:
    """Yield a hidden temp sibling that replaces dest on success, or is deleted.

    The temp name is `.<stem>.<pid>.tmp<suffix>`, so a reader never sees a
    partial file under the final name.
    """
    temp = dest.with_name(f".{dest.stem}.{os.getpid()}.tmp{dest.suffix}")
    try:
        yield temp
        os.replace(temp, dest)
    finally:
        temp.unlink(missing_ok=True)


def write_text_atomically(dest: Path, text: str) -> None:
    """Replace a UTF-8 text file atomically."""
    with atomic_path(dest) as temp:
        temp.write_text(text, encoding="utf-8")
