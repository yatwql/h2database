#!/usr/bin/env python3
"""Render a structured chapter draft with deterministic model blocks."""

from __future__ import annotations

import os
import sys
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest.chapter_author_context import _clip, _int, _normalise_path
from lib import _config


def _md_cell(value: object) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def _has_cjk(text: object) -> bool:
    value = str(text or "")
    return any("\u4e00" <= char <= "\u9fff" for char in value)


def _md_table(headers: list[str], rows: list[list[object]]) -> list[str]:
    if not rows:
        return []
    lines = [
        "| " + " | ".join(_md_cell(item) for item in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_md_cell(item) for item in row) + " |")
    return lines


def _figure_lead(cn: int, number: int, caption: str) -> str:
    if number == 1:
        return (
            f"如图 {cn}-{number} 所示，{caption}；箭头为调用方→被调方，"
            "括号内为示例坐标，系统地图只画到文件级协作方向。"
        )
    if number == 2:
        return (
            f"如图 {cn}-{number} 所示，{caption}；箭头区分字段类型边与可证方法调用点，"
            "经本类型直接字段转调的调用归并到字段边，图中只列指针/map/slice/func 与核心类型引用字段，"
            "不绘制 bool/int 等标量字段，字段与入口数量按核心类型清单口径统计；"
            "卡片行数为实现行口径，跨核心单元的方法引用见调用路径样本。"
        )
    return (
        f"如图 {cn}-{number} 所示，{caption}；主干按源码顺序列出，"
        "入口拦截与主干条件/失败分支分列，失败分支与非失败条件分支按各自条件区分，"
        "panic 出口单列计数，各调用点坐标已标出；步骤行内的实参求值不是独立主干步骤，"
        "不计入主干步序（求值可能的副作用计入所属步骤），失败返回与 panic 出口可与失败路径表对照。"
    )


def _append_failure_exits(lines: list[str], facts: dict, number: int) -> list[str]:
    failures = [row for row in facts.get("failures") or [] if isinstance(row, dict)]
    if number != 3 or not failures:
        return lines
    extra = ["失败出口与断言（与失败路径表对应）："]
    for row in failures[:8]:
        reason = _clip(row.get("reason") or row.get("type") or "失败出口", 70)
        extra.append(f"  ├─ {reason}（{row.get('anchor') or ''}）")
    if lines and lines[-1].strip() == "```":
        return [*lines[:-1], *extra, lines[-1]]
    return [*lines, *extra]


def _figure_overrides(draft: dict | None) -> dict[str, dict]:
    rows = (draft or {}).get("figure_notes")
    if not isinstance(rows, list):
        return {}
    mapping: dict[str, dict] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        kind = str(row.get("kind") or "").strip()
        if kind:
            mapping[kind] = row
    return mapping


def _apply_figure_override(
    figure: Any, override: dict | None, cn: int, number: int
) -> tuple[Any, str]:
    from dataclasses import replace

    if not override:
        caption = str(getattr(figure, "caption", ""))
        return figure, _figure_lead(cn, number, caption)
    updates = {}
    if str(override.get("title") or "").strip():
        updates["title"] = str(override["title"]).strip()
    if str(override.get("caption") or "").strip():
        updates["caption"] = str(override["caption"]).strip()
    if updates:
        figure = replace(figure, **updates)
    caption = str(getattr(figure, "caption", ""))
    lead = str(override.get("lead") or "").strip() or _figure_lead(cn, number, caption)
    return figure, lead


