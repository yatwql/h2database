#!/usr/bin/env python3
"""One figure source per figure: the image line, or the ASCII fallback behind it.

A picture may carry both forms. The book's own `book.toml [book] diagram_form`
decides which one reaches the merged document (`figurequality.configured_form()`),
so a reader that cannot take SVG is answered by one book key instead of a re-edit of
every figure; the toolchain has no tree-level diagram form.

The rule lives here rather than in the renderer because the structure gate has to
count the same lines the renderer would emit: `audit` may not import `render`, and
both need this. It also says which fence a caption owns and what the provenance row of
a figure reads, so a writer and a gate cannot disagree about either.

Which fence is a drawing is one constant (`FIGURE_FENCE`) and one predicate
(`drawing_fence`): a caption's `java` listing is a quotation, and both sides of the
switch answer that question the same way. The statements a fence carries about itself
(`源：…`, `省略：…`) are dropped from the copy the book prints — the reader meets the
drawing, not the labels (`strip_statement_rows`).
"""

from __future__ import annotations

import os
import re

from lib import _fsutil, _mdutil, svgfigures
from lib._lazy import config as _config

# What counts as a picture figure is one rule, in `_mdutil`: the renderer and the
# diagram gate read it from there.
IMAGE_FIGURE_RE = _mdutil.IMAGE_FIGURE_RE
ASCII_MARK = "<!-- ascii-fallback -->"

# A figure's provenance line, `<!-- 源：<路径>:1234-1290 -->`: the source range the
# drawing renders. The figure gate judges it and the asset writer emits it, so the shape
# has one home — here, beside the other lines a figure is made of.
SOURCE_TAG_RE = re.compile(
    r"<!--\s*源\s*[:：]\s*(?P<path>[^\s:：]+?):(?P<start>\d+)-(?P<end>\d+)\s*-->"
)
# The word an `省略：…` line starts with: an omission someone decided, not one to invent.
OMISSION_MARK = "省略"
# What separates the names inside one `省略：…` row. A name list carries no other
# punctuation, so one separator is the whole of its grammar on either side of a wrap.
OMISSION_SEP = "、"


MARKER_RE = re.compile(
    r"<!--\s*(?:/?generated[^>]*|/?longform[^>]*|围栏[^>]*|type-index[^>]*|"
    r"示意[^>]*|源[：:][^>]*|ascii-fallback)\s*-->"
)


def strip_internal_markers(text: str) -> str:
    """Drop refresh markers, fence ids and generator notes from a reader-facing copy.

    A marker is stripped wherever it sits, not only at the head of a line: a marker
    joined to the tail of a prose line (because the drafted paragraph and the closing
    marker shared a line) still must not reach the reader. A line left empty by a
    standalone marker is dropped; every other line keeps its place.
    """
    kept: list[str] = []
    for line in text.splitlines():
        stripped = MARKER_RE.sub("", line)
        if stripped.strip() == "" and stripped != line:
            continue
        kept.append(stripped.rstrip() if stripped != line else line)
    out = "\n".join(kept)
    return out + ("\n" if text.endswith("\n") else "")


# The one fence that draws a figure: a `text` fence. Ownership (`owned_fence`), the form
# switch's fallback and the delivery copy all ask the same question — is this fence a
# drawing? — and answer it here: a `java` fence under a caption is a quotation, which the
# book prints in either form and which no asset is drawn from.
FIGURE_FENCE = "text"

# Why a caption above a drawing owns nothing: the picture line it carries names an asset
# whose bytes render a different fence. Two readers name this answer — ownership makes it,
# and `manuscript/diagram_assets.py` reports the captions it applies to — so it is spelled
# once here rather than once per reader.
OWNED_ELSEWHERE = "asset-elsewhere"


def drawing_fence(line: str) -> bool:
    """Whether a fence line opens a figure drawing rather than a listing."""
    opening = _mdutil.FENCE_OPEN_RE.match(line.strip())
    return opening is not None and opening.group(1) == FIGURE_FENCE


