#!/usr/bin/env python3
"""What a file in `dist/` is, from its name: where the print edition is named once.

Two editions of one book write their outputs under different names, and every reader
that had to tell them apart decided for itself what made a name "the print edition" —
the artifact block, the comparison report and the stability gate each spelled `-print`
once. The answer lives here, so a name that merely carries the word
(`printer-preview.pdf`) is a standard PDF everywhere.
"""

from __future__ import annotations

import os

PRINT_SUFFIX = "-print"
"""What the renderer appends to the print edition's name: `<book>-print.pdf`."""


def _is_print_edition(name: str) -> bool:
    """Whether this name is the print edition the renderer writes."""
    return os.path.basename(name).lower().endswith(f"{PRINT_SUFFIX}.pdf")


def artifact_kind(name: str, kind: str | None = None) -> str:
    """What an artifact is: `md`, `html`, `epub`, `pdf`, or the print edition's `pdf-print`.

    ``kind`` is the measurer's own answer for a file it has already opened; otherwise
    the suffix decides. The print edition is the file written under ``PRINT_SUFFIX``,
    not any file whose name contains the word: which of the two PDFs a reader of `dist/`
    is looking at is a naming fact of this toolchain, not a guess from the content.
    """
    kind = str(kind or os.path.splitext(os.path.basename(name))[1].lstrip(".")).lower()
    if kind != "pdf":
        return kind
    return f"pdf{PRINT_SUFFIX}" if _is_print_edition(name) else "pdf"
