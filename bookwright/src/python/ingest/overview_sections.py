"""Whole-book architecture overview rendered into the first chapter.

The chapter generator already draws chapter-local views from the inventory. This
module draws the whole-book views from the outline's `overview` projection: module
responsibility table, book-wide dependency/layer diagram, global core-type and call-flow
diagrams, and the architecture highlights. Everything is table/diagram assembly over
facts `outline.py` already derived; no book, repository or language is named here.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from ingest import source_model

OVERVIEW_INTRO = (
    "全书共 {pkgs} 个包、{files} 个文件、{lines} 行实现；下表按重要性列出各包职责与分层角色。"
)
OVERVIEW_ARCHITECTURE_INTRO = (
    "如图 {figure} 所示，全书的 {pkgs} 个源码包按入口、核心与基础分层，箭头标注包依赖方向。"
)
OVERVIEW_DATA_MODEL_INTRO = (
    "如图 {figure} 所示，全书 {units} 个核心类型按调用协作关系排列，标注规模与公开入口数。"
)
OVERVIEW_FLOW_INTRO = (
    "如图 {figure} 所示，全书 {paths} 条代表性生产调用路径按起止顺序列出，箭头标注跳数与源码坐标。"
)
FIGURE_INTROS = {
    "overview_architecture_intro": OVERVIEW_ARCHITECTURE_INTRO,
    "overview_data_model_intro": OVERVIEW_DATA_MODEL_INTRO,
    "overview_flow_intro": OVERVIEW_FLOW_INTRO,
}


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _entries(overview: Mapping) -> list[tuple[str, dict]]:
    packages = overview.get("packages")
    if not isinstance(packages, Mapping):
        return []
    rows = []
    for raw_name, raw_info in packages.items():
        name = str(raw_name)
        info = raw_info if isinstance(raw_info, dict) else {}
        if source_model.is_test_package(name, str(info.get("path") or "")):
            continue
        rows.append((name, info))
    return sorted(
        rows,
        key=lambda item: (
            -float(item[1].get("importance") or 0.0),
            -_int(item[1].get("lines")),
            item[0],
        ),
    )


def _responsibility_rows(entries: list[tuple[str, dict]]) -> list[list[str]]:
    rows = []
    for name, info in entries:
        role = source_model.role_label(info.get("role"))
        internal = info.get("internal_depends_on")
        external = info.get("external_depends_on")
        if isinstance(internal, Mapping) or isinstance(external, Mapping):
            internal_count = len(internal or {})
            external_count = len(external or {})
        else:
            raw_deps = info.get("depends_on")
            deps: dict = dict(raw_deps) if isinstance(raw_deps, Mapping) else {}
            internal_count = 0
            external_count = len(deps)
        rows.append(
            [
                f"`{name}`",
                role,
                str(_int(info.get("files"))),
                f"{_int(info.get('lines')):,}",
                str(internal_count),
                str(external_count),
                str(info.get("summary") or "—"),
            ]
        )
    return rows


def render_overview(
    cn: int,
    number: int,
    overview: object,
    *,
    tpl: Callable[..., str],
    mark: Callable[[str, list[str]], list[str]],
    table: Callable[[list[str], list[list[str]]], list[str]],
    figure_block: Callable[[object, str, str], list[str]],
    width: int = 96,
    max_packages: int = 12,
) -> list[str]:
    """One numbered section with the book-level generated blocks, or [] without input."""
    if not isinstance(overview, Mapping):
        return []
    entries = _entries(overview)
    heading = f"## {cn}.{number} 全书架构总览"
    if not entries:
        return [
            heading,
            "",
            *mark("overview-packages", ["全书暂无可汇总的源码包。"]),
            "",
        ]
    pkgs = _int(overview.get("package_count"), len(entries))
    total_lines = _int(overview.get("total_lines"))
    total_files = _int(overview.get("total_files"))
    facts = {
        "pkgs": pkgs,
        "files": total_files,
        "lines": f"{total_lines:,}",
        "packages": "、".join(f"`{name}`" for name, _info in entries[:3]),
    }
    out = [
        heading,
        "",
        tpl("overview_intro", OVERVIEW_INTRO, **facts),
        "",
    ]

    rows = _responsibility_rows(entries)
    shown = rows[: max(1, int(max_packages))]
    table_lines = [
        "**模块责任表**",
        "",
        *(table(["包", "分层", "文件", "行数", "项目内依赖", "外部依赖", "职责"], shown)),
    ]
    if len(rows) > len(shown):
        remaining = entries[len(shown) :]
        labels: list[str] = []
        used = 0
        for name, _info in remaining:
            label = f"`{name}`"
            if labels and used + len(label) + 1 > 140:
                break
            labels.append(label)
            used += len(label) + 1
        suffix = f" 等 {len(remaining)} 个" if len(remaining) > len(labels) else ""
        table_lines += [
            "",
            f"其余 {len(rows) - len(shown)} 个包规模较小：{'、'.join(labels)}{suffix}。",
        ]
    out += mark("overview-packages", table_lines)

    packages = {name: info for name, info in entries}
    figures = (
        ("overview-architecture-map", "architecture", "overview_architecture_intro"),
        ("overview-data-model", "data-model", "overview_data_model_intro"),
        ("overview-call-flow", "call-flow", "overview_flow_intro"),
    )
    from ingest import architecture  # noqa: PLC0415 - keeps the module import graph one-way

    views = architecture.figures(packages, width=width)
    for block, kind, template_key in figures:
        figure = views.get(kind)
        if figure is None:
            continue
        out += figure_block(figure, block, template_key)

    highlights = architecture.highlights_lines(overview, width=width, current_chapter=cn)
    if highlights:
        out += mark("overview-highlights", ["**架构要点**", "", *highlights])
    return out
