#!/usr/bin/env python3
"""§3 of a chapter body: the API table, the type list, the per-class guide.

Split out of `ingest/chapters.py`, which was the largest module in the
toolchain: these sections are pure table/paragraph assembly over the package
inventory and depend on the renderer only through two callables it passes in.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from ingest import source_model
from lib import _config, _mdutil
from lib._clip import clip_complete

UNKNOWN_CELL = _mdutil.UNKNOWN_CELL  # one definition, in the shared shapes module


def _unit_surface_rows(pkgs_sorted: list) -> list[tuple[str, str, str, str]]:
    """(package, unit, kind, coordinate) for every public substantive unit in the chapter."""
    rows: list[tuple[str, str, str, str]] = []
    for pkg, info in pkgs_sorted:
        items = list(info.get("unit_surface") or [])
        if not items:
            classes = list(info.get("key_classes") or [])
            if len(classes) <= 6:
                continue
            for cls in classes:
                if not isinstance(cls, dict) or not cls.get("name"):
                    continue
                if cls.get("public") is False:
                    continue
                api_lines = cls.get("api_lines") or {}
                lines = [int(value) for value in api_lines.values() if str(value).isdigit()]
                items.append(
                    {
                        "unit": cls.get("name"),
                        "kind": cls.get("kind"),
                        "rel": cls.get("rel") or cls.get("file") or "",
                        "line": int(cls.get("line") or 0) or (min(lines) if lines else 0),
                    }
                )
        for item in items:
            if not isinstance(item, dict):
                continue
            unit = str(item.get("unit") or "")
            rel = str(item.get("rel") or "")
            if not unit or not rel:
                continue
            try:
                lineno = int(item.get("line") or 0)
            except (TypeError, ValueError):
                lineno = 0
            coord = f"`{rel}:{lineno}`" if lineno > 0 else f"`{rel}`"
            rows.append((str(pkg), unit, str(item.get("kind") or ""), coord))
    return rows


def _purpose(text: object, limit: int = 96) -> str:
    """One concise, bracket-balanced purpose cell from a source summary."""
    raw = " ".join(str(text or "").split()).rstrip("。.;；，,")
    if not raw:
        return "公开入口（源码未附职责注释）"
    clipped = clip_complete(raw, limit, mark="…").rstrip("。.;；，,")
    if clipped != raw and not clipped.endswith("…"):
        clipped += "…"
    return clipped


def _surface_rows(pkgs_sorted: list) -> list[tuple[str, str, str, str]]:
    """Every public API entry the outline carries: (package, label, coordinate, purpose)."""
    rows: list[tuple[str, str, str, str]] = []
    for pkg, info in pkgs_sorted:
        for item in info.get("api_surface") or []:
            if not isinstance(item, dict):
                continue
            unit = str(item.get("unit") or "")
            api = str(item.get("api") or "")
            rel = str(item.get("rel") or "")
            if not unit or not api or not rel:
                continue
            label = (
                f"`{api}()`"
                if str(item.get("kind") or "") == "function" and unit == api
                else f"`{unit}.{api}()`"
            )
            try:
                lineno = int(item.get("line") or 0)
            except (TypeError, ValueError):
                lineno = 0
            coord = f"`{rel}:{lineno}`" if lineno > 0 else f"`{rel}`"
            rows.append((str(pkg), label, coord, _purpose(item.get("summary"))))
    return rows


def _api_rows(pkgs_sorted: list) -> list[list[str]]:
    """Entry -> source coordinate and purpose, the rows of the §3 table."""
    surface = _surface_rows(pkgs_sorted)
    if surface:
        return [[label, coord, purpose] for _pkg, label, coord, purpose in surface]
    rows: list[list[str]] = []
    for _pkg, info in pkgs_sorted:
        for cls in (info.get("key_classes") or [])[:6]:
            rel = cls.get("rel") or ""
            api_lines = cls.get("api_lines") or {}
            if not rel:
                continue
            raw_summaries = cls.get("api_summaries") or {}
            for api in (cls.get("api") or [])[:6]:
                lineno = api_lines.get(api)
                rows.append(
                    [
                        f"`{cls['name']}.{api}()`",
                        f"`{rel}:{lineno}`" if lineno else f"`{rel}`",
                        _purpose(raw_summaries.get(api))
                        if isinstance(raw_summaries, dict)
                        else _purpose(""),
                    ]
                )
    return rows


def _unit_entry_count(unit: dict) -> int:
    """Public entry count matching the unit's listed API surface."""
    return source_model.public_api_count(unit)


