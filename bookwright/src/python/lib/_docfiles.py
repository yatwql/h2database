"""The document set the document gates judge.

`audit/doc_drift.py` and `audit/traces.py` judge the same markdown, and each used to
carry this function verbatim. They are siblings — neither may import the other
(technical.md §2.3) — so the shared answer lives here, in the layer both import.

`docs/archive/` is history: an archived ledger keeps the wording of the version it
describes, so its phase labels and version numbers are facts about that version, not
traces in the live documents.

The document tree is read from the book in force at call time, not the one that was in
force when this module was imported: a process that switches books (the test fixture, the
TUI) goes on calling `doc_files()`, and a binding made at import would answer for a tree
that may no longer exist.
"""

from __future__ import annotations

import glob
import os

from lib._lazy import config as _config


def doc_files() -> list[str]:
    """Documentation and repository-level guides (manuscript and dist are content)."""
    cfg = _config.current()  # the active book, re-resolved per call
    archive = os.path.join(cfg.docs_dir, "archive") + os.sep
    files = glob.glob(os.path.join(cfg.docs_dir, "**", "*.md"), recursive=True)
    files.append(os.path.join(cfg.root, "README.md"))
    files.append(os.path.join(cfg.root, "CLAUDE.md"))
    return sorted(
        {
            os.path.normpath(p)
            for p in files
            if os.path.isfile(p) and not os.path.normpath(p).startswith(archive)
        }
    )
