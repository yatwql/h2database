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
from collections.abc import Callable, Mapping

from ingest import design_fallbacks, mechanism_dossier, source_model
from ingest.design_fallbacks import (
    FLOWS_INTRO,
    TRADEOFFS_INTRO,
    _clip,
    _flow_bullets,
    _int,
    _prompt_facts,
    _risk_bullets,
    _tradeoff_bullets,
    flows_fallback,
    synthesis_fallback,
    tradeoffs_fallback,
)
from ingest.outline import core_mechanism_targets, core_mechanism_terms
from lib import _excerpt, _mdutil
from lib._lazy import config as _config


def _excerpt_limit() -> int:
    """How many source excerpts one narrative section may carry."""
    return max(0, int((_config.POLICY.get("generation") or {}).get("max_section_excerpts", 3) or 0))


def _narrative_label(key: str, default: str) -> str:
    """A narrative subheading/label from templates.toml, with the built-in wording as fallback."""
    try:
        value = _config.templates().get(key)
    except Exception:
        value = None
    return str(value or default)


def _subheading(cn: int, number: int, index: int, title_key: str, default: str) -> str:
    return f"### {cn}.{number}.{index} {_narrative_label(title_key, default)}"


def _excerpt_key(unit: Mapping) -> str:
    return str(
        unit.get("anchor")
        or unit.get("declaration_anchor")
        or unit.get("rel")
        or unit.get("name")
        or ""
    )


def _excerpt_lines(
    cn: int, number: int, index: int, units: list, *, intro: str = "", ctx: Mapping | None = None
) -> list[str]:
    """A numbered source-excerpt subsection: one fence per source span in a chapter.

    `ctx` carries the chapter's seen-excerpt set across design/flows/trade-offs and the
    deep-dive, so the same method is never fenced three times in one chapter.
    """
    out: list[str] = []
    seen = ctx.setdefault("_excerpt_seen", set()) if isinstance(ctx, dict) else None
    for unit in units:
        if len([row for row in out if row.startswith("```")]) // 2 >= _excerpt_limit():
            break
        block = excerpt_block(unit)
        if not block:
            continue
        bkey = block[1].strip() if len(block) > 1 else block[0].strip()
        if seen is not None and bkey in seen:
            continue
        if seen is not None and bkey:
            seen.add(bkey)
        if not out:
            out += [_subheading(cn, number, index, "narrative_excerpt_subhead", "源码摘录"), ""]
            if intro:
                out += [intro, ""]
        label = unit.get("anchor") or unit.get("name") or ""
        lead = str(
            _config.templates().get("narrative_excerpt_lead")
            or "以下摘录对应 `{label}`，用于核对实现与职责摘要是否一致："
        )
        out += [lead.format(label=label), "", *block, ""]
    return out


UNKNOWN_CELL = _mdutil.UNKNOWN_CELL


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


def _primary_line(unit: Mapping) -> int:
    """First public method/function definition line, else the unit's own declaration."""
    api_lines = unit.get("api_lines")
    lines = api_lines if isinstance(api_lines, Mapping) else {}
    for item in unit.get("api") or []:
        value = lines.get(str(item))
        try:
            lineno = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            lineno = 0
        if lineno > 0:
            return lineno
    for value in lines.values():
        try:
            lineno = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            lineno = 0
        if lineno > 0:
            return lineno
    try:
        return int(unit.get("line") or 0)
    except (TypeError, ValueError):
        return 0


def source_excerpt(unit: dict, limit: int = 60) -> str:
    """A complete method/declaration excerpt for a walkthrough draft.

    Prefers the whole method body whose definition line the inventory recorded (never a
    fixed-width slice that stops mid-statement) and falls back to the unit declaration;
    no excerpt is produced when the complete span cannot be established.
    """
    rel = str(unit.get("rel") or unit.get("file") or "")
    if not rel:
        return ""
    line = _primary_line(unit)
    if line <= 0:
        return ""
    # Never fall back to a fixed-width slice: an incomplete method body would let the
    # model describe braces or behaviour the excerpt does not actually contain.
    complete = _excerpt.complete_text(rel, line)
    return complete if isinstance(complete, str) else ""


