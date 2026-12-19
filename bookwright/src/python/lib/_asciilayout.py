#!/usr/bin/env python3
"""Width-bounded ASCII text layout for generated figures (wrapping, boxes, cards)."""

from __future__ import annotations

from lib import _mdutil

BOX_MIN_WIDTH = 12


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


def _wrap(text: str, width: int) -> list[str]:
    """Wrap one text row to the display-column budget without cutting it.

    Breaks at a space or clause punctuation near the right edge when possible; CJK
    text wraps by display column because a long Chinese sentence has no spaces.
    """
    text = str(text or "")
    if width <= 0 or not text:
        return [text[:width]] if width > 0 else []
    out: list[str] = []
    current = ""
    for char in text:
        if _width(current + char) <= width:
            current += char
            continue
        split_at = -1
        for index in range(len(current) - 1, max(0, len(current) - 16), -1):
            if current[index] in " ，,、；;：:。！？)）】」》":
                split_at = index + 1
                break
        if split_at > 0:
            out.append(current[:split_at].rstrip())
            current = current[split_at:].lstrip() + char
        else:
            out.append(current)
            current = char
    if current:
        out.append(current)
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


