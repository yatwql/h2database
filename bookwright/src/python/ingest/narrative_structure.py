#!/usr/bin/env python3
"""Structure diagrams: core-type collaboration maps derived from parsed source facts.

Split out of `ingest/narrative_plan.py`: the node/edge assembly for the per-chapter
structure diagram, including field-type references (`Tx —字段 db→ DB`) and dotted-call
collaborators (`Tx —方法调用→ freelist`) resolved from declared types, never from names.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from ingest import source_model
from ingest.narrative_layers import (
    EXTERNAL_DEP_GROUP,
    INBOUND_DEP_GROUP,
    _anchor,
    _in_scope,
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


BUILTIN_TYPE_NAMES = frozenset(
    """any bool byte chan complex64 complex128 error float32 float64
func int int8 int16 int32 int64 interface map rune string struct uint uint8 uint16
uint32 uint64 uintptr nil""".split()
)


def _field_type_tokens(field_type: str, known: set[str]) -> list[str]:
    """Type names a Go field type mentions, minus builtins and package qualifiers.

    `time.Duration` names the type `Duration` and the standard-library package `time`:
    the qualifier is not a type owned by the book, so it is dropped instead of being
    listed as a field reference type or drawn as an edge.
    """
    out: list[str] = []
    for match in re.finditer(r"(?:([A-Za-z_]\w*)\.)?([A-Za-z_]\w*)", field_type):
        qual, name = match.group(1), match.group(2)
        if qual and qual in known:
            out.append(qual)
        if name in BUILTIN_TYPE_NAMES:
            continue
        if name in known or name[:1].isupper():
            out.append(name)
    return out


def _field_type_refs(package: str, units: list[dict]) -> dict[str, dict]:
    """Type names referenced by unit fields, with the field declaration anchor."""
    refs: dict[str, dict] = {}
    known = {str(unit.get("name") or "") for unit in units}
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
            for token in _field_type_tokens(field_type, known):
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


def _declared_type_anchors() -> dict[str, dict[str, str]]:
    """Type name -> package -> declaration anchor from the book's source inventory."""
    try:
        from lib import _prereq  # noqa: PLC0415

        inventory = _prereq.inventory()
    except Exception:
        return {}
    anchors: dict[str, dict[str, str]] = {}
    packages = inventory.get("packages") if isinstance(inventory, Mapping) else None
    for package, info in (packages or {}).items():
        if not isinstance(info, Mapping):
            continue
        rows = info.get("classes") or info.get("key_classes") or []
        for unit in rows:
            if not isinstance(unit, Mapping):
                continue
            name = str(unit.get("name") or "")
            anchor = _unit_anchor(unit)
            if name and anchor:
                anchors.setdefault(name, {}).setdefault(str(package), anchor)
    return anchors


def _collaborator_anchor(
    anchors: Mapping[str, Mapping[str, str]], name: str, package: str, fallback: str
) -> str:
    """Coordinate where the collaborator type name is declared, when the inventory names it."""
    by_package = anchors.get(name) or {}
    if package in by_package:
        return by_package[package]
    unique = sorted(set(by_package.values()))
    if len(unique) == 1:
        return unique[0]
    return fallback


def _field_index(units: list[dict], known: set[str]) -> dict[tuple[str, str], tuple[str, str]]:
    """(owner, field name) -> (field type token, anchor) for every declared field."""
    index: dict[tuple[str, str], tuple[str, str]] = {}
    for unit in units:
        owner = str(unit.get("name") or "")
        rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
        if not owner:
            continue
        for field in unit.get("fields") or []:
            if not isinstance(field, Mapping):
                continue
            name = str(field.get("name") or "")
            tokens = _field_type_tokens(str(field.get("type") or ""), known)
            if name and tokens:
                index.setdefault((owner, name), (tokens[0], _anchor(rel, field.get("line"))))
    return index


