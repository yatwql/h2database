#!/usr/bin/env python3
"""A chapter's figures as one series, and every reference that has to follow them.

Numbering figures is not editing one caption: inserting or deleting a figure shifts every
number after it, and the references to those numbers are prose in whichever chapter quotes
them (`ef921d71d2` edited eleven files by hand for one figure). So the pass is one
operation — read the captions in reading order, plan the new numbers, rewrite the captions
and the references, verify the plan against the same shapes the content gate reads, and
write only what it could verify.

Rewritten: caption numbers, `图 C-N` references outside fences, the prose lead-in of a
fence (a line that *starts* with 「如图 C-N 所示」), and asset file names. Inside the art
itself nothing changes — those numbers are part of the drawing.

A caption's series is its file's, never its own (`chapters_by_file`): a caption that
names a chapter its file does not carry joins no series, keeps the number it has, and is
reported instead of rewritten — which chapter it was meant for is a decision.

It lives here rather than only in `manuscript/renumber_figures.py` because two commands
run it: that script, and `manuscript/diagram_assets.py --regenerate`, which must not leave
a dangling `图 N-M` behind after it writes figures. A layer may not import its sibling, so
the pass is in `lib` and both commands are thin.
"""

from __future__ import annotations

import os
import re
import shutil

from lib import _fsutil, _mdutil
from lib._lazy import config as _config

FENCE = _mdutil.FENCE_LINE_RE
IMAGE = re.compile(r"(!\[[^\]]*\]\(assets/diagrams/fig-)([0-9A-Za-z]+-\d+)(\.svg\))")
LEAD_IN = re.compile(r"^\s*如?图\s*[0-9A-Za-z]+-\d+")


def manuscript_files() -> list[str]:
    return [path for path in _config.all_manuscript_files() if path.endswith(".md")]


def chapters_by_file(files: list[str]) -> dict[str, list[int]]:
    """Each file's chapter numbers: which series the captions in it may join.

    The book's own table answers it (`book.toml [chapters]`): `numbering` is the H1
    numbers a file owns, and a file that owns none continues a chapter another file
    opened, which `coverage` names (`ch6-2`/`ch6-3` are chapter six, so one series runs
    across the three). A file that carries neither - front matter, an appendix numbered
    by letter - constrains nothing, and the callers read an empty list as "no series".

    Why it is read here rather than taken from the caption: a caption's own chapter
    number decides nothing. `图 9-40` written inside chapter ten's file is chapter ten's
    figure that was numbered into chapter nine, and reading it as chapter nine's made the
    wrong number look ordered from both sides.
    """
    numbering = _config.chapter_numbering()
    coverage = _config.chapter_coverage()
    out: dict[str, list[int]] = {}
    for path in files:
        name = os.path.basename(path)
        out[path] = list(numbering.get(name) or coverage.get(name) or [])
    return out


def fence_mask(lines: list[str]) -> list[bool]:
    mask = [False] * len(lines)
    inside = False
    for index, line in enumerate(lines):
        if FENCE.match(line):
            mask[index] = True
            inside = not inside
            continue
        mask[index] = inside
    return mask


CAPTION_KINDS = ("chapter", "variant", "appendix")


def caption_kind(figure_id: str) -> str:
    """Which cap a caption belongs to, and therefore which count it lands in.

    `chapter` is a figure in a chapter's 1…N series; `variant` is one inserted after a
    number the series already has (`图 N-Mb`); `appendix` is one of the letter series an
    appendix carries (`图 A-N`). The three are counted apart because the gates want
    different caps: `content_contract` judges the 1…N series, so it reads `chapter`
    alone, while `figures.py` reports the book's whole caption total. A total that
    subtracted the other two without naming them is the difference nobody could
    account for when the two gates began a run with two different numbers.
    """
    chapter, _, number = figure_id.partition("-")
    if not chapter.isdigit():
        return "appendix"
    if not number.isdigit():
        return "variant"
    return "chapter"


def split_id(figure_id: str) -> tuple[int, int]:
    """`7-9` -> (7, 9). An appendix id, or a lettered variant (`6-72b`), is not part of
    the 1…N sequence and is left exactly as it is."""
    chapter, _, number = figure_id.partition("-")
    if caption_kind(figure_id) != "chapter":
        return -1, -1
    return int(chapter), int(number)


