#!/usr/bin/env python3
"""Plan a fresh book's chapters from its source inventory.

A newly scaffolded book starts with one placeholder chapter; this step proposes the
chapter plan (titles, blurbs, package ownership) from the digest, using the book's
LLM prompt when available and a deterministic package grouping otherwise, then writes
the `[chapters]` tables in `book.toml`.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import source_model
from lib import _config, _errors, _fsutil

CHAPTER_SECTION_RE = re.compile(r"^\[(?!chapters).*", re.MULTILINE)
BRIEF_UNITS = 3
BRIEF_PATHS = 4
BRIEF_DEPENDENCIES = 4
SPLIT_PATHS = 6
KIND_LABELS = {"type": "类型", "function": "函数", "const": "常量", "unknown": "单元"}
ROLE_THEMES = {
    "entry": "入口编排与请求路由",
    "core": "核心实现与调用枢纽",
    "foundation": "基础支撑与共享能力",
    "module": "组件实现与模块协作",
}
KIND_THEMES = {
    "types": "类型群",
    "functions": "函数群",
    "mixed": "类型与函数协作",
    "unknown": "实现单元",
}
# Scale-aware chapter budgets: target chapter counts grow with package/substantive-unit
# counts instead of a fixed 12-chapter cap. Small repositories keep the floor; large
# trees get bounded room so a chapter no longer crams dozens of packages.
PACKAGE_CHAPTER_FLOOR = 4
PACKAGE_CHAPTER_CAP = 64
PACKAGE_PACKAGES_PER_CHAPTER = 6
PACKAGE_UNITS_PER_CHAPTER = 24
UNIT_CHAPTER_FLOOR = 4
UNIT_CHAPTER_CAP = 8
UNIT_UNITS_PER_CHAPTER = 8
MIN_CHAPTER_LINES = 40


def _inventory_path() -> str:
    return _config.state_path("source-inventory.json")


def _clip(value: object, limit: int = 120) -> str:
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[: max(0, limit - 1)] + "…"


def _is_test_rel(rel: object) -> bool:
    path = str(rel or "").replace("\\", "/")
    return bool(path) and source_model.is_test_unit({"file": os.path.basename(path), "rel": path})


def _anchor(rel: object, line: object) -> str:
    path = str(rel or "").replace("\\", "/")
    try:
        lineno = int(line or 0)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        lineno = 0
    if not path:
        return ""
    return f"{path}:{lineno}" if lineno > 0 else path


def _named_classes(info: dict, limit: int = 4) -> list[str]:
    rows = info.get("classes") or info.get("key_classes") or []
    return [str(c.get("name") or "") for c in rows[:limit]]


def _production_paths(info: dict, limit: int = BRIEF_PATHS) -> list[dict]:
    rows: list[dict] = []
    seen: set[tuple] = set()
    for raw in info.get("paths") or []:
        if not isinstance(raw, dict) or str(raw.get("broken_at") or "").strip():
            continue
        if _is_test_rel(raw.get("entry_rel")) or _is_test_rel(raw.get("sink_rel")):
            continue
        entry = str(raw.get("entry") or "").strip()
        sink = str(raw.get("sink") or "").strip()
        if not entry or not sink:
            continue
        try:
            hops = max(0, int(raw.get("hops") or 0))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            hops = 0
        row = {
            "entry": entry,
            "sink": sink,
            "hops": hops,
            "entry_anchor": _anchor(raw.get("entry_rel"), raw.get("entry_line")),
            "sink_anchor": _anchor(raw.get("sink_rel"), raw.get("sink_line")),
        }
        key = (entry, sink, hops, row["entry_anchor"], row["sink_anchor"])
        if key in seen:
            continue
        seen.add(key)
        rows.append(row)
    rows.sort(
        key=lambda r: (-r["hops"], r["entry"], r["sink"], r["entry_anchor"], r["sink_anchor"])
    )
    return rows[: max(0, int(limit))]


def _dependency_brief(package: str, info: dict, model: source_model.SourceModel) -> list[dict]:
    deps = info.get("depends_on")
    if not isinstance(deps, dict):
        return []
    rows: list[dict] = []
    for dep, count in sorted(deps.items(), key=lambda item: (-int(item[1] or 0), str(item[0])))[
        :BRIEF_DEPENDENCIES
    ]:
        target = str(dep)
        matched = target if target in model.packages else ""
        if not matched:
            matched = next(
                (
                    other
                    for other in sorted(model.packages)
                    if other.endswith("/" + target) or other.endswith("." + target)
                ),
                "",
            )
        role = model.package_node(matched).get("role") if matched else ""
        rows.append(
            {
                "target": target,
                "weight": int(count or 0),
                "internal": bool(matched),
                "role": role or "external",
                "role_label": source_model.role_label(role) if matched else "外部依赖",
            }
        )
    return rows


def _fact_brief(rows: list | None, label_key: str, limit: int = 2) -> dict:
    entries = [row for row in (rows or []) if isinstance(row, dict)]
    examples = []
    for row in entries[:limit]:
        examples.append(
            {
                "label": str(row.get(label_key) or row.get("type") or "unknown"),
                "anchor": _anchor(row.get("rel"), row.get("line")),
                "text": _clip(row.get("text") or row.get("reason") or "", 60),
            }
        )
    return {"count": len(entries), "examples": examples}


def _unit_brief(unit: dict, package: str = "") -> dict:
    evidence = source_model.evidence_for_unit(unit, package=package)
    return {
        "name": evidence["name"],
        "kind": evidence["kind"],
        "kind_label": KIND_LABELS.get(evidence["kind"], "单元"),
        "lines": evidence["lines"],
        "public_api": evidence["public_api"],
        "api": evidence["api"][:4],
        "summary": _clip(evidence["summary"], 80),
        "anchor": evidence["anchor"],
        "call_degree": int(unit.get("call_degree") or 0),
    }


def _package_brief(node: dict, info: dict, model: source_model.SourceModel) -> dict:
    name = str(node["name"])
    units = source_model.substantive_units(info)[:BRIEF_UNITS]
    role = str(node.get("role") or "module")
    return {
        "package": name,
        "role": role,
        "role_label": source_model.role_label(role),
        "files": node.get("files", 0),
        "lines": node.get("lines", 0),
        "classes": _named_classes(info),
        "summary": _clip(info.get("summary"), 120),
        "public_api": int(node.get("public_api") or 0),
        "unit_count": int(node.get("unit_count") or 0),
        "units": [_unit_brief(unit, name) for unit in units],
        "paths": _production_paths(info, limit=BRIEF_PATHS),
        "depends_on": _dependency_brief(name, info, model),
        "invariants": _fact_brief(info.get("invariants"), "kind"),
        "failures": _fact_brief(info.get("failures"), "mode"),
    }


def _brief(packages: dict) -> list[dict]:
    model = source_model.SourceModel(packages)
    return [
        _package_brief(node, packages.get(node["name"]) or {}, model)
        for node in model.chapter_candidates()
    ]


def _slug(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "-", value.strip().lower()).strip("-") or "chapter"


def _union_groups(names: list[str], edges: list[tuple[str, str]]) -> list[list[str]]:
    """Connected components over the names, preserving the input order inside each."""
    parent = {name: name for name in names}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        if a in parent and b in parent:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
    buckets: dict[str, list[str]] = {}
    for name in names:
        buckets.setdefault(find(name), []).append(name)
    return list(buckets.values())


def _pack_groups(
    groups: list[list[str]],
    weights: dict[str, int],
    limit: int,
    order: dict[str, float] | None = None,
) -> list[list[str]]:
    """Keep related groups together while balancing chapter sizes into `limit` buckets."""
    order = order or {}
    ordered = sorted(
        groups,
        key=lambda g: (
            -max((order.get(n, 0.0) for n in g), default=0.0),
            -sum(weights.get(n, 0) for n in g),
            g,
        ),
    )
    count = max(1, min(limit, len(ordered)))
    buckets: list[list[str]] = [[] for _ in range(count)]
    totals = [0] * count
    for group in ordered:
        target = min(range(count), key=lambda i: (totals[i], len(buckets[i])))
        buckets[target].extend(group)
        totals[target] += sum(weights.get(n, 0) for n in group)
    buckets = [bucket for bucket in buckets if bucket]
    buckets.sort(
        key=lambda b: (
            -max((order.get(n, 0.0) for n in b), default=0.0),
            -sum(weights.get(n, 0) for n in b),
            b[0],
        )
    )
    return buckets


def _merge_tiny_buckets(buckets: list[list[str]], weights: dict[str, int]) -> list[list[str]]:
    """Fold a bucket below 5% of the package's unit lines into its lightest neighbour.

    A separate-file constant would otherwise get its own chapter whenever packing
    finds enough clusters to fill every slot.
    """
    total = sum(weights.values())
    if not total:
        return buckets
    floor = total * 0.05
    merged = [list(bucket) for bucket in buckets]
    while len(merged) > 1:
        sizes = [sum(weights.get(name, 0) for name in bucket) for bucket in merged]
        tiny = [index for index, size in enumerate(sizes) if size < floor]
        if not tiny:
            break
        small = min(tiny, key=lambda index: (sizes[index], index))
        target = min(
            (index for index in range(len(merged)) if index != small),
            key=lambda index: (sizes[index], index),
        )
        merged[target].extend(merged[small])
        del merged[small]
    return merged


def _merge_nonsubstantive_buckets(
    buckets: list[list[str]], by_name: dict[str, dict], weights: dict[str, int]
) -> list[list[str]]:
    """Fold a constant-only bucket into a neighbour so data never titles a chapter."""
    merged = [list(bucket) for bucket in buckets]

    def substantive(bucket: list[str]) -> bool:
        return any(
            not name.startswith("file:")
            and name in by_name
            and source_model.is_substantive_unit(by_name[name])
            for name in bucket
        )

    while len(merged) > 1:
        index = next((i for i, bucket in enumerate(merged) if not substantive(bucket)), None)
        if index is None:
            break
        sizes = [sum(weights.get(name, 0) for name in bucket) for bucket in merged]
        target = min(
            (i for i in range(len(merged)) if i != index),
            key=lambda i: (sizes[i], i),
        )
        merged[target].extend(merged[index])
        del merged[index]
    return merged


def _split_classes(info: dict) -> list[dict]:
    """Named non-test units of a package, most important first."""
    return source_model.ranked_units(info)


def _substantive_count(info: dict) -> int:
    """Units that can lead a chapter: substantive types/functions, else ranked units."""
    ranked = source_model.ranked_units(info)
    substantive = [unit for unit in ranked if source_model.is_substantive_unit(unit)]
    return len(substantive or ranked)


def _line_budget(lines: int, target: int) -> int:
    """Never plan more chapters than the code can fill at `MIN_CHAPTER_LINES` each."""
    if lines <= 0:
        return target
    return max(1, min(target, math.ceil(lines / MIN_CHAPTER_LINES)))


_production_packages = source_model.production_packages
_empty_host = source_model.empty_package_host
_fold_empty_packages = source_model.fold_empty_packages


def package_chapter_budget(packages: dict) -> int:
    """Target chapter count for a multi-package plan, scaled by packages and units.

    Formula: `max(4, min(64, ceil(packages / 6), ceil(substantive_units / 24)))`,
    bounded by total lines so tiny packages do not create empty chapters. Both axes
    matter: hundreds of small packages still get one chapter per few packages, while a
    dense many-unit tree gets enough chapters for every unit cluster to be readable.
    """
    kept = _production_packages(packages)
    units = sum(_substantive_count(info) for info in kept.values())
    target = max(
        PACKAGE_CHAPTER_FLOOR,
        math.ceil(len(kept) / PACKAGE_PACKAGES_PER_CHAPTER),
        math.ceil(units / PACKAGE_UNITS_PER_CHAPTER),
    )
    target = min(PACKAGE_CHAPTER_CAP, target)
    lines = sum(int(info.get("lines") or 0) for info in kept.values())
    return _line_budget(lines, target)


def unit_chapter_budget(info: dict) -> int:
    """Target chapter count for a split package, scaled by its substantive units.

    Formula: `max(4, min(8, ceil(substantive_units / 8)))`, bounded by total lines.
    """
    units = _substantive_count(info)
    target = max(
        UNIT_CHAPTER_FLOOR, min(UNIT_CHAPTER_CAP, math.ceil(units / UNIT_UNITS_PER_CHAPTER))
    )
    lines = int(info.get("lines") or 0)
    if lines <= 0:
        lines = sum(int(unit.get("lines") or 0) for unit in source_model.ranked_units(info))
    return _line_budget(lines, target)


def _unit_clusters(
    classes: list[dict], info: dict, limit: int
) -> tuple[list[list[str]], dict[str, dict]]:
    """Cluster units by call paths and shared files, splitting oversized components by file."""
    edges: list[tuple[str, str]] = list(source_model.path_unit_edges(info, classes))
    by_name = {c["name"]: c for c in classes}
    file_edges: list[tuple[str, str]] = []
    for c in classes:
        file_key = "file:" + str(c.get("file") or c.get("rel") or c["name"])
        if file_key not in by_name:
            by_name[file_key] = c
        edges.append((c["name"], file_key))
        file_edges.append((c["name"], file_key))
    groups = _union_groups([*by_name], edges)
    clustered: list[list[str]] = []
    for group in groups:
        members = set(group)
        units = [name for name in group if not name.startswith("file:")]
        if len(units) <= limit:
            clustered.append(group)
            continue
        local_edges = [(a, b) for a, b in file_edges if a in members and b in members]
        clustered.extend(_union_groups(group, local_edges))
    return clustered, by_name


def _top_substantive(chunk: list[dict], limit: int = 2) -> list[dict]:
    """The leading substantive units of a chapter chunk, constants excluded."""
    return ([c for c in chunk if source_model.is_substantive_unit(c)] or chunk)[: max(1, limit)]


def _role_theme(role: str) -> str:
    """Architecture theme phrase for a package role."""
    return ROLE_THEMES.get(str(role or "module"), ROLE_THEMES["module"])


def _kind_theme(units: list[dict]) -> str:
    """Theme phrase from the kind mix of a chapter's leading units."""
    kinds = {source_model.unit_kind(unit) for unit in units if isinstance(unit, dict)}
    has_type = "type" in kinds
    has_function = "function" in kinds
    if has_type and has_function:
        return KIND_THEMES["mixed"]
    if has_function:
        return KIND_THEMES["functions"]
    if has_type:
        return KIND_THEMES["types"]
    return KIND_THEMES["unknown"]


