#!/usr/bin/env python3
"""The three sentences a figure needs, derived from the one row they must agree on.

A figure meets a reader three times — its caption (`**图 X-Y: …**`), the prose sentence that
points at it (`如图 X-Y 所示，…`), and, where figures stand in a group, the bridge that
introduces the group. None of the three is read by the other two while they are written, and
the one thing they all have to agree on is the fence's own statement row — `<!-- 示意：… -->`
or `<!-- 源：路径:行-行 -->` — which nothing read either.

This command derives the three from that row and prints them. It writes nothing: the drafts
are what a person confirms, and the gates (`audit/captions.py`'s TOPIC, `audit/
content_contract.py`'s REFERENCE_FORM, `audit/figure_clusters.py`'s bridge) judge the
sentences that land. Each draft is put through the gate's own predicate before it is
printed — the draft is substituted into the manuscript in memory and the gate's function is
asked — so a draft this command shows is one the gate accepts, and a draft it cannot make
pass ends the run as a refusal rather than as advice.

A figure whose fence carries no statement row is refused with the reason: a caption invented
from a heading alone would be the guess this exists to replace.

Usage:
  python manuscript/figures.py --derive "图 X-Y"
  python manuscript/figures.py --derive X-Y --chapter ch1-topic.md
  python manuscript/figures.py --derive "图 X-Y" --json

Exit codes:
  0  three drafts (or two, when the figure stands in no cluster), each passing its gate
  1  refused: no statement row, an over-long or over-short topic, a figure that is not
     there, or a draft the gate rejects
  2  usage error
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import NamedTuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdfigures, _mdutil, write_checks
from lib.figurequality import manuscript_files

# Where a derived topic is cut when it runs past the caption budget: a clause mark first, a
# word space second, and the connectives a cut can leave hanging are dropped from the end.
CLAUSE_MARKS = "、，,；;：:"
TRAILING_CONNECTIVES = "".join(CLAUSE_MARKS) + "的与和及把将被对从在为是由"
# A topic has to say something: two characters is a word, less is a fragment.
MIN_TOPIC = 2


class Draft(NamedTuple):
    """One derived sentence, and the gate's reading of it — `complaint` '' when it passes."""

    label: str
    text: str
    gate: str
    complaint: str

    @property
    def passes(self) -> bool:
        return bool(self.text) and not self.complaint


class Derivation(NamedTuple):
    """What the command derives for one figure, drafts and the row they came from."""

    figure: str
    chapter: str
    line: int
    statement: str
    heading: str
    current: str
    drafts: list[Draft]
    refusal: str

    def payload(self) -> dict:
        return {
            "figure": self.figure,
            "chapter": self.chapter,
            "line": self.line,
            "statement": self.statement,
            "heading": self.heading,
            "current": self.current,
            "drafts": [
                {
                    "kind": draft.label,
                    "text": draft.text,
                    "gate": draft.gate,
                    "complaint": draft.complaint,
                }
                for draft in self.drafts
            ],
            "refusal": self.refusal,
        }


def caption_policy() -> tuple[str, int, int] | None:
    """The verb, the shortest and the longest a caption may be — the book's own policy.

    `audit/captions.py` reads the same three: the leading verbs and the `normal` preset are
    the numbers its default run judges with, so a draft written within them is one the
    length and verb rules accept. A book that declares neither gets no draft: inventing a
    budget would be a rule of this command rather than a rule of the book.
    """
    captions = _config.CAPTIONS
    verbs = [str(verb) for verb in (captions.get("leading_verbs") or [])]
    preset = (captions.get("presets") or {}).get("normal") or {}
    if not verbs or "max_chars" not in preset:
        return None
    return verbs[0], int(preset.get("min_chars", 0)), int(preset["max_chars"])


def first_clause(text: str) -> str:
    """The topic half of a statement: what it says before the aside it also says."""
    cut = len(text)
    for mark in CLAUSE_MARKS:
        found = text.find(mark)
        if 0 < found < cut:
            cut = found
    return text[:cut].strip()


def without_notes(text: str) -> str:
    """A statement row without its parentheticals: the notes say why the drawing is a sketch."""
    out = text
    for opener, closer in (("（", "）"), ("(", ")")):
        while opener in out:
            start = out.find(opener)
            end = out.find(closer, start)
            if end < 0:
                break
            out = out[:start] + out[end + 1 :]
    return out.strip()