def captions_in(text: str) -> list[tuple[int, int]]:
    """The (chapter, number) of every caption outside a fence, in the order they appear.

    An appendix id or a lettered variant is not part of a 1…N series and is left out.
    """
    found: list[tuple[int, int]] = []
    caption_re = _mdutil.figure_shapes()["caption"]
    lines = text.split("\n")
    mask = fence_mask(lines)
    for index, line in enumerate(lines):
        if mask[index]:
            continue
        match = caption_re.match(line.strip())
        if not match:
            continue
        chapter, number = split_id(match.group(1))
        if chapter >= 0:
            found.append((chapter, number))
    return found


def reading_order(files: list[str]) -> dict[tuple[int, int], int]:
    """(chapter, old number) -> new number, in the order the captions appear.

    The series a caption joins is the one its file belongs to (`chapters_by_file`), not
    the one its own number names. A caption naming a chapter its file does not carry
    joins no series at all: which chapter it was meant for is a decision, not a mapping,
    so it keeps the number it has and `verify()` reports it instead.
    """
    order: dict[int, list[int]] = {}
    allowed = chapters_by_file(files)
    for path in files:
        chapters = allowed.get(path) or []
        for chapter, number in captions_in(_fsutil.read_text(path)):
            if chapters and chapter not in chapters:
                continue
            order.setdefault(chapter, []).append(number)
    mapping: dict[tuple[int, int], int] = {}
    for chapter, numbers in order.items():
        for new, old in enumerate(numbers, start=1):
            mapping[(chapter, old)] = new
    return mapping


def rewrite(text: str, mapping: dict) -> tuple[str, dict]:
    """Rewrite one file's text; returns (text, counts)."""
    lines = text.split("\n")
    mask = fence_mask(lines)
    counts = {"captions": 0, "references": 0, "lead_ins": 0, "marks": 0, "assets": []}
    out: list[str] = []
    caption_re = _mdutil.figure_shapes()["caption"]
    for index, line in enumerate(lines):
        match = caption_re.match(line.strip())
        if match and not mask[index]:
            chapter, old = split_id(match.group(1))
            if chapter >= 0:
                # absent from the plan = a caption whose chapter is not its file's:
                # it keeps its number, and `verify()` is what reports it
                new = mapping.get((chapter, old), old)
                if new != old:
                    counts["captions"] += 1
                line = line.replace(f"图 {match.group(1)}:", f"图 {chapter}-{new}:", 1)
            out.append(line)
            continue
        if mask[index]:
            if LEAD_IN.match(line):
                out.append(_references(line, mapping, counts, "lead_ins"))
            else:
                out.append(_marker(line, mapping, counts))
            continue
        line = _references(line, mapping, counts, "references")
        line = IMAGE.sub(lambda m: _image(m, mapping, counts), line)
        out.append(line)
    return "\n".join(out), counts


def _references(line: str, mapping: dict, counts: dict, key: str) -> str:
    def one(match: re.Match) -> str:
        chapter, old = split_id(match.group(1))
        if chapter < 0:
            return match.group(0)
        new = mapping.get((chapter, old), old)
        if new != old:
            counts[key] += 1
        return f"图 {chapter}-{new}"

    return _mdutil.figure_shapes()["reference"].sub(one, line)


def _marker(line: str, mapping: dict, counts: dict) -> str:
    """Keep a fence id in step with the figure number it names.

    A captioned fence's id is its figure number, written inside the fence
    (`_mdutil.fence_mark`). Renumbering a caption therefore has to renumber the fence's
    own row too, or the id it is moved by goes stale the first time a figure is inserted.
    An uncaptioned fence's content slug carries no number and is left alone.
    """
    found = _mdutil.fence_mark_of(line)
    if found is None:
        return line
    chapter, ident = found
    number, old = split_id(ident)
    if number < 0:
        return line
    new = mapping.get((number, old), old)
    if new == old:
        return line
    counts["marks"] += 1
    return _mdutil.fence_mark(chapter, f"{number}-{new}")


def _image(match: re.Match, mapping: dict, counts: dict) -> str:
    chapter, old = split_id(match.group(2))
    if chapter < 0:
        return match.group(0)
    new = mapping.get((chapter, old), old)
    if new != old:
        counts["assets"].append((f"fig-{chapter}-{old}.svg", f"fig-{chapter}-{new}.svg"))
    return f"{match.group(1)}{chapter}-{new}{match.group(3)}"


