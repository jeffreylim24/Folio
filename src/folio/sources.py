"""Getting text out of the files I give Folio."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import docx
from docx.table import Table
from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError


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
    # KeyError, ValueError, lxml errors), some only once its content is
    # read, so the try covers both and the catch is broad. Folio opens the
    # file itself, outside the try: given a path, python-docx reports one it
    # can't open as "not found", and extract_text has the better message.
    with path.open("rb") as file:
        try:
            lines = _docx_lines(docx.Document(file))
        except Exception as e:
            raise SourceError(f"{path} isn't a readable Word file") from e
    return "\n".join(lines)


def _docx_lines(container) -> list[str]:
    # A document or a table cell: paragraphs are lines, a table's rows are
    # " | " lines. A cell is read the same way, so a table nested in a cell
    # keeps its text, in order.
    lines = []
    for block in container.iter_inner_content():
        if isinstance(block, Table):
            lines += [
                " | ".join("\n".join(_docx_lines(c)) for c in row.cells)
                for row in block.rows
            ]
        else:
            lines.append(block.text)
    return lines


def _read_pdf(path: Path) -> str:
    # pypdf opens a password-protected file without complaint and raises
    # only when the pages are read, so the try covers both. A damaged file
    # can fail with anything (TypeError, LimitReachedError), not only
    # PdfReadError, so the last catch is broad. As for .docx, Folio opens
    # the file itself, outside the try, so extract_text reports one it
    # can't open.
    with path.open("rb") as file:
        try:
            reader = PdfReader(file)
            text = "\n".join(page.extract_text() for page in reader.pages)
        except FileNotDecryptedError as e:
            raise SourceError(
                f"{path} is password-protected; save a copy without a password "
                "and try again"
            ) from e
        except Exception as e:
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
    Raises SourceError if it isn't a file, Folio can't read its type, or
    the file can't be opened."""
    # The try covers is_file too: it raises for a folder Folio may not
    # look in, or a name that is too long.
    try:
        if not path.is_file():
            raise SourceError(f"No file at {path}")
        reader = READERS.get(path.suffix.lower())
        if reader is None:
            kind = path.suffix or "files without a suffix"
            raise SourceError(f"Folio can't read {kind}: {path}")
        return reader(path)
    except OSError as e:  # e.g. no permission to read it
        raise SourceError(f"Folio can't open {path}: {e.strerror}") from e


@dataclass(frozen=True)
class Attachment:
    """A file and the text read from it, waiting to go to the model. The
    path is resolved, so it is the same however the file was named."""

    path: Path
    text: str

    @property
    def name(self) -> str:
        return self.path.name


# A word: text in matching quotes, or else a run of backslash-escaped and
# non-space characters. Either way a dragged-in path with spaces, such as
# '/Users/me/My CV.pdf' or /Users/me/My\ CV.pdf, stays one word. A closing
# quote must end the word, so the apostrophe in 'Alex's CV.pdf' can't close
# one.
_TOKEN = re.compile(r"""(['"])(?P<quoted>.*?)\1(?=\s|$)|(?P<plain>(?:\\.|[^\s\\])+)""")


def words(text: str) -> list[str]:
    """The words of text, without their quotes or escaping backslashes."""
    words = []
    for m in _TOKEN.finditer(text):
        if m["plain"] is None:
            words.append(m["quoted"])
        else:
            words.append(re.sub(r"\\(.)", r"\1", m["plain"]))
    return words


def _path(word: str) -> Path:
    """The path a word names: ~ and ~user expanded, then made absolute,
    with symlinks, . and .. resolved."""
    try:
        return Path(word).expanduser().resolve()
    except RuntimeError as e:  # ~user, and there's no such user
        raise SourceError(
            f"No home folder for {word}; for your own, start the path with ~/"
        ) from e


def paths_in(text: str) -> list[Path]:
    """The path each word of text names, in order, resolved. Raises
    SourceError for a ~user that doesn't exist."""
    return [_path(word) for word in words(text)]


def read_files(text: str) -> list[Attachment]:
    """Each file named in text, read in order. Every word is a path.
    Raises SourceError if any of them can't be read, so none are returned."""
    return [Attachment(p, extract_text(p)) for p in paths_in(text)]


def with_files(message: str, files: list[Attachment]) -> str:
    """The message, followed by each file's text in a block labelled with
    its name."""
    blocks = [f'\n\n<file name="{f.name}">\n{f.text}\n</file>' for f in files]
    return message + "".join(blocks)
