#!/usr/bin/env python3
"""Clip text to a complete boundary without mid-sentence or unclosed-bracket cuts."""

from __future__ import annotations

_CLIP_BRACKETS = {"(": ")", "[": "]", "{": "}", "（": "）", "【": "】", "「": "」", "《": "》"}


def _balanced_clip(text: str) -> bool:
    """Whether brackets and inline code close inside a clipped prefix."""
    stack: list[str] = []
    in_code = False
    for char in text:
        if char == "`":
            in_code = not in_code
            continue
        if in_code:
            continue
        if char in _CLIP_BRACKETS:
            stack.append(_CLIP_BRACKETS[char])
        elif char in _CLIP_BRACKETS.values():
            if not stack or stack.pop() != char:
                return False
    return not stack and not in_code


def clip_complete(value: object, limit: int, *, mark: str = "") -> str:
    """Clip text to a budget at a complete boundary without cutting a sentence/bracket.

    The old `text[:limit-1] + "…"` helpers left mid-sentence fragments and unclosed
    parentheses in tables and fallbacks, which readers cannot distinguish from a fact
    the source states. This keeps the longest prefix that ends at sentence or clause
    punctuation, falls back to a word space, and trims until brackets and code spans are
    balanced. No ellipsis is appended unless the caller asks for one explicitly.
    """
    text = " ".join(str(value or "").split())
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    window = text[:limit]
    for marks in ("。！？!?；;", "，,、：:"):
        for index in range(len(window) - 1, 0, -1):
            if window[index] not in marks:
                continue
            prefix = window[: index + (1 if marks[0] != "，" else 0)].rstrip()
            if prefix and _balanced_clip(prefix):
                return prefix + (mark if mark and not prefix.endswith(mark) else "")
    for index in range(len(window) - 1, 0, -1):
        if window[index].isspace():
            prefix = window[:index].rstrip()
            if prefix and _balanced_clip(prefix):
                return prefix + mark
    prefix = window
    while prefix and not _balanced_clip(prefix):
        prefix = prefix[:-1]
    prefix = prefix.rstrip()
    return prefix + mark if prefix else ""

