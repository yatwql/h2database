#!/usr/bin/env python3
"""Deterministic architecture views drawn from a chapter's source facts.

Three figures a reader can trust without opening the source: how packages depend on
each other (or, for a single package, how its units group and what it imports), which
call paths connect entry points to sinks, and how the ranked core types collaborate.
Every edge comes from the inventory rows the chapter already prints; nothing is
inferred and nothing names a book, repository or language. The output is ASCII built
from display columns, so wide CJK labels are padded to the same column budget the
diagram gate counts, and the same facts always produce the same bytes.

A view is returned as a `Figure`: its title, ASCII body, caption title and statement
row. The statement row says `示意：` because a multi-package or cross-file drawing
renders no single source range; `audit/figure_facts.py` and `audit/figure_members.py`
read that row and skip tracing it to one declaration range.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from ingest import source_model
from lib import _mdutil
from lib._asciilayout import (
    _box,
    _card,
    _fit,
    _pack_boxes,
    _pad,
    _width,
    _wrap,
    _wrapped,
)


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


FIGURE_INTROS = {
    "architecture_intro": "如图 {figure} 所示，本章 {pkgs} 个源码包按入口、核心与基础分层；图 {figure} 的箭头标注包依赖方向，作为第{num}章机制叙事的支撑图。",
    "flow_intro": "如图 {figure} 所示，{paths} 条关键入口的调用路径按起止顺序列出；图 {figure} 标出跳数与源码坐标，呼应第{num}章机制叙事中的调用链。",
    "data_model_intro": "如图 {figure} 所示，{units} 个核心类型按调用协作关系排列；图 {figure} 标注规模与公开入口数，作为第{num}章数据结构说明的支撑图。",
}

DEFAULT_WIDTH = 96
MAX_PATHS = 4
MAX_TYPES = 6
MAX_EDGES = 10
MAX_LAYER_BOXES = 4
MAX_UNIT_GROUPS = 4
MAX_EXTERNAL_BOXES = 5
SKETCH_NOTE = "（由源码清单生成，示意画法，不渲染单一源码声明）"

# Roles from `source_model.package_role` laid out top to bottom: callers above the
# packages they depend on; isolated modules last.
_LAYERS = (
    ("entry", "入口层"),
    ("core", "核心层"),
    ("foundation", "基础层"),
    ("module", "模块层"),
)


@dataclass(frozen=True)
class Figure:
    """One figure-ready block: title, ASCII body, caption title and source statement."""

    kind: str
    title: str
    caption: str
    ascii: tuple[str, ...]
    source_note: str
    stats: dict[str, int] = field(default_factory=dict)

    @property
    def has_data(self) -> bool:
        """Whether the figure draws rows from the chapter rather than an empty note."""
        return bool(self.stats.get("data"))


def _entries(packages: object) -> list[tuple[str, dict]]:
    """Normalised, sorted (package, info) rows; unreadable values become empty rows."""
    if not isinstance(packages, Mapping):
        return []
    rows = []
    for raw_name, raw_info in packages.items():
        name = str(raw_name)
        info = raw_info if isinstance(raw_info, dict) else {}
        if source_model.is_test_package(name, str(info.get("path") or "")):
            continue
        rows.append((name, info))
    return sorted(rows, key=lambda item: item[0])


def _resolve_target(target: str, packages: Mapping, source: str = "") -> tuple[str, bool]:
    return source_model.resolve_dependency(target, dict(packages), exclude=source)


def _dependency_rows(
    entries: list[tuple[str, dict]],
) -> tuple[list[tuple[str, str, int]], list[tuple[str, str, int]]]:
    """(internal project edges, external standard-library/third-party edges).

    Prefers the global dependency split the outline attached to each package
    (`internal_depends_on` / `external_depends_on`), so a chapter figure of a subset
    still shows a project-internal edge consistently; falls back to resolving the
    package map when a caller supplies raw inventory packages.
    """
    table = {name: info for name, info in entries}
    internal: list[tuple[str, str, int]] = []
    external: list[tuple[str, str, int]] = []
    for name, info in entries:
        if source_model.is_test_package(name, str(info.get("path") or "")):
            continue
        if isinstance(info.get("internal_depends_on"), Mapping) or isinstance(
            info.get("external_depends_on"), Mapping
        ):
            for key, value in (info.get("internal_depends_on") or {}).items():
                target = str(key)
                if target != name:
                    internal.append((name, target, max(0, _int(value))))
            for key, value in (info.get("external_depends_on") or {}).items():
                external.append((name, str(key), max(0, _int(value))))
            continue
        raw = info.get("depends_on")
        if not isinstance(raw, Mapping):
            continue
        for key, value in raw.items():
            target = str(key)
            resolved, is_internal = _resolve_target(target, table, name)
            if is_internal:
                target_info = table.get(resolved) or {}
                if source_model.is_test_package(resolved, str(target_info.get("path") or "")):
                    continue
            weight = max(0, _int(value))
            if is_internal and resolved != name:
                internal.append((name, resolved, weight))
            elif resolved != name:
                external.append((name, target, weight))
    internal.sort(key=lambda row: (-row[2], row[0], row[1]))
    external.sort(key=lambda row: (-row[2], row[0], row[1]))
    return internal, external


def _inbound_rows(info: dict, package: str) -> list[tuple[str, str]]:
    """(caller, label) inbound project dependencies recorded on one package."""
    rows: list[tuple[str, str]] = []
    reverse = info.get("reverse_dependencies")
    if not isinstance(reverse, (list, tuple)):
        return rows
    for item in reverse:
        label = "入向"
        if isinstance(item, Mapping):
            caller = str(item.get("name") or item.get("target") or item.get("package") or "")
            weight = _int(item.get("weight"))
            label = str(weight) if weight else label
        else:
            caller = str(item or "")
        if caller and caller != package and (caller, label) not in rows:
            rows.append((caller, label))
    return rows


def _arrow(source: str, target: str, weight: object, width: int) -> list[str]:
    return _wrap(f"  {source} ──{weight}──▶ {target}", width)


def _ranked_units(info: dict) -> list[dict]:
    """Substantive units of one package, most important first."""
    for key in ("key_classes", "classes"):
        rows = info.get(key)
        units = [dict(row) for row in (rows or []) if isinstance(row, dict) and row.get("name")]
        if not units:
            continue
        ranked = source_model.ranked_units(
            {"classes": units, "paths": list(info.get("paths") or [])}
        )
        substantive = [row for row in ranked if source_model.is_substantive_unit(row)]
        return substantive or ranked
    return []


def _unit_groups(units: list[dict]) -> list[tuple[str, list[dict]]]:
    """Group units that share a source file, keeping the largest groups first."""
    groups: dict[str, list[dict]] = {}
    for unit in units:
        rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
        label = os.path.basename(rel) if rel else str(unit.get("name") or "")
        groups.setdefault(label, []).append(unit)
    ordered = sorted(
        groups.items(),
        key=lambda item: (
            -sum(_int(unit.get("lines")) for unit in item[1]),
            item[0],
        ),
    )
    return ordered


def _source_note(title: str, width: int) -> str:
    head, tail = "<!-- 示意：", " -->"
    room = width - _width(head + tail)
    if room < 1:
        return ""
    return f"{head}{_fit(f'{title}{SKETCH_NOTE}', room)}{tail}"


def _figure(
    kind: str,
    title: str,
    caption: str,
    lines: list[str],
    width: int,
    stats: dict[str, int],
    *,
    meta: bool = True,
) -> Figure:
    body = [*lines]
    if meta:
        body.extend(_wrap("数据源：源码清单（packages / depends_on / paths）", width))
    return Figure(
        kind=kind,
        title=title,
        caption=caption,
        ascii=tuple(line.rstrip() for line in body),
        source_note=_source_note(title, width),
        stats=stats,
    )


def _file_line_count(info: dict, members: list[dict]) -> int:
    """Actual line count of the file a unit group lives in, or 0 when unknown."""
    file_lines = info.get("file_lines")
    if not isinstance(file_lines, Mapping):
        return 0
    by_base = {
        os.path.basename(str(key).replace("\\", "/")): _int(value)
        for key, value in file_lines.items()
    }
    for member in members:
        rel = str(member.get("rel") or member.get("file") or "").replace("\\", "/")
        if rel in file_lines:
            return _int(file_lines[rel])
        base = os.path.basename(rel)
        if base in by_base:
            return by_base[base]
    return 0


def _single_package_figure(
    pkg: str, info: dict, width: int, *, include_external: bool = True
) -> Figure:
    title = "内部单元分组与外部依赖" if include_external else "内部单元分组"
    caption = "展示内部单元分组与外部依赖" if include_external else "展示内部单元分组"
    lines: list[str] = _wrap(
        f"内部单元分组与外部依赖（{pkg}）：" if include_external else f"内部单元分组（{pkg}）：",
        width,
    )
    units = _ranked_units(info)
    groups = _unit_groups(units)
    lines += _pack_boxes(
        [
            _card(
                pkg,
                [
                    f"{_int(info.get('files'))} 文件 · {_int(info.get('lines')):,} 行",
                    f"{len(units)} 个单元",
                ],
                width,
                max_width=width,
            )
        ],
        width,
    )
    if groups:
        cards = []
        for label, members in groups:
            total_lines = sum(_int(unit.get("lines")) for unit in members)
            actual_lines = _file_line_count(info, members)
            size = (
                f"{actual_lines:,} 行（文件）"
                if actual_lines
                else f"{total_lines:,} 行（单元跨度）"
            )
            if len(members) == 1:
                card_lines = [
                    str(members[0]["name"]),
                    f"{size} · {source_model.public_api_count(members[0])} 公开入口",
                ]
            else:
                names = "、".join(str(unit["name"]) for unit in members)
                card_lines = [label, f"{size} · {len(members)} 单元", names]
            cards.append(card_lines)
        lines += _pack_boxes([_card(card[0], card[1:], width) for card in cards], width)
    else:
        _wrapped(lines, "（未记录到可列出的类型单元）", width)

    names = {pkg}
    internal, external = _dependency_rows([(pkg, info)])
    internal = [row for row in internal if row[0] == pkg and row[1] not in names]
    external = [row for row in external if row[0] == pkg and row[1] not in names]
    inbound = _inbound_rows(info, pkg)
    if internal:
        lines.append("")
        _wrapped(lines, f"项目内依赖（{pkg} 引用的其他源码包）：", width)
        for _source, name, weight in internal:
            lines += _arrow(pkg, name, weight, width)
    if inbound:
        lines.append("")
        _wrapped(lines, f"项目内入向依赖（依赖 {pkg} 的其他源码包）：", width)
        for caller, label in inbound:
            lines += _arrow(caller, pkg, label, width)
    if include_external:
        lines.append("")
        _wrapped(lines, f"外部依赖（{pkg} 引用的标准库/第三方包）：", width)
        if external:
            cards = [
                _card(name, [f"引用 {weight} 次"], width, max_width=26)
                for _source, name, weight in external
            ]
            lines += _pack_boxes(cards, width)
            for _source, name, weight in external:
                lines += _arrow(pkg, name, weight, width)
        else:
            _wrapped(lines, "（未记录到外部依赖）", width)
    lines.append("")
    _wrapped(
        lines,
        "读图：方块为内部单元分组与项目内/外部依赖，箭头为包依赖方向，数字是引用次数；"
        "单元按重要性与规模排序。"
        if include_external
        else "读图：方块为内部单元分组，箭头为项目内包依赖方向，数字是引用次数；"
        "外部依赖已在首次出现的章节图示中列出。",
        width,
    )
    return _figure(
        "architecture",
        title,
        caption,
        lines,
        width,
        {
            "pkgs": 1,
            "units": len(units),
            "edges": len(internal) + len(inbound) + (len(external) if include_external else 0),
            "data": 1,
        },
    )


def _multi_package_figure(
    entries: list[tuple[str, dict]], width: int, *, include_external: bool = True
) -> Figure:
    title = "模块分层与包依赖关系"
    caption = "展示模块分层与包依赖关系"
    internal, external = _dependency_rows(entries)
    known = {name for name, _info in entries}
    inbound: list[tuple[str, str, str]] = []
    for name, info in entries:
        for caller, label in _inbound_rows(info, name):
            if caller not in known and (caller, name, label) not in inbound:
                inbound.append((caller, name, label))
    fan_in = {name: 0 for name, _info in entries}
    internal_out = {name: 0 for name, _info in entries}
    for source, target, _weight in internal:
        fan_in[target] = fan_in.get(target, 0) + 1
        internal_out[source] = internal_out.get(source, 0) + 1
    layers: dict[str, list[tuple[str, dict]]] = {role: [] for role, _label in _LAYERS}
    for name, info in entries:
        role = str(info.get("role") or "")
        if role not in layers:
            role = source_model.package_role(fan_in.get(name, 0), internal_out.get(name, 0))
        layers.setdefault(role, []).append((name, info))

    lines: list[str] = _wrap("模块分层（依赖方向：入口 → 核心 → 基础）：", width)
    for role, label in _LAYERS:
        members = layers.get(role) or []
        if not members:
            continue
        members.sort(key=lambda item: (-_int(item[1].get("lines")), item[0]))
        _wrapped(lines, f"{label}（{len(members)}）", width)
        cards = [
            _card(name, [f"{_int(info.get('files'))} 文件 · {_int(info.get('lines')):,} 行"], width)
            for name, info in members
        ]
        lines += _pack_boxes(cards, width)

    lines.append("")
    _wrapped(lines, "项目内包依赖（箭头指向被依赖方，数字为引用次数）：", width)
    if internal:
        for source, target, weight in internal:
            lines += _arrow(source, target, weight, width)
    else:
        _wrapped(lines, "（未记录到项目内包间依赖）", width)
    if inbound:
        _wrapped(lines, "项目内入向依赖（本章外的项目内调用方）：", width)
        for caller, target, label in inbound:
            lines += _arrow(caller, target, label, width)
    if include_external and external:
        _wrapped(lines, "外部依赖（标准库/第三方，按引用次数列出）：", width)
        for source, target, weight in external:
            lines += _arrow(source, target, weight, width)
    lines.append("")
    _wrapped(
        lines,
        "读图：方块为源码包（文件数、行数），自上而下按入口、核心、基础与模块分层，"
        "箭头为项目内包依赖方向，数字是引用次数；外部依赖单列。",
        width,
    )
    return _figure(
        "architecture",
        title,
        caption,
        lines,
        width,
        {
            "pkgs": len(entries),
            "edges": len(internal) + len(inbound) + (len(external) if include_external else 0),
            "data": 1,
        },
    )


def architecture_figure(
    packages: object, *, width: int = DEFAULT_WIDTH, include_external: bool = True
) -> Figure:
    """System/module dependency diagram for the chapter's packages.

    Multi-package chapters get layered boxes with dependency arrows; a single-package
    chapter gets its internal unit groups plus external dependency boxes. An empty
    mapping yields a figure that says so, never an exception.
    """
    width = max(1, int(width))
    entries = _entries(packages)
    if not entries:
        title = "模块分层与包依赖关系"
        lines = [
            *_wrap("模块分层与包依赖：", width),
            *_wrap("（没有可分析的源码包）", width),
            *_wrap("读图：本图需要源码清单中的包与依赖记录。", width),
        ]
        return _figure(
            "architecture",
            title,
            "展示模块分层与包依赖关系",
            lines,
            width,
            {"pkgs": 0, "edges": 0, "data": 0},
        )
    if len(entries) == 1:
        return _single_package_figure(
            entries[0][0], entries[0][1], width, include_external=include_external
        )
    return _multi_package_figure(entries, width, include_external=include_external)


def _is_test_path(rel: object) -> bool:
    path = str(rel or "").replace("\\", "/")
    if not path:
        return False
    return source_model.is_test_unit({"file": os.path.basename(path), "rel": path})


def _anchor(rel: object, line: object) -> str:
    path = str(rel or "").replace("\\", "/")
    if not path:
        return ""
    lineno = _int(line)
    return f"{path}:{lineno}" if lineno > 0 else path


def _path_rows(entries: list[tuple[str, dict]]) -> list[dict]:
    rows: list[dict] = []
    for package, info in entries:
        paths = info.get("paths")
        if not isinstance(paths, list):
            continue
        for path in paths:
            if not isinstance(path, dict):
                continue
            entry = str(path.get("entry") or "").strip()
            sink = str(path.get("sink") or "").strip()
            if not entry or not sink:
                continue
            if _is_test_path(path.get("entry_rel")) or _is_test_path(path.get("sink_rel")):
                continue
            if str(path.get("broken_at") or "").strip():
                continue
            rows.append(
                {
                    "package": package,
                    "entry": entry,
                    "sink": sink,
                    "entry_anchor": _anchor(path.get("entry_rel"), path.get("entry_line")),
                    "sink_anchor": _anchor(path.get("sink_rel"), path.get("sink_line")),
                    "hops": max(0, _int(path.get("hops"))),
                }
            )
    return rows


def _representative_paths(rows: list[dict], limit: int) -> list[dict]:
    by_entry: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        by_entry.setdefault((row["entry"], row["entry_anchor"]), []).append(row)
    chosen: list[dict] = []
    for group in by_entry.values():
        group.sort(key=lambda row: (-(row["hops"] or 0), row["sink"], row["sink_anchor"]))
        chosen.append(group[0])
    chosen.sort(
        key=lambda row: (
            -(row["hops"] or 0),
            row["entry"],
            row["sink"],
            row["entry_anchor"],
            row["sink_anchor"],
        )
    )
    return chosen[: max(0, limit)]


def _path_row(entry_lines: list[str], sink_lines: list[str], hops: int, width: int) -> list[str]:
    if width < 48:
        left = _box(entry_lines, width)
        right = _box(sink_lines, width)
        label = f"{hops} 跳" if hops > 0 else "调用"
        connector = [
            _fit(f"      │ {label}", width),
            _fit("      ▼", width),
        ]
        return [*left, *connector, *right]
    arrow_text = f"──{hops}跳▶" if hops > 0 else "──▶"
    gap = max(6, min(10, _width(arrow_text) + 2))
    box_width = max(8, (width - gap) // 2)
    left = _box(entry_lines, box_width)
    right = _box(sink_lines, box_width)
    arrow = _pad(_fit(arrow_text, gap), gap)
    blank = " " * gap
    middle = len(left) // 2
    out: list[str] = []
    for index in range(max(len(left), len(right))):
        left_row = left[index] if index < len(left) else " " * box_width
        right_row = right[index] if index < len(right) else " " * box_width
        separator = arrow if index == middle else blank
        out.append(_fit(left_row + separator + right_row, width))
    return out


def call_flow_figure(
    packages: object, *, width: int = DEFAULT_WIDTH, max_paths: int = MAX_PATHS
) -> Figure:
    """Key call-flow paths from top entry points to their sinks, with coordinates."""
    width = max(1, int(width))
    entries = _entries(packages)
    rows = _path_rows(entries)
    title = "关键入口的调用路径"
    caption = "展示关键入口的调用路径"
    if not rows:
        lines = [
            *_wrap("关键入口的调用路径（入口 → 落点）：", width),
            *_wrap("（本章未记录到可解析的生产调用路径）", width),
            *_wrap(
                "读图：每条路径从入口（左）指向落点（右），箭头标注调用跳数，框内第二行为源码坐标。",
                width,
            ),
        ]
        return _figure(
            "call-flow",
            title,
            caption,
            lines,
            width,
            {"paths": 0, "nodes": 0, "data": 0},
        )
    selected = _representative_paths(rows, max_paths)
    lines: list[str] = _wrap("关键入口的调用路径（入口 → 落点）：", width)
    for index, row in enumerate(selected):
        if index:
            lines.append("")
        entry_anchor = row["entry_anchor"] or "（无源码坐标）"
        sink_anchor = row["sink_anchor"] or "（无源码坐标）"
        lines += _path_row(
            [row["entry"], entry_anchor],
            [row["sink"], sink_anchor],
            int(row["hops"]),
            width,
        )
    lines.append("")
    _wrapped(
        lines,
        "读图：每条路径从入口（左）指向落点（右），箭头标注调用跳数，框内第二行为源码坐标；"
        "只取生产代码中的代表性路径。",
        width,
    )
    return _figure(
        "call-flow",
        title,
        caption,
        lines,
        width,
        {"paths": len(selected), "nodes": len(entries), "data": 1},
    )


def _unit_edges(
    entries: list[tuple[str, dict]],
    units_by_package: dict[str, list[dict]],
) -> dict[tuple[str, str, str], int]:
    edges: dict[tuple[str, str, str], int] = {}
    for package, info in entries:
        units = units_by_package.get(package) or []
        names = {str(unit.get("name") or "") for unit in units}
        for entry, sink in source_model.path_unit_edges(info, units):
            if entry in names and sink in names and entry != sink:
                key = (package, entry, sink)
                edges[key] = edges.get(key, 0) + 1
    return edges


def data_model_figure(
    packages: object, *, width: int = DEFAULT_WIDTH, max_types: int = MAX_TYPES
) -> Figure:
    """Core types (ranked substantive units) and the call edges that connect them."""
    width = max(1, int(width))
    entries = _entries(packages)
    title = "核心类型与调用协作"
    caption = "展示核心类型与调用协作关系"
    units_by_package = {package: _ranked_units(info) for package, info in entries}
    ranked: list[tuple[str, dict]] = []
    for package in sorted(units_by_package):
        for unit in units_by_package[package]:
            ranked.append((package, unit))
    ranked.sort(
        key=lambda item: (
            -float(item[1].get("importance") or 0),
            -_int(item[1].get("lines")),
            str(item[1].get("name") or ""),
            item[0],
        )
    )
    typed = [item for item in ranked if source_model.unit_kind(item[1]) in ("type", "unknown")]
    pool = typed if len(typed) >= 2 else ranked
    edges = _unit_edges(entries, units_by_package)
    edge_rows = sorted(
        ((count, package, entry, sink) for (package, entry, sink), count in edges.items()),
        key=lambda row: (-row[0], row[1], row[2], row[3]),
    )

    selected: list[tuple[str, dict]] = []
    seen: set[tuple[str, str]] = set()

    def add(pair: tuple[str, dict]) -> None:
        key = (pair[0], str(pair[1].get("name") or ""))
        if key in seen or len(selected) >= max_types:
            return
        seen.add(key)
        selected.append(pair)

    def within(items: list[tuple[str, dict]]) -> list[tuple[int, str, str, str]]:
        keys = {(package, str(unit.get("name") or "")) for package, unit in items}
        return [row for row in edge_rows if (row[1], row[2]) in keys and (row[1], row[3]) in keys]

    for pair in pool:
        add(pair)
        if len(selected) >= max_types:
            break
    if edge_rows and not within(selected):
        endpoints: list[tuple[str, dict]] = []
        lookup = {
            (package, str(unit.get("name") or "")): (package, unit) for package, unit in ranked
        }
        endpoint_keys: list[tuple[str, str]] = []
        for _count, package, entry, sink in edge_rows:
            for name in (entry, sink):
                key = (package, name)
                if key in lookup and key not in endpoint_keys:
                    endpoint_keys.append(key)
        for key in endpoint_keys[:max_types]:
            endpoints.append(lookup[key])
        selected = []
        seen = set()
        for pair in endpoints:
            add(pair)
        for pair in pool:
            add(pair)

    labels: dict[tuple[str, str], str] = {}
    name_counts: dict[str, int] = {}
    for _package, unit in selected:
        name = str(unit.get("name") or "")
        name_counts[name] = name_counts.get(name, 0) + 1
    for package, unit in selected:
        name = str(unit.get("name") or "")
        labels[(package, name)] = f"{package}@{name}" if name_counts.get(name, 0) > 1 else name

    lines: list[str] = _wrap(f"核心类型与调用协作（前 {len(selected)} 个单元）：", width)
    if selected:
        cards = []
        for package, unit in selected:
            name = str(unit.get("name") or "")
            detail = (
                f"{_int(unit.get('lines')):,} 行 · {source_model.public_api_count(unit)} 公开入口"
            )
            cards.append(_card(labels[(package, name)], [detail], width, max_width=32))
        lines += _pack_boxes(cards, width)
    else:
        _wrapped(lines, "（本章未记录到类型单元）", width)

    lines.append("")
    _wrapped(lines, "类型协作（箭头指向被调用方，数字为调用路径条数）：", width)
    shown_edges = within(selected)
    if shown_edges:
        for count, package, entry, sink in shown_edges[:MAX_EDGES]:
            source = labels[(package, entry)]
            target = labels[(package, sink)]
            lines += _wrap(f"  {source} ──{count}──▶ {target}", width)
    else:
        _wrapped(
            lines,
            "（所选单元之间未记录直接调用边；跨单元路径见调用路径图表）",
            width,
        )
    lines.append("")
    _wrapped(
        lines,
        "读图：方块为核心类型（行数与公开入口数），箭头为调用协作方向，数字为调用路径条数；"
        "按重要性取前若干实质单元。",
        width,
    )
    return _figure(
        "data-model",
        title,
        caption,
        lines,
        width,
        {"units": len(selected), "edges": len(shown_edges), "data": 1 if selected else 0},
    )


def figures(packages: object, *, width: int = DEFAULT_WIDTH) -> dict[str, Figure]:
    """All three chapter figures in reading order, keyed by block kind."""
    return {
        "architecture": architecture_figure(packages, width=width),
        "data-model": data_model_figure(packages, width=width),
        "call-flow": call_flow_figure(packages, width=width),
    }


def _overview_packages(overview: object) -> dict:
    """The package mapping inside an outline overview, or {} when it has none."""
    if not isinstance(overview, Mapping):
        return {}
    packages = overview.get("packages")
    return dict(packages) if isinstance(packages, Mapping) else {}


def overview_figures(overview: object, *, width: int = DEFAULT_WIDTH) -> dict[str, Figure]:
    """Whole-book architecture views drawn from an outline overview's packages."""
    return figures(_overview_packages(overview), width=width)


