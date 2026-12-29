#!/usr/bin/env python3
"""§3.4 and §3.5 of a chapter body: what the packages raise, and what must hold.

Split out of `ingest/chapters.py` for the same reason `api_sections` is: these
sections are pure table assembly over the package inventory and reach the
renderer only through the two callables it passes in.

Both blocks read `failures` / `invariants` from the inventory, which a language
adapter may leave empty. An empty list is not an error: the block then says the
extraction recorded nothing, and the chapter still renders.

What the lead-in of each block owes the reader is the same four things: how many rows
there are, which of them the cap kept and by what rule, what a cut cell loses, and — for
the invariant block — the words the comment scan matched. Each of those is a claim a
table can silently break.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from api_sections import counted_packages
from lib import _mdutil, _path_counts

UNKNOWN_CELL = _mdutil.UNKNOWN_CELL
# Sinks that are pure plumbing: a path through them says nothing about flow.
TRIVIAL_SINKS = {
    "Utils",
    "DataUtils",
    "StringUtils",
    "MathUtils",
    "SysProperties",
}  # a reason the source does not state is a dash
MODE_LABELS = {
    "throw": "`throw`",
    "throws": "声明 `throws`",
    "panic": "panic",
    "assert": "assert",
    "raise": "raise",
    "error": "error",
}
KIND_LABELS = {"assert": "`assert`", "comment": "注释"}
FAILURE_SCOPE = (
    "失败入口只统计适配器记录的显式终止点（panic / 断言 / throw 等）；"
    "可恢复的错误返回见机制事实表。"
)
# A cell that stops mid-token reads as a typo or a different identifier. The adapter cuts
# on a word boundary and appends `…`; the lead-in is where the elision is disclosed, since
# the character alone does not say the text goes on.
REASON_ELISION = ""
TEXT_ELISION = ""


def _in_selected(info: dict, rel: object) -> bool:
    """Whether a row belongs to the chapter's selected files (all rows when unscoped)."""
    files = [str(item).replace("\\", "/") for item in info.get("selected_files") or [] if item]
    if not files:
        return True
    path = str(rel or "").replace("\\", "/")
    return bool(path) and (
        path in files or path.rsplit("/", 1)[-1] in {f.rsplit("/", 1)[-1] for f in files}
    )


def failure_rows(pkgs_sorted: list) -> list[tuple[str, str, str, str, str]]:
    """(package, type, mode, reason, coordinate) for every recorded failure.

    The package travels with the row so the block can say which packages its capped
    table actually shows — the rows arrive in package order, so one package can fill
    the cap and leave the chapter's other packages without a single row.
    """
    rows: list[tuple[str, str, str, str, str]] = []
    for pkg, info in pkgs_sorted:
        for item in info.get("failures") or []:
            rel = item.get("rel") or ""
            if not _in_selected(info, rel):
                continue
            rows.append(
                (
                    pkg,
                    f"`{item['type']}`",
                    MODE_LABELS.get(item["mode"], item["mode"]),
                    item.get("reason") or UNKNOWN_CELL,
                    f"`{rel}:{item['line']}`" if rel else UNKNOWN_CELL,
                )
            )
    return rows


