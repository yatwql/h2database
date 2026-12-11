#!/usr/bin/env python3
"""The shapes a manuscript write must satisfy, and the entry that enforces them.

Every defect this book has spent a gate cycle on was found *after* the text had landed: a
caption left over the drawing next door, a batch rewrite that joined a colon to a full
stop, a template fence written where the section should have been drawn, a table that grew
past one screen. `lib/figurenames.py` already answers the question the other way — it asks
whether the tree holds the names a drawing asserts *before* the drawing is written — and
this module is that idea for the rest of the shapes.

Two readers, one definition:

    writer  `write_checked` runs the checks over the candidate text and writes nothing when
            one of them finds something; the findings come back with line numbers, on the
            version of the text the caller can still fix
    gate    `audit/captions.py`, `audit/style_rules.py`, `audit/placeholders.py` and
            `audit/book_quality.py` judge the same text with the same functions, so a shape
            refused before a write and a shape judged red after one are the same shape.
            Two rule sets would drift the moment either changed.

The definitions live here rather than in the gates because `lib` is the only layer every
other layer may import: a predicate that a writer and a gate both have to see can only
have its home here. `lib/_file_length.py` and `lib/_volume.py` are the same move — the
gate judges, the writer writes, the rule is one function.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import NamedTuple

from lib import _fsutil, _mdfigures, _mdutil
from lib._lazy import config as _config


class Finding(NamedTuple):
    """One reason a shape rejects a text: the 1-based line it is on, and what is wrong."""

    line: int
    message: str


class Refusal(NamedTuple):
    """One reason a write did not happen: which shape refused it, where, and why."""

    check: str
    line: int
    message: str


class Check(NamedTuple):
    """One named shape: what the report calls it, and what judges a candidate text."""

    name: str
    judge: Callable[[str, str], list[Finding]]


# --- caption and drawing have to name the same thing ------------------------------------
# A caption over an empty template can say anything and still look right, so nothing
# caught the pair drifting apart until the drawings carried content of their own. The
# vocabulary below is language scaffolding — connective bigrams and figure words — never
# book vocabulary.
TOPIC_STOP_CHARS = frozenset("的与和及在是按把被从对或为每个各这只那种其所能要会可等即较图")
TOPIC_STOP = frozenset("示例 示意 流程 结构 机制 管理 设计 实现 原理 分析 对比".split())


class TopicDrift(NamedTuple):
    """A caption whose words belong to a figure other than the one a reader sees."""

    line: int
    fig_id: str
    title: str
    message: str


def topic_limits() -> dict:
    """How much of a caption its own drawing and its own section have to echo."""
    return {
        "min_overlap": float(_config.CAPTIONS.get("topic_min_overlap", 0.3)),
        "margin": float(_config.CAPTIONS.get("topic_margin", 0.15)),
        "section_min": float(_config.CAPTIONS.get("topic_section_min", 0.2)),
    }


def topic_tokens(text: str) -> set[str]:
    """Content words a reader would use to recognise what a text is about.

    ASCII identifiers are taken whole — an identifier is its own word — and CJK runs as
    overlapping bigrams: two characters are enough for a reader to hear the topic, and
    coarse enough to survive a different phrasing of it.
    """
    words = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9_.]{2,}", text)}
    for run in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        for i in range(len(run) - 1):
            gram = run[i : i + 2]
            if gram in TOPIC_STOP or (gram[0] in TOPIC_STOP_CHARS and gram[1] in TOPIC_STOP_CHARS):
                continue
            words.add(gram)
    return words


def _overlap(caption: set[str], drawing: set[str]) -> float:
    return len(caption & drawing) / len(caption) if caption else 0.0


def section_heading(lines: list[str], before: int) -> str:
    """The `###` heading of the section a caption at `before` sits in, '' when there is none.

    A `####` heading is a subsection of the `###` above it, so the search passes it; a `#`
    or `##` heading means the caption sits in no `###` section and the reader has nothing
    finer than the chapter to compare with.
    """
    for index in range(before - 1, -1, -1):
        found = _mdutil.HEADING_LINE_RE.match(lines[index].rstrip("\n"))
        if found is None:
            continue
        level = len(found.group(1))
        if level == 3:
            return found.group(2)
        if level < 3:
            return ""
    return ""


def topic_drifts(lines: list[str], limits: dict | None = None) -> list[TopicDrift]:
    """Captions whose words belong to something other than the figure a reader sees.

    Three readings, and the rule is: **the neighbour reading says no, and at least one of
    the caption's own two says no as well**.

      own      how much of the caption its own fence body echoes
               (`own < min_overlap` says no)
      heading  how much of it the `###` heading of the section it sits in echoes
               (`heading < section_min` says no; no `###` heading, no vote)
      neighbour  whether a drawing just before or after echoes the caption better than
               its own does (`best >= own + margin` says no)

    The neighbour reading is what makes the pair suspicious at all — a caption that its own
    drawing echoes and that no other drawing echoes is simply this figure's caption — so it
    is required. The second no is then either the heading or the body: through the body, a
    caption and a drawing written for two different figures stay caught; through the
    heading, a caption that names another section's topic is caught even when its own
    drawing happens to share enough vocabulary to look right.

    The heading vote is knowingly dormant on a book whose captions and section headings
    share no vocabulary — this one's captions name identifiers and its headings name section
    topics, so ~40% of them overlap zero and a vote counted on its own would fire on correct
    figures. Corroboration is the only shape that survives that measurement.
    """
    limits = topic_limits() if limits is None else limits
    blocks = _mdfigures.figure_blocks(lines)
    caption_re = _mdutil.figure_shapes()["caption"]
    bodies = [topic_tokens("\n".join(block["body"])) for block in blocks]
    out: list[TopicDrift] = []
    for index, block in enumerate(blocks):
        match = caption_re.match(lines[block["caption"]].strip())
        if match is None:
            continue
        words = topic_tokens(match.group(2))
        if len(words) < 2:
            continue
        own = _overlap(words, bodies[index])
        neighbours = [bodies[i] for i in (index - 1, index + 1) if 0 <= i < len(bodies)]
        best = max((_overlap(words, body) for body in neighbours), default=0.0)
        away = best >= own + limits["margin"]
        if not away:
            continue
        heading = topic_tokens(section_heading(lines, block["caption"]))
        apart = own < limits["min_overlap"]
        shares = ""
        if heading:
            share = _overlap(words, heading)
            apart = apart or share < limits["section_min"]
            shares = f"、与所在小节标题 {share:.0%}"
        if not apart:
            continue
        out.append(
            TopicDrift(
                line=block["caption"] + 1,
                fig_id=block["figure"],
                title=match.group(2),
                message=(
                    f"图注与本张图体重合 {own:.0%}、与相邻一张 {best:.0%}{shares}："
                    "让图注和图体同指一节，或把图移到它描述的那一节"
                ),
            )
        )
    return out


# --- the two sentences that stand beside a caption --------------------------------------
# A figure meets a reader three times: its caption, the prose sentence that points at it, and
# — where figures stand in a group — the sentence that introduces the group. The caption's
# rule is above; these are the other two, here for the same reason: `manuscript/figures.py`
# *proposes* both sentences, and a proposal has to be judged by the predicate the gate judges
# the written one with, or the proposal can be wrong in a way nobody sees until the gate runs.
CITATION_LEAD = "如"
# `\\s*` takes the line wrap: the manuscript is hard-wrapped, and a reference split across
# two lines is still one phrase (`audit/content_contract.py`'s REFERENCE_FORM rule).
CITATION_TAIL = re.compile(r"^\s*所示")


def accepted_citation(text: str, match: re.Match[str]) -> bool:
    """Whether one figure reference is written in the form this book accepts.

    The reference itself is `_mdutil.figure_shapes()["reference"]`, the shared shape; this
    adds the two ends of it — `如` in front, `所示` behind — which is what makes a reference
    a citation sentence rather than a mention. `text` is the paragraph the match was found
    in, not the line, for the same reason the gate reads paragraphs.
    """
    return text[: match.start()].endswith(CITATION_LEAD) and (
        CITATION_TAIL.match(text[match.end() :]) is not None
    )


# Heuristic patterns that indicate the author has already written a cluster bridge
# sentence. Conservative — false negatives are OK (script just suggests a bridge that's
# already there); false positives would let real clusters slip through.
BRIDGE_HINTS = (
    "以下三张图",
    "以下三张",
    "以下 三",
    "下面三张图",
    "下面三张",
    "以下四张图",
    "下面四张图",
    "三张图共同",
    "四张图共同",
    "三张图分别",
    "四张图分别",
    "这组图",
    "这组示意图",
    "这三张",
    "下列三",
    "下列四",
    "下列 N",
    "共同呈现",
    "共同刻画",
    "共同展示",
    "从三个视角",
    "从四个视角",
    "三个视角",
    "将这",
    "本组图",
)


def has_bridge(lines: list[str], cluster_start: int) -> tuple[bool, str]:
    """Inspect the prose preceding the cluster's first figure for a bridge.

    Walks up to 8 non-blank lines backward; if any contains one of the BRIDGE_HINTS
    substrings, the cluster is considered already-bridged.
    """
    looked = 0
    i = cluster_start - 1
    while i >= 0 and looked < 8:
        raw = lines[i]
        stripped = raw.strip()
        # Skip blanks and code-fence boundaries
        if not stripped or stripped.startswith(("```", "**图")):
            i -= 1
            continue
        for hint in BRIDGE_HINTS:
            if hint in stripped:
                return True, hint
        # Only the most recent prose paragraph is treated as candidate bridge;
        # a heading (### / ## / #) ends the lookback.
        if stripped.startswith("#"):
            return False, ""
        looked += 1
        i -= 1
    return False, ""


def cluster_limits() -> tuple[int, int]:
    """How figures have to stand to be one cluster: `[clusters]` of the book's policy."""
    clusters = _config.STYLE_POLICY.get("clusters") or {}
    return int(clusters.get("min_figures", 3)), int(clusters.get("window_lines", 40))


