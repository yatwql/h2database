"""Lexical scanning, comment, javadoc, and assertion helpers for Java sources."""

from __future__ import annotations

import re

from ingest.languages._syntax import (
    ELISION,  # noqa: F401 - re-exported by java.py for callers of the old helper
    REASON_LIMIT,
    DocSpec,
    FailureSpec,
    ReasonRule,
    clip_elided,
    comment_block_spans,
    doc_block_lines,
    doc_block_text,
    doc_comment_blocks,
    tag_line,
)

MESSAGE_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')
JAVADOC_TAG_RE = re.compile(r"\{@[\w-]+\s+([^}]*)\}")
NAMED_TAGS = ("@param", "@throws", "@exception", "@see", "@serialField")
LETTER_RE = re.compile(r"[^\W\d_]")
QUOTES = ('"', "'")
# A Javadoc block. Which one speaks for the file depends on the file: `package-info.java`
# carries the package's own doc (the first block), while an ordinary type file carries the
# doc of its declared type — which is the last block *before* that declaration, not the
# first in the file (a constant or field often comes first and would otherwise stand in).
DOC_RE = re.compile(r"/\*\*([\s\S]*?)\*/")
JAVA_DOC_SPEC = DocSpec(
    block_re=DOC_RE,
    inline_tag_re=JAVADOC_TAG_RE,
    named_tags=NAMED_TAGS,
)
# What a package raises: a `throw` statement names its type (`throw new X(…)`,
# `throw X.get(…)`), and a declaration adds a `throws` clause. A bare `throw e;` re-throws a
# variable whose type this scan does not know, so it records nothing rather than guessing.
THROW_RE = re.compile(r"\bthrow\s+(?:new\s+)?([A-Z][\w]*(?:\.[A-Z][\w]*)*)")
THROWS_RE = re.compile(
    r"(?<![@\w])throws\s+((?:[a-z_\w]*\.)*[A-Z][\w]*"
    r"(?:\s*,\s*(?:[a-z_\w]*\.)*[A-Z][\w]*)*)"
)
ERROR_CODE_RE = re.compile(r"ErrorCode\.([A-Z][A-Z0-9_]*)")
FACTORY_RE = re.compile(r"\s*\.\s*(\w+)\s*\(")
JAVA_FAILURE_SPEC = FailureSpec(
    throw_re=THROW_RE,
    throws_re=THROWS_RE,
    reason_rules=(
        ReasonRule(ERROR_CODE_RE),
        ReasonRule(FACTORY_RE, after_throw=True),
        ReasonRule(MESSAGE_RE, clip=REASON_LIMIT),
    ),
)


def _skip_text_block(text: str, start: int) -> int:
    """Offset just past a Java text block opened at `start`."""
    j = start + 3
    while j < len(text):
        if text[j] == "\\":
            j += 2
            continue
        if text.startswith('"""', j):
            return j + 3
        j += 1
    return len(text)


def _skip_quoted(text: str, start: int) -> int:
    """Offset just past the string or char literal opening at `start`.

    A Java file also carries text blocks, whose delimiters are three quotes: the loop stops
    at the first quote of the closing run, and the caller meets the other two on its next
    step, so a block ends where it ends.
    """
    quote = text[start]
    i = start + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text[i] == quote:
            return i + 1
        elif text[i] == "\n":
            return i + 1
        else:
            i += 1
    return len(text)


def _comment_spans(text: str) -> list[tuple[int, int]]:
    """`(start, end)` of every comment in the file, in source order.

    One state machine answers two questions: where the comments are (so the scans can read
    code only) and what a comment block says (so a rule spanning several lines is one row).
    A `//` inside a string literal is not a comment, and a quote inside a comment does not
    open a string, so the two readers never disagree about what is text and what is code.
    """
    spans: list[tuple[int, int]] = []
    i = 0
    length = len(text)
    while i < length:
        char = text[i]
        if char == '"':
            i = _skip_text_block(text, i) if text.startswith('"""', i) else _skip_quoted(text, i)
            continue
        if char == "'":
            i = _skip_quoted(text, i)
            continue
        if char == "/":
            if text.startswith("//", i):
                end = text.find("\n", i)
                end = length if end < 0 else end
                spans.append((i, end))
                i = end
                continue
            if text.startswith("/*", i):
                end = text.find("*/", i + 2)
                end = length if end < 0 else end + 2
                spans.append((i, end))
                i = end
                continue
        i += 1
    return spans


def _string_spans(
    text: str, comments: list[tuple[int, int]] | None = None
) -> list[tuple[int, int]]:
    """`(start, end)` of every string and char literal, in source order.

    A `throw` or `throws` inside a literal is text a program prints, not something the code
    does: `println("… throws Exception {")` in a code generator was recorded as a real
    declaration. Comments are skipped here for the same reason in reverse — a quote inside a
    comment opens nothing.
    """
    if comments is None:
        comments = _comment_spans(text)
    spans: list[tuple[int, int]] = []
    i = 0
    cursor = 0
    length = len(text)
    while i < length:
        if cursor < len(comments) and i >= comments[cursor][0]:
            i = comments[cursor][1]
            cursor += 1
            continue
        char = text[i]
        if char == '"':
            end = _skip_text_block(text, i) if text.startswith('"""', i) else _skip_quoted(text, i)
        elif char == "'":
            end = _skip_quoted(text, i)
        else:
            i += 1
            continue
        spans.append((i, end))
        i = end
    return spans