# How many content lines a caption may own before its drawing: a caption with a lead-in
# paragraph still owns the fence under it, a caption whose drawing never arrived does not
# own the next figure's. `figurequality.figure_states` judges the same window, so the two
# numbers are defined here and read from here.
FENCE_WINDOW = 26
# How many lines under a caption may hold a table before it is the figure itself.
TABLE_WINDOW = 3

# What the generator writes into an asset's `<desc>`: an asset without it was drawn by
# hand, and hand-drawn bytes are reviewed like prose instead of derived from a fence. The
# ownership predicate reads it too — bytes that were never derived from a fence say
# nothing about which fence they belong to.
GENERATED_MARK = "Generated from the manuscript figure"


def owned_fence(lines: list[str], index: int) -> tuple[tuple[int, int, list[str]] | None, str]:
    """The `text` fence the caption on `lines[index]` owns, or `(None, reason)`.

    The picture line is an index, not a precondition: a caption, its blank lines, the
    `![…](…)` reference and the `<!-- ascii-fallback -->` marker turn up in as many
    shapes as the manuscript has accumulated, and the drawing still belongs to the
    caption above it. So the fence is found by what the caption owns, not by a pairing.

    Reading runs downward first and upward only when nothing was drawn below: a caption
    that owns a drawing below it never reaches for the one above its neighbour. Upward is
    bounded by the same window and the same two stops (a heading, the caption above), and
    it answers only for a fence no other caption owns — a drawing above two captions is
    the one below the nearest caption the downward search reaches. The picture's own
    bytes are the last question: a caption that carries a picture line owns the drawing
    above it only when that asset renders this fence (`renders_fence`), so moving a
    caption onto a drawing its asset does not draw is not something this can say yes to.

    `(start, end, body)` is the opening fence line, one line past the closing fence, and
    the rows between them: what the SVG writer draws from and what the ASCII writer
    replaces. `(None, reason)` says why a caption has no drawing: `table-figure` (the
    table under it is the figure), `code-fence` (a listing is not a drawing), `no-fence`
    (nothing was drawn, or a heading, the next caption or the caption above ends the
    block), `asset-elsewhere` (`OWNED_ELSEWHERE`: its picture line's asset renders a
    different fence, so the drawing above belongs to somebody else), `not-a-caption`.

    The search stops at a heading and at the next caption: a fence under either belongs
    to something else, and a drawing taken from the next section would be written into
    this figure's asset — and compared against it — while looking correct.
    """
    if index >= len(lines) or not _mdutil.figure_shapes()["caption"].match(lines[index].strip()):
        return None, "not-a-caption"
    found, reason = _owned_below(lines, index)
    if found is not None or reason != "no-fence":
        return found, reason
    return _owned_above(lines, index)


def _owned_below(lines: list[str], index: int) -> tuple[tuple[int, int, list[str]] | None, str]:
    """The fence a caption owns by reading downward, or why there is none below it."""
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
            if not drawing_fence(text):
                return None, "code-fence"
            end = figure_fence_end(lines, offset)
            if end is None:
                return None, "no-fence"
            return (offset, end, lines[offset + 1 : end - 1]), ""
        offset += 1
    return None, "no-fence"


def _owned_above(lines: list[str], index: int) -> tuple[tuple[int, int, list[str]] | None, str]:
    """The drawing above a caption that owns nothing below it, or why it owns none.

    The first fence line met reading upward decides: the fence it closes is the candidate,
    and it has to be a drawing (`drawing_fence`) with a closing fence of its own. Blank
    lines and the rows a caption carries are passed over; a heading or the caption above
    ends the block, exactly as they do below.
    """
    offset = index - 1
    content = 0
    while offset >= 0 and content < FENCE_WINDOW:
        strip = lines[offset].strip()
        if _ends_the_caption(lines[offset]):
            break
        if strip.startswith("```"):
            start = _fence_open_above(lines, offset)
            if start is None or not drawing_fence(lines[start]):
                break
            return _claim_above(lines, index, start)
        if strip:
            content += 1
        offset -= 1
    return None, "no-fence"


