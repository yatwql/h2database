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

`docs/plan/figure-provenance/README.md` 那类台账把每张图的图注行与围栏行抄了一份（文末 json 围栏，
外加表里的 `（L####）`）：手稿上面一改，抄的那份就静默地过期。`--check` 按手稿实测比一遍，报
`图 N-M: caption 记 L#### 实测 L####`；`--write` 用同一次测量重写两半（json 与表），写前再核
一次，两半不可能各说各话。

Usage:
  python manuscript/figure_provenance.py --report [--chapter NAME]
  python manuscript/figure_provenance.py --propose [--chapter NAME]
  python manuscript/figure_provenance.py --apply [--chapter NAME]
  python manuscript/figure_provenance.py --check [--chapter NAME] [--ledger PATH]
  python manuscript/figure_provenance.py --write [--chapter NAME] [--ledger PATH]

Exit codes: 0 报告、候选列表，以及无处可写的 `--apply`；1 章节写不进去、台账行号与手稿不一致；2 用法。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdfigures

# Why a figure is skipped by `--apply`: the two answers `candidate_range` gives, and the
# one a figure that is already tagged earns. The words are the report's words.
ALREADY_TRACED = "已有出处"

# The ledger a campaign keeps: a document under the docs tree that records, per figure, the
# line its caption and its fence had. That copy is what a `--check` protects — the
# manuscript above it moves, and a number nobody re-measured reads like a measurement.
LEDGER = os.path.join("plan", "figure-provenance", "README.md")

# The two lines an entry records, and the word each is reported under.
POSITIONS = {"caption_line": "caption", "fence_line": "fence"}

JSON_FENCE = "```json"
FENCE_CLOSE = "```"
# A table row's first cell carries the figure and the line it was measured at.
TABLE_CELL_RE = re.compile(r"^\|\s*(?P<figure>[^（|]+?)（L(?P<line>\d+)）")
# A section whose heading is a manuscript name: the chapter its table rows belong to.
CHAPTER_HEADING_RE = re.compile(r"^###\s+(?P<chapter>\S+\.md)\s*$")
# The two halves of one json entry line: which figure it is about, and its numbers.
ENTRY_CHAPTER_RE = re.compile(r'"chapter":\s*"(?P<chapter>[^"]*)"')
ENTRY_FIGURE_RE = re.compile(r'"figure":\s*"(?P<figure>[^"]*)"')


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


def ledger_path(given: str | None = None) -> str:
    """The document `--check`/`--write` read: the campaign ledger, or the one named."""
    return os.path.abspath(given) if given else os.path.join(_config.DOCS_DIR, LEDGER)


def measured(selected: list[str]) -> dict[tuple[str, str], dict[str, int]]:
    """`(chapter, figure)` -> the caption and fence line the manuscript has now.

    One measurement serves both halves of the ledger and the verdict: `figure_blocks` is
    the pairing `audit/figure_facts.py` reads and `--apply` writes into, so a line number
    that agrees here agrees with the fence a gate will look at.
    """
    out: dict[tuple[str, str], dict[str, int]] = {}
    for path in selected:
        chapter = os.path.basename(path)
        for block in _mdfigures.figure_blocks(_fsutil.read_text(path).split("\n")):
            out[(chapter, block["figure"])] = {
                "caption_line": block["caption"] + 1,
                "fence_line": block["fence"] + 1,
            }
    return out


def records(text: str) -> list[dict]:
    """Every line the ledger records for a figure: the json entries and the table cells.

    The json fence at the end is the machine-readable copy and carries both numbers; a
    table carries the caption line only (`图 N-M（L####）`). Both are copies of the same
    measurement, so both are read: a `--write` that touched one half would leave the
    document telling two stories about one figure.
    """
    lines = text.split("\n")
    out = [
        {
            "half": "表",
            "chapter": chapter,
            "figure": figure,
            "field": "caption_line",
            "recorded": line,
        }
        for chapter, figure, line in _table_cells(lines)
    ]
    for row in _entries(lines):
        for field in POSITIONS:
            out.append(
                {
                    "half": "json",
                    "chapter": row.get("chapter"),
                    "figure": row.get("figure"),
                    "field": field,
                    "recorded": row.get(field),
                }
            )
    return out


