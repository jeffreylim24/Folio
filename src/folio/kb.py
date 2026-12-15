"""Where Folio keeps its knowledge base (KB)."""

import os
from enum import Enum
from pathlib import Path

# A folder is a KB when it holds this folder. It also holds Folio's own
# data for the KB.
MARKER = ".folio"


class KbState(Enum):
    READY = "ready"
    MISSING = "missing"
    EMPTY = "empty"
    NOT_A_KB = "not a KB"


def folio_home() -> Path:
    """The Folio folder: $FOLIO_HOME, or ~/Folio when unset or empty."""
    return Path(os.environ.get("FOLIO_HOME") or "~/Folio").expanduser()


def kb_path() -> Path:
    """The KB folder, always kb/ inside the Folio folder."""
    return folio_home() / "kb"


def kb_state(path: Path) -> KbState:
    """What is at the KB path. A file, or a folder with content but no
    marker, is not a KB."""
    if not path.exists():
        return KbState.MISSING
    if not path.is_dir():
        return KbState.NOT_A_KB
    if (path / MARKER).is_dir():
        return KbState.READY
    if not any(path.iterdir()):
        return KbState.EMPTY
    return KbState.NOT_A_KB


def create_kb(path: Path) -> None:
    """Make path a KB, creating it and its parents if missing. Raises
    ValueError rather than write into a folder Folio does not own."""
    if kb_state(path) == KbState.NOT_A_KB:
        raise ValueError(f"{path} exists and is not a Folio knowledge base")
    (path / MARKER).mkdir(parents=True, exist_ok=True)
