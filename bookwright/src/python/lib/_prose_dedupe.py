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
from lib._lazy import config as _config

LIST_PREFIX_RE = re.compile(r"^(\s*[-*+]\s+)(.*)$")
# Exercise prompts are structural like headings: an identical stem in two chapters is
# still that chapter's own exercise, so shared prose dedupe must not delete it.
BOLD_EXERCISE_RE = re.compile(r"^\s*\*\*\d+\.")
# Numbered checklist items and misconception explanations are structural chapter facts:
# dropping their later copy leaves an empty `4.` or a dangling `**为什么**：`.
NUMBERED_ITEM_RE = re.compile(r"^\s*\d+\.\s")
MISREADING_RE = re.compile(r"^\s*(?:[-*]\s+\*\*误区\*\*|\*\*为什么\*\*)")
# Glossary term bullets are structural definitions: two different terms may share a
# numeric clause, and dropping the tail of one would also drop its glossary link.
TERM_LINE_RE = re.compile(r"^\s*[-*+]\s+\*\*(?!误区\*\*)[^*]+\*\*（第\d+章）：")
# Sentences that carry navigation or evidence are always kept: dropping the later copy
# could remove a chapter's only cross-reference or a gate-checked source coordinate.
CROSS_REF_RE = re.compile(r"第\d+章|详见|§\d+")
MIN_KEY_CHARS = 21
# Align whole-line dedupe with the book-quality reader that flags repeated template lines.
LINE_MIN_CHARS = 16
TEMPLATE_CLAUSE_MIN_CHARS = 16
QUOTE_SPAN_RE = re.compile(r"「[^」\n]+」|“[^”\n]+”|『[^』\n]+』")
def _split_clauses_outside_spans(text: str) -> list[str]:
    """Split at sentence punctuation outside inline-code spans.

    Latin `!` and `?` close a clause only when they are attached to a word and whitespace
    or the end follows; a spaced or operator `!` (`tx.pages != nil`, `在 ! tx.writable`)
    is part of the code, and splitting there cut a sentence into `Tx.page 在 tx.pages !`
    and `= nil 时从 tx.pages 取页。`.
    """
    masked = _mdutil.INLINE_CODE_RE.sub(lambda m: "＃" * len(m.group(0)), text)
    endings = set(_mdutil._conf().sentence_endings())
    latin = set(".!?")
    parts: list[str] = []
    start = 0
    for index, char in enumerate(masked):
        if char in endings:
            cut = index + 1
        elif (
            char in latin
            and index > 0
            and not masked[index - 1].isspace()
            and (index + 1 == len(masked) or masked[index + 1].isspace())
        ):
            cut = index + 1
        else:
            continue
        parts.append(text[start:cut])
        start = cut
    parts.append(text[start:])
    return parts



def split_clauses(text: str) -> list[str]:
    """Clauses of one paragraph, split at real sentence ends (outside inline code)."""
    return [piece for piece in _split_clauses_outside_spans(text) if piece.strip()]


def sentence_key(sentence: str) -> str:
    """The same key the manuscript duplicate-sentence metrics use."""
    return _mdutil.TERM_KEY_RE.sub("", sentence)[:40]


def _is_protected(sentence: str) -> bool:
    return bool(CROSS_REF_RE.search(sentence) or _mdutil.SOURCE_CITATION_RE.search(sentence))


def clause_key(clause: str) -> str:
    """Normalized clause identity: code spans become X, whitespace is ignored."""
    text = re.sub(r"^\s*[-*+]\s+", "", clause.strip())
    text = _mdutil.INLINE_CODE_RE.sub("X", text)
    return re.sub(r"\s+", "", text)


def is_quoted_evidence(clause: str) -> bool:
    """A clause quoting source text is evidence, not a reusable template."""
    return bool(QUOTE_SPAN_RE.search(clause))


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
        or TERM_LINE_RE.match(line)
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


def _paragraph_limit() -> int:
    """The book's paragraph budget; long generated blocks split at sentence boundaries."""
    try:
        rules = _config.STYLE_POLICY.get("style_rules") or {}
        return int(rules.get("max_paragraph_chars") or 0)
    except Exception:
        return 0


