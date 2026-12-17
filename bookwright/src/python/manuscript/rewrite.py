#!/usr/bin/env python3
"""Four manuscript rewrites behind one command, each with the gates its write obliges.

The same four shapes come back chapter after chapter: a sentence too long for one breath
cut at the clause that separates two of its clauses, a bare `图 X-Y` mention brought into
the one accepted form `如图 X-Y 所示`, a caption re-derived from the statement row the figure
carries inside its fence, and the fence the book's template draws located before somebody
draws the figure in it. Each of them used to be a driver written for one chapter and left
in `data/tmp/`, and the list of gates to re-run afterwards lived in the head of whoever
wrote it.

So: one command, four sub-tasks, and a table that says what each of them owes.

    split-sentences  a long sentence → two, cut at a clause boundary          (proposal)
    bare-refs        `图 X-Y` → `如图 X-Y 所示`, the only form this book uses  (form)
    captions         a figure's statement row → a caption candidate           (proposal)
    placeholders     locate the fences the book's template drew               (read only)

Two kinds of write, and the difference is stated rather than implied:

- **a form the gate defines** (`bare-refs`): the accepted form is written down in
  `audit/content_contract.py`, so `--write` rewrites every finding and there is nothing to
  choose.
- **a proposal that rewrites the author's words** (`split-sentences`, `captions`): the
  command can find the place — the clause boundary, the statement row — but not the words
  that replace it. Every accepted split in this book's history added or changed a phrase
  (`因为…` → `原因是…`, a `它` for the second clause), so `--write` writes nothing until
  `--take` names the proposals to take. `--take all` takes the whole list, which is a
  decision a reader makes after reading it.

A rewrite the command cannot make deterministically is refused and listed with its reason,
never guessed: a half that opens on a connective needs a subject the rule cannot supply, a
row that carries a `（…）` note or a `源：` coordinate is not a caption, a sentence spread
over two manuscript lines is not re-wrapped here. `placeholders` never writes at all — it
locates; drawing the figure is a person's job.

A write that does land goes through `lib/write_checks`: the file is judged before it is
written, and a refusal leaves it exactly as it was, with the line to fix reported. What the
command asks there is the prose shape — the adjacent sentence marks a batch rewrite leaves —
because that is the shape its own proposals can create.

Every sub-task names the `make.py` steps to re-run after it writes, and the list is printed
with the reading so it stops living in somebody's head.

Usage::

    python manuscript/rewrite.py split-sentences --check
    python manuscript/rewrite.py split-sentences --write --take ch1-topic.md:427:1
    python manuscript/rewrite.py bare-refs --write --chapter ch1-topic.md
    python manuscript/rewrite.py captions --check --json
    python manuscript/rewrite.py placeholders --check

Exit codes:
  0  the reading was given, and `--write` would write nothing it was not told to take
  1  `--check` found something `--write` rewrites as it stands (`bare-refs` variants), or a
     write was refused by `lib/write_checks` and nothing landed
  2  usage: an unknown sub-task, a chapter that is not in the manuscript, `--write` on a
     sub-task that never writes, or `--take` naming a proposal that is not on the list
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdfigures, _mdutil, write_checks

# Where this book's threshold for a long sentence comes from: the same key
# `audit/prose_quality.py` measures its per-chapter ratio with, so a reading here and a
# reading there are the same number.
LONG_KEY = "long_sentence_chars"
LONG_FALLBACK = 60
# A sentence is cut at a clause mark the prose already puts between two clauses. The
# classes belong to the pack (`_mdutil.clause_marks` / `sentence_end_marks`), and a mark
# that closes a line without ending a sentence is no cut: it hands the sentence on to what
# follows (`分两种：A，B`).
# A half that opens on one of these words continues the clause before it: cutting there
# leaves a sentence with no subject, and the two or three words that fix it are the
# author's, not a rule's. The first group joins two clauses; the second is a predicate
# whose subject the left half was.
CONNECTIVE = re.compile(
    r"^(但|而|却|也|还|就|便|则|即|并|且|因为|由于|所以|因此|于是|从而|同时|此外|另外|"
    r"例如|比如|若|如果|只要|除非|一旦|即使|虽然|尽管|以及|或者|"
    r"是|为|即|属于|等价|意味|包括|包含|提供|使用|采用|通过|实现|导致|造成|使|让|需要|可以|"
    r"把|被|将|拿|给)"
)
# A clause that hands the sentence on to the next one: the half it opens cannot stand as a
# sentence, whatever follows the comma.
SUBSIDIARY = re.compile(
    r"^(无论|不管|不论|如果|若|假如|虽然|尽管|因为|由于|一旦|即使|只要|除非|当)"
)
# A half whose head is a `从 A 到 B` phrase has no subject of its own: the sentence's
# subject was on the other side of the cut (`ch1-2:428` listed two framework pairs and a
# cut kept one pair as the left half and the predicate as the right one). A half that opens
# on a preposition and then states its own subject (`对每行评估…`, `基于代价模型选择…`) is a
# sentence, so only the `从…到…` pair is refused here.
PREPOSITIONAL_HEAD = re.compile(r"^从[^，。；：]{1,30}到")
# A colon hands the sentence on to its items, and the lead-in usually says how many there
# are: `分两种：A，B` states two. A half holding that lead-in and fewer items has had the
# rest cut off into the other sentence (`分两种：在 Stack 上命中…` / `在 …里命中…`).
ENUMERATION_COUNT = re.compile(
    r"(两|二|三|四|五|六|七|八|九|十|\d+)\s*(种|类|个|步|方面|条|点|层|部分)"
)
# How the items of one enumeration divide: the clause marks the prose already uses, plus
# the conjunction that joins the last two.
ENUMERATION_ITEM = re.compile(r"[，、；]|以及|和|与|及")
ENUMERATION_DIGITS = {
    "两": 2,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}
# A reference lead-in whose predicate is in the other half: `如图 X-Y 所示，` alone is a
# fragment, and the accepted form `如图 X-Y 所示` wants a sentence after it.
REFERENCE_TAIL = "所示"
# A left half ending on one of these is a subordinate clause waiting for its predicate
# (`…相加时，`, `…建立后，`): the sentence it opens is not finished where the cut is made.
CLAUSE_TAIL = ("时", "后", "前", "的话", "之后", "之前", "则", "就")
# A parenthetical is one phrase: a comma inside it separates the note's halves, not the
# sentence's clauses.
PARENTHETICAL_SPAN = re.compile(r"（[^（）]*）|\([^()]*\)")
# The copula-shaped verbs a reference sentence opens with: the accepted form `如图 X-Y 所示`
# already carries them, so dropping one here loses nothing the reader had.
DROP_VERB = re.compile(
    rf"^图 ({_mdutil.FIGURE_ID}) (是|表示|示意|展示|说明|列出|画出|给出|标出|汇总|对比|比较|跟踪|描述)"
)
# The reference shapes `bare-refs` knows how to put back into the accepted form, in the
# order they are tried. Anything else — an enumeration, a reference mid-clause — is
# refused rather than guessed at. `_mdutil.FIGURE_ID` is the number shape the reference
# regex itself is built from, so a variant here cannot be a shape the gate reads differently.
PARENTHETICAL = re.compile(rf"（图 ({_mdutil.FIGURE_ID})）")
SEE_REF = re.compile(rf"见 ?图 ({_mdutil.FIGURE_ID})")
GROUP_LABEL = re.compile(rf"([：:])图 ({_mdutil.FIGURE_ID})「")
GROUP_ITEM = re.compile(rf"、图 ({_mdutil.FIGURE_ID})「")

# A line carries at most a handful of reference shapes; the loop bounds a rewrite that
# somehow never reaches its fixed point instead of spinning on it.
MAX_REFERENCE_PASSES = 4

# Why a proposal is refused. The words are the report's words: each one names what a
# person has to do that the rule cannot.
WRAPPED = "句子跨行"
NO_CLAUSE = "没有子句边界"
STILL_LONG = "切后仍超额"
PROTECTED = "切点只在受保护片段里"
PICTURE_LINE = "图片行折行：把路径接回同一行，不是引用句改写"
HALF_ALONE = "切开后有一半不能独立"
NEEDS_SPLIT = "枚举式引用要拆句"
NO_RULE = "没有一条规则能改成这一种写法"
SOURCE_ROW = "声明行只给出处"
NO_ROW = "没有声明行可抄"
NO_FENCE = "图注下面没有图"
TRAILING = "图注后面还有正文"
NOTE_ROW = "声明行带注"
OUT_OF_BUDGET = "候选超出图注长度"
VAGUE_END = "候选以模糊名词收尾"
NO_VERBS = "书没有给出图注动词表"

# `every`: `--write` rewrites every finding. `taken`: only what `--take` names.
# `none`: the sub-task has nothing to write.
EVERY, TAKEN, NONE = "every", "taken", "none"


@dataclass(frozen=True)
class Task:
    """One rewrite shape: what it does, how far its `--write` reaches, what it obliges."""

    name: str
    summary: str
    reach: str
    gates: tuple[str, ...]  # `make.py` step names to re-run after this sub-task writes


TASKS: dict[str, Task] = {
    "split-sentences": Task(
        name="split-sentences",
        summary="长句在子句边界上切成两句（提案；`--take` 才落盘）",
        reach=TAKEN,
        gates=("readability", "style", "style_rules", "claims", "comprehension"),
    ),
    "bare-refs": Task(
        name="bare-refs",
        summary="裸图号改回唯一写法 `如图 X-Y 所示`",
        reach=EVERY,
        gates=("content_contract", "crossrefs"),
    ),
    "captions": Task(
        name="captions",
        summary="按图体的声明行提出图注候选（提案；`--take` 才落盘）",
        reach=TAKEN,
        gates=("captions", "readability"),
    ),
    "placeholders": Task(
        name="placeholders",
        summary="定位模板画出来的围栏（只定位，不画）",
        reach=NONE,
        gates=(),
    ),
}


@dataclass(frozen=True)
class Finding:
    """One place a sub-task looked at: what it would write, or why it will not.

    `subject` is the text the proposal replaces, exactly as it stands on the line: a
    write re-reads it before it writes, so a proposal that went stale is refused instead
    of landing on whatever moved into its place.
    """

    ref: str
    file: str
    line: int  # 1-based
    subject: str
    proposal: str = ""
    reason: str = ""

    @property
    def writable(self) -> bool:
        return bool(self.proposal) and not self.reason


def long_limit() -> int:
    """The book's long-sentence boundary, in characters."""
    try:
        return int(_config.THRESHOLDS.get(LONG_KEY, LONG_FALLBACK))
    except (TypeError, ValueError):
        return LONG_FALLBACK