def figure_groups(lines: list[str], min_figs: int, window: int) -> list[list[tuple[int, str]]]:
    """Runs of figures close enough to be one group: (1-based caption line, figure id).

    A group is an unbroken sequence of `min_figs` captions or more where each consecutive
    pair sits within `window` lines of the other. The captions in a fence are skipped: a
    drawing that quotes a caption is not a figure standing beside another one.
    """
    in_fence = _mdutil.fence_mask(lines)
    caption_re = _mdutil.figure_shapes()["caption"]
    figures: list[tuple[int, str]] = []
    for index, raw in enumerate(lines):
        if in_fence[index]:
            continue
        found = caption_re.match(raw.rstrip("\n"))
        if found:
            figures.append((index + 1, found.group(1)))
    groups: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    for line, figure in figures:
        if current and line - current[-1][0] > window:
            if len(current) >= min_figs:
                groups.append(current)
            current = []
        current.append((line, figure))
    if len(current) >= min_figs:
        groups.append(current)
    return groups


# --- adjacent sentence marks ------------------------------------------------------------
# Two sentence marks in a row: `：。` is a clause that was rewritten twice but a split that
# stopped halfway — the colon promised a clause and the full stop closed the sentence
# without one. `……` is a single ellipsis written twice and stays legal, so the shapes are
# spelled out instead of read as "any two marks"; that is also why `。，`/`。；`/`。！`/`。？`
# are listed rather than derived from the mark set.
ADJACENT_MARKS = (
    "：。",
    "。。",
    "！！",
    "？？",
    "，，",
    "；，",
    "：，",
    "。，",
    "。；",
    "。！",
    "。？",
)
COLON_STOP = "：。"
# The marks a Chinese sentence can end on: anything after one of them starts a new one.
SENTENCE_FINAL = "。！？"


