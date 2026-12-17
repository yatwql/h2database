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
    literal_end: Callable[[str, int], int | None] | None = None


def _blank(text: str) -> str:
    return "".join(ch if ch == "\n" else " " for ch in text)


def scan(text: str, spec: LexicalSpec = LexicalSpec()) -> tuple[str, list[tuple[int, str, bool]]]:
    """Blank comments and literals; collect comments as ``(line, body, is_block)``."""
    code: list[str] = []
    comments: list[tuple[int, str, bool]] = []
    multiline = sorted(spec.multiline, key=len, reverse=True)
    i, n, lineno = 0, len(text), 1
    while i < n:
        ch = text[i]
        if spec.literal_end is not None:
            end = spec.literal_end(text, i)
            if end is not None:
                segment = text[i:end]
                lineno += segment.count("\n")
                code.append(_blank(segment))
                i = end
                continue
        if ch == spec.line_comment[:1] and text.startswith(spec.line_comment, i):
            marker = len(spec.line_comment)
            end = text.find("\n", i)
            end = n if end < 0 else end
            comments.append((lineno, text[i + marker : end].strip(), False))
            code.append(" " * (end - i))
            i = end
            continue
        if spec.block_start and ch == spec.block_start[:1] and text.startswith(spec.block_start, i):
            start = i + len(spec.block_start)
            end = text.find(spec.block_end, start)
            end = n if end < 0 else end + len(spec.block_end)
            segment = text[i:end]
            body = segment[len(spec.block_start) : len(segment) - len(spec.block_end)]
            comments.append((lineno, " ".join(body.split()), True))
            lineno += segment.count("\n")
            code.append(_blank(segment))
            i = end
            continue
        opened = next((marker for marker in multiline if text.startswith(marker, i)), "")
        if opened:
            end = text.find(opened, i + len(opened))
            end = n if end < 0 else end + len(opened)
            segment = text[i:end]
            lineno += segment.count("\n")
            code.append(_blank(segment))
            i = end
            continue
        if ch in spec.strings:
            j = i + 1
            while j < n and text[j] != ch and text[j] != "\n":
                j += 2 if spec.escapes and text[j] == "\\" else 1
            j = min(j + 1, n)
            code.append(_blank(text[i:j]))
            i = j
            continue
        if ch == "\n":
            lineno += 1
        code.append(ch)
        i += 1
    return "".join(code), comments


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