def _call_hub(units: list[dict]) -> tuple[str, int]:
    """(name, call_degree) of the unit with the highest call-graph centrality."""
    rows = [unit for unit in units if int(unit.get("call_degree") or 0) > 0]
    if not rows:
        return "", 0
    hub = sorted(
        rows,
        key=lambda unit: (
            -int(unit.get("call_degree") or 0),
            -int(unit.get("lines") or 0),
            str(unit.get("name") or ""),
        ),
    )[0]
    return str(hub.get("name") or ""), int(hub.get("call_degree") or 0)


def _unit_title(package: str, chunk: list[dict], role: str) -> str:
    """Architecture-themed title from role, kind mix and leading/call-hub units."""
    top = _top_substantive(chunk)
    names = [str(c.get("name") or "") for c in top if c.get("name")]
    theme = _role_theme(role)
    kind_theme = _kind_theme(top)
    if not names:
        return f"{package}｜{theme}：{kind_theme}"[:80]
    total = sum(int(unit.get("lines") or 0) for unit in chunk) or 1
    share = int(top[0].get("lines") or 0) / total
    hub, _degree = _call_hub(chunk)
    if hub and hub not in names[:2]:
        return f"{package}｜{theme}：{names[0]} 与 {hub} 枢纽的{kind_theme}"[:80]
    if len(names) == 1:
        return f"{package}｜{theme}：{names[0]} 主导的{kind_theme}"[:80]
    if share >= 0.5:
        return f"{package}｜{theme}：{names[0]} 主导的{kind_theme}（{names[1]} 协同）"[:80]
    if hub and hub != names[0]:
        return f"{package}｜{theme}：以 {hub} 为调用枢纽的{kind_theme}"[:80]
    return f"{package}｜{theme}：{names[0]} 牵头、{names[1]} 协作的{kind_theme}"[:80]


