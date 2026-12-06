#!/usr/bin/env python3
"""One figure source per figure: the image line, or the ASCII fallback behind it.

A picture may carry both forms. `[toolchain] diagram_form` (and `book.toml [book]
diagram_form` above it) decides which one reaches the merged document, so a reader
that cannot take SVG is answered by one key instead of a re-edit of every figure.

The rule lives here rather than in the renderer because the structure gate has to
count the same lines the renderer would emit: `audit` may not import `render`, and
both need this.
"""

from __future__ import annotations

from lib import _mdutil

# What counts as a picture figure is one rule, in `_mdutil`: the renderer and the
# diagram gate read it from there.
IMAGE_FIGURE_RE = _mdutil.IMAGE_FIGURE_RE
CAPTION_RE = _mdutil.FIGURE_CAPTION_RE
ASCII_MARK = "<!-- ascii-fallback -->"


def _ascii_only(text: str) -> tuple[str, dict[str, int]]:
    """`ascii` form: no picture line survives, and nothing else is touched.

    Pairing a picture with "its" fence is only needed when choosing *between* the two —
    and that is where the switch kept failing: a caption run shares one drawing, the
    picture's own fence is therefore behind another caption, and the image stayed. In
    ascii form the answer is simpler and always faithful: drop the picture line and its
    marker, keep every other line, and let the fence (wherever it is) be the figure.
    """
    lines = text.split("\n")
    out: list[str] = []
    counts = {"images": 0, "fallbacks": 0, "without_fallback": 0}
    for line in lines:
        if IMAGE_FIGURE_RE.match(line):
            counts["images"] += 1
            continue
        if line.strip() == ASCII_MARK:
            continue
        out.append(line)
    return "\n".join(out), counts


def apply_diagram_form(text: str, form: str) -> tuple[str, dict[str, int]]:
    """Keep one figure source per figure; returns (text, counts).

    `ascii` drops the image line and the marker (the fence stays); `image` drops the
    marker and the fence (the image stays). A picture with no fallback is kept and
    counted: refusing to render it would be a worse answer than rendering what the
    book has.
    """
    if form == "ascii":
        return _ascii_only(text)
    lines = text.split("\n")
    out: list[str] = []
    counts = {"images": 0, "fallbacks": 0, "without_fallback": 0}
    index = 0
    while index < len(lines):
        line = lines[index]
        if IMAGE_FIGURE_RE.match(line):
            counts["images"] += 1
            fallback_start = index + 1
            if fallback_start < len(lines) and lines[fallback_start].strip() == ASCII_MARK:
                fallback_start += 1
            fence_end = _fence_end(lines, fallback_start)
            if fence_end is None:
                # the fence may sit behind a lead-in paragraph: look for it, stopping at
                # the next caption, so the switch still works on a manuscript whose
                # prose was rearranged after the picture was drawn
                probe = fallback_start
                while probe < len(lines) and probe - fallback_start < 200:
                    if CAPTION_RE.match(lines[probe].strip()):
                        break
                    if lines[probe].lstrip().startswith("```"):
                        fence_end = _fence_end(lines, probe)
                        break
                    probe += 1
            if fence_end is not None:
                counts["fallbacks"] += 1
                if form == "ascii":
                    for keep in lines[index + 1 : fence_end]:
                        if keep.strip() != ASCII_MARK:
                            out.append(keep)
                else:
                    out.append(line)
                index = fence_end
                continue
            if form == "ascii":
                counts["without_fallback"] += 1
            out.append(line)
            index += 1
            continue
        out.append(line)
        index += 1
    return "\n".join(out), counts


def _fence_end(lines: list[str], start: int) -> int | None:
    """Index just past the fenced block that begins at `start`, or None.

    Blank lines between the marker and the fence are skipped: a rewritten figure often
    leaves one, and treating that as "no fallback" kept the image in `ascii` form —
    the same content, twice the bytes (measured: 206 images shipped in ascii mode).
    """
    while start < len(lines) and not lines[start].strip():
        start += 1
    if start >= len(lines) or not lines[start].lstrip().startswith("```"):
        return None
    fence = lines[start].lstrip()[:3]
    for index in range(start + 1, len(lines)):
        if lines[index].lstrip().startswith(fence):
            return index + 1
    return None