def _fence_open_above(lines: list[str], close: int) -> int | None:
    """Index of the fence line that opens the block `close` ends, or None if unpaired."""
    for offset in range(close - 1, -1, -1):
        if lines[offset].strip().startswith("```"):
            return offset
    return None


def _claim_above(
    lines: list[str], index: int, start: int
) -> tuple[tuple[int, int, list[str]] | None, str]:
    """Own the fence above, unless another caption owns it or the asset draws another one."""
    end = figure_fence_end(lines, start)
    if end is None:
        return None, "no-fence"
    above = caption_above(lines, start)
    if above is not None:
        taken, _reason = _owned_below(lines, above)
        if taken is not None and taken[0] == start:
            return None, "no-fence"
    picture = picture_asset(lines, index, caption_block_end(lines, index))
    if picture:
        payload = asset_payload(picture)
        if payload is None or not renders_fence(payload, _body_text(lines, start, end)):
            return None, OWNED_ELSEWHERE
    return (start, end, lines[start + 1 : end - 1]), ""


def caption_above(lines: list[str], start: int) -> int | None:
    """The caption nearest above a fence, when it sits within one block of it.

    Only that caption can own the fence by reading downward; a caption further up stops
    at this one, and one below the fence reads past it.
    """
    content = 0
    for offset in range(start - 1, -1, -1):
        row = lines[offset]
        if _mdutil.figure_shapes()["caption"].match(row.strip()):
            return offset
        if _mdutil.HEADING_PREFIX_RE.match(row) or content > FENCE_WINDOW:
            return None
        if row.strip():
            content += 1
    return None


def _body_text(lines: list[str], start: int, end: int) -> str:
    """A fence's rows as the text an asset of it was rendered from."""
    return "".join(row + "\n" for row in lines[start + 1 : end - 1])


def caption_block_end(lines: list[str], index: int) -> int:
    """Index of the first line under a caption that belongs to something else.

    What a caption can carry is under it: a picture line, its marker and the prose written
    there. A heading, the next caption and a fence opening each begin something else, and
    a picture line beyond one of them is that other figure's.
    """
    for offset in range(index + 1, len(lines)):
        row = lines[offset]
        if _ends_the_caption(row) or row.lstrip().startswith("```"):
            return offset
    return len(lines)


def picture_asset(lines: list[str], index: int, stop: int) -> str:
    """The asset path the picture line under a caption names, or "" when it carries none."""
    for row in lines[index + 1 : stop]:
        if not IMAGE_FIGURE_RE.match(row):
            continue
        found = _mdutil.LINK_RE.search(row)
        if found:
            return found.group(2).strip()
    return ""


def asset_payload(asset: str) -> str | None:
    """The bytes of the SVG an asset path names, or None when no such asset is on disk."""
    path = _config.current().diagram_asset(asset)
    if path is None or not os.path.isfile(path):
        return None
    return _fsutil.read_text(path)


def renders_fence(payload: str, body: str) -> bool:
    """Whether an asset's bytes are the rendering of this fence body.

    One comparison, read by both sides: the drift report asks whether an asset still
    matches the fence it was drawn from, and ownership asks whether the bytes say which
    fence that is. Either rendering the writer produces is accepted. A file without
    `GENERATED_MARK` was drawn by hand — a person is accountable for its content, and
    bytes never derived from a fence are no evidence about which one it belongs to.
    """
    if GENERATED_MARK not in payload:
        return False
    if payload == rendered_body(body):
        return True
    # the outline rendering is the expensive one: only an asset that is not the text form
    # can still be in step, so the second comparison is asked of those only
    return payload == rendered_body(body, paths=True)


def drawing_body(body: str) -> str:
    """A fence body without its statement rows: what a reader sees as a picture."""
    return "\n".join(row for row in body.split("\n") if not statement_row(row))


