#!/usr/bin/env python3
"""Sentence reading: where a sentence ends, and what counts as prose around it.

Four gates measure sentences (`audit/prose_quality`, `audit/book_quality`,
`manuscript/compare_prose`, `lib/metrics`) and each once carried its own spelling of the
boundary, so a change to one left the others reading the old way. The boundary and the
prose reduction live here, and `prose_sentences()` is the reading every one of them takes.

The manuscript's line wrap is layout, not text: a paragraph wrapped at a clause mark and
the same paragraph on one line carry the same words. `prose_sentences()` therefore puts a
paragraph's lines back together before splitting, so re-wrapping a chapter moves no
reading — the long-sentence ratio, the average sentence length and the before/after prose
comparison all stay where they were.
"""

from __future__ import annotations

import re

from lib import _mdutil

# A `「…」`, `『…』` or `“…”` quoted source fact is one unit: punctuation inside it is
# the source's, not the book's sentence boundary, so splitters and dedupe keep the span
# intact.
QUOTE_SPAN_RE = re.compile(r"「[^」\n]*」|『[^』\n]*』|“[^”\n]*”")


def sentence_split_re() -> re.Pattern[str]:
    """Sentence boundary for the active language pack, whitespace included.

    `sentence_re` splits on the mark alone, which leaves the following space at the head
    of the next sentence; the prose audits split on mark plus space. Two readers of one
    rule, so the second spelling lives here as well. The mark is matched by a lookbehind
    and only the space is consumed, so `finditer`'s spans say where a sentence begins.

    The language's own endings split on the mark alone (no space follows them). The Latin
    `.`, `!` and `?` split only where whitespace or the end of the text follows AND the
    mark is attached to a word: `!` is also the negation inside a condition
    (`在 ! tx.db.NoSync`), and a space before it means an operator, not a sentence end.
    """
    endings = re.escape(_mdutil._conf().sentence_endings())
    return re.compile(rf"(?<=[{endings}])\s*|(?<=[A-Za-z0-9_)\]][.!?])(?=\s|$)\s*")


# A letter or a digit: the two sides of a break that stood for a space in English prose.
WORD_CHAR_RE = re.compile(r"[A-Za-z0-9]")
# A reference index row (`- `A.b()` — `file:line``) is skipped by the shared
# `_mdutil.reference_only` predicate, so a path's length does not become a sentence.


def needs_space(left: str, right: str) -> bool:
    """Whether the break between two wrapped lines stood for a space (English prose).

    A sentence boundary after `.`, `!` or `?` also stood for a space when the next
    sentence opens with a Latin word; dropping it glued `sizes.The` when a long split
    rejoined the pieces.
    """
    if not left or not right:
        return False
    return bool(
        (WORD_CHAR_RE.match(left[-1]) or left[-1] in ".!?") and WORD_CHAR_RE.match(right[0])
    )


def _glue(left: str, right: str) -> str:
    """Two wrapped lines of one paragraph, put back together.

    A break goes where no space stood (Chinese prose wraps after `，`、`。`; joining with
    a space there would leave a character the unwrapped paragraph does not have). Two
    ASCII word characters keep one space, so an English paragraph reads the same whether
    it is written on one line or wrapped.
    """
    if needs_space(left, right):
        return f"{left} {right}"
    return left + right


def prose_sentences(text: str, *, min_chars: int = 6) -> list[str]:
    """The sentences of one chapter's prose, the same reading however the lines wrap.

    The manuscript's line wrap is layout, but it was landing inside the sentence a reader
    measures: a break after `，` is one character the unwrapped paragraph does not have,
    and that character is what `long_sentence_chars` counts — so re-wrapping a chapter
    moved its long-sentence ratio with no word changed. Joining a paragraph's lines here
    keeps sentence boundaries on the text, where the reader put them.

    Every sentence-level gate reads through here, so "what is a sentence here" has one
    answer: `_mdutil.prose_line` decides what is prose, the join undoes the wrap, and
    `split_sentences` finds the boundaries without cutting inside an inline code span.
    """
    paragraphs: list[list[str]] = []
    run: list[str] = []
    for line in _mdutil.strip_fences(text).split("\n"):
        piece = _mdutil.prose_line(line)
        if piece is None:
            continue
        if not piece:
            if run:
                paragraphs.append(run)
                run = []
            continue
        # A list item or blockquote line is a unit of its own: consecutive `- …` rows
        # are separate statements, not one glued sentence. A continuation line that
        # does not carry the marker (a wrapped item) still joins the item above.
        if _mdutil.LIST_OR_QUOTE_RE.match(piece) and run:
            paragraphs.append(run)
            run = []
        run.append(piece)
    if run:
        paragraphs.append(run)

    blocks: list[str] = []
    for lines in paragraphs:
        block = lines[0]
        for line in lines[1:]:
            block = _glue(block, line)
        # a list item is its own unit: without a terminator a whole bullet run reads as
        # one sentence. Read from the joined block, so a wrapped bullet closes once
        if _mdutil.LIST_OR_QUOTE_RE.match(block) and not _mdutil.closes_line(block):
            block = block.rstrip() + _mdutil._conf().sentence_endings()[0]
        blocks.append(block)
    # Each block is one unit (paragraph or list item): split it on its own so a bullet
    # ending in a closing bracket does not glue the next bullet onto the same sentence.
    sentences: list[str] = []
    for block in blocks:
        if _mdutil.reference_only(block):
            continue
        for sentence in split_sentences(block):
            piece = sentence.strip()
            if len(piece) > min_chars:
                sentences.append(piece)
    return sentences


def split_sentences(text: str) -> list[str]:
    """Split `text` into sentences, never inside an inline code span.

    A dotted name inside a code span carries dots that are not sentence ends; splitting
    there invents a boundary inside a name and shortens both halves. Code spans are masked
    at equal length before the split, so the returned sentences are slices of the original
    text and their lengths are unchanged.

    The boundaries are read with `finditer` and the sentences sliced by their spans: the
    separator swallows the whitespace after the mark, so a cursor advanced by the split
    piece's length loses that whitespace once per sentence and every sentence after the
    first is read from one length further left than it is.
    """
    masked = _mdutil.INLINE_CODE_RE.sub(lambda m: "＃" * len(m.group(0)), text)
    masked = QUOTE_SPAN_RE.sub(lambda m: "＃" * len(m.group(0)), masked)
    # Dots inside identifiers (`Engine.Start`), call chains (`db.meta().freelist`),
    # decimals (`v1.2`) and list ordinals (`2. 再读`, `**1.🟢`) are not sentence ends;
    # mask them at equal length so slices still index the original text. A dot right
    # after a closing bracket belongs to the call chain, not to a sentence stop.
    masked = re.sub(r"(?<=[\w\)\]])\.(?=\w)", "．", masked)
    masked = re.sub(r"(?<=\d)\.(?=\s|[^\d\w])", "．", masked)
    out: list[str] = []
    start = 0
    for boundary in sentence_split_re().finditer(masked):
        out.append(text[start : boundary.start()])
        start = boundary.end()
    out.append(text[start:])
    return out
