"""Shared sentence-fragment rules for the drafting contract and manuscript audit.

Both the LLM contract (before a draft is accepted) and `audit/book_consistency.py`
(after the manuscript exists) must agree on what a truncated sentence is; keeping the
patterns in one module prevents one gate from accepting what the other rejects.
"""

from __future__ import annotations

import re

ACTION_TRUNCATION_RE = re.compile(
    r"(?:得到|返回|传入|指向|调用|落入|转为)\s+[A-Za-z_]\w*[.。]"
)
SUBJECTLESS_RE = re.compile(r"^是[^，。；]{1,20}[。]$")
BROKEN_TOKEN_SPACE_RE = re.compile(r"\)\.\s+(?=[a-z_])")


def sentence_fragment_code(piece: str) -> str:
    """Return the fragment kind for one sentence, or empty when it is complete."""
    text = piece.strip()
    if ACTION_TRUNCATION_RE.fullmatch(text):
        return "action"
    if len(text) <= 24 and SUBJECTLESS_RE.match(text):
        return "subjectless"
    return ""


def sentence_fragments(text: str) -> list[tuple[str, str]]:
    """All fragment sentences in a paragraph, in source order."""
    found: list[tuple[str, str]] = []
    for sentence in re.split(r"(?<=[。！？])", text):
        piece = sentence.strip()
        if not piece:
            continue
        code = sentence_fragment_code(piece)
        if code:
            found.append((code, piece))
    return found
