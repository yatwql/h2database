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

INVARIANT_WORDS = ("never", "always", "must", "必须", "绝不", "只会")
INVARIANT_LIMIT = 96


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
        if nl > 0 and text[nl - 1] == "\\":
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


def _literal_end(text: str, i: int, ch: str, spec: LexicalSpec, multiline: list[str]) -> int:
    if spec.literal_end is not None:
        end = spec.literal_end(text, i)
        if end is not None:
            return end
    opened = next((marker for marker in multiline if text.startswith(marker, i)), "")
    if opened:
        end = text.find(opened, i + len(opened))
        return len(text) if end < 0 else end + len(opened)
    if ch in spec.strings:
        j = i + 1
        while j < len(text) and text[j] != ch and text[j] != "\n":
            j += 2 if spec.escapes and text[j] == "\\" else 1
        return min(j + 1, len(text))
    return -1


def scan(text: str, spec: LexicalSpec = LexicalSpec()) -> tuple[str, list[tuple[int, str, bool]]]:
    """Blank comments and literals; collect comments as ``(line, body, is_block)``."""
    code: list[str] = []
    comments: list[tuple[int, str, bool]] = []
    multiline = sorted(spec.multiline, key=len, reverse=True)
    i, n, lineno = 0, len(text), 1
    while i < n:
        ch = text[i]
        comment = _comment_end(text, i, ch, spec)
        if comment is not None:
            end, is_block = comment
            segment = text[i:end]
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
            comments.append((lineno, " ".join(body.split()) if is_block else body, is_block))
            lineno += segment.count("\n")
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
    return "".join(code), comments


def _directive(body: str) -> bool:
    """Whether a comment line is a tool/build directive rather than documentation."""
    return body.startswith(("go:", "+build", "line ", "nolint"))


def _block_end_line(lines: list[str], start: int) -> int:
    for idx in range(start - 1, len(lines)):
        if "*/" in lines[idx]:
            return idx + 1
    return len(lines)


def comment_lines(
    text: str, comments: Sequence[tuple[int, str, bool]]
) -> set[int]:
    """Every 1-based line number a scanned comment covers."""
    lines = text.split("\n")
    covered: set[int] = set()
    for start, _body, is_block in comments:
        end = _block_end_line(lines, start) if is_block else start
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
    ends: dict[int, str] = {}
    by_line: dict[int, tuple[str, bool]] = {}
    for start, body, is_block in comments:
        if is_block:
            ends[_block_end_line(lines, start)] = body
        else:
            by_line[start] = (body, is_block)
    above = line - 1
    if above in ends:
        return ends[above]
    parts: list[str] = []
    cursor = above
    while cursor in by_line and not by_line[cursor][1]:
        body = by_line[cursor][0]
        if doc_markers:
            body = body.lstrip(doc_markers).strip()
        if not (skip_directives and _directive(body)):
            parts.append(body)
        cursor -= 1
    return " ".join(reversed(parts))


def states_rule(text: str, words: Sequence[str] = INVARIANT_WORDS) -> bool:
    """Whether a comment states a rule, by the words in ``words``."""
    lowered = text.lower()
    return any(
        re.search(rf"\b{word}\b", lowered) if word.isascii() else word in text for word in words
    )


def rule_rows(
    comments: Sequence[tuple[int, str, bool]],
    words: Sequence[str] = INVARIANT_WORDS,
    limit: int = INVARIANT_LIMIT,
) -> list[dict]:
    """Rule-stating comment blocks as ``{line, text}`` rows, one row per block.

    A block comment is already one unit; consecutive ``//`` lines are merged and
    a non-comment line breaks the run. The rows are returned in source order.
    """
    rows: list[dict] = []
    block: list[str] = []
    start = 0
    last = 0

    def flush() -> None:
        nonlocal block
        if block:
            joined = " ".join(" ".join(part.split()) for part in block)
            if states_rule(joined, words):
                rows.append({"line": start, "text": joined[:limit]})
            block = []

    for lineno, body, is_block in [*comments, (0, "", True)]:
        if is_block:
            flush()
            if body:
                joined = " ".join(body.split())
                if states_rule(joined, words):
                    rows.append({"line": lineno, "text": joined[:limit]})
            continue
        if block and lineno != last + 1:
            flush()
        if not block:
            start = lineno
        block.append(body)
        last = lineno
    flush()
    return sorted(rows, key=lambda row: row["line"])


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
    parts = text.split('"')
    return " ".join(parts[1].split())[:limit] if len(parts) >= 3 else ""