def _unit_blurb(
    package: str, chunk: list[dict], role: str, *, unit_count: int, total_lines: int
) -> str:
    """Explanatory blurb naming the leading units, their sizes, APIs and summaries."""
    top = _top_substantive(chunk)
    parts = [
        f"{package} 的{_role_theme(role)}（{source_model.role_label(role)}，"
        f"{unit_count} 个单元、{total_lines:,} 行）"
    ]
    hub, degree = _call_hub(top)
    if hub and degree:
        parts.append(f"调用枢纽 `{hub}`（关联 {degree} 条）")
    for unit in top:
        name = str(unit.get("name") or "")
        if not name:
            continue
        kind = KIND_LABELS.get(str(unit.get("kind") or "unknown"), "单元")
        api = source_model.public_api_count(unit)
        desc = f"`{name}`（{kind}，{int(unit.get('lines') or 0):,} 行"
        if api:
            desc += f"，{api} 个公开入口"
        desc += "）"
        summary = _clip(unit.get("summary"), 48)
        if summary:
            desc += f"职责：{summary}"
        parts.append(desc)
    return "；".join(parts)[:160]


def _unit_chapter_entries(
    package: str,
    by_name: dict[str, dict],
    buckets: list[list[str]],
    node: dict | None = None,
) -> list[dict]:
    """Turn packed unit buckets into chapter dicts with `package@unit` selectors."""
    role = (node or {}).get("role") or source_model.package_role(0, 0)
    plan: list[dict] = []
    for bucket in buckets:
        chunk = [
            by_name[name] for name in bucket if name in by_name and not name.startswith("file:")
        ]
        if not chunk:
            continue
        chunk.sort(
            key=lambda c: (
                -float(c.get("importance") or 0),
                -int(c.get("lines") or 0),
                str(c.get("name") or ""),
            )
        )
        lead = next(
            (c for c in chunk if source_model.is_substantive_unit(c)),
            chunk[0],
        )
        selectors = [f"{package}@{c['name']}" for c in chunk]
        first = str(lead["name"])
        total_lines = sum(int(c.get("lines") or 0) for c in chunk)
        plan.append(
            {
                "slug": f"{len(plan) + 1}-{_slug(package.replace('/', '-'))}-{_slug(first)}",
                "title": _unit_title(package, chunk, role),
                "blurb": _unit_blurb(
                    package,
                    chunk,
                    role,
                    unit_count=len(chunk),
                    total_lines=total_lines,
                ),
                "packages": selectors,
                "role": role,
            }
        )
    return _ensure_unique_slugs(_ensure_unique_titles(plan))