def heading_topic(heading: str) -> str:
    """A `###` heading without its number: `1.2.3 小节标题` → `小节标题`."""
    head, _, rest = heading.strip().partition(" ")
    if rest and head.rstrip(".").replace(".", "").isdigit():
        return rest.strip()
    return heading.strip()


def declared_stem(path: str) -> str:
    """A declared path's own name without its suffix: the path's last segment, less `.<后缀>`."""
    return os.path.splitext(os.path.basename(path))[0]


def statement_row(body: list[str]) -> str | None:
    """The fence's statement row — its `示意：` line, else its `源：` line — or None.

    Those two are the rows a figure states something *about itself* in; `省略：` and the
    fence id state something about the drawing's envelope, not about what it shows.
    """
    for row in body:
        if _mdfigures.carries_conceptual(row) or _mdfigures.source_range(row) is not None:
            return row.strip()
    return None


def topic(row: str, heading: str) -> tuple[str, str]:
    """What the figure is about, and why when the row cannot say it.

    A `示意：` row says it in words, so the sentence before its first clause mark is the
    topic. A `源：` row names a location, not a subject: the topic is then the declared type
    plus the `###` heading the figure sits in — and when that section has no heading, the row
    alone cannot say what the drawing shows, which is a refusal rather than an invention.
    """
    sketch = _mdfigures.CONCEPTUAL_RE.search(row)
    if sketch is not None:
        clause = first_clause(without_notes(sketch.group(1).strip()))
        if len(clause) < MIN_TOPIC:
            return "", f"`示意：` 行只有「{clause}」，给不出图注的主题"
        return clause, ""
    declared = _mdfigures.source_range(row)
    if declared is None:
        return "", "围栏没有 `示意：`／`源：` 声明行，主题无从派生"
    section = heading_topic(heading)
    if not section:
        return "", "围栏只有 `源：` 行，所在小节没有 `###` 标题，主题无从派生"
    stem = declared_stem(declared[0])
    return (section if stem in section else f"{stem} 的{section}"), ""


def _clip(text: str, room: int) -> str:
    """The most of a topic that fits one caption, cut at a clause or a word boundary."""
    cut = max(text.rfind(mark, 0, room) for mark in CLAUSE_MARKS)
    cut = max(cut, text.rfind(" ", 0, room))
    clipped = (text[:cut] if cut > 0 else text[:room]).rstrip()
    return clipped.rstrip(TRAILING_CONNECTIVES).rstrip()


def caption(row: str, heading: str) -> tuple[str, str]:
    """The caption draft, and why when there is none: a verb from the policy plus the topic."""
    policy = caption_policy()
    if policy is None:
        return "", "本书的 style.json 没有声明图注动词表或 normal 长度档，派生没有可依的边界"
    verb, shortest, longest = policy
    subject, reason = topic(row, heading)
    if not subject:
        return "", reason
    if len(subject) > longest - len(verb):
        subject = _clip(subject, longest - len(verb))
    text = f"{verb} {subject}" if subject[:1].isascii() else f"{verb}{subject}"
    if len(text) < shortest:
        return "", f"派生出的图注只有 {len(text)} 字（{text}），低于 {shortest} 字"
    return text, ""


def citation(figure: str, row: str, heading: str) -> tuple[str, str]:
    """The sentence that points at the figure: `如图 X-Y 所示，<topic>。`"""
    subject, reason = topic(row, heading)
    if not subject:
        return "", reason
    return f"如{_mdutil.figure_label()} {figure} 所示，{subject}。", ""


def bridge(group: list[tuple[int, str]], lines: list[str]) -> tuple[str, str]:
    """The sentence that introduces a cluster: `这三张图共同刻画<主题>：图 X-Y、图 X-Z。`

    The subject is the `###` heading of the section the group opens in, and — where that
    section has none — what the group's first figure says about itself: the same statement
    row the three sentences all come from. The count and the unit come from `write_checks`,
    which generates the hints the cluster gate reads this sentence back with: one spelling,
    so a sentence this command prints is one the gate reads as a bridge.
    """
    first = group[0][0] - 1
    section = heading_topic(write_checks.section_heading(lines, first))
    if not section:
        fence, _reason = _mdfigures.owned_fence(lines, first)
        row = statement_row(fence[2]) if fence is not None else None
        section, _why = topic(row or "", "")
    if not section:
        return "", "图簇第一张既不在 `###` 小节里，也没有声明行，桥接句的主体无从派生"
    label = _mdutil.figure_label()
    names = "、".join(f"{label} {figure}" for _line, figure in group)
    lead = write_checks.bridge_lead(len(group))
    return f"{lead}{write_checks.BRIDGE_VERB}{section}：{names}。", ""


