"""Where Folio keeps its knowledge base (KB)."""

import os
from pathlib import Path


def folio_home() -> Path:
    """The Folio folder: $FOLIO_HOME, or ~/Folio when unset or empty."""
    return Path(os.environ.get("FOLIO_HOME") or "~/Folio").expanduser()


def kb_path() -> Path:
    """The KB folder, always kb/ inside the Folio folder."""
    return folio_home() / "kb"
