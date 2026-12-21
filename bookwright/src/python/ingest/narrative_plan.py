#!/usr/bin/env python3
"""Narrative and diagram plans derived from source facts (no model calls).

The generator's model for a chapter is not a package table: it is a short title, an
ordered mechanism story and structured diagrams whose nodes/edges carry source anchors.
This module reuses the existing inventory/outline facts and `mechanism_dossier`; it only
reshapes them into `NarrativePlan` and `DiagramSpec` dicts so renderers and templates can
stop assembling prose directly from package statistics.
"""

from __future__ import annotations

from collections.abc import Mapping

from ingest import mechanism_dossier, source_model
from lib import _config, _excerpt

MAX_UNITS = 8
MAX_FLOW_CALLS = 8
MAX_MECHANISMS = 3


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _tpl(key: str, fallback: str, **facts: str) -> str:
    """Diagram title/caption pattern from templates.toml, or the built-in fallback."""
    try:
        raw = str(_config.templates().get(key) or fallback)
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        raw = fallback
    try:
        return raw.format(**facts)
    except (KeyError, ValueError):
        return fallback.format(**facts)


def _role_label(info: Mapping) -> str:
    explicit = str(info.get("role_label") or "").strip()
    if explicit:
        return explicit
    role = str(info.get("role") or "module")
    try:
        return source_model.role_label(role)
    except (AttributeError, KeyError, ValueError):
        return role


def _anchor(rel: object, line: object) -> str:
    path = str(rel or "").replace("\\", "/").strip()
    if not path or path == ".":
        return ""
    lineno = _int(line)
    return f"{path}:{lineno}" if lineno > 0 else path


def _normalise_path(row: Mapping) -> dict:
    """Normalise outline/inventory path rows so entry/sink anchors are present."""
    out = dict(row)
    if not out.get("entry_anchor"):
        out["entry_anchor"] = _anchor(
            out.get("entry_rel") or out.get("entry_file") or out.get("rel"),
            out.get("entry_line") or out.get("entry_line_no") or out.get("line"),
        )
    if not out.get("sink_anchor"):
        out["sink_anchor"] = _anchor(
            out.get("sink_rel") or out.get("sink_file") or out.get("rel"),
            out.get("sink_line") or out.get("sink_line_no") or out.get("line"),
        )
    return out


def _method_excerpt(call: object, anchor: object) -> str:
    """Complete method text at one source anchor, or empty when the tree is unavailable."""
    rel, sep, line = str(anchor or "").rpartition(":")
    if not sep or not rel or not line.isdigit():
        return ""
    try:
        return _excerpt.complete_text(rel, int(line)) or ""
    except (OSError, ValueError):
        return ""


def _unit_anchor(unit: Mapping) -> str:
    rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    line = _int(unit.get("line") or unit.get("declaration_line") or 0)
    if rel and line > 0:
        return f"{rel}:{line}"
    return rel


def _package_nodes(packages: Mapping[str, Mapping]) -> list[dict]:
    nodes: list[dict] = []
    for name, info in sorted(packages.items()):
        clean = info if isinstance(info, Mapping) else {}
        nodes.append(
            {
                "id": f"pkg:{name}",
                "label": str(name),
                "kind": "package",
                "group": _role_label(clean),
                "detail": (f"{_int(clean.get('files'))} 文件 · {_int(clean.get('lines')):,} 行"),
                "anchor": _anchor(clean.get("path"), 0),
            }
        )
    return nodes


def _layers_diagram(packages: Mapping[str, Mapping]) -> dict | None:
    if not packages:
        return None
    nodes = _package_nodes(packages)
    profiles = source_model.dependency_profiles(dict(packages))
    edges: list[dict] = []
    for source in sorted(packages):
        profile = profiles.get(source) or {}
        for row in profile.get("internal_dependencies") or []:
            target = str(row.get("target") or "")
            if not target:
                continue
            edges.append(
                {
                    "from": f"pkg:{source}",
                    "to": f"pkg:{target}",
                    "kind": "dependency",
                    "label": str(_int(row.get("weight"))),
                    "anchor": f"{source}->{target}",
                }
            )
    return {
        "kind": "layers",
        "title": _tpl("diagram_layers_title", "模块分层与依赖方向"),
        "caption": _tpl("diagram_layers_caption", "标注模块分层与依赖方向"),
        "nodes": nodes,
        "edges": edges,
        "legend": ["分组框为职责层", "箭头为项目内包依赖", "数字为引用次数"],
        "evidence": sorted({node["anchor"] for node in nodes if node["anchor"]}),
    }