def _caption_complaint(lines: list[str], index: int, figure: str, text: str) -> str:
    """Whether the caption draft, put in place of the caption, still passes the TOPIC rule."""
    match = _mdutil.figure_shapes()["caption"].match(lines[index].strip())
    if match is None:  # pragma: no cover - the index came from this very shape
        return "找不到这一行的图注"
    start, end = match.span(2)
    candidate = list(lines)
    stripped = lines[index].strip()
    candidate[index] = stripped[:start] + text + stripped[end:]
    found = [drift for drift in write_checks.topic_drifts(candidate) if drift.fig_id == figure]
    return found[0].message if found else ""


def _citation_complaint(sentence: str, figure: str) -> str:
    """Whether the sentence cites this figure in the one form the book accepts."""
    reference = _mdutil.figure_shapes()["reference"].search(sentence)
    if reference is None:
        return "引用句没有点名任何一张图"
    if reference.group(1) != figure:
        return f"引用句点名的是图 {reference.group(1)}"
    if not write_checks.accepted_citation(sentence, reference):
        return "引用句不是「如图 X-Y 所示」这一种写法"
    return ""


def _bridge_complaint(
    lines: list[str], group: list[tuple[int, str]], sentence: str, figure: str
) -> str:
    """Whether the bridge draft, put above the cluster, is one the cluster gate reads."""
    first = group[0][0] - 1
    candidate = list(lines)
    candidate.insert(first, sentence)
    bridged, _hint = write_checks.has_bridge(candidate, first + 1)
    if not bridged:
        return "桥接句没有命中桥接词表，图簇门禁不会把它读作桥接"
    named = {found.group(1) for found in _mdutil.figure_shapes()["reference"].finditer(sentence)}
    missing = [member for _line, member in group if member not in named]
    if missing:
        return f"桥接句没有点名图簇里的 {'、'.join(missing)}"
    return ""


def figure_id(figure: str) -> str:
    """The number the argument names: `图 X-Y` and `X-Y` are both `X-Y`."""
    stripped = figure.strip()
    reference = _mdutil.figure_shapes()["reference"].search(stripped)
    return reference.group(1) if reference is not None else stripped


class Located(NamedTuple):
    """One caption: the file holding it, that file's lines, its 0-based line, its number."""

    path: str
    lines: list[str]
    caption: int
    figure: str


def locate(figure: str, pattern: str | None = None) -> tuple[Located | None, str]:
    """The one caption the argument names, or the reason there is not exactly one.

    Two captions with one number is a refusal, not a pick: the drafts for two different
    drawings are not the same drafts.
    """
    wanted = figure_id(figure)
    caption_re = _mdutil.figure_shapes()["caption"]
    found: list[Located] = []
    for path in manuscript_files(pattern):
        lines = _fsutil.read_text(path).split("\n")
        mask = _mdutil.fence_mask(lines)
        for index, line in enumerate(lines):
            match = caption_re.match(line.strip())
            if match is not None and not mask[index] and match.group(1) == wanted:
                found.append(Located(path, lines, index, wanted))
    if not found:
        return None, f"图 {wanted} 不在手稿里：先确认图号，或用 --chapter 收窄范围"
    if len(found) > 1:
        names = "、".join(os.path.basename(one.path) for one in found)
        return None, f"图 {wanted} 同时出现在 {names}：用 --chapter 指定其中一处"
    return found[0], ""