def drift(
    rows: list[dict], found: dict[tuple[str, str], dict[str, int]], scope: set[str]
) -> list[dict]:
    """Every recorded line the manuscript no longer has, in the ledger's order.

    `actual` is what the manuscript says now. A figure the manuscript no longer carries
    gets `None`: its recorded line addresses nothing, which is the same defect one step
    worse, and `--write` cannot invent a number for it.

    `scope` is the chapters this run measured, so `--chapter` narrows the ledger with it
    instead of calling every other chapter's rows stale.
    """
    out: list[dict] = []
    for row in rows:
        if row["chapter"] not in scope:
            continue
        here = found.get((row["chapter"], row["figure"]))
        actual = None if here is None else here[row["field"]]
        if actual != row["recorded"]:
            out.append({**row, "actual": actual})
    return out


def _problem_lines(problems: list[dict]) -> list[str]:
    """One line per figure and field: the same number sits in both halves."""
    seen: set[tuple[str, str, str]] = set()
    out: list[str] = []
    for row in problems:
        gone = row["actual"] is None
        key = (str(row["chapter"]), str(row["figure"]), "" if gone else row["field"])
        if key in seen:
            continue
        seen.add(key)
        out.append(_drift_line(row))
    return out


def _drift_line(row: dict) -> str:
    """One stale line as the report's line: `图 7-2: caption 记 L308 实测 L305`."""
    if row["actual"] is None:
        return f"图 {row['figure']}: 手稿里没有这张图（{row['chapter']}）"
    word = POSITIONS[row["field"]]
    return f"图 {row['figure']}: {word} 记 L{row['recorded']} 实测 L{row['actual']}"


def check(selected: list[str], path: str) -> int:
    """Do the ledger's recorded lines still land on the manuscript? 1 when they do not."""
    scope = _scope(selected)
    rows = [row for row in records(_fsutil.read_text(path)) if row["chapter"] in scope]
    problems = drift(rows, measured(selected), scope)
    lines = _problem_lines(problems)
    for line in lines:
        print(line)
    figures = len({(row["chapter"], row["figure"]) for row in rows})
    if lines:
        print(f"台账 {figures} 张 · 行号不对 {len(lines)} 处（按手稿重写：--write）")
        return 1
    print(f"✅ 台账 {figures} 张图的行号与手稿一致")
    return 0


def write(selected: list[str], path: str) -> int:
    """Rewrite both halves from one measurement, and only once both agree.

    The json entries and the `（L####）` cells are two copies of one measurement, so they
    are written in one pass from one map: rewriting the caption in a table and the fence
    line in the json separately is how the two halves came to disagree. Nothing is written
    until the rewritten text passes the same comparison `--check` makes, so a line this
    command cannot reach stops it instead of leaving half a ledger behind.
    """
    text = _fsutil.read_text(path)
    found = measured(selected)
    scope = _scope(selected)
    lines = text.split("\n")
    first, last = _json_fence(lines)
    chapter = ""
    changed = json_half = table = 0
    for index, line in enumerate(lines):
        heading = CHAPTER_HEADING_RE.match(line)
        if heading:
            chapter = heading.group("chapter")
            continue
        if first <= index < last:
            new, wrote = _rewrite_entry(line, found, scope)
            json_half += wrote
        else:
            new, wrote = _rewrite_cell(line, chapter, found, scope)
            table += wrote
        if new != line:
            lines[index] = new
            changed += 1
    rewritten = "\n".join(lines)
    left = drift(records(rewritten), found, scope)
    if left:
        for line in _problem_lines(left):
            print(line)
        print(f"error: {len(left)} 处写不进去，台账未改动", file=sys.stderr)
        return 1
    if rewritten != text:
        _fsutil.write_text(path, rewritten)
    print(f"改 {changed} 行（json {json_half} · 表 {table}）")
    return 0


def _scope(selected: list[str]) -> set[str]:
    """The chapters this run measured, as the ledger names them."""
    return {os.path.basename(path) for path in selected}