def _figure_blocks(context: dict, draft: dict | None = None) -> list[str]:
    from ingest import architecture, narrative_figures

    packages = context.get("packages") or {}
    if not isinstance(packages, dict) or not packages:
        return []
    chapter = context.get("chapter") or {}
    cn = _int(chapter.get("number"), 1)
    facts = context.get("facts") or {}
    try:
        width = int((_config.THRESHOLDS or {}).get("ascii_max_cols", 100))
    except (TypeError, ValueError):
        width = 100
    builders = (
        lambda: narrative_figures.architecture_figure(
            packages,
            width=width,
            include_external=True,
            paths=facts.get("paths") or None,
            invariants=facts.get("invariants") or None,
            failures=facts.get("failures") or None,
        ),
        lambda: narrative_figures.data_model_figure(
            packages,
            width=width,
            paths=facts.get("paths") or None,
            invariants=facts.get("invariants") or None,
            failures=facts.get("failures") or None,
        ),
        lambda: narrative_figures.call_flow_figure(
            packages,
            width=width,
            paths=facts.get("paths") or None,
            invariants=facts.get("invariants") or None,
            failures=facts.get("failures") or None,
        ),
    )
    blocks: list[str] = []
    number = 0
    overrides = _figure_overrides(draft)
    for build in builders:
        try:
            figure = build()
        except Exception:
            continue
        if not getattr(figure, "has_data", False):
            continue
        number += 1
        kind = str(getattr(figure, "kind", ""))
        override = overrides.get(kind) or overrides.get(kind.replace("-", "_"))
        figure, lead = _apply_figure_override(figure, override, cn, number)
        lines = architecture.block_lines(
            figure, chapter=cn, number=number, lead=lead, namespace=f"ch-{cn}"
        )
        lines = _append_failure_exits(lines, facts, number)
        blocks.extend([*lines, ""])
    return blocks


def _field_table(context: dict) -> list[str]:
    packages = context.get("packages") or {}
    rows: list[list[object]] = []
    for info in packages.values() if isinstance(packages, dict) else []:
        if not isinstance(info, dict):
            continue
        for unit in info.get("key_classes") or info.get("classes") or []:
            if not isinstance(unit, dict) or not unit.get("name"):
                continue
            rel = _normalise_path(unit.get("rel") or unit.get("file") or "")
            for field in unit.get("fields") or []:
                if not isinstance(field, dict) or not field.get("name"):
                    continue
                line = _int(field.get("line"))
                anchor = str(field.get("anchor") or (f"{rel}:{line}" if rel and line > 0 else ""))
                rows.append(
                    [
                        unit.get("name"),
                        field.get("name"),
                        field.get("type"),
                        anchor,
                        _clip(field.get("comment") or "", 80),
                    ]
                )
                if len(rows) >= 32:
                    break
            if len(rows) >= 32:
                break
        if len(rows) >= 32:
            break
    if rows:
        if any(_has_cjk(row[4]) for row in rows):
            return _md_table(["类型", "字段", "声明", "坐标", "说明"], rows)
        return _md_table(["类型", "字段", "声明", "坐标"], [row[:4] for row in rows])
    units = (context.get("facts") or {}).get("units") or []
    fallback_rows = [
        [
            row.get("name"),
            row.get("kind"),
            row.get("lines"),
            row.get("public_api"),
            row.get("anchor"),
            _clip(row.get("summary") or "", 80),
        ]
        for row in units
        if isinstance(row, dict)
    ]
    if any(_has_cjk(row[5]) for row in fallback_rows):
        return _md_table(["单元", "种类", "行数", "公开入口", "坐标", "职责"], fallback_rows)
    return _md_table(
        ["单元", "种类", "行数", "公开入口", "坐标"], [row[:5] for row in fallback_rows]
    )


def _api_table(context: dict) -> list[str]:
    packages = context.get("packages") or {}
    rows: list[list[object]] = []
    for pkg, info in packages.items() if isinstance(packages, dict) else []:
        if not isinstance(info, dict):
            continue
        for row in info.get("api_surface") or []:
            if not isinstance(row, dict) or not row.get("api"):
                continue
            rel = _normalise_path(row.get("rel") or row.get("file") or "")
            line = _int(row.get("line"))
            anchor = f"{rel}:{line}" if rel and line > 0 else ""
            rows.append(
                [
                    row.get("unit") or pkg,
                    row.get("api"),
                    anchor,
                    _clip(row.get("summary") or "", 90),
                ]
            )
            if len(rows) >= 28:
                break
        if len(rows) >= 28:
            break
    if any(_has_cjk(row[3]) for row in rows):
        return _md_table(["单元", "公开入口", "坐标", "职责"], rows)
    return _md_table(["单元", "公开入口", "坐标"], [row[:3] for row in rows])


