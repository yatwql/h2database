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

默认读数只认三种形状（调用、`Type.member`、长反引号），判的是「这个名字在这棵树上
存在吗」；`--wide` 换一条更宽的判据：围栏里任一带内大写的词（反引号与否、是不是调用
都算），再加上「前缀读数」——围栏里任何一个树不拼写、紧贴着框墙、却是树里某个标识符
开头的词（`FOOTER` 这种完整标签后面是空格或标点，因此不进这一类）。
盒子比名字窄、把标识符切掉半截的图只有这条判据看得见，所以它单独成一类：被切断的
名字记 `truncated`（树里有个标识符以它开头），其余记 `absent`。

这条判据的能见度有上限，写在这里免得以为它判全了：截断的词必须**至少五个字符**、
**是树里某个标识符的开头**。`Colle`（切自 `Collection`）看得见；`ACID` 这种全大写词
不进带内大写那一半，只有真当前缀时才进前缀那一半；而一个树里根本没有的常量被切掉
尾巴（`BRUTE_FORCE` → `BRUTE`）两半都看不见——树没拼过那个名字，就无从证明它被切过。

`--wide --gate` 是内容门禁：每文件的两个计数按 `baselines/figure-wide.json` 棘轮，
只许降；`--wide --update-baseline` 把实测值写回。

Usage:
  python audit/figure_members.py [--json] [--chapter NAME]
  python audit/figure_members.py --wide [--gate|--update-baseline]

