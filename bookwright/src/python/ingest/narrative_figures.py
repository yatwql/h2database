#!/usr/bin/env python3
"""Render `NarrativePlan` diagram specs as deterministic ASCII figures.

The renderer only consumes `DiagramSpec` nodes/edges/groups/legend; it never reads
package statistics directly, so the drawing a reader sees is the same model the
chapter prose is planned from.
"""

from __future__ import annotations

from collections.abc import Mapping

from ingest import architecture, narrative_layers, narrative_plan, narrative_structure
from lib._asciilayout import _card, _pack_boxes, _wrap, _wrapped


def _nodes_by_group(diagram: Mapping) -> list[tuple[str, list[dict]]]:
    groups: dict[str, list[dict]] = {}
    for node in diagram.get("nodes") or []:
        if isinstance(node, Mapping):
            key = str(node.get("group") or "模块")
            groups.setdefault(key, []).append(dict(node))
    return list(groups.items())


def _evidence_row(diagram: Mapping, width: int) -> list[str]:
    evidence = [str(anchor) for anchor in (diagram.get("evidence") or []) if anchor]
    if not evidence:
        return []
    shown = evidence[:5]
    suffix = f" 等（共 {len(evidence)} 处）" if len(evidence) > len(shown) else ""
    return ["", *_wrap("源码参考：" + "、".join(shown) + suffix, width)]


def _legend(diagram: Mapping, width: int) -> list[str]:
    legend = [str(item) for item in (diagram.get("legend") or []) if item]
    if not legend:
        return []
    return ["", *_wrap("读图：" + "；".join(legend), width)]


def _edge_text(edge: Mapping, labels: Mapping[str, str]) -> str:
    source = labels.get(str(edge.get("from") or ""), str(edge.get("from") or ""))
    target = labels.get(str(edge.get("to") or ""), str(edge.get("to") or ""))
    label = str(edge.get("label") or "")
    anchor = str(edge.get("anchor") or "")
    tail = f"（{anchor}）" if ":" in anchor else ""
    return f"  {source} ──{label}──▶ {target}{tail}"


def _chapter_package_count(diagram: Mapping) -> int:
    """Nodes that are the chapter's own packages, not out-of-chapter dependency markers."""
    return sum(
        1
        for node in (diagram.get("nodes") or [])
        if isinstance(node, Mapping)
        and str(node.get("group") or "") not in narrative_structure.OUT_OF_CHAPTER_GROUPS
    )


def _render_internal_groups(groups: list[Mapping], width: int, total: int = 0) -> list[str]:
    """Single-package map: one card per source file with its size and core units."""
    lines: list[str] = []
    shown = groups[: narrative_layers.MAX_FILE_BOXES]
    try:
        file_total = max(int(total or 0), len(groups))
    except (TypeError, ValueError):
        file_total = len(groups)
    if shown:
        if file_total > len(shown):
            header = f"源码文件方框（按行数降序节选 {len(shown)} 个）："
        else:
            header = f"源码文件方框（按行数降序列出全部 {len(shown)} 个）："
        _wrapped(lines, header, width)
    for group in shown:
        details = []
        try:
            group_lines = int(group.get("lines") or 0)
        except (TypeError, ValueError):
            group_lines = 0
        if group_lines > 0:
            details.append(f"文件 {group_lines:,} 行")
        if group.get("platform_adapter"):
            details.append("平台适配文件（按目标平台后缀区分，非业务协作边）")
        relations = str(group.get("relations") or "")
        if relations:
            details.append(relations)
        lines += _pack_boxes(
            [_card(str(group.get("label") or ""), details, width, max_width=width)],
            width,
        )
    return lines