def declared_terms() -> list[str]:
    """This book's glossary terms, longest first: a term's spelling is never cut.

    The same line and the same regex `lib/reader.py` reads the glossary with; a term is
    protected so a cut cannot fall inside a term whose own explanation carries a comma, and
    read that explanation as a clause of the sentence.
    """
    path = _config.current().glossary_path()
    if not os.path.isfile(path):
        return []
    return sorted(_mdutil.GLOSSARY_ENTRY_RE.findall(_fsutil.read_text(path)), key=len, reverse=True)


def protected_spans(sentence: str, terms: list[str]) -> list[tuple[int, int]]:
    """(start, end) of every stretch a cut may not land inside.

    A code span, a figure reference, a parenthetical note and a declared term: four
    stretches a comma can sit in without separating two clauses.
    """
    spans = [(match.start(), match.end()) for match in _mdutil.INLINE_CODE_RE.finditer(sentence)]
    spans += [
        (match.start(), match.end())
        for match in _mdutil.figure_shapes()["reference"].finditer(sentence)
    ]
    spans += [(match.start(), match.end()) for match in PARENTHETICAL_SPAN.finditer(sentence)]
    for term in terms:
        start = sentence.find(term)
        while start >= 0:
            spans.append((start, start + len(term)))
            start = sentence.find(term, start + len(term))
    return spans


