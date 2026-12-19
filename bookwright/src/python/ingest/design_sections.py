"""Evidence-grounded architecture narrative and classic-design analysis for a chapter.

`chapter_body` assembles the deterministic tables and figures; this module turns the same
chapter facts into an evidence context (top substantive units with summaries, API and
coordinates, representative production call paths, invariants/failures and dependency
roles) and renders the `经典设计与风险要点` section. An LLM may draft the synthesis
paragraph through the `architecture` prose task; every fact, coordinate, table and
fallback sentence is derived from the inventory, so the section is still substantive when
the provider is absent.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Mapping

from ingest import source_model
from lib import _excerpt, _fsutil, _mdutil
from lib._lazy import config as _config

UNKNOWN_CELL = _mdutil.UNKNOWN_CELL
MODE_LABELS = {"throw": "`throw`", "throws": "声明 `throws`", "panic": "panic"}
KIND_LABELS = {"assert": "断言", "comment": "注释"}


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _clip(text: object, limit: int = 80) -> str:
    value = " ".join(str(text or "").split())
    return value if len(value) <= limit else value[: max(0, limit - 1)] + "…"


def _phrase(value: object, limit: int = 40) -> str:
    """A clipped sentence fragment with trailing punctuation removed for joining."""
    return _clip(value, limit).rstrip("。；;，,.") or "—"


def _norm_rel(value: object) -> str:
    return str(value or "").replace("\\", "/")


def _is_test_rel(rel: object) -> bool:
    path = _norm_rel(rel)
    if not path:
        return False
    return source_model.is_test_unit({"file": os.path.basename(path), "rel": path})


def _anchor(rel: object, line: object) -> str:
    path = _norm_rel(rel)
    lineno = _int(line)
    if not path:
        return ""
    return f"{path}:{lineno}" if lineno > 0 else path


def _fact_anchor(row: Mapping) -> str:
    return _anchor(row.get("rel"), row.get("line")) or "无源码坐标"


def source_excerpt(unit: dict, limit: int = 60) -> str:
    """A bounded source excerpt around one class declaration, for a walkthrough draft."""
    rel = str(unit.get("rel") or "")
    if not rel:
        return ""
    try:
        root = _config.source_tree("src_main")
    except Exception:
        return ""
    try:
        lines = _fsutil.read_text_raw(os.path.join(root, rel)).split("\n")
    except OSError:
        return ""
    name = str(unit.get("name") or "")
    start = 0
    if name:
        name_re = re.compile(rf"\b{re.escape(name)}\b")
        kind_re = re.compile(r"\b(type|class|struct|enum|interface|trait|func)\b")
        for idx, line in enumerate(lines[:200]):
            if name_re.search(line) and kind_re.search(line):
                start = idx
                break
    return "\n".join(lines[start : start + limit])[:4000]


def walkthrough_paragraphs(
    cn: int,
    pkgs_sorted: list,
    *,
    enabled: bool,
    prose_fn: Callable[..., str],
    excerpt_fn: Callable[[dict], str],
    limit: int,
) -> list[str]:
    """Per-class LLM walkthrough paragraphs grounded in a source excerpt."""
    if not enabled:
        return []
    out: list[str] = []
    for pkg, unit in _ranked_walkthrough_units(pkgs_sorted):
        if len(out) >= limit:
            break
        evidence = source_model.evidence_for_unit(unit, package=pkg)
        name = evidence["name"]
        if not name:
            continue
        paragraph = prose_fn(
            "section",
            "",
            chapter=cn,
            cls=name,
            pkg=pkg,
            lines=f"{evidence['lines']:,}",
            methods=int(unit.get("public_methods") or evidence["public_api"]),
            summary=evidence["summary"] or "无",
            symbols=evidence["symbol"],
            anchors=evidence["anchor"],
            excerpt=excerpt_fn(unit) or "（无源码节选）",
        )
        if paragraph:
            out.append(paragraph)
    return out


def _ranked_walkthrough_units(pkgs_sorted: list) -> list[tuple[str, dict]]:
    pairs = [
        (pkg, unit)
        for pkg, info in pkgs_sorted
        for unit in source_model.substantive_units(info, units_key="key_classes")
    ]
    pairs.sort(
        key=lambda item: (
            -float(item[1].get("importance") or 0.0),
            -int(item[1].get("lines") or 0),
            str(item[1].get("name") or ""),
        )
    )
    return pairs


def _role_rows(packages: Mapping, pkgs_sorted: list) -> list[dict]:
    model = source_model.SourceModel(dict(packages))
    rows = []
    for pkg, info in pkgs_sorted:
        node = model.package_node(pkg)
        deps = info.get("depends_on")
        dep_names = sorted(str(name) for name in deps) if isinstance(deps, Mapping) else []
        internal = sum(
            1
            for edge in model.dependency_edges
            if edge.get("source") == pkg and edge.get("internal")
        )
        rows.append(
            {
                "name": pkg,
                "role": str(
                    node.get("role") or source_model.package_role(len(dep_names), internal)
                ),
                "role_label": source_model.role_label(node.get("role") or "module"),
                "fan_in": _int(node.get("fan_in")),
                "internal_dependencies": internal,
                "depends_on": dep_names,
                "lines": _int(info.get("lines")),
                "files": _int(info.get("files")),
                "summary": str(info.get("summary") or ""),
            }
        )
    return rows


def _path_in_files(rel: object, files: set[str] | None) -> bool:
    if files is None:
        return True
    path = _norm_rel(rel)
    return bool(path) and (path in files or os.path.basename(path) in files)


def _evidence_paths(
    pkgs_sorted: list, limit: int, selected_files: set[str] | None = None
) -> list[dict]:
    rows: list[dict] = []
    seen: set[tuple] = set()
    for pkg, info in pkgs_sorted:
        for raw in info.get("paths") or []:
            if not isinstance(raw, dict):
                continue
            if _is_test_rel(raw.get("entry_rel")) or _is_test_rel(raw.get("sink_rel")):
                continue
            if str(raw.get("broken_at") or "").strip():
                continue
            if not _path_in_files(raw.get("entry_rel"), selected_files) or not _path_in_files(
                raw.get("sink_rel"), selected_files
            ):
                continue
            entry = str(raw.get("entry") or "").strip()
            sink = str(raw.get("sink") or "").strip()
            if not entry or not sink:
                continue
            entry_anchor = _anchor(raw.get("entry_rel"), raw.get("entry_line")) or "无源码坐标"
            sink_anchor = _anchor(raw.get("sink_rel"), raw.get("sink_line")) or "无源码坐标"
            key = (pkg, entry, entry_anchor, sink, sink_anchor)
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "package": pkg,
                    "entry": entry,
                    "entry_anchor": entry_anchor,
                    "sink": sink,
                    "sink_anchor": sink_anchor,
                    "hops": max(0, _int(raw.get("hops"))),
                }
            )
    rows.sort(
        key=lambda row: (
            -row["hops"],
            row["entry"],
            row["sink"],
            row["entry_anchor"],
            row["sink_anchor"],
            row["package"],
        )
    )
    return rows[: max(0, int(limit))]


def _evidence_facts(pkgs_sorted: list, key: str) -> list[dict]:
    rows: list[dict] = []
    for pkg, info in pkgs_sorted:
        for raw in info.get(key) or []:
            if not isinstance(raw, dict):
                continue
            rel = _norm_rel(raw.get("rel"))
            if rel and _is_test_rel(rel):
                continue
            rows.append({**raw, "package": pkg, "anchor": _fact_anchor(raw)})
    return rows


def _evidence_dependencies(clean: Mapping, limit: int = 12) -> list[dict]:
    """Chapter-local dependency edges with the target package's role label."""
    model = source_model.SourceModel(dict(clean))
    names = {str(name) for name in clean}
    rows: list[dict] = []
    for edge in model.dependency_edges:
        source = str(edge.get("source") or "")
        if source not in names:
            continue
        target = str(edge.get("target") or "")
        internal = bool(edge.get("internal"))
        target_node = model.package_node(target) if internal else {}
        role = str(target_node.get("role") or "module") if internal else "external"
        rows.append(
            {
                "source": source,
                "target": target,
                "weight": _int(edge.get("weight")),
                "internal": internal,
                "target_role": role,
                "target_role_label": source_model.role_label(role) if internal else "外部依赖",
            }
        )
    rows.sort(key=lambda row: (-row["weight"], row["source"], row["target"]))
    return rows[: max(0, int(limit))]