def _render_file_edges(
    edges: list[Mapping],
    width: int,
    *,
    indent: str = "",
    total: int = 0,
    omitted_edges: list[Mapping] | None = None,
) -> list[str]:
    """Aggregated cross-file call paths under the file blocks."""
    if not edges:
        return []
    lines: list[str] = []
    wrapped = _wrap(
        f"{indent}跨文件协作（按调用路径聚合，箭头由调用方指向被调方）：",
        width,
    )
    if wrapped:
        lines.append(wrapped[0])
        lines.extend(wrapped[1:])
    for edge in edges[:5]:
        if not isinstance(edge, Mapping):
            continue
        source = str(edge.get("from") or "")
        target = str(edge.get("to") or "")
        if not source or not target:
            continue
        count = str(edge.get("count") or edge.get("label") or 0)
        anchor = str(edge.get("anchor") or "")
        arrow = f"──{count} 条路径──▶" if anchor else f"──{count}──▶"
        text = f"{indent}{source} {arrow} {target}"
        entry = str(edge.get("entry") or "")
        sink = str(edge.get("call") or edge.get("sink") or "")
        if entry and sink:
            text += f"；示例路径：{entry} → {sink}"
        if anchor:
            text += f"（示例坐标：{anchor}）"
        if edge.get("platform"):
            text += "（平台适配文件，非业务协作边）"
        wrapped = _wrap(text, width)
        if wrapped:
            lines.append(wrapped[0])
            lines.extend(wrapped[1:])
    omitted = max(0, int(total or 0) - len(edges))
    if omitted:
        note = f"{indent}另 {omitted} 组跨文件协作未列出（共 {total} 组）"
        hidden = [
            f"{edge.get('from') or ''} → {edge.get('to') or ''}"
            for edge in (omitted_edges or [])[:5]
            if isinstance(edge, Mapping) and edge.get("from") and edge.get("to")
        ]
        if hidden:
            note += "：" + "、".join(hidden)
        _wrapped(lines, note, width)
    return lines


def _render_single_file_group(group: Mapping, width: int) -> list[str]:
    """Core type nodes of a single source file instead of one file-sized box."""
    label = str(group.get("label") or "")
    summary = str(group.get("summary") or "")
    detail = f"{label} · {summary}" if summary else label
    lines = _wrap(f"核心类型（{detail}）：", width)
    cards = [
        _card(str(item.get("name") or ""), [str(item.get("detail") or "")], width, max_width=width)
        for item in (group.get("items") or [])
        if isinstance(item, Mapping) and str(item.get("name") or "")
    ]
    lines += _pack_boxes(cards, width)
    return lines


def _render_external_deps(
    lines: list[str], diagram: Mapping, width: int, include_external: bool, single_file: bool
) -> bool:
    external_deps = [
        item
        for item in (diagram.get("external_deps") or [])
        if isinstance(item, (list, tuple)) and len(item) == 2
    ]
    show_external = bool(external_deps) and (include_external or single_file)
    if show_external:
        listed = "、".join(f"{name}（{weight}）" for name, weight in external_deps)
        _wrapped(lines, f"外部依赖（引用次数）：{listed}", width)
    elif external_deps:
        _wrapped(lines, "外部依赖见前文章节图示。", width)
    return show_external


def _render_package_edges(lines: list[str], edges: list[dict], labels: dict, width: int) -> None:
    lines.append("")
    if edges:
        inbound = any(str(edge.get("kind") or "") == "inbound" for edge in edges)
        header = (
            "项目内包依赖（箭头指向被依赖方，数字为引用次数，未记录次数时标“入向”）："
            if inbound
            else "项目内包依赖（箭头指向被依赖方，数字为引用次数）："
        )
        _wrapped(lines, header, width)
        for edge in edges[:10]:
            _wrapped(lines, _edge_text(edge, labels), width)
    else:
        _wrapped(lines, "（未记录到项目内跨包调用）", width)


