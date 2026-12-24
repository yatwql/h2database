#!/usr/bin/env python3
"""Shared lexical building blocks for the language analyzers.

Grammar stays in each adapter: a language decides where its packages, types,
visibility and calls come from. What is language-agnostic is the *shape* work
around that grammar — blanking comments and literals while keeping offsets and
line numbers, grouping consecutive comment lines into one rule block, matching
the rule words, and pulling the first quoted message out of a source line. Those
pieces live here so a new adapter inherits them instead of copying them.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from lib._clip import clip_complete

INVARIANT_WORDS = ("never", "always", "must", "必须", "绝不", "只会")
INVARIANT_LIMIT = 120
# Assertion helpers (`assert`, `_assert`, `assertf`, ...) raise or panic on failure.
ASSERT_CALL_RE = re.compile(r"(?<![\w.])(_?assert\w*)\s*\(", re.IGNORECASE)
# Sentences that explain a design choice or its cost, independent of language and repo.
RATIONALE_CUE_RE = re.compile(
    r"(?:"
    r"because|otherwise|avoid|prevent|instead(?:\s+of)?|rather\s+than|"
    r"overestimate|underestimate|would\s+be\s+bad|at\s+the\s+cost|trade-?off|"
    r"works?\s+well|by\s+default|so\s+that|in\s+order\s+to|"
    r"safe(?:ly|ty)?|concurrent|early|lower\b|same\b.{0,40}\bboth|"
    r"both\b.{0,40}\bsame|ignore\b.{0,30}\bif|if\b.{0,30}\bflag|since\b|"
    r"only\s+(?:safe|used|for)|however|but\s+not|not\s+necessary|"
    r"故意|避免|否则|因为|防止|代价|权衡|提前|安全|并发|高估|低估|保守|默认|只在|仅"
    r")",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class LexicalSpec:
    """How one language spells comments and literals.

    ``literal_end`` is the escape hatch for literals whose closer is not the
    opener itself (Rust raw strings): it receives the text and the opener index
    and returns the index just past the literal, or ``None`` to fall through.
    """

    line_comment: str = "//"
    block_start: str = "/*"
    block_end: str = "*/"
    strings: tuple[str, ...] = ('"',)
    multiline: tuple[str, ...] = ()
    escapes: bool = True
    nested_block_comments: bool = False
    line_continuation: bool = False
    literal_end: Callable[[str, int], int | None] | None = None


def _blank(text: str) -> str:
    return "".join(ch if ch == "\n" else " " for ch in text)


def _line_comment_end(text: str, i: int, spec: LexicalSpec) -> int:
    n = len(text)
    if not spec.line_continuation:
        end = text.find("\n", i)
        return n if end < 0 else end
    j = i + len(spec.line_comment)
    while j < n:
        nl = text.find("\n", j)
        if nl < 0:
            return n
        k = nl - 1
        if k >= j and text[k] == "\r":
            k -= 1
        slashes = 0
        while k >= j and text[k] == "\\":
            slashes += 1
            k -= 1
        if slashes % 2 == 1:
            j = nl + 1
            continue
        return nl
    return n


def _block_comment_end(text: str, i: int, spec: LexicalSpec) -> int:
    n = len(text)
    start = i + len(spec.block_start)
    if not spec.nested_block_comments:
        end = text.find(spec.block_end, start)
        return n if end < 0 else end + len(spec.block_end)
    depth, j = 1, start
    while j < n and depth:
        opener = text.find(spec.block_start, j)
        closer = text.find(spec.block_end, j)
        if closer < 0:
            return n
        if 0 <= opener < closer:
            depth += 1
            j = opener + len(spec.block_start)
        else:
            depth -= 1
            j = closer + len(spec.block_end)
    return j


def _comment_end(text: str, i: int, ch: str, spec: LexicalSpec) -> tuple[int, bool] | None:
    if spec.line_comment and ch == spec.line_comment[:1] and text.startswith(spec.line_comment, i):
        return _line_comment_end(text, i, spec), False
    if spec.block_start and ch == spec.block_start[:1] and text.startswith(spec.block_start, i):
        return _block_comment_end(text, i, spec), True
    return None


def _quoted_end(text: str, i: int, quote: str, spec: LexicalSpec) -> int:
    j = i + 1
    while j < len(text) and text[j] != quote and text[j] != "\n":
        if spec.escapes and text[j] == "\\":
            if spec.line_continuation and text.startswith("\r\n", j + 1):
                j += 3
                continue
            if not spec.line_continuation and text[j + 1 : j + 2] in ("\n", "\r"):
                break
            j += 2
        else:
            j += 1
    return min(j + 1, len(text))


def _literal_end(text: str, i: int, ch: str, spec: LexicalSpec, multiline: list[str]) -> int:
    if spec.literal_end is not None:
        end = spec.literal_end(text, i)
        if end is not None and end > i:
            return min(end, len(text))
    opened = next((marker for marker in multiline if text.startswith(marker, i)), "")
    if opened:
        end = text.find(opened, i + len(opened))
        return len(text) if end < 0 else end + len(opened)
    if ch in spec.strings:
        return _quoted_end(text, i, ch, spec)
    return -1


class _Comments(list):
    """Comment rows as ``(line, body, is_block)`` plus each row's end line.

    The tuple shape is part of the adapter contract; keeping end lines beside
    the rows lets span helpers count multi-line block comments and continued
    line comments without changing what callers unpack.
    """

    def __init__(self, rows: list[tuple[int, str, bool]], ends: list[int]):
        super().__init__(rows)
        self.ends = ends


def scan(text: str, spec: LexicalSpec = LexicalSpec()) -> tuple[str, list[tuple[int, str, bool]]]:
    """Blank comments and literals; collect comments as ``(line, body, is_block)``."""
    code: list[str] = []
    rows: list[tuple[int, str, bool]] = []
    ends: list[int] = []
    multiline = sorted(spec.multiline, key=len, reverse=True)
    i, n, lineno = 0, len(text), 1
    while i < n:
        ch = text[i]
        comment = _comment_end(text, i, ch, spec)
        if comment is not None:
            end, is_block = comment
            segment = text[i:end]
            end_line = lineno + segment.count("\n")
            if is_block:
                inner = segment[
                    len(spec.block_start) : -len(spec.block_end)
                    if segment.endswith(spec.block_end)
                    else None
                ]
                cleaned = []
                for part in inner.split("\n"):
                    text_part = part.strip()
                    if text_part.startswith("*"):
                        text_part = text_part[1:].strip()
                    cleaned.append(text_part)
                body = " ".join(" ".join(cleaned).split())
            else:
                body = text[i + len(spec.line_comment) : end].strip()
                if spec.line_continuation:
                    body = re.sub(r"[ \t]*\\\r?\n[ \t]*", " ", body).strip()
            rows.append((lineno, body, is_block))
            ends.append(end_line)
            lineno = end_line
            code.append(_blank(segment))
            i = end
            continue
        end = _literal_end(text, i, ch, spec, multiline)
        if end >= 0:
            segment = text[i:end]
            lineno += segment.count("\n")
            code.append(_blank(segment))
            i = end
            continue
        if ch == "\n":
            lineno += 1
        code.append(ch)
        i += 1
    return "".join(code), _Comments(rows, ends)


def _directive(body: str) -> bool:
    """Whether a comment line is a tool/build directive rather than documentation."""
    return body.startswith(("go:", "+build", "line ", "nolint"))


def _block_end_line(lines: list[str], start: int) -> int:
    for idx in range(start - 1, len(lines)):
        if "*/" in lines[idx]:
            return idx + 1
    return len(lines)


def _comment_ends(comments: Sequence[tuple[int, str, bool]], lines: list[str]) -> list[int]:
    stored = getattr(comments, "ends", None)
    if isinstance(stored, list) and len(stored) == len(comments):
        return stored
    ends: list[int] = []
    for start, body, is_block in comments:
        if is_block:
            ends.append(_block_end_line(lines, start))
        else:
            ends.append(start + body.count("\n"))
    return ends


def comment_lines(text: str, comments: Sequence[tuple[int, str, bool]]) -> set[int]:
    """Every 1-based line number a scanned comment covers."""
    lines = text.split("\n")
    ends = _comment_ends(comments, lines)
    covered: set[int] = set()
    for (start, _body, _is_block), end in zip(comments, ends, strict=True):
        covered.update(range(start, end + 1))
    return covered


def doc_before(
    text: str,
    comments: Sequence[tuple[int, str, bool]],
    line: int,
    skip_directives: bool = True,
    doc_markers: str = "",
) -> str:
    """Joined body of the comment block immediately above 1-based ``line``.

    Only a block comment ending on ``line - 1`` or a contiguous run of ``//``
    comments ending there counts as the declaration's doc. Directive lines
    (``//go:build``, ``// +build``, ``//line``) are skipped so a build tag is
    never read as the doc of the declaration below it. ``doc_markers`` strips
    language doc prefixes left by the line-comment split (Rust `///`/`//!`).
    """
    if line <= 1:
        return ""
    lines = text.split("\n")
    ends = _comment_ends(comments, lines)
    block_ends: dict[int, str] = {}
    line_ends: dict[int, tuple[int, str]] = {}
    for (start, body, is_block), end in zip(comments, ends, strict=True):
        if is_block:
            block_ends[end] = body
        else:
            line_ends[end] = (start, body)
    above = line - 1
    if above in block_ends:
        return block_ends[above]
    parts: list[str] = []
    cursor = above
    while cursor in line_ends:
        start, body = line_ends[cursor]
        if doc_markers:
            body = body.lstrip(doc_markers).strip()
        if not (skip_directives and _directive(body)):
            parts.append(body)
        cursor = start - 1
    return " ".join(reversed(parts))


def clip_text(value: object, limit: int) -> str:
    """Clip a source fact at a complete sentence, clause or word boundary.

    A hard character slice ended comments in the middle of a word (`50% bu`, `sorted o`),
    which reads as a different fact from the one the source states. This keeps a whole
    boundary and never adds an ellipsis to a table/quote cell.
    """
    return clip_complete(value, limit)


def states_rule(text: str, words: Sequence[str] = INVARIANT_WORDS) -> bool:
    """Whether a comment states a rule, by the words in ``words``."""
    lowered = text.lower()
    return any(
        re.search(rf"\b{word}\b", lowered) if word.isascii() else word in text for word in words
    )


def _rule_word_pos(piece: str, words: Sequence[str]) -> int:
    for word in words:
        pattern = rf"\b{re.escape(word)}\b" if word.isascii() else re.escape(word)
        found = re.search(pattern, piece)
        if found:
            return found.start()
    return 0


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) spans of sentences, keeping dots inside identifiers intact."""
    spans: list[tuple[int, int]] = []
    start = 0
    for index, char in enumerate(text):
        boundary = char in "。！？" or (
            char in ".!?" and (index + 1 == len(text) or text[index + 1].isspace())
        )
        if boundary:
            spans.append((start, index + 1))
            start = index + 1
    if start < len(text) and text[start:].strip():
        spans.append((start, len(text)))
    return spans


def _joined_parts(parts: list[tuple[int, str]]) -> tuple[str, list[tuple[int, int]]]:
    joined_parts: list[str] = []
    starts: list[tuple[int, int]] = []
    offset = 0
    for lineno, body in parts:
        text = " ".join(body.split())
        if not text:
            continue
        starts.append((offset, lineno))
        joined_parts.append(text)
        offset += len(text) + 1
    return " ".join(joined_parts), starts


def _line_at_offset(starts: list[tuple[int, int]], offset: int, fallback: int = 0) -> int:
    lineno = fallback
    for part_offset, part_line in reversed(starts):
        if part_offset <= offset:
            lineno = part_line
            break
    return lineno


def _rule_rows_for_parts(
    parts: list[tuple[int, str]], words: Sequence[str], limit: int
) -> list[dict]:
    joined, starts = _joined_parts(parts)
    fallback = parts[0][0] if parts else 0
    rows: list[dict] = []
    for start_at, end_at in _sentence_spans(joined):
        raw_piece = joined[start_at:end_at]
        piece = raw_piece.strip()
        if not piece or not states_rule(piece, words):
            continue
        lead = len(raw_piece) - len(raw_piece.lstrip())
        word_at = _rule_word_pos(piece, words)
        lineno = _line_at_offset(starts, start_at + lead + word_at, fallback)
        if len(piece) > limit:
            start = max(0, word_at - 60)
            if start > 0:
                space = piece.find(" ", start)
                if 0 <= space < word_at:
                    start = space + 1
            piece = piece[start:]
        rows.append({"line": lineno, "text": clip_text(piece, limit)})
    return rows


def _rationale_rows_for_parts(
    parts: list[tuple[int, str]], limit: int, *, block_start: int = 0
) -> list[dict]:
    """One rationale row per comment paragraph, quoted verbatim in source order.

    A paragraph is kept whole when any of its sentences carries a rationale cue, and
    anchored at the paragraph's first source line. Slicing sentences out of one
    paragraph and re-sorting them (the old behaviour gave every sentence the block
    start line and tied on text) reversed sentence order and produced a quote the
    source never contained.
    """
    joined, starts = _joined_parts(parts)
    fallback = parts[0][0] if parts else 0
    if not joined.strip():
        return []
    if not any(
        RATIONALE_CUE_RE.search(joined[start:end]) for start, end in _sentence_spans(joined)
    ):
        return []
    anchor_line = starts[0][1] if starts else (block_start or fallback)
    return [{"line": anchor_line, "text": clip_text(joined, limit)}]


def rule_rows(
    comments: Sequence[tuple[int, str, bool]],
    words: Sequence[str] = INVARIANT_WORDS,
    limit: int = INVARIANT_LIMIT,
) -> list[dict]:
    """Rule-stating sentences from comment blocks as ``{line, text}`` rows.

    A blank comment line splits paragraphs, and a paragraph is reduced to the sentence(s)
    that actually state a rule. A doc comment whose later sentence contains "must" no
    longer promotes its ordinary opening sentence ("Begin starts a new transaction.") to
    an invariant row.
    """
    rows: list[dict] = []
    parts: list[tuple[int, str]] = []
    last_end = 0

    def flush() -> None:
        nonlocal parts
        if parts:
            rows.extend(_rule_rows_for_parts(parts, words, limit))
            parts = []

    stored = getattr(comments, "ends", None)
    spans: list[int] = stored if isinstance(stored, list) else []
    if len(spans) != len(comments):
        spans = []
    for idx, (lineno, body, is_block) in enumerate([*comments, (0, "", True)]):
        if is_block:
            flush()
            if body:
                rows.extend(_rule_rows_for_parts([(lineno, body)], words, limit))
            continue
        end_line = spans[idx] if idx < len(spans) else lineno + body.count("\n")
        if not body.strip():
            flush()
            last_end = 0
            continue
        if parts and lineno != last_end + 1:
            flush()
        parts.append((lineno, body))
        last_end = end_line
    flush()
    return sorted(rows, key=lambda row: row["line"])


def rationale_rows(
    comments: Sequence[tuple[int, str, bool]],
    rel: str,
    limit: int = 360,
) -> list[dict]:
    """Design-rationale comment paragraphs in the inventory's fact-row shape.

    A comment block is read the same way as an invariant block: consecutive line comments
    merge into one paragraph, blank lines split paragraphs, and a paragraph is kept when
    any of its sentences carries a rationale cue (reason, alternative, cost or safety
    boundary). Its text stays verbatim in source order and its anchor is the paragraph's
    first source line.
    """
    rows: list[dict] = []
    parts: list[tuple[int, str]] = []
    last_end = 0
    block_start = 0

    def flush() -> None:
        nonlocal parts
        if parts:
            rows.extend(_rationale_rows_for_parts(parts, limit, block_start=block_start))
            parts = []

    stored = getattr(comments, "ends", None)
    spans: list[int] = stored if isinstance(stored, list) else []
    if len(spans) != len(comments):
        spans = []
    for idx, (lineno, body, is_block) in enumerate([*comments, (0, "", True)]):
        if is_block:
            flush()
            block_start = 0
            if body:
                rows.extend(_rationale_rows_for_parts([(lineno, body)], limit))
            continue
        end_line = spans[idx] if idx < len(spans) else lineno + body.count("\n")
        if not body.strip():
            flush()
            last_end = end_line
            continue
        if last_end and lineno != last_end + 1:
            flush()
            block_start = 0
        elif parts and lineno != last_end + 1:
            flush()
            block_start = 0
        if block_start == 0:
            block_start = lineno
        parts.append((lineno, body))
        last_end = end_line
    flush()
    return [
        {"kind": "comment", "text": row["text"], "rel": rel, "line": row["line"]}
        for row in sorted(rows, key=lambda row: row["line"])
    ]


def comment_invariants(
    comments: Sequence[tuple[int, str, bool]],
    rel: str,
    words: Sequence[str] = INVARIANT_WORDS,
    limit: int = INVARIANT_LIMIT,
) -> list[dict]:
    """Comment-block rows in the inventory's invariant shape for one file."""
    return [
        {"kind": "comment", "text": row["text"], "rel": rel, "line": row["line"]}
        for row in rule_rows(comments, words, limit)
    ]


def first_quoted(text: str, limit: int = 48) -> str:
    """First double-quoted string on a line, whitespace-normalised and clipped."""
    start = text.find('"')
    if start < 0:
        return ""
    i = start + 1
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text):
            i += 2
            continue
        if text[i] == '"':
            return clip_text(" ".join(text[start + 1 : i].split()), limit)
        i += 1
    return ""