def _unit_chapters(package: str, info: dict, node: dict | None = None) -> list[dict] | None:
    """Split a package into chapters by code-related units (`package@unit` selectors).

    Units are clustered by the package's call paths and by the files they share, then
    the clusters are packed into at most four balanced chapters. Constants or tiny
    units therefore travel with the file/type they belong to instead of getting their
    own chapter just because they sort high.
    """
    classes = _split_classes(info)
    if len(classes) < 2:
        return None
    limit = max(1, min(unit_chapter_budget(info), len(classes)))
    clustered, by_name = _unit_clusters(classes, info, limit)
    weights = {c["name"]: int(c.get("lines") or 0) for c in classes}
    order = {c["name"]: float(c.get("importance") or 0) for c in classes}
    buckets = _pack_groups(clustered, weights, limit, order)
    buckets = _merge_tiny_buckets(buckets, weights)
    buckets = _merge_nonsubstantive_buckets(buckets, by_name, weights)
    return _unit_chapter_entries(package, by_name, buckets, node) or None


def _split_candidates(kept: dict) -> list[str]:
    """Packages worth splitting into unit chapters: a lone package, or a dominant one."""
    if len(kept) == 1:
        name, info = next(iter(kept.items()))
        return [name] if len(_split_classes(info)) >= 2 else []
    total = sum(int(i.get("lines") or 0) for i in kept.values()) or 1
    ranked = source_model.chapter_candidates(kept)
    top = ranked[0]
    top_info = kept[top["name"]]
    top_share = int(top_info.get("lines") or 0) / total
    if top_share >= 0.5 and len(_split_classes(top_info)) >= 4:
        return [top["name"]]
    return []


