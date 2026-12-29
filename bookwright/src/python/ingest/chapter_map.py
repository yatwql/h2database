#!/usr/bin/env python3
"""Module map and core-type appendices, split out of `ingest/chapter_body.py`.

These two appendices are the table-shaped half of a chapter: the package map and the
ranked core-type tables per package. They read the context `chapter_body._chapter_context`
already built and never touch prose generation; the prose helpers (`tpl`, `_table`,
`_gen`) come in through `mod`, the same way `chapter_body_tail` takes them.
"""

from __future__ import annotations

from ingest import chapter_facts, lead_sections, map_tables, source_model
from lib import _mdutil

UNKNOWN_CELL = _mdutil.UNKNOWN_CELL  # a missing summary is a dash, not a claim


def _duty(cls: dict) -> str:
    """One-line responsibility for a table cell, clipped on a complete sentence."""
    return (
        _mdutil.clip_complete(source_model.unit_responsibility(cls, limit=120), 120).rstrip(
            "。；;，,"
        )
        or UNKNOWN_CELL
    )


def _empty_sections(cn: int, map_no: int, types_no: int, mod) -> list[str]:
    return [
        f"## {cn}.{map_no} 模块版图",
        "",
        *mod._gen("packages", ["本章暂无源码包可列出。"]),
        f"## {cn}.{types_no} 核心类型",
        "",
        "本章暂无公开类型可列出。",
    ]


def _map_intro(cn: int, packages: dict, facts_intro: dict, mod) -> str:
    intro = mod.tpl(
        "map_intro",
        "第{num}章覆盖 {pkgs} 个包（{sig}）、{lines} 行实现；规模居前的是 `{top}`（{toplines} 行）。",
        **facts_intro,
    )
    scope = source_model.chapter_scope(packages)
    file_lines = int(scope.get("selected_file_lines") or 0)
    if scope.get("scoped") and file_lines and file_lines != int(scope.get("lines") or 0):
        intro += (
            f"（所选单元所在 {scope['files']} 个文件共 {file_lines:,} 行；"
            f"所选单元的实现行合计 {int(scope['lines']):,}，不含注释与空行，逐单元行数见类型表。）"
        )
    return intro


def _package_table(pkgs_sorted: list, mod) -> list[str]:
    """The package table, trimmed to the row cap with one tail line for the rest."""
    keep = int(mod._generation().get("max_packages_per_table", 12))
    map_lines = mod._table(
        ["包", "文件数", "行数", "职责"],
        [
            [f"`{p}`", f"{i['files']}", f"{i['lines']:,}", i["summary"] or UNKNOWN_CELL]
            for p, i in pkgs_sorted[:keep]
        ],
    )
    if len(pkgs_sorted) > keep:
        labels: list[str] = []
        for name, _info in pkgs_sorted[keep:]:
            if labels and sum(map(len, labels)) + 2 * len(labels) + len(name) + 2 > 140:
                break
            labels.append(f"`{name}`")
        left = len(pkgs_sorted) - keep
        more = f" 等 {left} 个" if left > len(labels) else ""
        map_lines += [f"其余 {left} 个包规模较小：{'、'.join(labels)}{more}。", ""]
    return mod._gen("packages", map_lines)


def _type_blocks(cn: int, types_no: int, selections: list, mod) -> list[str]:
    """One `###` block per package: types, functions and constants as separate tables."""
    L: list[str] = []
    for idx, (
        pkg,
        info,
        classes,
        types,
        functions,
        constants,
        remainder,
        counts,
    ) in enumerate(selections, start=1):
        L += [
            f"### {cn}.{types_no}.{idx} `{pkg}`",
            "",
            lead_sections.type_narrative(pkg, classes or chapter_facts.display_rows(info)),
            "",
        ]
        tables = (
            ("types", "类型", "公开方法", types),
            ("functions", "函数", "公开入口", functions),
            ("constants", "常量/错误变量", None, constants),
        )
        for key, first, api_head, rows in tables:
            if not rows:
                continue
            headers = [first, "行数"] + ([api_head, "职责"] if api_head else ["职责"])
            body = [
                [f"`{c['name']}`", f"{c['lines']:,}"]
                + ([f"{source_model.public_api_count(c)}"] if api_head else [])
                + [_duty(c)]
                for c in rows
            ]
            L += mod._gen(f"{key}-{idx}", mod._table(headers, body))
        if remainder:
            labels: list[str] = []
            for row in remainder:
                label = f"`{row['name']}`"
                if labels and sum(map(len, labels)) + 2 * len(labels) + len(label) + 2 > 140:
                    break
                labels.append(label)
            extra = f" 等 {len(remainder)} 个" if len(remainder) > len(labels) else ""
            L += [
                (
                    f"本章 `{pkg}` 共记录 {counts['all']} 个单元"
                    f"（类型 {counts['types']}、函数 {counts['functions']}、常量 {counts['constants']}）；"
                    f"表内列出前 {len(classes)} 个，其余 {len(remainder)} 个为 "
                    f"{'、'.join(labels)}{extra}。"
                ),
                "",
            ]
    return L


def map_sections(
    cn: int,
    packages: dict,
    ctx: dict,
    *,
    map_no: int = 1,
    types_no: int = 2,
    mod=None,
) -> list[str]:
    """Module map and core types appendices: what the chapter is made of."""
    if mod is None:
        from ingest import chapter_body as mod  # noqa: PLC0415

    facts = ctx["facts"]
    pkgs_sorted = ctx["pkgs_sorted"]
    if not packages:
        return _empty_sections(cn, map_no, types_no, mod)

    intro = _map_intro(cn, packages, ctx["facts_intro"], mod)
    L: list[str] = [f"## {cn}.{map_no} 模块版图", "", intro, ""]
    L += [lead_sections.map_narrative(pkgs_sorted[0][0], pkgs_sorted[0][1], cn), ""]
    L += _package_table(pkgs_sorted, mod)

    single = len(packages) == 1
    cap = mod.MAX_TABLE_ROWS
    selections = map_tables.select_packages(
        pkgs_sorted,
        max_classes=int(mod._generation().get("max_classes_per_package", 6)),
        max_rows=cap,
    )
    take = map_tables.heading_count(selections, max_rows=cap)
    fallback = (
        "下表列出 `{top}` 的前 {take} 个类型，按规模降序。"
        if single
        else "每个包取规模最大的若干类型，列出规模、公开方法数与自述职责。"
    )
    L += [
        f"## {cn}.{types_no} 核心类型",
        "",
        mod.tpl(
            "types_intro_single" if single else "types_intro",
            fallback,
            **{**facts, "take": take},
        ),
        "",
    ]
    L += _type_blocks(cn, types_no, selections, mod)
    return L
