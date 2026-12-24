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

import re
from collections.abc import Callable, Mapping

from ingest import (
    design_bullets,
    design_excerpts,
    design_fallbacks,
    mechanism_dossier,
    mechanism_facts,
    source_model,
)
from ingest.design_bullets import FLOWS_INTRO, TRADEOFFS_INTRO
from ingest.design_evidence import (
    _evidence_dependencies,
    _evidence_facts,
    _evidence_paths,
    _method_excerpt,
    _norm_rel,
    _path_in_files,
    _source_notes,
)
from ingest.design_evidence import (
    _evidence_path_steps as _evidence_path_steps,
)
from ingest.design_fallbacks import (
    _int,
    _prompt_facts,
    flows_fallback,
    synthesis_fallback,
    tradeoffs_fallback,
)
from ingest.outline import core_mechanism_targets, core_mechanism_terms
from lib import _excerpt, _mdutil
from lib import _sentences as _sentences_mod
from lib._lazy import config as _config


def _excerpt_limit() -> int:
    """How many source excerpts one narrative section may carry."""
    return design_excerpts.excerpt_limit()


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
    return design_excerpts.excerpt_key(unit)


def _excerpt_lines(
    cn: int, number: int, index: int, units: list, *, intro: str = "", ctx: Mapping | None = None
) -> list[str]:
    return design_excerpts.excerpt_lines(
        cn, number, index, units, subheading_fn=_subheading, intro=intro, ctx=ctx
    )


UNKNOWN_CELL = _mdutil.UNKNOWN_CELL
_STEP_COORD_RE = re.compile(r"[A-Za-z_][\w./-]*\.[A-Za-z0-9_]+:\d+(?:[-–—]\d+)?")


def trim_draft_coordinates(
    text: str, limit_groups: int = 8, limit_inline: int = 20
) -> str:
    """Keep the model-written overview inside its section's coordinate budget.

    Past the budget a citation loses its `file:line` and keeps its symbol
    (`Tx.Commit（tx.go:144）` -> `Tx.Commit`); a coordinate-only parenthetical goes with
    it. Symbols stay: the depth reading needs them, a bare number is the wall.
    """
    from lib import _llm_contract

    def drop(text: str, spans: list) -> str:
        pieces: list[str] = []
        cursor = 0
        for match in spans:
            pieces.append(text[cursor : match.start()])
            cursor = match.end()
        return "".join(pieces) + text[cursor:]

    def tidy(text: str) -> str:
        for pattern in (
            r"`\s+`",
            r"(?<=`)\s+(?=[\u4e00-\u9fff])",
            r"\s+`",
            r"`(\s*[、，,；;。])",
            r"([、，,；;])\s*(?=[。！？!?])",
            r"[（(]\s*[）)]",
            r"[ \t]{2,}",
        ):
            text = re.sub(pattern, r"\1" if "\1" in pattern else "", text)
        return text

    groups = [
        match
        for match in _llm_contract.CITATION_GROUP_RE.finditer(text)
        if _llm_contract._citation_only_group(match.group(1))
    ]
    cleaned = drop(text, groups[limit_groups:]) if len(groups) > limit_groups else text
    matches = list(_STEP_COORD_RE.finditer(cleaned))
    if len(matches) > limit_inline:
        cleaned = tidy(drop(cleaned, matches[limit_inline:]))
    return tidy(cleaned)


def dedupe_step_sentences(ctx: dict, text: str) -> str:
    """Drop sentences that restate a step chain already told in another section.

    Overview, architecture, flows and trade-offs all receive the same mechanism facts;
    without this the same Commit chain is written four times. A sentence whose coordinate
    set mostly repeats one already seen (or is a verbatim repeat) is dropped from the
    later section; the first section keeps the walkthrough. When everything would be
    dropped the text is returned untouched so an empty draft is never produced.
    """
    if not text.strip():
        return text
    state = ctx.setdefault("_step_dedupe", {"sentences": set(), "coords": []})
    kept: list[str] = []
    for sentence in _sentences_mod.split_sentences(text):
        key = " ".join(sentence.split())
        coords = set(_STEP_COORD_RE.findall(sentence))
        if key in state["sentences"]:
            continue
        if len(coords) >= 2 and any(
            len(coords & prev) >= max(2, int(0.6 * len(coords))) for prev in state["coords"]
        ):
            continue
        if len(coords) >= 2:
            state["coords"].append(coords)
        state["sentences"].add(key)
        kept.append(sentence)
    out = "".join(item for item in kept if item.strip()).strip()
    return out if len(out) >= 20 else text