def _scope(kept: dict) -> set[str]:
    """What a plan must cover: unit selectors for splittable packages, else packages."""
    allowed: set[str] = set(kept)
    for package in _split_candidates(kept):
        allowed.discard(package)
        allowed.update(f"{package}@{c['name']}" for c in _split_classes(kept[package]))
    return allowed


def _split_oversized_groups(groups: list[list[str]], limit: int) -> list[list[str]]:
    """Break a component with more packages than the packing limit into singletons.

    A star dependency graph (every package depends on one core package) connects
    everything into one component; packing that single group can only yield one
    chapter no matter how many packages it holds. Components that fit within the
    limit stay clustered and atomic.
    """
    split: list[list[str]] = []
    for group in groups:
        if len(group) > limit:
            split.extend([name] for name in group)
        else:
            split.append(group)
    return split


def _package_groups(kept: dict, limit: int | None = None) -> list[list[str]]:
    """Cluster packages by declared dependencies, keeping related packages together."""
    if limit is None:
        limit = package_chapter_budget(kept)
    candidates = source_model.chapter_candidates(kept)
    names = [node["name"] for node in candidates]
    order = {node["name"]: float(node["importance"]) for node in candidates}
    edges: list[tuple[str, str]] = []
    for name, info in kept.items():
        for dep in info.get("depends_on") or {}:
            dep_name = str(dep)
            if dep_name in kept:
                edges.append((name, dep_name))
            else:
                for other in kept:
                    if other.endswith("/" + dep_name) or other.endswith("." + dep_name):
                        edges.append((name, other))
    groups = _union_groups(names, edges)
    weights = {name: int(info.get("lines") or 0) for name, info in kept.items()}
    groups = _split_oversized_groups(groups, limit)
    return _pack_groups(groups, weights, limit, order)


