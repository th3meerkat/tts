"""Containment checks for client-supplied relative paths."""

from pathlib import Path, PurePosixPath


def resolve_inside(root: Path, relative: str) -> Path | None:
    """Resolve a relative POSIX path under root, or None if it escapes.

    Absolute paths, backslashes and `..` components are rejected outright;
    symlinks are resolved before checking containment.
    """
    pure = PurePosixPath(relative)
    if not relative or "\\" in relative or pure.is_absolute() or ".." in pure.parts:
        return None
    resolved = (root / pure).resolve()
    return resolved if resolved.is_relative_to(root.resolve()) else None
