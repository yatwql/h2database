#!/usr/bin/env python3
"""Deterministic fallback prose and prompt-fact formatting for design sections.

Kept apart from `design_sections.py` so both modules stay reviewable: the functions
here turn one chapter evidence dict into grounded sentences and the prompt fact strings,
with no rendering or provider calls of their own.
"""

from __future__ import annotations

from collections.abc import Mapping

from lib import _mdutil

UNKNOWN_CELL = "—"
MODE_LABELS = {"throw": "`throw`", "throws": "声明 `throws`", "panic": "panic"}
KIND_LABELS = {"assert": "断言", "comment": "注释"}


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _clip(text: object, limit: int = 80) -> str:
    """Clip to a complete clause/sentence boundary (never mid-word or unclosed)."""
    return _mdutil.clip_complete(text, limit)


def _phrase(value: object, limit: int = 40) -> str:
    """A clipped sentence fragment with trailing punctuation removed for joining."""
    return _clip(value, limit).rstrip("。；;，,.") or "—"


def _role_phrase(rows: list[dict]) -> str:
    if not rows:
        return ""
    parts = [
        f"`{row['name']}`（{row['role_label']}，{row['lines']:,} 行，"
        f"被项目内包依赖 {row.get('fan_in', 0)} 处）"
        for row in rows[:4]
    ]
    return "、".join(parts)


def synthesis_fallback(evidence: dict) -> str:
    """Deterministic synthesis paragraphs derived from the chapter's evidence."""
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    paths = evidence.get("paths") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    paragraphs: list[str] = []
    if roles:
        role_detail = "、".join(
            f"`{row['name']}` 属{row['role_label']}（项目内出边 "
            f"{row.get('internal_dependencies', 0)} 条、外部导入 "
            f"{row.get('external_dependencies', 0)} 条）"
            for row in roles[:4]
        )
        paragraphs.append(f"本章覆盖 {len(roles)} 个包：{role_detail}。")
    if units:
        top = units[0]
        second = units[1] if len(units) > 1 else None
        top_anchor = top.get("declaration_anchor") or top["anchor"]
        sentence = (
            f"数据模型以 `{top['name']}` 为主干（`{top_anchor}`，{top['lines']:,} 行、"
            f"{top['public_api']} 个公开入口）。"
        )
        if second is not None:
            second_anchor = second.get("declaration_anchor") or second["anchor"]
            sentence += (
                f"`{second['name']}` 为下一级支撑（`{second_anchor}`，"
                f"{second['lines']:,} 行、{second['public_api']} 个公开入口）。"
            )
        paragraphs.append(
            sentence
            + f"共 {len(units)} 个核心单元，调用关联最高的是 "
            f"`{top['name']}`（{top.get('call_degree', 0)} 条）。"
        )
    if paths:
        path = paths[0]
        paragraphs.append(
            f"关键流程从 `{path['entry']}`（`{path['entry_anchor']}`）经 "
            f"{path['hops']} 跳到 `{path['sink']}`（`{path['sink_anchor']}`）；"
            f"清单共记录 {evidence.get('path_count', len(paths))} 条可解析调用路径。"
        )
    else:
        paragraphs.append("本章源码清单未记录可解析的生产调用路径。协作关系需按类型表与依赖方向补读。")
    paragraphs.append(_synthesis_risk(invariants, failures))
    return "\n\n".join(paragraphs)


def _synthesis_risk(invariants: list[dict], failures: list[dict]) -> str:
    risk_parts = []
    if invariants:
        kinds = _theme_text(invariants, "kind")
        risk_parts.append(
            f"不变量 {len(invariants)} 条{kinds}，例如 `{invariants[0]['anchor']}` 处约束了"
            f"「{_clip(invariants[0].get('text'), 40)}」。"
        )
    else:
        risk_parts.append("源码清单未记录不变量。")
    if failures:
        modes = _theme_text(failures, "mode")
        reason = _clip(failures[0].get("reason") or failures[0].get("type"), 40)
        risk_parts.append(
            f"失败入口 {len(failures)} 条{modes}，例如 `{failures[0]['anchor']}` 的「{reason}」。"
        )
    else:
        risk_parts.append("源码清单未记录失败入口。")
    return "".join(risk_parts)