def rendered_body(body: str, paths: bool = False) -> str:
    """The SVG a fence body renders to: what an asset of it has to equal, byte for byte.

    A shape the generator can derive (tree, layered stack, chain) is drawn as structure:
    boxes and connectors cost a fraction of the per-run `<text>` elements a vectorised
    copy needs. Everything else keeps the vectorised form, so the picture is still a
    faithful rendering of the fence it belongs to. `paths` draws the labels as outlines,
    the other rendering the writer can produce, and either one matches.

    The fence is read for its drawing only: the provenance and `省略：…` rows a reader
    sees beside it are statements about the figure, not parts of it, and `--form ascii`
    writes them into that same fence — drawing them would both label the picture wrong
    and report every rewritten figure as stale.
    """
    drawing = drawing_body(body)
    if paths:
        return svgfigures.from_text_with_paths(drawing)
    structural = svgfigures.structural_from_text(drawing)
    # only keep the cheap form when it carries the same information: a picture that
    # silently drops half the labels is worse than the text it replaces
    if structural and svgfigures.text_coverage(drawing) >= svgfigures.MIN_COVERAGE:
        return structural
    return svgfigures.from_text(drawing)


def _not_the_drawing(line: str) -> bool:
    """Blank lines, the picture reference and the fallback marker: not the fence."""
    return not line.strip() or bool(IMAGE_FIGURE_RE.match(line)) or line.strip() == ASCII_MARK