def _behavior_lines(context: dict) -> list[str]:
    """Deterministic behavior/boundary coverage for non-core public entries."""
    from ingest import design_behavior

    packages = context.get("packages") or {}
    paragraphs: list[str] = []
    for info in packages.values() if isinstance(packages, dict) else []:
        if not isinstance(info, dict):
            continue
        for unit in info.get("key_classes") or info.get("classes") or []:
            if not isinstance(unit, dict):
                continue
            if len(unit.get("api") or []) <= 1:
                continue
            try:
                text = design_behavior.entry_behavior_paragraph(unit, info)
            except Exception:
                text = ""
            if text:
                paragraphs.append(text)
    if not paragraphs:
        return []
    lines = ["### 其余公开入口行为", ""]
    for paragraph in paragraphs:
        lines += [paragraph, ""]
    return lines


def _risk_tables(context: dict) -> list[str]:
    facts = context.get("facts") or {}
    lines: list[str] = []
    failures = facts.get("failures") or []
    failure_rows = [
        [row.get("type") or row.get("mode"), _clip(row.get("reason") or "", 90), row.get("anchor")]
        for row in failures
        if isinstance(row, dict)
    ]
    if failure_rows:
        lines += ["### 失败路径", "", *_md_table(["类型", "入口或原因", "坐标"], failure_rows), ""]
    invariants = facts.get("invariants") or []
    invariant_rows = [
        [row.get("kind"), _clip(row.get("text") or "", 120), row.get("anchor")]
        for row in invariants
        if isinstance(row, dict)
    ]
    if invariant_rows:
        lines += ["### 不变量", "", *_md_table(["来源", "约束", "坐标"], invariant_rows), ""]
    paths = facts.get("paths") or []
    path_rows: list[list[object]] = [
        [
            str(row.get("entry") or ""),
            str(row.get("entry_anchor") or ""),
            str(row.get("sink") or ""),
            str(row.get("sink_anchor") or ""),
            row.get("hops"),
        ]
        for row in paths
        if isinstance(row, dict)
    ]
    if path_rows:
        lines += [
            "### 调用路径样本",
            "",
            *_md_table(["入口", "入口坐标", "落点", "落点坐标", "跳数"], path_rows),
            "",
        ]
    return lines


def _declared_units(packages: object) -> list[dict]:
    declared: list[dict] = []
    for info in packages.values() if isinstance(packages, dict) else []:
        if not isinstance(info, dict):
            continue
        for unit in info.get("key_classes") or info.get("classes") or []:
            if not isinstance(unit, dict) or not unit.get("name"):
                continue
            rel = _normalise_path(unit.get("rel") or unit.get("file") or "")
            line = _int(unit.get("line") or unit.get("start_line"))
            anchor = f"{rel}:{line}" if rel and line > 0 else ""
            if anchor:
                declared.append({"name": str(unit.get("name")), "anchor": anchor})
    return declared


def _first_api_rows(packages: object) -> list[dict]:
    rows: list[dict] = []
    for info in packages.values() if isinstance(packages, dict) else []:
        if not isinstance(info, dict):
            continue
        for row in info.get("api_surface") or []:
            if isinstance(row, dict) and row.get("api"):
                rows.append(row)
                break
        if rows:
            break
    return rows


