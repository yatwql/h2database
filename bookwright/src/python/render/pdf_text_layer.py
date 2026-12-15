#!/usr/bin/env python3
"""Repair the PDF text layer against the text the build actually wrote.

Chromium builds one `/ToUnicode` CMap per font subset, and for CJK subsets it
occasionally maps a code to a neighbouring code point: this book's 最 came out as
昀 (0x6700 → 0x6600), and a four-line page rendered with Noto turned 用 into the
Kangxi radical form. The glyph on paper is correct — only the searchable layer is
wrong, so copy, search and every downstream text tool see the wrong character.

The defect cannot be found inside the PDF (the file is self-consistent: it says
'昀'), so the repair is driven by ground truth: the merged Markdown the PDF was
rendered from.

  1. count the characters of the source text and of the PDF's text layer;
  2. a character the PDF shows that the source never contains is *suspicious*;
     a character the source contains that the PDF never shows is *missing*;
  3. when the two sides pair up one for one, the mapping is rewritten in place:
     every `/ToUnicode` entry that produces the suspicious character now produces
     the missing one.

The equal-count precondition is what makes the rewrite evidence rather than a
guess: an unequal pair is left alone and reported, and `verify_pdf` then fails the
build instead of shipping a text layer nobody checked.
"""

from __future__ import annotations

import re
from collections import Counter

from lib import metrics, pdf_pages
from pypdf import PdfReader, PdfWriter

CHAR_RE = re.compile(r"[\u3000-\u9fff\uff00-\uffef]")
BFCHAR_RE = re.compile(r"<([0-9A-Fa-f]{2,4})>\s*<([0-9A-Fa-f]{4,6})>")
BFRANGE_RE = re.compile(r"<([0-9A-Fa-f]{2,4})>\s*<([0-9A-Fa-f]{2,4})>\s*<([0-9A-Fa-f]{4,6})>")


def char_counts(text: str) -> Counter:
    """Only the characters a reader would search for: CJK, fullwidth, ideographic space."""
    return Counter(CHAR_RE.findall(text))


def source_counts(merged_md: str) -> Counter:
    """Characters of the merged document — the text the renderers were handed.

    Not the chapter sources: the merge step rewrites markers (a `🟢★` bullet becomes
    `【理解】`), so the chapters are a different text from the one that reached paper.
    """
    try:
        with open(merged_md, encoding="utf-8") as handle:
            return char_counts(handle.read())
    except OSError:  # nothing to compare against; the caller sees an empty baseline
        return Counter()


def pdf_readings(pdf_path: str) -> tuple[Counter, float]:
    """Character counts and CJK spacing from one walk of the file.

    Both questions need every page's text, and that walk is the expensive part of the
    text-layer check, so they are answered together: one extraction, two readings.
    """
    texts = pdf_pages.cached_page_texts(pdf_path)
    counts: Counter = Counter()
    for text in texts:
        counts.update(char_counts(text))
    return counts, metrics.cjk_spacing(texts)


def pdf_counts(pdf_path: str) -> Counter:
    return pdf_readings(pdf_path)[0]


CONTEXT = 8
MIN_VOTES = 4
MIN_MARGIN = 3


def _context_vote(char: str, pdf_text: str, source_text: str) -> tuple[str | None, int, int]:
    """The character the source has where the PDF shows `char`, by its neighbours.

    Counts alone cannot repair a many-to-one mapping (several source characters
    printed as one wrong one). Context can: the eight characters on each side of an
    occurrence identify its position in the source, and the source character sitting
    between them is the one that was meant. Returns (best guess, votes, runner-up).
    """
    votes: Counter = Counter()
    seen = 0
    index = pdf_text.find(char)
    while index != -1 and seen < 60:
        left = pdf_text[max(0, index - CONTEXT) : index]
        right = pdf_text[index + 1 : index + 1 + CONTEXT]
        if len(left) == CONTEXT and len(right) == CONTEXT:
            probe = source_text.find(left)
            while probe != -1:
                at = probe + len(left)
                if source_text[at + 1 : at + 1 + len(right)] == right and at < len(source_text):
                    votes[source_text[at]] += 1
                    break
                probe = source_text.find(left, probe + 1)
        seen += 1
        index = pdf_text.find(char, index + 1)
    ranked = votes.most_common(2)
    if not ranked:
        return None, 0, 0
    best, count = ranked[0]
    runner = ranked[1][1] if len(ranked) > 1 else 0
    return best, count, runner