def _ends_the_caption(line: str) -> bool:
    """A heading or the next caption: the block under either belongs to something else."""
    return bool(_mdutil.figure_shapes()["caption"].match(line.strip())) or bool(
        _mdutil.HEADING_PREFIX_RE.match(line)
    )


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
    become a label that says `源：<路径>:4-9` in the middle of the figure. Both sides
    of the asset comparison drop these rows, so a rewrite of the block cannot put them
    out of step with the asset drawn from it.
    """
    return (
        source_range(line) is not None
        or carries_omission(line)
        or carries_conceptual(line)
        or _mdutil.carries_fence_mark(line)
    )


CONCEPTUAL_RE = re.compile(r"<!--\s*示意：\s*(.+?)\s*-->")


def carries_conceptual(line: str) -> bool:
    """Whether a row says the drawing is a sketch, not a rendering of some declarations.

    A sequence diagram across eight classes, or a byte layout written to explain an idea,
    renders no range of the source — demanding a `源：` row of it produces a wrong one. The
    row is written by a person who checked the drawing, and it is a claim like any other:
    `示意：` plus what the drawing explains.
    """
    return bool(CONCEPTUAL_RE.search(line))


def conceptual_row(body: list[str]) -> str | None:
    """The sketch statement a fence body carries, or None."""
    for row in body:
        found = CONCEPTUAL_RE.search(row)
        if found:
            return found.group(1)
    return None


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
        found = _mdutil.figure_shapes()["caption"].match(line.strip())
        if found is None:
            continue
        fence, _reason = owned_fence(lines, index)
        if fence is None:
            continue
        start, _end, body = fence
        out.append({"figure": found.group(1), "caption": index, "fence": start, "body": body})
    return out


# What a drawing asserts about the codebase, as opposed to what it merely says: a call
# `name(`, a qualified `Type.member`, and a backticked identifier of at least eight
# camelCase characters. A drawing that says `YES` or `Java` asserts nothing about this tree,
# and a conceptual diagram naming `COW` or `Derby` is not wrong for it. Two gates read this
# — `audit/figure_members.py` for the names, `audit/figure_facts.py` for the types a `源：`
# row claims — so it lives here, beside the other shapes a figure is made of, and neither
# has to import the other to ask what the drawing says.
CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
DOTTED_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]*)\.([a-z_][A-Za-z0-9_]*)")
CODE_SPAN_RE = re.compile(r"`([^`]+)`")
WORD_RE = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
MEMBER_RE = re.compile(r"\b[a-z][A-Za-z0-9_]*[A-Z][A-Za-z0-9_]*\b")
NOT_A_NAME = {
    "YES",
    "NO",
    "TRUE",
    "FALSE",
    "NULL",
    "SELECT",
    "INSERT",
    "UPDATE",
    "DELETE",
    "WHERE",
    "FROM",
    "JOIN",
    "ORDER",
    "GROUP",
    "BY",
    "LIMIT",
    "AND",
    "OR",
    "NOT",
}


def asserted_names(body: list[str]) -> set[str]:
    """The names one drawing asserts are declarations of this codebase.

    Only three shapes count, because only these are claims about the API: a call
    `name(`, a member `Type.member`, and a backticked identifier that is at least eight
    characters of camelCase. A drawing that says `YES` or `Java` asserts nothing about
    this tree, and a conceptual diagram naming `COW` or `Derby` is not wrong for it.

    Statement rows are not drawn (`statement_row`), so they are not read either: a name
    inside the `源：` row would be the tag vouching for its own claim.
    """
    text = "\n".join(row for row in body if not statement_row(row))
    found: set[str] = set()
    found |= set(CALL_RE.findall(text))
    for owner, member in DOTTED_RE.findall(text):
        found.add(owner)
        found.add(member)
    for span in CODE_SPAN_RE.findall(text):
        for word in WORD_RE.findall(span):
            if len(word) >= 8 and MEMBER_RE.fullmatch(word):
                found.add(word)
    return {name for name in found if name not in NOT_A_NAME and len(name) > 3}


# The wider shape the box-width reading of `audit/figure_members.py --wide` looks for: any
# word that carries an inner capital, backticked or not, called or not. A box drawn one
# column too narrow cuts an identifier in half — a longer name loses its tail — and the
# three shapes above cannot see it: a half name is neither a call nor a dotted member, and
# a backticked one is rare in a box. This is the shape that catches it.
HUMPED_RE = re.compile(r"\b[A-Za-z_$][A-Za-z0-9_$]*[A-Z][A-Za-z0-9_$]*\b")


def wide_names(body: list[str]) -> set[str]:
    """Every humped name a drawing names, backticked or not — the box-width criterion.

    The same statement rows are not read, for the same reason: a name inside `源：` is the
    tag vouching for itself. A humped word is not yet a name, and three filters are what
    separate the two: an all-caps word is a word the drawing says (`MVCC`, `SQL`, `ACTIVE`)
    rather than a declaration of the tree, a service word is layout, and a word of three
    characters or less is no identifier. Only a mixed-case name survives all three — the
    "inner capital" the criterion is named for.
    """
    text = "\n".join(row for row in body if not statement_row(row))
    found = set(HUMPED_RE.findall(text))
    return {
        name for name in found if not name.isupper() and name not in NOT_A_NAME and len(name) > 3
    }


# Why the text around a figure does not name one range: two coordinates is a choice a
# writer makes, none is nothing to write. The words are the report's words.
CANDIDATE_MANY = "多候选"
CANDIDATE_NONE = "无候选"
# A range can name a figure without speaking for it: a hull over declarations scattered
# through a file omits hundreds of members the drawing never shows, and a hull far wider
# than the declarations it encloses is the whole file wearing a tag. Both are the `示意：`
# case, so the reasons are words too — a writer reading `--propose` should see which one.
CANDIDATE_OMITTED = "省略过多"
CANDIDATE_STRETCHED = "跨度过宽"


def skip_counts(skips: list[tuple[str, str, str]]) -> str:
    """`reason count` for each reason, alphabetically: the skips as one phrase.

    Two commands leave figure fences alone for reasons this module names — the
    regenerate path and the provenance campaign — and they report it in one shape, so a
    reader comparing their output is not comparing two vocabularies. A skip is one
    statement about one action, so a figure can appear under two reasons.
    """
    tally: dict[str, int] = {}
    for reason, _figure, _name in skips:
        tally[reason] = tally.get(reason, 0) + 1
    return "、".join(f"{reason} {count}" for reason, count in sorted(tally.items()))


def candidate_range(
    lines: list[str], caption: int, fence: int, suffixes: tuple[str, ...]
) -> tuple[tuple[str, int, int] | None, str]:
    """The one source range the text around a figure states, or why there is none.

    Three places are read, and only these: the caption (it often carries
    `（见 <路径>:12-34）`), the paragraph immediately above the caption (where a
    writer puts "…见 `<路径>:12-34`。" — the picture line and its marker leave no
    prose between the caption and the fence), and the prose between the caption and the
    fence. A place that names two coordinates is reported as `多候选`, and so are two
    places that name different ones: which range the drawing renders is a decision, and
    a tag invented from a coin flip is a claim `audit/figure_facts.py` would then trust.
    One coordinate is enough to write a tag; a single-line citation becomes the one-line
    range it is, not the declaration it happens to sit in.

    Nothing else is read. The rest of the `###` section is not a place: a coordinate in
    another sentence of it belongs to another figure, and writing it here would make the
    gate compare a drawing against source it never rendered. Ambiguity therefore resolves
    toward **no tag** — `无候选` is a figure a person writes, not one to guess at.

    `suffixes` is the book's `[sources].suffixes`: a coordinate is what the book
    analyses, so a book that declares no language has no coordinate to read.
    """
    if not suffixes:
        return None, CANDIDATE_NONE
    pattern = _mdutil.source_span_re(tuple(suffixes))
    found = _distinct(
        [
            *_coordinates(lines[caption], pattern),
            *_coordinates(_above_caption(lines, caption), pattern),
            *_coordinates(_lead_in(lines, caption, fence), pattern),
        ]
    )
    if len(found) > 1:
        return None, CANDIDATE_MANY
    if found:
        return found[0], ""
    return None, CANDIDATE_NONE


def _coordinates(text: str, pattern: re.Pattern[str]) -> list[tuple[str, int, int]]:
    """Every `<路径>:12`/`<路径>:12-20` in a piece of text, in reading order."""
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
    """The prose between the caption and the fence: the sentence the drawing follows."""
    rows: list[str] = []
    for index in range(fence - 1, caption, -1):
        if not lines[index].strip():
            if rows:
                break
            continue
        rows.append(lines[index])
    rows.reverse()
    return "\n".join(rows)


def _above_caption(lines: list[str], caption: int) -> str:
    """The paragraph immediately above the caption: the sentence that introduces it.

    Reading is upward, and stops at the first blank line after prose and at anything
    that is not prose — a heading, a fence, a picture line or another caption. A range
    two paragraphs up introduces something else, and one inside a fence is what that
    drawing renders, not this one.
    """
    rows: list[str] = []
    for index in range(caption - 1, -1, -1):
        line = lines[index]
        if not line.strip():
            if rows:
                break
            continue
        if (
            _ends_the_caption(line)
            or line.lstrip().startswith("```")
            or IMAGE_FIGURE_RE.match(line)
        ):
            break
        rows.append(line)
    rows.reverse()
    return "\n".join(rows)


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

    What reaches the book is the drawing, not the statements about it: the `源：…` and
    `省略：…` rows of a figure fence are dropped here (`strip_statement_rows`), because a
    fence prints its contents literally and a reader would meet them as a label inside
    the picture. The asset writer drops the same rows, so the picture on the page and the
    picture the figure gate compares against are made of the same lines.
    """
    if form == "ascii":
        kept, counts = _ascii_only(text)
        return strip_statement_rows(kept), counts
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
            fence_end = figure_fence_end(lines, fallback_start)
            if fence_end is None:
                # the fence may sit behind a lead-in paragraph: look for it, stopping at
                # the next caption, so the switch still works on a manuscript whose
                # prose was rearranged after the picture was drawn
                probe = fallback_start
                while probe < len(lines) and probe - fallback_start < 200:
                    if _mdutil.figure_shapes()["caption"].match(lines[probe].strip()):
                        break
                    if lines[probe].lstrip().startswith("```"):
                        fence_end = figure_fence_end(lines, probe)
                        break
                    probe += 1
            if fence_end is not None:
                counts["fallbacks"] += 1
                out.append(line)
                index = fence_end
                continue
            out.append(line)
            index += 1
            continue
        out.append(line)
        index += 1
    return strip_statement_rows("\n".join(out)), counts