def verify(rewritten: dict[str, str]) -> list[str]:
    """Check the plan: every chapter reads 1…N, every caption is numbered into its own
    file's chapter, and every reference resolves."""
    problems: list[str] = []
    seen: dict[int, list[int]] = {}
    misnumbered: set[tuple[int, int]] = set()
    allowed = chapters_by_file(list(rewritten))
    for path, text in rewritten.items():
        chapters = allowed.get(path) or []
        for chapter, number in captions_in(text):
            if chapters and chapter not in chapters:
                misnumbered.add((chapter, number))
                problems.append(
                    f"{os.path.basename(path)}：图注 {chapter}-{number} 的章号不属于本文件"
                    f"（第 {'/'.join(str(item) for item in chapters)} 章）"
                )
                continue
            seen.setdefault(chapter, []).append(number)
    for chapter, numbers in sorted(seen.items()):
        if numbers != list(range(1, len(numbers) + 1)):
            problems.append(f"第 {chapter} 章：图号仍不是 1…{len(numbers)}（{numbers[:6]}…）")
    known = {(chapter, number) for chapter, numbers in seen.items() for number in numbers}
    # a caption that is only numbered into the wrong chapter is reported above; the
    # reference to it is not a second, different defect
    known |= misnumbered
    reference_re = _mdutil.figure_shapes()["reference"]
    for path, text in rewritten.items():
        for match in reference_re.finditer(text):
            key = split_id(match.group(1))
            if key[0] >= 0 and key not in known:
                problems.append(f"{os.path.basename(path)}：引用了不存在的图 {key[0]}-{key[1]}")
                break
    return problems


def renumber(write: bool = False) -> dict:
    """Renumber every chapter's figures, and rewrite the references that follow them.

    Only files whose text actually changes are written, and only when the plan verified:
    a run over a book whose numbering is already 1…N (this one is) then touches nothing,
    which is what makes the pass safe to run after every `--regenerate`. A reference to a
    figure that no longer exists cannot be repaired by a machine — which figure was meant
    is a decision, not a mapping — so the plan is reported and nothing is written.
    """
    files = manuscript_files()
    mapping = reading_order(files)
    totals = {"captions": 0, "references": 0, "lead_ins": 0, "marks": 0, "assets": []}
    texts: dict[str, str] = {}
    rewritten: dict[str, str] = {}
    for path in files:
        texts[path] = _fsutil.read_text(path)
        text, counts = rewrite(texts[path], mapping)
        rewritten[path] = text
        for key in ("captions", "references", "lead_ins", "marks"):
            totals[key] += counts[key]
        totals["assets"] += counts["assets"]
    problems = verify(rewritten)
    report = {
        "files": len(files),
        "figures": len(mapping),
        "renumbered": sum(1 for key, new in mapping.items() if key[1] != new),
        **totals,
        "problems": problems,
        "verified": not problems,
    }
    if write and not problems:
        for path, text in rewritten.items():
            if text != texts[path]:
                _fsutil.write_text(path, text)
        assets = os.path.join(_config.MANUSCRIPT_DIR, "assets", "diagrams")
        for old, new in totals["assets"]:
            source, target = os.path.join(assets, old), os.path.join(assets, new)
            if not (os.path.exists(source) and not os.path.exists(target)):
                continue
            try:
                shutil.move(source, target)
            except OSError as exc:
                report["problems"].append(f"资产改名失败 {old} → {new}：{exc}")
    return report


def summary(report: dict, write: bool) -> str:
    """The reading of a pass: what it would change, what it could not fix, whether it wrote.

    One spelling of the words, because two commands print it (`manuscript/renumber_figures.py`
    and the `--regenerate` that runs this pass); a reader comparing their output is not
    comparing two vocabularies.
    """
    lines = [
        f"图 {report['figures']} 条：{report['renumbered']} 个图号会改，"
        f"{report['references']} 处引用、{report['lead_ins']} 处围栏引子、"
        f"{report['marks']} 个围栏 id、{len(report['assets'])} 个资产名"
    ]
    lines += [f"  {problem}" for problem in report["problems"][:10]]
    if write:
        lines.append("已写入" if report["verified"] else "未写入：计划没通过校验")
    return "\n".join(lines)
