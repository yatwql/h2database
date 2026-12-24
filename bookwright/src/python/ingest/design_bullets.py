#!/usr/bin/env python3
"""Deterministic flow, trade-off and risk bullet lists for design sections.

Kept apart from `design_fallbacks.py` so both modules stay reviewable: each function
turns one chapter evidence dict into a short grounded bullet list, with the chapter tag
and role selection owned by the fallback module.
"""

from __future__ import annotations

from ingest.design_fallbacks import _chapter_tag, _int, _top_role
from lib._clip import clip_complete

FLOWS_INTRO = (
    "本节沿 {paths} 条代表性生产调用路径梳理组件协作，并标注不变量与失败点所在的源码坐标。"
)
TRADEOFFS_INTRO = (
    "第{num}章围绕 {units} 个核心单元与 {deps} 条依赖关系，归纳经典设计选择、约束与权衡。"
)


def _anchors(rows: list[dict], limit: int = 3) -> str:
    """Coordinates of recorded facts, so a bullet names what it refers to."""
    values = [
        f"`{row.get('anchor')}`"
        for row in rows[:limit]
        if isinstance(row, dict) and str(row.get("anchor") or "").strip()
    ]
    return "、".join(values) or "（无源码坐标）"


def _flow_bullets(evidence: dict) -> list[str]:
    paths = evidence.get("paths") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    tag = _chapter_tag(evidence)
    lines: list[str] = []
    if paths:
        example = paths[0]
        lines.append(
            f"- **调用路径**：{tag}共 {evidence.get('path_count', len(paths))} 条，示例 `{example['entry']}` → "
            f"`{example['sink']}`（{example['hops']} 跳，`{example['entry_anchor']}` → "
            f"`{example['sink_anchor']}`）。"
        )
    else:
        lines.append(f"- **调用路径**：{tag}源码清单未记录可解析的生产调用路径。")
    if dependencies:
        example = dependencies[0]
        internal_rows = [row for row in dependencies if row.get("internal")]
        example = internal_rows[0] if internal_rows else dependencies[0]
        counts = evidence.get("dependency_counts") or {}
        lines.append(
            f"- **依赖协作**：{tag}共 {counts.get('total', len(dependencies))} 条"
            f"（项目内 {counts.get('internal', len(internal_rows))} 条、"
            f"外部 {counts.get('external', len(dependencies) - len(internal_rows))} 条），"
            f"示例 `{example['source']}` → `{example['target']}`，"
            f"{example['target_role_label']}，{example['weight']} 次。"
        )
    else:
        lines.append(f"- **依赖协作**：{tag}源码清单未记录包间依赖。")
    if invariants:
        lines.append(
            f"- **不变量**：{tag}共记录 {len(invariants)} 条，坐标 {_anchors(invariants)}。"
        )
    else:
        lines.append(f"- **不变量**：{tag}源码清单未记录不变量。")
    if failures:
        lines.append(f"- **失败入口**：{tag}共记录 {len(failures)} 条，坐标 {_anchors(failures)}。")
    else:
        lines.append(f"- **失败入口**：{tag}源码清单未记录失败入口。")
    return lines


def _tradeoff_bullets(evidence: dict) -> list[str]:
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    tag = _chapter_tag(evidence)
    lines: list[str] = []
    if units:
        top = units[0]
        declaration = top.get("declaration_anchor") or top["anchor"]
        lines.append(
            f"- **核心单元**：`{top['name']}`（`{declaration}`，调用关联 {top.get('call_degree', 0)} 条）。"
        )
    else:
        lines.append(f"- **核心单元**：{tag}未记录可列出的实质单元。")
    top_role = _top_role(roles)
    if top_role is not None:
        counts = evidence.get("dependency_counts") or {}
        total = _int(counts.get("total", len(dependencies)))
        internal_total = _int(
            counts.get("internal", sum(1 for row in dependencies if row.get("internal")))
        )
        lines.append(
            f"- **依赖方向**：{tag}中 `{top_role['name']}` 为{top_role['role_label']}，"
            f"被项目内包依赖 {top_role['fan_in']} 处；本章共记录 {total} 条依赖"
            f"（项目内 {internal_total} 条）。"
        )
    else:
        lines.append(f"- **依赖方向**：{tag}源码清单未记录包依赖。")
    if invariants:
        lines.append(
            f"- **不变量约束**：{tag}共 {len(invariants)} 条，写在 {_anchors(invariants)}，"
            "设计取舍以这些边界为前提。"
        )
        for row in invariants[:2]:
            text = " ".join(str(row.get("text") or "").split())
            anchor = str(row.get("anchor") or "").strip()
            if text and anchor:
                lines.append(f"  - `{anchor}`「{clip_complete(text, 100)}」")
    else:
        lines.append(f"- **不变量约束**：{tag}源码清单未记录不变量。")
    rationales = evidence.get("rationales") or []
    basis: list[str] = []
    for row in rationales:
        text = " ".join(str(row.get("text") or "").split())
        anchor = str(row.get("anchor") or "").strip()
        if text and anchor and len(text) >= 8:
            basis.append(f"`{anchor}`「{clip_complete(text, 110)}」")
        if len(basis) >= 3:
            break
    if basis:
        lines.append("- **注释级取舍依据**：" + "；".join(basis) + "。")
    if failures:
        lines.append(
            f"- **失败处理**：{tag}共 {len(failures)} 条，位于 {_anchors(failures)}，"
            "写路径的取舍围绕这些失败边界展开。"
        )
    else:
        lines.append(f"- **失败处理**：{tag}源码清单未记录失败入口。")
    return lines


def _risk_bullets(evidence: dict) -> list[str]:
    roles = evidence.get("packages") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    tag = _chapter_tag(evidence)
    lines: list[str] = []
    if roles:
        parts = [
            f"`{row['name']}`（{row['role_label']}，被项目内包依赖 {row['fan_in']} 处）"
            for row in roles[:4]
        ]
        lines.append(f"- **依赖角色**：{tag}" + "、".join(parts) + "。")
    if invariants:
        lines.append(
            f"- **不变量**：{tag}共 {len(invariants)} 条，位于 {_anchors(invariants)}，"
            "设计约束以这些条目为前提。"
        )
    else:
        lines.append(f"- **不变量**：{tag}源码清单未记录不变量。")
    if failures:
        lines.append(
            f"- **失败入口**：{tag}共 {len(failures)} 条，位于 {_anchors(failures)}，"
            "写路径的取舍围绕这些入口展开。"
        )
    else:
        lines.append(f"- **失败入口**：{tag}源码清单未记录失败入口。")
    return lines