def strip_statement_rows(text: str) -> str:
    """The text without the statement rows its figure fences carry.

    A fence prints its contents literally, so a `源：…` row written there reaches the
    reader as a label in the middle of the drawing. The rows are what the writer and the
    gates read, not what a picture is made of; dropping them here is the one place the
    delivery copy of every figure passes through (`render/merge.py`), so the HTML, the
    PDF and the EPUB cannot disagree with the asset about it.
    """
    lines = text.split("\n")
    mask = _mdutil.fence_mask(lines)
    out: list[str] = []
    in_figure = False
    for index, line in enumerate(lines):
        if mask[index] and line.strip().startswith("```"):
            in_figure = drawing_fence(line)
            out.append(line)
            continue
        if in_figure and statement_row(line):
            continue
        out.append(line)
    return "\n".join(out)


def figure_fence_end(lines: list[str], start: int) -> int | None:
    """Index just past the figure fence that begins at `start`, or None.

    Blank lines between the marker and the fence are skipped: a rewritten figure often
    leaves one, and treating that as "no fallback" kept the image in `ascii` form —
    the same content, twice the bytes (measured: 206 images shipped in ascii mode).

    Only a figure fence ends here: a `java` listing under a picture line is a quotation
    the book prints in either form, so the picture keeps its own fallback question open
    rather than adopting the listing.
    """
    while start < len(lines) and not lines[start].strip():
        start += 1
    if start >= len(lines) or not drawing_fence(lines[start]):
        return None
    fence = lines[start].lstrip()[:3]
    for index in range(start + 1, len(lines)):
        if lines[index].lstrip().startswith(fence):
            return index + 1
    return None