def _text_block_spans(text: str, comments: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """`(start, end)` of every text-block literal, skipping comments."""
    return [span for span in _string_spans(text, comments) if text.startswith('"""', span[0])]


def _blank(text: str, spans: list[tuple[int, int]]) -> str:
    """The source with every span replaced by spaces, lines and offsets kept.

    Blanking rather than deleting is what keeps the row's line number the source's: a
    `throw` on line 40 is on line 40 of the code the scan reads.
    """
    out = list(text)
    for start, end in spans:
        for pos in range(start, end):
            if out[pos] != "\n":
                out[pos] = " "
    return "".join(out)


def _code_only(text: str) -> str:
    """The file with every comment and every literal blanked: code shape only.

    The scans ask "does the code throw here", so both the prose around it and the text it
    produces have to go. Blanking keeps the offsets, so a row still points at its own line.
    """
    comments = _comment_spans(text)
    blanked = _blank(text, comments)
    return _blank(blanked, _string_spans(text, comments))


def _paren_delta(line: str) -> int:
    """Open minus closed parentheses in a line, ignoring the ones inside literals.

    `throw new DbException("(unclosed")` carries an unbalanced parenthesis as text; counted,
    it would swallow the lines after it into one statement and move their rows to its line
    number.
    """
    delta = 0
    i = 0
    while i < len(line):
        char = line[i]
        if char in QUOTES:
            i = _skip_quoted(line, i)
            continue
        if char == "(":
            delta += 1
        elif char == ")":
            delta -= 1
        i += 1
    return delta


def _logical_lines(code: str) -> list[tuple[int, str]]:
    """`(first line, statement)` pairs, with a call's wrapped arguments joined.

    `throw DbException.get(\n    ErrorCode.FEATURE_NOT_SUPPORTED_1, …)` states its
    `ErrorCode` on the second line; matched line by line the statement stops at the open
    parenthesis and the reason comes out as the factory name `get`. A line joins the next
    while its parentheses are still open, and the pair keeps the first line's number.
    """
    out: list[tuple[int, str]] = []
    parts: list[str] = []
    depth = 0
    start = 1
    for lineno, line in enumerate(code.split("\n"), start=1):
        if not parts:
            start = lineno
        parts.append(line.strip())
        depth += _paren_delta(line)
        if depth <= 0:
            out.append((start, " ".join(part for part in parts if part)))
            parts, depth = [], 0
    if parts:
        out.append((start, " ".join(part for part in parts if part)))
    return out


# The Java bindings keep the adapter-facing helper names callers already use; the
# grouping and block parsing themselves live in the shared lexical foundation, driven by
# `JAVA_DOC_SPEC`.
_comment_block_spans = comment_block_spans


def _comment_blocks(text: str, spans: list[tuple[int, int]]) -> list[tuple[int, str]]:
    """`(first line, text)` of every comment block that begins a line, in source order."""
    return doc_comment_blocks(text, spans, JAVA_DOC_SPEC)


def _block_text(text: str, spans: list[tuple[int, int]]) -> tuple[int, str]:
    """One comment block as `(first line, its words with the comment markers removed)`."""
    return doc_block_text(text, spans, JAVA_DOC_SPEC)


def _block_lines(text: str, spans: list[tuple[int, int]]) -> list[tuple[int, str]]:
    """`(line, words)` for each non-empty line of one comment block, in source order."""
    return doc_block_lines(text, spans, JAVA_DOC_SPEC)


def _tag_line(line: str) -> str:
    """A Javadoc block tag as `@param data: what it says`, so it reads inside a sentence."""
    return tag_line(line, NAMED_TAGS)


def _assert_parts(body: str) -> tuple[str, str]:
    """`(condition, message)` of an `assert`, from the text after the keyword.

    Java's assert carries two things: the condition, and — after a colon — the expression
    the runtime prints when it fails. Reading to the end of the statement put both in one
    cell, so the condition arrived with a reason glued on and nothing said which was which.
    """
    text = body.rstrip(";").strip()
    colon = _message_colon(text)
    if colon < 0:
        return text, ""
    return text[:colon].strip(), text[colon + 1 :].strip()


def _message_colon(text: str) -> int:
    """Index of the `:` that starts an assert's message, or -1 when there is none.

    A `:` inside a string literal, inside brackets or belonging to a `?:` is part of the
    condition; only a `:` at the top level, with no ternary waiting for it, separates the
    condition from the message.
    """
    depth = 0
    ternaries = 0
    i = 0
    while i < len(text):
        char = text[i]
        if char in QUOTES:
            i = _skip_quoted(text, i)
            continue
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif depth == 0 and char == "?":
            ternaries += 1
        elif depth == 0 and char == ":":
            if not ternaries:
                return i
            ternaries -= 1
        i += 1
    return -1


def _assert_reason(message: str) -> str:
    """The message expression when it states a reason, else ''.

    `assert key == row.getKey() : key` prints the value the author was looking at — it adds
    nothing the condition does not say. `assert map != null : "map with id " + id + " is
    missing"` says why the check exists. What separates them is that a reason has prose in
    it, which a string literal carrying letters is.
    """
    if any(LETTER_RE.search(literal) for literal in MESSAGE_RE.findall(message)):
        return message
    return ""


_clip = clip_elided
