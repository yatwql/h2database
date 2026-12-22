#!/usr/bin/env python3
"""Deterministic deduplication for generated prose.

Drafted and template-generated paragraphs tend to restate the same sentence in the
next bullet or the next section. The manuscript metrics key a sentence by its
alphanumeric/CJK text (ignoring markup and punctuation, first 40 characters), so this
module removes later copies with the same key while leaving headings, tables, fences,
captions and structural blockquotes untouched.
"""

from __future__ import annotations

import re

from lib import _mdutil, _prose_format, _sentences

LIST_PREFIX_RE = re.compile(r"^(\s*[-*+]\s+)(.*)$")
# Exercise prompts are structural like headings: an identical stem in two chapters is
# still that chapter's own exercise, so shared prose dedupe must not delete it.
BOLD_EXERCISE_RE = re.compile(r"^\s*\*\*\d+\.")
# Numbered checklist items and misconception explanations are structural chapter facts:
# dropping their later copy leaves an empty `4.` or a dangling `**为什么**：`.
NUMBERED_ITEM_RE = re.compile(r"^\s*\d+\.\s")
MISREADING_RE = re.compile(r"^\s*(?:[-*]\s+\*\*误区\*\*|\*\*为什么\*\*)")
# Sentences that carry navigation or evidence are always kept: dropping the later copy
# could remove a chapter's only cross-reference or a gate-checked source coordinate.
CROSS_REF_RE = re.compile(r"第\d+章|详见|§\d+")
MIN_KEY_CHARS = 21
# Align whole-line dedupe with the book-quality reader that flags repeated template lines.
LINE_MIN_CHARS = 16


def sentence_key(sentence: str) -> str:
    """The same key the manuscript duplicate-sentence metrics use."""
    return _mdutil.TERM_KEY_RE.sub("", sentence)[:40]


def _is_protected(sentence: str) -> bool:
    return bool(CROSS_REF_RE.search(sentence) or _mdutil.SOURCE_CITATION_RE.search(sentence))


def _split_sentences(text: str) -> list[str]:
    """Split on sentence endings without cutting dotted identifiers or titles."""
    masked = _mdutil.INLINE_CODE_RE.sub(lambda m: "＃" * len(m.group(0)), text)
    masked = _sentences.QUOTE_SPAN_RE.sub(lambda m: "＃" * len(m.group(0)), masked)
    endings = set(_mdutil._conf().sentence_endings())
    pieces: list[str] = []
    start = 0
    for index, char in enumerate(masked):
        boundary = char in endings or (
            char in ".!?" and (index + 1 == len(masked) or masked[index + 1].isspace())
        )
        if boundary:
            pieces.append(text[start : index + 1])
            start = index + 1
    if start < len(text):
        pieces.append(text[start:])
    return [piece for piece in pieces if piece.strip()]


def _join_sentences(parts: list[str]) -> str:
    out = ""
    for part in parts:
        if out and _sentences.needs_space(out[-1], part[0]):
            out += " "
        out += part
    return out


def dedupe_sentences(text: str) -> str:
    """Remove repeated sentences inside one prose string, keeping the first copy."""
    seen: set[str] = set()
    kept: list[str] = []
    for sentence in _split_sentences(text):
        stripped = sentence.strip()
        if not stripped:
            continue
        key = sentence_key(stripped)
        if len(key) >= MIN_KEY_CHARS and not _is_protected(stripped):
            if key in seen:
                continue
            seen.add(key)
        kept.append(stripped)
    return _join_sentences(kept)


def _line_pieces(text: str) -> list[str]:
    """Sentences of one line, split the way the manuscript normalization splits them.

    Deduplicating before the long-sentence split keyed the whole clause run, so two
    chapters whose template lines differed only in a figure number kept an identical
    trailing clause after normalization. Splitting first lets that shared clause be
    recognized as a repeat while the chapter-specific leading clause stays.
    """
    pieces: list[str] = []
    for sentence in _split_sentences(text):
        stripped = sentence.strip()
        if not stripped:
            continue
        pieces.extend(_prose_format.split_sentence_list(stripped))
    return pieces


def _keeps_clause(piece: str) -> bool:
    """Whether a kept piece can stand after earlier text was dropped.

    A continuation opening (`再`、`并`、`但`…) is the tail of a dropped clause, not a
    sentence of its own: keeping it would leave the chapter with a fragment.
    """
    stripped = piece.lstrip("*-+ \t")
    return bool(stripped) and stripped[0] not in _prose_format.CONTINUATION_STARTS


def _dedupe_line(line: str, seen: set[str]) -> str:
    if (
        line.strip().startswith(">")
        or BOLD_EXERCISE_RE.match(line)
        or NUMBERED_ITEM_RE.match(line)
        or MISREADING_RE.match(line)
    ):
        return line
    match = LIST_PREFIX_RE.match(line)
    prefix = match.group(1) if match else ""
    content = match.group(2) if match else line
    parts: list[str] = []
    added: list[str] = []
    dropped_before = False
    for piece in _line_pieces(content):
        key = sentence_key(piece)
        tracked = not _is_protected(piece) and len(key) >= MIN_KEY_CHARS
        if tracked and (key in seen or key in added):
            dropped_before = True
            continue
        if dropped_before and not _keeps_clause(piece):
            continue
        if tracked:
            added.append(key)
        dropped_before = False
        parts.append(piece)
    if not parts:
        return ""
    seen.update(added)
    return prefix + _join_sentences(parts)


def dedupe_markdown_lines(lines: list[str], seen: set[str] | None = None) -> list[str]:
    """Drop repeated prose sentences from markdown lines, optionally sharing ``seen``.

    Fenced blocks, headings, tables, comments, captions and blockquotes are preserved
    verbatim. Paragraph/list lines are rewritten with only their first copy of each
    sentence; a line whose every sentence was a repeat is omitted. Consecutive blank
    lines outside fences collapse to one.
    """
    shared = seen if seen is not None else set()
    flat: list[str] = []
    for item in lines:
        flat.extend(str(item).split("\n"))
    out: list[str] = []
    in_fence = False
    previous_blank = False
    for line in flat:
        if line.strip().startswith("```"):
            in_fence = not in_fence
            out.append(line)
            previous_blank = False
            continue
        if in_fence:
            out.append(line)
            continue
        if not line.strip():
            if previous_blank:
                continue
            out.append(line)
            previous_blank = True
            continue
        previous_blank = False
        if _mdutil.prose_line(line, keep_blockquotes=True) is None:
            out.append(line)
            continue
        content = line.strip()
        structural = bool(
            BOLD_EXERCISE_RE.match(line)
            or NUMBERED_ITEM_RE.match(line)
            or MISREADING_RE.match(line)
        )
        pieces = _line_pieces(content)
        protected = any(_is_protected(piece) for piece in pieces)
        line_key = (
            "\x00line:" + content
            if not structural and not protected and len(content) >= LINE_MIN_CHARS
            else ""
        )
        if line_key and line_key in shared:
            continue
        rewritten = _dedupe_line(line, shared)
        if rewritten:
            if line_key:
                shared.add(line_key)
            out.append(rewritten)
    return _prose_format.normalize_markdown("\n".join(out)).split("\n")
