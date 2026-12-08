#!/usr/bin/env python3
"""图里点名的标识符，在这棵源码树里存在吗。

`audit/figure_facts.py` 判的是「有出处的图是否还等于它声明的那段源码」——前提是图
有一条出处。没有出处的图，它什么也判不了；而这本书里绝大多数图都没有出处，其中有些
画的字段名与方法名在源码树里根本不存在（`acquireFileLock`、`collectDirtyPages`、
`setVisibleCols` 之类），读者无从分辨，门禁也一直绿着。

这个审计只看一件事，所以判据很硬：**图里出现的标识符，必须在源码树里至少作为一次声明
出现过**。它不判「这个成员属于这个类」——那要有出处区间才能判，是 `figure_facts` 的
事；它判的是「这个名字在这棵树上存在吗」，那不需要区间。

判据为什么是高精确的：一个 CamelCase 名字只要在整棵树里没有任何声明，几乎只有两种
来源——写错了，或者根本没读过源码。两种情况读者都该知道。

Usage:
  python audit/figure_members.py [--json] [--chapter NAME]

Exit codes: 0 报告；1 有图点名了树里不存在的标识符；2 用法/读不到源码树。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit import figure_facts
from lib import _config, _errors, _fsutil, _mdfigures

# What counts as a name the drawing points at: a capitalised type, a camelCase member,
# a dotted `Type.member`, or anything in a code span. Words a drawing uses for layout
# (YES, NO, TRUE) and the language's own keywords are not names of anything. The shapes
# themselves live in `_mdfigures`, beside the other lines a figure is made of.
TYPE_RE = re.compile(r"\b[A-Z][A-Za-z0-9_]{2,}\b")
WORD_RE = _mdfigures.WORD_RE


def source_names(roots: list[str]) -> set[str]:
    """Every identifier the source tree spells anywhere: declarations, calls, imports.

    The vocabulary, not the declaration table. A drawing naming `FileChannel` is claiming
    the book's code uses it, and the code does — the question here is whether a name
    exists in this tree at all, not where it is declared.
    """
    names: set[str] = set()
    for root in roots:
        for folder, _dirs, files in os.walk(root):
            for name in files:
                if not name.endswith(".java"):
                    continue
                path = os.path.join(folder, name)
                try:
                    with open(path, encoding="utf-8", errors="replace") as handle:
                        text = handle.read()
                except OSError:
                    continue
                names |= set(WORD_RE.findall(text))
                names |= figure_facts.declarations(text.split("\n"))
    return names


def figure_names(body: list[str]) -> set[str]:
    """The names one drawing asserts are declarations of this codebase.

    The rule is `_mdfigures.asserted_names`, which lives in `lib` because two gates read it:
    this one for the names, and `audit/figure_facts.py` for the types a `源：` row claims.
    Two spellings of "what the drawing says" are two answers waiting to disagree.
    """
    return _mdfigures.asserted_names(body)


def check(roots: list[str], manuscripts: list[str], known: set[str]) -> dict:
    """Per figure: the names it points at that the tree never declares."""
    rows: list[dict] = []
    missing: dict[str, list[str]] = {}
    sketches: dict[str, str] = {}
    figures = 0
    for path in manuscripts:
        name = _config.manuscript_rel(path)
        lines = _fsutil.read_text(path).split("\n")
        for block in _mdfigures.figure_blocks(lines):
            figures += 1
            stated = _mdfigures.conceptual_row(block["body"])
            if stated is not None:
                sketches[block["figure"]] = stated
                continue
            absent = sorted(figure_names(block["body"]) - known)
            if absent:
                missing[block["figure"]] = absent
                rows.append({"chapter": name, "figure": block["figure"], "absent": absent})
    chapters: dict[str, dict[str, int]] = {}
    for row in rows:
        entry = chapters.setdefault(row["chapter"], {"figures": 0, "with_absent": 0, "names": 0})
        entry["figures"] += 1
        entry["with_absent"] += 1
        entry["names"] += len(row["absent"])
    for path in manuscripts:
        name = _config.manuscript_rel(path)
        if name in chapters:
            continue
        total = len(_mdfigures.figure_blocks(_fsutil.read_text(path).split("\n")))
        if total:
            chapters[name] = {"figures": total, "with_absent": 0, "names": 0}
    return {
        "figures": figures,
        "rows": rows,
        "missing": missing,
        "sketches": sketches,
        "chapters": chapters,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--chapter", help="只判一个手稿文件（文件名）")
    args = parser.parse_args(argv)

    # `source_tree` resolves a declared path against the tree root, so the audit gives
    # the same answer from any working directory (raw `path` values are relative)
    roots = [
        _config.source_tree(root["label"]) for root in _config.source_roots() if root.get("path")
    ]
    if not roots:
        print("error: 这本书没有声明源码树", file=sys.stderr)
        return 2
    manuscripts = (
        [_config.manuscript(args.chapter)]
        if args.chapter
        else [path for path in _config.all_manuscript_files() if path.endswith(".md")]
    )
    report = check(roots, manuscripts, source_names(roots))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if report["rows"] else 0
    print(
        f"图 {report['figures']} 张 · 点名了树里不存在标识符的 {len(report['rows'])} 张"
        f" · 声明为示意 {len(report['sketches'])} 张"
    )
    for name in sorted(report["chapters"]):
        entry = report["chapters"][name]
        print(f"  {name:38} 图 {entry['figures']:3} · 有不存在名 {entry['with_absent']:3}")
    for row in report["rows"][:40]:
        print(f"  {row['figure']}：{'、'.join(row['absent'][:6])}")
    if len(report["rows"]) > 40:
        print(f"  …… 其余 {len(report['rows']) - 40} 张见 --json")
    return 1 if report["rows"] else 0


if __name__ == "__main__":
    sys.exit(_errors.run(main))
