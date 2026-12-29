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
TERM_LINE_RE = _prose_format.TERM_LINE_RE
# Sentences that carry navigation or evidence are always kept: dropping the later copy
# could remove a chapter's only cross-reference or a gate-checked source coordinate.
CROSS_REF_RE = re.compile(r"第\d+章|详见|§\d+")
MIN_KEY_CHARS = 21
# Align whole-line dedupe with the book-quality reader that flags repeated template lines.
LINE_MIN_CHARS = 16
TEMPLATE_CLAUSE_MIN_CHARS = 16
QUOTE_SPAN_RE = _sentences.QUOTE_SPAN_RE


def _split_clauses_outside_spans(text: str) -> list[str]:
    """Split at sentence punctuation outside inline-code and quoted spans.

    Latin `!` and `?` close a clause only when they are attached to a word and whitespace
    or the end follows; a spaced or operator `!` (`tx.pages != nil`, `在 ! tx.writable`)
    is part of the code, and splitting there cut a sentence into `Tx.page 在 tx.pages !`
    and `= nil 时从 tx.pages 取页。`.
    """
    masked = _mdutil.INLINE_CODE_RE.sub(lambda m: "＃" * len(m.group(0)), text)
    masked = _sentences.QUOTE_SPAN_RE.sub(lambda m: "＃" * len(m.group(0)), masked)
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


STRUCTURED_FACT_MARKERS = ("问题：", "选择：", "不变量：", "失效后果：", "坐标：")
FACT_SENTENCE_MIN_CHARS = 36


def _split_fact_sentences(text: str) -> list[str]:
    """Split only at true sentence ends, keeping `；` clauses inside one fact sentence."""
    masked = _mdutil.INLINE_CODE_RE.sub(lambda m: "＃" * len(m.group(0)), text)
    masked = _sentences.QUOTE_SPAN_RE.sub(lambda m: "＃" * len(m.group(0)), masked)
    masked = re.sub(r"(?<=[\w\)\]])\.(?=\w)", "．", masked)
    masked = re.sub(r"(?<=\d)\.(?=\s|[^\d\w])", "．", masked)
    endings = set(_mdutil.sentence_end_marks())
    pieces: list[str] = []
    start = 0
    for index, char in enumerate(masked):
        if char not in endings:
            continue
        if char in ".!?" and (
            (index > 0 and masked[index - 1].isspace())
            or not (index + 1 == len(masked) or masked[index + 1].isspace())
        ):
            continue
        pieces.append(text[start : index + 1])
        start = index + 1
    if start < len(text):
        pieces.append(text[start:])
    return [piece for piece in pieces if piece.strip()]


def _fact_sentence_key(sentence: str) -> str:
    """Fact identity modulo whitespace and source coordinates (code symbols stay)."""

    def mask_coord(match: re.Match[str]) -> str:
        return "X" if _mdutil.SOURCE_CITATION_RE.search(match.group(0)) else match.group(0)

    text = _mdutil.INLINE_CODE_RE.sub(mask_coord, sentence)
    text = _mdutil.SOURCE_CITATION_RE.sub("X", text)
    return re.sub(r"\s+", "", text)


def _sentence_coords(sentence: str) -> set[str]:
    return set(_mdutil.SOURCE_CITATION_RE.findall(sentence))


def _is_fact_sentence(sentence: str, key: str) -> bool:
    return any(marker in sentence for marker in STRUCTURED_FACT_MARKERS) or (
        bool(_sentence_coords(sentence)) and len(key) >= FACT_SENTENCE_MIN_CHARS
    )


def _continues_clause(piece: str) -> bool:
    stripped = piece.lstrip("*-+ \t")
    return bool(stripped) and (
        stripped[0] in _prose_format.CONTINUATION_STARTS or stripped.startswith("否则")
    )


def _dedupe_sentence_clauses(
    sentence: str, section: str, owners: dict[str, dict]
) -> tuple[str, bool]:
    clauses = _split_clauses_outside_spans(sentence)
    kept: list[str] = []
    dropped = False
    for position, clause in enumerate(clauses):
        bare = clause.strip()
        if not bare:
            kept.append(clause)
            continue
        key = clause_key(bare)
        if _is_protected(bare) or is_quoted_evidence(bare) or len(key) < TEMPLATE_CLAUSE_MIN_CHARS:
            kept.append(clause)
            continue
        owner = owners.get("clause:" + key)
        if owner is not None and owner["section"] != section:
            following = next((item.strip() for item in clauses[position + 1 :] if item.strip()), "")
            if following and _continues_clause(following):
                kept.append(clause)
                continue
            dropped = True
            continue
        owners.setdefault("clause:" + key, {"section": section, "coords": set()})
        kept.append(clause)
    return "".join(kept), dropped