def _render_layers(diagram: Mapping, width: int, include_external: bool) -> architecture.Figure:
    lines = _wrap(f"{diagram.get('title')}：", width)
    groups = [
        group for group in (diagram.get("internal_groups") or []) if isinstance(group, Mapping)
    ]
    lines += _render_layer_groups(diagram, groups, width)
    # The structure figure carries the per-type cards; repeating them here duplicated its cards.
    edges = [dict(edge) for edge in (diagram.get("edges") or []) if isinstance(edge, Mapping)]
    file_edges = [
        dict(edge) for edge in (diagram.get("file_edges") or []) if isinstance(edge, Mapping)
    ]
    labels = {
        str(node.get("id") or ""): str(node.get("label") or "")
        for node in (diagram.get("nodes") or [])
        if isinstance(node, Mapping)
    }
    single_file = bool(diagram.get("single_file"))
    if groups and not single_file:
        show_external = False
    else:
        show_external = _render_external_deps(lines, diagram, width, include_external, single_file)
    _render_package_edges(lines, edges, labels, width)
    if not include_external and not show_external:
        _wrapped(lines, "（外部依赖已在首次出现的章节图示中列出）", width)
    lines += _legend(diagram, width)
    lines += _evidence_row(diagram, width)
    return architecture._figure(
        "architecture",
        str(diagram.get("title") or "模块分层与依赖方向"),
        str(diagram.get("caption") or "标注模块分层与依赖方向"),
        lines,
        width,
        {
            "pkgs": _chapter_package_count(diagram),
            "edges": len(edges) + int(diagram.get("file_edge_total") or len(file_edges)),
            "data": 1,
        },
        meta=False,
    )


def _render_layer_groups(diagram: Mapping, groups: list[Mapping], width: int) -> list[str]:
    """Package/file boxes of the layered figure; a single package holds its file boxes."""
    lines: list[str] = []
    placed_files = False
    single_file = bool(diagram.get("single_file")) and len(groups) == 1
    file_total = int(diagram.get("file_total") or 0)
    file_edges = [edge for edge in (diagram.get("file_edges") or []) if isinstance(edge, Mapping)]
    omitted_edges = [
        edge for edge in (diagram.get("file_edges_omitted") or []) if isinstance(edge, Mapping)
    ]
    file_edge_total = int(diagram.get("file_edge_total") or 0)
    for group, nodes in _nodes_by_group(diagram):
        if groups and any(str(node.get("id") or "").startswith("pkg:") for node in nodes):
            for node in nodes:
                _wrapped(
                    lines, f"{group} · 包 {node['label']}（{node.get('detail') or ''}）", width
                )
            if not placed_files:
                if single_file:
                    file_lines = _render_single_file_group(groups[0], width - 2)
                    for file_line in file_lines:
                        lines.append("  " + file_line)
                else:
                    file_lines = _render_internal_groups(groups, width - 2, file_total)
                    for file_line in file_lines:
                        lines.append("  " + file_line)
                    lines.extend(
                        _render_file_edges(
                            file_edges,
                            width - 2,
                            indent="  ",
                            total=file_edge_total,
                            omitted_edges=omitted_edges,
                        )
                    )
                placed_files = True
            continue
        _wrapped(lines, f"{group}（{len(nodes)}）", width)
        cards = [
            _card(str(node["label"]), [str(node.get("detail") or "")], width, max_width=width)
            for node in nodes
        ]
        lines += _pack_boxes(cards, width)
    if groups and not placed_files:
        if single_file:
            lines += _render_single_file_group(groups[0], width)
        else:
            lines += _render_internal_groups(groups, width, file_total)
            lines += _render_file_edges(
                file_edges, width, total=file_edge_total, omitted_edges=omitted_edges
            )
    return lines


def _display_width(text: str) -> int:
    return sum(2 if ord(char) > 0x2E7F else 1 for char in str(text))


def _anchor_split(entry: str) -> tuple[str, str]:
    """Split a trailing `（anchor）` from an entry so it can move to its own row."""
    if not entry.endswith("）"):
        return entry, ""
    start = entry.rfind("（")
    if start <= 0:
        return entry, ""
    return entry[:start], entry[start:]