def _exercise_constraint_lines(
    cn: int,
    fact_no: int,
    inv: dict,
    first_failure: dict,
    units: list[dict],
    paths: list[dict],
) -> list[str]:
    inv_text = _clip(inv.get("text") or units[0].get("summary") if units else "约束", 80)
    inv_anchor = inv.get("anchor") or (units[0].get("anchor") if units else "")
    fail_reason = _clip(first_failure.get("reason") or "失败出口", 50)
    fail_anchor = first_failure.get("anchor") or inv_anchor
    lines = [
        f"**1. 🟢★ 围绕 `{inv_anchor}` 的「{inv_text}」与 `{fail_anchor}` 的「{fail_reason}」：指出哪条入口或失败分支维护该约束，破坏时会出现什么后果。**",
        "",
        f"> 提示：对照 §{cn}.{fact_no} 的不变量表与失败路径表，核对 `{inv_anchor}`、`{fail_anchor}` 附近的判断与清理分支。",
        f"> 回顾：§{cn}.{fact_no} 的不变量表与失败路径表",
        "",
    ]
    path = paths[0] if paths else {}
    entry = path.get("entry") or (units[0].get("name") if units else "入口")
    entry_anchor = path.get("entry_anchor") or (units[0].get("anchor") if units else "")
    sink = path.get("sink") or "落点"
    sink_anchor = path.get("sink_anchor") or entry_anchor
    lines += [
        f"**2. 🟢★★ 沿 `{entry}`（`{entry_anchor}`）到 `{sink}`（`{sink_anchor}`）的调用：写出每一跳的调用点与终点坐标，并指出哪一跳改变了状态或进入条件分支。**",
        "",
        f"> 提示：先打开 `{entry_anchor}`，逐步核对每跳调用点是否伴随赋值或条件判断。",
        f"> 回顾：§{cn}.{fact_no} 的调用路径样本",
        "",
    ]
    return lines


def _exercise_type_lines(cn: int, type_no: int, units: list[dict]) -> list[str]:
    first = units[0] if units else {}
    second = units[1] if len(units) > 1 else first
    return [
        f"**3. 🔵★★★ 以 `{first.get('name', '')}`（{first.get('anchor', '')}）与 `{second.get('name', '')}`（{second.get('anchor', '')}）为对照：对照 §{cn}.{type_no} 字段表说明各自职责、字段与公开入口，并用一个调用点给出协作方向。**",
        "",
        f"> 提示：先看 §{cn}.{type_no} 字段表，再打开坐标核对调用方向与状态读写。",
        f"> 回顾：§{cn}.{type_no} 的字段表",
        "",
    ]


def _exercise_api_lines(
    cn: int, fact_no: int, units: list[dict], api_rows: list[dict]
) -> list[str]:
    first = units[0] if units else {}
    api = api_rows[0] if api_rows else {}
    unit = api.get("unit") or first.get("name") or "单元"
    api_name = api.get("api") or first.get("symbol") or "入口"
    rel = _normalise_path(api.get("rel") or api.get("file") or "")
    line = _int(api.get("line"))
    api_anchor = f"{rel}:{line}" if rel and line > 0 else first.get("anchor", "")
    return [
        f"**4. 🟠★★★★ 以 `{unit}` 的公开入口 `{api_name}`（`{api_anchor}`）为起点：对照 §{cn}.{fact_no} 的公开入口表核对其职责与坐标，并沿调用路径说明它读取和写回哪些状态。**",
        "",
        f"> 提示：先看 §{cn}.{fact_no} 中 `{unit}` 的 `{api_name}` 行，再从 `{api_anchor}` 沿调用路径核对状态变化与失败分支。",
        f"> 回顾：§{cn}.{fact_no} 的 `{unit}` 入口表",
        "",
    ]


def _exercise_lines(context: dict, cn: int, type_no: int, fact_no: int) -> list[str]:
    facts = context.get("facts") or {}
    invariants = [row for row in facts.get("invariants") or [] if isinstance(row, dict)]
    paths = [row for row in facts.get("paths") or [] if isinstance(row, dict)]
    units = [row for row in facts.get("units") or [] if isinstance(row, dict)]
    packages = context.get("packages") or {}
    declared = _declared_units(packages)
    if declared:
        units = declared
    api_rows = _first_api_rows(packages)
    inv = invariants[0] if invariants else {}
    failures = [row for row in facts.get("failures") or [] if isinstance(row, dict)]
    first_failure = failures[0] if failures else {}
    lines = _exercise_constraint_lines(cn, fact_no, inv, first_failure, units, paths)
    lines += _exercise_type_lines(cn, type_no, units)
    lines += _exercise_api_lines(cn, fact_no, units, api_rows)
    return lines


