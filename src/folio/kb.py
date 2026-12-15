"""Where Folio keeps its knowledge base (KB).

$FOLIO_PARENT      default ~
  Folio/           the Folio folder, what folio checks and creates
    kb/            the KB
      .folio/      the marker, and Folio's own data for the KB
"""

import os
from enum import Enum
from pathlib import Path

FOLIO_DIR = "Folio"
KB_DIR = "kb"
# A Folio folder is Folio's when its KB holds this folder.
MARKER = ".folio"


class FolioState(Enum):
    READY = "ready"
    MISSING = "missing"
    NOT_FOLIO = "not Folio's"


def folio_home() -> Path:
    """The Folio folder, inside $FOLIO_PARENT, or ~ when unset or empty.
    Raises ValueError if FOLIO_PARENT is a relative path (.env is found
    from any folder, so it would mean a different place in each one) or
    names a home folder that can't be found (~nosuchuser)."""
    value = os.environ.get("FOLIO_PARENT") or "~"
    try:
        parent = Path(value).expanduser()
    except RuntimeError:
        raise ValueError(
            f"FOLIO_PARENT names a home folder that can't be found: {value!r}"
        ) from None
    if not parent.is_absolute():
        raise ValueError(
            f"FOLIO_PARENT must be an absolute path or start with ~, not {value!r}"
        )
    return parent / FOLIO_DIR


def kb_path() -> Path:
    """The KB folder, always kb/ inside the Folio folder."""
    return folio_home() / KB_DIR


def folio_state(home: Path) -> FolioState:
    """What is at the Folio folder's path. Anything there without the
    marker, an empty folder or a file included, is not Folio's."""
    if not home.exists():
        return FolioState.MISSING
    if (home / KB_DIR / MARKER).is_dir():
        return FolioState.READY
    return FolioState.NOT_FOLIO


def create_folio(home: Path) -> None:
    """Create the Folio folder, its KB and the marker, and any missing
    parents. Does nothing if it is ready. Raises ValueError rather than
    write into anything else already at the path."""
    if folio_state(home) == FolioState.NOT_FOLIO:
        raise ValueError(f"{home} exists and is not a Folio folder")
    (home / KB_DIR / MARKER).mkdir(parents=True, exist_ok=True)