def _indented(text: str, indent: str, limit: int) -> list[str]:
    """Wrap one entry under an indent, keeping every row inside the column budget."""
    budget = max(8, limit - _display_width(indent))
    return [f"{indent}{part}" for part in (_wrap(text, budget) or [text])]


def _head_rows(head: str, limit: int) -> list[str]:
    """Rows for an overlong entry head, breaking first at the `name: type` colon."""
    if _display_width(f"  {head}") <= limit:
        return [f"  {head}"]
    name, separator, rest = head.partition(": ")
    if separator:
        rows = [f"  {name}:"]
        if rest:
            rows.extend(_indented(rest, "  ", limit))
        return rows
    return _indented(head, "  ", limit)


def _entry_rows(prefix: str, entry: str, limit: int) -> list[str]:
    """Rows for one entry; a long entry keeps its type and `（anchor）` on separate rows."""
    fresh = f"{prefix}{entry}"
    if _display_width(fresh) <= limit:
        return [fresh]
    head, tail = _anchor_split(entry)
    if not tail:
        if prefix == "  ":
            return _head_rows(head, limit)
        return [prefix.rstrip(), *_head_rows(head, limit)]
    if _display_width(f"{prefix}{head}") <= limit:
        rows = [f"{prefix}{head}"]
    else:
        rows = _head_rows(head, limit)
        if prefix != "  ":
            rows.insert(0, prefix.rstrip())
    tail_row = f"  {tail}"
    if _display_width(tail_row) <= limit:
        rows.append(tail_row)
    else:
        rows.extend(_indented(tail, "  ", limit))
    return rows


def _wrapped_entries(lines: list[str], title: str, entries: list[str], width: int) -> None:
    """Pack entries at their own boundary so an identifier is never split mid-token.

    An entry wider than the row budget moves to its own rows: a trailing
    `（anchor）` rides on the next row so the source coordinate stays whole and
    the drawing stays inside `ascii_max_cols`.
    """
    if not entries:
        return
    limit = max(18, int(width) - 2)
    logical: list[str] = []
    line = ""
    for index, entry in enumerate(entries):
        if index == 0:
            prefix = f"{title}："
            candidate = f"{prefix}{entry}"
        elif line:
            prefix = ""
            candidate = f"{line}、{entry}"
        else:
            prefix = "  "
            candidate = f"{prefix}{entry}"
        if _display_width(candidate) <= limit:
            line = candidate
            continue
        if line:
            logical.append(line)
            line = ""
        fresh_prefix = f"{title}：" if index == 0 and not logical else "  "
        logical.extend(_entry_rows(fresh_prefix, entry, limit))
    if line:
        logical.append(line)
    lines.extend(logical)


def _render_structure_edges(edges: list[dict], labels: Mapping[str, str], width: int) -> list[str]:
    """Draw the structure figure's edges as a per-source tree, plus its three-kind legend."""
    lines = [""]
    if not edges:
        _wrapped(lines, "（所选类型之间未记录直接源码调用点）", width)
        return lines
    _wrapped(lines, "类型协作（箭头为可证源码调用点与字段类型边）：", width)
    grouped: dict[str, list[dict]] = {}
    for edge in edges[:10]:
        source = labels.get(str(edge.get("from") or ""), str(edge.get("from") or ""))
        grouped.setdefault(source, []).append(edge)
    flattened = [edge for rows in grouped.values() for edge in rows]
    for position, edge in enumerate(flattened):
        branch = "  └─ " if position == len(flattened) - 1 else "  ├─ "
        _wrapped(lines, branch + _edge_text(edge, labels), width)
    _wrapped(
        lines,
        "图例：字段＝字段类型边；方法调用＝可证调用点；方法引用＝调用协作者；"
        "卡片中的 N 行为该类型/单元的实现行数（不含注释与空行），与术语表实现行同口径；"
        "跨核心单元的方法引用（见调用路径样本）不在本图展开",
        width,
    )
    return lines


