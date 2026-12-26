#!/usr/bin/env python3
"""The layered architecture diagram: package nodes, edges, inbound rows and internal groups."""

from __future__ import annotations

import os
from collections.abc import Mapping

from ingest import source_model
from lib._lazy import config as _config

EXTERNAL_DEP_GROUP = "章外依赖"
INBOUND_DEP_GROUP = "入向依赖"
_KIND_LABELS = {"type": "类型", "function": "函数", "const": "常量", "unknown": "单元"}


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


def internal_groups(info: Mapping) -> list[dict]:
    """Single-package internal units grouped by their source file."""
    units = [
        dict(unit)
        for unit in source_model.substantive_units(dict(info), units_key="key_classes")
        if isinstance(unit, Mapping) and str(unit.get("name") or "")
    ]
    groups: dict[str, list[Mapping]] = {}
    for unit in units:
        rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
        label = os.path.basename(rel) if rel else str(unit.get("name") or "")
        groups.setdefault(label, []).append(unit)
    ordered = sorted(
        groups.items(),
        key=lambda item: (-sum(_int(unit.get("lines")) for unit in item[1]), item[0]),
    )
    return [
        {
            "label": label,
            "summary": (
                f"{len(members)} 个单元 · {sum(_int(unit.get('lines')) for unit in members):,} 行 · "
                f"公开入口 {sum(source_model.public_api_count(dict(unit)) for unit in members)} 个"
            ),
            "items": [
                {
                    "name": str(unit.get("name") or ""),
                    "detail": (
                        f"{_KIND_LABELS.get(source_model.unit_kind(dict(unit)), '单元')} · "
                        f"{_int(unit.get('lines')):,} 行 · "
                        f"{source_model.public_api_count(dict(unit))} 公开入口"
                    ),
                }
                for unit in members[:6]
            ],
        }
        for label, members in ordered[:4]
    ]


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
    # One package is covered by the chapter: its map is the package's internal units, not
    # a two-box chart of itself and an inbound caller; the caller stays as an outside box.
    single = len(packages) == 1
    groups = internal_groups(packages[sorted(packages)[0]]) if single else []
    single_file = single and len(groups) == 1
    external_deps: list[tuple[str, int]] = []
    if single:
        info = packages[sorted(packages)[0]]
        raw_deps = info.get("depends_on") if isinstance(info, Mapping) else None
        if isinstance(raw_deps, Mapping):
            external_deps = sorted(
                (
                    (str(name), int(weight))
                    for name, weight in raw_deps.items()
                    if str(name)
                ),
                key=lambda item: (-item[1], item[0]),
            )
    return {
        "kind": "layers",
        "title": (
            _tpl("diagram_layers_single_title", "单包内部单元与依赖关系")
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
        "internal_groups": groups,
        "single_file": single_file,
        "external_deps": external_deps,
        "legend": (
            (
                [
                    "包行下拆出该源码文件的核心类型节点，标注类型、行数与公开入口",
                    "外部依赖单列引用次数；箭头为项目内包依赖（数字为引用次数）",
                ]
                if single_file
                else [
                    "包行下缩进的方框为其源码文件，标注单元数、行数与核心单元",
                    "箭头为项目内包依赖（数字为引用次数）",
                ]
            )
            if single
            else [
                "分组框为职责层",
                "箭头为项目内包依赖（数字为引用次数，未记录次数时标“入向”）",
            ]
        ),
        "evidence": sorted(
            {node["anchor"] for node in nodes if node["anchor"]}
            | {anchor for anchor in cross_anchors.values() if anchor}
        ),
    }
