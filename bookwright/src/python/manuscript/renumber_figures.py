#!/usr/bin/env python3
"""Renumber a chapter's figures to 1…N in reading order, with a verified write.

A chapter's figures were numbered in place by whoever wrote each section, so six
chapters in this book carry two interleaved series (7-1…7-5, 7-65, 7-6, 7-66, 7-8…).
Renumbering by hand went wrong twice — a caption rewritten next to the wrong fence, a
reference left pointing at an old number — so the operation lives here: it plans, it
verifies the plan against the same shapes the content gate reads, and it writes only
what it could verify.

Rewritten: caption numbers, `图 C-N` references outside fences, the prose lead-in of a
fence (a line that *starts* with 「如图 C-N 所示」), and asset file names. Inside the art
itself nothing changes — those numbers are part of the drawing.

Usage:
  python manuscript/renumber_figures.py            # plan only
  python manuscript/renumber_figures.py --json
  python manuscript/renumber_figures.py --write    # apply (refuses an unverified plan)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdutil

CAPTION = _mdutil.FIGURE_CAPTION_RE
REFERENCE = _mdutil.FIGURE_REF_RE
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
    for path in files:
        lines = _fsutil.read_lines(path)
        mask = fence_mask(lines)
        for index, line in enumerate(lines):
            if mask[index]:
                continue
            match = CAPTION.match(line.strip())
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
    counts = {"captions": 0, "references": 0, "lead_ins": 0, "assets": []}
    out: list[str] = []
    for index, line in enumerate(lines):
        match = CAPTION.match(line.strip())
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
                out.append(line)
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

    return REFERENCE.sub(one, line)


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
    for text in rewritten.values():
        lines = text.split("\n")
        mask = fence_mask(lines)
        for index, line in enumerate(lines):
            if mask[index]:
                continue
            match = CAPTION.match(line.strip())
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
        for match in REFERENCE.finditer(text):
            key = split_id(match.group(1))
            if key[0] >= 0 and key not in known:
                problems.append(f"{os.path.basename(path)}：引用了不存在的图 {key[0]}-{key[1]}")
                break
    return problems


def plan(write: bool = False) -> dict:
    files = manuscript_files()
    mapping = reading_order(files)
    totals = {"captions": 0, "references": 0, "lead_ins": 0, "assets": []}
    rewritten: dict[str, str] = {}
    for path in files:
        text, counts = rewrite(_fsutil.read_text(path), mapping)
        rewritten[path] = text
        for key in ("captions", "references", "lead_ins"):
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


def main(argv: list[str] | None = None) -> int:
    _fsutil.pin_stdout_utf8()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--write", action="store_true", help="apply a verified plan")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    report = plan(write=args.write)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"图 {report['figures']} 条：{report['renumbered']} 个图号会改，"
            f"{report['references']} 处引用、{report['lead_ins']} 处围栏引子、"
            f"{len(report['assets'])} 个资产名"
        )
        for problem in report["problems"][:10]:
            print(f"  {problem}")
        if args.write:
            print("已写入" if report["verified"] else "未写入：计划没通过校验")
    return 0 if report["verified"] else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main))
