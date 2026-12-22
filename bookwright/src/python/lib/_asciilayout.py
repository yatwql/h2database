#!/usr/bin/env python3
"""Width-bounded ASCII text layout for generated figures (wrapping, boxes, cards)."""

from __future__ import annotations

import re

from lib import _mdutil

BOX_MIN_WIDTH = 12
# Source coordinates (`path/file.ext:463`) are one unit: wrapping at `.`, `_` or `:`
# would turn one gate-readable coordinate into two unciteable fragments.
COORDINATE_TOKEN_RE = re.compile(
    r"[A-Za-z0-9_./\\-]*[A-Za-z_][A-Za-z0-9_./\\-]*\.[A-Za-z][A-Za-z0-9_]*:\d+"
)
# Identifiers and dotted calls keep their underscores and dots together too: a broken
# `_fsutil.read_text` turns one diagram step into a symbol (`text`) that no source line
# declares.
IDENTIFIER_TOKEN_RE = re.compile(
    r"[A-Za-z_$][A-Za-z0-9_$]*(?:[._][A-Za-z_$][A-Za-z0-9_$]*)*(?:\(\))?"
)
BREAK_CHARS = " \t，,、；;：:。！？)）】」》/.-_("


def _width(text: str) -> int:
    return _mdutil.display_width(text)


def _fit(text: str, width: int) -> str:
    """Clip one non-prose row (HTML comment/title fallback) to the display budget.

    Prose rows go through `_wrap` so a figure never shows a truncated sentence.
    """
    if width <= 0:
        return ""
    if _width(text) <= width:
        return text
    kept = ""
    for char in text:
        if _width(kept + char) > width:
            break
        kept += char
    return kept


def _protected_spans(text: str, width: int) -> list[tuple[int, int]]:
    """Spans that must not be split when they fit in one display row."""
    spans: list[tuple[int, int]] = []
    for pattern in (_mdutil.INLINE_CODE_RE, COORDINATE_TOKEN_RE, IDENTIFIER_TOKEN_RE):
        for match in pattern.finditer(text):
            start, end = match.span()
            if "\n" in text[start:end] or _width(text[start:end]) > width:
                continue
            spans.append((start, end))
    spans.sort()
    merged: list[tuple[int, int]] = []
    for start, end in spans:
        if merged:
            prev_start, prev_end = merged[-1]
            if start <= prev_end:
                union_end = max(prev_end, end)
                if _width(text[prev_start:union_end]) <= width:
                    merged[-1] = (prev_start, union_end)
                    continue
                if start < prev_end:
                    # Overlapping tokens whose union no longer fits: keep what starts
                    # after the previous span instead of inventing a wider protected one.
                    start = prev_end
                    if start >= end:
                        continue
        merged.append((start, end))
    return merged


def _wrap(text: str, width: int) -> list[str]:
    """Wrap one text row to the display-column budget without cutting it.

    Breaks at a space or clause punctuation near the right edge when possible; CJK
    text wraps by display column because a long Chinese sentence has no spaces.
    Coordinates and inline code tokens stay intact unless the token itself is wider
    than the whole row.
    """
    text = str(text or "")
    if width <= 0 or not text:
        return [text[:width]] if width > 0 else []
    protected = _protected_spans(text, width)
    out: list[str] = []
    start = 0
    index = 0
    length = len(text)
    while index < length:
        if _width(text[start : index + 1]) <= width:
            index += 1
            continue
        # Break before the protected token that this character belongs to, not inside it.
        # A span starting at the current line start cannot yield a break: fall through
        # to the delimiter/hard-cut path instead of re-setting `start` and looping.
        span = next(((s, e) for s, e in protected if s < index < e), None)
        if span is not None and span[0] > start:
            split = span[0]
            line = text[start:split].rstrip()
            if line:
                out.append(line)
            start = split
            while start < length and text[start] in " \t":
                start += 1
            continue
        split_at = -1
        # Break at a clause/identifier delimiter before hard-cutting a token: a method
        # signature such as `BenchResults.ReadOpDuration()` must wrap at `.` or `(`,
        # never in the middle of the identifier (`ReadOpDuratio` / `n()`), and a
        # protected token's internal delimiters are not break points.
        for pos in range(index - 1, start - 1, -1):
            if text[pos] not in BREAK_CHARS:
                continue
            if any(s <= pos < e - 1 for s, e in protected):
                continue
            split_at = pos + 1
            break
        if split_at > start:
            line = text[start:split_at].rstrip()
            if line:
                out.append(line)
            start = split_at
            while start < length and text[start] in " \t":
                start += 1
            if start > index:
                index = start
        elif index > start:
            out.append(text[start:index])
            start = index
        else:
            # A single character wider than the row still goes out on its own.
            index += 1
    if start < length:
        out.append(text[start:])
    return out


def _wrapped(lines: list[str], text: str, width: int) -> None:
    lines.extend(_wrap(text, width))


def _pad(text: str, width: int) -> str:
    return text + " " * max(0, width - _width(text))


def _box(lines: list[str], width: int) -> list[str]:
    """A box-drawing card whose every row is exactly `width` display columns wide."""
    width = int(width)
    if width < 6:
        return _wrap(" ".join(str(line) for line in lines), max(1, width))
    inner = width - 2
    out = ["┌" + "─" * inner + "┐"]
    for line in lines:
        for wrapped in _wrap(str(line), inner - 2) or [""]:
            out.append("│ " + _pad(wrapped, inner - 2) + " │")
    out.append("└" + "─" * inner + "┘")
    return out


def _card(label: str, details: list[str], width: int, *, max_width: int = 44) -> list[str]:
    rows = [str(label), *(str(item) for item in details if str(item))]
    needed = max((_width(row) for row in rows), default=0) + 4
    box_width = min(max(1, width), max(BOX_MIN_WIDTH, min(needed, max_width)))
    return _box(rows, box_width)


def _pack_boxes(cards: list[list[str]], width: int, gap: int = 2) -> list[str]:
    """Lay boxes left to right, wrapping onto a new row before the column budget ends."""
    if not cards:
        return []
    rows: list[list[list[str]]] = []
    current: list[list[str]] = []
    used = 0
    for card in cards:
        card_width = max((_width(line) for line in card), default=0)
        addition = card_width + (gap if current else 0)
        if current and used + addition > width:
            rows.append(current)
            current, used = [card], card_width
        else:
            current.append(card)
            used += addition
    if current:
        rows.append(current)
    out: list[str] = []
    for row in rows:
        widths = [max((_width(line) for line in card), default=0) for card in row]
        height = max((len(card) for card in row), default=0)
        for index in range(height):
            parts = [
                _pad(card[index] if index < len(card) else "", card_width)
                for card, card_width in zip(row, widths, strict=True)
            ]
            out.append(_fit((" " * gap).join(parts), width))
    return out