def _split_width(text: str, budget: int) -> list[str]:
    """Split one index row at safe marks so each line fits the ASCII width budget."""
    if _mdutil.display_width(text) <= budget:
        return [text]
    for mark in (" — ", "，", "、", " "):
        if mark not in text:
            continue
        head, _sep, tail = text.rpartition(mark)
        if not head:
            continue
        left = _split_width(head, budget)
        right = _split_width(tail, budget)
        if (
            _mdutil.display_width(left[-1])
            + _mdutil.display_width(right[0])
            + _mdutil.display_width(mark)
            <= budget
        ):
            left[-1] = left[-1] + mark + right[0]
            return left + right[1:]
        return left + right
    return [text]


def _index_listing(rows: list[str], chapter: str = "") -> list[str]:
    """A fenced plain-text index: complete coverage without table-row or prose-coordinate bloat."""
    if not rows:
        return []
    try:
        budget = max(40, int(_config.THRESHOLDS.get("ascii_max_cols", 100)))
    except (TypeError, ValueError):
        budget = 100
    lines: list[str] = []
    for row in rows:
        lines.extend(_split_width(row, budget))
    if chapter:
        lines = [_mdutil.fence_mark(chapter, _mdutil.fence_slug("\n".join(lines))), *lines]
    return ["```text", *lines, "```"]


def _classification_rows(pkgs_sorted: list, limit: int = 0) -> list[list[str]]:
    """One coherent type/function/constant count table per package (no row duplication).

    Counts match the §2 unit tables (same candidate list and per-package display cap);
    public entry counts match the §3.3 surface list when the outline carries one.
    """
    rows = []
    for pkg, info in pkgs_sorted:
        units = list(info.get("key_classes") or [])
        if limit > 0:
            units = units[:limit]
        types = sum(1 for unit in units if source_model.unit_kind(unit) in ("type", "unknown"))
        functions = sum(1 for unit in units if source_model.unit_kind(unit) == "function")
        constants = sum(1 for unit in units if source_model.unit_kind(unit) == "const")
        public_entries = source_model.package_public_entries(info)
        if limit > 0:
            surface = _surface_rows([(pkg, info)])
            coords = _coord_rows([(pkg, info)])
            if surface:
                public_entries = len(surface)
            elif coords:
                public_entries = len(coords)
            else:
                public_entries = sum(
                    _unit_entry_count(unit) for unit in units if unit.get("public") is not False
                )
        rows.append(
            [
                f"`{pkg}`",
                str(types),
                str(functions),
                str(constants),
                str(public_entries),
            ]
        )
    return rows


def _guide_entries(pkgs_sorted: list) -> list[tuple[str, dict]]:
    """(package, class) pairs the per-class guide walks through, largest first.

    The section says it follows the chapter package's candidate scale and numbers each
    row (`本章候选单元排名第 n`); ordering by importance while saying scale produced a
    ranking that was not monotonic by lines, so the guide sorts by lines descending
    (name tie-break). Ranks restart per package because candidates come from the chapter's
    package slice, not the whole package.
    """
    take = 8 if len(pkgs_sorted) <= 2 else 4
    out: list[tuple[str, dict]] = []
    for pkg, info in pkgs_sorted:
        classes = sorted(
            (info.get("key_classes") or []),
            key=lambda cls: (-int(cls.get("lines") or 0), str(cls.get("name") or "")),
        )
        out.extend((pkg, cls) for cls in classes[:take])
    return out