def inside(spans: list[tuple[int, int]], offset: int) -> bool:
    """Whether one offset falls inside any of these spans."""
    return any(start <= offset < end for start, end in spans)


def cut_of(sentence: str, limit: int, terms: list[str]) -> tuple[int, str]:
    """(offset of the clause boundary to cut at, reason it cannot be cut) for one sentence.

    A cut is taken only when both halves fit under the limit *and* both can stand as
    sentences; of the cuts that qualify, the most balanced one wins, because a split whose
    halves are 58 and 12 characters has only moved the problem.
    """
    if "\n" in sentence:
        return -1, WRAPPED
    spans = protected_spans(sentence, terms)
    hands_on = _mdutil.hands_on_marks()
    marks = [match.start() for match in re.finditer(_mdutil.clause_re(), sentence)]
    cuts = [
        offset
        for offset in marks
        if not inside(spans, offset) and sentence[offset] not in hands_on
    ]
    if not cuts:
        return -1, PROTECTED if marks else NO_CLAUSE
    fitting = [
        offset
        for offset in cuts
        if len(sentence[:offset].strip()) + 1 <= limit
        and len(sentence[offset + 1 :].strip()) <= limit
        and stands_alone(sentence[:offset], sentence[offset + 1 :])
    ]
    if not fitting:
        return -1, HALF_ALONE if cuts else STILL_LONG
    return min(
        fitting, key=lambda offset: max(len(sentence[:offset]), len(sentence[offset + 1 :]))
    ), ""


def stands_alone(left: str, right: str) -> bool:
    """Whether both halves of a cut can read as sentences on their own.

    The right half may not open on a connective, on a prepositional phrase or on a
    predicate whose subject the left half was; the left half may not be a clause that
    hands the sentence on (`无论…`, `如果…`), a reference lead-in whose predicate is now in
    the right half (`如图 X-Y 所示，`), or an enumeration lead-in holding fewer items than
    it states (`分两种：A`). Filling any of those in is a rewrite of the author's words.
    """
    head, tail = left.strip(), right.strip()
    if not head or not tail or CONNECTIVE.match(tail) or SUBSIDIARY.match(head):
        return False
    if PREPOSITIONAL_HEAD.match(tail) or enumeration_unfilled(head):
        return False
    return not head.endswith(REFERENCE_TAIL) and not head.endswith(CLAUSE_TAIL)


