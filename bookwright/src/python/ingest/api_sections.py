#!/usr/bin/env python3
"""§3 of a chapter body: the API table, the type list, the per-class guide.

Split out of `ingest/chapters.py`, which was the largest module in the
toolchain: these sections are pure table/paragraph assembly over the package
inventory and depend on the renderer only through two callables it passes in.
"""

from __future__ import annotations

from collections.abc import Callable

from lib import _mdutil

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


def _surface_rows(pkgs_sorted: list) -> list[tuple[str, str, str]]:
    """Every public API entry the outline carries, as (package, label, coordinate)."""
    rows: list[tuple[str, str, str]] = []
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
            rows.append((str(pkg), label, coord))
    return rows


def _api_rows(pkgs_sorted: list) -> list[list[str]]:
    """Entry -> source coordinates, the rows of the §3 table."""
    surface = _surface_rows(pkgs_sorted)
    if surface:
        return [[label, coord] for _pkg, label, coord in surface]
    rows = []
    for _pkg, info in pkgs_sorted:
        for cls in info["key_classes"][:3]:
            rel = cls.get("rel") or ""
            api_lines = cls.get("api_lines") or {}
            if not rel:
                continue
            for api in cls.get("api", [])[:2]:
                lineno = api_lines.get(api)
                rows.append(
                    [f"`{cls['name']}.{api}()`", f"`{rel}:{lineno}`" if lineno else f"`{rel}`"]
                )
    return rows


def _type_rows(pkgs_sorted: list) -> list[list[str]]:
    rows = []
    for pkg, info in pkgs_sorted:
        for cls in (info.get("key_classes") or [])[:5]:
            rows.append(
                [f"`{cls['name']}`", f"`{pkg}`", f"{cls['lines']:,}", f"{cls['public_methods']}"]
            )
    return rows


def _guide_entries(pkgs_sorted: list) -> list[tuple[str, dict]]:
    """(package, class) pairs the per-class guide walks through."""
    take = 8 if len(pkgs_sorted) <= 2 else 4
    return [
        (pkg, cls) for pkg, info in pkgs_sorted for cls in (info.get("key_classes") or [])[:take]
    ]


def _coord_rows(pkgs_sorted: list) -> list[tuple[str, str, str]]:
    """(package, entry, coordinate) for every entry that has a line number.

    The package travels with the row so the block can say which packages its capped
    table actually shows: the rows arrive in package order, so one package can fill the
    cap and leave the chapter's other 主责包 without a single row.
    """
    rows: list[tuple[str, str, str]] = []
    for pkg, info in pkgs_sorted:
        for cls in (info.get("key_classes") or [])[:6]:
            rel = cls.get("rel") or ""
            api_lines = cls.get("api_lines") or {}
            if not rel:
                continue
            for api in cls.get("api", [])[:6]:
                lineno = api_lines.get(api)
                if lineno:
                    rows.append((pkg, f"`{cls['name']}.{api}()`", f"`{rel}:{lineno}`"))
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


def _coord_intro(rows: list[tuple[str, str, str]], cap: int) -> str:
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
        f"下表按 {cap} 行封顶，只列出 {counted_packages(shown)}。"
        f"其余 {len(hidden)} 条（{counted_packages(hidden)}）不在表内。"
    )


