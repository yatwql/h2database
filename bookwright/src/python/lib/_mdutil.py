#!/usr/bin/env python3
"""Markdown helpers shared by the HTML generator and the link audit.

Keeping the anchor algorithm in one place is what makes ``to_html``'s
``<h2 id="...">`` and ``_audit_links``'s anchor check agree.
"""

from __future__ import annotations

import functools
import hashlib
import os
import re
import unicodedata


def _conf():
    """The active book's config, resolved per call.

    A module-level `from lib import _config` keeps the book that was active when this
    module was imported; a process that switches books (the test fixture does) would then
    read the previous one.
    """
    from lib import _config as config_module  # noqa: PLC0415 - resolved per call

    return config_module


_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
# The markdown shapes a layer below may name instead of re-spelling; the underscore
# originals stay for this module's own readers.
HEADING_LINE_RE = _HEADING_RE
_FENCE_RE = re.compile(r"^\s*```")
_SLUG_STRIP_RE = re.compile(r"[^\w\u4e00-\u9fff\u3400-\u4dbf\s-]")
HTML_HEADING_RE = re.compile(r'<h([1-4])\s+id="([^"]*)"[^>]*>(.*?)</h\1>', re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")
TAG_RE = _TAG_RE

LINK_RE = re.compile(r'!?\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')

EXTERNAL_SCHEMES = ("http://", "https://", "mailto:", "tel:", "data:", "ftp://")

# Figure captions are written `**图 X-Y: 标题**`. The shape lives here so the six
# audits that read captions cannot drift apart: structure (numbering), figures
# (counts), captions (wording), figure_clusters (bridges), smart (coverage),
# readability (metrics) all build from these names.
#
# The label and the separator are the *book's*, not the toolchain's: a manuscript that
# writes `**Figure X-Y: Title**` declares that in its language pack
# (`data/language/<code>.json` -> `figures`), and the patterns below are built from it.
# Anything else (id shape, appendix letters) is structural and stays here.
DEFAULT_FIGURE_LABEL = "图"
DEFAULT_FIGURE_SEPARATOR = ":："


def figure_patterns(
    label: str = DEFAULT_FIGURE_LABEL, separator: str = DEFAULT_FIGURE_SEPARATOR
) -> dict[str, re.Pattern[str]]:
    """The figure shapes for one language: caption, bold prefix, line prefix and reference.

    Pure, so a case can build an English set without loading a language pack. The
    separator is a character class (`:：` by default), because a book may accept either
    colon; the reference label may differ from the caption label in languages that write
    them differently.
    """
    id_shape = r"[A-Z0-9]+-\d+[a-z]*"
    sep = f"[{separator}]" if len(separator) > 1 else re.escape(separator)
    return {
        "caption": re.compile(rf"^\*\*{re.escape(label)} ({id_shape}){sep}\s*(.+?)\*\*(.*)$"),
        "prefix": re.compile(rf"^\*\*{re.escape(label)} ({id_shape}){sep}"),
        "line": re.compile(rf"^\*\*{re.escape(label)} {id_shape}{sep}", re.MULTILINE),
        "line_unbold": re.compile(rf"^{re.escape(label)} {id_shape}{sep}", re.MULTILINE),
        "reference": re.compile(rf"{re.escape(label)}\s*({id_shape})"),
    }


# The pack of the book `_figure_pack()` last read, with that book. `language()` re-reads
# a JSON file on every call, so a caption parser that asks once per line would pay a file
# read per line; the book is matched by identity, so `_config.reset()` sees the new one.
_FIGURE_PACK: tuple[object, dict] | None = None


def _figure_pack() -> dict:
    """The `figures` section of the active book's language pack, or `{}`."""
    global _FIGURE_PACK
    try:
        book = _conf().current()
    except Exception:  # a book that will not load still has shapes
        return {}
    if _FIGURE_PACK is not None and _FIGURE_PACK[0] is book:
        return _FIGURE_PACK[1]
    try:
        pack = book.language() or {}
    except Exception:  # a book that will not load still has shapes
        return {}
    figures = pack.get("figures")
    figures = figures if isinstance(figures, dict) else {}
    _FIGURE_PACK = (book, figures)
    return figures


def _figure_settings() -> tuple[str, str]:
    """The label and the caption separator of the book in force now."""
    pack = _figure_pack()
    label = str(pack.get("label") or DEFAULT_FIGURE_LABEL)
    separator = str(pack.get("caption_separator") or DEFAULT_FIGURE_SEPARATOR)
    return label, separator


@functools.lru_cache(maxsize=8)
def _figure_shapes(label: str, separator: str) -> dict[str, re.Pattern[str]]:
    """One book's shapes, built once: they are pure, so the key is the shape itself."""
    return figure_patterns(label, separator)


def figure_shapes() -> dict[str, re.Pattern[str]]:
    """The figure shapes of the book in force now.

    Read at call time, not at import: a process that switches books (`tui.py` rebinds
    `BOOK_ROOT` and resets the config) parses the second book's captions with the
    second book's label, which the module-level constants below cannot promise.
    """
    return _figure_shapes(*_figure_settings())


def figure_label() -> str:
    """The figure label the book in force now writes (`图`, `Figure`, ...)."""
    return _figure_settings()[0]


# The default (Chinese) shapes: a caller that cannot read the book — or compares a shape
# for identity — gets these. Every parser that reads a manuscript asks `figure_shapes()`
# instead, because only that one follows the book.
_FIGURE = figure_patterns()
FIGURE_LABEL = DEFAULT_FIGURE_LABEL
FIGURE_ID = r"[A-Z0-9]+-\d+[a-z]*"
CHAPTER_FIGURE = r"(\d+)-(\d+[a-z]*)"
APPENDIX_FIGURE = r"([A-Z])-(\d+[a-z]*)"
# A caption may carry a parenthetical *after* the bold title
# (`**图 X-Y: 标题**（见 <路径>:12-34）`), so the tail is part of the shape.
FIGURE_CAPTION_RE = _FIGURE["caption"]
FIGURE_PREFIX_RE = _FIGURE["prefix"]
# The same prefix, scanned across a whole document: the counters work on the file,
# the caption audits work on one line, so both shapes come from one definition.
FIGURE_LINE_RE = _FIGURE["line"]
FIGURE_LINE_UNBOLD_RE = _FIGURE["line_unbold"]
# Any explicit mention of a figure number counts as a reference. Counting references is
# not judging their form: "见图 X-Y" and "（图 X-Y）" cite a figure just as clearly as
# "如图 X-Y 所示", and a counter that only matched one phrase would miss the others. The
# form is a separate question with its own answer (`content_contract.reference_form_
# problems`), which reads the same pattern and judges both ends of the match.
FIGURE_REF_RE = _FIGURE["reference"]
# A fence line: its own shape, because two readers need to know where art starts.
FENCE_LINE_RE = re.compile(r"^```")


# Source coordinates are written `<路径>:12`. The shape lives here for the
# same reason the figure shape does: the counters in cover, balance, book_quality,
# prose_quality and smart must not each keep matching one hard-coded suffix. The
# three views of it are `source_ref_re` (prose), `source_span_re` (a cited span) and
# `excerpt_head_re` (the head line of a quoted excerpt).
# A cited source coordinate in prose: any path/name with an extension and line number.
# Shared by the longform citation gate and generated-prose dedupe protection.
SOURCE_CITATION_RE = re.compile(r"[A-Za-z0-9_./\\-]+\.[A-Za-z0-9_]+:\d+")


def source_suffixes_re(suffixes: tuple[str, ...]) -> str:
    r"""The suffixes a book declares, as one regex alternation (`(?:\.java|\.py)`).

    The one place the configured suffixes become a regex: the coordinate, the cited
    span and the excerpt head are three views of the same declaration, so a book that
    analyses another language changes its coordinates by editing `[sources]` only.
    """
    return "(?:" + "|".join(re.escape(x) for x in suffixes) + ")"


@functools.lru_cache(maxsize=8)
def source_ref_re(suffixes: tuple[str, ...]) -> re.Pattern[str]:
    """`Class:12` shaped references, for the suffixes a book declares.

    Built from the configured suffixes rather than a literal: a gate must not
    keep counting `.java:` after the analysed tree became C or Rust.
    """
    return re.compile(r"\b(\w+)" + source_suffixes_re(suffixes) + r":(\d+)")


def source_path_prefix(suffixes: tuple[str, ...]) -> str:
    r"""`path/Name` + the declared suffix + `:` — the opening a span and a head share.

    A citation names the file it quotes, so it carries a path; a coordinate in prose
    does not (`source_ref_re` names the type). The tail differs between a line span
    and a method, so only the prefix is shared.
    """
    return r"(?P<path>[\w./-]+" + source_suffixes_re(suffixes) + r"):"


# A method name as a coordinate names it: an identifier, never a line number. Kept
# apart from `\w` so that a head ending `<suffix>:12abc` stays unreadable rather
# than naming a method nobody can resolve.
METHOD_NAME = r"[A-Za-z_$][\w$]*"


@functools.lru_cache(maxsize=8)
def source_span_re(suffixes: tuple[str, ...]) -> re.Pattern[str]:
    """A cited span: `path/File:12`, or `File:12-20` for a range.

    A path is allowed here and not in `source_ref_re`, because a citation names the
    file it quotes while a coordinate in prose names the type; both end at the line
    number, which is what a reader and `audit/source_refs.py` check.
    """
    return re.compile(source_path_prefix(suffixes) + r"(?P<start>\d+)(?:-(?P<end>\d+))?")


@functools.lru_cache(maxsize=8)
def excerpt_head_re(suffixes: tuple[str, ...]) -> re.Pattern[str]:
    """The comment line that titles a quoted excerpt.

    Two ends are read: `// <path><suffix>:12-20` promises that span, and
    `// <path><suffix>:method` promises a fragment of that method's body — the form a
    case study uses, optionally followed by a word about what the fragment shows.

    `lib/_excerpt.py` writes the span form into a generated chapter; the manuscript
    check, the depth audit and the reader-side metric read both back, so the writer and
    every reader share the shape.
    """
    return re.compile(
        r"^(?P<indent>\s*)(?://|#|--)\s*"
        + source_path_prefix(suffixes)
        + r"(?:(?P<start>\d+)(?:-(?P<end>\d+))?"
        + r"|(?P<method>"
        + METHOD_NAME
        + r")(?:\s+\S.*?)?)"
        + r"\s*$"
    )


# Three shapes that several modules used to spell out on their own: a `Class.method(`
# call, a backticked `ClassName`, and the CJK range. One definition each, so a gate and
# the metrics a report quotes cannot drift apart — the fence rule moved here the same way.
# A cell whose value the source does not state. A dash says "not extracted"; naming a
# fallback rule would claim a provenance the extraction never had.
UNKNOWN_CELL = "—"
SYMBOL_RE = re.compile(r"\b([A-Z]\w{2,})\.(\w{2,})\s*\(")
CLASS_RE = re.compile(r"`([A-Z]\w{2,})`")
CJK_RE = re.compile(r"[\u3400-\u9fff]")

EXCERPT_ELISION_RE = re.compile(r"^(?://|#|--)?\s*(\.\.\.|…)(?:\s|$)")


def excerpt_is_elision(line: str) -> bool:
    """Whether a line marks skipped source: `...`, `// ...`, `# …`."""
    return bool(EXCERPT_ELISION_RE.match(line.strip()))


def excerpt_code(line: str) -> str:
    """The code part of a line: everything before an appended `//` annotation."""
    return line.split("//", 1)[0].rstrip()


# A figure draws with box-drawing characters, arrows, or the two block glyphs a hand-drawn
# tree uses; source needs none of them. The shape lives here so that a counter which must
# not mistake a diagram for code has one place to ask.
DRAWING_RE = re.compile(r"[\u2500-\u257f\u2190-\u2193\u25b2\u25bc]")


TABLE_CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")


def table_cells(row: str) -> list[str]:
    """The cells of one Markdown table row, honouring `\\|` as a literal pipe.

    A cell may contain a pipe — `READ\\|WRITE`, `a || b` — and splitting on every `|`
    turns one row into several columns: the row then looks ragged, and the renderer
    emits a table whose cells no longer line up with their headers.
    """
    inner = row.strip()
    if inner.startswith("|"):
        inner = inner[1:]
    if inner.endswith("|") and not inner.endswith("\\|"):
        inner = inner[:-1]
    return [cell.strip().replace("\\|", "|") for cell in TABLE_CELL_SPLIT_RE.split(inner)]


def draws_figure(body: list[str]) -> bool:
    """Whether a fenced body draws a figure instead of showing source.

    The comment tail is dropped first (`excerpt_code`): a code comment may point at a
    value with an arrow, and the line is still code.
    """
    return any(DRAWING_RE.search(excerpt_code(line)) for line in body)


def excerpt_line_matches(shown: str, source: str) -> bool:
    """Equal as code; a blank line matches a blank line; an elision matches anything.

    The book explains a line by appending a comment to it and marks omissions with `...`;
    neither is a change. A different identifier, literal or statement is.
    """
    if excerpt_is_elision(shown) or shown.strip() == source.strip():
        return True
    return excerpt_code(shown).strip() == excerpt_code(source).strip()


def excerpt_fragment_end(body: list[str], source: list[str], start: int = 0) -> int | None:
    """Where the last shown line lands in `source`, walking in order from `start`.

    None when some shown line does not occur after the previous one. The position is
    what lets a reader continue the walk past a declared gap (`...`) instead of giving
    up, and what tells a caller where the fragment ended.
    """
    cursor = start
    last = start - 1
    for shown in body:
        if excerpt_is_elision(shown) or not shown.strip():
            continue
        while cursor < len(source) and not excerpt_line_matches(shown, source[cursor]):
            cursor += 1
        if cursor == len(source):
            return None
        last = cursor
        cursor += 1
    return last


def excerpt_fragment_matches(body: list[str], source: list[str]) -> bool:
    """Every shown line occurs in `source`, in order — a fragment, not the whole.

    A method head (`path/Type.<suffix>:method`) promises a piece of that method, and a
    span with `...` promises the same: both are read by walking the shown lines through
    the source instead of requiring the two to be the same length.
    """
    return excerpt_fragment_end(body, source) is not None


def excerpt_span_matches(body: list[str], source: list[str]) -> bool:
    """Exact line-for-line, or an in-order subsequence when the body declares elisions."""
    if any(excerpt_is_elision(line) for line in body):
        return excerpt_fragment_matches(body, source)
    return len(body) == len(source) and all(
        excerpt_line_matches(shown, real) for shown, real in zip(body, source, strict=False)
    )


def coord_count(text: str) -> int:
    """Source coordinates in the text, for the suffixes this book declares."""
    return len(source_ref_re(tuple(_conf().source_suffixes())).findall(text))


# A Markdown table is a header row followed by a separator row. The renderer decides what
# a table is by exactly this shape, so the audit that counts tables reads the same two
# lines instead of a looser rule of its own.
TABLE_ROW_RE = re.compile(r"^\s*\|.*\|\s*$")
TABLE_SEP_RE = re.compile(r"^\s*\|(?:\s*:?-{2,}:?\s*\|)+\s*$")

# Shapes three layers used to compile for themselves: a list bullet, a `§N.M` section
# reference, and the opening line of a fence. Each was written twice; a change to one
# copy left the other reading the old convention.
LIST_ITEM_PREFIX_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
SECTION_REF_RE = re.compile(r"§\d+(?:\.\d+)*")
# a number, before anything counts them: one definition for the whole toolchain
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
FENCE_OPEN_RE = re.compile(r"^\s*```(\w*)\s*$")
GLOSSARY_ENTRY_RE = re.compile(r"^- \*\*([^*]+)\*\*", re.MULTILINE)
# An exercise line: a bold number, a difficulty colour, then the stars that grade it. One
# shape, because the gate that judges the count and the ledger that reports it per chapter
# have to count the same lines.
EXERCISE_RE = re.compile(r"^\*\*\d+\.\s*([🟢🔵🟠])(★+)", re.MULTILINE)
CHAPTER_REF_RE = re.compile(r"第(\d+)章")
CROSS_REF_RE = re.compile(r"详见第(\d+)章《([^》]+)》")
HEADING_PREFIX_RE = re.compile(r"^\s*#{1,6}\s")
TABLE_PREFIX_RE = re.compile(r"^\s*\|")
# A line that opens a table, and the two normalisations the prose audits measure text
# with. Each of these lived in two or three audit modules at once: a shape that changes
# when the convention changes belongs next to the convention.
TABLE_LINE_RE = re.compile(r"^\|", re.MULTILINE)
TERM_KEY_RE = re.compile(r"[^\u4e00-\u9fffA-Za-z0-9]")
HEADING_LEVEL_RE = {level: re.compile(rf"^{level * '#'} ", re.MULTILINE) for level in (2, 3)}


# ---- punctuation classes -----------------------------------------------------------
# Which marks close a sentence, divide two clauses and close a line is the *language's*
# fact, so the language pack declares it (`data/language/<code>.json` -> `punctuation`)
# and every reader asks below. A second spelling is how the rules came apart: one reader
# said a colon ends a sentence and another that it does not, with nothing to compare.
#
# The three classes line up, and `test_lib_punctuation` holds the pack in force to it:
# `sentence_end` and `clause` do not intersect (a mark that divides a sentence cannot end
# one), and `line_end` holds every `sentence_end`. `style.sentence_endings` is the set the
# measurement cuts on: it sits between them, `sentence_end` ⊆ `sentence_endings` ⊆
# `line_end` — every real sentence end plus the `；` whose parallel clauses are counted one
# by one. The two are not the same set on purpose: `；` divides a sentence, it does not end
# one, and a reader that took it for an end would read half a sentence as 「首句」.
DEFAULT_PUNCTUATION = {"sentence_end": "。！？", "clause": "，：", "line_end": "。！？；："}
# 拉丁收尾不属于哪一种语言：中文句子里引一句英文，问号叹号照样收尾。`!?` 在句末与行末都算；
# `.` 只算行末——计数时 `v2.x` 与 `Foo.bar` 里的点不是句末；`;:` 也只算行末，分号与冒号
# 不结束一句中文，却结束一行。
LATIN_SENTENCE_ENDS = "!?"
LATIN_LINE_ENDS = ".!?;:"
# 行末收尾的还有省略号与收尾的括号：它们让一行写完，却不是句读。
LINE_CLOSERS = "…」）、"

# The pack of the book `_punctuation_pack()` last read, with that book: `language()`
# re-reads a JSON file per call, and a paragraph loop would pay a read per paragraph.
_PUNCTUATION_PACK: tuple[object, dict] | None = None


def _punctuation_pack() -> dict:
    """The `punctuation` table of the active book's language pack, or `{}`."""
    global _PUNCTUATION_PACK
    try:
        book = _conf().current()
    except Exception:  # a book that will not load still has the default classes
        return {}
    if _PUNCTUATION_PACK is not None and _PUNCTUATION_PACK[0] is book:
        return _PUNCTUATION_PACK[1]
    try:
        table = (book.language() or {}).get("punctuation")
    except Exception:  # a pack that will not load still has the default classes
        return {}
    table = table if isinstance(table, dict) else {}
    _PUNCTUATION_PACK = (book, table)
    return table


def punctuation(kind: str) -> str:
    """One class of marks from the language pack: `sentence_end`, `clause`, `line_end`.

    A misspelt class raises rather than falling back: a reader that defaults on a name no
    pack declares would judge every language with the Chinese set.
    """
    if kind not in DEFAULT_PUNCTUATION:
        raise KeyError(f"unknown punctuation class: {kind}")
    value = _punctuation_pack().get(kind)
    return str(value) if value else DEFAULT_PUNCTUATION[kind]


def _union(*groups: str) -> str:
    """These mark sets as one, first spelling of a mark kept and nothing repeated."""
    return "".join(dict.fromkeys("".join(groups)))


def sentence_end_marks() -> str:
    """Where a sentence can end, for the gates that ask whether one just did."""
    return _union(punctuation("sentence_end"), LATIN_SENTENCE_ENDS)


def clause_marks() -> str:
    """Where one sentence divides into two clauses: the marks a cut may land on."""
    return punctuation("clause")


def hands_on_marks() -> str:
    """The clause marks a sentence may not end at: they close a line without ending one.

    A colon divides a sentence into its lead-in and its items, and also closes a line, but
    it does not end a sentence: a cut there leaves `分两种` as a sentence of its own and the
    items as a list nobody introduced. The mark is derived from the three classes rather
    than named here, so another language pack declares its own.
    """
    ends, line = sentence_end_marks(), line_end_marks()
    return "".join(mark for mark in clause_marks() if mark in line and mark not in ends)


def line_end_marks() -> str:
    """What a line closes with, for the gates that read the line above another."""
    return _union(punctuation("line_end"), LATIN_LINE_ENDS)


def line_terminals() -> str:
    """What a written line may end on and count as finished, closers included."""
    return line_end_marks() + LINE_CLOSERS


def _ends_on(line: str, marks: str) -> bool:
    """Whether the last character of a line is one of these marks.

    `str.endswith` would read the set as one suffix and answer no for every mark in it;
    the question is whether the last character is *any* of them.
    """
    stripped = line.rstrip()
    return bool(stripped) and stripped[-1] in marks


def closes_line(line: str) -> bool:
    """Whether a line already ends on a terminator, a closing bracket or an ellipsis."""
    return _ends_on(line, line_terminals())


def ends_a_sentence(line: str) -> bool:
    """Whether a line ends where a sentence or a clause does, so the next opens one."""
    return _ends_on(line, line_end_marks())


@functools.lru_cache(maxsize=16)
def _marks_class(marks: str) -> re.Pattern[str]:
    """A character class of these marks; cached by value, so a pack switch is a new key."""
    return re.compile(rf"[{re.escape(marks)}]")


def sentence_re() -> re.Pattern[str]:
    """One sentence end, for counting the sentences of a prose text."""
    return _marks_class(sentence_end_marks())


def clause_re() -> re.Pattern[str]:
    """One clause mark, for a cut: a class, because a pack may declare more than one."""
    return _marks_class(clause_marks())


def strip_fences(text: str) -> str:
    """The text with every fenced block removed, for prose measurement.

    `fence_mask` decides which lines are a fence, not a pairing of ``` marks: a fence the
    author left open runs to the end of the file, and a regex that only strips a closed
    block left its body in the prose — half a listing measured as sentences, and compared
    token by token against the other revision. A block leaves a blank line behind, so the
    prose above it and the prose below it stay two paragraphs rather than one sentence.
    """
    lines = text.split("\n")
    kept: list[str] = []
    inside = False
    for line, fenced in zip(lines, fence_mask(lines), strict=True):
        if fenced:
            if not inside:
                kept.append("")
            inside = True
        else:
            kept.append(line)
            inside = False
    return "\n".join(kept)


IMAGE_ONLY_RE = re.compile(r"^!\[[^\]]*\]\([^)]*\)$")
# 一串数字：图号、行号、页数的共同形状；两处读者用它把数字抹掉再比结构。
DIGITS_RE = re.compile(r"\d+")
# a standalone label line: `**关键类**：` or `**层定位**:`
LABEL_ONLY_RE = re.compile(r"^\*\*[^*]{1,20}\*\*\s*[:：]?\s*$")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
BOLD_SPAN_RE = re.compile(r"\*\*[^*\n]+\*\*")
ITALIC_SPAN_RE = re.compile(r"(?<!\*)\*[^*\n]+\*(?!\*)")
LINK_SPAN_RE = re.compile(r"\[[^\]\n]+\]\([^)\n]+\)")
# Inline spans whose markers the renderer parses within one line; a break inside one
# leaves the markup unmatched, so the wrapper and the prose normalizer share one list.
PROSE_SPAN_RES = (INLINE_CODE_RE, IMAGE_ONLY_RE, BOLD_SPAN_RE, ITALIC_SPAN_RE, LINK_SPAN_RE)
# a line that is one list item or one blockquote line: each is a unit of its own
# four or more leading spaces: a Markdown indented code block
INDENTED_CODE_RE = re.compile(r"^(?: {4,}|\t)")
LIST_OR_QUOTE_RE = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|>)")