def evidence_context(
    packages: Mapping,
    pkgs_sorted: list,
    *,
    max_units: int = 6,
    max_paths: int = 8,
    excerpt_fn: Callable[[dict], str] | None = None,
    selected_files: set[str] | None = None,
) -> dict:
    """Chapter evidence used by the synthesis prompt and the deterministic section."""
    clean = {str(name): info for name, info in (packages or {}).items() if isinstance(info, dict)}
    pairs = _ranked_walkthrough_units(pkgs_sorted)
    selected = pairs[: max(0, int(max_units))]
    units: list[dict] = []
    for pkg, unit in selected:
        evidence = source_model.evidence_for_unit(unit, package=pkg)
        rel = _norm_rel(unit.get("rel") or unit.get("file"))
        api_lines = unit.get("api_lines")
        row = {
            **evidence,
            "importance": round(float(unit.get("importance") or 0.0), 4),
            "call_degree": _int(unit.get("call_degree")),
            "rel": rel,
            "file": rel,
            "api_lines": dict(api_lines) if isinstance(api_lines, Mapping) else {},
        }
        if excerpt_fn is not None:
            row["excerpt"] = excerpt_fn(unit) or ""
        units.append(row)
    paths = _evidence_paths(pkgs_sorted, max_paths, selected_files=selected_files)
    invariants = _evidence_facts(pkgs_sorted, "invariants")
    failures = _evidence_facts(pkgs_sorted, "failures")
    dependencies = _evidence_dependencies(clean)
    symbols: list[str] = []
    anchors: list[str] = []
    for unit in units:
        if unit["symbol"] not in symbols:
            symbols.append(unit["symbol"])
        for anchor in unit["anchors"]:
            if anchor not in anchors:
                anchors.append(anchor)
    for row in [*paths, *invariants, *failures]:
        for key in ("entry_anchor", "sink_anchor", "anchor"):
            value = row.get(key)
            if value and value not in ("无源码坐标",) and value not in anchors:
                anchors.append(str(value))
    return {
        "packages": _role_rows(clean, pkgs_sorted),
        "units": units,
        "paths": paths,
        "dependencies": dependencies,
        "invariants": invariants,
        "failures": failures,
        "invariant_count": len(invariants),
        "failure_count": len(failures),
        "symbols": symbols,
        "anchors": anchors,
    }


