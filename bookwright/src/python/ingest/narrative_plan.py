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

from ingest import mechanism_dossier, outline, source_model
from lib import _config, _excerpt

MAX_UNITS = 8
MAX_FLOW_CALLS = 12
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


def _scope_files(info: Mapping) -> set[str] | None:
    """Files named by a unit-split chapter package (None means the whole package)."""
    scoped = {
        str(rel).replace("\\", "/")
        for rel in (info.get("selected_files") or [])
        if str(rel).strip()
    }
    return scoped or None


def _in_scope(rel: object, scope: set[str] | None) -> bool:
    if scope is None:
        return True
    path = str(rel or "").replace("\\", "/")
    if not path:
        return False
    return path in scope or path.rsplit("/", 1)[-1] in {item.rsplit("/", 1)[-1] for item in scope}


def _package_nodes(packages: Mapping[str, Mapping]) -> list[dict]:
    nodes: list[dict] = []
    for name, info in sorted(packages.items()):
        clean = info if isinstance(info, Mapping) else {}
        scope = _scope_files(clean)
        detail = f"{_int(clean.get('files'))} 文件 · {_int(clean.get('lines')):,} 行"
        selected_lines = _int(clean.get("selected_lines"))
        if selected_lines > 0:
            detail += f"（本章 {selected_lines:,} 行）"
        classes = [
            str(unit.get("name"))
            for unit in (clean.get("key_classes") or clean.get("unit_surface") or [])
            if isinstance(unit, Mapping)
            and str(unit.get("name") or "")
            and unit.get("kind") != "const"
            and _in_scope(unit.get("rel") or unit.get("file"), scope)
        ][:3]
        if classes:
            detail += " · 核心：" + "、".join(classes)
        nodes.append(
            {
                "id": f"pkg:{name}",
                "label": str(name),
                "kind": "package",
                "group": _role_label(clean),
                "detail": detail,
                "anchor": _anchor(clean.get("path"), 0),
            }
        )
    return nodes


def _path_anchor(row: Mapping, *fields: str) -> str:
    """First real source coordinate carried by a path-step row, or ''."""
    for field in fields:
        value = row.get(field)
        if value:
            text = str(value).strip()
            if ":" in text:
                rel, _sep, line = text.rpartition(":")
                if rel and line.isdigit() and int(line) > 0:
                    return text
    return _anchor(row.get("rel"), row.get("line"))


def _step_call(step: Mapping) -> str:
    return str(step.get("call") or "").strip()


def _package_of_file(rel: object, packages: Mapping[str, Mapping]) -> str:
    path = str(rel or "").replace("\\", "/").lstrip("./")
    if not path:
        return ""
    best = ""
    best_len = -1
    for name, info in packages.items():
        base = str((info or {}).get("path") or "").replace("\\", "/").strip("./")
        if base in ("", "."):
            if best_len < 0:
                best, best_len = str(name), 0
            continue
        if path == base or path.startswith(base.rstrip("/") + "/"):
            if len(base) > best_len:
                best, best_len = str(name), len(base)
    return best


def _cross_package_anchors(
    packages: Mapping[str, Mapping], paths: list[dict] | None
) -> dict[tuple[str, str], str]:
    cross_anchors: dict[tuple[str, str], str] = {}
    extra = list(paths or [])
    package_paths: list[tuple[str, Mapping]] = []
    for pkg, info in sorted(packages.items()):
        clean = info if isinstance(info, Mapping) else {}
        package_paths.extend(
            (str(pkg), r) for r in (clean.get("paths") or []) if isinstance(r, Mapping)
        )
        package_paths.extend(
            (str(pkg), r)
            for r in extra
            if isinstance(r, Mapping) and str(r.get("package") or "") == str(pkg)
        )
    for source, row in package_paths:
        if str(row.get("broken_at") or "").strip():
            continue
        target = _package_of_file(row.get("sink_rel"), packages)
        if not target or target == source or target not in packages:
            continue
        for step in reversed([dict(s) for s in (row.get("steps") or []) if isinstance(s, Mapping)]):
            anchor = _path_anchor(step, "anchor")
            if anchor:
                cross_anchors.setdefault((source, target), anchor)
                break
    return cross_anchors