def plan(
    source_text: str, source: Counter, shown: Counter, pdf_text: str
) -> tuple[dict[str, str], list[str]]:
    """(wrong char → intended char) for every pair the evidence makes unambiguous.

    Two passes, cheapest first.

    1. Arithmetic: the PDF shows a character the source never uses N extra times, and
       another character falls short of its source count by exactly N. Equal-and-unique
       is what makes this evidence rather than a guess.
    2. Context: what is left is a many-to-one mapping (several source characters
       printed as one wrong one), which no count can unpick. The characters around each
       occurrence locate it in the source, and the majority vote must be clear.

    Anything still unexplained is reported, and `verify_pdf` fails the build rather than
    shipping a text layer nobody checked.
    """
    surplus = {char: shown[char] for char in shown if source.get(char, 0) == 0 and shown[char] > 0}
    shortfall = {
        char: source[char] - shown.get(char, 0)
        for char in source
        if source[char] > shown.get(char, 0)
    }
    mapping: dict[str, str] = {}
    notes: list[str] = []
    for char, number in sorted(surplus.items()):
        candidates = [other for other, other_number in shortfall.items() if other_number == number]
        if len(candidates) == 1:
            mapping[char] = candidates[0]
            shortfall.pop(candidates[0])
            surplus.pop(char)
    # second: the same character off by one byte in the high position. Chromium's
    # subset CMaps carry both directions (区 0x533A shown as 刺 0x523A, 升 0x5347 as
    # 則 0x5247), and a stray character has at most two such neighbours — so "exactly
    # one of them is a character the book uses and the text layer lacks" is a decision
    for char, number in sorted(list(surplus.items())):
        # pass one already removed every mapped character from `surplus`
        if char in mapping:  # pragma: no cover
            continue
        candidates = [
            chr(code)
            for code in (ord(char) - 0x100, ord(char) + 0x100)
            if 0 < code < 0x110000 and chr(code) in shortfall
        ]
        if len(candidates) == 1:
            mapping[char] = candidates[0]
            shortfall[candidates[0]] = max(0, shortfall[candidates[0]] - number)
            if not shortfall[candidates[0]]:
                shortfall.pop(candidates[0])
            surplus.pop(char)
    for char, number in sorted(surplus.items()):
        best, votes, runner = _context_vote(char, pdf_text, source_text)
        if best and best in shortfall and votes >= MIN_VOTES and votes >= runner * MIN_MARGIN:
            mapping[char] = best
            shortfall[best] = max(0, shortfall[best] - number)
            if not shortfall[best]:
                shortfall.pop(best)
        else:
            notes.append(f"{char}×{number} 无法定论（投票 {best}={votes}，次高 {runner}）")
    for char, number in sorted(shortfall.items()):
        if number > 0:  # pragma: no branch
            notes.append(f"源文 {char}×{source[char]}，文本层少 {number} 次")
    return mapping, notes


# A CMap block is `N beginbfchar` … `endbfchar`: the count operand is part of the block and
# must equal the pairs that follow. Dropping an entry without restating the count leaves a
# stream that is not a CMap; pypdf parses it anyway, so no gate saw the mismatch.
BFRANGE_BLOCK_RE = re.compile(r"(\d+)?(\s*)beginbfrange(.*?)endbfrange", re.S)
BFCHAR_BLOCK_RE = re.compile(r"(\d+)?(\s*)beginbfchar(.*?)endbfchar", re.S)


PAIR_RE = re.compile(r"<[0-9A-Fa-f]+>\s*<[0-9A-Fa-f]+>")


def _counted_block(kind: str, gap: str, lines: list[str]) -> str:
    """One block of pairs with the count operand its grammar requires.

    The operand counts *pairs*, not lines: Chromium writes one pair per line, so the two
    agree today, but a producer that puts several pairs on one line would make a
    line-counted block lie about its contents.
    """
    entries = [line for line in lines if line.strip()]
    pairs = sum(max(1, len(PAIR_RE.findall(line))) for line in entries)
    body = "".join(f"{line}\n" for line in entries)
    return f"{pairs}{gap or ' '}begin{kind}\n{body}end{kind}"


