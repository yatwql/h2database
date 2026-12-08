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


# 参照印刷技术书的图形语言（白底、近黑文字、灰色框线、单一冷色强调，虚线表示辅助关系）：
# 颜色用来区分语义层次，不是用来装饰；框只在承载分组时出现，文字永远最高对比。
INK = "#1f2328"  # 文字与主线条
FRAME = "#6e7781"  # 结构框线，弱于文字
ACCENT = "#2f6f9f"  # 单一强调色：关键节点/主路径
MUTED = "#8c959f"  # 辅助连线（虚线）
FILL = "#f6f8fa"  # 分组底色，白纸上仍可分辨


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
        f'<g font-family="{FONT_FAMILY}" font-size="{FONT_SIZE}" fill="{INK}">',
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


# ── 结构重画：把能推出来的形状画成框与箭头 ─────────────────────────────
# A vectorised copy of the ASCII costs 6–25 KB because every string run is an element.
# Three shapes can be derived from the text instead — a tree from its indentation, a
# stack of boxes from its frame characters, a chain from its arrows — and each comes
# out at 2–3 KB. Anything else stays vectorised: a script that pretends to draw free
# art is worse than one that admits it cannot.
TREE_RE = re.compile(r"^\s*[\u2502\u2503 ]*[\u251c\u2514]\u2500{2,}\s*(.+)$")
BOX_RE = re.compile(r"^\s*\u250c[\u2500\u252c]+\u2510")
ARROW_CHARS = "\u2192\u25b6\u25bc\u21d2"

STRUCT_K = 60  # fixed cost of an `svg` wrapper + `<g>` per picture
STRUCT_PER = 90  # bytes per element (rect/text/line), measured on three redrawn files


def classify_shape(body: str) -> str:
    """`tree`, `layered`, `flow` or `free`: what this ASCII block is a picture of."""
    lines = body.rstrip("\n").split("\n")
    tree = sum(1 for line in lines if TREE_RE.match(line))
    boxes = sum(1 for line in lines if BOX_RE.match(line))
    arrows = sum(body.count(char) for char in ARROW_CHARS) + body.count("-->")
    if tree >= 3:
        return "tree"
    if boxes >= 2 and arrows >= 1:
        return "layered"
    if boxes < 2 and arrows >= 2:
        return "flow"
    return "free"


def structural_elements(body: str, shape: str) -> int:
    """How many elements the structural picture would need; 0 when it cannot be drawn."""
    lines = body.rstrip("\n").split("\n")
    if shape == "tree":
        return sum(1 for line in lines if TREE_RE.match(line)) * 2  # node + its connector
    if shape == "layered":
        boxes = sum(1 for line in lines if BOX_RE.match(line))
        return boxes * 2 + boxes  # box + label + arrow
    if shape == "flow":
        segments = re.split(r"\u2192|\u25b6|\u25bc|-->", body)
        nodes = [part for part in segments if part.strip()]
        return len(nodes) * 2
    return 0


def text_coverage(body: str) -> float:
    """Share of the fence's own words a structural drawing would keep.

    The structural renderers read a tree's labels or a stack's titles; the ASCII also
    carries field lists, method names and side notes. A picture that drops them is worse
    than the text it replaces — measured once on 图 1-3/1-4, where whole annotation
    columns vanished. Anything under `MIN_COVERAGE` stays vectorised: fewer bytes is
    never worth losing the content.
    """
    words = [part for part in re.split(r"[^\w\u4e00-\u9fff]+", body) if len(part) > 1]
    if not words:
        return 1.0
    structural = structural_from_text(body)
    if not structural:
        return 0.0
    kept = sum(1 for word in words if word in structural)
    return kept / len(words)


MIN_COVERAGE = 0.98  # 允许的漏字上限：结构图只在该图几乎逐字保留时才用


def structural_bytes(body: str, shape: str) -> int:
    """Expected size of the structural picture, from its element count."""
    return STRUCT_K + STRUCT_PER * structural_elements(body, shape)


def structural_from_text(body: str) -> str:
    """A structural SVG for a tree, a boxed stack or a chain; '' for anything else.

    The three shapes cover most diagrams in a source-analysis book, and deriving them
    removes the per-run `<text>` elements that make the vectorised form expensive.
    """
    shape = classify_shape(body)
    if shape == "free":
        return ""
    lines = body.rstrip("\n").split("\n")
    parts: list[str] = []
    if shape == "tree":
        parts.extend(_tree_parts(lines))
    elif shape == "layered":
        parts.extend(_layered_parts(lines))
    else:
        parts.extend(_flow_parts(lines))
    if not parts:
        return ""
    height = 40 + 26 * len(parts)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" width="720" height="{height}" '
        f'viewBox="0 0 720 {height}">\n<desc>Generated from the manuscript figure: '
        f"structural {shape}.</desc>\n<g {_group_attrs()}>\n"
        + "\n".join(parts)
        + "\n</g>\n</svg>\n"
    )


def _group_attrs() -> str:
    return f'font-family="{FONT_FAMILY}" font-size="{FONT_SIZE}" fill="#1f2328"'


def _tree_parts(lines: list[str]) -> list[str]:
    parts: list[str] = []
    row = 0
    for line in lines:
        match = TREE_RE.match(line)
        if not match:
            continue
        depth = (line.index(next(ch for ch in line if ch in "\u251c\u2514")) // 3) + 1
        x = 20 + depth * 28
        y = 24 + row * 26
        label = _escape(match.group(1).strip()[:46])
        parts.append(
            f'<rect x="{x}" y="{y - 14}" width="{min(700 - x, 8 * len(label) + 16)}" height="20" rx="4" fill="{FILL}" stroke="{FRAME}" stroke-width="1.2"/>'
        )
        parts.append(f'<text x="{x + 8}" y="{y}">{label}</text>')
        row += 1
    return parts


def _layered_parts(lines: list[str]) -> list[str]:
    parts: list[str] = []
    for index, line in enumerate(lines):
        if not BOX_RE.match(line):
            continue
        label = ""
        for follow in lines[index + 1 : index + 3]:
            inner = follow.strip("\u2502\u2503 ").strip()
            if inner:
                label = _escape(inner[:46])
                break
        y = 20 + index * 12
        parts.append(
            f'<rect x="20" y="{y}" width="680" height="34" rx="6" fill="{FILL}" stroke="{FRAME}" stroke-width="1.2"/>'
        )
        parts.append(f'<text x="32" y="{y + 22}">{label}</text>')
    return parts


def _flow_parts(lines: list[str]) -> list[str]:
    nodes = [
        part.strip()
        for part in re.split(r"\u2192|\u25b6|\u25bc|-->", " ".join(lines))
        if part.strip()
    ]
    parts: list[str] = []
    for index, node in enumerate(nodes):
        x = 20 + index * 150
        parts.append(
            f'<rect x="{x}" y="30" width="130" height="34" rx="6" fill="{FILL}" stroke="{ACCENT}" stroke-width="1.6"/>'
        )
        parts.append(f'<text x="{x + 8}" y="52">{_escape(node[:16])}</text>')
        if index:
            parts.append(
                f'<line x1="{x - 20}" y1="47" x2="{x - 4}" y2="47" stroke="{ACCENT}" stroke-width="1.6"/>'
            )
    return parts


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
        f'<g fill="{INK}">',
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
