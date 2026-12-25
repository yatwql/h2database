#!/usr/bin/env python3
"""Narrative and diagram plans derived from source facts (no model calls).

The generator's model for a chapter is not a package table: it is a short title, an
ordered mechanism story and structured diagrams whose nodes/edges carry source anchors.
This module reuses the existing inventory/outline facts and `mechanism_dossier`; it only
reshapes them into `NarrativePlan` and `DiagramSpec` dicts so renderers and templates can
stop assembling prose directly from package statistics.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from ingest import mechanism_dossier, outline, source_model
from ingest.narrative_layers import (
    EXTERNAL_DEP_GROUP,
    INBOUND_DEP_GROUP,
    _anchor,
    _in_scope,
    _layers_diagram,
    _path_anchor,
    _scope_files,
    _tpl,
)
from lib import _excerpt

MAX_UNITS = 8
MAX_FLOW_CALLS = 12
MAX_MECHANISMS = 3
OUT_OF_CHAPTER_GROUPS = frozenset((EXTERNAL_DEP_GROUP, INBOUND_DEP_GROUP))


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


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


def _step_call(step: Mapping) -> str:
    return str(step.get("call") or "").strip()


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
        unit_line, unit_lines = _int(unit.get("line")), _int(unit.get("lines"))
        if unit_line > 0 and unit_lines > 0 and not (unit_line <= line < unit_line + unit_lines):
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


BUILTIN_TYPE_NAMES = frozenset("""any bool byte chan complex64 complex128 error float32 float64
func int int8 int16 int32 int64 interface map rune string struct uint uint8 uint16
uint32 uint64 uintptr nil""".split())


def _field_type_refs(package: str, units: list[dict]) -> dict[str, dict]:
    """Type names referenced by unit fields, with the field declaration anchor."""
    refs: dict[str, dict] = {}
    for unit in units:
        owner = str(unit.get("name") or "")
        rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
        if not owner or not rel:
            continue
        for field in unit.get("fields") or []:
            if not isinstance(field, Mapping):
                continue
            field_name = str(field.get("name") or "")
            field_type = str(field.get("type") or "")
            for token in re.findall(r"[A-Za-z_]\w*", field_type):
                if token in BUILTIN_TYPE_NAMES:
                    continue
                refs.setdefault(
                    token,
                    {
                        "package": package,
                        "owner": owner,
                        "field": field_name,
                        "anchor": _anchor(rel, field.get("line")),
                    },
                )
    return refs


def _related_owner(symbol: str, related: Mapping[str, Mapping] | None) -> str:
    if not related:
        return ""
    parts = [part for part in str(symbol or "").split(".") if part]
    for part in parts[:-1]:
        if part in related:
            return part
    return ""


def _structure_edges(
    package: str,
    clean: Mapping,
    extra_paths: list[dict],
    units: list[dict],
    related_types: Mapping[str, Mapping] | None = None,
) -> list[dict]:
    names = {str(unit.get("name") or "") for unit in units if str(unit.get("name") or "")}
    related = {name: row for name, row in (related_types or {}).items() if name not in names}
    method_owners = _unique_method_owners(units)
    scope = _scope_files(clean)
    rows = [
        _normalise_path(row)
        for row in (clean.get("paths") or [])
        if isinstance(row, Mapping)
        and _in_scope(row.get("entry_rel") or row.get("entry_file"), scope)
    ]
    rows.extend(
        row
        for row in extra_paths
        if isinstance(row, Mapping) and str(row.get("package") or "") == package
    )
    edges: dict[tuple[str, str], dict] = {}
    # Field-type references are the structural edges (`Tx —字段类型→ meta`): a mechanism
    # such as Commit goes through `tx.meta` and `tx.db.freelist`, and a diagram that omits
    # them reads as an incomplete map.
    for unit in units:
        owner_name = str(unit.get("name") or "")
        if not owner_name:
            continue
        owner_id = f"type:{package}:{owner_name}"
        for field in unit.get("fields") or []:
            if not isinstance(field, Mapping):
                continue
            for token in re.findall(r"[A-Za-z_]\w*", str(field.get("type") or "")):
                # Go field types include unexported package types (`*meta`, `*page`), so a
                # capitalised-name rule alone dropped the very collaborators of Commit.
                if token in BUILTIN_TYPE_NAMES:
                    continue
                target = f"type:{package}:{token}"
                if target == owner_id:
                    continue
                edges.setdefault(
                    (owner_id, target),
                    {
                        "from": owner_id,
                        "to": target,
                        "kind": "field",
                        "label": f"字段 {field.get('name') or token}",
                        "anchor": _anchor(
                            str(unit.get("rel") or unit.get("file") or ""), field.get("line")
                        ),
                    },
                )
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
            related_callee = _related_owner(call, related)
            callee = related_callee or _owner_of_symbol(
                call,
                units,
                names,
                method_owners,
                rel=step.get("decl_rel") or step.get("rel"),
                line=step.get("decl_line") or step.get("line"),
            )
            if not callee and index == len(steps) - 1:
                sink = str(row.get("sink") or call)
                related_callee = _related_owner(sink, related)
                callee = related_callee or _owner_of_symbol(
                    sink,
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
            edge_rel = anchor.rpartition(":")[0]
            in_scope_anchor = scope is None or _in_scope(edge_rel, scope)
            if caller and callee and caller != callee and ":" in anchor and in_scope_anchor:
                key = (caller, callee)
                if key not in edges:
                    edges[key] = {
                        "from": f"type:{package}:{caller}",
                        "to": f"type:{package}:{callee}",
                        "kind": "calls",
                        "label": "方法调用",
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
    related_by_package: dict[str, dict[str, dict]] = {}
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
        related = _field_type_refs(str(package), units)
        related_by_package[str(package)] = related
        edges_all.extend(_structure_edges(str(package), clean, extra, units, related))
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
    # A structure edge may target a field-referenced type (`Tx —字段类型→ meta`), which is
    # not among the selected units: those nodes are added below, so the edge must map its
    # target to the field owner instead of being dropped.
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
    used_related: list[tuple[str, str]] = []
    for edge in edges_all:
        for node_id in (edge["from"], edge["to"]):
            parts = str(node_id).split(":", 2)
            if len(parts) != 3 or parts[0] != "type":
                continue
            package, name = parts[1], parts[2]
            if (package, name) in ids:
                continue
            if name in related_by_package.get(package, {}):
                used_related.append((package, name))
    for package, name in dict.fromkeys(used_related):
        ref = related_by_package.get(package, {}).get(name) or {}
        node_id = f"type:{package}:{name}"
        ids[(package, name)] = node_id
        nodes.append(
            {
                "id": node_id,
                "label": name,
                "kind": "type",
                "group": package,
                "detail": f"字段 `{ref.get('field') or name}` 的类型引用",
                "anchor": str(ref.get("anchor") or ""),
                "reference": True,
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
        "legend": [
            "分组为所属包",
            "节点为真实类型/函数；字段引用节点标记为字段类型引用",
            "箭头为可证源码调用点",
        ],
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
            anchor = str(step.get("call_anchor") or step.get("anchor") or "")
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
    main_rows = [row for row in main_rows if row.get("call")][: MAX_FLOW_CALLS * 2]
    branch_nodes, _nested = mechanism_dossier.branch_sites(analysis)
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
    if not main_rows and not branch_nodes:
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
    step_no = 0
    main_index = 0
    cursor = 0
    while cursor < len(main_rows):
        row = main_rows[cursor]
        arguments: list[dict] = []
        if row.get("argument"):
            arguments = [row]
            cursor += 1
        else:
            follow = cursor + 1
            while (
                follow < len(main_rows)
                and main_rows[follow].get("argument")
                and main_rows[follow].get("line") == row.get("line")
            ):
                arguments.append(main_rows[follow])
                follow += 1
            cursor = follow
        # Go evaluates arguments before entering the call, so render each argument
        # node ahead of its call and never give it a sequential step number.
        for arg in arguments:
            call = str(arg.get("call") or "")
            anchor = _flow_step_anchor(arg, call, chain_anchors, entry_anchor)
            main_index += 1
            node_id = f"call:main:{main_index}:{call}"
            nodes.append(
                {
                    "id": node_id,
                    "label": call,
                    "kind": "main",
                    "group": "可证主干",
                    "detail": "实参求值",
                    "anchor": anchor,
                }
            )
            edges.append(
                {
                    "from": previous,
                    "to": node_id,
                    "kind": "main",
                    "label": "实参求值",
                    "anchor": anchor,
                }
            )
            previous = node_id
        if row.get("argument"):
            continue
        call = str(row.get("call") or "")
        anchor = _flow_step_anchor(row, call, chain_anchors, entry_anchor)
        step_no += 1
        main_index += 1
        node_id = f"call:main:{main_index}:{call}"
        nodes.append(
            {
                "id": node_id,
                "label": call,
                "kind": "main",
                "group": "可证主干",
                "detail": f"第 {step_no} 步",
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
    for index, site in enumerate(branch_nodes, start=1):
        condition = " ".join(str(site.get("condition") or "").split())
        calls = [
            dict(call_row)
            for call_row in (site.get("calls") or [])
            if isinstance(call_row, Mapping) and str(call_row.get("call") or "")
        ]
        first_call = calls[0] if calls else {}
        label = str(first_call.get("call") or condition or "分支")
        # The branch belongs to its condition header when the gated call sits on that
        # line or the next; a call deeper in the body keeps its own call-site anchor.
        cond_anchor = str(site.get("anchor") or "")
        call_anchor = str(first_call.get("anchor") or "")

        def _line_of(value: str) -> int:
            _rel, _sep, raw = value.rpartition(":")
            return int(raw) if raw.isdigit() else 0

        if cond_anchor and call_anchor:
            cond_line, call_line = _line_of(cond_anchor), _line_of(call_anchor)
            anchor = cond_anchor if call_line in (0, cond_line, cond_line + 1) else call_anchor
        else:
            anchor = cond_anchor or call_anchor
        if condition:
            detail = f"仅条件或失败路径进入：{condition}"
        else:
            detail = "仅条件或失败路径进入"
        if len(calls) > 1:
            detail += "；调用 " + "、".join(f"`{row['call']}`" for row in calls)
        elif not calls:
            detail = "仅条件路径进入（无调用）" + (f"：{condition}" if condition else "")
        node_id = f"call:conditional:{index}:{label}"
        nodes.append(
            {
                "id": node_id,
                "label": label,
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
    loop_calls = [
        dict(row)
        for row in (analysis.get("conditional") or [])
        if isinstance(row, Mapping) and row.get("loop") and str(row.get("call") or "")
    ]
    for index, row in enumerate(loop_calls, start=1):
        call = str(row.get("call") or "")
        anchor = _flow_step_anchor(row, call, chain_anchors, entry_anchor)
        node_id = f"call:loop:{index}:{call}"
        nodes.append(
            {
                "id": node_id,
                "label": call,
                "kind": "loop",
                "group": "循环",
                "detail": "循环内调用（不进入主干）",
                "anchor": anchor,
            }
        )
        edges.append(
            {
                "from": f"call:{entry}",
                "to": node_id,
                "kind": "loop",
                "label": "循环内调用",
                "anchor": anchor,
            }
        )
    branch_count = len(branch_nodes)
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
        "step_count": step_no,
        "branch_count": branch_count,
        "loop_count": len(loop_calls),
        "path_count": len(edges) if not main_rows and not branch_nodes and not loop_calls else 0,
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
            str(item.get("entry_body") or ""), limit=32
        ),
        "body_analysis": item.get("body_analysis")
        or mechanism_dossier.analyze_body(
            str(item.get("entry_body") or ""),
            str(item.get("entry_anchor") or ""),
            limit=MAX_FLOW_CALLS * 2,
            change_limit=32,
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


def _data_models(packages: Mapping[str, Mapping]) -> list[dict]:
    """Type field models carried by the chapter's narrative plan."""
    rows: list[dict] = []
    for package, info in sorted(packages.items()):
        if not isinstance(info, Mapping):
            continue
        for unit in source_model.substantive_units(dict(info), units_key="key_classes"):
            evidence = source_model.evidence_for_unit(unit, package=str(package))
            fields = [dict(row) for row in (evidence.get("fields") or []) if row.get("name")]
            if not fields:
                continue
            rows.append(
                {
                    "name": str(evidence.get("name") or ""),
                    "package": str(package),
                    "anchor": str(evidence.get("declaration_anchor") or ""),
                    "fields": fields,
                }
            )
    rows.sort(key=lambda row: (-len(row["fields"]), row["package"], row["name"]))
    return rows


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
        "data_models": _data_models(clean),
        "diagrams": diagrams,
        "diagram_kinds": [str(diagram["kind"]) for diagram in diagrams],
        "evidence": sorted(
            {anchor for diagram in diagrams for anchor in (diagram.get("evidence") or []) if anchor}
        ),
    }