def api_section(
    cn: int,
    ctx: dict,
    *,
    tpl: Callable,
    table: Callable,
    mark: Callable,
    dep_count: Callable,
    max_rows: int,
) -> list[str]:
    """§3 entries and coordinates: where to start reading, and in which file.

    `max_rows` is the table cap the renderer applies (`[generation].max_api_rows`); the
    coordinate block needs it to say how much of itself the cap kept.
    """
    facts = ctx["facts"]
    pkgs_sorted = ctx["pkgs_sorted"]
    L: list[str] = []
    L += [f"## {cn}.3 关键 API 与源码坐标", ""]
    surface_rows = _surface_rows(pkgs_sorted)
    rows = _api_rows(pkgs_sorted)
    if surface_rows:
        start = surface_rows[: min(6, max(1, max_rows))]
        api_lines = [
            (
                f"本章范围内共 {len(surface_rows)} 个公开入口，分布在 {len({label.split('.')[0] for _p, label, _c in surface_rows})} 个类型或函数中；"
                f"下面先列 {len(start)} 项作为阅读起点，完整入口与源码坐标见 §{cn}.3.3。"
            ),
            "",
            *[f"- {label} — {coord}" for _pkg, label, coord in start],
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

    type_rows = _type_rows(pkgs_sorted)
    if type_rows:
        L += [f"## {cn}.3.1 公共类型清单", ""]
        L += mark(
            "type-list",
            [
                (
                    f"本章抽样类型按包分组，共 {len(type_rows)} 行；"
                    "规模与公开方法数是阅读优先级的第一信号。"
                ),
                "",
                *[
                    f"- `{name}`（`{pkg}`，{lines} 行、{methods} 个公开方法）"
                    for name, pkg, lines, methods in type_rows
                ],
            ],
        )

    guide = _guide_entries(pkgs_sorted)
    if guide:
        L += [
            f"## {cn}.3.2 逐类导读",
            "",
            ('按本章主责包的类型规模顺序，给出每类"职责—规模—入口"三件事，便于按需下钻。'),
            "",
        ]
        dep_notes: list[str] = []
        seen_packages: set[str] = set()
        for pkg, _cls in guide:
            if pkg in seen_packages:
                continue
            seen_packages.add(pkg)
            dep_notes.append(f"`{pkg}` 依赖 {dep_count(dict(pkgs_sorted)[pkg])} 个包")
        if dep_notes:
            L += [
                f"开始逐类阅读前，先看包级依赖：{'、'.join(dep_notes)}；同包相邻类型可顺带对照。",
                "",
            ]
        for n, (pkg, cls) in enumerate(guide, start=1):
            info = dict(pkgs_sorted)[pkg]
            share = round(100 * cls["lines"] / max(1, info["lines"]))
            L.append(
                f"- **`{cls['name']}`**（`{pkg}`，{cls['lines']:,} 行、"
                f"{cls['public_methods']} 个公开方法，占包实现 {share}%，包内排名第 {n}）："
                f"职责一句话：{cls['summary'] or UNKNOWN_CELL}。"
            )
        L.append("")

    if surface_rows:
        L += [f"## {cn}.3.3 源码坐标明细", ""]
        L += mark(
            "coords",
            [
                (
                    f"本章范围内共 {len(surface_rows)} 个公开入口，按类型顺序逐一列出入口与源码坐标；"
                    "覆盖矩阵按这份索引核对正文证据，读者也可直接按坐标跳转。"
                ),
                "",
                *[f"- {label} — {coord}" for _pkg, label, coord in surface_rows],
            ],
        )
    else:
        coord_rows = _coord_rows(pkgs_sorted)
        if coord_rows:
            L += [f"## {cn}.3.3 源码坐标明细", ""]
            L += mark(
                "coords",
                [
                    _coord_intro(coord_rows, max_rows),
                    "",
                    *table(
                        ["入口", "源码坐标"],
                        [[entry, coord] for _pkg, entry, coord in coord_rows[:max_rows]],
                    ),
                ],
            )
    unit_rows = _unit_surface_rows(pkgs_sorted)
    if unit_rows:
        L += [f"## {cn}.3.3.1 实质单元索引", ""]
        L += mark(
            "units",
            [
                (
                    f"本章公开的实质单元共 {len(unit_rows)} 个，逐项列出名称与源码坐标；"
                    "覆盖矩阵按这份索引核对单元证据。"
                ),
                "",
                *[
                    f"- `{unit}`（`{pkg}`，{kind or 'unit'}） — {coord}"
                    for pkg, unit, kind, coord in unit_rows
                ],
            ],
        )
    return L
