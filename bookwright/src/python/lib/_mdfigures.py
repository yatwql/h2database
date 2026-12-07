#!/usr/bin/env python3
"""One figure source per figure: the image line, or the ASCII fallback behind it.

A picture may carry both forms. `[toolchain] diagram_form` (and `book.toml [book]
diagram_form` above it) decides which one reaches the merged document, so a reader
that cannot take SVG is answered by one key instead of a re-edit of every figure.

The rule lives here rather than in the renderer because the structure gate has to
count the same lines the renderer would emit: `audit` may not import `render`, and
both need this. It also says which fence a caption owns and what the provenance row of
a figure reads, so a writer and a gate cannot disagree about either.
"""

from __future__ import annotations

import re

from lib import _mdutil

# What counts as a picture figure is one rule, in `_mdutil`: the renderer and the
# diagram gate read it from there.
IMAGE_FIGURE_RE = _mdutil.IMAGE_FIGURE_RE
CAPTION_RE = _mdutil.FIGURE_CAPTION_RE
ASCII_MARK = "<!-- ascii-fallback -->"

# A figure's provenance line, `<!-- 源：pkg/Type.java:1234-1290 -->`: the source range the
# drawing renders. The figure gate judges it and the asset writer emits it, so the shape
# has one home — here, beside the other lines a figure is made of.
SOURCE_TAG_RE = re.compile(
    r"<!--\s*源\s*[:：]\s*(?P<path>[^\s:：]+?):(?P<start>\d+)-(?P<end>\d+)\s*-->"
)
# The word an `省略：…` line starts with: an omission someone decided, not one to invent.
OMISSION_MARK = "省略"

# How many content lines a caption may own before its drawing: a caption with a lead-in
# paragraph still owns the fence under it, a caption whose drawing never arrived does not
# own the next figure's.
FENCE_WINDOW = 26
# How many lines under a caption may hold a table before it is the figure itself.
TABLE_WINDOW = 3


def owned_fence(lines: list[str], index: int) -> tuple[tuple[int, int, list[str]] | None, str]:
    """The `text` fence the caption on `lines[index]` owns, or `(None, reason)`.

    The picture line is an index, not a precondition: a caption, its blank lines, the
    `![…](…)` reference and the `<!-- ascii-fallback -->` marker turn up in as many
    shapes as the manuscript has accumulated, and the drawing still belongs to the
    caption above it. So the fence is found by what the caption owns, not by a pairing.

    `(start, end, body)` is the opening fence line, one line past the closing fence, and
    the rows between them: what the SVG writer draws from and what the ASCII writer
    replaces. `(None, reason)` says why a caption has no drawing: `table-figure` (the
    table under it is the figure), `code-fence` (a listing is not a drawing), `no-fence`
    (nothing was drawn, or a heading or the next caption ends the block), `not-a-caption`.

    The search stops at a heading and at the next caption: a fence under either belongs
    to something else, and a drawing taken from the next section would be written into
    this figure's asset — and compared against it — while looking correct.
    """
    if index >= len(lines) or not CAPTION_RE.match(lines[index].strip()):
        return None, "not-a-caption"
    offset = index + 1
    content = 0
    for _ in range(FENCE_WINDOW):
        while offset < len(lines) and _not_the_drawing(lines[offset]):
            offset += 1
        if offset >= len(lines) or _ends_the_caption(lines[offset]):
            break
        text = lines[offset].strip()
        content += 1
        if content <= TABLE_WINDOW and _mdutil.TABLE_ROW_RE.match(lines[offset]):
            return None, "table-figure"
        if text.startswith("```"):
            opening = _mdutil.FENCE_OPEN_RE.match(text)
            if opening is None or opening.group(1) != "text":
                return None, "code-fence"
            end = _fence_end(lines, offset)
            if end is None:
                return None, "no-fence"
            return (offset, end, lines[offset + 1 : end - 1]), ""
        offset += 1
    return None, "no-fence"


def _not_the_drawing(line: str) -> bool:
    """Blank lines, the picture reference and the fallback marker: not the fence."""
    return not line.strip() or bool(IMAGE_FIGURE_RE.match(line)) or line.strip() == ASCII_MARK


def _ends_the_caption(line: str) -> bool:
    """A heading or the next caption: the block under either belongs to something else."""
    return bool(CAPTION_RE.match(line.strip())) or bool(_mdutil.HEADING_PREFIX_RE.match(line))


def source_tag(path: str, start: int, end: int) -> str:
    """The provenance line a figure carries: the range of source it renders."""
    return f"<!-- 源：{path}:{start}-{end} -->"


def source_range(line: str) -> tuple[str, int, int] | None:
    """The `(path, start, end)` an existing provenance line names, or None."""
    found = SOURCE_TAG_RE.search(line)
    if found is None:
        return None
    return found.group("path"), int(found.group("start")), int(found.group("end"))


def carries_omission(line: str) -> bool:
    """Whether a row is an `省略：…` line: a drop that was decided and can be reviewed."""
    return line.strip().startswith((f"{OMISSION_MARK}：", f"{OMISSION_MARK}:"))