def deterministic_unit_paragraph(unit: dict, *, package: str = "") -> str:
    """Evidence-only walkthrough paragraph for one unit; never invents mechanism."""
    evidence = source_model.evidence_for_unit(unit, package=package)
    name = evidence["name"]
    if not name:
        return ""
    kind_labels = {"type": "类型", "function": "函数", "const": "常量", "unknown": "单元"}
    kind = kind_labels.get(evidence["kind"], "单元")
    anchor = evidence.get("declaration_anchor") or evidence["anchor"]
    api = [str(item) for item in evidence.get("api") or []]
    method_bits = [f"`{item}`" for item in api[:3]]
    methods = "、".join(method_bits)
    summary = _clip(" ".join(str(evidence["summary"] or "").split()), 64)
    parts = [
        f"`{name}` 是{kind}，声明于 `{anchor}`，源码跨度 {evidence['lines']:,} 行，"
        f"公开入口 {evidence['public_api']} 个。"
    ]
    if methods:
        suffix = f" 等 {len(api)} 个" if len(api) > len(method_bits) else ""
        parts.append(f"源码记录的代表入口包括 {methods}{suffix}。")
    if summary:
        parts.append(f"源码注释写明的职责是：「{summary}」")
    else:
        parts.append(f"`{name}` 未附职责注释；以上声明位置、公开入口与调用关联均来自源码清单。")
    return "".join(parts)


def walkthrough_paragraphs(
    cn: int,
    pkgs_sorted: list,
    *,
    enabled: bool,
    prose_fn: Callable[..., str],
    excerpt_fn: Callable[[dict], str],
    limit: int,
) -> list[str]:
    """Per-class walkthrough paragraphs grounded in a complete source excerpt.

    When a unit has no usable complete excerpt, or the model reply violates the
    contract, the deterministic evidence paragraph stands in. That keeps the chapter
    head unit covered and stops an unsupported mechanism from replacing the facts.
    """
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
        fallback = deterministic_unit_paragraph(unit, package=pkg)
        excerpt = excerpt_fn(unit) or ""
        if not excerpt.strip():
            out.append(fallback)
            continue
        paragraph = prose_fn(
            "section",
            fallback,
            chapter=cn,
            cls=name,
            pkg=pkg,
            lines=f"{evidence['lines']:,}",
            methods=int(evidence["public_api"]),
            summary=evidence["summary"] or "无",
            symbols=evidence["symbol"],
            anchors=evidence["anchor"],
            excerpt=excerpt,
        )
        out.append(paragraph or fallback)
    return out


def deterministic_walkthroughs(cn: int, pkgs_sorted: list, *, limit: int = 6) -> list[str]:
    """Always-available evidence walkthroughs; the chapter head unit is never skipped."""
    rows: list[str] = []
    for pkg, unit in _ranked_walkthrough_units(pkgs_sorted):
        if len(rows) >= limit:
            break
        paragraph = deterministic_unit_paragraph(unit, package=pkg)
        if paragraph:
            rows.append(paragraph)
    return rows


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


