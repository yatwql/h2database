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


def split_id(figure_id: str) -> tuple[int, int]:
    """`7-9` -> (7, 9). An appendix id, or a lettered variant (`6-72b`), is not part of
    the 1…N sequence and is left exactly as it is."""
    chapter, _, number = figure_id.partition("-")
    if not chapter.isdigit() or not number.isdigit():
        return -1, -1
    return int(chapter), int(number)


def reading_order(files: list[str]) -> dict[tuple[int, int], int]:
    """(chapter, old number) -> new number, in the order the captions appear."""
    order: dict[int, list[int]] = {}
    caption_re = _mdutil.figure_shapes()["caption"]
    for path in files:
        lines = _fsutil.read_lines(path)
        mask = fence_mask(lines)
        for index, line in enumerate(lines):
            if mask[index]:
                continue
            match = caption_re.match(line.strip())
            if not match:
                continue
            chapter, number = split_id(match.group(1))
            if chapter < 0:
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
                new = mapping[(chapter, old)]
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
    """Check the plan: every chapter reads 1…N and every reference resolves."""
    problems: list[str] = []
    seen: dict[int, list[int]] = {}
    caption_re = _mdutil.figure_shapes()["caption"]
    reference_re = _mdutil.figure_shapes()["reference"]
    for text in rewritten.values():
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
                seen.setdefault(chapter, []).append(number)
    for chapter, numbers in sorted(seen.items()):
        if numbers != list(range(1, len(numbers) + 1)):
            problems.append(f"第 {chapter} 章：图号仍不是 1…{len(numbers)}（{numbers[:6]}…）")
    known = {(chapter, number) for chapter, numbers in seen.items() for number in numbers}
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