def derive(figure: str, pattern: str | None = None) -> Derivation:
    """The three drafts for one figure, each judged by the gate that will read it.

    The drafts are derived from the statement row and the section heading only. Nothing here
    reads the current caption for anything but context: the caption that is there is what a
    person compares against, not an input to the derivation.
    """
    found, reason = locate(figure, pattern)
    if found is None:
        return Derivation(figure_id(figure), "", 0, "", "", "", [], reason)
    lines, index, number = found.lines, found.caption, found.figure
    chapter = os.path.basename(found.path)
    heading = write_checks.section_heading(lines, index)
    current = lines[index].strip()
    fence, owned_reason = _mdfigures.owned_fence(lines, index)
    if fence is None:
        return Derivation(
            number,
            chapter,
            index + 1,
            "",
            heading,
            current,
            [],
            f"该图注名下没有可读的文本围栏（{owned_reason}），声明行不在任何围栏里",
        )
    row = statement_row(fence[2])
    if row is None:
        return Derivation(
            number,
            chapter,
            index + 1,
            "",
            heading,
            current,
            [],
            "围栏没有 `示意：`／`源：` 声明行：先画出声明行（`diagram_assets.py --regenerate "
            "--form ascii` 会写），再派生",
        )
    drafts: list[Draft] = []
    caption_text, caption_reason = caption(row, heading)
    drafts.append(
        Draft(
            "图注",
            caption_text,
            "captions TOPIC",
            caption_reason or _caption_complaint(lines, index, number, caption_text),
        )
    )
    citation_text, citation_reason = citation(number, row, heading)
    drafts.append(
        Draft(
            "引用句",
            citation_text,
            "content_contract REFERENCE_FORM",
            citation_reason or _citation_complaint(citation_text, number),
        )
    )
    group = next(
        (
            group
            for group in write_checks.figure_groups(lines, *write_checks.cluster_limits())
            if any(line == index + 1 for line, _figure in group)
        ),
        [],
    )
    if group:
        bridge_text, bridge_reason = bridge(group, lines)
        drafts.append(
            Draft(
                "桥接句",
                bridge_text,
                "figure_clusters BRIDGE",
                bridge_reason or _bridge_complaint(lines, group, bridge_text, number),
            )
        )
    return Derivation(number, chapter, index + 1, row, heading, current, drafts, "")


def _padded(text: str, width: int) -> str:
    """`text` in a column `width` terminal cells wide, so the three drafts line up."""
    return text + " " * max(0, width - _mdutil.display_width(text))


def suggested(lines: list[str], at: int, body: list[str]) -> str:
    """The caption a fence body implies, '' when its statement row cannot say one.

    The drawing side writes the statement row (`_mdfigures.figure_rows`) and the derivation
    reads it back from the same place: one row, two consumers, so the two can never start
    from different text.
    """
    row = statement_row(body)
    if row is None:
        return ""
    text, _reason = caption(row, write_checks.section_heading(lines, at))
    return text


def render(derivation: Derivation) -> None:
    """Print the drafts a person confirms: the row they came from, then one line each."""
    if derivation.refusal:
        print(f"图 {derivation.figure} 无从派生：{derivation.refusal}")
        return
    print(f"图 {derivation.figure} · {derivation.chapter}:{derivation.line}")
    print(f"  {_padded('声明行', 12)}{derivation.statement}")
    print(f"  {_padded('小节', 12)}{derivation.heading or '（没有 ### 标题）'}")
    print(f"  {_padded('现图注', 12)}{derivation.current}")
    for draft in derivation.drafts:
        verdict = "✓" if draft.passes else f"✗ {draft.complaint}"
        print(
            f"  {_padded(draft.label + '草案', 12)}"
            f"{_padded(draft.text or '（未派生）', 56)}{draft.gate} {verdict}"
        )
    if not any(draft.label == "桥接句" for draft in derivation.drafts):
        print(f"  {_padded('桥接句草案', 12)}（该图不在图簇里，没有要引入的一组图）")


def main(argv: list[str] | None = None) -> int:
    _fsutil.pin_stdout_utf8()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--derive", metavar="FIGURE", help="派生这一张图的三句话（`图 X-Y` 或 `X-Y`）"
    )
    parser.add_argument("--chapter", metavar="GLOB", help="只在这本书的这个手稿文件里找")
    parser.add_argument("--json", action="store_true", help="机器可读的草案")
    args = parser.parse_args(argv)
    if not args.derive:
        parser.print_usage(sys.stderr)
        print("error: 需要 --derive <图号>：这条命令只派生，不写手稿", file=sys.stderr)
        return 2
    _config.current()  # an unconfigured book is a refusal, not an empty derivation
    derivation = derive(args.derive, args.chapter)
    if args.json:
        print(json.dumps(derivation.payload(), ensure_ascii=False, indent=2))
    else:
        render(derivation)
    failed = derivation.refusal or any(
        not draft.passes for draft in derivation.drafts if draft.text or draft.complaint
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