def _field_declarations(packages: Mapping) -> dict[str, list[dict]]:
    """Type name -> direct fields declared by the source, with anchors and type tokens."""
    units: list[Mapping] = []
    for info in packages.values():
        if not isinstance(info, Mapping):
            continue
        rows = info.get("key_classes") or info.get("classes") or []
        units.extend(row for row in rows if isinstance(row, Mapping) and row.get("name"))
    try:
        from lib import _prereq  # noqa: PLC0415

        inventory = _prereq.inventory()
        all_packages = inventory.get("packages") if isinstance(inventory, Mapping) else None
        for info in (all_packages or {}).values():
            if not isinstance(info, Mapping):
                continue
            units.extend(
                row
                for row in (info.get("classes") or [])
                if isinstance(row, Mapping) and row.get("name")
            )
    except Exception:
        pass
    known = {str(unit.get("name") or "") for unit in units if unit.get("name")}
    declarations: dict[str, list[dict]] = {}
    seen: set[tuple[str, str]] = set()
    for unit in units:
        owner = str(unit.get("name") or "")
        if not owner:
            continue
        rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
        for field in unit.get("fields") or []:
            if not isinstance(field, Mapping):
                continue
            name = str(field.get("name") or "")
            raw_type = str(field.get("type") or "").strip()
            if not name or not raw_type or (owner, name) in seen:
                continue
            seen.add((owner, name))
            tokens = narrative_structure._field_type_tokens(raw_type, known)
            try:
                line = int(field.get("line") or 0)
            except (TypeError, ValueError):
                line = 0
            anchor = f"{rel}:{line}" if rel and line > 0 else ""
            reference = bool(tokens) or any(
                marker in raw_type for marker in ("*", "[]", "map[", "func(")
            )
            declarations.setdefault(owner, []).append(
                {
                    "name": name,
                    "type": raw_type,
                    "tokens": tokens,
                    "anchor": anchor,
                    "reference": reference,
                }
            )
    return declarations


def _direct_field_types(declarations: Mapping[str, list[dict]]) -> dict[str, set[str]]:
    """Type name -> direct field type names only; no transitive closure."""
    return {
        owner: {
            token
            for field in fields
            for token in (field.get("tokens") or [])
            if token and token != owner
        }
        for owner, fields in declarations.items()
    }


def _split_reference_nodes(
    primary: list[dict],
    references: list[dict],
    edges: list[dict],
    labels: Mapping[str, str],
    field_types: Mapping[str, set[str]],
) -> tuple[list[dict], list[dict]]:
    """Field-reference types vs method-only collaborators, by direct declared fields."""
    direct_types: set[str] = set()
    for node in primary:
        direct_types |= field_types.get(str(node.get("label") or ""), set())
    field_targets = {
        str(edge.get("to") or "")
        for edge in edges
        if str(edge.get("kind") or "") == "field" or str(edge.get("label") or "").startswith("字段")
    }
    field_refs: list[dict] = []
    method_refs: list[dict] = []
    for node in references:
        label = str(node.get("label") or "")
        node_id = str(node.get("id") or "")
        detail = str(node.get("detail") or "")
        if field_types:
            is_field = label in direct_types
        else:
            is_field = node_id in field_targets or ("字段" in detail and "方法调用" not in detail)
        (field_refs if is_field else method_refs).append(node)
    return field_refs, method_refs