def enumeration_unfilled(head: str) -> bool:
    """Whether `head` states how many items follow and holds fewer.

    `分两种：在 Stack 上命中` promises two items and carries one: the second is in the
    other half, so the cut split one enumeration across two sentences. The count is read
    off the lead-in itself, so no table of what gets enumerated is needed. A lead-in is
    only counted when a mark that hands the sentence on follows it (or when it ends the
    half, which is where a cut at that mark leaves it): `两条路径` is a measure word, not an
    enumeration.
    """
    hands_on = _mdutil.hands_on_marks()
    leads = []
    for lead in ENUMERATION_COUNT.finditer(head):
        rest = head[lead.end() :].strip()
        if not rest or rest[0] in hands_on:
            leads.append(lead)
    if not leads:
        return False
    lead = leads[-1]
    run = lead.group(1)
    stated = int(run) if run.isdigit() else ENUMERATION_DIGITS.get(run, 0)
    held = head[lead.end() :].lstrip().lstrip(hands_on)
    items = [item for item in ENUMERATION_ITEM.split(held) if item.strip()]
    return bool(stated) and len(items) < stated


def section_of(lines: list[str]) -> list[tuple[str, int, int]]:
    """(heading, first index, one past last) for each heading's stretch of one chapter.

    The `###` subsection a sentence sits in owns it, and the `##` above owns only what is
    written outside a subsection: attribution is the nearest heading, never the chapter.
    """
    starts = [
        (index, line.strip())
        for index, line in enumerate(lines)
        if _mdutil.HEADING_PREFIX_RE.match(line)
    ]
    out: list[tuple[str, int, int]] = []
    for position, (index, heading) in enumerate(starts):
        end = starts[position + 1][0] if position + 1 < len(starts) else len(lines)
        out.append((heading.lstrip("# ").strip(), index + 1, end))
    return out


def sentence_break() -> re.Pattern[str]:
    """Where one sentence ends, for the purpose of cutting one in two.

    The book's own endings, plus an ASCII terminator only when a space or the line end
    follows it. `_mdutil.split_sentences` — the reader the chapter's long-sentence ratio is
    measured with — splits after every `.`, which is right for counting (`v2.x` is one
    word) and wrong here: a cut there lands inside a version number.
    """
    endings = re.escape(_config.sentence_endings())
    return re.compile(rf"(?<=[{endings}])|(?<=[.!?])(?=\s|$)")


def sentences_of(lines: list[str], start: int, end: int) -> list[str]:
    """The sentences one section's prose is made of, in reading order.

    The prose itself is `_mdutil.prose_only` — the filter that keeps a drawing, a caption
    and a table row out of what is measured as a sentence — and the boundaries are
    `sentence_break`'s. An inline code span is masked before the split, so a full stop
    inside a dotted name in code is not a sentence end, and the returned sentences are
    slices of the prose: a rewrite can quote one back verbatim.
    """
    prose = _mdutil.prose_only("\n".join(lines[start:end]))
    masked = _mdutil.INLINE_CODE_RE.sub(lambda match: "＃" * len(match.group(0)), prose)
    out: list[str] = []
    cursor = 0
    for piece in sentence_break().split(masked):
        out.append(prose[cursor : cursor + len(piece)])
        cursor += len(piece)
    return [sentence for sentence in out if sentence.strip()]


def split_findings(lines: list[str], file: str, limit: int) -> list[Finding]:
    """Every long sentence of one chapter: the cut this command would take, or why not."""
    terms = declared_terms()
    out: list[Finding] = []
    for _heading, start, end in section_of(lines):
        for sentence in sentences_of(lines, start, end):
            body = sentence.strip()
            if len(body) <= limit:
                continue
            offset, reason = cut_of(body, limit, terms)
            line, whole = locate(lines, start, end, body)
            if not whole:
                offset, reason = -1, WRAPPED
            proposal = "" if reason else f"{body[:offset]}。{body[offset + 1 :].lstrip()}"
            out.append(
                Finding(
                    ref=f"{file}:{line}",
                    file=file,
                    line=line,
                    subject=body,
                    proposal=proposal,
                    reason=reason,
                )
            )
    return out


# How much of a sentence has to match a line before the line is taken to be where it
# starts: shorter prefixes repeat all over a chapter and would point at the wrong paragraph.
LOCATE_CHARS = 12
# What the line above has to end with for the next one to open a sentence rather than
# continue it: the pack's line ends, with the Latin terminators (`_mdutil.ends_a_sentence`).


def boundary_above(lines: list[str], index: int, start: int) -> bool:
    """Whether line `index` opens a sentence the file itself separated from the one above.

    `_mdutil.prose_only` terminates a bullet and a quote line that ends without one, so
    that a bullet run does not read as one long sentence. That terminator is the reader's,
    not the file's: a sentence the reading opened there sits on the *tail* of the one above
    (`不同` wrapped as `不` / `同…`), and cutting it would cut a word in half.
    """
    if index <= start:
        return True
    above = lines[index - 1].rstrip()
    return (
        not above.strip()
        or _mdutil.ends_a_sentence(above)
        or bool(_mdutil.HEADING_PREFIX_RE.match(above))
    )