def _primary_line(unit: Mapping) -> int:
    """First public method/function definition line, else the unit's own declaration."""
    api_lines = unit.get("api_lines")
    lines = api_lines if isinstance(api_lines, Mapping) else {}
    for item in unit.get("api") or []:
        raw = str(lines.get(str(item)) or "").strip()
        lineno = int(raw) if raw.isdigit() else 0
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


def _substantive_line(unit: Mapping, rel: str) -> int:
    """Definition line of the unit's most substantial public method, not the first one.

    Deep-read excerpts were landing on a one-line forwarder (the first public method);
    picking the longest complete body among the recorded API lines gives the draft the
    method that carries the mechanism.
    """
    api_lines = unit.get("api_lines")
    lines = api_lines if isinstance(api_lines, Mapping) else {}
    candidates: list[int] = []
    for item in unit.get("api") or []:
        raw = str(lines.get(str(item)) or "").strip()
        lineno = int(raw) if raw.isdigit() else 0
        if lineno > 0 and lineno not in candidates:
            candidates.append(lineno)
        if len(candidates) >= 12:
            break
    if not candidates:
        return _primary_line(unit)
    best, best_len = candidates[0], -1
    for lineno in candidates:
        try:
            text = _excerpt.complete_text(rel, lineno)
        except (OSError, ValueError):
            text = ""
        size = len(text) if isinstance(text, str) else 0
        if size > best_len:
            best, best_len = lineno, size
    return best


def source_excerpt(unit: dict, limit: int = 60) -> str:
    """A complete method/declaration excerpt for a walkthrough draft.

    Picks the complete method body of the unit's most substantial public method and falls
    back to the unit declaration; no excerpt is produced when the complete span cannot be
    established.
    """
    rel = str(unit.get("rel") or unit.get("file") or "")
    if not rel:
        return ""
    line = _substantive_line(unit, rel)
    if line <= 0:
        return ""
    # Never fall back to a fixed-width slice: an incomplete method body would let the
    # model describe braces or behaviour the excerpt does not actually contain.
    complete = _excerpt.complete_text(rel, line)
    return complete if isinstance(complete, str) else ""


def deterministic_unit_paragraph(
    unit: dict,
    *,
    package: str = "",
    summary_ref: str = "",
) -> str:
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
    parts = [
        f"`{name}` 是{kind}，声明于 `{anchor}`，源码跨度 {evidence['lines']:,} 行，"
        f"公开入口 {evidence['public_api']} 个。"
    ]
    if methods:
        suffix = f" 等 {len(api)} 个" if len(api) > len(method_bits) else ""
        parts.append(f"源码记录的代表入口包括 {methods}{suffix}。")
    if evidence["public_api"] == 0:
        parts.append(
            f"{name} 是 {evidence['lines']:,} 行的包内类型/标识符声明（0 个公开方法），"
            "只作为字段与参数的内部类型使用，不构成对外 API 入口。"
        )
    elif not evidence.get("summary"):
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
    summary_refs: dict[str, str] | None = None,
) -> list[str]:
    """Per-class walkthrough paragraphs grounded in a complete source excerpt.

    When a unit has no usable complete excerpt, or the model reply violates the
    contract, the deterministic evidence paragraph stands in. That keeps the chapter
    head unit covered and stops an unsupported mechanism from replacing the facts.
    """
    if not enabled:
        return []
    out: list[str] = []
    refs = summary_refs or {}
    for pkg, unit in _ranked_walkthrough_units(pkgs_sorted):
        if len(out) >= limit:
            break
        evidence = source_model.evidence_for_unit(unit, package=pkg)
        name = evidence["name"]
        if not name:
            continue
        fallback = deterministic_unit_paragraph(
            unit,
            package=pkg,
            summary_ref=refs.get(name, f"§{cn}.2.2" if cn else ""),
        )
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