def _field_reference_entries(
    primary: list[dict], declarations: Mapping[str, list[dict]], field_refs: list[dict]
) -> list[str]:
    """Readable field references declared directly on the primary types."""
    entries: list[str] = []
    seen: set[tuple[str, str, str]] = set()
    for node in primary:
        owner = str(node.get("label") or "")
        for field in declarations.get(owner, []):
            if not field.get("reference"):
                continue
            key = (str(field.get("name")), str(field.get("type")), str(field.get("anchor")))
            if key in seen:
                continue
            seen.add(key)
            text = f"{field['name']}: {field['type']}"
            anchor = str(field.get("anchor") or "")
            entries.append(f"{text}（{anchor}）" if anchor else text)
    if entries:
        return entries
    return [f"{node['label']}（{node.get('anchor') or '无坐标'}）" for node in field_refs]


def _render_structure(
    diagram: Mapping, width: int, packages: Mapping | None = None
) -> architecture.Figure:
    lines = _wrap(f"{diagram.get('title')}：", width)
    edges = [dict(edge) for edge in (diagram.get("edges") or []) if isinstance(edge, Mapping)]
    labels = {
        str(node.get("id") or ""): str(node.get("label") or "")
        for node in (diagram.get("nodes") or [])
        if isinstance(node, Mapping)
    }
    declarations = _field_declarations(packages or {})
    field_types = _direct_field_types(declarations)
    for group, nodes in _nodes_by_group(diagram):
        primary = [node for node in nodes if not node.get("reference")]
        references = [node for node in nodes if node.get("reference")]
        _wrapped(lines, f"包 {group}（{len(primary)}）", width)
        cards = [
            _card(
                str(node["label"]),
                [str(node.get("detail") or ""), str(node.get("anchor") or "")],
                width,
                max_width=width,
            )
            for node in primary
        ]
        lines += _pack_boxes(cards, width)
        if references:
            field_refs, method_refs = _split_reference_nodes(
                primary, references, edges, labels, field_types
            )
            field_entries = _field_reference_entries(primary, declarations, field_refs)
            method_entries = [
                f"{node['label']}（{node.get('anchor') or '无坐标'}）" for node in method_refs
            ]
            for title, entries in (
                ("字段引用类型", field_entries),
                ("调用协作者", method_entries),
            ):
                if not entries:
                    continue
                _wrapped_entries(lines, title, entries, width)
    lines += _render_structure_edges(edges, labels, width)
    scope_units = [
        node
        for node in (diagram.get("nodes") or [])
        if isinstance(node, Mapping) and not node.get("reference")
    ]
    return architecture._figure(
        "data-model",
        str(diagram.get("title") or "核心类型与协作关系"),
        str(diagram.get("caption") or "梳理核心类型与协作关系"),
        lines,
        width,
        {"units": len(scope_units), "edges": len(edges), "data": 1},
        meta=False,
    )


def _append_flow_edges(
    lines: list[str],
    edges: list[dict],
    nodes: dict[str, dict],
    width: int,
    *,
    default_label: str,
    default_detail: str = "",
    notes: Mapping[str, list[str]] | None = None,
) -> None:
    for edge in edges:
        target = str(edge.get("to") or "")
        node = nodes.get(target) or {}
        _wrapped(lines, f"  │ {edge.get('label') or default_label}", width)
        anchor = str(node.get("anchor") or "")
        slot = f"（{anchor}）" if anchor else "（无源码坐标）"
        step = f"  ▼ [{node.get('detail') or default_detail}] {node.get('label')}{slot}"
        for note in (notes or {}).get(target, []):
            step += f"；{note}"
        _wrapped(lines, step, width)


def _argument_notes(diagram: Mapping) -> dict[str, list[str]]:
    """Step notes keyed by their main-step node id; never a main-path row."""
    notes: dict[str, list[str]] = {}
    for node in diagram.get("nodes") or []:
        if not isinstance(node, Mapping) or node.get("kind") != "argument":
            continue
        target = str(node.get("for") or "")
        if not target:
            continue
        anchor = str(node.get("anchor") or "")
        slot = f"（{anchor}）" if anchor else "（无源码坐标）"
        expression = str(node.get("expression") or node.get("label") or "")
        notes.setdefault(target, []).append(f"实参 {expression}{slot}")
    return notes