def prose_line(line: str) -> bool:
    """Whether one line is prose the sentence-level rules read.

    The reading `_mdutil.prose_only` applies to a whole document — fences, headings, table
    rows, captions, image-only and label-only lines are layout, not sentences — kept per
    line because a finding names a line and `prose_only` returns text whose lines no longer
    line up with the file.
    """
    text = line.strip()
    if not text:
        return False
    if _mdutil.HEADING_PREFIX_RE.match(line) or _mdutil.TABLE_PREFIX_RE.match(line):
        return False
    if text.startswith("<!--"):
        return False
    if _mdutil.IMAGE_ONLY_RE.match(text) or _mdutil.LABEL_ONLY_RE.match(text):
        return False
    return not _mdutil.figure_shapes()["caption"].match(text)


def punctuation_marks(line: str) -> list[tuple[str, str]]:
    """Adjacent sentence marks on one line, as (kind, detail) pairs."""
    found: list[tuple[str, str]] = []
    for pair in ADJACENT_MARKS:
        if pair not in line:
            continue
        if pair == COLON_STOP:
            found.append(("PUNCT", f"colon followed by a sentence-final mark: {pair}"))
        elif pair[0] == pair[1]:
            found.append(("PUNCT", f"doubled sentence mark: {pair}"))
        elif pair[0] in SENTENCE_FINAL:
            found.append(("PUNCT", f"sentence-final mark followed by another mark: {pair}"))
        else:
            found.append(("PUNCT", f"comma right after a sentence mark: {pair}"))
    return found