def locate(lines: list[str], start: int, end: int, sentence: str) -> tuple[int, bool]:
    """(1-based line the sentence starts on, whether it stands on that line entire).

    A prose line carries several sentences; a sentence the author wrapped stands on two.
    The second kind is refused: cutting it means re-wrapping the paragraph, which is a
    diff nobody asked this command for. The line is still reported, so the author has the
    place to go to. A sentence read off the prose and not found verbatim in the file is
    one the reader extended (a bullet line gets its terminator there), so it is looked
    for by its opening too.
    """
    for index in range(start, end):
        if sentence and sentence in lines[index]:
            whole = lines[index].count(sentence) == 1
            returns = lines[index].lstrip().startswith(sentence)
            return index + 1, whole and (not returns or boundary_above(lines, index, start))
    for index in range(start, end):
        head = lines[index].strip()
        if len(head) >= LOCATE_CHARS and sentence.startswith(head):
            return index + 1, False
    probe = sentence[:LOCATE_CHARS]
    for index in range(start, end):
        if probe and probe in lines[index]:
            return index + 1, False
    return -1, False


def rewrite_once(line: str) -> tuple[str, str]:
    """One pass of the reference rules: (the line with one shape put right, or a reason).

    The rules are tried in the order the shapes are met in prose. Each pass rewrites the
    first shape it finds and the caller runs it again, so a line carrying two variants
    reaches the accepted form in one `--write` and a second run finds nothing. What no rule
    names is not answered here: `rewrite_reference` asks the accepted-form test what is
    still pending, because that test is the one the finding was raised with.
    """
    if PARENTHETICAL.search(line):
        return PARENTHETICAL.sub(lambda m: f"（如图 {m.group(1)} 所示）", line), ""
    if SEE_REF.search(line):
        return SEE_REF.sub(lambda m: f"如图 {m.group(1)} 所示", line), ""
    if GROUP_LABEL.search(line):
        return GROUP_ITEM.sub(
            lambda m: f"；如图 {m.group(1)} 所示，「",
            GROUP_LABEL.sub(lambda m: f"。如图 {m.group(2)} 所示，「", line),
        ), ""
    if DROP_VERB.search(line):
        return DROP_VERB.sub(lambda m: f"如图 {m.group(1)} 所示，", line), ""
    return line, ""


def accepted(text: str, match: re.Match[str]) -> bool:
    """Whether a reference is written in the one accepted form, `如图 X-M 所示`.

    The test is `lib/write_checks.accepted_citation`'s, the one `audit/content_contract.py`
    raises its findings with: written once, so the finding and the rewrite cannot disagree
    about which references are left.
    """
    return write_checks.accepted_citation(text, match)


def pending(text: str) -> list[re.Match[str]]:
    """The references in this text that are not written in the accepted form."""
    reference = _mdutil.figure_shapes()["reference"]
    return [match for match in reference.finditer(text) if not accepted(text, match)]


def rewrite_reference(line: str) -> tuple[str, str]:
    """(the line in the accepted form, reason it cannot all be put there).

    Iterated to a fixed point: a line with two shapes is finished in two passes rather
    than reported twice. What is still pending at the fixed point is refused, and the
    reason says which kind: an enumeration joined by `、` needs a sentence the rule cannot
    write, and anything else is a spelling no rule covers.
    """
    working = line
    for _pass in range(MAX_REFERENCE_PASSES):
        moved, _reason = rewrite_once(working)
        if moved == working:
            break
        working = moved
    left = pending(working)
    if not left:
        return working, ""
    joined = re.search(rf"图 {_mdutil.FIGURE_ID}[、与]|[、与]图 {_mdutil.FIGURE_ID}", working)
    return "", NEEDS_SPLIT if joined else NO_RULE


def bare_ref_findings(lines: list[str], file: str) -> list[Finding]:
    """Every prose reference in one chapter that is not written `如图 X-M 所示`.

    The reading is the gate's: the same paragraphs (`prose_paragraphs` joins the wrapped
    lines so a reference split by the wrap still reads as one phrase), the same reference
    shape from `_mdutil.figure_shapes`, and the same accepted tail.

    The proposal is written for the whole line, because the rule that puts a reference back
    into the accepted form reads the line around it (`见图 ` becomes `如图 … 所示`, an
    enumeration is split). One line therefore carries one proposal, whichever of its
    references was reported.
    """
    reference = _mdutil.figure_shapes()["reference"]
    out: list[Finding] = []
    for first, text in prose_blocks(lines):
        for match in reference.finditer(text):
            if accepted(text, match):
                continue
            line = first + text.count("\n", 0, match.start())
            source = lines[line - 1]
            proposal, reason = rewrite_reference(source)
            if source.lstrip().startswith("!["):
                proposal = ""
                reason = PICTURE_LINE
            out.append(
                Finding(
                    ref=f"{file}:{line}",
                    file=file,
                    line=line,
                    subject=source,
                    proposal=proposal if proposal != source else "",
                    reason=reason,
                )
            )
    return out