def _layers_diagram(
    packages: Mapping[str, Mapping], paths: list[dict] | None = None
) -> dict | None:
    if not packages:
        return None
    nodes = _package_nodes(packages)
    node_anchors = {
        str(node["id"]).split(":", 1)[-1]: str(node.get("anchor") or "") for node in nodes
    }
    cross_anchors = _cross_package_anchors(packages, paths)
    profiles = source_model.dependency_profiles(dict(packages))
    edges: list[dict] = []
    for source in sorted(packages):
        profile = profiles.get(source) or {}
        for row in profile.get("internal_dependencies") or []:
            target = str(row.get("target") or "")
            if not target or target not in packages or target == source:
                continue
            anchor = cross_anchors.get((source, target)) or node_anchors.get(source, "")
            edges.append(
                {
                    "from": f"pkg:{source}",
                    "to": f"pkg:{target}",
                    "kind": "dependency",
                    "label": str(_int(row.get("weight"))),
                    "anchor": anchor,
                }
            )
    edges.sort(key=lambda edge: (edge["from"], edge["to"], edge["anchor"]))
    single = len(nodes) == 1 and not edges
    return {
        "kind": "layers",
        "title": (
            _tpl("diagram_layers_single_title", "单包职责与核心类型")
            if single
            else _tpl("diagram_layers_title", "模块分层与依赖方向")
        ),
        "caption": (
            _tpl("diagram_layers_single_caption", "标注单包职责与核心类型")
            if single
            else _tpl("diagram_layers_caption", "标注模块分层与依赖方向")
        ),
        "nodes": nodes,
        "edges": edges,
        "legend": (
            ["卡片列出单包职责与核心类型"]
            if single
            else ["分组框为职责层", "箭头为项目内包依赖（数字为引用次数）"]
        ),
        "evidence": sorted(
            {node["anchor"] for node in nodes if node["anchor"]}
            | {anchor for anchor in cross_anchors.values() if anchor}
        ),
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


def _owner_of_symbol(
    symbol: str,
    units: list[dict],
    names: set[str],
    method_owners: Mapping[str, str],
    *,
    rel: object = "",
    line: object = 0,
) -> str:
    """Resolve a call symbol to its owning unit in the same package, exactly.

    An explicit `Type.method` prefix wins when that type exists in the package; a bare
    method/function name resolves through the unit's declared API map (same package and
    exact owner), then through the path endpoint's file when it names one unit.
    """
    text = str(symbol or "").strip()
    if not text:
        return ""
    if "." in text:
        head = text.split(".", 1)[0].lstrip("*&(")
        if head in names:
            return head
        resolved = source_model.resolve_path_unit(text, rel, units, names, line)
        return str(resolved or "")
    if text in names:
        return text
    resolved = source_model.resolve_path_unit(text, rel, units, names, line)
    if resolved:
        return str(resolved)
    return method_owners.get(text, "")


def _unique_method_owners(units: list[dict]) -> dict[str, str]:
    cands: dict[str, set[str]] = {}
    for unit in units:
        name = str(unit.get("name") or "")
        if not name:
            continue
        if source_model.unit_kind(unit) == "function":
            cands.setdefault(name, set()).add(name)
        raw_lines = unit.get("api_lines")
        api_lines: dict = raw_lines if isinstance(raw_lines, dict) else {}
        for api in [str(x) for x in (unit.get("api") or [])] + [str(x) for x in api_lines]:
            cands.setdefault(api, set()).add(name)
    return {k: next(iter(v)) for k, v in cands.items() if len(v) == 1}


def _owner_at_anchor(units: list[dict], anchor: str) -> str:
    """Owner type whose public method declaration precedes this source line."""
    rel, _sep, line_text = anchor.rpartition(":")
    try:
        line = int(line_text)
    except ValueError:
        return ""
    best_owner = ""
    best_line = -1
    for unit in units:
        unit_rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
        if (
            rel
            and unit_rel
            and not (
                unit_rel == rel or unit_rel.endswith("/" + rel) or rel.endswith("/" + unit_rel)
            )
        ):
            continue
        raw_lines = unit.get("api_lines")
        api_lines: dict = raw_lines if isinstance(raw_lines, dict) else {}
        for raw in api_lines.values():
            try:
                declared = int(raw)
            except (TypeError, ValueError):
                continue
            if declared <= line and declared > best_line:
                best_line = declared
                best_owner = str(unit.get("name") or "")
    return best_owner


def _structure_edges(
    package: str,
    clean: Mapping,
    extra_paths: list[dict],
    units: list[dict],
) -> list[dict]:
    names = {str(unit.get("name") or "") for unit in units if str(unit.get("name") or "")}
    method_owners = _unique_method_owners(units)
    rows = [_normalise_path(row) for row in (clean.get("paths") or []) if isinstance(row, Mapping)]
    rows.extend(
        row
        for row in extra_paths
        if isinstance(row, Mapping) and str(row.get("package") or "") == package
    )
    edges: dict[tuple[str, str], dict] = {}
    for row in rows:
        if str(row.get("broken_at") or "").strip():
            continue
        entry = str(row.get("entry") or "").strip()
        if not entry:
            continue
        owner = _owner_of_symbol(
            entry, units, names, method_owners, rel=row.get("entry_rel"), line=row.get("entry_line")
        )
        if not owner:
            continue
        steps = [dict(step) for step in (row.get("steps") or []) if isinstance(step, Mapping)]
        for index, step in enumerate(steps):
            call = _step_call(step)
            if not call:
                continue
            callee = _owner_of_symbol(
                call, units, names, method_owners, rel=step.get("rel"), line=step.get("line")
            )
            if not callee and index == len(steps) - 1:
                callee = _owner_of_symbol(
                    str(row.get("sink") or call),
                    units,
                    names,
                    method_owners,
                    rel=row.get("sink_rel"),
                    line=row.get("sink_line"),
                )
            anchor = _path_anchor(step, "anchor")
            located = _owner_at_anchor(units, anchor)
            if located:
                caller = located if located != callee else owner
            else:
                caller = owner
                owner_rel = next(
                    (
                        str(u.get("rel") or u.get("file") or "").replace("\\", "/")
                        for u in units
                        if str(u.get("name") or "") == owner
                    ),
                    "",
                )
                anchor_rel = anchor.rpartition(":")[0].replace("\\", "/")
                if (
                    owner_rel
                    and anchor_rel
                    and owner_rel != anchor_rel
                    and not owner_rel.endswith("/" + anchor_rel)
                    and not anchor_rel.endswith("/" + owner_rel)
                ):
                    caller = ""
            if caller and callee and caller != callee and ":" in anchor:
                key = (caller, callee)
                if key not in edges:
                    edges[key] = {
                        "from": f"type:{package}:{caller}",
                        "to": f"type:{package}:{callee}",
                        "kind": "calls",
                        "label": "调用",
                        "anchor": anchor,
                    }
            if callee:
                owner = callee
    return [edges[key] for key in sorted(edges)]


def _structure_diagram(
    packages: Mapping[str, Mapping], paths: list[dict] | None = None
) -> dict | None:
    extra = [_normalise_path(row) for row in (paths or []) if isinstance(row, Mapping)]
    units_by_package: dict[str, list[dict]] = {}
    edges_all: list[dict] = []
    for package, info in sorted(packages.items()):
        clean: dict = dict(info) if isinstance(info, Mapping) else {}
        scope = _scope_files(clean)
        units = [
            dict(unit)
            for unit in source_model.substantive_units(clean, units_key="key_classes")
            if source_model.unit_kind(unit) in ("type", "function", "unknown")
            and str(unit.get("name") or "").strip()
            and _in_scope(unit.get("rel") or unit.get("file"), scope)
        ]
        units_by_package[str(package)] = units
        edges_all.extend(_structure_edges(str(package), clean, extra, units))
    ranked = [
        (package, unit)
        for package in sorted(units_by_package)
        for unit in units_by_package[package]
    ]
    ranked.sort(
        key=lambda item: (
            -float(item[1].get("importance") or 0.0),
            -_int(item[1].get("lines")),
            item[0],
            str(item[1].get("name") or ""),
        )
    )
    if not ranked:
        return None
    selected: list[tuple[str, dict]] = []
    seen_units: set[tuple[str, str]] = set()

    def add(pair: tuple[str, dict]) -> None:
        key = (pair[0], str(pair[1].get("name") or ""))
        if key in seen_units or len(selected) >= MAX_UNITS:
            return
        seen_units.add(key)
        selected.append(pair)

    for pair in ranked:
        add(pair)
        if len(selected) >= MAX_UNITS:
            break
    # Keep a real call edge visible by reserving slots for its endpoints when needed.
    lookup = {(package, str(unit.get("name") or "")): (package, unit) for package, unit in ranked}
    for edge in edges_all:
        for node_id in (edge["from"], edge["to"]):
            if ":" not in node_id:
                continue
            parts = node_id.split(":", 2)
            if len(parts) != 3 or parts[0] != "type":
                continue
            key = (parts[1], parts[2])
            if key in lookup and key not in seen_units:
                if len(selected) >= MAX_UNITS:
                    selected.pop()
                    seen_units = {(pkg, str(unit.get("name") or "")) for pkg, unit in selected}
                add(lookup[key])
    ids: dict[tuple[str, str], str] = {}
    nodes: list[dict] = []
    for package, unit in selected:
        name = str(unit.get("name") or "")
        node_id = f"type:{package}:{name}"
        ids[(package, name)] = node_id
        kind = source_model.unit_kind(unit)
        nodes.append(
            {
                "id": node_id,
                "label": name,
                "kind": kind if kind in ("type", "function") else "type",
                "group": package,
                "detail": (
                    f"{_int(unit.get('lines')):,} 行 · "
                    f"{source_model.public_api_count(unit)} 个公开入口"
                ),
                "anchor": _unit_anchor(unit),
            }
        )
    valid_ids = set(ids.values())
    edges = [
        edge
        for edge in edges_all
        if edge["from"] in valid_ids and edge["to"] in valid_ids and edge["from"] != edge["to"]
    ]
    edges.sort(key=lambda edge: (edge["from"], edge["to"], edge["anchor"]))
    return {
        "kind": "structure",
        "title": _tpl("diagram_structure_title", "核心类型与协作关系"),
        "caption": _tpl("diagram_structure_caption", "梳理核心类型与协作关系"),
        "nodes": nodes,
        "edges": edges[:MAX_UNITS],
        "legend": ["分组为所属包", "节点为真实类型/函数", "箭头为可证源码调用点"],
        "evidence": sorted(
            {node["anchor"] for node in nodes if node["anchor"]}
            | {edge["anchor"] for edge in edges if edge["anchor"]}
        ),
    }


def _chain_anchor_map(item: Mapping, entry: str) -> dict[str, str]:
    """Call name -> call-site anchor from dossier chains; entry lines never backfill."""
    anchors: dict[str, str] = {}
    for chain in mechanism_dossier.chains_of(item):
        for index, step in enumerate(chain):
            call = str(step.get("call") or "")
            anchor = str(step.get("anchor") or "")
            if not call or not anchor:
                continue
            if index == 0 and call == entry:
                continue
            if call not in anchors and anchor != str(item.get("entry_anchor") or ""):
                anchors[call] = anchor
            short = call.rsplit(".", 1)[-1]
            if short and short not in anchors and anchor != str(item.get("entry_anchor") or ""):
                anchors[short] = anchor
    return anchors


def _flow_step_anchor(
    row: Mapping, call: str, chain_anchors: Mapping[str, str], entry_anchor: str
) -> str:
    anchor = str(row.get("anchor") or "")
    if anchor:
        return anchor
    fallback = chain_anchors.get(call) or chain_anchors.get(call.rsplit(".", 1)[-1]) or ""
    return "" if fallback == entry_anchor else fallback


def _flow_diagram(item: Mapping | None) -> dict | None:
    if not item:
        return None
    entry = str(item.get("entry") or "")
    entry_anchor = str(item.get("entry_anchor") or "")
    if not entry:
        return None
    entry_body = str(item.get("entry_body") or "")
    analysis = item.get("body_analysis")
    if not isinstance(analysis, Mapping) or not analysis:
        analysis = mechanism_dossier.analyze_body(
            entry_body, entry_anchor, limit=MAX_FLOW_CALLS * 2
        )
    chain_anchors = _chain_anchor_map(item, entry)
    main_rows = [dict(row) for row in (analysis.get("main") or []) if isinstance(row, Mapping)]
    # Without a resolved body analysis, do not turn a path sample into a linear main
    # sequence: chain rows carry no branch context and may end at a declaration anchor.
    main_rows = [row for row in main_rows if row.get("call")][:MAX_FLOW_CALLS]
    conditional_rows = [
        dict(row)
        for row in (analysis.get("conditional") or [])
        if isinstance(row, Mapping) and row.get("call")
    ][:MAX_FLOW_CALLS]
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
    if not main_rows and not conditional_rows:
        # No body excerpt: draw only the chapter's recorded path samples (entry -> sink),
        # never an invented linear main sequence from chain rows.
        sample_rows = [dict(row) for row in (item.get("paths") or []) if isinstance(row, Mapping)]
        own = [row for row in sample_rows if str(row.get("entry") or "") == entry]
        picked = own or sample_rows
        seen_nodes: set[tuple[str, str]] = set()
        for row in picked[:MAX_FLOW_CALLS]:
            sink = str(row.get("sink") or "").strip()
            if not sink:
                continue
            sink_anchor = _path_anchor(row, "sink_anchor") or _anchor(
                row.get("sink_rel"), row.get("sink_line")
            )
            hops = _int(row.get("hops"))
            key = (sink, sink_anchor)
            if key in seen_nodes:
                continue
            seen_nodes.add(key)
            index = len(edges) + 1
            node_id = f"call:path:{index}:{sink}"
            label = f"{hops} 跳路径" if hops else "路径样本"
            detail = f"第 {index} 条路径" + (f" · {hops} 跳" if hops else "")
            nodes.append(
                {
                    "id": node_id,
                    "label": sink,
                    "kind": "path",
                    "group": "可证路径",
                    "detail": detail,
                    "anchor": sink_anchor,
                }
            )
            edges.append(
                {
                    "from": f"call:{entry}",
                    "to": node_id,
                    "kind": "path",
                    "label": label,
                    "anchor": sink_anchor,
                }
            )
    previous = f"call:{entry}"
    for index, row in enumerate(main_rows, start=1):
        call = str(row.get("call") or "")
        anchor = _flow_step_anchor(row, call, chain_anchors, entry_anchor)
        node_id = f"call:main:{index}:{call}"
        nodes.append(
            {
                "id": node_id,
                "label": call,
                "kind": "main",
                "group": "可证主干",
                "detail": f"第 {index} 步",
                "anchor": anchor,
            }
        )
        edges.append(
            {
                "from": previous,
                "to": node_id,
                "kind": "main",
                "label": "顺序调用",
                "anchor": anchor,
            }
        )
        previous = node_id
    for index, row in enumerate(conditional_rows, start=1):
        call = str(row.get("call") or "")
        anchor = _flow_step_anchor(row, call, chain_anchors, entry_anchor)
        condition = str(row.get("condition") or "").strip()
        detail = f"仅条件或失败路径进入：{condition}" if condition else "仅条件或失败路径进入"
        node_id = f"call:conditional:{index}:{call}"
        nodes.append(
            {
                "id": node_id,
                "label": call,
                "kind": "conditional",
                "group": "条件/失败分支",
                "detail": detail,
                "anchor": anchor,
            }
        )
        edges.append(
            {
                "from": f"call:{entry}",
                "to": node_id,
                "kind": "conditional",
                "label": "条件/失败分支",
                "anchor": anchor,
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
        "step_count": len(main_rows),
        "branch_count": len(conditional_rows),
        "path_count": len(edges) if not main_rows and not conditional_rows else 0,
        "sample_path_count": len([e for e in edges if e.get("kind") == "path"]),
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
        "body_analysis": item.get("body_analysis")
        or mechanism_dossier.analyze_body(
            str(item.get("entry_body") or ""),
            str(item.get("entry_anchor") or ""),
            limit=MAX_FLOW_CALLS * 2,
        ),
        "sinks": sinks,
        "paths": [dict(row) for row in (item.get("paths") or []) if isinstance(row, Mapping)],
        "invariants": invariants,
        "failures": failures,
    }


def _flow_from_core_targets(packages: Mapping[str, Mapping]) -> dict | None:
    """Fallback flow diagram from the chapter's core mechanism body analyses.

    Chapters whose language adapter records no resolved call paths (or only broken
    ones) still have method bodies: a core mechanism target's main/conditional calls
    give a source-anchored entry flow instead of an empty figure.
    """
    if not packages:
        return None
    ordered = sorted(
        packages.items(),
        key=lambda item: (-_int((item[1] or {}).get("lines")), str(item[0])),
    )
    try:
        targets = outline.core_mechanism_targets(ordered, limit=6, excerpt_fn=_method_excerpt)
    except (KeyError, TypeError, ValueError):
        return None
    for target in targets:
        analysis = target.get("body_analysis") or {}
        if not isinstance(analysis, Mapping) or not (
            analysis.get("main") or analysis.get("conditional")
        ):
            continue
        item = {
            "entry": str(target.get("symbol") or target.get("method") or ""),
            "entry_anchor": str(target.get("anchor") or ""),
            "path_count": _int(target.get("paths")),
            "chains": [],
            "paths": [],
            "body_analysis": dict(analysis),
        }
        diagram = _flow_diagram(item)
        if diagram and diagram.get("edges"):
            return diagram
    return None


def _path_key(row: Mapping) -> tuple:
    """Identity of one call path, used to drop the explicit copy of a package row."""
    normal = _normalise_path(row)
    return (
        str(normal.get("entry_rel") or normal.get("entry_file") or ""),
        str(normal.get("entry") or ""),
        str(normal.get("entry_anchor") or ""),
        str(normal.get("sink_rel") or normal.get("sink_file") or ""),
        str(normal.get("sink") or ""),
        str(normal.get("sink_anchor") or ""),
        _int(normal.get("hops")),
    )


def _collect_chapter_facts(
    clean: Mapping[str, Mapping], paths, invariants, failures
) -> tuple[list[dict], list[dict], list[dict]]:
    collected: dict[tuple, dict] = {}
    for row in paths or []:
        if isinstance(row, Mapping):
            item = _normalise_path(row)
            collected.setdefault(_path_key(item), item)
    all_inv, all_fail = list(invariants or []), list(failures or [])
    for name, info in clean.items():
        scope = _scope_files(info)
        for row in info.get("paths") or []:
            if not isinstance(row, Mapping):
                continue
            entry = row.get("entry_rel") or row.get("entry_file") or ""
            if scope is not None and not _in_scope(entry, scope):
                continue
            item = {**_normalise_path(row), "package": name}
            key = _path_key(item)
            if key in collected:
                collected[key].setdefault("package", name)
            else:
                collected[key] = item
        for row in info.get("invariants") or []:
            if isinstance(row, Mapping) and _in_scope(row.get("rel"), scope):
                all_inv.append(dict(row))
        for row in info.get("failures") or []:
            if isinstance(row, Mapping) and _in_scope(row.get("rel"), scope):
                all_fail.append(dict(row))
    return list(collected.values()), all_inv, all_fail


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
    all_paths, all_invariants, all_failures = _collect_chapter_facts(
        clean, paths, invariants, failures
    )
    preferred = {
        str(api)
        for info in clean.values()
        for cls in (info.get("key_classes") or [])
        for api in (cls.get("api") or [])
        if str(api)
    }
    mechanisms = mechanism_dossier.build_mechanisms(
        all_paths,
        all_invariants,
        all_failures,
        limit=max(0, _int(max_mechanisms)),
        excerpt_fn=_method_excerpt,
        preferred=preferred,
    )
    mechanism_plans = [_mechanism_plan(item) for item in mechanisms]
    flow = _flow_diagram(mechanisms[0] if mechanisms else None)
    if flow is None or not flow.get("edges"):
        fallback = _flow_from_core_targets(clean)
        if fallback is not None and fallback.get("edges"):
            flow = fallback
    diagrams = [
        diagram
        for diagram in (
            _layers_diagram(clean, all_paths),
            _structure_diagram(clean, all_paths),
            flow,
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