def _omitted_layers_figure(packages: list[str], width: int) -> architecture.Figure:
    """Skipped single-package shell: carries no data, so no figure number is consumed."""
    single = len(packages) == 1
    title = (
        narrative_layers._tpl("diagram_layers_single_title", "单包内部单元与依赖关系")
        if single
        else narrative_layers._tpl("diagram_layers_title", "模块分层与依赖方向")
    )
    caption = (
        narrative_layers._tpl("diagram_layers_single_caption", "标注单包职责与核心类型")
        if single
        else narrative_layers._tpl("diagram_layers_caption", "标注模块分层与依赖方向")
    )
    return architecture._figure(
        "architecture",
        title,
        caption,
        [],
        width,
        {"pkgs": len(packages), "edges": 0, "data": 0},
        meta=False,
    )


def _render_flow(diagram: Mapping, width: int) -> architecture.Figure:
    nodes = {
        str(node.get("id") or ""): dict(node)
        for node in (diagram.get("nodes") or [])
        if isinstance(node, Mapping)
    }
    entry = next((node for node in nodes.values() if node.get("kind") == "entry"), None)
    lines = _wrap(f"{diagram.get('title')}：", width)
    if entry:
        _wrapped(
            lines,
            f"入口：{entry.get('label')}（{entry.get('anchor')}）",
            width,
        )
    main_edges = [
        dict(edge)
        for edge in (diagram.get("edges") or [])
        if isinstance(edge, Mapping) and edge.get("kind") == "main"
    ]
    _append_flow_edges(
        lines,
        main_edges,
        nodes,
        width,
        default_label="顺序调用",
        notes=_argument_notes(diagram),
    )
    if any(node.get("kind") == "argument" for node in nodes.values()):
        lines.append("")
        _wrapped(
            lines,
            "读图：主干步骤行内的“实参 …”是调用前求值，不单独计步，求值可能的副作用计入所属步骤。",
            width,
        )
    path_edges = [
        dict(e)
        for e in (diagram.get("edges") or [])
        if isinstance(e, Mapping) and e.get("kind") == "path"
    ]
    if path_edges:
        lines.append("")
        _wrapped(lines, "路径样本（入口 → 落点）：", width)
        _append_flow_edges(
            lines, path_edges, nodes, width, default_label="调用路径", default_detail="路径样本"
        )
    loop_nodes = [
        dict(node)
        for node in (diagram.get("nodes") or [])
        if isinstance(node, Mapping) and node.get("kind") == "loop"
    ]
    if loop_nodes:
        lines.append("")
        _wrapped(lines, f"循环体调用（不进入主干）：共 {len(loop_nodes)} 处", width)
        for node in loop_nodes[:20]:
            anchor = str(node.get("anchor") or "")
            slot = f"（{anchor}）" if anchor else "（无源码坐标）"
            _wrapped(
                lines,
                f"  ├─ [{node.get('detail') or ''}] {node.get('label')}{slot}",
                width,
            )
    branches = [
        dict(node)
        for node in (diagram.get("nodes") or [])
        if isinstance(node, Mapping) and node.get("kind") == "conditional"
    ]
    if branches:
        entry_guards = [n for n in branches if n.get("category") == "entry-guard"]
        failure_branches = [n for n in branches if n.get("category") == "failure-branch"]
        panic_branches = [n for n in branches if n.get("category") == "panic-branch"]
        condition_branches = [
            n
            for n in branches
            if n.get("category") not in ("entry-guard", "failure-branch", "panic-branch")
        ]
        sections = []
        if entry_guards:
            sections.append(("入口拦截（主干之前）", entry_guards))
        if failure_branches:
            sections.append(("主干失败分支（离开主干）", failure_branches))
        if panic_branches:
            sections.append(("主干 panic 出口（终止提交）", panic_branches))
        if condition_branches:
            sections.append(("主干条件步骤（位于主干，条件执行）", condition_branches))
        for heading, items in sections:
            lines.append("")
            _wrapped(lines, f"{heading}：共 {len(items)} 处", width)
            for node in items[:20]:
                anchor = str(node.get("anchor") or "")
                slot = f"（{anchor}）" if anchor else "（无源码坐标）"
                _wrapped(
                    lines,
                    f"  ├─ [{node.get('detail') or ''}] {node.get('label')}{slot}",
                    width,
                )
            if len(items) > 20:
                _wrapped(lines, f"  └─ 另 {len(items) - 20} 条分支见机制事实表", width)
    return architecture._figure(
        "call-flow",
        str(diagram.get("title") or "主路径与条件分支"),
        str(diagram.get("caption") or "梳理主路径与条件分支"),
        lines,
        width,
        {
            "nodes": len(main_edges) + len(branches) + len(loop_nodes) + len(path_edges),
            "paths": len(path_edges) if path_edges else (1 if main_edges else 0),
            "steps": len(main_edges),
            "branches": len(branches),
            "data": 1 if (main_edges or branches or loop_nodes or path_edges) else 0,
        },
        meta=False,
    )