def prose_line(line: str, *, keep_blockquotes: bool = True) -> str | None:
    """One line as prose, `""` for a paragraph break, None where the line is layout.

    A sentence counter that reads table rows, headings, figure captions or HTML comments
    is measuring the layout, not the writing: a version-change table with 45 rows reports
    as dozens of "sentences", and one glued heading adds a long one for free. Those lines
    stay in the file (they are read as a table, a heading or a caption, never as a
    sentence), so they are dropped here before anything is split.
    """
    if not line.strip():
        return ""
    # an indented line is a code block in Markdown, not prose: an ASCII diagram ladder
    # drawn at 20 spaces of indent is measured as a sentence otherwise
    if INDENTED_CODE_RE.match(line) and not LIST_OR_QUOTE_RE.match(line):
        return None
    if HEADING_PREFIX_RE.match(line) or TABLE_PREFIX_RE.match(line):
        return None
    if line.lstrip().startswith("<!--") or line.lstrip().startswith("-->"):
        return None
    # a line that is only an image or only a label is not a sentence: glued to the
    # paragraph below it, the label becomes part of that paragraph's first sentence
    if IMAGE_ONLY_RE.match(line.strip()) or LABEL_ONLY_RE.match(line.strip()):
        return None
    if figure_shapes()["caption"].match(line.strip()):
        return None
    if not keep_blockquotes and line.lstrip().startswith(">"):
        return None
    return line