def _role_phrase(rows: list[dict]) -> str:
    if not rows:
        return ""
    parts = [f"`{row['name']}`（{row['role_label']}，{row['lines']:,} 行）" for row in rows[:4]]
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
        role_detail = "、".join(f"`{row['name']}` 属{row['role_label']}" for row in roles[:4])
        paragraphs.append(
            f"本章覆盖 {len(roles)} 个包，依赖形态分布为：{_role_phrase(roles)}；{role_detail}，"
            "共同构成从入口到实现的职责边界。"
        )
    if units:
        top = units[0]
        second = units[1] if len(units) > 1 else None
        sentence = (
            f"数据模型以 `{top['name']}` 为主干（`{top['anchor']}`，{top['lines']:,} 行、"
            f"{top['public_api']} 个公开入口）"
        )
        if second is not None:
            sentence += (
                f"，`{second['name']}` 为下一级支撑（`{second['anchor']}`，"
                f"{second['lines']:,} 行、{second['public_api']} 个公开入口）"
            )
        paragraphs.append(sentence + "；其职责摘要与接口是理解本章协作关系的起点。")
    if paths:
        path = paths[0]
        paragraphs.append(
            f"关键流程从 `{path['entry']}`（`{path['entry_anchor']}`）经 "
            f"{path['hops']} 跳到 `{path['sink']}`（`{path['sink_anchor']}`），"
            "这条链把上述组件串成可验证的执行路径。"
        )
    else:
        paragraphs.append("本章源码清单未记录生产调用路径，协作关系需按类型表与依赖方向补读。")
    risk_parts = []
    if invariants:
        kinds = _theme_text(invariants, "kind")
        risk_parts.append(
            f"不变量 {len(invariants)} 条{kinds}，例如 `{invariants[0]['anchor']}` 处约束了"
            f"「{_clip(invariants[0].get('text'), 40)}」"
        )
    else:
        risk_parts.append("源码清单未记录不变量")
    if failures:
        modes = _theme_text(failures, "mode")
        reason = _clip(failures[0].get("reason") or failures[0].get("type"), 40)
        risk_parts.append(
            f"失败入口 {len(failures)} 条{modes}，例如 `{failures[0]['anchor']}` 的「{reason}」"
        )
    else:
        risk_parts.append("源码清单未记录失败入口")
    paragraphs.append("设计取舍与风险集中在接口边界与错误路径：" + "；".join(risk_parts) + "。")
    return "\n\n".join(paragraphs)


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
    detail = (
        f"`{unit['package']}@{unit['name']}`（{unit.get('kind', 'unknown')}，"
        f"{unit['symbol']} @ {unit['anchor']}，{unit['lines']:,} 行、"
        f"{unit['public_api']} 个公开入口、调用关联 {unit.get('call_degree', 0)} 条"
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
            f"`{row['name']}`={row['role_label']}（被依赖 {row['fan_in']} 处）" for row in roles[:6]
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
            f"`{row['source']}`→`{row['target']}`（{row['target_role_label']}，{row['weight']} 次）"
            for row in dependencies[:5]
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
            str(unit.get("excerpt") or "")[:1200] for unit in units[:2] if unit.get("excerpt")
        )
        or "无",
    }