def _coord_rows(pkgs_sorted: list) -> list[tuple[str, str, str, str]]:
    """(package, entry, coordinate, purpose) for every entry that has a line number.

    The package travels with the row so the block can say which packages its capped
    table actually shows: the rows arrive in package order, so one package can fill the
    cap and leave the chapter's other 主责包 without a single row.
    """
    rows: list[tuple[str, str, str, str]] = []
    for pkg, info in pkgs_sorted:
        for cls in (info.get("key_classes") or [])[:6]:
            rel = cls.get("rel") or ""
            api_lines = cls.get("api_lines") or {}
            if not rel:
                continue
            raw_summaries = cls.get("api_summaries") or {}
            for api in cls.get("api", [])[:6]:
                lineno = api_lines.get(api)
                if lineno:
                    summary = raw_summaries.get(api) if isinstance(raw_summaries, dict) else None
                    rows.append(
                        (
                            pkg,
                            f"`{cls['name']}.{api}()`",
                            f"`{rel}:{lineno}`",
                            _purpose(summary),
                        )
                    )
    return rows


def counted_packages(rows: list[tuple]) -> str:
    """Each package with its row count — `a.b`（20 条）、`c.d`（32 条）, in row order.

    Public because every capped fact block owes the reader the same sentence; the tuple
    only has to carry the package name first.
    """
    counts: dict[str, int] = {}
    for row in rows:
        counts[row[0]] = counts.get(row[0], 0) + 1
    return "、".join(f"`{pkg}`（{n} 条）" for pkg, n in counts.items())


def _coord_intro(rows: list[tuple[str, str, str, str]], cap: int) -> str:
    """What the coordinate block lists — and, when it is capped, what it leaves out.

    A lead-in that only counts the entries promises rows the reader will not find, and
    the packages after the cap vanish without a word. Naming both sides keeps the claim
    true at whatever `[generation].max_api_rows` is.
    """
    if len(rows) <= cap:
        return f"本章主责包中 {len(rows)} 个公开入口的坐标全部列出，按类聚簇，可直接跳转阅读。"
    shown, hidden = rows[:cap], rows[cap:]
    return (
        f"本章主责包中 {len(rows)} 个公开入口的坐标，按类聚簇；"
        f"下表最多列出 {cap} 行，只列出 {counted_packages(shown)}。"
        f"其余 {len(hidden)} 条（{counted_packages(hidden)}）不在表内。"
    )


def appendix_layout(pkgs_sorted: list, facts: Mapping) -> dict:
    """Rows and subsection numbers of the API appendix, shared by render and pointers."""
    surface_rows = _surface_rows(pkgs_sorted)
    rows = _api_rows(pkgs_sorted)
    coord_rows = _coord_rows(pkgs_sorted)
    unit_rows = _unit_surface_rows(pkgs_sorted)
    try:
        take = int(facts.get("take") or 0)
    except (TypeError, ValueError):
        take = 0
    class_rows = _classification_rows(pkgs_sorted, limit=take)
    guide = _guide_entries(pkgs_sorted)
    sub_no = 1
    class_no = guide_no = coords_no = 0
    if class_rows:
        class_no, sub_no = sub_no, sub_no + 1
    if guide:
        guide_no, sub_no = sub_no, sub_no + 1
    if surface_rows or coord_rows or unit_rows:
        coords_no, sub_no = sub_no, sub_no + 1
    return {
        "surface_rows": surface_rows,
        "rows": rows,
        "coord_rows": coord_rows,
        "unit_rows": unit_rows,
        "class_rows": class_rows,
        "guide": guide,
        "class_no": class_no,
        "guide_no": guide_no,
        "coords_no": coords_no,
        "subcount": sub_no - 1,
    }


def prepare_appendix_refs(cn: int, ctx: dict) -> None:
    """Cache the API appendix layout and the risk-table section references on `ctx`."""
    layout = appendix_layout(ctx["pkgs_sorted"], ctx["facts"])
    ctx["_api_layout"] = layout
    ctx["api_subcount"] = layout["subcount"]
    api_no = ctx["sections"].get("api_coords")
    if not api_no:
        return
    from risk_sections import fact_subsection_numbers, path_rows  # noqa: PLC0415

    numbers = fact_subsection_numbers(
        layout["subcount"] + 1, has_paths=bool(path_rows(ctx["pkgs_sorted"]))
    )
    ctx["appendix_refs"] = {
        "failure_table": f"§{cn}.{api_no}.{numbers['failure']} 失败路径表",
        "invariant_table": f"§{cn}.{api_no}.{numbers['invariant']} 不变量表",
    }