# --- a drawing fence that draws nothing of its own ---------------------------------------
# 一格标签的长度上限：超过它就是一句话，不是在给框起名。
LABEL_CHARS = 6
# 一张空壳的格子数上限：模板只有固定的几条框，真图的标签随图而变。
LABEL_CELLS = 8
# 交汇符：`┴├┤┼` 是「从上面/左边接进来」的交汇，表格的列分隔与树的分叉都在这里；
# `┬` 不是——一条链的上半个框用 `└──┬──┘` 把箭头放下去，那是框与框相连，不是分叉。
JUNCTION_CHARS = frozenset("┴├┤┼")
# 箭头：并排的框被它串起来；没有它的并排内容是摆在一起的两列。
ARROW_RE = re.compile(r"[\u2190-\u21ff\u25b2\u25b4\u25b6\u25ba\u25bc\u25be\u25c0\u25c4]")
# 一个源里的名字：两个字母起；`YES`/`NO` 那一类陈述词不算（同 `_mdfigures.asserted_names`）。
IDENTIFIER_RE = re.compile(r"[A-Za-z][A-Za-z0-9_.]*")
COORDINATE_RE = re.compile(r"[\w./-]+\.\w+:\d+")
DIGITS_RE = _mdutil.DIGITS_RE


def template_phrases() -> tuple[str, ...]:
    """The template sentences this book declares in `book.toml [figures]`."""
    table = _config.current().book_section("figures")
    return tuple(str(phrase) for phrase in (table.get("template_phrases") or []) if str(phrase))


def drawing_fences(lines: list[str]) -> list[tuple[int, int, list[str]]]:
    """Every `text` fence in one file: (opening index, id-row index, body rows)."""
    out: list[tuple[int, int, list[str]]] = []
    index = 0
    while index < len(lines):
        is_drawing = _mdfigures.drawing_fence(lines[index])
        end = _mdfigures.figure_fence_end(lines, index) if is_drawing else None
        if end is None:
            index += 1
            continue
        out.append((index, index + 1, lines[index + 1 : end - 1]))
        index = end
    return out