def _cross_index_lines(context: dict) -> list[str]:
    packages = context.get("packages") or {}
    names: list[str] = []
    for name, info in packages.items() if isinstance(packages, dict) else []:
        for item in [str(name)]:
            if item and item not in names:
                names.append(item)
        if not isinstance(info, dict):
            continue
        for dep in info.get("reverse_dependencies") or []:
            text = str(dep)
            if text and text not in names:
                names.append(text)
        for dep in info.get("internal_depends_on") or {}:
            text = str(dep)
            if text and text not in names:
                names.append(text)
    if not names:
        return []
    own = set(packages.keys()) if isinstance(packages, dict) else set()
    inbound = {
        str(dep)
        for info in (packages.values() if isinstance(packages, dict) else [])
        if isinstance(info, dict)
        for dep in (info.get("reverse_dependencies") or [])
    }
    rows: list[list[object]] = []
    for name in names:
        if name in own:
            role = "本章所属包"
        elif name in inbound:
            role = "项目内调用方"
        else:
            role = "本章引用的相邻包"
        rows.append([f"`{name}`", role])
    if not rows:
        return []
    return ["### 跨章索引", "", *_md_table(["包", "关系"], rows), ""]


def _further_lines(context: dict, cn: int, draft: dict | None = None) -> list[str]:
    lines: list[str] = []
    try:
        numbers = _config.chapter_numbering()
        titles = _config.chapter_titles()
        ordered: list[tuple[int, str]] = []
        for file_name, nums in numbers.items():
            names = titles.get(file_name) or []
            for index, number in enumerate(nums):
                title = names[index] if index < len(names) else (names[0] if names else file_name)
                ordered.append((int(number), str(title)))
        ordered.sort()
        later = [row for row in ordered if row[0] > cn]
        if later:
            next_no, next_title = later[0]
            anchor_rows = [
                (str(row.get("entry") or ""), str(row.get("anchor") or ""))
                for row in (draft or {}).get("main_mechanisms") or []
                if isinstance(row, dict) and str(row.get("entry") or "")
            ]
            if anchor_rows:
                entry, anchor = anchor_rows[0]
                where = f"（{anchor}）" if anchor else ""
                lines.append(
                    f"- 读完第{cn}章后，可继续读第{next_no}章《{next_title}》；"
                    f"回头对照本章 {entry}{where} 的步骤顺序与状态写入是否与后续章节的叙述一致。"
                )
            else:
                lines.append(
                    f"- 读完第{cn}章后，详见第{next_no}章《{next_title}》，对照本章的调用终点查看下一层的实现与边界。"
                )
        else:
            earlier = [row for row in ordered if row[0] < cn]
            if earlier:
                prev_no, prev_title = earlier[-1]
                lines.append(
                    f"- 回看第{prev_no}章《{prev_title}》，对照本章入口在被调用链中的位置。"
                )
    except Exception:
        pass
    if not lines:
        lines.append(f"- 第{cn}章是本书唯一章节，暂无相邻章节可延伸。")
    lines.append("- 本章术语可在书末[术语表](back/glossary.md)中回查。")
    return lines