def _rewrite_cmap(text: str, mapping: dict[str, str]) -> tuple[str, int, list[str]]:
    """Rewrite the entries that produce a suspicious character.

    Chromium writes one `bfrange` entry per code — `<3498><3498><6600>` — so a wrong
    character is a single-entry range. A multi-code range that hides one is left alone
    and reported: splitting it is a different edit than the one this repairs.
    """
    patched: dict[int, str] = {}
    blocked: list[str] = []

    def fix_char_block(match: re.Match) -> str:
        out = []
        for line in match.group(3).splitlines():
            hit = BFCHAR_RE.search(line)
            if hit:
                char = chr(int(hit.group(2), 16))
                if char in mapping:
                    patched[int(hit.group(1), 16)] = mapping[char]
                    continue
            out.append(line)
        return _counted_block("bfchar", match.group(2), out)

    def fix_range_block(match: re.Match) -> str:
        out = []
        for line in match.group(3).splitlines():
            hit = BFRANGE_RE.search(line)
            if not hit:
                out.append(line)
                continue
            low, high, start = (int(hit.group(i), 16) for i in (1, 2, 3))
            span = high - low + 1
            chars = [chr(start + offset) for offset in range(min(span, 4096))]
            hits = [offset for offset, char in enumerate(chars) if char in mapping]
            if not hits:
                out.append(line)
            elif span == 1:
                patched[low] = mapping[chars[0]]
            else:
                blocked.append(f"区间 <{low:04X}..{high:04X}> 含可疑字符")
                out.append(line)
        return _counted_block("bfrange", match.group(2), out)

    text = BFRANGE_BLOCK_RE.sub(fix_range_block, text)
    text = BFCHAR_BLOCK_RE.sub(fix_char_block, text)
    if not patched:
        return text, 0, blocked
    extra = _counted_block(
        "bfchar",
        " ",
        [f"<{code:04X}><{ord(char):04X}>" for code, char in sorted(patched.items())],
    )
    text = text.replace("endcmap", extra + "\nendcmap", 1)
    return text, len(patched), blocked


def _fonts(reader: PdfReader) -> dict[int, dict]:
    """Every distinct font object that carries a ToUnicode stream, by object id."""
    found: dict[int, dict] = {}
    for page in reader.pages:
        resources = page.get("/Resources") or {}
        for key in resources.get("/Font") or {}:
            font = resources["/Font"][key].get_object()
            if "/ToUnicode" in font:
                found[id(font)] = font
    return found


def repair(pdf_path: str, mapping: dict[str, str]) -> dict:
    """Rewrite the ToUnicode streams in place; returns what changed."""
    if not mapping:
        return {"fonts": 0, "entries": 0, "blocked": []}
    reader = PdfReader(pdf_path)
    fonts = _fonts(reader)
    entries = 0
    blocked: list[str] = []
    for font in fonts.values():
        stream = font["/ToUnicode"].get_object()
        original = stream.get_data().decode("latin-1")
        updated, changed, notes = _rewrite_cmap(original, mapping)
        blocked.extend(notes)
        if not changed:
            continue
        entries += changed
        # the stream is already an indirect object: rewriting its bytes needs no new
        # object, and the writer clones the edited stream when it saves
        stream.set_data(updated.encode("latin-1"))
    if entries:
        writer = PdfWriter()
        writer.clone_document_from_reader(reader)
        try:
            with open(pdf_path, "wb") as handle:
                writer.write(handle)
        except OSError as error:  # reported, not raised: the caller decides about the build
            return {"fonts": len(fonts), "entries": 0, "blocked": [f"写回失败：{error}"]}
    return {"fonts": len(fonts), "entries": entries, "blocked": blocked}


def _flatten(text: str) -> str:
    return re.sub(r"\s+", "", text)


def read_source(merged_md: str) -> str:
    try:
        with open(merged_md, encoding="utf-8") as handle:
            return handle.read()
    except OSError:  # nothing to compare against; the caller sees an empty baseline
        return ""


def pdf_text(pdf_path: str) -> str:
    return "".join(pdf_pages.cached_page_texts(pdf_path))


def apply(pdf_path: str, merged_md: str) -> dict:
    """Measure, plan, rewrite, re-measure. The result says whether it converged."""
    text = read_source(merged_md)
    if not text:
        return {
            "mapping": {},
            "entries": 0,
            "blocked": [],
            "notes": ["没有可对照的合并稿"],
            "missing_after": [],
            "suspicious_after": [],
        }
    source = char_counts(text)
    shown_text = pdf_text(pdf_path)
    shown = char_counts(shown_text)
    mapping, notes = plan(text, source, shown, _flatten(shown_text))
    result = repair(pdf_path, mapping)
    after = pdf_counts(pdf_path) if result["entries"] else shown
    return {
        "mapping": mapping,
        "entries": result["entries"],
        "blocked": result["blocked"],
        "notes": notes,
        "missing_after": sorted(char for char in source if char not in after),
        "suspicious_after": sorted(char for char in after if char not in source),
    }