def architecture_figure(
    packages: object,
    *,
    width: int = architecture.DEFAULT_WIDTH,
    include_external: bool = True,
    paths: list[dict] | None = None,
    invariants: list[dict] | None = None,
    failures: list[dict] | None = None,
) -> architecture.Figure:
    """Layered architecture diagram rendered from the chapter's NarrativePlan."""
    clean = packages if isinstance(packages, Mapping) else {}
    plan = narrative_plan.build_narrative_plan(
        clean,
        paths=paths,
        invariants=invariants,
        failures=failures,
        max_mechanisms=1,
    )
    diagram = next((row for row in plan.get("diagrams") or [] if row.get("kind") == "layers"), None)
    if diagram is None:
        if plan.get("packages"):
            return _omitted_layers_figure(plan["packages"], max(1, int(width)))
        return architecture.architecture_figure(
            packages, width=width, include_external=include_external
        )
    return _render_layers(diagram, max(1, int(width)), include_external)


def data_model_figure(
    packages: object,
    *,
    width: int = architecture.DEFAULT_WIDTH,
    paths: list[dict] | None = None,
    invariants: list[dict] | None = None,
    failures: list[dict] | None = None,
) -> architecture.Figure:
    """Core type collaboration diagram rendered from the NarrativePlan."""
    clean = packages if isinstance(packages, Mapping) else {}
    plan = narrative_plan.build_narrative_plan(
        clean,
        paths=paths,
        invariants=invariants,
        failures=failures,
        max_mechanisms=1,
    )
    diagram = next(
        (row for row in plan.get("diagrams") or [] if row.get("kind") == "structure"), None
    )
    if diagram is None:
        return architecture.data_model_figure(packages, width=width)
    return _render_structure(diagram, max(1, int(width)), clean)


def call_flow_figure(
    packages: object,
    *,
    width: int = architecture.DEFAULT_WIDTH,
    paths: list[dict] | None = None,
    invariants: list[dict] | None = None,
    failures: list[dict] | None = None,
) -> architecture.Figure:
    """Entry-to-sink flow with main and conditional branches from the NarrativePlan."""
    clean = packages if isinstance(packages, Mapping) else {}
    plan = narrative_plan.build_narrative_plan(
        clean,
        paths=paths,
        invariants=invariants,
        failures=failures,
        max_mechanisms=1,
    )
    diagram = next((row for row in plan.get("diagrams") or [] if row.get("kind") == "flow"), None)
    if diagram is None:
        return architecture.call_flow_figure(packages, width=width)
    return _render_flow(diagram, max(1, int(width)))