def deterministic_walkthroughs(
    cn: int, pkgs_sorted: list, *, limit: int = 6, summary_refs: dict[str, str] | None = None
) -> list[str]:
    """Always-available evidence walkthroughs; the chapter head unit is never skipped."""
    rows: list[str] = []
    refs = summary_refs or {}
    for pkg, unit in _ranked_walkthrough_units(pkgs_sorted):
        if len(rows) >= limit:
            break
        evidence = source_model.evidence_for_unit(unit, package=pkg)
        name = str(evidence.get("name") or "")
        paragraph = deterministic_unit_paragraph(
            unit,
            package=pkg,
            summary_ref=refs.get(name, f"§{cn}.2.2" if cn else ""),
        )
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
    if selected_files is not None:
        pairs = [
            pair
            for pair in pairs
            if _path_in_files(_norm_rel(pair[1].get("rel") or pair[1].get("file")), selected_files)
        ]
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
    inbound_paths: list[dict] = []
    if selected_files is not None:
        owned_paths = [
            row for row in all_paths if _path_in_files(row.get("entry_rel"), selected_files)
        ]
        inbound_paths = [
            {**row, "inbound": True}
            for row in all_paths
            if not _path_in_files(row.get("entry_rel"), selected_files)
            and _path_in_files(row.get("sink_rel"), selected_files)
        ]
    paths = mechanism_dossier.distinct_path_rows(owned_paths, max_paths)
    invariants = _evidence_facts(pkgs_sorted, "invariants", selected_files)
    failures = _evidence_facts(pkgs_sorted, "failures", selected_files)
    rationales = _evidence_facts(pkgs_sorted, "rationales", selected_files)
    data_models = source_model.evidence_data_models(pkgs_sorted, selected_files)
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
    core_mechanisms = core_mechanism_targets(
        pkgs_sorted, limit=14, excerpt_fn=_method_excerpt, selected_files=selected_files
    )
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
    for row in [*paths, *invariants, *failures, *rationales]:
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
    for row in inbound_paths:
        for key in ("entry_anchor", "sink_anchor"):
            value = str(row.get(key) or "")
            if value and value != "无源码坐标" and value not in anchors:
                anchors.append(value)
    payload = {
        "packages": _role_rows(clean, pkgs_sorted, global_map),
        "scope": source_model.chapter_scope(clean),
        "units": units,
        "paths": paths,
        "path_count": len(owned_paths),
        "inbound_paths": inbound_paths,
        "mechanisms": mechanisms,
        "mechanism_count": len(mechanisms),
        "core_mechanisms": core_mechanisms,
        "data_models": data_models,
        "dependencies": dependencies,
        "dependency_counts": {
            "internal": internal_count,
            "external": external_count,
            "total": len(all_dependencies),
        },
        "invariants": invariants,
        "failures": failures,
        "rationales": rationales,
        "invariant_count": len(invariants),
        "failure_count": len(failures),
        "source_notes": _source_notes(
            pkgs_sorted, [*mechanisms, *core_mechanisms], selected_files=selected_files
        ),
        "symbols": symbols,
        "anchors": anchors,
    }
    payload["counts"] = mechanism_facts.counts(payload)
    return payload


core_mechanism_section = design_fallbacks.core_mechanism_section


def _mechanism_excerpt_lines(
    cn: int, number: int, index: int, evidence: Mapping, *, ctx: Mapping | None = None
) -> list[str]:
    return design_excerpts.mechanism_excerpt_lines(
        cn, number, index, evidence, subheading_fn=_subheading, ctx=ctx
    )


def excerpt_block(unit: Mapping) -> list[str]:
    """A source-verified excerpt: capped complete method first, then legacy span fallback."""
    return design_excerpts.excerpt_block(unit)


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
        selected_files=mechanism_facts.selected_unit_files(ctx.get("pkgs_sorted") or [], selectors),
        global_packages=_global_from_overview(ctx),
    )
    selected_units = sorted(
        {s.split("@", 1)[1] for s in selectors if "@" in s and s.split("@", 1)[1]}
    )
    if selected_units:
        evidence["selected_units"] = selected_units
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


def _unique_path_displays(paths: list[dict], limit: int) -> list[dict]:
    """One representative row per visible (entry, sink) chain."""
    return mechanism_dossier.distinct_path_rows(paths, limit)


def _path_display_line(row: Mapping) -> str:
    """One representative path with its declared endpoints and hop names."""
    entry = f"`{row['entry']}`（`{row['entry_anchor']}`）"
    steps = [step for step in row.get("steps") or [] if isinstance(step, Mapping)]
    sink = str(row.get("sink") or "")
    sink_short = sink.rsplit(".", 1)[-1]
    shown: list[str] = []
    for step in steps:
        call = str(step.get("call") or "")
        if call:
            shown.append(f"`{call}`")
    if not shown or (steps and str(steps[-1].get("call") or "").rsplit(".", 1)[-1] != sink_short):
        shown.append(f"`{sink}`")
    return (
        f"- {entry} → "
        + " → ".join(shown)
        + f"（终点坐标 `{row['sink_anchor']}`），{row['hops']} 跳"
    )