def _group_units(names: list[str], packages: dict, limit: int = 2) -> list[tuple[str, dict]]:
    """Top substantive units across a chapter's packages, most important first."""
    rows: list[tuple[str, dict]] = []
    for name in names:
        info = packages.get(name) or {}
        for unit in source_model.substantive_units(info):
            rows.append((name, unit))
    rows.sort(
        key=lambda item: (
            -float(item[1].get("importance") or 0.0),
            -int(item[1].get("lines") or 0),
            str(item[0]),
            str(item[1].get("name") or ""),
        )
    )
    return rows[: max(0, limit)]


def _primary_units(
    first: str, names: list[str], packages: dict, limit: int = 2
) -> list[tuple[str, dict]]:
    """Lead units from the chapter's dominant package, so its title matches its name."""
    info = packages.get(first) or {}
    rows = [(first, unit) for unit in source_model.substantive_units(info)]
    if rows:
        return rows[: max(0, limit)]
    return _group_units(names, packages, limit)


def _package_title(
    first: str, names: list[str], role: str, units: list[tuple[str, dict]] | None = None
) -> str:
    """Architecture-themed title for a package chapter."""
    theme = _role_theme(role)
    selected = [unit for _package, unit in (units or []) if unit.get("name")][:2]
    top = [str(unit.get("name") or "") for unit in selected]
    kind_theme = _kind_theme(selected)
    hub, _degree = _call_hub(selected)
    scope = first if len(names) == 1 else f"{first} 及相关包"
    if hub and len(top) > 1 and hub != top[0]:
        return f"{scope}：{theme}（以 {hub} 为调用枢纽的{kind_theme}）"[:80]
    if top:
        return f"{scope}：{theme}（{top[0]} 主导的{kind_theme}）"[:80]
    return f"{scope}：{theme}"[:80]


def _package_blurb(
    first: str,
    names: list[str],
    info: dict,
    node: dict,
    role: str,
    units: list[tuple[str, dict]] | None = None,
) -> str:
    rows = (
        units
        if units is not None
        else [(first, unit) for unit in source_model.substantive_units(info)[:2]]
    )
    lines = int(node.get("lines") or info.get("lines") or 0)
    parts = [
        f"{first}（{source_model.role_label(role)}，{int(node.get('files') or info.get('files') or 0)} 个文件、"
        f"{lines:,} 行）"
    ]
    for _package, unit in rows:
        summary = _clip(unit.get("summary"), 48)
        name = str(unit.get("name") or "")
        if name:
            parts.append(f"`{name}`（{summary}）" if summary else f"`{name}`")
    if len(rows) < 2:
        summary = _clip(info.get("summary"), 80)
        if summary:
            parts.append(summary)
    if len(names) > 1:
        others = "、".join(f"`{name}`" for name in names[1:4])
        parts.append(f"共 {len(names)} 个包：{others}")
    return "；".join(parts)[:160]


def _package_entry(index: int, names: list[str], kept: dict, model) -> dict:
    ordered = sorted(
        names,
        key=lambda name: (
            -float((model.package_node(name) or {}).get("importance") or 0.0),
            -int((kept.get(name) or {}).get("lines") or 0),
            str(name),
        ),
    )
    first = ordered[0]
    node = model.package_node(first)
    role = str(node.get("role") or "module")
    units = _primary_units(first, ordered, kept)
    names = ordered
    return {
        "slug": f"{index}-{_slug(first.replace('/', '-'))}",
        "title": _package_title(first, names, role, units),
        "blurb": _package_blurb(first, names, kept[first], node, role, units),
        "packages": names,
        "role": role,
    }


def _ensure_unique_titles(plan: list[dict]) -> list[dict]:
    """Keep deterministic titles distinct when truncation makes two collide."""
    seen: set[str] = set()
    for index, item in enumerate(plan, start=1):
        title = str(item.get("title") or "")
        if title in seen:
            extra = item["packages"][1] if len(item["packages"]) > 1 else item["packages"][0]
            title = f"{title}（{extra}）"[:80]
            while title in seen:
                title = f"{title}（{index}）"[:80]
            item["title"] = title
        seen.add(title)
    return plan


def _ensure_unique_slugs(plan: list[dict]) -> list[dict]:
    """Keep deterministic slugs unique when two selections normalise to the same stem."""
    seen: set[str] = set()
    for index, item in enumerate(plan, start=1):
        slug = _slug(str(item.get("slug") or f"{index}-chapter"))
        base = slug
        suffix = 2
        while slug in seen:
            slug = f"{base}-{suffix}"
            suffix += 1
        item["slug"] = slug
        seen.add(slug)
    return plan