def _role_rows(
    packages: Mapping, pkgs_sorted: list, global_packages: Mapping | None = None
) -> list[dict]:
    source_map = dict(global_packages) if isinstance(global_packages, Mapping) else dict(packages)
    profiles = source_model.dependency_profiles(source_map)
    rows = []
    for pkg, info in pkgs_sorted:
        profile = profiles.get(str(pkg)) or {}
        internal_rows = profile.get("internal_dependencies") or []
        external_rows = profile.get("external_dependencies") or []
        dep_names = [str(row["target"]) for row in internal_rows]
        rows.append(
            {
                "name": pkg,
                "role": str(
                    profile.get("role")
                    or source_model.package_role(len(dep_names), len(internal_rows))
                ),
                "role_label": source_model.role_label(profile.get("role") or "module"),
                "fan_in": _int(profile.get("fan_in")),
                "internal_dependencies": len(internal_rows),
                "external_dependencies": len(external_rows),
                "depends_on": dep_names,
                "external_depends_on": [str(row["target"]) for row in external_rows],
                "reverse_dependencies": list(profile.get("reverse_dependencies") or []),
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
            if selected_files is not None and not (
                _path_in_files(raw.get("entry_rel"), selected_files)
                or _path_in_files(raw.get("sink_rel"), selected_files)
            ):
                continue
            entry = str(raw.get("entry") or "").strip()
            sink = str(raw.get("sink") or "").strip()
            if not entry or not sink:
                continue
            entry_anchor = _anchor(raw.get("entry_rel"), raw.get("entry_line")) or "无源码坐标"
            sink_anchor = _anchor(raw.get("sink_rel"), raw.get("sink_line")) or "无源码坐标"
            steps = []
            for item in raw.get("steps") or []:
                if not isinstance(item, Mapping):
                    continue
                step_anchor = _anchor(item.get("rel"), item.get("line"))
                call = str(item.get("call") or "").strip()
                if call:
                    steps.append({"call": call, "anchor": step_anchor})
            hops = max(0, _int(raw.get("hops")))
            key = (
                pkg,
                entry,
                entry_anchor,
                sink,
                sink_anchor,
                hops,
                tuple((step["call"], step["anchor"]) for step in steps),
            )
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "package": pkg,
                    "entry": entry,
                    "entry_rel": raw.get("entry_rel"),
                    "entry_anchor": entry_anchor,
                    "sink": sink,
                    "sink_rel": raw.get("sink_rel"),
                    "sink_anchor": sink_anchor,
                    "hops": hops,
                    "steps": steps,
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


def _evidence_dependencies(
    clean: Mapping, limit: int = 12, global_packages: Mapping | None = None
) -> list[dict]:
    """Chapter-local dependency edges, split into project-internal vs external."""
    source_map = dict(global_packages) if isinstance(global_packages, Mapping) else dict(clean)
    profiles = source_model.dependency_profiles(source_map)
    names = {str(name) for name in clean}
    rows: list[dict] = []
    for source in sorted(names):
        profile = profiles.get(source) or {}
        for row in profile.get("internal_dependencies") or []:
            rows.append(
                {
                    "source": source,
                    "target": str(row["target"]),
                    "weight": _int(row.get("weight")),
                    "internal": True,
                    "target_role": str(row.get("role") or "module"),
                    "target_role_label": str(row.get("role_label") or "模块层"),
                }
            )
        for row in profile.get("external_dependencies") or []:
            rows.append(
                {
                    "source": source,
                    "target": str(row["target"]),
                    "weight": _int(row.get("weight")),
                    "internal": False,
                    "target_role": "external",
                    "target_role_label": "外部（标准库/第三方）",
                }
            )
    rows.sort(
        key=lambda row: (
            0 if row.get("internal") else 1,
            -row["weight"],
            row["source"],
            row["target"],
        )
    )
    return rows[: max(0, int(limit))]


def _method_excerpt(_call: str, anchor: str) -> str:
    """Complete source text for one path step/sink declaration, or empty."""
    rel, sep, line = str(anchor or "").rpartition(":")
    if not sep or not rel or not line.isdigit():
        return ""
    try:
        return _excerpt.complete_text(rel, int(line))
    except (OSError, ValueError):
        return ""


def evidence_context(
    packages: Mapping,
    pkgs_sorted: list,
    *,
    max_units: int = 6,
    max_paths: int = 8,
    max_mechanisms: int = 5,
    excerpt_fn: Callable[[dict], str] | None = None,
    selected_files: set[str] | None = None,
    global_packages: Mapping | None = None,
) -> dict:
    """Chapter evidence used by the synthesis prompt and the deterministic section."""
    clean = {str(name): info for name, info in (packages or {}).items() if isinstance(info, dict)}
    global_map = dict(global_packages) if isinstance(global_packages, Mapping) else None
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
    all_paths = _evidence_paths(pkgs_sorted, 10**6)
    owned_paths = all_paths
    if selected_files is not None:
        by_entry = [
            row for row in all_paths if _path_in_files(row.get("entry_rel"), selected_files)
        ]
        if by_entry:
            owned_paths = by_entry
    paths = owned_paths[: max(0, int(max_paths))]
    invariants = _evidence_facts(pkgs_sorted, "invariants")
    failures = _evidence_facts(pkgs_sorted, "failures")
    preferred = {
        str(api)
        for _pkg, info in pkgs_sorted
        for cls in (info.get("key_classes") or [])
        for api in (cls.get("api") or [])
        if str(api)
    }
    mechanisms = mechanism_dossier.build_mechanisms(
        owned_paths,
        invariants,
        failures,
        limit=max(0, int(max_mechanisms)),
        excerpt_fn=_method_excerpt,
        preferred=preferred,
    )
    core_mechanisms = core_mechanism_targets(pkgs_sorted, limit=10, excerpt_fn=_method_excerpt)
    all_dependencies = _evidence_dependencies(clean, limit=10**6, global_packages=global_map)
    dependencies = all_dependencies[: max(0, 12)]
    internal_count = sum(1 for row in all_dependencies if row.get("internal"))
    external_count = sum(1 for row in all_dependencies if not row.get("internal"))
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
    core_symbols, core_anchors = core_mechanism_terms(core_mechanisms)
    for value in core_symbols:
        if value not in symbols:
            symbols.append(value)
    for value in core_anchors:
        if value not in anchors:
            anchors.append(value)
    return {
        "packages": _role_rows(clean, pkgs_sorted, global_map),
        "units": units,
        "paths": paths,
        "path_count": len(all_paths),
        "mechanisms": mechanisms,
        "mechanism_count": len(mechanisms),
        "core_mechanisms": core_mechanisms,
        "dependencies": dependencies,
        "dependency_counts": {
            "internal": internal_count,
            "external": external_count,
            "total": len(all_dependencies),
        },
        "invariants": invariants,
        "failures": failures,
        "invariant_count": len(invariants),
        "failure_count": len(failures),
        "symbols": symbols,
        "anchors": anchors,
    }


core_mechanism_section = design_fallbacks.core_mechanism_section


def _mechanism_excerpt_lines(
    cn: int, number: int, index: int, evidence: Mapping, *, ctx: Mapping | None = None
) -> list[str]:
    """Unique method excerpts for the chapter's mechanism dossiers, one fence each."""
    if _excerpt_limit() <= 0:
        return []
    seen = ctx.setdefault("_excerpt_seen", set()) if isinstance(ctx, dict) else None
    out: list[str] = []
    for item in evidence.get("mechanisms") or []:
        for row in item.get("excerpts") or []:
            if len([line for line in out if line.startswith("```")]) // 2 >= _excerpt_limit():
                break
            anchor = str(row.get("anchor") or "")
            call = str(row.get("call") or "")
            rel, sep, line = anchor.rpartition(":")
            if not (sep and rel and line.isdigit()):
                continue
            block = _excerpt.complete_block(rel, int(line))
            if not block:
                continue
            lines_block = block.splitlines()
            bkey = lines_block[1].strip() if len(lines_block) > 1 else lines_block[0].strip()
            if seen is not None and bkey in seen:
                continue
            if seen is not None and bkey:
                seen.add(bkey)
            if not out:
                out += [_subheading(cn, number, index, "narrative_excerpt_subhead", "源码摘录"), ""]
            lead = str(
                _config.templates().get("narrative_excerpt_lead")
                or "以下摘录对应 `{label}`，用于核对实现与职责摘要是否一致："
            )
            label = f"{call}（{anchor}）" if call else anchor
            out += [lead.format(label=label), "", *block.splitlines(), ""]
    return out


def excerpt_block(unit: Mapping) -> list[str]:
    """A source-verified excerpt: complete method first, then the legacy span fallback."""
    rel = _norm_rel(unit.get("rel") or unit.get("file"))
    if not rel:
        return []
    line = _primary_line(unit)
    if line > 0:
        complete = _excerpt.complete_block(rel, line)
        if isinstance(complete, str) and complete:
            return complete.splitlines()
    api_lines = unit.get("api_lines") if isinstance(unit.get("api_lines"), Mapping) else {}
    lines = [_int(value) for value in api_lines.values()] if api_lines else []
    lines = [value for value in lines if value > 0]
    if not lines:
        lines = [line] if line > 0 else []
    if not lines:
        return []
    span = _excerpt.first_span(rel, min(lines))
    if span is None:
        return []
    block = _excerpt.block(rel, span[0], span[1])
    return block.splitlines() if block else []


def selected_unit_files(
    pkgs_sorted: list, selectors: list[str] | tuple[str, ...]
) -> set[str] | None:
    """Files of the chapter's selected units when any selector splits a package by unit."""
    if not any("@" in str(selector) for selector in selectors):
        return None
    files: set[str] = set()
    for _pkg, info in pkgs_sorted or []:
        for rel in info.get("selected_files") or []:
            path = _norm_rel(rel)
            if path:
                files.update((path, os.path.basename(path)))
        for key in ("key_classes", "unit_surface", "api_surface"):
            for unit in info.get(key) or []:
                if not isinstance(unit, Mapping):
                    continue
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
    global_packages: Mapping | None = None,
) -> dict:
    """Evidence context with the generation budgets for units and representative paths."""
    return evidence_context(
        packages,
        pkgs_sorted,
        max_units=_int(generation.get("max_walkthrough_units", 6)),
        max_paths=_int(generation.get("max_flow_paths", 8)),
        max_mechanisms=_int(generation.get("max_mechanism_dossiers", 5)),
        excerpt_fn=excerpt_fn,
        selected_files=selected_files,
        global_packages=global_packages,
    )


def _global_from_overview(ctx: Mapping) -> dict | None:
    overview = ctx.get("overview")
    if not isinstance(overview, Mapping):
        return None
    packages = overview.get("packages")
    if not isinstance(packages, Mapping):
        return None
    return {str(name): info for name, info in packages.items() if isinstance(info, dict)}


def _dependency_owner_chapter(chapter_file: str, packages: Mapping) -> int | None:
    """Earlier chapter that already lists the same packages' dependency rows."""
    if not chapter_file or not packages:
        return None
    numbering = _config.chapter_numbering()
    numbers = numbering.get(chapter_file) or []
    try:
        current = int(numbers[0])
    except (TypeError, ValueError, IndexError):
        return None
    owners: dict[str, int] = {}
    for file_name, selectors in (_config.chapter_packages() or {}).items():
        file_numbers = numbering.get(file_name) or []
        try:
            number = int(file_numbers[0])
        except (TypeError, ValueError, IndexError):
            continue
        for selector in selectors or []:
            base = str(selector).split("@", 1)[0]
            if base and (base not in owners or number < owners[base]):
                owners[base] = number
    earlier: list[int] = []
    for name in packages:
        owner = owners.get(str(name))
        if owner is None or owner >= current:
            return None
        earlier.append(owner)
    return min(earlier) if earlier else None


def dependency_owner(chapter_file: str, packages: Mapping) -> int | None:
    """Earlier chapter number that already printed these packages' dependency block."""
    return _dependency_owner_chapter(chapter_file, packages)


def shared_dependency_note(cn: int, ctx: Mapping) -> str:
    """One-line pointer to the chapter that owns the shared dependency table."""
    shared = ctx.get("_shared_deps")
    if shared is None:
        return ""
    return f"第{cn}章覆盖包的包级依赖与第{shared}章所列相同，详见第{shared}章。"


def chapter_evidence_for(
    ctx: Mapping, generation: Mapping, excerpt_fn: Callable[[dict], str] | None = None
) -> dict:
    """Evidence context for a concrete chapter, narrowed to its selected unit files."""
    chapter_file = str(ctx.get("chapter_file") or "")
    selectors = _config.chapter_packages().get(chapter_file) or [] if chapter_file else []
    packages = ctx.get("packages") or {}
    evidence = chapter_evidence(
        packages,
        ctx.get("pkgs_sorted") or [],
        generation,
        excerpt_fn,
        selected_files=selected_unit_files(ctx.get("pkgs_sorted") or [], selectors),
        global_packages=_global_from_overview(ctx),
    )
    shared_with = _dependency_owner_chapter(chapter_file, packages)
    if ctx.get("cn"):
        evidence["chapter"] = _int(ctx.get("cn"))
    if shared_with is not None and evidence.get("dependencies"):
        evidence["dependencies_shared_with"] = shared_with
    return evidence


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


def _flow_evidence_lines(cn: int, evidence: dict) -> list[str]:
    """The grounded evidence block under `关键流程与协作机制`."""
    lines: list[str] = ["**代表性调用路径**", ""]
    paths = evidence.get("paths") or []
    if paths:
        lines += [
            f"- `{row['entry']}`（`{row['entry_anchor']}`）→ `{row['sink']}`"
            f"（`{row['sink_anchor']}`），{row['hops']} 跳"
            for row in paths[:8]
        ]
    else:
        lines.append(f"第{cn}章源码清单未记录可解析的生产调用路径。")
    mechanisms = evidence.get("mechanisms") or []
    if mechanisms:
        lines += ["", f"**第{cn}章机制调用链**", ""]
        for item in mechanisms[:3]:
            entries = item.get("entries") or item.get("entry_names") or []
            entry_count = len([row for row in entries if row])
            sinks = mechanism_dossier.summarize_sinks(
                item.get("sinks") or [], max_owners=3, sample=1, with_anchor=True
            )
            tail = f"落点包括 {sinks}" if sinks else "落点见调用路径表"
            lines.append(
                f"- 机制 `{item['entry']}`（`{item['entry_anchor']}`）：{entry_count} 个同簇入口，{tail}。"
            )
    dependencies = evidence.get("dependencies") or []
    shared_with = evidence.get("dependencies_shared_with")
    if dependencies:
        counts = evidence.get("dependency_counts") or {}
        total = _int(counts.get("total", len(dependencies)))
        lines += ["", f"**依赖协作关系**（第{cn}章）", ""]
        if shared_with:
            lines.append(
                f"第{cn}章记录的包级依赖共 {total} 条，与第{shared_with}章所列相同，详情见第{shared_with}章。"
            )
        else:
            shown = dependencies[:8]
            lines += [
                f"第{cn}章记录的包级依赖共 {total} 条，以下为引用次数最高的 {len(shown)} 条：",
                "",
                *[
                    f"- `{row['source']}` → `{row['target']}`（{row['target_role_label']}，"
                    f"{row['weight']} 次，{'内部项目包' if row['internal'] else '外部/标准库'}）"
                    for row in shown
                ],
            ]
    else:
        supplied = "、".join(f"`{row['name']}`" for row in (evidence.get("packages") or [])[:3])
        lines += [
            "",
            f"**依赖协作关系**（第{cn}章）",
            "",
            f"第{cn}章在 {supplied or '所属包'} 范围内未记录包间依赖。",
        ]
    lines += ["", "**流程约束与失败点**", "", *_flow_bullets(evidence)]
    return lines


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
    out += [_subheading(cn, number, 1, "narrative_flow_subhead", "机制综述"), ""]
    out += ["<!-- longform:flows -->", drafted, "<!-- /longform:flows -->", ""]
    out += [_subheading(cn, number, 2, "narrative_flow_evidence_subhead", "调用链与依赖证据"), ""]
    out += mark("flows-evidence", _flow_evidence_lines(cn, evidence))
    out.append("")
    out += _excerpt_lines(cn, number, 3, list(evidence.get("units") or []), ctx=ctx)
    out += _mechanism_excerpt_lines(cn, number, 4, evidence, ctx=ctx)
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
    out += [_subheading(cn, number, 1, "narrative_tradeoff_subhead", "设计取舍综述"), ""]
    out += ["<!-- longform:tradeoffs -->", drafted, "<!-- /longform:tradeoffs -->", ""]

    lines: list[str] = [
        _subheading(cn, number, 2, "narrative_design_evidence_subhead", "核心设计证据"),
        "",
    ]
    units = evidence.get("units") or []
    if units:
        for unit in units[:8]:
            summary = _clip(unit.get("summary") or "", 64)
            suffix = (
                f"。源码注释「{summary}」"
                if summary
                else f"。{source_model.unit_responsibility(unit, limit=64)}"
            )
            lines.append(
                f"- `{unit['name']}`（`{unit['package']}`，{unit.get('kind') or ''}）。"
                f"{unit['lines']:,} 行、{unit['public_api']} 个公开入口、"
                f"调用关联 {unit.get('call_degree', 0)} 条，"
                f"坐标 `{unit.get('declaration_anchor') or unit['anchor']}`{suffix}。"
            )
    else:
        lines.append(f"第{cn}章未记录可列出的实质类型单元。")
    lines += [
        "",
        _subheading(cn, number, 3, "narrative_tradeoff_points_subhead", "权衡与约束要点"),
        "",
        *_tradeoff_bullets(evidence),
    ]
    out += mark("tradeoffs-evidence", lines)
    out.append("")
    out += _excerpt_lines(cn, number, 4, units, ctx=ctx)
    out += _mechanism_excerpt_lines(cn, number, 5, evidence, ctx=ctx)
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
        "deps": _int(
            (evidence.get("dependency_counts") or {}).get(
                "total", len(evidence.get("dependencies") or [])
            )
        ),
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
    out = [
        heading,
        "",
        _subheading(cn, number, 1, "narrative_design_subhead", "证据约束综述"),
        "",
        "<!-- longform:architecture -->",
        drafted,
        "<!-- /longform:architecture -->",
        "",
    ]

    units = evidence.get("units") or []
    out += [_subheading(cn, number, 2, "narrative_types_subhead", "核心类型与证据坐标"), ""]
    if units:
        for unit in units:
            summary = _clip(unit.get("summary") or "", 64)
            suffix = (
                f"。源码注释「{summary}」"
                if summary
                else f"。{source_model.unit_responsibility(unit, limit=64)}"
            )
            out.append(
                f"- `{unit['name']}`（`{unit['package']}`）。{unit['lines']:,} 行、"
                f"{unit['public_api']} 个公开入口，"
                f"坐标 `{unit.get('declaration_anchor') or unit['anchor']}`{suffix}。"
            )
    else:
        out.append(f"第{cn}章未记录可列出的实质类型单元。")
    out.append("")

    paths = evidence.get("paths") or []
    out += [_subheading(cn, number, 3, "narrative_paths_subhead", "关键协作路径"), ""]
    if paths:
        out += [
            f"- `{row['entry']}`（`{row['entry_anchor']}`）→ `{row['sink']}`"
            f"（`{row['sink_anchor']}`），{row['hops']} 跳"
            for row in paths[:6]
        ]
    else:
        out.append(f"第{cn}章源码清单未记录可解析的生产调用路径。")
    out.append("")

    out += mark(
        "design-risks",
        [
            _subheading(cn, number, 4, "narrative_constraints_subhead", "设计约束与风险要点"),
            "",
            *_risk_bullets(evidence),
        ],
    )
    out.append("")
    render_excerpt = excerpt_lines or excerpt_block
    seen = ctx.setdefault("_excerpt_seen", set()) if isinstance(ctx, dict) else None
    shown = 0
    for unit in units:
        if shown >= _excerpt_limit():
            break
        block = render_excerpt(unit)
        if not block:
            continue
        bkey = (
            block[1].strip()
            if isinstance(block, (list, tuple)) and len(block) > 1
            else str(block[0] if isinstance(block, (list, tuple)) and block else block).strip()
        )
        if seen is not None and bkey in seen:
            continue
        if seen is not None and bkey:
            seen.add(bkey)
        if shown == 0:
            out += [_subheading(cn, number, 5, "narrative_excerpt_subhead", "源码摘录"), ""]
        out += [
            f"以下摘录对应 `{unit['anchor']}`，用于核对实现与注释摘要是否一致：",
            "",
            *block,
            "",
        ]
        if shown == 0:
            out += [
                (
                    f"该摘录来自 `{unit['name']}` 的主入口附近，阅读时先对照上文的职责判断，"
                    "再沿调用路径核对参数与返回值。"
                ),
                "",
            ]
        shown += 1
    return out
