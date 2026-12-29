#!/usr/bin/env python3
"""Deterministic sentence splitting and paragraph wrapping for generated prose.

Generated chapters and model drafts tend to write one long Chinese sentence with many
commas, and one physical line far past the manuscript's line budget. Both hurt the
readability readings (`avg_sentence_chars`, `long_lines`) without adding facts. This
module shortens sentences at clause marks and wraps prose lines at safe marks, leaving
tables, fences, headings, captions and inline spans untouched; a citation or coordinate
is never split or dropped.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from lib import _mdutil, _sentences

# Aim below the book-quality bad limit (45) so a generated paragraph is readable even
# when a few long source summaries remain unsplittable.
SENTENCE_LIMIT = 48
# Generated manuscript prose is split a little tighter than a model reply so the
# average sentence length stays comfortably under `prose.avg_sentence_bad`.
MANUSCRIPT_SENTENCE_LIMIT = 36
# The manuscript line gate defaults to 160 characters; wrapping leaves headroom.
WRAP_WIDTH = 120
# A code span (a source path plus line) can be longer than the wrap target; when no
# clause mark fits, a break before/after the span is allowed up to this hard limit.
HARD_WRAP_WIDTH = 160
# A fragment shorter than this is not worth a sentence of its own.
MIN_SEGMENT = 12
# Do not split a sentence just to create two very short sentences; once a clause has
# carried this many characters the rest of the sentence is a second statement.
MIN_SPLIT_SEGMENT = 24
# Clause marks that separate independent Chinese clauses; a break turns one into `.`. The
# full stop is unambiguous, while retaining the original punctuation would leave the
# reader with a sentence boundary and a stray comma.
CJK_SPLIT_MARKS = "，；"
LATIN_SPLIT_MARKS = ",;"
# Clause openers that cannot start a new sentence after a cut: a split before them
# leaves a dangling fragment (`再按…下钻。`), so the mark before them is not a cut.
CONTINUATION_STARTS = "再并且而故则即或与及是若如果当虽但因所但留锁"

# A continuation phrase that inherits the previous clause's subject; cutting before it
# would produce a subjectless sentence (`留下指向…`).
CONTINUATION_PREFIX_RE = re.compile(
    r"^(?:留下|导致|造成|避免|防止|保持|确保|保证|提供|带来|形成|包含|覆盖|"
    r"说明|表示|意味着|对应|用于|便于|使得)"
)
# A call chain whose closing `()` was followed by a spaced dot (`db.meta(). freelist`) is
# one expression, not a sentence end followed by an English word.
CALL_DOT_GAP_RE = re.compile(r"(?<=\(\))\.\s+(?=[a-z_])")
SENTENCE_MARKS = "。！？"
# Bold exercise stems must stay on one line so `audit/exercises.py` recognizes every lead
# and sentence splitting does not break a question prompt into fragments.
EXERCISE_LEAD_RE = re.compile(r"^\*\*\d+\.\s*[🟢🔵🟠]★+.*?\*\*\s*$")
CLAUSE_MARKS = "，、；：）)"
# Chapter links and quoted titles are gate-checked strings: splitting inside a title
# would turn a valid `第N章《…：…》` reference into a non-existent one.
SPAN_RES = (
    *_mdutil.PROSE_SPAN_RES,
    _sentences.QUOTE_SPAN_RE,
    re.compile(r"第\d+章[^，。；！？\n]*"),
    re.compile(r"《[^》\n]*》"),
    # Parentheticals carry coordinates and paired facts; splitting inside them turns a
    # parenthetical list into stray sentence stops.
    re.compile(r"（[^（）\n]*）"),
    re.compile(r"\([^()\n]*\)"),
)
LIST_MARK_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
LIST_PREFIX_RE = re.compile(r"^(\s*(?:[-*+]|\d+[.)])\s+)(.*)$")
TERM_LINE_RE = re.compile(r"^\s*[-*+]\s+\*\*(?!误区\*\*)[^*]+\*\*（第\d+章）：")
QUOTE_PREFIX_RE = re.compile(r"^(\s*>\s?)(.*)$")
VISIBLE_WORD_RE = re.compile(r"[A-Za-z\u4e00-\u9fff]")


def reference_only(line: str) -> bool:
    """Whether a list row is a reference index entry: inline-code dominated, no prose."""
    stripped = line.strip()
    if not LIST_MARK_RE.match(stripped):
        return False
    code = sum(len(found.group(0)) for found in _mdutil.INLINE_CODE_RE.finditer(stripped))
    if not code:
        return False
    visible = _mdutil.INLINE_CODE_RE.sub("", stripped)
    visible = LIST_MARK_RE.sub("", visible)
    if not VISIBLE_WORD_RE.search(visible):
        return True
    return code / max(1, len(stripped)) >= 0.35


def long_line_prose(line: str, limit_chars: int = 160) -> bool:
    """Whether an overlong line counts as prose for the length gate and the wrapper."""
    stripped = line.strip()
    if not stripped or stripped.startswith(("|", "```", "<!--", "#", ">", "![")):
        return False
    if reference_only(stripped):
        return False
    if any(
        len(found.group(0)) > limit_chars for found in _mdutil.INLINE_CODE_RE.finditer(stripped)
    ):
        return False
    return _mdutil.figure_shapes()["caption"].match(stripped) is None


def _span_masks(line: str) -> list[bool]:
    """One flag per character: inside a span whose contents a cut would split."""
    mask = [False] * len(line)
    for pattern in SPAN_RES:
        for found in pattern.finditer(line):
            for index in range(found.start(), found.end()):
                mask[index] = True
    return mask


_DEPENDENT_TAIL_RE = re.compile(r"^.*(?:当|在|一旦|只要).*(?:时|以后|之后|后)$")
_DEPENDENT_LEAD_RE = re.compile(r"^(?:如果?|若|因为|虽然|即使|为了)")


def _dangling_dependent(left: str) -> bool:
    """Whether a clause cut at `left` leaves a subordinate clause without its main one.

    `当 X 成立时` / `如果 err != nil` are gates awaiting the clause after the comma; a
    full stop before the main clause (the model then started the next sentence with
    `时。它…`) leaves a subjectless fragment. A consequence label such as
    `失效后果：若…之前` is still a dependent clause after its label prefix.
    """
    text = left.strip()
    if _DEPENDENT_TAIL_RE.match(text):
        return True
    segment = re.split(r"[：:]", text)[-1].strip()
    return bool(_DEPENDENT_LEAD_RE.match(segment)) and not re.search(r"[，,]", segment)


def _split_one_sentence(sentence: str, limit: int) -> list[str]:
    """Break one over-long sentence at clause punctuation outside protected spans."""
    if len(sentence) <= limit:
        return [sentence]
    mask = _span_masks(sentence)
    parts: list[str] = []
    start = 0
    for index, char in enumerate(sentence):
        if index < start or mask[index]:
            continue
        at_cjk = char in CJK_SPLIT_MARKS
        at_latin = (
            char in LATIN_SPLIT_MARKS
            and index + 1 < len(sentence)
            and sentence[index + 1].isspace()
        )
        if not (at_cjk or at_latin):
            continue
        if index + 1 - start < MIN_SPLIT_SEGMENT:
            continue
        remaining = sentence[index + 1 :].strip()
        if len(remaining) < MIN_SEGMENT:
            continue
        if remaining[0] in CONTINUATION_STARTS or CONTINUATION_PREFIX_RE.match(remaining):
            continue
        if _dangling_dependent(sentence[start:index]):
            continue
        # `nil, err` is a Go two-value return, not two clauses: never split at the comma
        # between a `nil`/`true`/`false` literal and the following error name.
        if sentence[start:index].rstrip().endswith(("nil", "true", "false")):
            # `nil, err` / `nil, nil` is a Go two-value return, not two clauses: the comma
            # is a separator inside the expression whether it is ASCII or full-width.
            continue
        if _inside_call(sentence, start, index):
            # A comma inside an argument list (`free(a, b)`) separates arguments, not
            # clauses: cutting there left `free(tx.meta.txid.` and a stray `)` on the next
            # line, which the bracket gate then saw as an unbalanced sentence.
            continue
        if at_cjk:
            cut = sentence[start : index + 1]
            parts.append(cut[:-1] + "。")
            start = index + 1
        else:
            parts.append(sentence[start:index] + ".")
            start = index + 1
    if start < len(sentence):
        tail = sentence[start:]
        if parts and not tail.strip():
            return parts
        parts.append(tail)
    return parts or [sentence]


def _inside_call(sentence: str, start: int, index: int) -> bool:
    """Whether the comma at `index` sits inside an unclosed `(` since `start`."""
    depth = 0
    for char in sentence[start:index]:
        if char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
    return depth > 0


def repair_call_dots(text: str) -> str:
    """Join a call chain that a previous split separated (`db.meta(). freelist`)."""
    return CALL_DOT_GAP_RE.sub(".", text)


def repair_condition_glue(text: str) -> str:
    """Split a condition glued to the previous sentence by a lost comma.

    The model often writes `... 返回 ErrTxClosed!tx.writable 返回 ...`: the `!` negation
    of the next comma clause was attached to the previous sentence. Restore the comma
    and the clause lead (`，若 !`) so the reader sees a second, negated condition, not a
    broken token — dropping the `!` would invert the condition (`若 tx.writable`).
    """
    return re.sub(r"(?<=[A-Za-z0-9_])(?<![！])(?<=[^!])!(?=[A-Za-z_][\w.]*\s)", "，若 !", text)


def repair_argument_dots(text: str) -> str:
    """Restore a comma the sentence split turned into a full stop inside a call.

    A long sentence split at an argument separator leaves `free(tx.meta.txid. tx.db.page)`;
    the comma after `txid` was the only thing separating two arguments. Putting the comma
    back keeps a call expression legal instead of shipping the torn text to the reader.
    Dotted initialisms such as `(i.e.` and `(e.g.` already end in a period and must not
    have it rewritten to a comma.
    """

    def replace(match: re.Match[str]) -> str:
        prefix = match.group(1)
        if re.fullmatch(r"[A-Za-z]\.[A-Za-z]", prefix.lstrip("(")):
            return match.group(0)
        return f"{prefix}, "

    return re.sub(r"(\([A-Za-z_][\w.]*|,)[ \t]?\.[ \t]+(?=[A-Za-z_])", replace, text)


def split_sentence_list(text: str, limit: int = SENTENCE_LIMIT) -> list[str]:
    """The sentences of one prose string after the long-sentence split.

    Inline code, bold, italic and links are protected, so a source coordinate
    or path is never split and no character is dropped. Exposed as a list so a
    caller deduplicating prose keys the same boundaries the manuscript reads.
    """
    pieces: list[str] = []
    if not text:
        return pieces
    text = repair_call_dots(text)
    for sentence in _sentences.split_sentences(text):
        for piece in _split_one_sentence(sentence, limit):
            cleaned = piece.strip()
            if cleaned:
                pieces.append(cleaned)
    return pieces


def split_sentences(text: str, limit: int = SENTENCE_LIMIT) -> str:
    """Shorten long sentences in one prose string at CJK/Latin clause marks.

    Inline code, bold, italic and links are protected, so a source coordinate
    or path is never split and no character is dropped.
    """
    if not text:
        return text
    text = repair_call_dots(text)
    if len(text) <= limit:
        return text
    out = ""
    for piece in split_sentence_list(text, limit):
        if out and _sentences.needs_space(out[-1], piece[0]):
            out += " "
        out += piece
    out = repair_argument_dots(out)
    return repair_condition_glue(out)


def sentence_join(
    items: Iterable[str],
    *,
    limit: int = MANUSCRIPT_SENTENCE_LIMIT,
    sep: str = "、",
    end: str = "。",
) -> str:
    """Join independent fact clauses into groups no longer than ``limit``.

    Templates list fields, guards and source comments that each stand on their own.
    Joined with the enumeration comma they read as one clause, and the sentence splitter
    protects enumerations on purpose, so a whole type's fields or a method's guard
    comments reached the manuscript as one two-hundred-character sentence. Clauses are
    grouped up to ``limit`` and separated with ``end``: the default full stop is the
    sentence boundary both the readability reader and the cross-section dedupe cut on,
    while ``；`` keeps parallel clauses visibly listed and still counts as a sentence end
    in the readability reader.
    """
    clauses = [item.strip() for item in items if item and item.strip()]
    if not clauses:
        return ""
    groups: list[str] = []
    current = ""
    for clause in clauses:
        if current and len(current) + len(sep) + len(clause) > limit:
            groups.append(current)
            current = clause
        else:
            current = f"{current}{sep}{clause}" if current else clause
    if current:
        groups.append(current)
    return end.join(groups)


def _cut_points(line: str, *, after_sentence: bool) -> list[int]:
    marks = CLAUSE_MARKS + (SENTENCE_MARKS if after_sentence else "")
    mask = _span_masks(line)
    # A mark outside a span is safe even when the next character opens a span (the
    # break happens before the backtick/bold marker, never inside it).
    return [index + 1 for index, char in enumerate(line) if char in marks and not mask[index]]


def _span_boundaries(text: str) -> list[int]:
    """Offsets just outside inline code spans: a wrap may split prose around a span."""
    points: list[int] = []
    for found in _mdutil.INLINE_CODE_RE.finditer(text):
        if found.start() > 0:
            points.append(found.start())
        if found.end() < len(text):
            points.append(found.end())
    return sorted(set(points))


def _wrap_content(content: str, width: int, *, after_sentence: bool) -> list[str]:
    """Split one prose content string at safe marks so no piece exceeds ``width``."""
    if len(content) <= width:
        return [content]
    pieces: list[str] = []
    rest = content
    while len(rest) > width:
        points = [
            point for point in _cut_points(rest, after_sentence=after_sentence) if point <= width
        ]
        if not points:
            points = [point for point in _span_boundaries(rest) if point <= width]
        if not points:
            points = [
                point
                for point in _cut_points(rest, after_sentence=after_sentence)
                if point <= HARD_WRAP_WIDTH
            ] or [point for point in _span_boundaries(rest) if point <= HARD_WRAP_WIDTH]
        points = [point for point in points if len(rest) - point >= MIN_SEGMENT] or points
        if not points:
            return pieces + [rest] if pieces else [content]
        cut = points[-1]
        pieces.append(rest[:cut])
        rest = rest[cut:]
    pieces.append(rest)
    return pieces


def wrap_line(line: str, width: int = WRAP_WIDTH) -> list[str]:
    """Wrap one prose line at clause/sentence marks, preserving list and quote structure."""
    if len(line) <= width:
        return [line]
    if not line.strip() or line.lstrip().startswith(("|", "```", "#", "<!--", "![")):
        return [line]
    if not _mdutil.long_line_prose(
        line, limit_chars=HARD_WRAP_WIDTH
    ) and not line.lstrip().startswith(">"):
        return [line]
    if _mdutil.figure_shapes()["caption"].match(line.strip()):
        return [line]
    if TERM_LINE_RE.match(line) and len(line) <= HARD_WRAP_WIDTH:
        return [line]
    list_match = LIST_PREFIX_RE.match(line)
    if list_match:
        prefix, content = list_match.group(1), list_match.group(2)
        indent = " " * (len(prefix) - len(prefix.lstrip()))
        continuation = f"{indent}  "
        pieces = _wrap_content(content, width - len(prefix), after_sentence=True)
        if len(pieces) == 1:
            return [line]
        return [prefix + pieces[0]] + [continuation + piece for piece in pieces[1:]]
    quote_match = QUOTE_PREFIX_RE.match(line)
    if quote_match:
        prefix, content = quote_match.group(1), quote_match.group(2)
        pieces = _wrap_content(content, width - len(prefix), after_sentence=True)
        if len(pieces) == 1:
            return [line]
        return [prefix + pieces[0]] + [prefix + piece for piece in pieces[1:]]
    return _wrap_content(line, width, after_sentence=True)


def _join_wrapped(block: list[str]) -> str:
    text = block[0]
    for piece in block[1:]:
        text = f"{text} {piece}" if _sentences.needs_space(text, piece) else text + piece
    return text


def _split_long_paragraphs(lines: list[str], limit: int, width: int) -> list[str]:
    """Blank-line split prose blocks over ``limit`` at sentence boundaries, then re-wrap."""
    if not limit:
        return lines
    out: list[str] = []
    block: list[str] = []
    in_fence = False

    def flush() -> None:
        if not block:
            return
        first = block[0].lstrip()
        plain = not (first.startswith(("#", "|", "```", ">")) or LIST_MARK_RE.match(block[0]))
        text = _join_wrapped(block)
        if not plain or len(text) <= limit:
            out.extend(block)
            block.clear()
            return
        groups: list[str] = []
        current = ""
        for sentence in _sentences.split_sentences(text):
            if current and len(current) + len(sentence) > limit:
                groups.append(current)
                current = sentence
            else:
                current += sentence
        if current:
            groups.append(current)
        for index, group in enumerate(groups):
            if index:
                out.append("")
            out.extend(wrap_line(group, width=width))
        block.clear()

    for line in lines:
        if line.strip().startswith("```"):
            flush()
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        if not line.strip():
            flush()
            out.append(line)
            continue
        block.append(line)
    flush()
    return out


def _normalize_list_endings(lines: list[str]) -> list[str]:
    """Keep one ending convention per contiguous list: a mixed period block drops its periods."""
    out = list(lines)
    in_fence = False
    block: list[int] = []

    def flush() -> None:
        if len(block) < 2:
            block.clear()
            return
        endings = [out[i].rstrip().endswith("。") for i in block]
        if any(endings) and not all(endings):
            for index, has_period in zip(block, endings, strict=True):
                if has_period:
                    out[index] = out[index].rstrip()[:-1]
        block.clear()

    for index, line in enumerate(out):
        if line.strip().startswith("```"):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if LIST_MARK_RE.match(line):
            block.append(index)
        elif line.strip() and line[:1].isspace():
            continue
        else:
            flush()
    flush()
    return out


def normalize_markdown(
    text: str,
    *,
    sentence_limit: int = MANUSCRIPT_SENTENCE_LIMIT,
    width: int = WRAP_WIDTH,
    paragraph_limit: int = 0,
) -> str:
    """Split long sentences, wrap prose lines and paragraph blocks; markdown structure stays."""
    out: list[str] = []
    in_fence = False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        piece = _mdutil.prose_line(line, keep_blockquotes=True)
        if piece is None or not piece.strip() or EXERCISE_LEAD_RE.match(line):
            out.append(line)
            continue
        split = split_sentences(line, limit=sentence_limit)
        out.extend(wrap_line(split, width=width))
    out = _split_long_paragraphs(out, paragraph_limit, width)
    out = _normalize_list_endings(out)
    return "\n".join(out)


def repair_claim_phrases(text: str) -> str:
    """Correct two recurring prose misclaims: alias wording and narrowing a shared path."""
    fixed = text.replace("的类型别名式定义", "的定义类型（非类型别名）")
    fixed = fixed.replace("完成只读事务的关闭", "完成事务的关闭")
    return fixed


def normalize_text(text: str, *, sentence_limit: int = SENTENCE_LIMIT) -> str:
    """Sentence-split a single paragraph (model prose) without wrapping it."""
    return split_sentences(repair_claim_phrases(text), limit=sentence_limit)