def _theme_text(rows: list[dict], key: str) -> str:
    counts: dict[str, int] = {}
    for row in rows:
        raw = str(row.get(key) or "unknown").strip() or "unknown"
        label = KIND_LABELS.get(raw, MODE_LABELS.get(raw, raw))
        counts[label] = counts.get(label, 0) + 1
    if not counts:
        return ""
    parts = [
        f"{label} {count} 条"
        for label, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    return "（" + "、".join(parts) + "）"


def _unit_fact(unit: Mapping) -> str:
    api = "、".join(f"`{name}`" for name in (unit.get("api") or [])[:3])
    declaration = unit.get("declaration_anchor") or unit["anchor"]
    detail = (
        f"`{unit['package']}@{unit['name']}`（{unit.get('kind', 'unknown')}，"
        f"声明 {declaration}，{unit['lines']:,} 行、"
        f"{unit['public_api']} 个公开入口、调用关联 {unit.get('call_degree', 0)} 条；"
        f"示例方法 {unit['symbol']} @ {unit['anchor']}"
    )
    if api:
        detail += f"，API：{api}"
    return detail + f"，摘要：{_clip(unit.get('summary'), 40) or '无'}）"


def _prompt_facts(ctx: Mapping, evidence: dict) -> dict:
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    paths = evidence.get("paths") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    chapter = str(ctx.get("chapter_title") or f"第{ctx.get('cn')}章")
    return {
        "chapter": chapter,
        "pkgs": ctx.get("facts", {}).get("pkgs", len(ctx.get("packages") or {})),
        "lines": ctx.get("facts", {}).get("lines", str(ctx.get("total_lines") or 0)),
        "roles": "；".join(
            f"`{row['name']}`={row['role_label']}（全局被项目内包依赖 {row['fan_in']} 处，"
            f"项目内出边 {row.get('internal_dependencies', 0)} 条，"
            f"外部依赖 {row.get('external_dependencies', 0)} 条）"
            for row in roles[:6]
        )
        or "无",
        "units": "；".join(_unit_fact(unit) for unit in units[:6]) or "无",
        "paths": "；".join(
            f"`{row['entry']}`（{row['entry_anchor']}）→ `{row['sink']}`"
            f"（{row['sink_anchor']}，{row['hops']} 跳）"
            for row in paths[:6]
        )
        or "无",
        "dependencies": "；".join(
            f"`{row['source']}`→`{row['target']}`"
            f"（{'项目内 ' if row.get('internal') else ''}{row['target_role_label']}，"
            f"{row['weight']} 次）"
            for row in dependencies[:8]
        )
        or "无",
        "invariants": "；".join(
            f"{row.get('kind', '')} @ {row['anchor']}：{_clip(row.get('text'), 40)}"
            for row in invariants[:4]
        )
        or "无",
        "failures": "；".join(
            f"{row.get('type', '')}/{row.get('mode', '')} @ {row['anchor']}："
            f"{_clip(row.get('reason'), 40)}"
            for row in failures[:4]
        )
        or "无",
        "symbols": "、".join(evidence.get("symbols") or []),
        "anchors": "、".join(evidence.get("anchors") or []),
        "excerpts": "\n\n".join(
            str(unit.get("excerpt") or "").strip()
            for unit in units[:3]
            if str(unit.get("excerpt") or "").strip()
        )
        or "无",
    }

def flows_fallback(evidence: dict) -> str:
    """Deterministic flow narrative derived from paths, dependencies and fact rows."""
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    paths = evidence.get("paths") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    paragraphs: list[str] = []
    if paths:
        lead = paths[0]
        sentence = (
            f"本章记录 {len(paths)} 条代表性生产调用路径。主链从 `{lead['entry']}`"
            f"（`{lead['entry_anchor']}`）经 {lead['hops']} 跳到 `{lead['sink']}`"
            f"（`{lead['sink_anchor']}`）。"
        )
        if len(paths) > 1:
            second = paths[1]
            sentence += (
                f"另一条从 `{second['entry']}` 到 `{second['sink']}`（{second['hops']} 跳）。"
            )
        target_unit = str(units[0].get("name") or "") if units else ""
        total = evidence.get("path_count", len(paths))
        tail = (
            f"清单共记录 {total} 条可解析路径，以上为主链示例；"
            f"调用方从这些入口进入 `{target_unit}` 所在实现单元。"
            if target_unit
            else f"清单共记录 {total} 条可解析路径，以上为主链示例。"
        )
        paragraphs.append(sentence + tail)
    else:
        paragraphs.append(
            "本章源码清单未记录可解析的生产调用路径。协作关系按核心单元与依赖方向归纳。"
        )
    if units:
        leaders = "、".join(
            f"`{unit['name']}`（`{unit.get('declaration_anchor') or unit['anchor']}`，"
            f"{unit['lines']:,} 行、{unit['public_api']} 个公开入口）"
            for unit in units[:3]
        )
        degrees = "、".join(
            f"`{unit['name']}` 调用关联 {unit.get('call_degree', 0)} 条"
            for unit in units[:3]
        )
        paragraphs.append(f"核心单元为 {leaders}；{degrees}。")
    if dependencies:
        internal_rows = [row for row in dependencies if row.get("internal")]
        external_rows = [row for row in dependencies if not row.get("internal")]
        counts = evidence.get("dependency_counts") or {}
        external_total = int(counts.get("external", len(external_rows)))
        internal_total = int(counts.get("internal", len(internal_rows)))
        if internal_rows:
            top_dep = internal_rows[0]
            paragraphs.append(
                f"本章记录 {internal_total} 条项目内包依赖、{external_total} 条外部"
                f"（标准库/第三方）引用；项目内引用次数最高的是 `{top_dep['source']}` → "
                f"`{top_dep['target']}`（{top_dep['target_role_label']}，{top_dep['weight']} 次）。"
            )
        else:
            sample = external_rows[0] if external_rows else dependencies[0]
            paragraphs.append(
                f"本章记录 0 条项目内包依赖、{external_total} 条外部（标准库/第三方）引用"
                f"（如 `{sample['source']}` → `{sample['target']}`，{sample['weight']} 次）；"
                "外部导入只说明运行依赖，不构成项目内耦合。"
            )
    elif roles:
        paragraphs.append(f"本章包的分层角色为：{_role_phrase(roles)}。")
    constraints: list[str] = []
    if invariants:
        example = invariants[0]
        constraints.append(
            f"不变量共 {len(invariants)} 条{_theme_text(invariants, 'kind')}，"
            f"示例 `{example['anchor']}`：{_phrase(example.get('text'), 40)}。"
        )
    else:
        constraints.append("源码清单未记录不变量。")
    if failures:
        example = failures[0]
        constraints.append(
            f"失败入口共 {len(failures)} 条{_theme_text(failures, 'mode')}，"
            f"示例 `{example['anchor']}`："
            f"{_phrase(example.get('reason') or example.get('type'), 40)}。"
        )
    else:
        constraints.append("源码清单未记录失败入口。")
    paragraphs.append("".join(constraints))
    return "\n\n".join(paragraphs)


def _top_role(roles: list[dict]) -> dict | None:
    if not roles:
        return None
    return sorted(roles, key=lambda row: (-_int(row.get("fan_in")), str(row.get("name") or "")))[0]


def _tradeoff_constraint_text(invariants: list[dict], failures: list[dict]) -> list[str]:
    """Constraint and failure sentences for the deterministic trade-off narrative."""
    parts: list[str] = []
    if invariants:
        example = invariants[0]
        parts.append(
            f"约束侧记录 {len(invariants)} 条不变量{_theme_text(invariants, 'kind')}。"
            f"示例 `{example['anchor']}`：{_phrase(example.get('text'), 40)}。"
        )
    else:
        parts.append("源码清单未记录不变量。")
    if failures:
        example = failures[0]
        parts.append(
            f"失败侧记录 {len(failures)} 条入口{_theme_text(failures, 'mode')}。"
            f"示例 `{example['anchor']}`："
            f"{_phrase(example.get('reason') or example.get('type'), 40)}。"
        )
    else:
        parts.append("源码清单未记录失败入口。")
    return parts


def tradeoffs_fallback(evidence: dict) -> str:
    """Deterministic classic-design narrative derived from units and constraints."""
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    paragraphs: list[str] = []
    if units:
        top = units[0]
        top_decl = top.get("declaration_anchor") or top["anchor"]
        sentence = (
            f"本章的核心设计围绕 `{top['name']}`（`{top_decl}`，{top['lines']:,} 行、"
            f"{top['public_api']} 个公开入口、调用关联 {top.get('call_degree', 0)} 条）展开。"
        )
        if len(units) > 1:
            second = units[1]
            second_decl = second.get("declaration_anchor") or second["anchor"]
            sentence += (
                f"并以 `{second['name']}`（`{second_decl}`，{second['lines']:,} 行、"
                f"{second['public_api']} 个公开入口）为下一级支撑。"
            )
        paragraphs.append(sentence)
    else:
        paragraphs.append("本章未记录可列出的实质单元。设计取舍需结合完整源码清单判断。")
    if roles:
        top_role = _top_role(roles)
        if top_role is not None:
            paragraphs.append(
                f"依赖角色上，{_role_phrase(roles)}。"
                f"其中 `{top_role['name']}` 被项目内包依赖 {top_role['fan_in']} 处、"
                f"记录外部（标准库/第三方）导入 {top_role.get('external_dependencies', 0)} 条。"
            )
    if dependencies:
        internal_rows = [row for row in dependencies if row.get("internal")]
        external_rows = [row for row in dependencies if not row.get("internal")]
        if internal_rows:
            top_dep = internal_rows[0]
            paragraphs.append(
                f"项目内主要依赖关系是 `{top_dep['source']}` → `{top_dep['target']}`"
                f"（{top_dep['target_role_label']}，{top_dep['weight']} 次引用）。"
                "它限定了组件复用的边界与重构时的影响范围。"
            )
        else:
            sample = external_rows[0] if external_rows else dependencies[0]
            counts = evidence.get("dependency_counts") or {}
            total = int(counts.get("external", len(external_rows)))
            paragraphs.append(
                f"本章没有项目内包依赖；外部（标准库/第三方）引用 {total} 条，"
                f"如 `{sample['source']}` → `{sample['target']}`（{sample['weight']} 次），"
                "只作运行环境依赖，不参与项目内耦合与反向依赖。"
            )
    constraint_text = _tradeoff_constraint_text(invariants, failures)
    paragraphs.append("".join(constraint_text))
    return "\n\n".join(paragraphs)


def _flow_bullets(evidence: dict) -> list[str]:
    paths = evidence.get("paths") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    lines: list[str] = []
    if paths:
        example = paths[0]
        lines.append(
            f"- **调用路径**：共 {evidence.get('path_count', len(paths))} 条，示例 `{example['entry']}` → "
            f"`{example['sink']}`（{example['hops']} 跳，`{example['entry_anchor']}` → "
            f"`{example['sink_anchor']}`）。"
        )
    else:
        lines.append("- **调用路径**：源码清单未记录可解析的生产调用路径。")
    if dependencies:
        example = dependencies[0]
        internal_rows = [row for row in dependencies if row.get("internal")]
        example = internal_rows[0] if internal_rows else dependencies[0]
        counts = evidence.get("dependency_counts") or {}
        lines.append(
            f"- **依赖协作**：共 {counts.get('total', len(dependencies))} 条"
            f"（项目内 {counts.get('internal', len(internal_rows))} 条、"
            f"外部 {counts.get('external', len(dependencies) - len(internal_rows))} 条），"
            f"示例 `{example['source']}` → `{example['target']}`"
            f"（{example['target_role_label']}，{example['weight']} 次）。"
        )
    else:
        lines.append("- **依赖协作**：源码清单未记录包间依赖。")
    if invariants:
        example = invariants[0]
        lines.append(
            f"- **不变量**：共 {len(invariants)} 条{_theme_text(invariants, 'kind')}；"
            f"示例 `{example['anchor']}`：{_phrase(example.get('text'), 60)}。"
        )
    else:
        lines.append("- **不变量**：源码清单未记录不变量。")
    if failures:
        example = failures[0]
        lines.append(
            f"- **失败入口**：共 {len(failures)} 条{_theme_text(failures, 'mode')}；"
            f"示例 `{example['anchor']}`："
            f"{_phrase(example.get('reason') or example.get('type'), 60)}。"
        )
    else:
        lines.append("- **失败入口**：源码清单未记录失败入口。")
    return lines


def _tradeoff_bullets(evidence: dict) -> list[str]:
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    lines: list[str] = []
    if units:
        top = units[0]
        declaration = top.get("declaration_anchor") or top["anchor"]
        lines.append(
            f"- **核心单元**：`{top['name']}`（`{declaration}`，{top['lines']:,} 行、"
            f"{top['public_api']} 个公开入口、调用关联 {top.get('call_degree', 0)} 条）。"
        )
    else:
        lines.append("- **核心单元**：本章未记录可列出的实质单元。")
    top_role = _top_role(roles)
    if top_role is not None:
        lines.append(
            f"- **依赖方向**：`{top_role['name']}` 为{top_role['role_label']}，"
            f"被项目内包依赖 {top_role['fan_in']} 处；本章共记录 {len(dependencies)} 条依赖"
            f"（项目内 {sum(1 for row in dependencies if row.get('internal'))} 条）。"
        )
    else:
        lines.append("- **依赖方向**：源码清单未记录包依赖。")
    if invariants:
        example = invariants[0]
        lines.append(
            f"- **不变量约束**：共 {len(invariants)} 条{_theme_text(invariants, 'kind')}；"
            f"示例 `{example['anchor']}`：{_phrase(example.get('text'), 60)}。"
        )
    else:
        lines.append("- **不变量约束**：源码清单未记录不变量。")
    if failures:
        example = failures[0]
        lines.append(
            f"- **失败处理**：共 {len(failures)} 条{_theme_text(failures, 'mode')}；"
            f"示例 `{example['anchor']}`："
            f"{_phrase(example.get('reason') or example.get('type'), 60)}。"
        )
    else:
        lines.append("- **失败处理**：源码清单未记录失败入口。")
    return lines


FLOWS_INTRO = (
    "本节沿 {paths} 条代表性生产调用路径梳理组件协作，并标注不变量与失败点所在的源码坐标。"
)
TRADEOFFS_INTRO = "本节围绕 {units} 个核心单元与 {deps} 条依赖关系，归纳经典设计选择、约束与权衡。"


def _risk_bullets(evidence: dict) -> list[str]:
    roles = evidence.get("packages") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    lines: list[str] = []
    if roles:
        parts = [
            f"`{row['name']}`（{row['role_label']}，被项目内包依赖 {row['fan_in']} 处）"
            for row in roles[:4]
        ]
        lines.append("- **依赖角色**：" + "、".join(parts) + "。")
    if invariants:
        example = invariants[0]
        lines.append(
            f"- **不变量**：共 {len(invariants)} 条{_theme_text(invariants, 'kind')}；"
            f"示例 `{example['anchor']}`：{_clip(example.get('text'), 60)}。"
        )
    else:
        lines.append("- **不变量**：源码清单未记录不变量。")
    if failures:
        example = failures[0]
        lines.append(
            f"- **失败入口**：共 {len(failures)} 条{_theme_text(failures, 'mode')}；"
            f"示例 `{example['anchor']}`：{_clip(example.get('reason'), 60) or '—'}。"
        )
    else:
        lines.append("- **失败入口**：源码清单未记录失败入口。")
    return lines