def _deterministic_plan(packages: dict) -> list[dict]:
    model = source_model.SourceModel(packages)
    kept = _production_packages(packages)
    split_names = _split_candidates(kept)
    if split_names:
        plan: list[dict] = []
        for package in split_names:
            split = _unit_chapters(package, kept[package], model.package_node(package)) or []
            plan.extend(split)
        others = {name: info for name, info in kept.items() if name not in split_names}
        if others:
            groups = _package_groups(others) if len(others) > 1 else [[next(iter(others))]]
            for names in groups:
                plan.append(_package_entry(len(plan) + 1, names, others, model))
        if plan:
            return _fold_empty_packages(_ensure_unique_slugs(_ensure_unique_titles(plan)), kept)
    groups = _package_groups(kept) if len(kept) > 1 else [[next(iter(kept))]]
    return _fold_empty_packages(
        _ensure_unique_slugs(
            _ensure_unique_titles(
                [
                    _package_entry(index, names, kept, model)
                    for index, names in enumerate(groups, start=1)
                ]
            )
        ),
        kept,
    )


def rendered_name(package: str) -> str:
    return package.replace("/", " / ")


def _validate_plan(raw: object, allowed: set[str]) -> list[dict] | None:
    if not isinstance(raw, list) or not raw:
        return None
    seen: set[str] = set()
    used_slugs: set[str] = set()
    out: list[dict] = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            return None
        packages: list[str] = []
        for p in item.get("packages") or []:
            if p in allowed and p not in seen and p not in packages:
                packages.append(p)
        if not packages:
            continue
        seen.update(packages)
        slug = _slug(str(item.get("slug") or f"{index}-{packages[0].replace('/', '-')}"))
        while slug in used_slugs:
            slug = f"{index}-{slug}"
        used_slugs.add(slug)
        title = str(item.get("title") or packages[0]).strip()[:80]
        blurb = str(item.get("blurb") or title).strip()[:160]
        out.append({"slug": slug, "title": title, "blurb": blurb, "packages": packages})
    if not out or seen != allowed:
        return None
    return out


def _split_evidence(package: str, info: dict, node: dict, model: source_model.SourceModel) -> dict:
    """Package context plus enriched unit rows for a single-package split plan."""
    context = _package_brief(node, info, model)
    units = []
    for unit in _split_classes(info):
        row = _unit_brief(unit, package)
        units.append({"selector": f"{package}@{unit['name']}", **row})
    return {"mode": "split", "package": package, "context": context, "units": units}


def _plan_evidence(kept: dict, model: source_model.SourceModel) -> dict:
    """Bounded evidence passed to the chapter-plan prompt for either plan mode."""
    split_names = set(_split_candidates(kept))
    if not split_names:
        return {"mode": "packages", "packages": _brief(kept)}
    split = next(iter(split_names))
    info = kept.get(split) or {}
    node = model.package_node(split)
    evidence = _split_evidence(split, info, node, model)
    others = []
    for other in model.chapter_candidates():
        name = other["name"]
        if name == split:
            continue
        row = _package_brief(other, kept.get(name) or {}, model)
        row["selector"] = name
        others.append(row)
    if others:
        evidence["other_packages"] = others
    return evidence


def _llm_plan(packages: dict) -> list[dict] | None:
    kept = _production_packages(packages)
    model = source_model.SourceModel(kept)
    prompt_payload = json.dumps(_plan_evidence(kept, model), ensure_ascii=False, indent=1)
    try:
        from lib import _llm, _llm_prompts

        prompt = _llm_prompts.render("plan", {"packages": prompt_payload})
        text = _llm.complete(prompt, scenario="chapter-draft")
    except Exception as exc:
        print(
            f"  [warn] LLM chapter plan unavailable ({exc}); using deterministic grouping",
            file=sys.stderr,
        )
        return None
    match = re.search(r"\[.*\]", text or "", re.DOTALL)
    if not match:
        print(
            "  [warn] LLM chapter plan rejected (reply contained no JSON array); "
            "using deterministic grouping",
            file=sys.stderr,
        )
        return None
    try:
        raw = json.loads(match.group(0))
    except ValueError as exc:
        print(
            f"  [warn] LLM chapter plan rejected (invalid JSON: {exc}); "
            "using deterministic grouping",
            file=sys.stderr,
        )
        return None
    plan = _validate_plan(raw, _scope(kept))
    if plan is None:
        print(
            "  [warn] LLM chapter plan rejected (missing or invalid packages); "
            "using deterministic grouping",
            file=sys.stderr,
        )
    return plan