def _field_chain(
    owner: str,
    symbol: str,
    index: Mapping[tuple[str, str], tuple[str, str]],
    known_types: set[str] | None = None,
) -> list[tuple[str, str, str, str]]:
    """(from, to, field, anchor) steps of a dotted call through declared fields.

    `tx.db.freelist.free` walks Tx.db -> DB and DB.freelist -> freelist; each step is a
    declared field type, so the structure map shows the real collaborators instead of only
    the first receiver. A segment that is itself a declared type of the book (a field of
    another chapter's type, e.g. `DB.freelist`) still links, with an empty anchor.
    """
    parts = [part for part in str(symbol or "").split(".") if part]
    if len(parts) < 3:
        return []
    current = owner
    steps: list[tuple[str, str, str, str]] = []
    for segment in parts[1:-1]:
        hit = index.get((current, segment))
        if hit:
            target, anchor = hit
        elif known_types and segment in known_types and segment != current:
            target, anchor = segment, ""
        else:
            break
        if target == current:
            break
        steps.append((current, target, segment, anchor))
        current = target
    return steps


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
    chain_index = _field_index(units, names | set(related))
    try:
        from lib import _prereq  # noqa: PLC0415

        global_names = set(_prereq.owner_map())
    except Exception:
        global_names = set()
    known_types = names | set(related) | set(global_names)
    field_by_type: dict[tuple[str, str], str] = {}
    for unit in units:
        owner_name = str(unit.get("name") or "")
        if not owner_name:
            continue
        for field in unit.get("fields") or []:
            if not isinstance(field, Mapping):
                continue
            field_name = str(field.get("name") or "")
            for token in _field_type_tokens(str(field.get("type") or ""), known_types):
                if field_name and token != owner_name:
                    field_by_type.setdefault((owner_name, token), field_name)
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
            known_types = names | set(related) | global_names
            for token in _field_type_tokens(str(field.get("type") or ""), known_types):
                # Go field types include unexported package types (`*meta`, `*page`), so a
                # capitalised-name rule alone dropped the very collaborators of Commit.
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
            for link_from, link_to, field_name, link_anchor in _field_chain(
                owner, call, chain_index, global_names
            ):
                source_id = f"type:{package}:{link_from}"
                target_id = f"type:{package}:{link_to}"
                if source_id != target_id:
                    edges.setdefault(
                        (source_id, target_id),
                        {
                            "from": source_id,
                            "to": target_id,
                            "kind": "field",
                            "label": f"字段 {field_name}",
                            "anchor": link_anchor,
                        },
                    )
            related_callee = _related_owner(call, related)
            callee = related_callee or _owner_of_symbol(
                call,
                units,
                names,
                method_owners,
                rel=step.get("decl_rel") or step.get("rel"),
                line=step.get("decl_line") or step.get("line"),
            )
            if not callee and "." in call:
                # A dotted call whose head is a type name declared elsewhere in the book
                # (`freelist.write`) still names that collaborator; the class is not one of
                # this chapter's units, so the chapter-local resolver cannot see it.
                head = call.split(".", 1)[0].lstrip("*&(")
                if head in global_names and head != owner:
                    callee = head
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
            head = call.split(".", 1)[0].lstrip("*&(")
            expression = str(step.get("expression") or "")
            if (
                callee
                and head == callee
                and head in names
                and head != owner
                and f".{callee}." in expression
            ):
                caller = callee
            edge_rel = anchor.rpartition(":")[0]
            in_scope_anchor = scope is None or _in_scope(edge_rel, scope)
            # A call whose receiver is a direct field of the caller (`tx.db.page`) adds
            # no new structural fact beyond the field-type edge `Tx --字段 db--> DB`;
            # keeping it as a second `方法调用` edge misreads a field access as a
            # direct type-to-type call. Longer field chains (`tx.db.freelist.count`)
            # still name the collaborator at the end of the chain, so only a direct
            # owner-field match is folded into the field edge.
            direct_field = field_by_type.get((caller, callee)) if caller and callee else ""
            if (
                caller
                and callee
                and caller != callee
                and ":" in anchor
                and in_scope_anchor
                and not direct_field
            ):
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
    declared = _declared_type_anchors()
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
        own = _structure_edges(str(package), clean, extra, units, related)
        known = {str(unit.get("name") or "") for unit in units} | set(related)
        for edge in own:
            for node_id in (edge["from"], edge["to"]):
                name = str(node_id).rsplit(":", 1)[-1]
                if name and name not in known:
                    known.add(name)
                    fallback = str(edge.get("anchor") or "")
                    anchor = (
                        _collaborator_anchor(declared, name, str(package), fallback)
                        if str(edge.get("kind") or "") == "calls"
                        else fallback
                    )
                    related.setdefault(
                        name,
                        {
                            "package": str(package),
                            "field": "" if str(edge.get("kind") or "") == "calls" else name,
                            "kind": str(edge.get("kind") or "field"),
                            "owner": "",
                            "anchor": anchor,
                        },
                    )
        related_by_package[str(package)] = related
        edges_all.extend(own)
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
                    f"实现行 {_int(unit.get('lines')):,} 行 · "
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
                "detail": (
                    "方法调用协作者"
                    if str(ref.get("kind") or "") == "calls"
                    else f"字段 `{ref.get('field') or name}` 的类型引用"
                ),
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
            "卡片中的 N 行为该类型/单元的实现行数（不含注释与空行），文件方框中的行数为文件总行数，两者口径不同",
            "箭头为可证源码调用点与字段类型边；经本类型直接字段转调的调用已归并到字段边，跨核心单元的方法引用见调用路径样本",
        ],
        "evidence": sorted(
            {node["anchor"] for node in nodes if node["anchor"]}
            | {edge["anchor"] for edge in edges if edge["anchor"]}
        ),
    }