def dedupe_cross_section_clauses(lines: list[str]) -> list[str]:
    """Drop repeated generated clauses from later sections, keeping their first copy.

    The book-quality gate counts an excess occurrence when the same normalized clause
    appears under two subsections. Removing those later copies at generation time keeps
    template and step boilerplate from accumulating without touching protected facts,
    source quotations, tables, fences or headings.
    """
    out: list[str] = []
    owners: dict[str, str] = {}
    section = ""
    in_fence = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        if stripped.startswith("#"):
            section = stripped
            out.append(line)
            continue
        if not stripped or stripped.startswith(("|", "<!--", ">")):
            out.append(line)
            continue
        match = LIST_PREFIX_RE.match(line)
        prefix = match.group(1) if match else ""
        content = line[len(prefix) :] if match else line
        kept: list[str] = []
        dropped = False
        for segment in _split_clauses_outside_spans(content):
            bare = segment.strip()
            if not bare:
                kept.append(segment)
                continue
            if _is_protected(bare) or is_quoted_evidence(bare):
                kept.append(segment)
                continue
            key = clause_key(bare)
            if len(key) < TEMPLATE_CLAUSE_MIN_CHARS:
                kept.append(segment)
                continue
            owner = owners.get(key)
            if owner is None:
                owners[key] = section
                kept.append(segment)
                continue
            if owner == section:
                kept.append(segment)
                continue
            dropped = True
        rebuilt = prefix + "".join(kept)
        if not rebuilt.strip() or rebuilt.strip() == prefix.strip():
            if dropped:
                continue
            out.append(line)
            continue
        out.append(rebuilt.rstrip())
    return out


STEP_SYMBOL_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+\b")


def _step_symbols(sentence: str) -> set[str]:
    """Dotted call symbols a sentence walks through (`tx.root.spill`, `tx.writeMeta`)."""
    return {match.group(0).lower() for match in STEP_SYMBOL_RE.finditer(sentence)}


def _join_block(block: list[str]) -> str:
    text = ""
    for line in block:
        piece = line.strip()
        if text and _sentences.needs_space(text[-1], piece[:1]):
            text += " "
        text += piece
    return text


def _plain_prose(line: str) -> bool:
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "|", "<!--", ">", "```", "![", "- ", "* ")):
        return False
    return bool(_mdutil.prose_line(line))


def _filter_step_block(
    section: str, block: list[str], seen: list[tuple[str, set[str]]]
) -> list[str]:
    """Drop restated chain sentences from one prose block; keep it whole when emptied."""
    text = _join_block(block)
    sentences = [piece for piece in re.split(r"(?<=[。！？])", text) if piece.strip()]
    kept: list[str] = []
    for sentence in sentences:
        bare = sentence.strip()
        symbols = _step_symbols(bare)
        if len(symbols) >= 3 and not _is_protected(bare) and not is_quoted_evidence(bare):
            owner = next(
                (
                    sec
                    for sec, prev in seen
                    if len(symbols & prev) >= max(2, int(0.6 * len(symbols)))
                ),
                None,
            )
            if owner is not None and owner != section:
                continue
            if owner is None:
                seen.append((section, symbols))
        kept.append(sentence)
    if not kept or not "".join(kept).strip():
        return block
    return _prose_format.wrap_line("".join(kept).strip())


def dedupe_step_chains(lines: list[str]) -> list[str]:
    """Drop later sentences that walk the same call chain another section already told.

    A mechanism walkthrough is identified by the dotted symbols it steps through: when a
    sentence names at least three symbols and most of them repeat an earlier chain told
    under another section, the later sentence is dropped as a restatement. Sentences that
    carry a source coordinate or cross reference are protected, and a block whose every
    sentence would go is kept whole so a section never empties.
    """
    out: list[str] = []
    seen: list[tuple[str, set[str]]] = []
    section = ""
    in_fence = False
    index = 0
    total = len(lines)
    while index < total:
        line = lines[index]
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            out.append(line)
            index += 1
            continue
        if in_fence:
            out.append(line)
            index += 1
            continue
        if stripped.startswith("#"):
            section = stripped
            out.append(line)
            index += 1
            continue
        if not _plain_prose(line):
            out.append(line)
            index += 1
            continue
        block = [line]
        index += 1
        while index < total and _plain_prose(lines[index]):
            block.append(lines[index])
            index += 1
        out.extend(_filter_step_block(section, block, seen))
    return out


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
            or TERM_LINE_RE.match(line)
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
    return _prose_format.normalize_markdown(
        "\n".join(out), paragraph_limit=_paragraph_limit()
    ).split("\n")