# ── 写围栏：声明行由生成器给出，不靠人写对 ────────────────────────────────────
# A row a person writes about a figure is a claim nobody re-derives: a drawing once
# carried a `源：<路径>:82-82` that rendered no part of it and passed every gate, because a
# tag on it only had to *exist*. The writer now states the row from what it knows
# and the two shapes it knows are these.
SKETCH_NOTE = "（示意画法，不渲染单一源码声明）"
ELLIPSIS = "…"


def column_budget() -> int:
    """The fence's column budget: `[thresholds].ascii_max_cols`, the width gate's number."""
    raw = _config.THRESHOLDS.get("ascii_max_cols", 100)
    try:
        return int(raw)
    except (TypeError, ValueError):
        return 100


def figure_range(
    lines: list[str], caption: int, fence: int, body: list[str]
) -> tuple[str, int, int] | None:
    """The range to write into a fence: the row it declares, else the one it is given.

    A fence that already carries `源：…` keeps its range, which is what makes a second run
    a no-op; whether that range speaks for the drawing at all is `figure_rows`' question.
    A fence without one takes the range its caption, the paragraph above it or the lead-in
    names — never a per-row citation out of the drawing: those say where one row came
    from, and `audit/figure_facts.py` trusts a tag as "what this figure renders".
    """
    declared = provenance_row(body)
    if declared is not None:
        return declared
    candidate, _reason = candidate_range(lines, caption, fence, tuple(_config.source_suffixes()))
    return candidate