def _dedupe_block(content: str, section: str, owners: dict[str, dict]) -> tuple[bool, str]:
    kept: list[str] = []
    changed = False
    for sentence in _split_fact_sentences(content):
        bare = sentence.strip()
        if not bare:
            continue
        if is_quoted_evidence(bare) or CROSS_REF_RE.search(bare):
            kept.append(bare)
            continue
        key = _fact_sentence_key(bare)
        coords = _sentence_coords(bare)
        if _is_fact_sentence(bare, key) or coords:
            owner = owners.get("fact:" + key)
            if owner is not None and owner["section"] != section:
                if coords <= owner["coords"]:
                    changed = True
                    continue
                owner["coords"] |= coords
                kept.append(bare)
                continue
            if owner is None:
                owners["fact:" + key] = {"section": section, "coords": set(coords)}
            else:
                owner["coords"] |= coords
            kept.append(bare)
            continue
        rewritten, dropped = _dedupe_sentence_clauses(bare, section, owners)
        if dropped:
            changed = True
        if rewritten.strip():
            kept.append(rewritten.strip())
    return changed, _join_sentences(kept).strip()


def _block_break(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if stripped.startswith(("```", "#", "|", "<!--", ">", "![")):
        return True
    return bool(LIST_PREFIX_RE.match(line))


def dedupe_cross_section_clauses(lines: list[str]) -> list[str]:
    """Drop repeated generated facts/clauses from later sections, keeping the first copy.

    A logical paragraph/list item is reassembled before matching so a sentence wrapped
    across lines keeps its identity. Long fact sentences (including structured design
    sentences carrying `问题：`/`选择：`/`失效后果：`) are removed whole from a later
    section when every coordinate they carry was already kept earlier; a sentence with a
    new coordinate stays whole so no reference is lost. Quoted evidence, tables, fences,
    blockquotes and headings stay verbatim, and clause-level removal never leaves a
    continuation fragment behind.
    """
    out: list[str] = []
    owners: dict[str, dict] = {}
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
        if not stripped or stripped.startswith(("|", "<!--", ">", "![")):
            out.append(line)
            index += 1
            continue
        start = index
        match = LIST_PREFIX_RE.match(line)
        prefix = match.group(1) if match else ""
        parts = [line[len(prefix) :] if match else line]
        index += 1
        while index < total and not _block_break(lines[index]):
            parts.append(lines[index].strip())
            index += 1
        content = _join_block(parts)
        changed, rebuilt = _dedupe_block(content, section, owners)
        if not changed:
            out.extend(lines[start:index])
            continue
        if not rebuilt:
            continue
        out.extend(_prose_format.wrap_line(prefix + rebuilt, width=_prose_format.WRAP_WIDTH))
    return out


# A sentence opening with a connective or pronoun needs the sentence before it to
# supply its subject; dropping either leaves an `从而…` / `它…` fragment. Only these
# leading words mark a dependency: standalone openers such as `随后` or `失败时` do not.
_SENTENCE_LEAD_RE = re.compile(
    r"^(?:从而|因此|所以|但是?|而且|并且|且|则|否则|它|其|这|该|此|上述|这些)"
)

STEP_SYMBOL_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+\b")
FILE_SYMBOL_RE = re.compile(
    r"\.(?:go|py|java|kt|kts|js|jsx|ts|tsx|rs|c|cc|cpp|cxx|h|hpp|cs|rb|php|swift|lua|sh|sql|scala|m|mm)$",
    re.IGNORECASE,
)


def _step_symbols(sentence: str) -> set[str]:
    """Dotted call symbols a sentence walks through (`tx.root.spill`, `tx.writeMeta`)."""
    return {
        match.group(0).lower()
        for match in STEP_SYMBOL_RE.finditer(sentence)
        if not FILE_SYMBOL_RE.search(match.group(0))
    }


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
    if not stripped or stripped.startswith(("#", "|", "<!--", ">", "```", "![", "- ", "* ", "**")):
        return False
    return bool(_mdutil.prose_line(line))


FACT_BLOCK_MARKERS = ("完整见下表", "代价与边界")
FACT_BLOCK_EXCERPT_RE = re.compile(r"节选\s*\d+\s*/")
FACT_BLOCK_COST_RE = re.compile(r"主干\s*\d+\s*步\s*[、,，]\s*分支\s*\d+\s*个")


def _is_fact_count_block(text: str) -> bool:
    """A fact block carries exact counts; trimming it breaks the count/marker invariant."""
    return bool(
        any(marker in text for marker in FACT_BLOCK_MARKERS)
        or FACT_BLOCK_EXCERPT_RE.search(text)
        or FACT_BLOCK_COST_RE.search(text)
    )


def _block_owner(
    block_symbols: set[str], seen_blocks: list[tuple[str, set[str]]], section: str
) -> set[str] | None:
    if len(block_symbols) < 3:
        return None
    for sec, prev in seen_blocks:
        if sec != section and len(block_symbols & prev) * 5 >= len(block_symbols) * 3:
            return prev
    return None


def _sentence_owner(
    symbols: set[str], seen: list[tuple[str, set[str]]], section: str
) -> str | None:
    if len(symbols) < 3:
        return None
    for sec, prev in seen:
        if len(symbols & prev) * 5 >= len(symbols) * 3:
            return sec
    return None


def _protected_sentence(bare: str, next_bare: str) -> bool:
    """Coordinates, quotes, fact clauses and dependent sentences stay whole."""
    if _is_protected(bare) or is_quoted_evidence(bare):
        return True
    if any(
        token in bare
        for token in ("状态变化写入", "再写", "项写入", "个分支条件", "步骤 ", "完整见下表")
    ):
        return True
    # A sentence opening with a connective or pronoun depends on the sentence before
    # it, so that sentence and its predecessor stay whole; standalone openers such
    # as `随后…` / `失败时…` remain eligible for removal.
    return bool(_SENTENCE_LEAD_RE.match(bare) or _SENTENCE_LEAD_RE.match(next_bare))


def _filter_step_block(
    section: str,
    block: list[str],
    seen: list[tuple[str, set[str]]],
    seen_blocks: list[tuple[str, set[str]]],
) -> list[str]:
    """Drop restated chain sentences from one prose block; keep it whole when emptied.

    Alongside the per-sentence chain match, a block whose whole step-symbol set repeats
    an earlier section's chain drops its sentences whose symbols are already covered
    there; a dependent sentence and its predecessor stay whole, and sentences carrying
    coordinates, quotes or fact-count clauses are always kept.
    """
    text = _join_block(block)
    if _is_fact_count_block(text):
        return block
    sentences = [piece for piece in re.split(r"(?<=[。！？；])", text) if piece.strip()]
    symbol_sets = [_step_symbols(sentence.strip()) for sentence in sentences]
    block_symbols = set().union(*symbol_sets) if symbol_sets else set()
    owner_block = _block_owner(block_symbols, seen_blocks, section)
    kept: list[str] = []
    added: list[set[str]] = []
    for position, sentence in enumerate(sentences):
        bare = sentence.strip()
        symbols = symbol_sets[position]
        next_bare = sentences[position + 1].strip() if position + 1 < len(sentences) else ""
        if _protected_sentence(bare, next_bare):
            kept.append(sentence)
            continue
        if owner_block is not None and symbols and symbols <= owner_block:
            continue
        owner = _sentence_owner(symbols, seen, section)
        if owner is not None and owner != section:
            continue
        if len(symbols) >= 3 and owner is None:
            added.append(symbols)
        kept.append(sentence)
    if not kept or not "".join(kept).strip():
        return block
    seen.extend((section, symbols) for symbols in added)
    if owner_block is None and len(block_symbols) >= 3:
        seen_blocks.append((section, block_symbols))
    return _prose_format.wrap_line("".join(kept).strip())


def dedupe_step_chains(lines: list[str]) -> list[str]:
    """Drop later sentences that walk the same call chain another section already told.

    A mechanism walkthrough is identified by the dotted symbols it steps through: a
    sentence naming at least three symbols with three fifths repeating an earlier chain
    under another section is dropped, and a block whose step-symbol set as a whole
    repeats an earlier chain also drops the sentences whose symbols that chain covers.
    Sentences carrying a source coordinate, cross reference, quote or fact-count clause
    are protected, fact blocks stay whole, and a block whose every sentence would go is
    kept whole so a section never empties.
    """
    out: list[str] = []
    seen: list[tuple[str, set[str]]] = []
    seen_blocks: list[tuple[str, set[str]]] = []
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
        out.extend(_filter_step_block(section, block, seen, seen_blocks))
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