def _as_int(value: str) -> int:
    """The number in a table cell, or 0 when the cell is not one."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _intermediate_sites(item: Mapping) -> str:
    """Call-site coordinates of intermediate hops (never the declaration line)."""
    steps = [step for step in (item.get("steps") or []) if isinstance(step, Mapping)]
    sink = str(item.get("sink") or "").rsplit(".", 1)[-1]
    parts: list[str] = []
    for index, step in enumerate(steps):
        call = str(step.get("call") or "")
        if not call or not step.get("rel") or not step.get("line"):
            continue
        if index == len(steps) - 1 and call.rsplit(".", 1)[-1] == sink:
            continue
        parts.append(f"`{call}`（`{step.get('rel')}:{step.get('line')}`）")
        if len(parts) >= 3:
            break
    return " → ".join(parts) if parts else UNKNOWN_CELL


def path_rows(pkgs_sorted: list) -> list[tuple[str, str, str, str, str, str]]:
    """(package, entry, sink, hops, coordinate pair, intermediate call sites) for a chain.

    A chain is only a chain when both ends are in the tree: `broken_at` marks where static
    resolution stopped, and the cell says so instead of naming a target the scan guessed.

    Two filters keep the table readable rather than exhaustive: a chain that ends at an
    exception factory (nearly every method can throw) says nothing about flow, and the same
    entry-to-sink pair reached twice is one row. What survives is entry → logic, which is
    what the section is for; the intro sentence states both filters.
    """
    candidates: list[tuple[str, dict]] = []
    for pkg, info in pkgs_sorted:
        for item in info.get("paths") or []:
            if not _in_selected(info, item.get("entry_rel")):
                continue
            sink_class = item["sink"].split(".")[0]
            if sink_class.endswith(("Exception", "Error")) or sink_class in TRIVIAL_SINKS:
                continue
            candidates.append((pkg, dict(item)))
    chosen: dict[tuple[str, str, str], tuple[str, dict]] = {}
    for pkg, item in candidates:
        key = (pkg, str(item.get("entry") or ""), str(item.get("sink") or ""))
        current = chosen.get(key)
        if current is None or int(item.get("hops") or 0) < int(current[1].get("hops") or 0):
            chosen[key] = (pkg, item)
    rows: list[tuple[str, str, str, str, str, str]] = []
    for pkg, item in chosen.values():
        entry = f"`{item['entry']}` · `{item['entry_rel']}:{item['entry_line']}`"
        if item.get("broken_at"):
            sink = f"静态解析中断于 `{item['broken_at']}`"
            coord = UNKNOWN_CELL
        else:
            sink = f"`{item['sink']}` · `{item['sink_rel']}:{item['sink_line']}`"
            coord = f"`{item['sink_rel']}:{item['sink_line']}`"
        rows.append((pkg, entry, sink, str(item["hops"]), coord, _intermediate_sites(item)))
    # hops is written by the extractor as an int in a string cell; a row that lost it
    # sorts last instead of raising mid-render
    return sorted(rows, key=lambda row: -_as_int(row[3]))


def invariant_rows(pkgs_sorted: list) -> list[tuple[str, str, str, str]]:
    """(package, kind, statement, coordinate) for every recorded invariant."""
    rows: list[tuple[str, str, str, str]] = []
    for pkg, info in pkgs_sorted:
        for item in info.get("invariants") or []:
            rel = item.get("rel") or ""
            if not _in_selected(info, rel):
                continue
            text = item.get("text") or UNKNOWN_CELL
            rows.append(
                (
                    pkg,
                    KIND_LABELS.get(item["kind"], item["kind"]),
                    f"`{text}`",
                    f"`{rel}:{item['line']}`" if rel else UNKNOWN_CELL,
                )
            )
    return rows


def _interleaved(rows: list[tuple], cap: int) -> list[tuple]:
    """At most `cap` rows, one per package in turn, each package in source order.

    Rows arrive grouped by package, so the first `cap` of them can all come from one
    package: a chapter with four packages showed twenty rows of the one that sorts first
    and not a row of the other three, which reads as "this is where the failures are".
    Taking one row per package in turn keeps every package in the table for as long as the
    cap allows, and `_cap_sentence` says the rule out loud.
    """
    buckets: dict[str, list[tuple]] = {}
    for row in rows:
        buckets.setdefault(row[0], []).append(row)
    queues = list(buckets.values())
    taken: list[tuple] = []
    while len(taken) < cap and any(queues):
        for queue in queues:
            if queue and len(taken) < cap:
                taken.append(queue.pop(0))
    return taken


def _shown(rows: list[tuple], cap: int) -> list[tuple]:
    """The rows the table prints: all of them, or one per package in turn when capped."""
    return list(rows) if len(rows) <= cap else _interleaved(rows, cap)


def _package_count(rows: list[tuple]) -> str:
    """The packages the rows came from, named: `` `a`、`b` 2 个包 ``.

    The blocks said `本章主责包`, which is true of a chapter file that holds a whole chapter
    and false of one that holds a part of it: a chapter split over three files owns more
    packages than any one of them carries, so the sentence claimed a scope the rows did not
    cover. Naming the packages cannot be wrong either way, and a reader can check them
    against the module map.
    """
    names = list(dict.fromkeys(row[0] for row in rows))
    listed = "、".join(f"`{name}`" for name in names)
    return f"本章源码切片来自 {listed} {len(names)} 个包"


def _cap_sentence(rows: list[tuple], cap: int) -> str:
    """Which rows the cap kept and by what rule, as one sentence.

    A lead-in that only counts the rows promises entries the reader will not find, and the
    packages after the cap vanish without a word. Naming both sides keeps the claim true at
    whatever `[generation].max_api_rows` is.
    """
    if len(rows) <= cap:
        return "下表全部列出。"
    shown = _shown(rows, cap)
    return (
        f"下表最多列出 {cap} 行、按包轮流取行（包内按源码顺序），"
        f"{counted_packages(shown)}；其余 {len(rows) - len(shown)} 条不在表内。"
    )


def _breakdown(labels, rows: list[tuple], index: int) -> str:
    """`label n 条` for every label that occurs, in the order the labels are declared."""
    return "、".join(
        f"{label} {sum(1 for row in rows if row[index] == label)} 条"
        for label in labels
        if any(row[index] == label for row in rows)
    )


def failure_intro(rows: list[tuple[str, str, str, str, str]], cap: int) -> str:
    """What the failure block lists, split by how each site raises."""
    counted = _breakdown(MODE_LABELS.values(), rows, 2)
    head = f"{_package_count(rows)}共 {len(rows)} 条失败入口"
    if counted:
        head = f"{head}（{counted}）"
    return f"{head}。{FAILURE_SCOPE}{_cap_sentence(rows, cap)}{REASON_ELISION}"


def _filter_note(rows: list[tuple], words: list[str], cn: int = 0) -> str:
    """Where the comment rows came from: the words, and one row they matched.

    A word list is not a complete list of the rules a source states, so a lead-in that says
    every row is listed read as every invariant the packages hold — a claim the scan never
    made. The sentence names the words and points at a row they hit, which is evidence a
    reader can check.
    """
    if not words:
        return ""
    example = next((row for row in rows if row[1] == KIND_LABELS["comment"]), None)
    at = f"（{example[3]} 是命中的一例）" if example else ""
    prefix = f"第{cn}章" if cn else "本章"
    return (
        f"注释一项由 {' / '.join(words)} 这组词匹配而来{at}："
        f"{prefix}下表只列检测到的条目，并不是源码里全部的不变量。"
    )


def invariant_intro(
    rows: list[tuple[str, str, str, str]], cap: int, words: list[str], cn: int = 0
) -> str:
    """What the invariant block lists, split into assertions and comments."""
    counted = _breakdown(KIND_LABELS.values(), rows, 1)
    head = f"{_package_count(rows)}共 {len(rows)} 条不变量"
    if counted:
        head = f"{head}（{counted}）"
    return f"{head}。{_filter_note(rows, words, cn)}{_cap_sentence(rows, cap)}{TEXT_ELISION}"


def _block(
    intro: str, headers: list[str], rows: list[list[str]], cap: int, table: Callable
) -> list[str]:
    """One block body: the lead-in sentence, then the table when there are rows."""
    if not rows:
        return [intro]
    return [intro, "", *table(headers, rows[:cap])]


def _failure_block(
    cn: int, ctx: dict, cap: int, table: Callable, mark: Callable, parent: int, number: int = 4
) -> list[str]:
    failures = failure_rows(ctx["pkgs_sorted"])
    intro = (
        failure_intro(failures, cap)
        if failures
        else "本章主责包没有记录失败入口：适配器未抽取该语言的异常，或源码里没有抛出点。"
    )
    rows = [list(row[1:]) for row in _shown(failures, cap)]
    return [
        f"### {cn}.{parent}.{number} 失败路径",
        "",
        *mark(
            "failure", _block(intro, ["类型", "抛出方式", "触发点", "源码坐标"], rows, cap, table)
        ),
    ]


def _path_block(
    cn: int,
    ctx: dict,
    cap: int,
    table: Callable,
    mark: Callable,
    parent: int,
    number: int = 5,
    evidence: dict | None = None,
) -> tuple[list[str], int]:
    paths = path_rows(ctx["pkgs_sorted"])
    if not paths:
        return [], number
    shown = paths[:cap]
    stats = _path_counts.chapter_path_stats([info for _pkg, info in ctx["pkgs_sorted"]])
    recorded = int(ctx.get("outline_path_count") or stats["recorded"])
    parsed = int(ctx.get("outline_path_parsed") or stats["parsed"])
    dedup = len(paths)
    if dedup > cap:
        scope_sentence = f"第{cn}章按跳数降序下表最多列出 {cap} 行，其余 {dedup - cap} 条不在表内。"
    else:
        scope_sentence = f"第{cn}章下表全部列出 {dedup} 行。"
    dropped = max(0, recorded - dedup)
    unlisted = max(0, dedup - len(shown))
    intro = (
        f"本章源码清单共记录 {recorded} 条调用路径（其中可解析 {parsed} 条）："
        f"按入口→落点去重并剔除异常工厂与纯工具类终点后保留 {dedup} 条"
        f"（剔除 {dropped} 条，含重复组合与静态解析中断）；"
        f"下表按跳数降序列出 {len(shown)} 条，另有 {unlisted} 条未列。\n"
        f"{scope_sentence}每一跳都在源码里，断链处标为静态解析中断，不猜目标。"
    )
    lines = [
        f"### {cn}.{parent}.{number} 调用路径",
        "",
        *mark(
            "paths",
            _block(
                intro,
                ["入口", "关键一跳/终点", "跳数", "终点坐标", "中间跳调用点"],
                [list(row[1:]) for row in shown],
                cap,
                table,
            ),
        ),
    ]
    return lines, number + 1


def _invariant_block(
    cn: int, ctx: dict, cap: int, table: Callable, mark: Callable, parent: int, number: int
) -> list[str]:
    invariants = invariant_rows(ctx["pkgs_sorted"])
    words = ctx.get("invariant_words") or []
    intro = (
        invariant_intro(invariants, cap, words, cn)
        if invariants
        else "本章主责包没有记录不变量：适配器未抽取该语言的断言与注释，或源码里没有。"
    )
    rows = [list(row[1:]) for row in _shown(invariants, cap)]
    return [
        f"### {cn}.{parent}.{number} 不变量",
        "",
        *mark("invariants", _block(intro, ["类型", "内容", "源码坐标"], rows, cap, table)),
    ]


def fact_subsection_numbers(start: int, *, has_paths: bool) -> dict[str, int]:
    """Numbers of the failure, optional path and invariant tables under the API appendix."""
    return {
        "failure": start,
        "path": start + 1 if has_paths else 0,
        "invariant": start + 1 + (1 if has_paths else 0),
    }


def risk_sections(
    cn: int,
    ctx: dict,
    *,
    table: Callable,
    mark: Callable,
    cap: int,
    parent: int = 3,
    start: int = 4,
    evidence: dict | None = None,
) -> list[str]:
    """Failure sites, call paths and invariants numbered from `start` under the appendix.

    `cap` is the table cap the renderer applies (`[generation].max_api_rows`); both
    blocks need it to say how much of themselves the cap kept. `ctx['invariant_words']`
    is the word list the adapter's comment scan matched, and is empty for a language that
    records no comment invariants. `parent` is the API appendix section number in the
    mechanism-first skeleton; `start` follows the subsections that appendix emitted.
    """
    numbers = fact_subsection_numbers(start, has_paths=bool(path_rows(ctx["pkgs_sorted"])))
    lines = _failure_block(cn, ctx, cap, table, mark, parent, numbers["failure"])
    if numbers["path"]:
        path_lines, _ = _path_block(
            cn, ctx, cap, table, mark, parent, numbers["path"], evidence=evidence
        )
        lines += path_lines
    lines += _invariant_block(cn, ctx, cap, table, mark, parent, numbers["invariant"])
    return lines
