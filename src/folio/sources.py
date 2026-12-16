"""Getting text out of the files I give Folio."""

from collections.abc import Callable
from pathlib import Path


class SourceError(Exception):
    """A file Folio can't read text from. The message says why."""


def _read_plain(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as e:
        raise SourceError(
            f"{path} isn't UTF-8 text; re-save it as UTF-8 and try again"
        ) from e


# Suffix (lower case) -> the reader for that kind of file.
READERS: dict[str, Callable[[Path], str]] = {
    ".txt": _read_plain,
    ".md": _read_plain,
}


def extract_text(path: Path) -> str:
    """The text of the file at path, read by the reader for its suffix.
    Raises SourceError if it isn't a file or Folio can't read its type."""
    if not path.is_file():
        raise SourceError(f"No file at {path}")
    reader = READERS.get(path.suffix.lower())
    if reader is None:
        kind = path.suffix or "files without a suffix"
        raise SourceError(f"Folio can't read {kind}: {path}")
    return reader(path)
