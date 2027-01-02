#!/usr/bin/env python3
"""The layered architecture diagram: package nodes, edges, inbound rows and internal groups."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping

from ingest import chapter_model, source_model
from lib._lazy import config as _config

EXTERNAL_DEP_GROUP = "章外依赖"
INBOUND_DEP_GROUP = "入向依赖"
MAX_FILE_COLLABORATIONS = 5
MAX_FILE_BOXES = 6
MAX_BOX_RELATIONS = 4
_KIND_LABELS = {"type": "类型", "function": "函数", "const": "常量", "unknown": "单元"}
_PLATFORM_FILE_RE = re.compile(
    r"_(?:aix|android|darwin|dragonfly|freebsd|illumos|ios|linux|netbsd|openbsd|plan9|"
    r"solaris|unix|windows|386|amd64|arm|arm64|loong64|mips|mips64|ppc64|ppc64le|"
    r"riscv64|s390x|wasm)(?:\.[A-Za-z0-9]+)?$"
)


def _is_platform_file(label: object) -> bool:
    """Whether a source file name is a per-platform build variant (e.g. `bolt_linux.go`)."""
    return bool(_PLATFORM_FILE_RE.search(_file_label(label)))


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def inbound_rows(packages: Mapping[str, Mapping]) -> list[tuple[str, str, int]]:
    """(caller, target, weight) inbound project dependencies attached to a package."""
    rows: list[tuple[str, str, int]] = []
    for target, info in sorted(packages.items()):
        clean = info if isinstance(info, Mapping) else {}
        reverse = clean.get("reverse_dependencies")
        if not isinstance(reverse, (list, tuple)):
            continue
        for item in reverse:
            weight = 0
            if isinstance(item, Mapping):
                caller = str(item.get("name") or item.get("target") or item.get("package") or "")
                weight = _int(item.get("weight"))
            else:
                caller = str(item or "")
            if caller and caller != str(target):
                rows.append((caller, str(target), weight))
    return rows


def _file_rel(value: object) -> str:
    return str(value or "").replace("\\", "/").strip()


def _file_label(value: object) -> str:
    path = _file_rel(value)
    return os.path.basename(path) if path else ""


def internal_groups(info: Mapping) -> list[dict]:
    """Single-package files with canonical unit and public-entry counts."""
    return chapter_model.internal_groups(info)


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
        if classes and len(packages) > 1:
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


def _package_file_total(info: Mapping, groups: list[dict]) -> int:
    file_lines = info.get("file_lines") if isinstance(info, Mapping) else None
    return max(
        _int(info.get("files") if isinstance(info, Mapping) else 0),
        len(file_lines) if isinstance(file_lines, Mapping) else 0,
        len(groups),
    )


def _path_file(row: Mapping, side: str) -> str:
    rel = row.get(f"{side}_rel") or row.get(f"{side}_file")
    if not rel:
        anchor = str(row.get(f"{side}_anchor") or "")
        rel = anchor.rpartition(":")[0] if ":" in anchor else ""
    return _file_rel(rel)


def _path_identity(row: Mapping) -> tuple:
    entry_rel = _path_file(row, "entry")
    sink_rel = _path_file(row, "sink")
    return (
        entry_rel,
        str(row.get("entry") or ""),
        str(row.get("entry_anchor") or _anchor(entry_rel, row.get("entry_line"))),
        sink_rel,
        str(row.get("sink") or ""),
        str(row.get("sink_anchor") or _anchor(sink_rel, row.get("sink_line"))),
        _int(row.get("hops")),
    )


def _file_path_rows(info: Mapping, paths: list[dict] | None) -> list[Mapping]:
    candidates: list[Mapping] = []
    if isinstance(info, Mapping):
        candidates.extend(row for row in (info.get("paths") or []) if isinstance(row, Mapping))
    candidates.extend(row for row in (paths or []) if isinstance(row, Mapping))
    seen: set[tuple] = set()
    rows: list[Mapping] = []
    for row in candidates:
        if str(row.get("broken_at") or "").strip():
            continue
        key = _path_identity(row)
        if key in seen:
            continue
        seen.add(key)
        rows.append(row)
    return rows


def _crossing_call(row: Mapping, source: str, target: str) -> tuple[str, str]:
    found = ("", "")
    for step in row.get("steps") or []:
        if not isinstance(step, Mapping):
            continue
        rel = _file_label(step.get("rel") or step.get("file"))
        if rel != source:
            continue
        decl = _file_label(step.get("decl_rel") or step.get("decl_file"))
        if decl and decl != target:
            continue
        anchor = _path_anchor(step, "anchor")
        if anchor:
            found = (anchor, str(step.get("call") or ""))
    return found


def _file_collaborations(info: Mapping, paths: list[dict] | None) -> list[dict]:
    buckets: dict[tuple[str, str], list[Mapping]] = {}
    for row in _file_path_rows(info, paths):
        source = _file_label(_path_file(row, "entry"))
        target = _file_label(_path_file(row, "sink"))
        if not source or not target or source == target:
            continue
        buckets.setdefault((source, target), []).append(row)
    edges: list[dict] = []
    for (source, target), rows in buckets.items():
        ordered = sorted(
            rows,
            key=lambda row: (
                _int(row.get("hops")),
                str(row.get("entry") or ""),
                str(row.get("sink") or ""),
                _path_identity(row),
            ),
        )
        representative = ordered[0]
        anchor, call = _crossing_call(representative, source, target)
        edges.append(
            {
                "from": source,
                "to": target,
                "count": len(rows),
                "label": str(len(rows)),
                "entry": str(representative.get("entry") or ""),
                "sink": str(representative.get("sink") or ""),
                "call": call,
                "anchor": anchor,
                "platform": _is_platform_file(source) or _is_platform_file(target),
            }
        )
    edges.sort(key=lambda edge: (-edge["count"], edge["from"], edge["to"]))
    return edges


def _relation_side_rows(rows: list[tuple[int, str]]) -> list[str]:
    rows.sort(key=lambda item: (-item[0], item[1]))
    shown = [text for _, text in rows[:MAX_BOX_RELATIONS]]
    hidden = [text for _, text in rows[MAX_BOX_RELATIONS:]]
    if hidden:
        shown.append(f"另 {len(hidden)} 个文件（{'、'.join(hidden)}）")
    return shown


def _relation_side_entries(rows: list[tuple[int, str, bool]]) -> list[str]:
    """Box relation lines carry the direction, target file and path count."""
    rows.sort(key=lambda item: (-item[0], item[1]))
    shown = [
        f"{text}（{count}{'，平台适配，非业务协作' if platform else ''}）"
        for count, text, platform in rows[:MAX_BOX_RELATIONS]
    ]
    hidden = [text for _, text, _platform in rows[MAX_BOX_RELATIONS:]]
    if hidden:
        shown.append(f"另 {len(hidden)} 个文件（{'、'.join(hidden)}）")
    return shown


def _file_relation_row(label: str, edges: list[dict]) -> str:
    """In-box collaboration summary for one file, split into outbound and inbound."""
    if not label:
        return ""
    outbound: list[tuple[int, str, bool]] = []
    inbound: list[tuple[int, str, bool]] = []
    for edge in edges:
        count = _int(edge.get("count"))
        source = str(edge.get("from") or "")
        target = str(edge.get("to") or "")
        platform = bool(edge.get("platform"))
        if source == label and target:
            outbound.append((count, f"→ {target}", platform))
        elif target == label and source:
            inbound.append((count, f"← {source}", platform))
    if not outbound and not inbound:
        return ""
    parts: list[str] = []
    if outbound:
        parts.append("出向 " + "、".join(_relation_side_entries(outbound)))
    if inbound:
        parts.append("入向 " + "、".join(_relation_side_entries(inbound)))
    return "协作：" + "；".join(parts)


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
    edge_pairs: set[tuple[str, str]] = set()
    node_by_id = {str(node["id"]): node for node in nodes}
    for source in sorted(packages):
        profile = profiles.get(source) or {}
        info = packages.get(source)
        attached = info.get("internal_depends_on") if isinstance(info, Mapping) else None
        rows = (
            [{"target": target, "weight": weight} for target, weight in attached.items()]
            if isinstance(attached, Mapping) and attached
            else profile.get("internal_dependencies") or []
        )
        for row in rows:
            target = str(row.get("target") or "")
            if not target or target == source:
                continue
            target_id = f"pkg:{target}"
            if target not in packages and target_id not in node_by_id:
                node = {
                    "id": target_id,
                    "label": f"{target}（章外）",
                    "kind": "package",
                    "group": EXTERNAL_DEP_GROUP,
                    "detail": f"项目内包（本章未展开），被 `{source}` 依赖",
                    "anchor": node_anchors.get(source, ""),
                }
                node_by_id[target_id] = node
                nodes.append(node)
            anchor = cross_anchors.get((source, target)) or node_anchors.get(source, "")
            pair = (f"pkg:{source}", target_id)
            edge_pairs.add(pair)
            edges.append(
                {
                    "from": pair[0],
                    "to": pair[1],
                    "kind": "dependency",
                    "label": str(_int(row.get("weight"))),
                    "anchor": anchor,
                }
            )
    for caller, target, weight in inbound_rows(packages):
        from_id, to_id = f"pkg:{caller}", f"pkg:{target}"
        if from_id not in node_by_id:
            node = {
                "id": from_id,
                "label": caller,
                "kind": "package",
                "group": INBOUND_DEP_GROUP,
                "detail": f"项目内调用方，依赖 `{target}`",
                "anchor": node_anchors.get(target, ""),
            }
            node_by_id[from_id] = node
            nodes.append(node)
        if (from_id, to_id) in edge_pairs:
            continue
        edge_pairs.add((from_id, to_id))
        edges.append(
            {
                "from": from_id,
                "to": to_id,
                "kind": "inbound",
                "label": str(weight) if weight else "入向",
                "anchor": node_anchors.get(caller) or node_anchors.get(target, ""),
            }
        )
    edges.sort(key=lambda edge: (edge["from"], edge["to"], edge["kind"], edge["anchor"]))
    # One package is covered by the chapter: its map is the package's internal files, not
    # a two-box chart of itself and an inbound caller; the caller stays as an outside box.
    single = len(packages) == 1
    info = packages[sorted(packages)[0]] if single else {}
    groups = internal_groups(info) if single else []
    file_total = _package_file_total(info, groups) if single else 0
    single_file = single and file_total == 1 and len(groups) == 1
    all_file_edges = _file_collaborations(info, paths) if single and not single_file else []
    file_edge_total = len(all_file_edges)
    file_edges = all_file_edges[:MAX_FILE_COLLABORATIONS]
    if single and not single_file:
        collaborators = {str(edge.get("from") or "") for edge in all_file_edges} | {
            str(edge.get("to") or "") for edge in all_file_edges
        }
        if collaborators:
            groups = [group for group in groups if str(group.get("label") or "") in collaborators]
        groups = [
            {
                **group,
                "relations": _file_relation_row(str(group.get("label") or ""), all_file_edges),
                "platform_adapter": _is_platform_file(group.get("label")),
            }
            for group in groups
        ]
    external_deps: list[tuple[str, int]] = []
    if single:
        raw_deps = info.get("depends_on") if isinstance(info, Mapping) else None
        if isinstance(raw_deps, Mapping):
            external_deps = sorted(
                ((str(name), int(weight)) for name, weight in raw_deps.items() if str(name)),
                key=lambda item: (-item[1], item[0]),
            )
    if single and not single_file:
        title = _tpl("diagram_layers_single_title", "系统地图与协作边界")
        caption = _tpl("diagram_layers_single_caption", "标注系统位置、协作方向与依赖边界")
        legend = [
            f"方框列出有跨文件协作的文件（按行数降序节选至多 {MAX_FILE_BOXES} 个）；"
            f"框内“协作”列文件、方向与路径条数（每向至多列 {MAX_BOX_RELATIONS} 个，"
            "其余标“另 N 个文件”）；方框行数为源码文件总行数，"
            "不等于图中核心类型卡片的单元实现行数",
            "方框下方按调用路径聚合跨文件协作（箭头由调用方指向被调方，数字为路径条数，"
            "来自包内静态调用路径索引的聚合计数，同一对文件按不同入口/调用点分别计数，"
            "示例只给出一条代表路径，是跨文件调用路径聚合而非依赖边数，附示例路径与源码坐标；"
            "仅统计跨文件调用路径，不含同文件类型/字段边；同一对文件可因不同调用而双向均有路径，"
            "不表示循环依赖；文件名带 `_linux`、`_windows` 等平台后缀的文件只作平台适配落点，"
            "不表示业务模块协作）；包外箭头为项目内包依赖（数字为引用次数）",
        ]
    elif single:
        title = _tpl("diagram_layers_single_title", "单包内部单元与依赖关系")
        caption = _tpl("diagram_layers_single_caption", "标注单包职责与核心类型")
        legend = [
            "包行下拆出该源码文件的核心类型节点，标注类型、行数与公开入口",
            "外部依赖单列引用次数；箭头为项目内包依赖（数字为引用次数）",
        ]
    else:
        title = _tpl("diagram_layers_title", "模块分层与依赖方向")
        caption = _tpl("diagram_layers_caption", "标注模块分层与依赖方向")
        legend = [
            "分组框为职责层",
            "箭头为项目内包依赖（数字为引用次数，未记录次数时标“入向”）",
        ]
    return {
        "kind": "layers",
        "title": title,
        "caption": caption,
        "nodes": nodes,
        "edges": edges,
        "internal_groups": groups,
        "single_file": single_file,
        "file_total": file_total,
        "file_edges": file_edges,
        "file_edges_omitted": all_file_edges[MAX_FILE_COLLABORATIONS:],
        "file_edge_total": file_edge_total,
        "external_deps": external_deps,
        "legend": legend,
        "evidence": sorted(
            {node["anchor"] for node in nodes if node["anchor"]}
            | {anchor for anchor in cross_anchors.values() if anchor}
            | {str(edge["anchor"]) for edge in file_edges if edge.get("anchor")}
        ),
    }