def _flow_evidence_lines(cn: int, evidence: dict) -> list[str]:
    """The grounded evidence block under `关键流程与协作机制`."""
    lines: list[str] = ["**代表性调用路径**", ""]
    paths = evidence.get("paths") or []
    if paths:
        lines += [_path_display_line(row) for row in _unique_path_displays(paths, 8)]
    else:
        lines.append(f"第{cn}章源码清单未记录可解析的生产调用路径。")
    inbound = evidence.get("inbound_paths") or []
    if inbound:
        lines += [
            "",
            f"**跨单元被调证据**（第{cn}章）",
            "",
            *[
                f"- `{row['entry']}`（`{row['entry_anchor']}`）→ `{row['sink']}`"
                f"（`{row['sink_anchor']}`），{row['hops']} 跳"
                + (
                    f"，调用点 `{mechanism_facts.inbound_call_site(row)}`"
                    if mechanism_facts.inbound_call_site(row)
                    else ""
                )
                + "（跨单元被调）"
                for row in inbound[:6]
            ],
        ]
    mechanisms = evidence.get("mechanisms") or []
    if mechanisms:
        lines += ["", f"**第{cn}章机制调用链**", ""]
        for item in mechanisms[:3]:
            entry_count = mechanism_dossier.entry_count(item)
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
            counts = evidence.get("dependency_counts") or {}
            internal_rows = [row for row in dependencies if row.get("internal")]
            sample = internal_rows[0] if internal_rows else dependencies[0]
            lines.append(
                f"第{cn}章记录的包级依赖与第{shared_with}章所列相同，共 {total} 条"
                f"（项目内 {counts.get('internal', 0)} 条、外部 {counts.get('external', 0)} 条）；"
                f"其中引用次数最高的是 `{sample['source']}` → `{sample['target']}`，"
                f"{sample['target_role_label']}，{sample['weight']} 次。"
            )
        else:
            shown = dependencies[:8]
            lines += [
                f"第{cn}章记录的包级依赖共 {total} 条，以下为引用次数最高的 {len(shown)} 条：",
                "",
                *[
                    f"- `{row['source']}` → `{row['target']}`，{row['target_role_label']}，"
                    f"{row['weight']} 次"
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
    lines += ["", "**流程约束与失败点**", "", *design_bullets._flow_bullets(evidence)]
    return lines


def summary_facts(ctx: Mapping, evidence: dict) -> dict:
    """Prompt facts for narrative sections that must not restate the step sequence.

    The flows section owns the step-level walkthrough; the overview, architecture and
    trade-off sections keep symbols, anchors, invariants, rationales and required facts,
    but the enumerations that invited a second copy of the call chain are replaced by a
    pointer. Required-fact tokens still come from the facts dict, so the contract stays
    satisfiable without echoing every step.
    """
    facts = dict(_prompt_facts(ctx, evidence))
    facts["state_changes"] = "（逐步状态变化见关键流程小节，本段不复述）"
    facts["branches"] = "（分支清单见关键流程小节，本段不复述）"
    facts["persistence_order"] = "（持久化顺序见关键流程小节，本段不复述）"
    return facts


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
    fallback = flows_fallback(evidence)
    drafted = prose_fn("flows", fallback, **_prompt_facts(ctx, evidence))
    if isinstance(ctx, dict) and drafted.strip() != fallback.strip():
        drafted = dedupe_step_sentences(ctx, drafted)
    out = [f"## {cn}.{number} 关键流程与协作机制", ""]
    out += [intro, ""] if intro else []
    out += [_subheading(cn, number, 1, "narrative_flow_subhead", "机制综述"), ""]
    out += ["<!-- longform:flows -->", "", drafted, "", "<!-- /longform:flows -->", ""]
    out += [_subheading(cn, number, 2, "narrative_flow_evidence_subhead", "调用链与依赖证据"), ""]
    out += mark("flows-evidence", _flow_evidence_lines(cn, evidence))
    out.append("")
    out += design_excerpts.excerpt_subsections(
        cn, number, 3, evidence, subheading_fn=_subheading, ctx=ctx
    )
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
    # Trade-offs come from the comment-level rationales (deterministic); the flows
    # section above is the one place the model writes the step-level narrative.
    fallback = tradeoffs_fallback(evidence)
    drafted = fallback
    out = [f"## {cn}.{number} 经典设计与权衡", ""]
    out += [intro, ""] if intro else []
    out += [_subheading(cn, number, 1, "narrative_tradeoff_subhead", "设计取舍综述"), ""]
    out += ["<!-- longform:tradeoffs -->", "", drafted, "", "<!-- /longform:tradeoffs -->", ""]

    lines: list[str] = [
        _subheading(cn, number, 2, "narrative_design_evidence_subhead", "核心设计证据"),
        "",
    ]
    units = evidence.get("units") or []
    if units:
        for unit in units[:8]:
            lines.append(
                f"- `{unit['name']}`（`{unit['package']}`，{unit.get('kind') or ''}）。"
                "调用关联见类型协作图，"
                f"{int(unit.get('lines') or 0):,} 行、{int(unit.get('public_api') or 0)} 个公开入口，"
                f"坐标 `{unit.get('declaration_anchor') or unit['anchor']}`。"
            )
    else:
        lines.append(f"第{cn}章未记录可列出的实质类型单元。")
    lines += [
        "",
        _subheading(cn, number, 3, "narrative_tradeoff_points_subhead", "权衡与约束要点"),
        "",
        *design_bullets._tradeoff_bullets(evidence),
    ]
    out += mark("tradeoffs-evidence", lines)
    out.append("")
    out += design_excerpts.excerpt_subsections(
        cn, number, 4, evidence, subheading_fn=_subheading, ctx=ctx
    )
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
    counts = evidence.get("counts") or mechanism_facts.counts(evidence)
    shown_paths = len(mechanism_dossier.distinct_path_rows(evidence.get("paths") or [], 10**6))
    facts = {
        "num": cn,
        "paths": shown_paths or _int(counts.get("paths")),
        "total_paths": _int(counts.get("paths")),
        "units": _int(counts.get("units")),
        "deps": _int(counts.get("dependencies")),
        "pkgs": _int(counts.get("packages")),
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
    # The architecture section is fully deterministic: overview + flows already narrate
    # the mechanism, and a second model rewrite of the same facts only repeated it.
    fallback = synthesis_fallback(evidence)
    drafted = fallback
    out = [
        heading,
        "",
        _subheading(cn, number, 1, "narrative_design_subhead", "证据约束综述"),
        "",
        "<!-- longform:architecture -->",
        "",
        drafted,
        "",
        "<!-- /longform:architecture -->",
        "",
    ]

    units = evidence.get("units") or []
    out += [_subheading(cn, number, 2, "narrative_types_subhead", "核心类型与证据坐标"), ""]
    if units:
        for unit in units:
            suffix = ""
            if int(unit.get("public_api") or 0) == 0:
                suffix = "；包内类型/标识符声明，无公开入口"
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
        from ingest import reference_brief  # noqa: PLC0415 - keeps the section import graph flat

        api_ref = f"{reference_brief.section_ref('api_coords', cn)}.5"
        shown = mechanism_dossier.distinct_path_rows(paths, 3)
        for row in shown:
            out.append(
                f"- `{row['entry']}`（`{row['entry_anchor']}`）→ "
                f"`{row['sink']}`（`{row['sink_anchor']}`），{row['hops']} 跳。"
            )
        total = _int(evidence.get("path_count", len(paths)))
        if total > len(shown):
            out.append(
                f"- 清单共记录 {total} 条可解析路径；其余路径的入口与落点见 {api_ref}，"
                "该节在表前说明列出条数与未列条数。"
            )
    else:
        out.append(f"第{cn}章源码清单未记录可解析的生产调用路径。")
    out.append("")

    out += mark(
        "design-risks",
        [
            _subheading(cn, number, 4, "narrative_constraints_subhead", "设计约束与风险要点"),
            "",
            *design_bullets._risk_bullets(evidence),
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
        anchor = str(unit.get("declaration_anchor") or unit.get("anchor") or "")
        if isinstance(block, (list, tuple)):
            anchor = design_excerpts.block_label([str(line) for line in block], anchor)
        if shown == 0:
            out += [_subheading(cn, number, 5, "narrative_excerpt_subhead", "源码摘录"), ""]
        if shown == 0 and design_excerpts._show_lead(ctx):
            out += [f"以下摘录对应 `{anchor}`，用于核对实现与注释摘要是否一致：", ""]
        else:
            out += [f"**`{anchor}`**", ""]
        out += [*block, ""]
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