def prose_blocks(lines: list[str]) -> list[tuple[int, str]]:
    """One chapter's prose as paragraphs, with the first line's number.

    `lib/_mdutil.prose_paragraphs` is the definition `audit/content_contract.py` reads the
    reference form off; a command that judged per physical line would report a reference
    the wrap split as a variant.
    """
    return _mdutil.prose_paragraphs(lines)


def caption_budget() -> tuple[int, int]:
    """(shortest, longest) caption body this book accepts at its normal threshold."""
    limits = write_checks.caption_limits()
    return int(limits["min_chars"]), int(limits["max_chars"])


def caption_verb() -> str:
    """The verb a derived caption opens with: the book's own first one, or ""."""
    verbs = write_checks.caption_verbs()
    return verbs[0] if verbs else ""


NOTE = re.compile(r"[（(][^（）()]*[）)]\s*$")


def caption_findings(lines: list[str], file: str) -> list[Finding]:
    """Captions the caption gate reports, with the row's own caption for each.

    Which lines are asked about is the gate's reading: every caption line outside a fence,
    trailing prose first, then the four shape rules. A caption line the gate accepts already
    agrees with its figure, and this sub-task never touches one: what it has to say is
    already said. The rest are the reading the caption gate prints, one caption at a time;
    for each, the statement row in the fence under it can supply a caption — `示意：` names
    what the figure draws, so the book's own first verb plus that clause is a caption in the
    gate's shape.

    The derivation is refused where the row is not caption-shaped or is missing: a `源：` row
    states a coordinate and not a sentence, a row carrying a `（…）` notice qualifies its own
    claim (cutting the notice off to reach caption length would drop a claim the figure
    makes), prose written after the caption's closing bold is not the caption, and a
    figure whose fence is not under the caption has nothing to derive from. What the row
    states is *what is drawn*; a caption names the figure, and only the short rows let the
    two be the same words.

    The gate's fifth reading — a caption that repeats its neighbour or names nothing its
    section does — is about meaning and cannot be derived from a statement row, so it stays
    with the gate.
    """
    shape = _mdutil.figure_shapes()["caption"]
    verb = caption_verb()
    mask = _mdutil.fence_mask(lines)
    out: list[Finding] = []
    for index, line in enumerate(lines):
        if mask[index]:
            continue
        caption = line.strip()
        match = shape.match(caption)
        if match is None:
            continue
        if not write_checks.caption_trailing(caption) and not caption_problem(match.group(2)):
            continue  # the gate accepts this caption: it agrees
        proposal, reason = derived_caption(caption, match, lines, index, shape, verb)
        if proposal and proposal == caption:
            continue  # the derived caption is the one already there
        out.append(
            Finding(
                ref=f"{file}:{index + 1}",
                file=file,
                line=index + 1,
                subject=caption,
                proposal=proposal,
                reason=reason,
            )
        )
    return out


def derived_caption(
    caption: str,
    match: re.Match[str],
    lines: list[str],
    index: int,
    shape: re.Pattern[str],
    verb: str,
) -> tuple[str, str]:
    """(the caption the figure's own row supplies, reason it cannot supply one).

    The order is the order a reader checks them in: does this line carry prose after the
    caption (the gate's first reading, and the one that makes the line not a caption at
    all), is there a fence under it, does the fence name a row, and is the row short enough
    to be a caption. Each refusal names the one that failed.
    """
    if write_checks.caption_trailing(caption):
        return "", TRAILING
    fence, _why = _mdfigures.owned_fence(lines, index)
    if fence is None:
        return "", NO_FENCE
    body = fence[2]
    sketch = _mdfigures.conceptual_row(body)
    if sketch is None:
        return "", SOURCE_ROW if _mdfigures.provenance_row(body) else NO_ROW
    if NOTE.search(sketch):
        return "", NOTE_ROW
    if not verb:
        return "", NO_VERBS
    title = f"{verb}{NOTE.sub('', sketch).strip()}"
    problem = derived_problem(title)
    return ("", problem) if problem else (titled(caption, shape, title), "")


def derived_problem(title: str) -> str:
    """Why this derived title cannot be written, "" when it can.

    The candidate has to be a caption the gate would accept: dropping the row's opening
    verb or its notice can leave a title outside the book's length budget. What it also
    may not be is a vague trailing noun (`… 的架构`), the case the gate exists to catch —
    a rewrite that hands the gate the violation it was fixing is worse than no rewrite.
    """
    low, high = caption_budget()
    if not low <= len(title) <= high:
        return OUT_OF_BUDGET
    return vague_title(title)


def caption_problem(title: str) -> str:
    """Why this caption title fails the caption gate's shape rules, "" when it passes.

    The four rules `audit/captions.py` applies at the book's normal threshold, asked of
    `lib/write_checks.caption_verdict` so the rewrite hands the gate a caption in the
    gate's own shape: the length floor and ceiling, the vague trailing noun, and the
    leading verb. The fifth thing that gate reports — a caption that repeats its neighbour
    or says nothing its section does — is about meaning, cannot be derived from a statement
    row, and stays there.
    """
    kind, _hint = write_checks.caption_verdict(title, write_checks.caption_limits())
    return kind


