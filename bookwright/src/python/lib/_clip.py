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


def _balanced_text(text: str) -> str:
    """Drop unmatched closing brackets and cut at an unmatched opener.

    A short source excerpt can itself be unbalanced (a comment line that starts or ends
    mid-parenthetical, or an upstream typo such as `… path separator)`). Returning it
    verbatim leaves generated prose with unbalanced delimiters, so normalise it the
    same way `_balanced_clip` protects clipped prefixes while preserving the readable
    content between brackets.
    """
    stack: list[tuple[int, str]] = []
    in_code = False
    drop: set[int] = set()
    for index, char in enumerate(text):
        if char == "`":
            in_code = not in_code
            continue
        if in_code:
            continue
        if char in _CLIP_BRACKETS:
            stack.append((index, _CLIP_BRACKETS[char]))
        elif char in _CLIP_BRACKETS.values():
            if stack and stack[-1][1] == char:
                stack.pop()
            else:
                drop.add(index)
    if stack:
        end = stack[0][0]
        return "".join(char for i, char in enumerate(text[:end]) if i not in drop).rstrip()
    return "".join(char for i, char in enumerate(text) if i not in drop).rstrip()


def clip_complete(value: object, limit: int, *, mark: str = "") -> str:
    """Clip text to a budget at a complete boundary without cutting a sentence/bracket.

    The old `text[:limit-1] + "…"` helpers left mid-sentence fragments and unclosed
    parentheses in tables and fallbacks, which readers cannot distinguish from a fact
    the source states. This keeps the longest prefix that ends at sentence or clause
    punctuation, falls back to a word space, and trims until brackets and code spans are
    balanced. Short source excerpts that are already unbalanced are normalised too, so
    an upstream comment typo cannot leak into prose. No ellipsis is appended unless the
    caller asks for one explicitly.
    """
    text = " ".join(str(value or "").split())
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text if _balanced_clip(text) else _balanced_text(text)
    window = text[:limit]
    # A Latin full stop ends a sentence only when the source has whitespace or the
    # string end after it; dots inside `Type.member`, paths and decimals are not ends.
    sentence_ends = [
        index
        for index, char in enumerate(window)
        if char in "。！？!?；;"
        or (char == "." and index > 0 and (index + 1 >= len(text) or text[index + 1].isspace()))
    ]
    for index in reversed(sentence_ends):
        prefix = window[: index + 1].rstrip()
        if prefix and _balanced_clip(prefix):
            return prefix + (mark if mark and not prefix.endswith(mark) else "")
    for marks in ("，,、：:",):
        for index in range(len(window) - 1, 0, -1):
            if window[index] not in marks:
                continue
            prefix = window[: index + 1].rstrip()
            if prefix and _balanced_clip(prefix):
                return prefix + (mark if mark and not prefix.endswith(mark) else "")
    for index in range(len(window) - 1, 0, -1):
        if window[index].isspace():
            prefix = window[:index].rstrip()
            if prefix and _balanced_clip(prefix):
                return prefix + mark
    prefix = _balanced_text(window).rstrip()
    return prefix + mark if prefix else ""
