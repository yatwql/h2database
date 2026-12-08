#!/usr/bin/env python3
"""图的内容保真：逐章数出处，把唯一能推的候选写成 `源：` 行。

`audit/figure_facts.py` 判「有出处的图是否还等于它声称的源码」，而没有一条 `源：` 行时
它只能报「未标注」。这个命令负责补上那一条行：`--report` 逐章数，`--propose` 列出每张
无出处图能推出的候选，`--apply` 只把唯一的那些写进围栏。围栏归属与标记形状都来自
`lib/_mdfigures.py`——门禁读的是同一个函数，所以写进去的行不会被读成别的图。

候选只从三处读（`_mdfigures.candidate_range`）：图注、图注上方那一段、以及图注与围栏之间的
导语。任一处出现两个坐标就报 `多候选`：哪一个是这张图渲染的范围是人的决定，猜一个会让门禁
去信一条没人核过的声明。所在 `###` 小节里别的句子的坐标不在读的范围里——那是别的图的出处，
拿它来写就是给这道门禁递一条假声明；因而有疑问一律往「不写」倒：`无候选` 由人补，不猜。
没有再跑一次仍然写 0：已有的出处行不覆盖。

Usage:
  python manuscript/figure_provenance.py --report [--chapter NAME]
  python manuscript/figure_provenance.py --propose [--chapter NAME]
  python manuscript/figure_provenance.py --apply [--chapter NAME]

Exit codes: 0 报告、候选列表，以及无处可写的 `--apply`；1 章节写不进去；2 用法。
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdfigures

# Why a figure is skipped by `--apply`: the two answers `candidate_range` gives, and the
# one a figure that is already tagged earns. The words are the report's words.
ALREADY_TRACED = "已有出处"


def chapters(name: str | None = None) -> list[str]:
    """The chapters this command reads: the one it was given, or every one of the book.

    A book run sweeps the chapter list (`[chapters] files`), because that list is the set
    the provenance ratchet can name: `[figures] provenance_required` opens one chapter at
    a time, so a `源：` row written anywhere else is a claim no entry started. Front and back
    matter sit in their own files under `front`/`back` and are not entries of that list;
    `cover.md` is one, and is dropped on purpose — a title page built from placeholders has
    no captioned figure, so a row in it would belong to nothing. A file named on the
    command line is taken as it is — there a person has already said which file they mean.
    """
    if name:
        return [_config.manuscript(name)]
    return _config.chapter_files(include_cover=False)


def survey(lines: list[str], name: str) -> list[dict]:
    """Every figure in one chapter, with its declared range or the range it states.

    `candidate` and `reason` are filled only for a figure without a tag: a tagged figure
    is asked nothing, which is why a second `--apply` writes nothing.
    """
    suffixes = tuple(_config.source_suffixes())
    out: list[dict] = []
    for block in _mdfigures.figure_blocks(lines):
        declared = _mdfigures.provenance_row(block["body"])
        candidate, reason = (None, ALREADY_TRACED)
        if declared is None:
            candidate, reason = _mdfigures.candidate_range(
                lines, block["caption"], block["fence"], suffixes
            )
        out.append(
            {
                "chapter": name,
                "figure": block["figure"],
                "line": block["fence"] + 1,
                "declared": declared,
                "candidate": candidate,
                "reason": reason,
            }
        )
    return out


def counts(rows: list[dict]) -> dict[str, int]:
    """`writable` / `多候选` / `无候选` / `已有出处` for a set of figures."""
    tally = {"writable": 0, "traced": 0}
    for row in rows:
        if row["declared"] is not None:
            tally["traced"] += 1
        elif row["candidate"] is not None:
            tally["writable"] += 1
        else:
            tally[row["reason"]] = tally.get(row["reason"], 0) + 1
    return tally


def report(selected: list[str]) -> int:
    """Per chapter: figures total, traced, untraced. A reading, never a verdict."""
    total = traced = 0
    rows: list[str] = []
    for path in selected:
        name = _config.manuscript_rel(path)
        found = survey(_fsutil.read_text(path).split("\n"), name)
        with_tag = sum(1 for row in found if row["declared"] is not None)
        total += len(found)
        traced += with_tag
        rows.append(
            f"{name} · 图 {len(found)} · 有出处 {with_tag} · 无出处 {len(found) - with_tag}"
        )
    print("\n".join(rows))
    print(f"合计 · 图 {total} · 有出处 {traced} · 无出处 {total - traced}")
    return 0


def propose(selected: list[str]) -> int:
    """每张无出处的图一行：唯一的候选，或为什么没有。"""
    tally: dict[str, int] = {"writable": 0, "traced": 0}
    for path in selected:
        name = _config.manuscript_rel(path)
        found = survey(_fsutil.read_text(path).split("\n"), name)
        mine = counts(found)
        for key, value in mine.items():
            tally[key] = tally.get(key, 0) + value
        lines = [
            f"  图 {row['figure']} {_describe(row)}" for row in found if row["declared"] is None
        ]
        if lines:
            print(name)
            print("\n".join(lines))
    print(
        f"候选 {tally['writable']} · 多候选 {tally.get(_mdfigures.CANDIDATE_MANY, 0)} · "
        f"无候选 {tally.get(_mdfigures.CANDIDATE_NONE, 0)}"
    )
    return 0


def _describe(row: dict) -> str:
    """One figure's line in `--propose`: the range it names, or the reason it names none."""
    if row["candidate"] is None:
        return row["reason"]
    return f"候选 {_tag(row['candidate'])}"