def titled(caption: str, shape: re.Pattern[str], title: str) -> str:
    """The same caption line with its title replaced, keeping label and tail as they are."""
    match = shape.match(caption.strip())
    if match is None:
        return ""
    return f"{caption.strip()[: match.start(2)]}{title}{caption.strip()[match.end(2) :]}"


def vague_title(title: str) -> str:
    """Why this title ends on a vague noun the caption gate rejects, "" when it does not."""
    kind, _hint = write_checks.caption_verdict(title, write_checks.caption_limits())
    return VAGUE_END if kind == "VAGUE" else ""


def template_phrases() -> tuple[str, ...]:
    """The template sentences this book declares in `book.toml [figures]`."""
    return write_checks.template_phrases()


def template_fences(lines: list[str], file: str) -> list[Finding]:
    """Every `text` fence whose body carries one of the book's declared template sentences.

    This is the first branch of `audit/placeholders.py`'s judgment — the book's own phrase,
    asked before any structural test — and it is the branch that finds the template's own
    summary boxes: the template says what it draws, so the shape of what it draws does not
    have to be guessed at. The structural fallback stays with the gate; this command never
    claims a fence the gate does not also call a placeholder.
    """
    phrases = template_phrases()
    out: list[Finding] = []
    index = 0
    while index < len(lines):
        if not _mdfigures.drawing_fence(lines[index]):
            index += 1
            continue
        end = _mdfigures.figure_fence_end(lines, index)
        if end is None:
            index += 1
            continue
        body = "\n".join(lines[index + 1 : end - 1])
        hit = next((phrase for phrase in phrases if phrase in body), "")
        if hit:
            mark = _mdutil.fence_mark_of(lines[index + 1])
            out.append(
                Finding(
                    ref=f"{file}:{index + 1}",
                    file=file,
                    line=index + 1,
                    subject=mark[1] if mark else "",
                    reason=f"模板画出来的围栏（「{hit}」）",
                )
            )
        index = end
    return out


def numbers(findings: list[Finding]) -> list[Finding]:
    """The findings of one chapter with a ref that is unique within it.

    A line can carry two findings (two references in one paragraph line, two sentences in
    one line), so the ref carries an ordinal within its line; the ordinal follows reading
    order and so is stable for a manuscript nobody edited.
    """
    seen: dict[str, int] = {}
    out: list[Finding] = []
    for item in findings:
        seen[item.ref] = seen.get(item.ref, 0) + 1
        out.append(
            Finding(
                ref=f"{item.ref}:{seen[item.ref]}",
                file=item.file,
                line=item.line,
                subject=item.subject,
                proposal=item.proposal,
                reason=item.reason,
            )
        )
    return out


def scan(task: str, paths: Sequence[str]) -> list[Finding]:
    """Every finding of one sub-task, in reading order."""
    out: list[Finding] = []
    for path in paths:
        file = _config.manuscript_rel(path)
        lines = chapter_lines(path)
        if task == "split-sentences":
            found = split_findings(lines, file, long_limit())
        elif task == "bare-refs":
            found = bare_ref_findings(lines, file)
        elif task == "captions":
            found = caption_findings(lines, file)
        else:
            found = template_fences(lines, file)
        out.extend(numbers(found))
    return out


def chapter_lines(path: str) -> list[str]:
    """One manuscript file as lines without their newlines, and in one piece otherwise.

    `_fsutil.read_lines` keeps the terminator on every line, which is right for a reader
    that only looks and wrong here: a rewrite writes the list back joined with `\n`, so a
    reader that kept them would double every newline in the chapter.
    """
    return _fsutil.read_text(path).split("\n")


def chapter_file(name: str) -> str:
    """The file a manuscript-relative name stands for: the inverse of `manuscript_rel`.

    A finding carries the name the report prints (relative to the manuscript), so a write
    has to get back to the path it read, including the one a `--chapter /abs/path` run
    produced — that name is relative with `..` in it, and joining is what undoes it.
    """
    return os.path.normpath(os.path.join(_config.MANUSCRIPT_DIR, name))


def chapter_path(name: str) -> str:
    """The manuscript file a `--chapter` argument names, or a refusal that says so."""
    path = name if os.path.isabs(name) else os.path.join(_config.MANUSCRIPT_DIR, name)
    if not os.path.isfile(path):
        raise _errors.ToolError(f"没有这一章：{name}", 2)
    return path


def selected(chapter: str | None) -> list[str]:
    """The files this run reads: one chapter, or the whole body in reading order."""
    if chapter:
        return [chapter_path(chapter)]
    return list(_config.chapter_files(include_cover=False))


def take_names(found: list[Finding], task: Task, take: str | None) -> set[str]:
    """The refs `--write` is to take, or a refusal naming the ones that are not proposals."""
    if take is None:
        return set()
    wanted = {ref.strip() for ref in take.split(",") if ref.strip()}
    if "all" in wanted:
        return {item.ref for item in found if item.writable}
    known = {item.ref for item in found}
    unknown = sorted(wanted - known)
    if unknown:
        raise _errors.ToolError(f"{task.name}：没有这些提案：{'、'.join(unknown)}", 2)
    return {item.ref for item in found if item.ref in wanted and item.writable}