def reference_only(line: str) -> bool:
    """Whether a list row is a reference index entry (delegates to `_prose_format`)."""
    from lib import _prose_format  # noqa: PLC0415 - avoids a module import cycle

    return _prose_format.reference_only(line)


def long_line_prose(line: str, limit_chars: int = 160) -> bool:
    """Whether a line the length gate counts is prose (delegates to `_prose_format`)."""
    from lib import _prose_format  # noqa: PLC0415 - avoids a module import cycle

    return _prose_format.long_line_prose(line, limit_chars=limit_chars)


def prose_only(text: str, *, keep_blockquotes: bool = True) -> str:
    """The text reduced to prose paragraphs, one entry per physical line.

    `_prose_line` decides what is prose; this reader keeps the manuscript's line breaks,
    because its callers count them (`lines`, `paragraphs`, `bullet_ratio`). A reader that
    measures sentences wants `prose_sentences`, which puts a wrapped line back on the
    line above it first.
    """
    out: list[str] = []
    for line in strip_fences(text).split("\n"):
        piece = prose_line(line, keep_blockquotes=keep_blockquotes)
        if piece is None:
            continue
        # a list item or a blockquote line is its own unit: its soft line break is a
        # boundary, and without a terminator a whole bullet run reads as one sentence
        if piece and LIST_OR_QUOTE_RE.match(piece) and not closes_line(piece):
            piece = piece.rstrip() + _conf().sentence_endings()[0]
        out.append(piece)
    return "\n".join(out)