def _substantive_pairs(
    packages: Mapping[str, Mapping],
) -> list[tuple[str, Mapping]]:
    pairs: list[tuple[str, Mapping]] = []
    for package, info in sorted(packages.items()):
        clean = dict(info) if isinstance(info, Mapping) else {}
        for unit in source_model.substantive_units(clean):
            if isinstance(unit, Mapping) and str(unit.get("name") or "").strip():
                pairs.append((package, dict(unit)))
    pairs.sort(
        key=lambda item: (
            -float(item[1].get("importance") or 0.0),
            -_int(item[1].get("lines")),
            str(item[0]),
            str(item[1].get("name") or ""),
        )
    )
    return pairs[:MAX_UNITS]


def _structure_diagram(packages: Mapping[str, Mapping]) -> dict | None:
    pairs = _substantive_pairs(packages)
    if not pairs:
        return None
    nodes: list[dict] = []
    ids: dict[tuple[str, str], str] = {}
    anchors: dict[str, str] = {}
    for package, unit in pairs:
        unit = dict(unit)
        name = str(unit.get("name") or "")
        node_id = f"type:{package}.{name}"
        ids[(package, name)] = node_id
        anchors[node_id] = _unit_anchor(unit)
        nodes.append(
            {
                "id": node_id,
                "label": name,
                "kind": source_model.unit_kind(unit),
                "group": package,
                "detail": (
                    f"{_int(unit.get('lines')):,} 行 · "
                    f"{source_model.public_api_count(unit)} 个公开入口"
                ),
                "anchor": _unit_anchor(unit),
            }
        )
    edges: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for package, info in sorted(packages.items()):
        clean = info if isinstance(info, Mapping) else {}
        for row in clean.get("paths") or []:
            if not isinstance(row, Mapping):
                continue
            entry_owner = str(row.get("entry") or "").split(".", 1)[0]
            sink_owner = str(row.get("sink") or "").split(".", 1)[0]
            left = ids.get((package, entry_owner))
            right = ids.get((package, sink_owner))
            if not left or not right or left == right or (left, right) in seen:
                continue
            seen.add((left, right))
            edges.append(
                {
                    "from": left,
                    "to": right,
                    "kind": "calls",
                    "label": "调用",
                    "anchor": str(row.get("entry_anchor") or ""),
                }
            )
    for package, info in sorted(packages.items()):
        clean = info if isinstance(info, Mapping) else {}
        for row in clean.get("interface_impls") or []:
            if not isinstance(row, Mapping):
                continue
            iface = str(row.get("interface") or "")
            right = ids.get((package, iface))
            if not right:
                continue
            for implementer in row.get("implementers") or []:
                left = ids.get((package, str(implementer)))
                if not left or left == right or (left, right) in seen:
                    continue
                seen.add((left, right))
                edges.append(
                    {
                        "from": left,
                        "to": right,
                        "kind": "implements",
                        "label": "实现",
                        "anchor": anchors.get(right) or anchors.get(left) or "",
                    }
                )
    return {
        "kind": "structure",
        "title": _tpl("diagram_structure_title", "核心类型与协作关系"),
        "caption": _tpl("diagram_structure_caption", "梳理核心类型与协作关系"),
        "nodes": nodes,
        "edges": edges[:MAX_UNITS],
        "legend": ["分组为所属包", "节点为真实类型/函数", "箭头为可证调用"],
        "evidence": sorted({node["anchor"] for node in nodes if node["anchor"]}),
    }


def _anchor_map(item: Mapping) -> dict[str, str]:
    anchors: dict[str, str] = {}
    if item.get("entry") and item.get("entry_anchor"):
        anchors[str(item["entry"])] = str(item["entry_anchor"])
    for chain in mechanism_dossier.chains_of(item):
        for step in chain:
            call = str(step.get("call") or "")
            anchor = str(step.get("anchor") or "")
            if call and anchor and call not in anchors:
                anchors[call] = anchor
    return anchors