def _unit_anchor(unit: Mapping) -> str:
    rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    decl_line = _int(unit.get("line"))
    if decl_line > 0:
        return _anchor(rel, decl_line)
    raw_api_lines = unit.get("api_lines")
    api_lines: dict = dict(raw_api_lines) if isinstance(raw_api_lines, Mapping) else {}
    line = 0
    for name in unit.get("api") or []:
        candidate = _int(api_lines.get(str(name)))
        if candidate > 0:
            line = candidate
            break
    if not line and api_lines:
        line = _int(next(iter(api_lines.values()), 0))
    return _anchor(rel, line)


def _theme_text(counts: object) -> str:
    if not isinstance(counts, Mapping) or not counts:
        return ""
    parts = [
        f"{label} {int(count)} 条"
        for label, count in sorted(counts.items(), key=lambda item: (-_int(item[1]), str(item[0])))
        if _int(count)
    ]
    return "（" + "、".join(parts) + "）" if parts else ""


def _example_coordinate(row: object) -> str:
    if not isinstance(row, Mapping):
        return ""
    return _anchor(row.get("rel"), row.get("line"))


def highlights_lines(
    overview: object, *, width: int = DEFAULT_WIDTH, current_chapter: int = 0
) -> list[str]:
    """Book-level architecture highlights: central packages/types and risk themes."""
    width = max(1, int(width))
    packages = _overview_packages(overview)
    entries = _entries(packages)
    units = []
    paths = []
    if isinstance(overview, Mapping):
        raw_units = overview.get("units")
        if isinstance(raw_units, list):
            units = [row for row in raw_units if isinstance(row, Mapping)]
        raw_paths = overview.get("paths")
        if isinstance(raw_paths, list):
            paths = [row for row in raw_paths if isinstance(row, Mapping)]
    if not units:
        for package, info in entries:
            for unit in _ranked_units(info):
                units.append({**unit, "package": package})
    units.sort(
        key=lambda unit: (
            -float(unit.get("importance") or 0.0),
            -_int(unit.get("lines")),
            str(unit.get("name") or ""),
            str(unit.get("package") or ""),
        )
    )
    if not paths:
        paths = _representative_paths(_path_rows(entries), 3)
    paths.sort(
        key=lambda row: (
            _int(row.get("hops")),
            str(row.get("entry") or ""),
            str(row.get("sink") or ""),
            str(row.get("entry_rel") or ""),
            _int(row.get("entry_line")),
        )
    )
    if not entries and not units:
        return _wrap("全书暂无可汇总的架构要点。", width)

    lines: list[str] = []
    if entries:
        ranked = sorted(
            entries,
            key=lambda item: (
                -float(item[1].get("importance") or 0.0),
                -_int(item[1].get("lines")),
                item[0],
            ),
        )
        for name, info in ranked[:3]:
            role = source_model.role_label(info.get("role"))
            files = _int(info.get("files"))
            lines.extend(
                _wrap(
                    f"- **核心包**：`{name}`（{role}，{files} 文件、"
                    f"{_int(info.get('lines')):,} 行）",
                    width,
                )
            )
    if units:
        duplicate = _duplicate_names(units)
        for unit in units[:3]:
            name = str(unit.get("name") or "")
            package = str(unit.get("package") or "")
            label = f"{package}@{name}" if package and duplicate else name
            anchor = _unit_anchor(unit) or "无坐标"
            chapters = [
                _int(item) for item in (unit.get("chapters") or [unit.get("chapter")]) if _int(item)
            ]
            others = (
                [item for item in chapters if item != current_chapter]
                if current_chapter
                else chapters
            )
            if others:
                refs = "、".join(str(item) for item in others[:4])
                signpost = f"，第{refs}章"
            else:
                signpost = ""
            lines.extend(
                _wrap(
                    f"- **核心类型**：`{label}`（`{anchor}`{signpost}，"
                    f"{_int(unit.get('lines')):,} 行、{source_model.public_api_count(unit)} 个公开入口）",
                    width,
                )
            )
    if paths:
        for row in paths[:3]:
            entry_anchor = _anchor(row.get("entry_rel"), row.get("entry_line"))
            sink_anchor = _anchor(row.get("sink_rel"), row.get("sink_line"))
            entry_chs = [
                _int(item)
                for item in (row.get("entry_chapters") or [row.get("entry_chapter")])
                if _int(item)
            ]
            sink_chs = [
                _int(item)
                for item in (row.get("sink_chapters") or [row.get("sink_chapter")])
                if _int(item)
            ]
            entry_others = (
                [item for item in entry_chs if item != current_chapter]
                if current_chapter
                else entry_chs
            )
            sink_others = (
                [item for item in sink_chs if item != current_chapter]
                if current_chapter
                else sink_chs
            )
            entry_note = (
                f"，第{'、'.join(str(item) for item in entry_others[:4])}章" if entry_others else ""
            )
            sink_note = (
                f"，第{'、'.join(str(item) for item in sink_others[:4])}章" if sink_others else ""
            )
            lines.extend(
                _wrap(
                    f"- **调用主线**：`{row.get('entry')}`（`{entry_anchor or '无坐标'}`{entry_note}）→ "
                    f"`{row.get('sink')}`（`{sink_anchor or '无坐标'}`{sink_note}，"
                    f"{_int(row.get('hops'))} 跳）",
                    width,
                )
            )

    invariant_count = _int(overview.get("invariant_count")) if isinstance(overview, Mapping) else 0
    invariant_kinds = overview.get("invariant_kinds") if isinstance(overview, Mapping) else {}
    invariant_examples = overview.get("invariant_examples") if isinstance(overview, Mapping) else []
    if invariant_count:
        example = _example_coordinate((invariant_examples or [None])[0])
        tail = f"；例 `{example}`" if example else ""
        lines.extend(
            _wrap(
                f"- **不变量主题**：共 {invariant_count} 条{_theme_text(invariant_kinds)}{tail}。",
                width,
            )
        )
    else:
        lines.extend(_wrap("- **不变量主题**：源码清单未记录不变量。", width))
    failure_count = _int(overview.get("failure_count")) if isinstance(overview, Mapping) else 0
    failure_modes = overview.get("failure_modes") if isinstance(overview, Mapping) else {}
    failure_examples = overview.get("failure_examples") if isinstance(overview, Mapping) else []
    if failure_count:
        example = _example_coordinate((failure_examples or [None])[0])
        tail = f"；例 `{example}`" if example else ""
        lines.extend(
            _wrap(
                f"- **失败入口主题**：共 {failure_count} 条{_theme_text(failure_modes)}{tail}。",
                width,
            )
        )
    else:
        lines.extend(_wrap("- **失败入口主题**：源码清单未记录失败入口。", width))
    return lines


def _duplicate_names(units: list[Mapping]) -> bool:
    names = [str(unit.get("name") or "") for unit in units]
    return len(names) != len(set(names))


def block_lines(
    fig: Figure, *, chapter: int, number: int, lead: str = "", namespace: str = ""
) -> list[str]:
    """Figure-ready markdown lines: citation lead, caption, fenced drawing, source row."""
    figure_id = f"{chapter}-{number}"
    frame = namespace or f"ch{chapter}"
    citation = lead.strip() or f"如图 {figure_id} 所示，{fig.title}。"
    lines = [
        citation,
        "",
        f"**图 {figure_id}: {fig.caption}**",
        "",
        "```text",
        _mdutil.fence_mark(frame, figure_id),
        *fig.ascii,
    ]
    if fig.source_note:
        lines.append(fig.source_note)
    lines.append("```")
    return lines