def _tag(found: tuple[str, int, int]) -> str:
    """The coordinates of a candidate, without the comment markers around them."""
    return f"{found[0]}:{found[1]}-{found[2]}"


def apply(selected: list[str]) -> int:
    """Write the one candidate each untraced figure states, and count what was skipped.

    One figure is one edit: the row goes in as the first line inside the fence the gate
    reads. Figures are visited bottom-up, so an inserted row never invalidates the line
    numbers of a figure still to be written. Nothing else in the file is touched, and a
    chapter that writes nothing is not rewritten at all.
    """
    written = failed = 0
    skips: list[tuple[str, str, str]] = []
    for path in selected:
        name = _config.manuscript_rel(path)
        lines = _fsutil.read_text(path).split("\n")
        rows = survey(lines, name)
        before = len(lines)
        for row in reversed(rows):
            if row["candidate"] is None:
                skips.append((row["reason"], row["figure"], name))
                continue
            lines.insert(row["line"], _mdfigures.source_tag(*row["candidate"]))
            written += 1
        if len(lines) == before:
            continue
        try:
            _fsutil.write_text(path, "\n".join(lines))
        except (_errors.ToolError, OSError) as exc:
            failed += 1
            print(f"error: {name}: {exc}", file=sys.stderr)
    counts = _mdfigures.skip_counts(skips)
    print(f"写 {written} / 跳过 {len(skips)}" + (f"（{counts}）" if counts else ""))
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    _fsutil.pin_stdout_utf8()
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--report", action="store_true", help="逐章数有出处与无出处的图")
    actions.add_argument("--propose", action="store_true", help="列出每张无出处图能推出的候选")
    actions.add_argument("--apply", action="store_true", help="把唯一的候选写成 `源：` 行")
    parser.add_argument("--chapter", help="只做一个手稿文件（文件名）")
    args = parser.parse_args(argv)

    selected = chapters(args.chapter)
    missing = [path for path in selected if not os.path.isfile(path)]
    if missing or not selected:
        for path in missing:
            print(f"error: 没有这个手稿文件：{os.path.basename(path)}", file=sys.stderr)
        if not selected:
            print("error: 这本书没有列出任何手稿文件", file=sys.stderr)
        return 2

    if args.report:
        return report(selected)
    if args.propose:
        return propose(selected)
    return apply(selected)


if __name__ == "__main__":
    sys.exit(_errors.run(main))