def content_rows(body: list[str]) -> list[str]:
    """The rows that are content: no fence id, no `示意：`/`源：`/`省略：` statement, no blank."""
    return [row for row in body if row.strip() and not _mdfigures.statement_row(row)]


def drawn_rows(rows: list[str]) -> list[str]:
    """The rows that draw: they carry a drawing character and so are part of the picture."""
    return [row for row in rows if _mdutil.DRAWING_RE.search(row)]


def row_cells(row: str) -> list[str]:
    """The pieces of text one drawn row carries: one per box or arrow label.

    Only pieces with a letter or a digit count: a run of shading blocks or a slanted line is
    how the drawing draws, not something written in a box.
    """
    pieces = _mdutil.DRAWING_RE.split(row)
    return [p.strip() for p in pieces if p.strip() and any(char.isalnum() for char in p)]


def identifiers(text: str) -> list[str]:
    """The names in a drawing that could come from the source, `YES`-class words aside."""
    return [
        word
        for word in IDENTIFIER_RE.findall(DIGITS_RE.sub(" ", text))
        if sum(char.isalpha() for char in word) >= 2 and word.upper() not in _mdfigures.NOT_A_NAME
    ]


def box_labels(rows: list[str]) -> list[str]:
    """What is written inside the boxes: one label per piece of text on a row with a wall."""
    return [label for row in rows if "│" in row for label in row_cells(row)]


def real_drawing(drawn: list[str]) -> str:
    """Why these rows are a picture rather than a skeleton, '' when they are no picture.

    The shapes a template never takes: a boxed shape at all, a table or a tree (something
    joined from above or the side), boxes laid out in columns instead of linked by arrows,
    a name or a coordinate from the source, and a number chained to the next box by an
    arrow. All five are read off the drawn rows only — a title row says what the picture
    is about, it is not in it. They answer what a drawing looks like, not what a template
    looks like: the declared phrase is asked before any of them (`shell_reason`), so a
    template that draws a table is still a template.
    """
    if not any("│" in row for row in drawn):
        return "no-box"  # a rule, a plot fragment or a listing: no boxed shape at all
    if any(JUNCTION_CHARS & set(row) for row in drawn):
        return "table"  # joined from above or the side: a table or a tree, not a chain
    for row in drawn:
        if len(row_cells(row)) >= 2 and not ARROW_RE.search(row.replace("│", "")):
            return "columns"  # two pieces side by side and no arrow between them
    text = "\n".join(drawn)
    if COORDINATE_RE.search(text):
        return "coordinate"
    if identifiers(text):
        return "name"
    if ARROW_RE.search(text) and any(label.isdigit() for label in box_labels(drawn)):
        return "number"  # a numbered pipeline: the steps are named by number, not by name
    return ""


def shell_reason(body: list[str], phrases: tuple[str, ...] = ()) -> str:
    """Why this fence body carries no content of its own, '' when it carries some.

    The book's declared sentence is asked first and answers alone: ``template_phrases`` are
    the sentences this book's template writes, so a body carrying one is that template's
    output whatever shapes it happens to draw. The structural test below is the fallback
    for a book that declares nothing, or for a fence the template did not write.

    A body carrying a `<!-- 示意：… -->` row is exempt: that row says the drawing explains an
    idea rather than rendering declarations, and an abstract flow has no source name to
    carry. The exemption is not free — an author could silence a shell by adding that row,
    which is why `manuscript/figure_provenance.py` counts and reviews every `示意：` claim.
    """
    joined = "\n".join(body)
    if any(phrase in joined for phrase in phrases):
        return "template"
    if _mdfigures.conceptual_row(body) is not None:
        return ""
    rows = content_rows(body)
    drawn = drawn_rows(rows)
    if not drawn:
        return ""
    if real_drawing(drawn):
        return ""
    labels = box_labels(drawn)
    if not labels:
        return ""  # nothing is written in any box: a fragment of a picture, not a shell
    first_drawn = next(index for index, row in enumerate(rows) if _mdutil.DRAWING_RE.search(row))
    if any(not _mdutil.DRAWING_RE.search(row) for row in rows[first_drawn + 1 :]):
        return ""  # the labels hang off the chain outside the boxes: that is a real chain
    if any(len(label) > LABEL_CHARS for label in labels):
        return ""
    if len(labels) > LABEL_CELLS:
        return ""
    return "no-content"