Exit codes: 0 报告（或门禁判绿），以及没有可读源码树时的不判；1 有图点名了树里不存在的
标识符，或宽判据比基线涨了；2 用法错误，或要记基线时源码树一个名字也没读出来。
"""

from __future__ import annotations

import argparse
import bisect
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _fsutil, _mdfigures, figurenames

# What counts as a name the drawing points at: a capitalised type, a camelCase member,
# a dotted `Type.member`, or anything in a code span. Words a drawing uses for layout
# (YES, NO, TRUE) and the language's own keywords are not names of anything. The shapes
# themselves live in `_mdfigures`, beside the other lines a figure is made of.
TYPE_RE = re.compile(r"\b[A-Z][A-Za-z0-9_]{2,}\b")
WORD_RE = _mdfigures.WORD_RE


def source_names(roots: list[str]) -> set[str]:
    """Every identifier the source tree spells anywhere: declarations, calls, imports.

    The vocabulary is `lib/figurenames.source_names`, so the audit and the writer
    (`manuscript/diagram_assets.py --regenerate`) ask one tree what it spells.
    """
    return figurenames.source_names(roots)


def figure_names(body: list[str]) -> set[str]:
    """The names one drawing asserts are declarations of this codebase.

    The rule is `_mdfigures.asserted_names`, which lives in `lib` because two gates read it:
    this one for the names, and `audit/figure_facts.py` for the types a `源：` row claims.
    Two spellings of "what the drawing says" are two answers waiting to disagree.
    """
    return _mdfigures.asserted_names(body)


def check(manuscripts: list[str], known: set[str]) -> dict:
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


# A box drawn one column too narrow cuts an identifier in half instead of misspelling it,
# and a half name is none of the three shapes `asserted_names` reads: it is not a call, not
# a dotted member, and rarely backticked. So the box-width reading is a separate criterion
# (`lib/_mdfigures.wide_names`) with its own ratchet, and its two kinds stay separable: a
# name the tree never spells is `absent`; a name some identifier in the tree merely *starts
# with* is `truncated` — the drawing stopped before the name did. `audit/figure_facts.py`
# judges whether a drawing is faithful; this one only asks which names are not the tree's.
WIDE_BASELINE = "figure-wide"
WIDE = "wide"
TRUNCATED = "truncated"
WIDE_KINDS = (WIDE, TRUNCATED)
# A prefix shorter than this is not evidence of a cut: three or four letters begin dozens
# of identifiers, and every abbreviation would be reported as a truncation.
TRUNCATED_MIN_CHARS = 5


def truncated_into(name: str, ordered: list[str]) -> str | None:
    """The identifier in the tree that ``name`` is the head of, or None.

    `ValueInt` is a `ValueInteger` the box stopped short of; `ColverResolver` is not a head
    of anything, so it stays an ordinary absent name. The vocabulary is sorted, so every
    string that starts with ``name`` sits at one offset — one lookup, not a scan.
    """
    if len(name) < TRUNCATED_MIN_CHARS:
        return None
    index = bisect.bisect_left(ordered, name)
    if index < len(ordered) and ordered[index].startswith(name):
        return ordered[index]
    return None


# A cut name runs into the wall it was drawn against: the box edge is what stopped it. A
# complete label that merely shares its first letters with a longer identifier (`FOOTER`
# beside `FOOTER_LENGTH`, `Fletcher-32` beside `getFletcher32`) has a space or punctuation
# after it and was never cut.
WALLS = frozenset("│┃║|┌┐└┘├┤┬┴┼╔╗╚╝╠╣╦╩╬")


def ends_at_wall(row: str, end: int) -> bool:
    """Whether the next non-space character after a word is a box wall."""
    rest = row[end:]
    index = 0
    while index < len(rest) and rest[index] == " ":
        index += 1
    return index < len(rest) and rest[index] in WALLS


def prefix_cuts(body: list[str], ordered: list[str], known: set[str]) -> set[str]:
    """Words in the drawing that run into a box wall and head an identifier the tree spells.

    The `带内大写` shape needs an inner capital, and a box drawn one column too narrow
    cuts an identifier wherever it happens to end: `Colle` (from `Collection`) and
    `Isolat` (from `Isolation`) carry none, so the humped shape cannot see them and this
    reading is what does. Two conditions keep it precise: the word must end at the wall
    (a complete label ends in a space or punctuation) and the tree must spell a name it
    starts — a cut is only provable against a name the tree has.

    The recall limit is stated in the module docstring: fewer than
    `TRUNCATED_MIN_CHARS` characters, an all-caps word cut from a name the tree does not
    spell, and a fragment cut one column short of the wall are outside it.
    """
    found: set[str] = set()
    for row in body:
        if _mdfigures.statement_row(row):
            continue
        for match in _mdfigures.WORD_RE.finditer(row):
            word = match.group(0)
            if (
                len(word) >= TRUNCATED_MIN_CHARS
                and word not in _mdfigures.NOT_A_NAME
                and word not in known
                and ends_at_wall(row, match.end())
                and truncated_into(word, ordered) is not None
            ):
                found.add(word)
    return found


def wide_check(manuscripts: list[str], known: set[str]) -> dict:
    """Per figure and per chapter: the names a drawing holds that the tree never spells.

    Two readings make up the shapes (`_mdfigures.wide_names` and `prefix_cuts`), and the
    two kinds split the result by whether the tree has an identifier the word is the head
    of. Same shape as `check` — the same figures, the same `示意：` exemption — because the
    two readings answer the same question with a wider shape, and a book whose counts are
    compared year over year should not also have to compare two report layouts.
    """
    ordered = sorted(known)
    figures = 0
    sketches: dict[str, str] = {}
    rows: list[dict] = []
    files: dict[str, dict[str, int]] = {}
    for path in manuscripts:
        name = _config.manuscript_rel(path)
        blocks = _mdfigures.figure_blocks(_fsutil.read_text(path).split("\n"))
        figures += len(blocks)
        counts = {WIDE: 0, TRUNCATED: 0}
        for block in blocks:
            stated = _mdfigures.conceptual_row(block["body"])
            if stated is not None:
                sketches[block["figure"]] = stated
                continue
            absent: list[str] = []
            truncated: dict[str, str] = {}
            words = _mdfigures.wide_names(block["body"]) | prefix_cuts(
                block["body"], ordered, known
            )
            for word in sorted(words - known):
                longer = truncated_into(word, ordered)
                if longer is None:
                    absent.append(word)
                else:
                    truncated[word] = longer
            if not absent and not truncated:
                continue
            counts[WIDE] += len(absent) + len(truncated)
            counts[TRUNCATED] += len(truncated)
            rows.append(
                {
                    "chapter": name,
                    "figure": block["figure"],
                    "absent": absent,
                    "truncated": truncated,
                }
            )
        if blocks:
            files[name] = counts
    return {
        "figures": figures,
        "rows": rows,
        "sketches": sketches,
        "files": files,
    }


def accepted_wide() -> dict[str, dict[str, int]]:
    """The box-width readings this book has accepted, per manuscript file."""
    files = _baseline.load_raw(WIDE_BASELINE).get("files") or {}
    return {
        str(name): {kind: int(counts.get(kind, 0)) for kind in WIDE_KINDS}
        for name, counts in files.items()
        if isinstance(counts, dict)
    }


def wide_rises(counts: dict[str, dict[str, int]], accepted: dict[str, dict[str, int]]) -> list[str]:
    """Files whose readings exceed what was accepted: a rise fails, a fall passes.

    Two counters rather than one, because they mean different things: `wide` says a name in
    a box is not the tree's, `truncated` says the box was drawn too narrow to hold it. A
    chapter may shed them at different speeds, and collapsing the two would let a dropped
    truncation pay for a name somebody invented.
    """
    rises: list[str] = []
    for name in sorted(counts):
        for kind in WIDE_KINDS:
            found = counts[name].get(kind, 0)
            was = accepted.get(name, {}).get(kind, 0)
            if found > was:
                rises.append(f"{name}：{kind} {found} > 已接受 {was}")
    return rises


def save_wide(counts: dict[str, dict[str, int]], known: set[str]) -> str | None:
    """Record today's readings as the accepted state: a reviewed, diffable change.

    Refused when the tree spelled no name at all. Every reading is then the same reading —
    an empty vocabulary makes every name a drawing uses absent — so the counts say nothing
    about the book and everything about the tree that could not be read. A zero baseline
    would ratchet that in: the next run against a readable tree would look like a fall, and
    the run against an unreadable one like a pass.
    """
    if not known:
        return None
    return _baseline.save_at(
        _baseline.path_for(WIDE_BASELINE),
        {"files": counts},
        note=(
            "Accepted box-width readings per manuscript file: humped names a drawing uses "
            "that the source tree never spells (`wide`), and how many of those are the head "
            "of an identifier the box cut short (`truncated`). Both may fall, never rise."
        ),
        gate="figure_wide",
        kind="counts",
        keyed_by="manuscript-path",
    )


def _print_wide(report: dict) -> None:
    """The human report: per chapter, then the figures themselves."""
    cut = sum(len(row["truncated"]) for row in report["rows"])
    total = sum(count[WIDE] for count in report["files"].values())
    print(
        f"宽判据：图 {report['figures']} 张 · 树里没有的名字 {total} 个"
        f"（其中被盒宽切断的 {cut} 个）· 声明为示意 {len(report['sketches'])} 张"
    )
    for name in sorted(report["files"]):
        entry = report["files"][name]
        print(f"  {name:38} 宽 {entry[WIDE]:3} · 其中疑似切断 {entry[TRUNCATED]:3}")
    for row in report["rows"][:40]:
        names = [f"{word}（→{longer}）" for word, longer in row["truncated"].items()]
        names += row["absent"]
        print(f"  {row['figure']}：{'、'.join(names[:6])}")
    if len(report["rows"]) > 40:
        print(f"  …… 其余 {len(report['rows']) - 40} 张见 --json")


def _main_wide(args, manuscripts: list[str], known: set[str]) -> int:
    """`--wide`: report, record, or gate the box-width readings."""
    report = wide_check(manuscripts, known)
    if args.update_baseline:
        path = save_wide(report["files"], known)
        if path is None:
            print("error: 源码树没有读出任何名字，全零读数不能当成已接受状态记下", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps({**report, "baseline": path}, ensure_ascii=False, indent=2))
        else:
            print(f"已记录：{path}")
        return 0
    accepted = accepted_wide()
    rises = wide_rises(report["files"], accepted)
    if args.json:
        print(json.dumps({**report, "rises": rises}, ensure_ascii=False, indent=2))
    else:
        _print_wide(report)
        for rise in rises:
            print(f"  涨了：{rise}")
        if rises and not accepted:
            print("  （还没有基线：用 --wide --update-baseline 记录今天的读数）")
    return 1 if (rises or (report["rows"] and not args.gate)) else 0


def _usage_error(args) -> str | None:
    """Why this invocation is a usage error, or None.

    `--gate` and `--update-baseline` both name a half of the wide reading — one judges
    against the accepted counts, the other rewrites them — so each needs `--wide` beside
    it, and giving both at once asks the same run to judge a state it is replacing.
    """
    if (args.gate or args.update_baseline) and not args.wide:
        return "--gate 与 --update-baseline 都读写宽判据的基线，需同时给 --wide"
    if args.gate and args.update_baseline:
        return "--gate 判的是已接受的读数，--update-baseline 要改写它，两者不能同时给"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--chapter", help="只判一个手稿文件（文件名）")
    parser.add_argument(
        "--wide", action="store_true", help="按宽判据读数：驼峰词，含被盒宽切断的名字"
    )
    parser.add_argument("--gate", action="store_true", help="按基线的棘轮判红（只许降）")
    parser.add_argument("--update-baseline", action="store_true", help="把实测值写回基线")
    args = parser.parse_args(argv)
    problem = _usage_error(args)
    if problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2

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
    known = source_names(roots)
    if args.wide:
        if not known and not args.update_baseline:
            # An empty vocabulary makes every name a box holds absent: the reading would be
            # about a tree this run could not read, not about the drawing. Same contract as
            # `figurenames.SourceTree.of_book`, which reports "no tree" rather than accusing.
            print("宽判据不判：没有可读的源码树（一个名字也没读出来）", file=sys.stderr)
            return 0
        return _main_wide(args, manuscripts, known)
    report = check(manuscripts, known)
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
