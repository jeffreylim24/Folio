"""Getting text out of the files I give Folio."""

from collections.abc import Callable
from pathlib import Path

import docx
from docx.table import Table
from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError


class SourceError(Exception):
    """A file Folio can't read text from. The message says why."""


def _read_plain(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as e:
        raise SourceError(
            f"{path} isn't UTF-8 text; re-save it as UTF-8 and try again"
        ) from e


def _read_docx(path: Path) -> str:
    # python-docx raises a mix of types for a bad file (PackageNotFoundError,
    # KeyError, ValueError, lxml errors), so this one call catches them all.
    try:
        document = docx.Document(str(path))
    except Exception as e:
        raise SourceError(f"{path} isn't a readable Word file") from e
    lines = []
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            lines += [" | ".join(c.text for c in row.cells) for row in block.rows]
        else:
            lines.append(block.text)
    return "\n".join(lines)


def _read_pdf(path: Path) -> str:
    # pypdf opens a password-protected file without complaint and raises
    # only when the pages are read, so the try covers both.
    try:
        reader = PdfReader(path)
        text = "\n".join(page.extract_text() for page in reader.pages)
    except FileNotDecryptedError as e:
        raise SourceError(
            f"{path} is password-protected; save a copy without a password "
            "and try again"
        ) from e
    except PdfReadError as e:  # after its subclass FileNotDecryptedError
        raise SourceError(f"{path} isn't a readable PDF") from e
    if not text.strip():
        raise SourceError(
            f"{path} has no text layer (a scan?); "
            "export it as a PDF with selectable text and try again"
        )
    return text


# Suffix (lower case) -> the reader for that kind of file.
READERS: dict[str, Callable[[Path], str]] = {
    ".txt": _read_plain,
    ".md": _read_plain,
    ".docx": _read_docx,
    ".pdf": _read_pdf,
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