def _flow_diagram(item: Mapping | None) -> dict | None:
    if not item:
        return None
    entry = str(item.get("entry") or "")
    entry_anchor = str(item.get("entry_anchor") or "")
    if not entry:
        return None
    plan = mechanism_dossier.call_plan(str(item.get("entry_body") or ""), limit=MAX_FLOW_CALLS)
    anchors = _anchor_map(item)
    main = list(plan.get("main") or [])
    if not main:
        main = [
            str(step.get("call") or "")
            for chain in mechanism_dossier.chains_of(item)[:1]
            for step in chain[1:]
            if step.get("call")
        ][:MAX_FLOW_CALLS]
    conditional = list(plan.get("conditional") or [])
    nodes: list[dict] = [
        {
            "id": f"call:{entry}",
            "label": entry,
            "kind": "entry",
            "group": "入口",
            "detail": "入口方法",
            "anchor": entry_anchor,
        }
    ]
    edges: list[dict] = []
    previous = f"call:{entry}"
    for index, call in enumerate(main, start=1):
        node_id = f"call:main:{index}:{call}"
        nodes.append(
            {
                "id": node_id,
                "label": call,
                "kind": "main",
                "group": "可证主干",
                "detail": f"第 {index} 步",
                "anchor": anchors.get(call) or entry_anchor,
            }
        )
        edges.append(
            {
                "from": previous,
                "to": node_id,
                "kind": "main",
                "label": "顺序调用",
                "anchor": anchors.get(call) or entry_anchor,
            }
        )
        previous = node_id
    for index, call in enumerate(conditional, start=1):
        node_id = f"call:conditional:{index}:{call}"
        nodes.append(
            {
                "id": node_id,
                "label": call,
                "kind": "conditional",
                "group": "条件/失败分支",
                "detail": "仅条件或失败路径进入",
                "anchor": anchors.get(call) or entry_anchor,
            }
        )
        edges.append(
            {
                "from": f"call:{entry}",
                "to": node_id,
                "kind": "conditional",
                "label": "条件/失败分支",
                "anchor": anchors.get(call) or entry_anchor,
            }
        )
    return {
        "kind": "flow",
        "title": _tpl("diagram_flow_title", "{entry} 主路径与条件分支", entry=entry),
        "caption": _tpl(
            "diagram_flow_caption",
            "梳理{entry} 主路径与条件分支",
            entry=entry,
        ),
        "nodes": nodes,
        "edges": edges,
        "legend": ["入口节点", "顺序实线为可证主干", "分支线为条件或失败路径"],
        "evidence": sorted({node["anchor"] for node in nodes if node["anchor"]}),
    }


def _mechanism_plan(item: Mapping) -> dict:
    entry = str(item.get("entry") or "")
    plan = mechanism_dossier.call_plan(str(item.get("entry_body") or ""), limit=MAX_FLOW_CALLS)
    sinks = [
        {"name": str(row.get("name") or ""), "anchor": str(row.get("anchor") or "")}
        for row in (item.get("sinks") or [])
        if isinstance(row, Mapping) and row.get("name")
    ]
    invariants = [
        {"text": str(row.get("text") or ""), "anchor": str(row.get("anchor") or "")}
        for row in (item.get("invariants") or [])
        if isinstance(row, Mapping)
    ]
    failures = [
        {
            "type": str(row.get("type") or row.get("kind") or ""),
            "reason": str(row.get("reason") or row.get("text") or ""),
            "anchor": str(row.get("anchor") or ""),
        }
        for row in (item.get("failures") or [])
        if isinstance(row, Mapping)
    ]
    return {
        "name": entry,
        "title": f"{entry} 机制",
        "entry": entry,
        "entry_anchor": str(item.get("entry_anchor") or ""),
        "path_count": _int(item.get("path_count")),
        "main_calls": list(plan.get("main") or []),
        "conditional_calls": list(plan.get("conditional") or []),
        "state_effects": [row["name"] for row in sinks],
        "state_changes": mechanism_dossier.state_changes(
            str(item.get("entry_body") or ""), limit=8
        ),
        "sinks": sinks,
        "invariants": invariants,
        "failures": failures,
    }


def build_narrative_plan(
    packages: Mapping | None,
    *,
    paths: list[dict] | None = None,
    invariants: list[dict] | None = None,
    failures: list[dict] | None = None,
    title: str = "",
    blurb: str = "",
    max_mechanisms: int = MAX_MECHANISMS,
) -> dict:
    """Build one chapter's narrative/diagram plan from facts; never calls a model."""
    clean = {
        str(name): info for name, info in (packages or {}).items() if isinstance(info, Mapping)
    }
    all_paths = [_normalise_path(row) for row in (paths or []) if isinstance(row, Mapping)]
    all_invariants = list(invariants or [])
    all_failures = list(failures or [])
    for info in clean.values():
        all_paths.extend(
            _normalise_path(row)
            for row in (info.get("paths") or [])
            if isinstance(row, Mapping)
        )
        all_invariants.extend(
            dict(row) for row in (info.get("invariants") or []) if isinstance(row, Mapping)
        )
        all_failures.extend(
            dict(row) for row in (info.get("failures") or []) if isinstance(row, Mapping)
        )
    mechanisms = mechanism_dossier.build_mechanisms(
        all_paths,
        all_invariants,
        all_failures,
        limit=max(0, _int(max_mechanisms)),
        excerpt_fn=_method_excerpt,
    )
    mechanism_plans = [_mechanism_plan(item) for item in mechanisms]
    diagrams = [
        diagram
        for diagram in (
            _layers_diagram(clean),
            _structure_diagram(clean),
            _flow_diagram(mechanisms[0] if mechanisms else None),
        )
        if diagram
    ]
    return {
        "title": str(title).strip(),
        "blurb": str(blurb).strip(),
        "packages": sorted(clean),
        "mechanisms": mechanism_plans,
        "diagrams": diagrams,
        "diagram_kinds": [str(diagram["kind"]) for diagram in diagrams],
        "evidence": sorted(
            {anchor for diagram in diagrams for anchor in (diagram.get("evidence") or []) if anchor}
        ),
    }