# --- one table past the row budget -------------------------------------------------------
# The shape is `audit/book_quality.py`'s: a blank-line-separated block, the `| `-prefixed
# lines in it, less the header row and the separator row. A block without table rows
# therefore counts as -2 rather than 0, and `max_table_rows` keeps that value — it is the
# number the gate's per-file reading has always printed.
TABLE_BLOCK_SEPARATOR = "\n\n"
TABLE_ROW_PREFIX = "| "


def _table_rows_in(block: str) -> int:
    """Body rows in one blank-line-separated block: its `| ` rows less header and separator."""
    return sum(1 for row in block.split("\n") if row.startswith(TABLE_ROW_PREFIX)) - 2


def table_block_rows(text: str) -> list[tuple[int, int]]:
    """(1-based first line, body rows) for every blank-line-separated block of `text`."""
    blocks = text.split(TABLE_BLOCK_SEPARATOR)
    out: list[tuple[int, int]] = []
    offset = 0
    for index, block in enumerate(blocks):
        out.append((offset + 1, _table_rows_in(block)))
        offset += block.count("\n") + (len(TABLE_BLOCK_SEPARATOR) if index < len(blocks) - 1 else 0)
    return out


def max_table_rows(text: str) -> int:
    """The widest single table in `text`, in body rows — what `[quality]` judges per file."""
    return max((rows for _line, rows in table_block_rows(text)), default=0)


def table_row_budget() -> int:
    """The single-table row budget this book declares in `style.json [quality]`."""
    return int((_config.STYLE_POLICY.get("quality") or {}).get("max_table_rows", 20))


def overlong_tables(text: str, budget: int | None = None) -> list[Finding]:
    """Blocks holding a table past the row budget, with the line to shorten it at."""
    limit = table_row_budget() if budget is None else budget
    return [
        Finding(line, f"table has {rows} body rows > {limit}")
        for line, rows in table_block_rows(text)
        if rows > limit
    ]


# --- the four shapes, as a write runs them ----------------------------------------------
def caption_topic(text: str, path: str) -> list[Finding]:
    """A caption that names another figure's subject — `audit/captions.py`'s TOPIC rule."""
    return [Finding(drift.line, drift.message) for drift in topic_drifts(text.split("\n"))]


def table_overrun(text: str, path: str) -> list[Finding]:
    """A table past `[quality] max_table_rows` — `audit/book_quality.py`'s table reading."""
    return overlong_tables(text)


def adjacent_punctuation(text: str, path: str) -> list[Finding]:
    """Two sentence marks in a row — `audit/style_rules.py`'s PUNCT rule, on prose lines."""
    lines = text.split("\n")
    in_fence = _mdutil.fence_mask(lines)
    out: list[Finding] = []
    for index, raw in enumerate(lines):
        if in_fence[index] or not prose_line(raw):
            continue
        out.extend(Finding(index + 1, detail) for _kind, detail in punctuation_marks(raw.strip()))
    return out


def placeholder_fence(text: str, path: str) -> list[Finding]:
    """A drawing fence that draws nothing of its own — `audit/placeholders.py`'s fingerprint."""
    lines = text.split("\n")
    phrases = template_phrases()
    out: list[Finding] = []
    for start, _mark, body in drawing_fences(lines):
        why = shell_reason(body, phrases)
        if why:
            out.append(Finding(start + 1, f"drawing fence carries no content of its own ({why})"))
    return out