def _chapters_block(plan: list[dict]) -> str:
    lines = ["[chapters]", "ladder = []", ""]
    files = [f"ch-{item['slug']}.md" for item in plan]
    lines.append("files = " + json.dumps(["cover.md", *files], ensure_ascii=False))
    lines += ['front_glob = "front/*.md"', 'back_glob = "back/*.md"', ""]
    lines += ["[chapters.titles]"]
    for item, name in zip(plan, files, strict=True):
        lines.append(f"{json.dumps(name)} = {json.dumps([item['title']], ensure_ascii=False)}")
    lines += ["", "[chapters.numbering]"]
    for number, name in enumerate(files, start=1):
        lines.append(f"{json.dumps(name)} = [{number}]")
    lines += ["", "[chapters.coverage]"]
    for number, name in enumerate(files, start=1):
        lines.append(f"{json.dumps(name)} = [{number}]")
    lines += ["", "[chapters.packages]"]
    for item, name in zip(plan, files, strict=True):
        lines.append(f"{json.dumps(name)} = {json.dumps(item['packages'], ensure_ascii=False)}")
    lines += ["", "[chapters.blurbs]"]
    for number, item in enumerate(plan, start=1):
        lines.append(f'"{number}" = {json.dumps(item["blurb"], ensure_ascii=False)}')
    return "\n".join(lines) + "\n"


def write_plan(plan: list[dict], book_toml: str) -> list[str]:
    """Replace the `[chapters...]` block in book.toml; returns the new chapter files."""
    text = _fsutil.read_text(book_toml)
    start = text.find("[chapters]")
    if start < 0:
        raise ValueError(f"{book_toml} has no [chapters] block")
    match = CHAPTER_SECTION_RE.search(text, start + 1)
    end = match.start() if match else len(text)
    old_block = text[start:end]
    ladder = re.search(r"^ladder\s*=.*$", old_block, re.MULTILINE)
    block = _chapters_block(plan)
    if ladder:
        lines = block.splitlines()
        lines[1] = ladder.group(0)
        block = "\n".join(lines) + "\n"
    _fsutil.write_text(book_toml, text[:start] + block + text[end:])
    return [f"ch-{item['slug']}.md" for item in plan]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--llm", action="store_true", help="ask the configured LLM for the plan")
    parser.add_argument("--dry-run", action="store_true", help="print the plan without writing")
    args = parser.parse_args(argv)
    path = _inventory_path()
    if not os.path.isfile(path):
        print(f"error: run digest.py first ({path} missing)", file=sys.stderr)
        return 2
    try:
        inventory = json.loads(_fsutil.read_text(path))
    except json.JSONDecodeError as exc:
        print(f"error: invalid inventory {path}: {exc}", file=sys.stderr)
        return 2
    packages = inventory.get("packages") or {}
    if not packages:
        print("章节规划：源码清单里没有包，跳过")
        return 0
    llm_plan = _llm_plan(packages) if args.llm else None
    plan = llm_plan or _deterministic_plan(packages)
    source = "LLM" if llm_plan else "确定性分组"
    if args.dry_run:
        print(f"章节规划预览（{source}，未写入）：{len(plan)} 章")
        for item in plan:
            print(f"  {item['title']}：{', '.join(item['packages'])}")
        return 0
    book_toml = _config.current().book_toml
    stamp = time.strftime("%Y-%m-%d_%H%M%S")
    backup = os.path.join(_config.current().tmp_dir(), "generated-backup", stamp, "book.toml")
    try:
        _fsutil.ensure_dir(backup)
        shutil.copy2(book_toml, backup)
        print(f"book.toml 已备份 → {os.path.relpath(backup, _config.TOOLCHAIN_ROOT)}")
    except (OSError, _errors.ToolError, RuntimeError) as exc:
        print(f"  [warn] book.toml 备份失败（{exc}），继续写入", file=sys.stderr)
    old_names = _config.current().chapter_names(include_cover=False)
    files = write_plan(plan, book_toml)
    for name in old_names:
        if name in files:
            continue
        old = _config.current().manuscript(name)
        if os.path.isfile(old) and "scaffold:placeholder" in _fsutil.read_text(old):
            try:
                os.remove(old)
            except OSError:
                pass
    print(f"章节规划（{source}）：{len(plan)} 章")
    for item in plan:
        print(f"  {item['title']}：{', '.join(item['packages'])}")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