def table_row(line: str) -> bool:
    """Whether one line is a Markdown table row: pipes at both ends."""
    return bool(TABLE_ROW_RE.match(line))


def table_start(lines: list[str], index: int) -> bool:
    """Whether `lines[index]` opens a table: a header row followed by its separator."""
    return (
        0 <= index < len(lines) - 1
        and table_row(lines[index])
        and bool(TABLE_SEP_RE.match(lines[index + 1]))
    )


def table_cell(value: object) -> str:
    """One cell's text, safe to sit between pipes.

    A cell may quote code that contains `|` (``sort == null || sort == …``): written
    raw it splits its own row, so the renderer sees more columns than the header and
    the row lands in the wrong cell. Escaping is the Markdown convention, and
    `table_cells()` undoes it on the way back in.
    """
    text = " ".join(str(value).split())
    return text.replace("|", "\\|")


def table(headers: list[str], rows: list[list[str]], cap: int = 20) -> list[str]:
    """Markdown table lines: header, separator, then at most ``cap`` rows."""
    kept = rows[:cap]
    out = [
        "| " + " | ".join(table_cell(cell) for cell in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    out += ["| " + " | ".join(table_cell(cell) for cell in row) + " |" for row in kept]
    return out


def slugify(title: str) -> str:
    """GitHub-style heading anchor, matching what to_html emits."""
    anchor = title.strip().lower()
    anchor = _SLUG_STRIP_RE.sub("", anchor)
    return anchor.replace(" ", "-")


def plain_text(fragment: str) -> str:
    """Inline HTML -> text (tags removed, zero-width space dropped)."""
    return _TAG_RE.sub("", fragment).replace("\u200b", "").strip()


def flat_quote(text: object) -> str:
    """Text with every whitespace character dropped, for quote matching.

    A quoted sentence that re-wraps a line is the same sentence, so whitespace is the
    whole of the forgiveness: nothing else is normalized, because a paraphrase is a claim
    about a sentence the book does not contain.
    """
    return "".join(str(text).split())


def html_headings(html: str) -> list[dict]:
    """Every ``<hN id="...">`` in document order as {index, level, id, text}.

    One parser for the PDF pipeline (print, outline, verification), so heading
    order and text can never drift between those steps.
    """
    return [
        {
            "index": index,
            "level": int(match.group(1)),
            "id": match.group(2),
            "text": plain_text(match.group(3)),
        }
        for index, match in enumerate(HTML_HEADING_RE.finditer(html))
    ]


def fence_mask(lines: list[str]) -> list[bool]:
    """True for every line that belongs to a fenced block, fence lines included.

    Every gate that scans a chapter line by line needs the same answer — "is this
    line code, not prose?" — and each wrote its own state machine for it. The
    answer is here, so a change to the fence rule lands in one place.
    """
    mask = [False] * len(lines)
    inside = False
    for index, raw in enumerate(lines):
        if _FENCE_RE.match(raw):
            inside = not inside
            mask[index] = True
        else:
            mask[index] = inside
    return mask


# A figure source written as a picture: `![alt](path)` on a line of its own. The
# renderer and the diagram gate read the same rule, so neither can drift from the
# other about what counts as an image figure.
IMAGE_FIGURE_RE = re.compile(r"^\s*!\[[^\]]*\]\([^)]+\)\s*$")


def prose_paragraphs(lines: list[str]) -> list[tuple[int, str]]:
    """One chapter's prose as paragraphs, wrapped lines joined, with the first line's number.

    A fence, a caption, a picture line and a heading are not prose: a drawing that names
    another figure is quoting, not citing, and the caption is the figure rather than a
    sentence about it. Lines are joined because a reference split by the manuscript's line
    wrap (`如图 X-Y` ending a line, the citation tail opening the next) is one phrase to the
    reader, and judging it per physical line would report the accepted form as a variant.

    One reader, two callers: the reference-form gate (`audit/content_contract.py`) and the
    rewrite that puts references back into that form (`manuscript/rewrite.py`) have to
    break a chapter into the same paragraphs, or one reports a reference the other does not
    see. `lines` may carry their terminators or not; every line is read stripped.
    """
    mask = fence_mask(lines)
    caption = figure_shapes()["caption"]
    blocks: list[tuple[int, str]] = []
    kept: list[str] = []
    first = 0
    for index, line in enumerate(lines):
        stripped = line.strip()
        prose = (
            not mask[index]
            and bool(stripped)
            and not caption.match(stripped)
            and not IMAGE_FIGURE_RE.match(line)
            and not HEADING_PREFIX_RE.match(stripped)
        )
        if not prose:
            if kept:
                blocks.append((first, "\n".join(kept)))
                kept = []
            continue
        if not kept:
            first = index + 1
        kept.append(stripped)
    if kept:
        blocks.append((first, "\n".join(kept)))
    return blocks


# Every `text` fence carries one stable id, so reshaping a section can name the drawing
# it moves instead of a line number. A captioned fence is named by its figure id
# (`<!-- 围栏 ch7:7-36 -->`); a fence with no caption is named by what it draws
# (`<!-- 围栏 ch4-2:Widget-a1b2c3d4 -->`). The row is a statement about the figure, so
# `_mdfigures.statement_row` keeps it out of the picture, and the merge drops it.
FENCE_MARK_LABEL = "围栏"
FENCE_MARK_RE = re.compile(r"<!--\s*" + FENCE_MARK_LABEL + r"\s+([^:\s>]+):([^\s>]+)\s*-->")
# The words a fence-slug may be built from: an identifier, never a punctuation run.
_SLUG_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")


def chapter_key(path: str) -> str:
    """The namespace a fence id lives in: the manuscript file, shortened when it can be.

    `ch7-topic` is `ch7`, `ch6-1-topic` is `ch6-1`, `appendix-a-topic` is `appendix-a` —
    the trailing words are the chapter's title and cannot keep two files apart. A file
    whose name is not a chapter keeps its whole stem (`cover`, `how-to-read`). Derived
    rather than configured: a fence id is read where the file is read, so the two cannot
    disagree. The prefixes (`ch`, `appendix`) are the book's naming, not a chapter title.
    """
    stem = os.path.splitext(os.path.basename(path))[0]
    parts = stem.split("-")
    if not parts[0].startswith(("ch", "appendix")):
        return stem
    key = parts[0]
    for part in parts[1:]:
        if part.isdigit() or (len(part) == 1 and part.isalpha()):
            key += f"-{part}"
            continue
        break
    return key


def fence_mark(chapter: str, ident: str) -> str:
    """The row that names one fence: its namespace and its id."""
    return f"<!-- {FENCE_MARK_LABEL} {chapter}:{ident} -->"


def fence_mark_of(line: str) -> tuple[str, str] | None:
    """The `(chapter, ident)` a fence-mark row names, or None."""
    found = FENCE_MARK_RE.search(line)
    if found is None:
        return None
    return found.group(1), found.group(2)


def carries_fence_mark(line: str) -> bool:
    """Whether a row is the id of the fence it sits in."""
    return FENCE_MARK_RE.search(line) is not None


def _states_itself(row: str) -> bool:
    """Rows that say something about the drawing instead of drawing: not its content."""
    stripped = row.strip()
    return (stripped.startswith("<!--") and stripped.endswith("-->")) or stripped.startswith(
        ("省略:", "省略：")
    )


def fence_slug(body: str) -> str:
    """A content-addressed id for a fence that has no caption.

    The first identifier the drawing names makes the id readable; a short digest of the
    drawing keeps two fences sharing that name apart and makes the id follow the content
    it names. Statement rows (`源：`, `省略：`, the id itself) are not content: reading
    them back into the id would change the id every time it was written.
    """
    drawing = "\n".join(row for row in body.split("\n") if not _states_itself(row))
    digest = hashlib.sha256(drawing.encode("utf-8")).hexdigest()[:8]
    for word in _SLUG_WORD_RE.findall(drawing):
        if word[0].isupper() or any(char.isupper() for char in word[1:]):
            return f"{word}-{digest}"
    return digest


def display_width(text: str) -> int:
    """Print width in columns: East-Asian wide/fullwidth characters take two.

    The diagram budget (`ascii_max_cols`) and the generated figures both count columns,
    so the rule lives here rather than in whichever module drew first.
    """
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def print_width_counts(text: str) -> tuple[int, int]:
    """(wide, narrow) character counts: the two widths a glyph prints at.

    `display_width` counts the columns a diagram is budgeted in; this counts what paper
    charges for it. A glyph the mono face does not draw — a box-drawing character, an
    arrow, a block, an ideograph — comes from the fallback face at about one em, while
    the rest takes the mono advance. The two are not in a fixed ratio, so the count is a
    classification and the multiplication stays where the column arithmetic lives.
    """
    wide = sum(
        1
        for char in text
        if unicodedata.east_asian_width(char) in ("W", "F") or DRAWING_RE.match(char)
    )
    return wide, len(text) - wide


def widest_run(text: str) -> str:
    """The run of `text` that has nowhere to break.

    A line breaks at whitespace and on either side of an East-Asian character; anything
    else — an identifier, a dotted path, a URL — stays together. What comes back is that
    run, so a caller charges it in the face it prints in: a table cell breaks at the
    cell's dividers and inside a run (`render/html_shell.py` prints cells with
    `overflow-wrap: anywhere`), so the run is the narrowest the cell can get.
    """
    widest = run = ""
    for char in text:
        if char.isspace() or unicodedata.east_asian_width(char) in ("W", "F"):
            if display_width(run) > display_width(widest):
                widest = run
            run = "" if char.isspace() else char
        else:
            run += char
    return run if display_width(run) > display_width(widest) else widest


def heading_lines(lines: list[str]) -> list[tuple[int, int, str]]:
    """(0-based line, level, title) for every heading outside fenced blocks.

    `iter_headings` answers "which headings", this answers "where": a caller that
    splits a file into chapters needs the line, and both read the same shape.
    """
    mask = fence_mask(lines)
    out: list[tuple[int, int, str]] = []
    for index, raw in enumerate(lines):
        if mask[index]:
            continue
        match = _HEADING_RE.match(raw.rstrip("\n"))
        if match:
            out.append((index, len(match.group(1)), match.group(2).strip()))
    return out


def section_span(lines: list[str], title: str) -> tuple[int, int] | None:
    """(start, end) of the body under the first heading whose text contains `title`.

    `start` is the line after the heading, `end` the line of the next heading at the same
    or a higher level, so a section keeps its subsections. `None` when no heading matches:
    only the caller knows whether that is a usage error or an empty target.
    """
    headings = heading_lines(lines)
    for order, (line, level, text) in enumerate(headings):
        if title not in text:
            continue
        end = len(lines)
        for later, later_level, _later_title in headings[order + 1 :]:
            if later_level <= level:
                end = later
                break
        return line + 1, end
    return None


def iter_headings(lines: list[str]) -> list[tuple[int, str, str]]:
    """Return (level, title, slug) for every heading outside fenced blocks."""
    out: list[tuple[int, str, str]] = []
    mask = fence_mask(lines)
    for index, raw in enumerate(lines):
        if mask[index]:
            continue
        m = _HEADING_RE.match(raw.rstrip("\n"))
        if m:
            title = m.group(2).strip()
            out.append((len(m.group(1)), title, slugify(title)))
    return out


def heading_slugs(lines: list[str]) -> set[str]:
    return {slug for _level, _title, slug in iter_headings(lines)}


def is_external(target: str) -> bool:
    lowered = target.strip().lower()
    return lowered.startswith(EXTERNAL_SCHEMES)


def iter_links(text: str) -> list[tuple[str, str]]:
    """Return (label, target) for every inline link/image in ``text``."""
    return [(m.group(1), m.group(2)) for m in LINK_RE.finditer(text)]


def split_fences(text: str) -> list[str]:
    """Split text into (non-fenced) chunks, dropping fenced code blocks."""
    chunks: list[str] = []
    current: list[str] = []
    in_fence = False
    for raw in text.split("\n"):
        if _FENCE_RE.match(raw):
            in_fence = not in_fence
            if not in_fence:
                current.append("")
            continue
        if not in_fence:
            current.append(raw)
    if current:
        chunks.append("\n".join(current))
    return chunks


CJK_RANGE = r"\u4e00-\u9fff"
# zero-width assertions so back-to-back boundaries all get a space
_CJK_LATIN = re.compile(f"(?<=[{CJK_RANGE}])(?=[A-Za-z0-9])|(?<=[A-Za-z0-9])(?=[{CJK_RANGE}])")
# Chinese numbering and reference idioms stay tight: 第3章 / §6.2 / 图 X-Y / 附录 A
_IDIOM = re.compile(
    r"第\d+[章节题条个张]|§\d+(?:\.\d+)*|图 [A-Z0-9]+-\d+|表 [A-Z0-9]+-\d+|附录 [A-Z]"
)


def _space_plain(part: str) -> str:
    """Insert CJK/Latin spaces in one non-code segment, protecting idioms."""
    masks: list[str] = []

    def mask(match: re.Match) -> str:
        masks.append(match.group(0))
        return f"\x00{len(masks) - 1}\x00"

    part = _IDIOM.sub(mask, part)
    part = _CJK_LATIN.sub(" ", part)
    return re.sub(r"\x00(\d+)\x00", lambda m: masks[int(m.group(1))], part)


def space_cjk_latin(text: str) -> str:
    """Insert a space between CJK characters and Latin letters/digits.

    Inline code spans (``...``) and links (``[label](target)``) are left
    untouched, and Chinese numbering idioms (第3章 / §6.2 / 图 X-Y) stay tight.
    """
    parts = re.split(r"(`[^`]*`)", text)
    out = []
    for index, part in enumerate(parts):
        if index % 2 == 1:  # inside a code span
            out.append(part)
            continue
        part = re.sub(r"\[([^\]]*)\]\(([^)]*)\)", lambda m: f"[{m.group(1)}]({m.group(2)})", part)
        out.append(_space_plain(part))
    return "".join(out)


from lib._clip import clip_complete  # noqa: E402,F401 - re-exported for callers