def _chapter_header_lines(draft: dict, context: dict) -> tuple[list[str], int, str]:
    chapter = context.get("chapter") or draft.get("chapter") or {}
    cn = _int(chapter.get("number"), 1)
    title = str(chapter.get("title") or draft.get("chapter", {}).get("title") or "")
    lines = [f"# 第{cn}章 {title}".rstrip(), ""]
    guide = str(draft.get("guide") or "").strip()
    if not guide:
        guide = (
            f"第{cn}章围绕 {title} 的主要机制与边界展开，先建立系统位置与数据模型，"
            "再沿调用路径核对约束、失败处理与设计取舍。"
        )
    lines += [f"> **本章导读**：{guide}", ""]
    lines += [
        f"> **术语参考**: 第{cn}章涉及的专业术语详见书末[术语表](back/glossary.md)。",
        "",
    ]
    goals = [str(item).strip() for item in draft.get("goals") or [] if str(item).strip()]
    if not goals:
        goals = ["说清核心类型的职责、字段与边界。", "沿主路径说明状态变化、失败分支与落点。"]
    lines += ["> **学习目标**:"] + [f"> - {goal}" for goal in goals[:5]] + [""]
    try:
        from ingest import lead_sections

        fence = lead_sections.source_fence(context.get("packages") or {}, seen=set())
        if fence:
            lines += fence
            if lines[-1].strip():
                lines.append("")
    except Exception:
        pass
    return lines, cn, title


def _outline_body_lines(lines: list[str], draft: dict, context: dict, cn: int) -> int:
    outline = [row for row in draft.get("outline") or [] if isinstance(row, dict)]
    paragraphs = [row for row in draft.get("paragraphs") or [] if isinstance(row, dict)]
    by_section: dict[str, list[str]] = {}
    for row in paragraphs:
        section = str(row.get("section") or "").strip()
        text = str(row.get("text") or "").strip()
        if section and text:
            by_section.setdefault(section, []).append(text)
    figures = _figure_blocks(context, draft)
    for index, row in enumerate(outline, start=1):
        heading = str(row.get("heading") or "").strip()
        if not heading:
            continue
        lines += [f"## {cn}.{index} {heading}", ""]
        for paragraph in by_section.get(heading, []):
            lines += [paragraph, ""]
        if index == 1 and figures:
            lines += figures
    return len([row for row in draft.get("outline") or [] if isinstance(row, dict)])


def _tradeoff_lines(lines: list[str], draft: dict, cn: int, next_no: int) -> int:
    tradeoffs = [row for row in draft.get("tradeoffs") or [] if isinstance(row, dict)]
    if not tradeoffs:
        return next_no
    lines += [f"## {cn}.{next_no} 设计取舍", ""]
    for row in tradeoffs:
        text = " ".join(
            str(row.get(key) or "").strip()
            for key in ("constraint", "choice", "cost")
            if str(row.get(key) or "").strip()
        )
        if text:
            lines += [text, ""]
    return next_no + 1


def _question_lines(lines: list[str], draft: dict, cn: int, next_no: int) -> int:
    questions = [row for row in draft.get("questions") or [] if isinstance(row, dict)]
    if not questions:
        return next_no
    lines += [f"## {cn}.{next_no} 常见误区", ""]
    for row in questions:
        text = " ".join(
            str(row.get(key) or "").strip()
            for key in ("question", "answer")
            if str(row.get(key) or "").strip()
        )
        if text:
            lines += [text, ""]
    return next_no + 1


def _fact_section_lines(
    lines: list[str], draft: dict, context: dict, cn: int, next_no: int
) -> tuple[int, int, int]:
    type_no = next_no
    lines += [f"## {cn}.{type_no} 核心类型与字段", ""]
    lines += [*_field_table(context), ""]
    next_no += 1
    fact_no = next_no
    lines += [f"## {cn}.{fact_no} 公开入口与源码坐标", ""]
    lines += [*_api_table(context), ""]
    lines += _behavior_lines(context)
    lines += _risk_tables(context)
    next_no += 1
    summary = str(draft.get("summary") or "").strip()
    if not summary:
        summary = f"本章以源码坐标为据，把第{cn}章的数据模型、调用路径、失败边界与设计取舍串成同一条阅读主线。"
    lines += [f"## {cn}.{next_no} 本章小结", "", summary, ""]
    next_no += 1
    return type_no, fact_no, next_no


EXERCISE_MARKERS = ("🟢★", "🟢★★", "🔵★★★", "🟠★★★★")


def _exercise_prompt(index: int, prompt: str) -> str:
    """Ensure the rendered lead carries the type emoji and difficulty stars."""
    text = prompt.strip()
    if text[:1] in "🟢🔵🟠":
        return text
    marker = EXERCISE_MARKERS[(index - 1) % len(EXERCISE_MARKERS)]
    return f"{marker} {text}"