def apply(found: list[Finding], chosen: set[str]) -> list[str]:
    """Write the chosen proposals into the manuscript; return the files that changed.

    A write replaces one line with the proposal that was read off it, and it re-reads the
    line first: a proposal whose line has moved on is skipped rather than applied to
    whatever took its place. Two references in one line are one line edit, so the first
    chosen proposal on a line is the one written.
    """
    written: list[str] = []
    by_file: dict[str, dict[int, Finding]] = {}
    for item in found:
        if item.ref in chosen:
            by_file.setdefault(item.file, {}).setdefault(item.line, item)
    for file, rows in by_file.items():
        path = chapter_file(file)
        lines = chapter_lines(path)
        changed = False
        for line, item in rows.items():
            index = line - 1
            if index >= len(lines) or item.subject not in lines[index]:
                continue
            lines[index] = lines[index].replace(item.subject, item.proposal, 1)
            changed = True
        if changed:
            _fsutil.write_text(path, "\n".join(lines))
            written.append(file)
    return written


def counts(found: list[Finding]) -> dict[str, int]:
    """Per manuscript file: the findings that file contributed."""
    rows: dict[str, int] = {}
    for item in found:
        rows[item.file] = rows.get(item.file, 0) + 1
    return dict(sorted(rows.items()))


def reasons(found: list[Finding]) -> dict[str, int]:
    """How many of this run's findings each refusal explains, most frequent first."""
    rows: dict[str, int] = {}
    for item in found:
        if item.reason:
            rows[item.reason] = rows.get(item.reason, 0) + 1
    return dict(sorted(rows.items(), key=lambda row: -row[1]))


def gates_line(task: Task) -> str:
    """The gates a write obliges, in the spelling `make.py` takes."""
    if not task.gates:
        return "只定位，不落笔：没有需要重跑的门禁"
    return (
        f"改完重跑：{'、'.join(task.gates)}（make.py check --only {','.join(task.gates)}）\n"
        "先跑 scripts/check-content-edit.sh：事实、术语定义、图注引用、论断四问一次问完，比全量快一个数量级"
    )


def report(task: Task, found: list[Finding], written: list[str], as_json: bool, fails: bool) -> int:
    """Print the reading and return the exit code the caller decided on.

    `fails` is decided by the caller: what turns this red is what `--write` would write
    without a selection, and only `bare-refs` rewrites a form it did not have to choose.
    """
    proposals = [item for item in found if item.writable]
    refused = [item for item in found if item.reason]
    if as_json:
        payload = {
            "task": task.name,
            "gates": list(task.gates),
            "files": counts(found),
            "findings": [asdict(item) for item in found],
            "totals": {
                "findings": len(found),
                "proposals": len(proposals),
                "refused": len(refused),
            },
            "reasons": reasons(found),
            "written": written,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1 if fails else 0
    print(f"{task.name}：{task.summary}")
    print(f"  读数：{len(found)} 处（可写 {len(proposals)} 处，留给人 {len(refused)} 处）")
    if refused:
        print("  留给人：" + "、".join(f"{name} {count}" for name, count in reasons(found).items()))
    for item in found:
        mark = "可写" if item.writable else item.reason
        print(f"  {item.ref} [{mark}]")
        if item.writable:
            print(f"    → {item.proposal}")
    if written:
        print(f"已写回 {len(written)} 个文件：{'、'.join(written)}")
    elif proposals and task.reach == TAKEN:
        print("提案是给人挑的：`--write --take <ref>` 落盘那些，`--take all` 落盘全部")
    print("  " + gates_line(task))
    return 1 if fails else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("task", choices=sorted(TASKS), help="哪一类改写")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="只报；不写手稿")
    mode.add_argument("--write", action="store_true", help="把手稿改成读数写的样子")
    parser.add_argument("--chapter", metavar="FILE", help="只处理这一章")
    parser.add_argument("--take", metavar="REF[,REF]|all", help="`--write` 要落盘哪些提案")
    parser.add_argument("--json", action="store_true", help="机器可读的输出")
    args = parser.parse_args(sys.argv[1:] if argv is None else list(argv))

    task = TASKS[args.task]
    if args.write and task.reach == NONE:
        raise _errors.ToolError(f"{task.name} 只定位不落笔：它没有可写的改写", 2)
    found = scan(task.name, selected(args.chapter))
    chosen: set[str] = set()
    if args.write:
        chosen = (
            {item.ref for item in found if item.writable}
            if task.reach == EVERY
            else take_names(found, task, args.take)
        )
    written = apply(found, chosen) if chosen else []
    fails = task.reach == EVERY and any(item.writable for item in found) and not args.write
    return report(task, found, written, args.json, fails)


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
