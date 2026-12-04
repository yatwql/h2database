#!/usr/bin/env python3
"""The same figure, drawn as SVG instead of ASCII text.

A picture in this book is generated from measurements (`lib/figurekit.py` draws the
ASCII form). This module is the second renderer of the same drawing: the box-drawing
text goes in, one self-contained SVG comes out. Two renderers, one source — a figure
never exists twice.

Why from the text rather than from a separate model: the ASCII form is what the
manuscript holds and what the reader of the repository can diff, and it already
carries the geometry (rows, columns, box edges, arrows). Rendering it again as vector
text keeps the two forms provably the same picture, and keeps the generator in the
toolchain instead of in a one-off script beside the assets.

Determinism is the contract: no timestamps, no random ids, no external references,
and one text run per uninterrupted string (a `<text>` per character made a figure
35 KB instead of 6 KB — measured on the first two pilot figures).
"""

from __future__ import annotations

import os
import re

# A monospace cell in the output; CJK takes two. Fixed values, not font metrics: the
# picture has to come out the same on every machine.
CELL_WIDTH = 8.4
LINE_HEIGHT = 16
PADDING = 12
FONT_SIZE = 13
FONT_FAMILY = (
    "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Noto Sans Mono CJK SC', monospace"
)
CJK_FROM = 0x2E80
_RUN_RE = re.compile(r"\S+")


def cells(text: str) -> float:
    """Width of a string in cells: CJK counts two, everything else one."""
    return sum(2 if ord(char) >= CJK_FROM else 1 for char in text)


def x_of(line: str, column: int) -> float:
    """Left edge of a column, in pixels, for the line the column sits on."""
    return PADDING + cells(line[:column]) * CELL_WIDTH


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def from_text(body: str) -> str:
    """Render an ASCII block as SVG text. Same rows, same columns, no image bytes."""
    lines = body.rstrip("\n").split("\n")
    width = max((cells(line) for line in lines), default=0)
    box_w = width * CELL_WIDTH + 2 * PADDING
    box_h = len(lines) * LINE_HEIGHT + 2 * PADDING
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'width="{box_w:.0f}" height="{box_h:.0f}" '
        f'viewBox="0 0 {box_w:.0f} {box_h:.0f}">',
        "<desc>Generated from the manuscript figure: one text run per uninterrupted string.</desc>",
        f'<g font-family="{FONT_FAMILY}" font-size="{FONT_SIZE}" fill="#e6edf3">',
    ]
    for row, line in enumerate(lines):
        baseline = PADDING + (row + 1) * LINE_HEIGHT - 4
        for run in _RUN_RE.finditer(line):
            out.append(
                f'<text x="{x_of(line, run.start()):.1f}" y="{baseline}">{_escape(run.group(0))}</text>'
            )
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


def write(body: str, path: str) -> str:
    """Write the SVG for one figure; returns the path. Creates the directory."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    payload = from_text(body)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(payload)
    return path