def excerpt_block(unit: Mapping) -> list[str]:
    """A fresh, source-verified excerpt around one unit's first recorded API line."""
    rel = _norm_rel(unit.get("rel") or unit.get("file"))
    if not rel:
        return []
    api_lines = unit.get("api_lines") if isinstance(unit.get("api_lines"), Mapping) else {}
    lines = [_int(value) for value in api_lines.values()] if api_lines else []
    lines = [line for line in lines if line > 0]
    if not lines:
        return []
    span = _excerpt.first_span(rel, min(lines))
    if span is None:
        return []
    block = _excerpt.block(rel, span[0], span[1])
    return block.splitlines() if block else []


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
            f"本章记录 {len(paths)} 条代表性生产调用路径，主链从 `{lead['entry']}`"
            f"（`{lead['entry_anchor']}`）经 {lead['hops']} 跳到 `{lead['sink']}`"
            f"（`{lead['sink_anchor']}`）"
        )
        if len(paths) > 1:
            second = paths[1]
            sentence += (
                f"，另一条从 `{second['entry']}` 到 `{second['sink']}`（{second['hops']} 跳）"
            )
        target_unit = str(units[0].get("name") or "") if units else ""
        tail = (
            f"；调用方沿这些入口进入，再把请求转交给 `{target_unit}` 等实现单元。"
            if target_unit
            else "；调用方沿这些入口进入，再把请求转交给对应的实现单元。"
        )
        paragraphs.append(sentence + tail)
    else:
        paragraphs.append(
            "本章源码清单未记录可解析的生产调用路径，协作关系按核心单元与依赖方向归纳。"
        )
    if units:
        leaders = "、".join(
            f"`{unit['name']}`（`{unit['anchor']}`，{unit['lines']:,} 行、"
            f"{unit['public_api']} 个公开入口）"
            for unit in units[:3]
        )
        paragraphs.append(
            f"子系统协作围绕 {leaders}展开：调用方从公开入口进入后，先落到这些单元的职责边界，"
            "再沿下方的调用路径与依赖方向传递控制与数据。"
        )
    if dependencies:
        top_dep = dependencies[0]
        paragraphs.append(
            f"依赖协作中引用次数最高的一条是 `{top_dep['source']}` → `{top_dep['target']}`"
            f"（{top_dep['target_role_label']}，{top_dep['weight']} 次），"
            "调用跨越当前包时沿这一方向传递控制与数据。"
        )
    elif roles:
        paragraphs.append(f"本章包的分层角色为：{_role_phrase(roles)}。")
    constraints: list[str] = []
    if invariants:
        example = invariants[0]
        constraints.append(
            f"不变量共 {len(invariants)} 条{_theme_text(invariants, 'kind')}，"
            f"示例 `{example['anchor']}`：{_phrase(example.get('text'), 40)}"
        )
    else:
        constraints.append("源码清单未记录不变量")
    if failures:
        example = failures[0]
        constraints.append(
            f"失败入口共 {len(failures)} 条{_theme_text(failures, 'mode')}，"
            f"示例 `{example['anchor']}`："
            f"{_phrase(example.get('reason') or example.get('type'), 40)}"
        )
    else:
        constraints.append("源码清单未记录失败入口")
    paragraphs.append("流程约束与失败点落在上述路径的边界处：" + "；".join(constraints) + "。")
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
            f"约束侧记录 {len(invariants)} 条不变量{_theme_text(invariants, 'kind')}，"
            f"示例 `{example['anchor']}`：{_phrase(example.get('text'), 40)}；"
            f"这类约束（见 `{example['anchor']}`）把实现自由度换成可验证的边界，"
            "也增加了修改时要维护的条件"
        )
    else:
        parts.append("源码清单未记录不变量")
    if failures:
        example = failures[0]
        parts.append(
            f"失败侧记录 {len(failures)} 条入口{_theme_text(failures, 'mode')}，"
            f"示例 `{example['anchor']}`："
            f"{_phrase(example.get('reason') or example.get('type'), 40)}；"
            f"错误处理集中在 `{example['anchor']}` 这类入口，调用方需要承担对应的失败分支"
        )
    else:
        parts.append("源码清单未记录失败入口")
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
        sentence = (
            f"本章的核心设计围绕 `{top['name']}`（`{top['anchor']}`，{top['lines']:,} 行、"
            f"{top['public_api']} 个公开入口、调用关联 {top.get('call_degree', 0)} 条）展开"
        )
        if len(units) > 1:
            second = units[1]
            sentence += (
                f"，并以 `{second['name']}`（`{second['anchor']}`，{second['lines']:,} 行、"
                f"{second['public_api']} 个公开入口）为下一级支撑"
            )
        tail = f"；主要行为集中在 `{top['name']}` 等单元里，扩展时需要同步检查它们的调用方。"
        paragraphs.append(sentence + tail)
    else:
        paragraphs.append("本章未记录可列出的实质单元，设计取舍需结合完整源码清单判断。")
    if roles:
        top_role = _top_role(roles)
        if top_role is not None:
            paragraphs.append(
                f"依赖角色上，{_role_phrase(roles)}；其中 `{top_role['name']}` 被依赖 "
                f"{top_role['fan_in']} 处，包之间的依赖方向决定了改动传播的范围。"
            )
    if dependencies:
        top_dep = dependencies[0]
        paragraphs.append(
            f"主要依赖关系是 `{top_dep['source']}` → `{top_dep['target']}`"
            f"（{top_dep['target_role_label']}，{top_dep['weight']} 次引用），"
            "它限定了组件复用的边界与重构时的影响范围。"
        )
    constraint_text = _tradeoff_constraint_text(invariants, failures)
    paragraphs.append("权衡集中在约束与失败处理上：" + "；".join(constraint_text) + "。")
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
            f"- **调用路径**：共 {len(paths)} 条，示例 `{example['entry']}` → "
            f"`{example['sink']}`（{example['hops']} 跳，`{example['entry_anchor']}` → "
            f"`{example['sink_anchor']}`）。"
        )
    else:
        lines.append("- **调用路径**：源码清单未记录生产调用路径。")
    if dependencies:
        example = dependencies[0]
        lines.append(
            f"- **依赖协作**：共 {len(dependencies)} 条，示例 `{example['source']}` → "
            f"`{example['target']}`（{example['target_role_label']}，"
            f"{example['weight']} 次）。"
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
        lines.append(
            f"- **核心单元**：`{top['name']}`（`{top['anchor']}`，{top['lines']:,} 行、"
            f"{top['public_api']} 个公开入口、调用关联 {top.get('call_degree', 0)} 条）。"
        )
    else:
        lines.append("- **核心单元**：本章未记录可列出的实质单元。")
    top_role = _top_role(roles)
    if top_role is not None:
        lines.append(
            f"- **依赖方向**：`{top_role['name']}` 为{top_role['role_label']}，"
            f"被依赖 {top_role['fan_in']} 处；本章共记录 {len(dependencies)} 条包间依赖。"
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


def selected_unit_files(
    pkgs_sorted: list, selectors: list[str] | tuple[str, ...]
) -> set[str] | None:
    """Files of the chapter's selected units when any selector splits a package by unit."""
    if not any("@" in str(selector) for selector in selectors):
        return None
    files: set[str] = set()
    for _pkg, info in pkgs_sorted or []:
        for unit in info.get("key_classes") or []:
            rel = _norm_rel(unit.get("rel") or unit.get("file"))
            if rel:
                files.update((rel, os.path.basename(rel)))
    return files or None


def chapter_evidence(
    packages: Mapping,
    pkgs_sorted: list,
    generation: Mapping,
    excerpt_fn: Callable[[dict], str] | None = None,
    *,
    selected_files: set[str] | None = None,
) -> dict:
    """Evidence context with the generation budgets for units and representative paths."""
    return evidence_context(
        packages,
        pkgs_sorted,
        max_units=_int(generation.get("max_walkthrough_units", 6)),
        max_paths=_int(generation.get("max_flow_paths", 8)),
        excerpt_fn=excerpt_fn,
        selected_files=selected_files,
    )


def chapter_evidence_for(
    ctx: Mapping, generation: Mapping, excerpt_fn: Callable[[dict], str] | None = None
) -> dict:
    """Evidence context for a concrete chapter, narrowed to its selected unit files."""
    chapter_file = str(ctx.get("chapter_file") or "")
    selectors = _config.chapter_packages().get(chapter_file) or [] if chapter_file else []
    return chapter_evidence(
        ctx.get("packages") or {},
        ctx.get("pkgs_sorted") or [],
        generation,
        excerpt_fn,
        selected_files=selected_unit_files(ctx.get("pkgs_sorted") or [], selectors),
    )


def _dependency_rows(dependencies: list[dict], limit: int = 6) -> list[list[str]]:
    return [
        [
            f"`{row['source']}`",
            f"`{row['target']}`",
            str(row["target_role_label"]),
            str(row["weight"]),
            "内部" if row["internal"] else "外部",
        ]
        for row in dependencies[:limit]
    ]


def flows_section(
    cn: int,
    number: int,
    ctx: Mapping,
    *,
    evidence: dict,
    prose_fn: Callable[..., str],
    mark: Callable[[str, list[str]], list[str]],
    table: Callable[[list[str], list[list[str]]], list[str]],
    intro: str = "",
) -> list[str]:
    """The `关键流程与协作机制` section: drafted flow narrative plus grounded evidence."""
    drafted = prose_fn("flows", flows_fallback(evidence), **_prompt_facts(ctx, evidence))
    out = [f"## {cn}.{number} 关键流程与协作机制", ""]
    out += [intro, ""] if intro else []
    out += [drafted, ""]

    lines: list[str] = ["**代表性调用路径**", ""]
    paths = evidence.get("paths") or []
    if paths:
        lines += [
            f"- `{row['entry']}`（`{row['entry_anchor']}`）→ `{row['sink']}`"
            f"（`{row['sink_anchor']}`），{row['hops']} 跳"
            for row in paths[:8]
        ]
    else:
        lines.append("本章源码清单未记录生产调用路径。")
    lines += ["", "**依赖协作关系**", ""]
    dependencies = evidence.get("dependencies") or []
    if dependencies:
        lines += [
            f"- `{row['source']}` → `{row['target']}`（{row['target_role_label']}，"
            f"{row['weight']} 次，{'内部' if row['internal'] else '外部'}）"
            for row in dependencies[:8]
        ]
    else:
        lines.append("本章源码清单未记录包间依赖。")
    lines += ["", "**流程约束与失败点**", "", *_flow_bullets(evidence)]
    out += mark("flows-evidence", lines)
    out.append("")
    return out


def tradeoffs_section(
    cn: int,
    number: int,
    ctx: Mapping,
    *,
    evidence: dict,
    prose_fn: Callable[..., str],
    mark: Callable[[str, list[str]], list[str]],
    table: Callable[[list[str], list[list[str]]], list[str]],
    intro: str = "",
) -> list[str]:
    """The `经典设计与权衡` section: drafted design narrative plus grounded evidence."""
    drafted = prose_fn("tradeoffs", tradeoffs_fallback(evidence), **_prompt_facts(ctx, evidence))
    out = [f"## {cn}.{number} 经典设计与权衡", ""]
    out += [intro, ""] if intro else []
    out += [drafted, ""]

    lines: list[str] = ["**核心设计证据**", ""]
    units = evidence.get("units") or []
    if units:
        lines += [
            f"- `{unit['name']}`（`{unit['package']}`，{unit.get('kind') or ''}，"
            f"{unit['lines']:,} 行、{unit['public_api']} 个公开入口、"
            f"调用关联 {unit.get('call_degree', 0)} 条，`{unit['anchor']}`）："
            f"{unit.get('summary') or UNKNOWN_CELL}"
            for unit in units[:8]
        ]
    else:
        lines.append("本章未记录可列出的实质类型单元。")
    lines += ["", "**权衡与约束要点**", "", *_tradeoff_bullets(evidence)]
    out += mark("tradeoffs-evidence", lines)
    out.append("")
    return out


def longform_sections(
    cn: int,
    number: int,
    ctx: Mapping,
    *,
    evidence: dict,
    prose_fn: Callable[..., str],
    mark: Callable[[str, list[str]], list[str]],
    table: Callable[[list[str], list[list[str]]], list[str]],
    tpl: Callable[..., str] | None = None,
) -> list[str]:
    """The flows/collaboration section followed by the classic-design/trade-off section."""
    facts = {
        "paths": len(evidence.get("paths") or []),
        "units": len(evidence.get("units") or []),
        "deps": len(evidence.get("dependencies") or []),
        "pkgs": len(ctx.get("packages") or {}),
        "lines": ctx.get("facts", {}).get("lines", "0"),
    }
    flows_intro = tpl("flows_intro", FLOWS_INTRO, **facts) if tpl else FLOWS_INTRO.format(**facts)
    trade_intro = (
        tpl("tradeoffs_intro", TRADEOFFS_INTRO, **facts) if tpl else TRADEOFFS_INTRO.format(**facts)
    )
    kwargs = {"evidence": evidence, "prose_fn": prose_fn, "mark": mark, "table": table}
    out = flows_section(cn, number, ctx, intro=flows_intro, **kwargs)
    out += tradeoffs_section(cn, number + 1, ctx, intro=trade_intro, **kwargs)
    return out


def design_section(
    cn: int,
    number: int,
    ctx: Mapping,
    *,
    evidence: dict,
    prose_fn: Callable[..., str],
    mark: Callable[[str, list[str]], list[str]],
    table: Callable[[list[str], list[list[str]]], list[str]],
    excerpt_lines: Callable[[Mapping], list[str]] | None = None,
) -> list[str]:
    """The `经典设计与风险要点` section: drafted synthesis plus grounded evidence."""
    heading = f"## {cn}.{number} 经典设计与风险要点"
    facts = _prompt_facts(ctx, evidence)
    drafted = prose_fn("architecture", synthesis_fallback(evidence), **facts)
    out = [heading, "", drafted, ""]

    units = evidence.get("units") or []
    out += ["**核心类型与证据坐标**", ""]
    if units:
        out += [
            f"- `{unit['name']}`（`{unit['package']}`，{unit['lines']:,} 行、"
            f"{unit['public_api']} 个公开入口，`{unit['anchor']}`）："
            f"{unit.get('summary') or UNKNOWN_CELL}"
            for unit in units
        ]
    else:
        out.append("本章未记录可列出的实质类型单元。")
    out.append("")

    paths = evidence.get("paths") or []
    out += ["**关键协作路径**", ""]
    if paths:
        out += [
            f"- `{row['entry']}`（`{row['entry_anchor']}`）→ `{row['sink']}`"
            f"（`{row['sink_anchor']}`），{row['hops']} 跳"
            for row in paths[:6]
        ]
    else:
        out.append("本章源码清单未记录生产调用路径。")
    out.append("")

    out += mark("design-risks", ["**设计约束与风险要点**", "", *_risk_bullets(evidence)])
    out.append("")
    render_excerpt = excerpt_lines or excerpt_block
    if units:
        block = render_excerpt(units[0])
        if block:
            unit = units[0]
            out += [
                f"以下摘录对应 `{unit['anchor']}`，用于核对实现与注释摘要是否一致：",
                "",
                *block,
                "",
                (
                    f"该摘录来自 `{unit['name']}` 的主入口附近，阅读时先对照上文的职责判断，"
                    "再沿调用路径核对参数与返回值。"
                ),
                "",
            ]
    return out


def _risk_bullets(evidence: dict) -> list[str]:
    roles = evidence.get("packages") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    lines: list[str] = []
    if roles:
        parts = [
            f"`{row['name']}`（{row['role_label']}，被依赖 {row['fan_in']} 处）"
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