def sketch_tag(title: str, budget: int) -> str:
    """The statement of a drawing that renders no single declaration range.

    The caption's own words say what the drawing shows; the clause says why there is no
    `源：` row. A statement row is not prose — no reader meets it (`strip_statement_rows`
    drops it from the book) — so a title long enough to push the row past the column
    budget is shortened with an ellipsis instead of folded: a `示意：` row is one HTML
    comment, and a newline inside it is a row no gate reads back.
    """
    head, tail = "<!-- 示意：", " -->"
    room = budget - _mdutil.display_width(head + tail)
    for note in (SKETCH_NOTE, ""):
        fitted = _fit(title.strip(), room - _mdutil.display_width(note))
        if fitted is not None:
            return f"{head}{fitted}{note}{tail}"
    return f"{head}{ELLIPSIS}{tail}"


def _fit(text: str, room: int) -> str | None:
    """The text as far as it fits in `room` columns, an ellipsis where it was cut.

    None when not even one character and the ellipsis fit: the caller then drops the
    longest thing it was carrying (the clause, then the title) and tries again.
    """
    if _mdutil.display_width(text) <= room:
        return text
    kept = ""
    for char in text:
        if _mdutil.display_width(kept + char + ELLIPSIS) > room:
            break
        kept += char
    return f"{kept}{ELLIPSIS}" if kept else None


def omission_rows(names: list[str], budget: int) -> list[str]:
    """The `省略：…` rows naming the declared members a drawing leaves out.

    The omission of a range is the longest statement a fence carries — a span can leave out a
    dozen fields and methods — so it is wrapped to the fence's column budget instead of run
    past it, and no name is dropped to make it fit: a truncated list is exactly the silent
    omission the row exists to make visible, so the name that does not fit opens the next row.

    Every row starts with the mark. That is what makes the line a statement row
    (`carries_omission`), so `strip_statement_rows` drops each of them from the book and
    `audit/figure_facts.py` reads the names back from the whole fence body: an indented
    continuation line would be neither — it would print inside the picture.

    An empty list is no row at all: a range with nothing omitted has nothing to state.
    """
    rows: list[str] = []
    current = ""
    for name in names:
        piece = f"{OMISSION_SEP}{name}" if current else name
        if current and _mdutil.display_width(f"{OMISSION_MARK}：{current}{piece}") > budget:
            rows.append(f"{OMISSION_MARK}：{current}")
            current = name
            continue
        current += piece
    if current:
        rows.append(f"{OMISSION_MARK}：{current}")
    return rows


def figure_rows(
    lines: list[str],
    caption: int,
    fence: int,
    body: list[str],
    spans_types: bool,
    chapter: str = "",
) -> list[str]:
    """The rows a generated fence carries: its statement, then its drawing, then omissions.

    Provenance is written by construction: a drawing the writer can anchor to one
    declaration range states that range, and every other drawing states that it is a
    sketch. So a `源：`/`示意：` row a person wrote is replaced rather than preserved — that
    row is the one thing about a figure nobody could check — while `省略：`
    rows are decisions, and they move below the drawing instead of being dropped.

    A drawing that names declared types living in several files is a sketch whatever
    range its surroundings name: one file's range cannot speak for a map across classes,
    and `audit/figure_facts.py` reports exactly that (`UNRELATED_RANGE`). The caption is
    read for its title, which is the one honest sentence the writer has about a sketch.
    """
    provenance = None if spans_types else figure_range(lines, caption, fence, body)
    if provenance is None:
        found = _mdutil.figure_shapes()["caption"].match(lines[caption].strip())
        statement = sketch_tag(found.group(2) if found else "", column_budget())
    else:
        statement = source_tag(*provenance)
    drawing = [row for row in body if not statement_row(row)]
    while drawing and not drawing[0].strip():
        drawing.pop(0)
    while drawing and not drawing[-1].strip():
        drawing.pop()
    omissions = [row for row in body if carries_omission(row)]
    rows = [statement, *drawing, *omissions]
    if not chapter:
        return rows
    # the fence's id is written by the generator, so a move can name it instead of a line
    found = _mdutil.figure_shapes()["caption"].match(lines[caption].strip())
    ident = found.group(1) if found else _mdutil.fence_slug("\n".join(drawing))
    return [_mdutil.fence_mark(_mdutil.chapter_key(chapter), ident), *rows]