def statement_row(line: str) -> bool:
    """Whether a fence row states something about the figure instead of drawing it.

    The provenance tag and the `省略：…` line sit inside the fence so a reader meets them
    beside the drawing, but they are not part of the picture: rendered into an asset they
    become a label that says `源：pkg/A.java:4-9` in the middle of the figure. Both sides
    of the asset comparison drop these rows, so a rewrite of the block cannot put them
    out of step with the asset drawn from it.
    """
    return source_range(line) is not None or carries_omission(line)


def provenance_row(body: list[str]) -> tuple[str, int, int] | None:
    """The range a fence body declares, or None: the first `源：…` row it carries."""
    for row in body:
        declared = source_range(row)
        if declared:
            return declared
    return None


def figure_blocks(lines: list[str]) -> list[dict]:
    """Every captioned drawing in one file: its label, its caption and its fence body.

    The two sides of provenance ask the same question — *which fence is this figure* —
    so they get one answer: `owned_fence`, the ownership the asset writer already uses.
    A block whose caption owns no `text` fence is not a figure here, and that is the
    point: a caption over a `java` listing owns a quotation, not a drawing, and a `源：`
    row written into it would change the code the book prints. `audit/figure_facts.py`
    judges these blocks and `manuscript/figure_provenance.py` writes into them, so the
    row lands in the fence the gate reads it back from. `caption`/`fence` are 0-based.
    """
    out: list[dict] = []
    for index, line in enumerate(lines):
        found = CAPTION_RE.match(line.strip())
        if found is None:
            continue
        fence, _reason = owned_fence(lines, index)
        if fence is None:
            continue
        start, _end, body = fence
        out.append({"figure": found.group(1), "caption": index, "fence": start, "body": body})
    return out


# Why the text around a figure does not name one range: two coordinates is a choice a
# writer makes, none is nothing to write. The words are the report's words.
CANDIDATE_MANY = "多候选"
CANDIDATE_NONE = "无候选"


def candidate_range(
    lines: list[str], caption: int, fence: int, suffixes: tuple[str, ...]
) -> tuple[tuple[str, int, int] | None, str]:
    """The one source range the text around a figure states, or why there is none.

    Three places are read, in the order a writer would look: the caption (it often
    carries `（见 Widget.java:12-34）`), the paragraph immediately above the fence (the
    lead-in), and — only when those name no range — the `###` section the figure sits
    in. A place that names two coordinates is reported as `多候选`: which one the
    drawing renders is a decision, and a tag invented from a coin flip is a claim
    `audit/figure_facts.py` would then trust. One coordinate is enough to write a tag;
    a single-line citation becomes the one-line range it is, not the declaration it
    happens to sit in.

    `suffixes` is the book's `[sources].suffixes`: a coordinate is what the book
    analyses, so a book that declares no language has no coordinate to read.
    """
    if not suffixes:
        return None, CANDIDATE_NONE
    pattern = _mdutil.source_span_re(tuple(suffixes))
    near = _distinct(
        [
            *_coordinates(lines[caption], pattern),
            *_coordinates(_lead_in(lines, caption, fence), pattern),
        ]
    )
    if len(near) > 1:
        return None, CANDIDATE_MANY
    if near:
        return near[0], ""
    far = _distinct(_coordinates(_section_prose(lines, caption), pattern))
    if len(far) > 1:
        return None, CANDIDATE_MANY
    if far:
        return far[0], ""
    return None, CANDIDATE_NONE


def _coordinates(text: str, pattern: re.Pattern[str]) -> list[tuple[str, int, int]]:
    """Every `Widget.java:12`/`Widget.java:12-20` in a piece of text, in reading order."""
    out: list[tuple[str, int, int]] = []
    for found in pattern.finditer(text):
        start = int(found.group("start"))
        end = int(found.group("end") or start)
        out.append((found.group("path"), start, end))
    return out


def _distinct(ranges: list[tuple[str, int, int]]) -> list[tuple[str, int, int]]:
    """The ranges in order, without repeats: the same citation twice is one candidate."""
    out: list[tuple[str, int, int]] = []
    for item in ranges:
        if item not in out:
            out.append(item)
    return out


def _lead_in(lines: list[str], caption: int, fence: int) -> str:
    """The paragraph immediately above the fence: the prose the drawing follows."""
    rows: list[str] = []
    for index in range(fence - 1, caption, -1):
        if not lines[index].strip():
            if rows:
                break
            continue
        rows.append(lines[index])
    rows.reverse()
    return "\n".join(rows)


def _section_prose(lines: list[str], caption: int) -> str:
    """The prose of the `###` section a figure sits in, its fenced blocks left out.

    The section scope is the last resort of `candidate_range`, so it is read as prose
    only: a coordinate inside a listing or a drawing says where *that row* came from,
    which is not what the figure renders.
    """
    headings = _mdutil.heading_lines(lines)
    enclosing = None
    for index, level, _title in headings:
        if index >= caption:
            break
        enclosing = (index, level)
    if enclosing is None or enclosing[1] != 3:
        return ""
    start = enclosing[0]
    end = len(lines)
    for index, level, _title in headings:
        if index > start and level <= 3:
            end = index
            break
    mask = _mdutil.fence_mask(lines)
    return "\n".join(
        row for index, row in enumerate(lines[start + 1 : end], start + 1) if not mask[index]
    )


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