def _json_fence(lines: list[str]) -> tuple[int, int]:
    """Where the ledger's json copy sits: `(first body line, one past the last)`.

    The last fence the document has, because that is the copy at its end; a ledger with
    no such fence is a document this command cannot compare anything against.
    """
    starts = [index for index, line in enumerate(lines) if line.strip() == JSON_FENCE]
    if not starts:
        raise _errors.ToolError(f"台账里没有 {JSON_FENCE} 围栏，无从比对行号")
    for end in range(starts[-1] + 1, len(lines)):
        if lines[end].strip() == FENCE_CLOSE:
            return starts[-1] + 1, end
    raise _errors.ToolError(f"台账的 {JSON_FENCE} 围栏没有闭合")


def _entries(lines: list[str]) -> list[dict]:
    """The json copy's `entries`: one record per figure."""
    first, last = _json_fence(lines)
    try:
        data = json.loads("\n".join(lines[first:last]))
    except json.JSONDecodeError as exc:
        raise _errors.ToolError(f"台账的 json 围栏解析不了：{exc}") from exc
    return [row for row in data.get("entries") or [] if isinstance(row, dict)]


def _table_cells(lines: list[str]) -> list[tuple[str, str, int]]:
    """`(chapter, figure, line)` for every `（L####）` cell, in document order.

    The chapter is the `### <name>.md` heading the row sits under: a figure number alone is
    only an answer inside its chapter.
    """
    out: list[tuple[str, str, int]] = []
    chapter = ""
    for line in lines:
        heading = CHAPTER_HEADING_RE.match(line)
        if heading:
            chapter = heading.group("chapter")
            continue
        found = TABLE_CELL_RE.match(line)
        if found and chapter:
            out.append((chapter, found.group("figure").strip(), int(found.group("line"))))
    return out


def _rewrite_entry(
    line: str, found: dict[tuple[str, str], dict[str, int]], scope: set[str]
) -> tuple[str, int]:
    """One json entry line with both numbers as measured; `(line, wrote a number)`."""
    chapter = ENTRY_CHAPTER_RE.search(line)
    figure = ENTRY_FIGURE_RE.search(line)
    if chapter is None or figure is None or chapter.group("chapter") not in scope:
        return line, 0
    here = found.get((chapter.group("chapter"), figure.group("figure")))
    if here is None:
        return line, 0
    out = line
    for field in POSITIONS:
        out = re.sub(rf'"{field}":\s*\d+', f'"{field}": {here[field]}', out)
    return out, int(out != line)


def _rewrite_cell(
    line: str, chapter: str, found: dict[tuple[str, str], dict[str, int]], scope: set[str]
) -> tuple[str, int]:
    """One table row's `（L####）` cell as measured; `(line, wrote a number)`."""
    if chapter not in scope:
        return line, 0
    cell = TABLE_CELL_RE.match(line)
    if cell is None:
        return line, 0
    here = found.get((chapter, cell.group("figure").strip()))
    if here is None:
        return line, 0
    out = f"{line[: cell.start('line')]}{here['caption_line']}{line[cell.end('line') :]}"
    return out, int(out != line)


def main(argv: list[str] | None = None) -> int:
    _fsutil.pin_stdout_utf8()
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--report", action="store_true", help="逐章数有出处与无出处的图")
    actions.add_argument("--propose", action="store_true", help="列出每张无出处图能推出的候选")
    actions.add_argument("--apply", action="store_true", help="把唯一的候选写成 `源：` 行")
    actions.add_argument(
        "--check", action="store_true", help="台账记的图注/围栏行号与手稿实测是否一致"
    )
    actions.add_argument(
        "--write", action="store_true", help="按手稿实测重写台账的行号（json 与表同一趟）"
    )
    parser.add_argument("--chapter", help="只做一个手稿文件（文件名）")
    parser.add_argument("--ledger", metavar="PATH", help=f"台账文档，默认 docs/{LEDGER}")
    args = parser.parse_args(argv)

    selected = chapters(args.chapter)
    missing = [path for path in selected if not os.path.isfile(path)]
    if missing or not selected:
        for path in missing:
            print(f"error: 没有这个手稿文件：{os.path.basename(path)}", file=sys.stderr)
        if not selected:
            print("error: 这本书没有列出任何手稿文件", file=sys.stderr)
        return 2

    if args.check:
        return check(selected, ledger_path(args.ledger))
    if args.write:
        return write(selected, ledger_path(args.ledger))
    if args.report:
        return report(selected)
    if args.propose:
        return propose(selected)
    return apply(selected)


if __name__ == "__main__":
    sys.exit(_errors.run(main))