CAPTION_TOPIC = Check("caption-topic", caption_topic)
TABLE_OVERRUN = Check("table-overrun", table_overrun)
ADJACENT_PUNCTUATION = Check("adjacent-punctuation", adjacent_punctuation)
PLACEHOLDER_FENCE = Check("placeholder-fence", placeholder_fence)

SHAPES: dict[str, Check] = {
    check.name: check
    for check in (CAPTION_TOPIC, TABLE_OVERRUN, ADJACENT_PUNCTUATION, PLACEHOLDER_FENCE)
}
"""Every shape a write can be checked against, under the name its refusals report."""

MANUSCRIPT_SHAPES = (CAPTION_TOPIC, TABLE_OVERRUN, ADJACENT_PUNCTUATION, PLACEHOLDER_FENCE)
"""What a whole manuscript file has to satisfy before it may be written."""


def resolve(checks: Sequence[Check | str] | None) -> list[Check]:
    """The shapes to run: a name is looked up in the registry, a `Check` passes through.

    An unknown name raises rather than skipping: a writer that asked for a shape by a
    mistyped name would otherwise write with one check fewer than it believes it has.
    """
    if checks is None:
        return list(MANUSCRIPT_SHAPES)
    out: list[Check] = []
    for check in checks:
        if isinstance(check, str):
            known = SHAPES.get(check)
            if known is None:
                raise KeyError(f"unknown write check {check!r}; known: {sorted(SHAPES)}")
            out.append(known)
        else:
            out.append(check)
    return out


def judge(text: str, path: str, checks: Sequence[Check | str] | None = None) -> list[Refusal]:
    """Every finding of every requested shape, in check order, without writing anything."""
    refusals: list[Refusal] = []
    for check in resolve(checks):
        for finding in check.judge(text, path):
            refusals.append(Refusal(check.name, finding.line, finding.message))
    return refusals


def write_checked(
    path: str, text: str, checks: Sequence[Check | str] | None = None
) -> list[Refusal]:
    """Write `text` to `path` only when every shape passes; return what refused it otherwise.

    The checks run over the candidate text, never over the file: a text that would be
    refused leaves the manuscript exactly as it was, and the refusals carry 1-based line
    numbers in the candidate — the only version the caller can still repair. An empty list
    means the file was written.
    """
    refusals = judge(text, path, checks)
    if refusals:
        return refusals
    _fsutil.write_text(path, text)
    return []


# --- the write entries: one call per shape, for the writers that take them over ---------
# Each entry is a writer's whole interface to the shape it owns. `manuscript/` and `core/`
# import these instead of opening a manuscript file themselves; a writer that rewrites a
# whole file in one go (`manuscript/rewrite.py`, `core/apply_proposal.py`) calls
# `write_checked` with no `checks`, which runs every shape in `MANUSCRIPT_SHAPES`.
def write_prose(path: str, text: str) -> list[Refusal]:
    """Write prose, refusing the two-marks-in-a-row a batch rewrite leaves (`：。`)."""
    return write_checked(path, text, (ADJACENT_PUNCTUATION,))


def write_caption_block(path: str, text: str) -> list[Refusal]:
    """Write a figure — caption and the fence under it — when the caption names what is drawn.

    The entry for a writer that rewrites a caption (`manuscript/figure_provenance.py`
    rewrites the `源：` row and the caption above it).
    """
    return write_checked(path, text, (CAPTION_TOPIC,))


def write_drawing(path: str, text: str) -> list[Refusal]:
    """Write a drawing fence only when it draws something of its own, not a template.

    The entry for a writer that redraws a fence (`manuscript/diagram_assets.py` and
    `manuscript/figure_provenance.py` both write fence bodies).
    """
    return write_checked(path, text, (PLACEHOLDER_FENCE,))


def write_table(path: str, text: str) -> list[Refusal]:
    """Write a table when the widest one fits `[quality] max_table_rows`."""
    return write_checked(path, text, (TABLE_OVERRUN,))