def _draft_exercise_lines(draft: dict) -> list[str]:
    rows = draft.get("exercises")
    if not isinstance(rows, list):
        return []
    lines: list[str] = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            continue
        prompt = str(row.get("prompt") or "").strip()
        if not prompt:
            continue
        lines += [f"**{index}. {_exercise_prompt(index, prompt)}**", ""]
        hint = str(row.get("hint") or "").strip()
        review = str(row.get("review") or "").strip()
        if hint:
            lines.append(f"> 提示：{hint}")
        if review:
            lines.append(f"> 回顾：{review}")
        if hint or review:
            lines.append("")
    return lines


def _closing_lines(
    lines: list[str],
    draft: dict,
    context: dict,
    cn: int,
    next_no: int,
    type_no: int,
    fact_no: int,
) -> list[str]:
    lines += [f"## {cn}.{next_no} 延伸思考", ""]
    lines += _draft_exercise_lines(draft) or _exercise_lines(context, cn, type_no, fact_no)
    next_no += 1
    lines += [f"## {cn}.{next_no} 延展阅读", ""]
    lines += [*_further_lines(context, cn, draft), ""]
    lines += _cross_index_lines(context)
    return lines


def render_hybrid_chapter(draft: dict, context: dict) -> str:
    """Render a structured draft plus deterministic model blocks into a full chapter."""
    lines, cn, _title = _chapter_header_lines(draft, context)
    outline_count = _outline_body_lines(lines, draft, context, cn)
    next_no = outline_count + 1
    next_no = _tradeoff_lines(lines, draft, cn, next_no)
    next_no = _question_lines(lines, draft, cn, next_no)
    type_no, fact_no, next_no = _fact_section_lines(lines, draft, context, cn, next_no)
    lines = _closing_lines(lines, draft, context, cn, next_no, type_no, fact_no)
    from lib import _prose_dedupe, _prose_format  # noqa: PLC0415

    rendered = _prose_format.normalize_markdown("\n".join(lines))
    final_lines = _prose_dedupe.dedupe_markdown_lines(rendered.splitlines())
    final_lines = _prose_dedupe.dedupe_cross_section_clauses(final_lines)
    return "\n".join(final_lines).rstrip() + "\n"


def render_chapter_draft(draft: dict) -> str:
    """Render a structured draft as reviewable Markdown (never written to the manuscript)."""
    chapter = draft.get("chapter") or {}
    lines = [f"# 第{chapter.get('number', 1)}章 {chapter.get('title', '')}".rstrip(), ""]
    lines.append("## 大纲")
    for item in draft.get("outline") or []:
        purpose = str(item.get("purpose") or "").strip()
        suffix = f"：{purpose}" if purpose else ""
        lines.append(f"- {item.get('heading', '')}{suffix}")
    lines += ["", "## 主机制"]
    for item in draft.get("main_mechanisms") or []:
        lines.append(
            f"- `{item.get('entry', '')}`（`{item.get('anchor', '')}`）：{item.get('why', '')}"
        )
    lines += ["", "## 正文"]
    for item in draft.get("paragraphs") or []:
        lines += ["", f"### {item.get('section', '')}", "", str(item.get("text") or "")]
        refs = [str(ref) for ref in item.get("fact_refs") or []]
        if refs:
            lines.append(f"事实引用：{'、'.join(refs)}")
    lines += ["", "## 取舍"]
    for item in draft.get("tradeoffs") or []:
        lines.append(
            f"- 约束：{item.get('constraint', '')}；选择：{item.get('choice', '')}；代价：{item.get('cost', '')}"
        )
    lines += ["", "## 问题"]
    for item in draft.get("questions") or []:
        lines.append(f"- 问：{item.get('question', '')}")
        lines.append(f"  答：{item.get('answer', '')}")
    return "\n".join(lines).rstrip() + "\n"