def api_section(
    cn: int,
    ctx: dict,
    *,
    tpl: Callable,
    table: Callable,
    mark: Callable,
    dep_count: Callable,
    max_rows: int,
    number: int = 3,
    types_number: int = 2,
) -> list[str]:
    """§N entries and coordinates: where to start reading, and in which file.

    `max_rows` is the table cap the renderer applies (`[generation].max_api_rows`); the
    coordinate block needs it to say how much of itself the cap kept. `number` is the
    appendix section number in the mechanism-first skeleton and `types_number` the
    core-types appendix it cross-references; both default to the legacy layout.
    """
    facts = ctx["facts"]
    pkgs_sorted = ctx["pkgs_sorted"]
    L: list[str] = []
    L += [f"## {cn}.{number} 关键 API 与源码坐标", ""]
    layout = ctx.get("_api_layout")
    if not isinstance(layout, Mapping):
        layout = appendix_layout(pkgs_sorted, facts)
    surface_rows = layout["surface_rows"]
    rows = layout["rows"]
    coord_rows = layout["coord_rows"]
    unit_rows = layout["unit_rows"]
    class_rows = layout["class_rows"]
    guide = layout["guide"]
    class_no = layout["class_no"]
    guide_no = layout["guide_no"]
    coords_no = layout["coords_no"]
    sub_no = int(layout["subcount"]) + 1
    coords_ref = f"§{cn}.{number}.{coords_no}" if coords_no else f"§{cn}.{number}"
    if surface_rows:
        start = surface_rows[: min(6, max(1, max_rows))]
        surface_units = len({label.split(".")[0] for _p, label, _c, _s in surface_rows})
        total_units = sum(int(row[1]) + int(row[2]) + int(row[3]) for row in class_rows)
        unit_note = (
            f"（全章 {total_units} 个单元，其中 {total_units - surface_units} 个无公开入口）"
            if total_units > surface_units
            else ""
        )
        api_lines = [
            (
                f"本章范围内共 {len(surface_rows)} 个公开入口，分布在 {surface_units} 个类型或函数中{unit_note}；"
                f"下面先列 {len(start)} 项作为阅读起点，完整入口与源码坐标见 {coords_ref}。"
            ),
            "",
            *[f"- {label} — {coord}" for _pkg, label, coord, _purpose_text in start],
        ]
    elif rows:
        api_lines = [
            tpl(
                "api_intro",
                "下表把公开入口与源码位置对应起来，共 {rows} 条坐标。",
                **{**facts, "rows": len(rows)},
            ),
            "",
            *table(["入口", "源码坐标"], rows[:max_rows]),
        ]
    else:
        api_lines = ["本章没有可列出的公开入口坐标。"]
    L += mark("api", api_lines)

    if class_rows:
        L += [f"### {cn}.{number}.{class_no} 公开单元分类", ""]
        L += mark(
            "type-list",
            [
                (
                    f"下表按核心单元种类分开计数（类型 / 函数 / 常量，含包内未导出类型）；"
                    f"公开入口数列与 {coords_ref} 的入口清单一致；公开实质单元清单另见下一小节。"
                ),
                "",
                *table(
                    ["包", "类型", "函数", "常量", "公开入口"],
                    class_rows,
                ),
            ],
        )

    if guide:
        L += [
            f"### {cn}.{number}.{guide_no} 逐类导读",
            "",
            (f"第{cn}章按主责包的类型规模顺序，给出每类的规模与入口，便于按需下钻。"),
            "",
        ]
        dep_notes: list[str] = []
        seen_packages: set[str] = set()
        for pkg, _cls in guide:
            if pkg in seen_packages:
                continue
            seen_packages.add(pkg)
            info = dict(pkgs_sorted)[pkg]
            note = f"`{pkg}` 记录项目内依赖 {dep_count(info)} 个"
            fan_in = int(info.get("fan_in") or 0)
            reverse = [str(name) for name in (info.get("reverse_dependencies") or []) if name]
            if fan_in or reverse:
                names = "、".join(f"`{name}`" for name in reverse[:3]) or "项目内包"
                note += f"，被 {names} 依赖 {fan_in} 处"
            dep_notes.append(note + "。")
        if dep_notes:
            L += [
                f"开始逐类阅读前，先看第{cn}章的包级依赖方向。"
                + "".join(dep_notes)
                + "同包相邻类型可顺带对照。",
                "",
            ]
        ranks: dict[str, int] = {}
        for pkg, cls in guide:
            info = dict(pkgs_sorted)[pkg]
            share = round(100 * cls["lines"] / max(1, info["lines"]))
            ranks[pkg] = ranks.get(pkg, 0) + 1
            kind = source_model.unit_kind(cls)
            kind_label = {"type": "类型", "function": "函数", "const": "常量"}.get(kind, "单元")
            entry_label = "公开方法" if kind == "type" else "公开入口"
            entries = source_model.public_api_count(cls)
            L.append(
                f"- **`{cls['name']}`**（{kind_label}，`{pkg}`）。"
                f"规模：{cls['lines']:,} 行、{entries} 个{entry_label}，"
                f"占包实现 {share}%，本章规模第 {ranks[pkg]}。"
            )
        L.append("")

    if surface_rows:
        shown = surface_rows[:max_rows]
        L += [f"### {cn}.{number}.{coords_no} 源码坐标明细", ""]
        if len(surface_rows) <= len(shown):
            coords_intro = (
                f"本章范围内共 {len(surface_rows)} 个公开入口，"
                f"下表全部列出 {len(shown)} 项入口与源码坐标。"
            )
        else:
            coords_intro = (
                f"本章范围内共 {len(surface_rows)} 个公开入口，"
                f"下表列出前 {len(shown)} 项入口与源码坐标；其余入口列在表后。"
            )
        L += mark(
            "coords",
            [
                coords_intro,
                "",
                *table(
                    ["入口", "源码坐标", "职责/用途"],
                    [[label, coord, purpose] for _pkg, label, coord, purpose in shown],
                ),
                *(
                    [
                        "",
                        "其余公开入口与源码坐标：",
                        "",
                        *_index_listing(
                            [
                                f"{label} — {coord}"
                                for _pkg, label, coord, _purpose_text in surface_rows[len(shown) :]
                            ],
                            chapter=str(ctx.get("chapter_key") or f"ch{cn}"),
                        ),
                    ]
                    if len(surface_rows) > len(shown)
                    else []
                ),
            ],
        )
    elif coord_rows:
        L += [f"### {cn}.{number}.{coords_no} 源码坐标明细", ""]
        L += mark(
            "coords",
            [
                _coord_intro(coord_rows, max_rows),
                "",
                *table(
                    ["入口", "源码坐标", "职责/用途"],
                    [
                        [entry, coord, purpose]
                        for _pkg, entry, coord, purpose in coord_rows[:max_rows]
                    ],
                ),
            ],
        )
    elif unit_rows:
        L += [f"### {cn}.{number}.{coords_no} 源码坐标明细", ""]
    if unit_rows:
        L += [f"#### {cn}.{number}.{coords_no}.1 实质单元索引", ""]
        L += mark(
            "units",
            [
                (f"第{cn}章公开的实质单元共 {len(unit_rows)} 个，逐项列出名称与源码坐标。"),
                "",
                *_index_listing(
                    [
                        f"`{unit}`（`{pkg}`，{kind or 'unit'}） — {coord}"
                        for pkg, unit, kind, coord in unit_rows
                    ],
                    chapter=str(ctx.get("chapter_key") or f"ch{cn}"),
                ),
            ],
        )
    ctx["api_subcount"] = sub_no - 1
    return L
