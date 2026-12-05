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

from lib import _fsutil

# A monospace cell in the output; CJK takes two. Fixed values, not font metrics: the
# picture has to come out the same on every machine.
CELL_WIDTH = 8.4
LINE_HEIGHT = 16
PADDING = 12
FONT_SIZE = 13
# Pinned to the two faces the PDF already embeds (DejaVu Sans Mono for the box
# drawing, Droid Sans Fallback for CJK). A generic stack let Chromium pick a face whose
# program the font weld could not merge — measured: the weld gave up and the artifact
# grew 48%. Naming these two asks the browser to reuse what the print already has.
FONT_FAMILY = "'DejaVu Sans Mono', 'Droid Sans Fallback', monospace"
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


def _num(value: float) -> str:
    """A coordinate with the trailing zeros taken off: `12.0` is `12`.

    Below one decimal is below a pixel at any print resolution, so the precision the
    layout needs is exactly one decimal — the rest is bytes (plan-41 lever B).
    """
    text = f"{value:.1f}"
    return text[:-2] if text.endswith(".0") else text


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
                f'<text x="{_num(x_of(line, run.start()))}" y="{_num(baseline)}">'
                f"{_escape(run.group(0))}</text>"
            )
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


def write(body: str, path: str) -> str:
    """Write the SVG for one figure; returns the path. Creates the directory."""
    payload = from_text(body)
    _fsutil.write_text(path, payload)
    return path


# ── 文字转路径：图里的标签不再依赖字体 ──────────────────────────────────
# A label drawn as `<text>` needs a font at render time, and Chromium embeds one for
# it that the PDF font weld cannot merge — measured: the weld gives up and the artifact
# grows 48%. Drawing the glyph outlines instead makes the figure font-free: the same
# bytes render the same everywhere, and the weld has nothing new to merge.
LATIN_FACE_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/DejaVuSans.ttf",
)
CJK_FACE_CANDIDATES = (
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "/usr/share/fonts/truetype/droid/DroidSansFallback.ttf",
)


def _first_existing(paths) -> str:
    for path in paths:
        if os.path.isfile(path):
            return path
    return ""


def _face(path: str):
    """(glyph set, cmap, units per em, advance reader) for one font, or None."""
    try:
        from fontTools.ttLib import TTFont  # noqa: PLC0415 - optional, imported on use
    except ImportError:
        return None
    try:
        font = TTFont(path, lazy=True)
        units = int(font["head"].unitsPerEm)  # type: ignore[attr-defined]
        return font.getGlyphSet(), font.getBestCmap(), units, font["hmtx"]
    except (OSError, KeyError, ValueError):
        return None


def _run_path(text: str, latin, cjk) -> tuple[str, float]:
    """SVG path data for one run, and the advance in cells it occupies."""
    from fontTools.pens.svgPathPen import SVGPathPen  # noqa: PLC0415 - optional

    parts: list[str] = []
    pen_x = 0.0
    for char in text:
        face = cjk if ord(char) >= CJK_FROM else latin
        if face is None:
            return "", cells(text)
        glyph_set, cmap, units, hmtx = face
        name = cmap.get(ord(char))
        if name is None:
            pen_x += units / 2.0
            continue
        pen = SVGPathPen(glyph_set)
        glyph_set[name].draw(pen)
        command = pen.getCommands()
        if command:
            parts.append(f'<path d="{command}" transform="translate({pen_x:.0f} 0)"/>')
        pen_x += hmtx[name][0] if name in hmtx.metrics else units / 2.0
    return "".join(parts), cells(text)


def from_text_with_paths(body: str) -> str:
    """Render the figure with every label drawn as outlines, not as text."""
    latin = _face(_first_existing(LATIN_FACE_CANDIDATES))
    cjk = _face(_first_existing(CJK_FACE_CANDIDATES))
    lines = body.rstrip("\n").split("\n")
    width = max((cells(line) for line in lines), default=0)
    box_w = width * CELL_WIDTH + 2 * PADDING
    box_h = len(lines) * LINE_HEIGHT + 2 * PADDING
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'width="{box_w:.0f}" height="{box_h:.0f}" '
        f'viewBox="0 0 {box_w:.0f} {box_h:.0f}">',
        "<desc>Generated from the manuscript figure: labels are outlines, no font required.</desc>",
        '<g fill="#e6edf3">',
    ]
    for row, line in enumerate(lines):
        baseline = PADDING + (row + 1) * LINE_HEIGHT - 4
        for run in _RUN_RE.finditer(line):
            data, _advance = _run_path(run.group(0), latin, cjk)
            if not data:
                continue
            scale = FONT_SIZE / (latin[2] if latin else 2048)
            out.append(
                f'<g transform="translate({x_of(line, run.start()):.1f} {baseline}) '
                f'scale({scale:.5f} -{scale:.5f})">{data}</g>'
            )
    out.append("</g></svg>")
    return "\n".join(out) + "\n"
