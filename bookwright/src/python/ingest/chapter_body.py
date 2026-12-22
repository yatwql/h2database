#!/usr/bin/env python3
"""The chapter body: every section a chapter is made of, and the blocks it carries.

Split out of `ingest/chapters.py`, which had grown past the reviewable size: what
stays behind there is the driving half (which chapter to build, when to rewrite,
what to report), while this module only assembles text from facts the caller has
already collected. Nothing here reads the outline or writes a file.

The two prose sources stay separate: every table, coordinate and exercise is
deterministic, and only narrative paragraphs (lead-in, summary, source walkthrough) may
take the LLM path (`prose`), which falls back to deterministic text on any failure so a
chapter can never fail to render because a provider did.
"""

from __future__ import annotations

import contextlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api_sections import api_section
from chapter_sections import (
    _aspect_sections as _aspect_sections,
)
from chapter_sections import (
    _checklist_sections,
    _pitfalls_sections,
    exercise_block,
    external_dependencies,
    internal_dependencies,
)
from chapter_sections import (
    _tradeoff_sections as _tradeoff_sections,
)
from factblocks import mark_block as _gen
from ingest import (
    architecture,
    design_sections,
    lead_sections,
    narrative_figures,
    overview_sections,
    reference_brief,
    source_model,
)
from lib import _mdutil
from lib._lazy import config as _config
from risk_sections import risk_sections


def _spec_table() -> dict[str, list[tuple[int, str]]]:
    """Chapter file -> [(H1 number, title)] derived from book.toml."""
    numbers = _config.chapter_numbering()
    titles = _config.chapter_titles()
    table: dict[str, list[tuple[int, str]]] = {}
    for name, nums in numbers.items():
        names = titles.get(name, [])
        pairs = []
        for index, num in enumerate(nums):
            title = names[index] if index < len(names) else (names[0] if names else name)
            pairs.append((num, title))
        table[name] = pairs
    return table


def _pkg_prefix() -> str:
    """The source package prefix this book declares."""
    return _config.SOURCES.get("package_prefix") or "unknown"


def _generation() -> dict:
    """Generation limits from the policy, read when asked."""
    return _config.POLICY.get("generation", {})


def _templates() -> dict:
    """Prose templates, read when asked."""
    return _config.templates()


def _figure_width() -> int:
    """Display-column budget for generated diagrams (`ascii_max_cols`)."""
    try:
        return int(_config.THRESHOLDS.get("ascii_max_cols", 100))
    except (TypeError, ValueError):
        return 100


# Set once, from the CLI: whether the lead-in and summary may be written by the LLM.
# Facts, coordinates, tables and exercises never are - they come from the inventory.
_USE_LLM = False
# A deterministic entry point sets this so a book's `[llm].ingest_prose` default cannot
# turn a deliberately offline render into a provider call.
_DETERMINISTIC = False
PROSE_LIMIT = 220


def set_request_llm(on: bool) -> None:
    """Record whether this run asked for LLM drafts."""
    global _USE_LLM, _DETERMINISTIC
    _USE_LLM = on
    _DETERMINISTIC = False


def disable_llm_prose() -> None:
    """Force the deterministic path: never call the provider, even if the book enables it."""
    global _USE_LLM, _DETERMINISTIC
    _USE_LLM = False
    _DETERMINISTIC = True


def request_llm() -> bool:
    """Whether this run asked for LLM drafts."""
    return _USE_LLM


def prose_enabled() -> bool:
    """Whether prose generation is switched on for this run."""
    if _USE_LLM:
        return True
    if _DETERMINISTIC:
        return False
    return bool(os.environ.get("BOOK_LLM_INGEST") == "1" or _config.llm_ingest_prose())


def prose(kind: str, fallback: str, enabled: bool | None = None, **facts) -> str:
    """One prose paragraph: deterministic by default, LLM-drafted on request.

    Only narrative sentences pass through here; provider output is reduced to one plain
    paragraph and any failure falls back to the deterministic text.
    """
    if enabled is None:
        enabled = prose_enabled()
    if not enabled:
        return fallback
    try:
        # lazy: the offline path stays stdlib-only
        from lib import _llm, _llm_contract

        narrative = ("lead", "section", "architecture", "flows", "tradeoffs")
        scenario = "chapter-draft" if kind in narrative else "summary"
        prompt = _prose_prompt(kind, facts)
        text = _llm.complete(prompt, scenario=scenario)
    except Exception as exc:
        print(f"  [warn] LLM prose unavailable ({exc}); using deterministic text", file=sys.stderr)
        return fallback
    # the task's own budget, not a constant: a list task asks for more room than a
    # one-paragraph lead-in, and cutting it at the paragraph limit truncates mid-item.
    # The cleaner preserves a fact reference when the reply's tail carried the only one.
    cleaned = _llm_contract.clean_reply(text or "", kind, facts)
    return _llm_contract.enforce(kind, prompt, cleaned, facts) or fallback


def _prose_prompt(kind: str, facts: dict) -> str:
    """Prompt for one prose paragraph; where it comes from is `lib._llm_prompts`."""
    from lib import _llm_prompts  # noqa: PLC0415 - keeps the offline path stdlib-only

    return _llm_prompts.render(kind, facts)


def tpl(key: str, fallback: str, **facts) -> str:
    """Render a config-provided string template; falls back to the default."""
    pattern = _templates().get(key)
    if not isinstance(pattern, str):
        pattern = fallback
    try:
        return pattern.format(**facts)
    except (KeyError, IndexError):
        return fallback.format(**facts)


MAX_TABLE_ROWS = int(_generation().get("max_api_rows", 20))
UNKNOWN_CELL = _mdutil.UNKNOWN_CELL  # a missing summary is a dash, not a claim


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    """Markdown table lines, capped for readability."""
    return _mdutil.table(headers, rows, MAX_TABLE_ROWS)


def _has_overview(ctx: dict) -> bool:
    """Whether the whole-book overview block renders in this chapter (first chapter only)."""
    overview = ctx.get("overview")
    if not isinstance(overview, dict):
        return False
    first = str(overview.get("first_chapter") or "")
    chapter_file = str(ctx.get("chapter_file") or "")
    return not (first and chapter_file and chapter_file != first)


def _narrative_sections(cn: int, ctx: dict, out: list[str]) -> int:
    """Mechanism-first narrative sections; returns the next free heading number."""
    out += _mechanism_overview_sections(cn, ctx, 1)
    out += _design_sections(cn, ctx, 2)
    out += _longform_sections(cn, ctx, 3)
    out += _deep_dive_sections(cn, ctx, 0, number=5)
    return 6


def _appendix_sections(cn: int, packages: dict, ctx: dict, out: list[str], number: int) -> int:
    """Supporting appendices: tables, coordinates and diagrams after the narrative."""
    numbers = ctx["sections"]
    map_no = int(numbers.get("module_map", number))
    types_no = int(numbers.get("core_types", map_no + 1))
    out += _map_sections(cn, packages, ctx, map_no=map_no, types_no=types_no)
    api_no = int(numbers.get("api_coords", types_no + 1))
    out += _api_sections(cn, ctx, number=api_no, types_number=types_no)
    out += risk_sections(cn, ctx, table=_table, mark=_gen, cap=MAX_TABLE_ROWS, parent=api_no)
    reading_no = int(numbers.get("reading_path", api_no + 1))
    deps_no = int(numbers.get("dependencies", reading_no + 1))
    cross_num, cross_name = ctx["cross"]
    reading, _ = _reading_sections(
        cn, cross_num, cross_name, ctx, reading_no=reading_no, deps_no=deps_no
    )
    out += reading
    next_no = deps_no + (1 if any(f"## {cn}.{deps_no} " in line for line in reading) else 0)
    overview_lines = _overview_sections(cn, ctx, next_no)
    if overview_lines:
        out += overview_lines
        next_no += 1
    return next_no


def _support_group_label() -> str:
    """Heading of the grouped support tail (narrative label lives in templates.toml)."""
    try:
        return str(_config.templates().get("support_group") or "回顾与导航")
    except Exception:
        return "回顾与导航"


def _support_sections(cn: int, packages: dict, ctx: dict, out: list[str], number: int) -> None:
    """Pitfalls, optional terms, then one grouped top-level support heading.

    The support tail (summary, exercises, checklist, cross-index, further reading) is
    one chapter-navigation group: one top-level heading with one numbered subheading
    per role, so a chapter does not end in five peer top-level sections.
    """
    out += _pitfalls_sections(cn, ctx, number)
    number += 1
    terms, next_no = lead_sections.term_sections(
        cn, packages, number, hits=_glossary_hits, cited=glossary_terms_for_chapter, tpl=tpl
    )
    if terms:
        out += terms
        number = next_no
    group_no = number
    blocks = [
        _summary_sections(cn, packages, ctx, group_no),
        _checklist_sections(cn, packages, ctx, group_no, checklist_no=group_no),
    ]
    grouped: list[str] = []
    index = 0
    for block in blocks:
        for line in block:
            if line.startswith(f"## {cn}."):
                index += 1
                rest = line[3:].split(" ", 1)
                title = rest[1] if len(rest) > 1 else ""
                grouped.append(f"### {cn}.{group_no}.{index} {title}")
            else:
                grouped.append(line)
    out += [f"## {cn}.{group_no} {_support_group_label()}", "", *grouped]


def _sections(
    cn: int,
    title: str,
    packages: dict,
    cross: tuple[str, str],
    invariant_words: tuple[str, ...] = (),
    source_name: str = "",
    overview: dict | None = None,
    seen: set[str] | None = None,
) -> list[str]:
    """Render the body sections in mechanism-first order.

    Narrative sections (mechanism overview, design synthesis, flows, trade-offs and
    walkthrough) come first; package/type/API/dependency tables and diagrams follow as
    supporting appendices. Section numbers are assigned from the `reference_brief`
    skeleton; conditional blocks advance the counter only when they emit a heading.
    """
    pkgs_sorted = _ranked_packages(packages)
    total_lines = sum(p["lines"] for p in packages.values()) or 1
    ctx = _chapter_context(cn, packages, pkgs_sorted, total_lines, invariant_words, source_name)
    ctx["cross"] = cross
    ctx["chapter_title"] = title
    ctx["chapter_file"] = source_name
    ctx.update(
        overview=overview,
        _excerpt_seen=seen if seen is not None else set(),
        _shared_deps=design_sections.dependency_owner(source_name, packages),
    )
    ctx["sections"] = {
        spec["role"]: index + 1
        for index, spec in enumerate(
            reference_brief.section_order(include_book_overview=_has_overview(ctx))
        )
    }
    out: list[str] = []
    number = _narrative_sections(cn, ctx, out)
    number = _appendix_sections(cn, packages, ctx, out, number)
    _support_sections(cn, packages, ctx, out, number)
    return out


def _mechanism_overview_sections(cn: int, ctx: dict, number: int) -> list[str]:
    """The chapter's narrative lead: what the components do and how the mechanisms move."""
    brief = reference_brief.build_brief(
        ctx.get("packages") or {},
        ctx.get("pkgs_sorted") or [],
        evidence=_evidence_for(ctx),
        generation=_generation(),
    )
    ctx["brief"] = brief
    intro = tpl(
        "mechanism_overview_intro",
        "本章先按机制解释 {pkgs} 个包（{sig}）的分工与数据、控制流，再给出不变量、风险与设计取舍；包表、类型表与入口坐标作为支撑附录列在后面。",
        **ctx.get("facts_intro") or {},
    )
    paragraphs = reference_brief.format_overview(
        cn,
        str(ctx.get("chapter_title") or ""),
        brief,
        max_mechanisms=int(_generation().get("max_mechanism_overviews", 3)),
    )
    out = [f"## {cn}.{number} 机制总览", "", intro, ""]
    for paragraph in paragraphs:
        out += [paragraph, ""]
    out += _chapter_figures(cn, ctx)
    return out


def _chapter_figures(cn: int, ctx: dict) -> list[str]:
    """Place the chapter's diagrams beside the mechanism story, not in appendices."""
    packages = ctx.get("packages") or {}
    evidence = _evidence_for(ctx)
    paths = evidence.get("paths") if isinstance(evidence, dict) else None
    invariants = evidence.get("invariants") if isinstance(evidence, dict) else None
    failures = evidence.get("failures") if isinstance(evidence, dict) else None
    ext = not ctx.get("_shared_deps")
    bridge = tpl(
        "diagram_bridge_lead",
        "以下三张图共同说明第{num}章的机制骨架与调用路径：先看分层和核心类型，再沿主路径核对条件分支。",
        num=cn,
    )
    out = [bridge, ""]
    out += _figure_section(
        cn,
        ctx,
        narrative_figures.architecture_figure(
            packages,
            width=_figure_width(),
            include_external=ext,
            paths=paths,
            invariants=invariants,
            failures=failures,
        ),
        "architecture-map",
        "architecture_intro",
    )
    out += _figure_section(
        cn,
        ctx,
        narrative_figures.data_model_figure(
            packages,
            width=_figure_width(),
            paths=paths,
            invariants=invariants,
            failures=failures,
        ),
        "data-model",
        "data_model_intro",
    )
    out += _figure_section(
        cn,
        ctx,
        narrative_figures.call_flow_figure(
            packages,
            width=_figure_width(),
            paths=paths,
            invariants=invariants,
            failures=failures,
        ),
        "call-flow",
        "flow_intro",
    )
    return out


def _chapter_context(
    cn: int,
    packages: dict,
    pkgs_sorted: list[tuple[str, dict]],
    total_lines: int,
    invariant_words: tuple[str, ...] = (),
    source_name: str = "",
) -> dict:
    """The facts every section of this chapter body quotes."""
    top_pkg, top_info = (
        pkgs_sorted[0]
        if pkgs_sorted
        else ("—", {"lines": 0, "files": 0, "key_classes": [], "depends_on": {}})
    )
    second_pkg, second_info = pkgs_sorted[1] if len(pkgs_sorted) > 1 else (top_pkg, top_info)
    big_units = source_model.substantive_units(top_info, units_key="key_classes")
    big = big_units[0] if big_units else {"name": "", "lines": 0, "public_methods": 0, "api": []}
    internal_deps = internal_dependencies(top_info)
    dep_head = next(iter(internal_deps), "—")
    dep_is_internal = bool(internal_deps)
    facts = {
        "num": cn,
        "pkgs": len(packages),
        "lines": f"{total_lines:,}",
        "top": top_pkg,
        "toplines": f"{top_info.get('lines', 0):,}",
        "sig": "、".join(list(packages)[:3]) or "—",
        "pkgcount": len(packages),
        "rows": min(len(packages) * 3, 20),
        "take": int(_generation().get("max_classes_per_package", 6)),
        "others": max(0, len(packages) - 1),
        "files": top_info.get("files", 0),
        "dep": dep_head,
        "dep_scope": "项目内" if dep_is_internal else "外部/标准库",
    }
    facts_intro = {
        "num": cn,
        "pkgs": len(packages),
        "lines": f"{total_lines:,}",
        "toplines": f"{top_info.get('lines', 0):,}",
        "sig": "、".join(list(packages)[:3]) or "—",
        "top": next(iter(packages), "—"),
    }
    return {
        "cn": cn,
        "packages": packages,
        "chapter_key": _mdutil.chapter_key(source_name) if source_name else f"ch{cn}",
        "figure_count": 0,
        "pkgs_sorted": pkgs_sorted,
        "total_lines": total_lines,
        "invariant_words": list(invariant_words),
        "top_pkg": top_pkg,
        "top_info": top_info,
        "second_pkg": second_pkg,
        "second_info": second_info,
        "big": big,
        "dep_head": dep_head,
        "dep_is_internal": dep_is_internal,
        "facts": facts,
        "facts_intro": facts_intro,
    }


def _figure_section(cn: int, ctx: dict, figure, block: str, template_key: str) -> list[str]:
    """One generated figure block with its figure number and citation lead."""
    if not figure.has_data:
        return []
    number = int(ctx.get("figure_count") or 0) + 1
    ctx["figure_count"] = number
    facts = {**ctx["facts"], "figure": f"{cn}-{number}", **figure.stats}
    fallback = (
        architecture.FIGURE_INTROS.get(template_key)
        or overview_sections.FIGURE_INTROS[template_key]
    )
    lead = tpl(template_key, fallback, **facts)
    namespace = str(ctx.get("chapter_key") or f"ch{cn}")
    lines = architecture.block_lines(
        figure, chapter=cn, number=number, lead=lead, namespace=namespace
    )
    return _gen(block, lines)


def _overview_sections(cn: int, ctx: dict, number: int) -> list[str]:
    """Book-level overview blocks, rendered in the first chapter only."""
    overview = ctx.get("overview")
    if not isinstance(overview, dict):
        return []
    first = str(overview.get("first_chapter") or "")
    chapter_file = str(ctx.get("chapter_file") or "")
    if first and chapter_file and chapter_file != first:
        return []
    return overview_sections.render_overview(
        cn,
        number,
        overview,
        tpl=tpl,
        mark=_gen,
        table=_table,
        figure_block=lambda fig, block, key: _figure_section(cn, ctx, fig, block, key),
        width=_figure_width(),
        max_packages=int(_generation().get("max_packages_per_table", 12)),
    )


def _evidence_context(packages: dict, pkgs_sorted: list) -> dict:
    """Chapter evidence context: top units, paths, invariants/failures and roles."""
    return design_sections.chapter_evidence(packages, pkgs_sorted, _generation(), _source_excerpt)


def _design_sections(cn: int, ctx: dict, number: int) -> list[str]:
    """`经典设计与风险要点`: LLM synthesis or deterministic evidence, always structured."""
    return design_sections.design_section(
        cn,
        number,
        ctx,
        evidence=_evidence_for(ctx),
        prose_fn=prose,
        mark=_gen,
        table=_table,
    )


def _evidence_for(ctx: dict) -> dict:
    evidence = ctx.get("evidence")
    if not isinstance(evidence, dict):
        evidence = design_sections.chapter_evidence_for(ctx, _generation(), _source_excerpt)
        ctx["evidence"] = evidence
    return evidence


def _longform_sections(cn: int, ctx: dict, number: int) -> list[str]:
    """The flows/collaboration and classic-design/trade-off sections."""
    return design_sections.longform_sections(
        cn,
        number,
        ctx,
        evidence=_evidence_for(ctx),
        prose_fn=prose,
        mark=_gen,
        table=_table,
        tpl=tpl,
    )


def _map_sections(
    cn: int, packages: dict, ctx: dict, *, map_no: int = 1, types_no: int = 2
) -> list[str]:
    """Module map and core types appendices: what the chapter is made of."""
    facts = ctx["facts"]
    facts_intro = ctx["facts_intro"]
    pkgs_sorted = ctx["pkgs_sorted"]
    if not packages:
        return [
            f"## {cn}.{map_no} 模块版图",
            "",
            *_gen("packages", ["本章暂无源码包可列出。"]),
            f"## {cn}.{types_no} 核心类型",
            "",
            "本章暂无公开类型可列出。",
        ]
    L: list[str] = []
    L += [
        f"## {cn}.{map_no} 模块版图",
        "",
        tpl(
            "map_intro",
            "第{num}章覆盖 {pkgs} 个包（{sig}）、{lines} 行实现；规模居前的是 `{top}`（{toplines} 行）。",
            **facts_intro,
        ),
        "",
    ]
    top_pkg, top_info = pkgs_sorted[0]
    L += [lead_sections.map_narrative(top_pkg, top_info), ""]
    keep = int(_generation().get("max_packages_per_table", 12))
    map_lines = _table(
        ["包", "文件数", "行数", "职责"],
        [
            [f"`{p}`", f"{i['files']}", f"{i['lines']:,}", i["summary"] or UNKNOWN_CELL]
            for p, i in pkgs_sorted[:keep]
        ],
    )
    if len(pkgs_sorted) > keep:
        labels: list[str] = []
        for name, _info in pkgs_sorted[keep:]:
            if labels and sum(map(len, labels)) + 2 * len(labels) + len(name) + 2 > 140:
                break
            labels.append(f"`{name}`")
        left = len(pkgs_sorted) - keep
        more = f" 等 {left} 个" if left > len(labels) else ""
        map_lines += [f"其余 {left} 个包规模较小：{'、'.join(labels)}{more}。", ""]
    L += _gen("packages", map_lines)

    single = len(packages) == 1
    fallback = (
        "下表列出 `{top}` 的前 {take} 个类型，按规模降序。"
        if single
        else "每个包取规模最大的若干类型，列出规模、公开方法数与自述职责。"
    )
    L += [
        f"## {cn}.{types_no} 核心类型",
        "",
        tpl("types_intro_single" if single else "types_intro", fallback, **facts),
        "",
    ]
    for idx, (pkg, info) in enumerate(pkgs_sorted, start=1):
        if not info["key_classes"]:
            continue
        classes = sorted(
            info["key_classes"][: int(_generation().get("max_classes_per_package", 6))],
            key=lambda c: (-int(c.get("lines") or 0), str(c.get("name") or "")),
        )
        types = [c for c in classes if source_model.unit_kind(c) in ("type", "unknown")]
        functions = [c for c in classes if source_model.unit_kind(c) == "function"]
        constants = [c for c in classes if source_model.unit_kind(c) == "const"]
        L += [
            f"### {cn}.{types_no}.{idx} `{pkg}`",
            "",
            lead_sections.type_narrative(pkg, classes),
            "",
        ]
        if types:
            L += _gen(
                f"types-{idx}",
                _table(
                    ["类型", "行数", "公开方法", "职责"],
                    [
                        [
                            f"`{c['name']}`",
                            f"{c['lines']:,}",
                            f"{source_model.public_api_count(c)}",
                            c["summary"] or UNKNOWN_CELL,
                        ]
                        for c in types
                    ],
                ),
            )
        if functions:
            L += _gen(
                f"functions-{idx}",
                _table(
                    ["函数", "行数", "公开入口", "职责"],
                    [
                        [
                            f"`{c['name']}`",
                            f"{c['lines']:,}",
                            f"{source_model.public_api_count(c)}",
                            c["summary"] or UNKNOWN_CELL,
                        ]
                        for c in functions
                    ],
                ),
            )
        if constants:
            L += _gen(
                f"constants-{idx}",
                _table(
                    ["常量/错误变量", "行数", "职责"],
                    [
                        [
                            f"`{c['name']}`",
                            f"{c['lines']:,}",
                            c["summary"] or UNKNOWN_CELL,
                        ]
                        for c in constants
                    ],
                ),
            )
    return L


def _api_sections(cn: int, ctx: dict, *, number: int = 3, types_number: int = 2) -> list[str]:
    """API entries and coordinates appendix; the assembly lives in `ingest/api_sections`."""
    return api_section(
        cn,
        ctx,
        tpl=tpl,
        table=_table,
        mark=_gen,
        dep_count=info_dep_count,
        max_rows=MAX_TABLE_ROWS,
        number=number,
        types_number=types_number,
    )


def _reading_sections(
    cn: int,
    cross_num: str,
    cross_name: str,
    ctx: dict,
    *,
    reading_no: int = 4,
    deps_no: int = 5,
) -> tuple[list[str], int]:
    """Reading path and dependency-direction appendices; returns the next free number.

    The dependency table separates project-internal package edges from standard-library
    or third-party imports, so readers do not mistake an external import for coupling
    inside the repository. The trade-off heading number depends on whether the table was
    printed, so it leaves here as the second return value.
    """
    facts = ctx["facts"]
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    big = ctx["big"]
    pkgs_sorted = ctx["pkgs_sorted"]
    internal = internal_dependencies(top_info)
    external = external_dependencies(top_info)
    L: list[str] = []
    first_pkg = pkgs_sorted[0][0] if pkgs_sorted else top_pkg
    if len(pkgs_sorted) > 1:
        last_pkg, last_info = min(
            pkgs_sorted,
            key=lambda item: (int(item[1].get("lines") or 0), item[0]),
        )
        last_lines = int(last_info.get("lines") or 0)
    else:
        last_pkg = pkgs_sorted[-1][0] if pkgs_sorted else top_pkg
        last_lines = pkgs_sorted[-1][1].get("lines", 0) if pkgs_sorted else 0
    if internal:
        internal_head = next(iter(internal))
        step2 = (
            f"2. 再读 `{big['name']}` 的 {source_model.public_api_count(big)} 个公开入口，"
            f"确认它调用项目内包 `{internal_head}` 的入口与返回边界。"
        )
    else:
        external_head = next(iter(external), "")
        if external_head:
            step2 = (
                f"2. 再读 `{big['name']}` 的 {source_model.public_api_count(big)} 个公开入口，"
                f"确认它对标准库/外部包 `{external_head}` 的调用与失败返回边界。"
            )
        else:
            step2 = (
                f"2. 再读 `{big['name']}` 的 {source_model.public_api_count(big)} 个公开入口，"
                "确认它的参数约束、返回值与失败边界。"
            )
    steps = [
        f"1. 先读 `{first_pkg}` 的包入口说明与 `{big['name']}`，建立第{cn}章的职责边界。",
        step2,
    ]
    if len(pkgs_sorted) > 1:
        steps.append(
            f"3. 最后读 `{last_pkg}`（本章最小包，{last_lines:,} 行）的实现，关注容量与失败路径。"
        )
    else:
        steps.append(
            f"3. 最后按 {reference_brief.section_ref('api_coords', cn)} 的坐标表补读 "
            f"`{last_pkg}` 的其余实现，关注容量与失败路径。"
        )
    L += [
        f"## {cn}.{reading_no} 阅读路径",
        "",
        tpl("path_intro", "从 `{top}` 先读骨架类，再沿依赖下钻。", **facts),
        "",
        *steps,
        "",
    ]
    if cross_num and cross_name:
        L += [f"第{cn}章跨章衔接详见第{cross_num}章《{cross_name}》。", ""]

    if note := design_sections.shared_dependency_note(cn, ctx):
        return [*L, f"## {cn}.{deps_no} 依赖方向", "", note, ""], deps_no + 1
    dep_rows = []
    for pkg, info in pkgs_sorted:
        internal_deps = internal_dependencies(info)
        external_deps = external_dependencies(info)
        if not internal_deps and not external_deps:
            continue
        top_internal = ", ".join(f"`{d}`" for d, _n in list(internal_deps.items())[:4]) or "—"
        top_external = ", ".join(f"`{d}`" for d, _n in list(external_deps.items())[:4]) or "—"
        dep_rows.append([f"`{pkg}`", top_internal, top_external])
    if dep_rows:
        L += [f"## {cn}.{deps_no} 依赖方向", ""]
        L += _gen(
            "deps",
            [
                (
                    f"下表把第{cn}章所在包的项目内包依赖与标准库/第三方导入分开列出："
                    "项目内依赖参与反向依赖与改动传播判断，外部导入只说明运行依赖；"
                    "括号内数字为 import 出现次数。"
                ),
                "",
                *_table(["包", "项目内依赖（前 4）", "外部依赖（前 4，标准库/第三方）"], dep_rows),
            ],
        )
        cn_tradeoff = deps_no + 1
    else:
        cn_tradeoff = deps_no
    return L, cn_tradeoff


def _source_excerpt(cls: dict, limit: int = 60) -> str:
    """A complete source excerpt around one unit/method, for a walkthrough draft."""
    return design_sections.source_excerpt(cls, limit=limit)


def _ranked_packages(packages: dict) -> list[tuple[str, dict]]:
    """Chapter packages in source-model order, most important first."""
    order = {
        node["name"]: float(node["importance"])
        for node in source_model.chapter_candidates(packages)
    }
    return sorted(
        packages.items(),
        key=lambda kv: (-order.get(kv[0], 0.0), -int(kv[1].get("lines") or 0), kv[0]),
    )


def _walkthrough_paragraphs(cn: int, pkgs_sorted: list) -> list[str]:
    """Per-class walkthrough paragraphs grounded in a complete source excerpt."""
    return design_sections.walkthrough_paragraphs(
        cn,
        pkgs_sorted,
        enabled=prose_enabled(),
        prose_fn=prose,
        excerpt_fn=_source_excerpt,
        limit=int(_generation().get("max_walkthrough_units", 6)),
    )


def _deep_dive_sections(
    cn: int, ctx: dict, cn_tradeoff: int, *, number: int | None = None
) -> list[str]:
    """Deep reading: evidence numbers plus unit-covered source walkthroughs."""
    facts = ctx["facts"]
    top_info = ctx["top_info"]
    big = ctx["big"]
    dep_head = ctx["dep_head"]
    total_lines = ctx["total_lines"]
    pkgs_sorted = ctx["pkgs_sorted"]
    internal = internal_dependencies(top_info)
    external = external_dependencies(top_info)
    heading_no = cn_tradeoff + 2 if number is None else int(number)
    api_ref = reference_brief.section_ref("api_coords", cn)
    L: list[str] = []
    share = round(100 * top_info.get("lines", 0) / max(1, total_lines))
    L += [f"## {cn}.{heading_no} 深读要点", ""]
    deep_items = _templates().get("deep_dive")
    if not isinstance(deep_items, list):
        deep_items = [
            "- `{top}` 占本章 {share}% 的包实现行数，公开单元 {units} 个；坐标见 {api_ref}。",
            "- 项目内依赖 {deps} 个、外部/标准库导入 {external} 个；反向依赖只按项目内包图统计。",
            "- 主单元 `{big}` 有 {methods} 个公开入口、调用关联 {degree} 条。",
        ]
    prefix = _pkg_prefix()
    scope = f" `{prefix}` " if prefix != "unknown" else "外部依赖"
    for item in deep_items:
        deep = {
            "num": facts["num"],
            "top": facts["top"],
            "share": share,
            "deps": len(internal),
            "external": len(external),
            "units": sum(
                1
                for unit in (top_info.get("key_classes") or [])
                if isinstance(unit, dict)
                and source_model.is_substantive_unit(unit)
                and unit.get("public") is not False
            ),
            "dep": dep_head,
            "big": big["name"],
            "methods": source_model.public_api_count(big),
            "degree": big.get("call_degree", 0),
            "files": top_info.get("files", 0),
            "prefix": prefix if prefix != "unknown" else "外部依赖",
            "scope": scope,
            "api_ref": api_ref,
        }
        line = str(item)
        with contextlib.suppress(KeyError, IndexError):
            line = line.format(**deep)  # a template naming a fact it was not given stays literal
        L += [line]
    limit = int(_generation().get("max_walkthrough_units", 6))
    walkthrough = _walkthrough_paragraphs(cn, pkgs_sorted)
    candidates = design_sections._ranked_walkthrough_units(pkgs_sorted)
    head = candidates[0] if candidates else None
    if not walkthrough:
        walkthrough = design_sections.deterministic_walkthroughs(cn, pkgs_sorted, limit=limit)
    elif head is not None:
        head_name = str(head[1].get("name") or "")
        if head_name and not any(head_name in paragraph for paragraph in walkthrough):
            fallback = design_sections.deterministic_unit_paragraph(head[1], package=str(head[0]))
            if fallback:
                walkthrough = [fallback, *walkthrough]
    if walkthrough:
        L += ["", f"### {cn}.{heading_no}.1 源码精读", ""]
        for paragraph in walkthrough:
            L += [paragraph, ""]
    else:
        L += [""]
    L += design_sections.core_mechanism_section(cn, heading_no, _evidence_for(ctx))
    if design_sections._excerpt_limit() > 0 and candidates:
        extras = design_sections._excerpt_lines(
            cn, heading_no, 3, [unit for _pkg, unit in candidates], ctx=ctx
        )
        if extras:
            L += ["", *extras]
    return L


def _summary_sections(cn: int, packages: dict, ctx: dict, cn_summary: int) -> list[str]:
    """Chapter summary and exercise block."""
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    total_lines = ctx["total_lines"]
    pkgs_sorted = ctx["pkgs_sorted"]
    big = ctx["big"]
    internal = internal_dependencies(top_info)
    external = external_dependencies(top_info)
    L: list[str] = []
    scope_lines = sum(int((info or {}).get("selected_lines") or 0) for info in packages.values())
    selected = f"（本章覆盖单元约 {scope_lines:,} 行）" if scope_lines > 0 else ""
    summary_line = prose(
        "summary",
        f"本章覆盖 {len(packages)} 个包、{total_lines:,} 行{selected}，主干为 `{top_pkg}`。",
        pkgs=len(packages),
        lines=f"{total_lines:,}",
        top=top_pkg,
    )
    api_ref = reference_brief.section_ref("api_coords", cn)
    types_ref = reference_brief.section_ref("core_types", cn)
    big_name = str(big.get("name") or "")
    api_count = source_model.public_api_count(big) if big_name else 0
    trunk = (
        f"`{big_name}`（{api_count} 个公开入口）"
        if api_count
        else (f"内部协作单元 `{big_name}`（无公开入口）" if big_name else "本章公开入口")
    )
    L += [
        f"## {cn}.{cn_summary} 本章小结",
        "",
        summary_line,
        (
            f"规模上，`{top_pkg}` 的 {top_info.get('files', 0)} 个生产文件与 {trunk} 构成主干，"
            f"记录项目内依赖 {len(internal)} 个、标准库/第三方导入 {len(external)} 个。"
        ),
        f"- 关键入口与源码坐标见 {api_ref}。",
        f"- 职责描述取自源码注释；未注释的单元在 {types_ref} 表格中标为 —。",
        "",
    ]

    L += [f"## {cn}.{cn_summary + 1} 延伸思考", ""]
    L += exercise_block(cn, pkgs_sorted)
    return L


def _ordered_chapters(table: dict[str, list[tuple[int, str]]]) -> list[tuple[int, str]]:
    """Every chapter H1 in reading order, across all chapter files."""
    return sorted((pair for spec in table.values() for pair in spec), key=lambda pair: pair[0])


def _cross_target(chapters: list[tuple[int, str]], num: int) -> tuple[str, str] | None:
    """Next real chapter after ``num``, or the previous one at the end of the book.

    A single-chapter book has no other chapter to point at, so the caller omits the
    link rather than naming a number that does not exist.
    """
    for index, (number, _title) in enumerate(chapters):
        if number != num:
            continue
        if index + 1 < len(chapters):
            nxt, nxt_title = chapters[index + 1]
            return str(nxt), _space(nxt_title)
        if index > 0:
            prev, prev_title = chapters[index - 1]
            return str(prev), _space(prev_title)
        return None
    return None


GLOSSARY_REF_DEFAULT = "> **术语参考**: 第{num}章涉及的专业术语详见书末[术语表](back/glossary.md)。"


def render_chapter(
    ch: dict,
    table: dict | None = None,
    overview: dict | None = None,
    seen: set[str] | None = None,
) -> str:
    """Render one chapter; `table` is the book's chapter table (read when not given).

    ``seen`` lets a caller share sentence keys across chapters so generated boilerplate
    is not repeated in the next chapter; a standalone render starts with a fresh set.
    """
    name = ch["file"]
    full_table = _spec_table() if table is None else table
    spec = full_table.get(name)
    if not spec:
        return ""
    chapters = _ordered_chapters(full_table)
    packages = ch["packages"]
    items = _ranked_packages(packages)
    out: list[str] = []
    for idx, (num, title) in enumerate(spec):
        title = _space(title)
        # split packages across the chapter numbers in a combined file
        if len(spec) == 1:
            subset = dict(items)
        else:
            chunk = (len(items) + len(spec) - 1) // len(spec)
            subset = dict(items[idx * chunk : (idx + 1) * chunk]) or dict(items)
        cross = _cross_target(chapters, num) or ("", "")
        out += [f"# 第{num}章 {title}", ""]
        if idx == 0:
            lead = prose(
                "lead",
                (
                    f"> **本章导读**：第{num}章围绕《{title}》的机制与边界展开，覆盖 "
                    f"{len(packages)} 个包、{ch['source_lines']:,} 行实现；"
                    "读完应能说清主要机制如何调用、边界在哪里。"
                ),
                pkgs=len(packages),
                lines=f"{ch['source_lines']:,}",
                title=title,
            )
            if not lead.startswith(">"):
                lead = f"> **本章导读**：{lead.lstrip('- ')}"
            out += [
                lead,
                "",
                tpl("glossary_ref_chapter", GLOSSARY_REF_DEFAULT, num=num),
                "",
            ]
            out += lead_sections.goals_block(subset, tpl=tpl, num=num)
            out += lead_sections.source_fence(subset, tpl=tpl, seen=seen)
        out += _sections(
            num,
            title,
            subset,
            cross,
            ch.get("invariant_words") or (),
            name,
            overview=overview,
            seen=seen,
        )
    from lib import _prose_dedupe  # noqa: PLC0415 - keeps the module import graph one-way

    return "\n".join(_prose_dedupe.dedupe_markdown_lines(out, seen=seen))


def _cross_title(spec: list, num: int) -> str:
    for n, t in spec:
        if n == num:
            return t
    return spec[0][1]


def info_dep_count(info: dict) -> int:
    """Number of distinct project packages this package imports."""
    return len(internal_dependencies(info))


def glossary_terms_for_chapter(cn: int) -> list[str]:
    """Glossary terms whose entry cites this chapter number."""
    return lead_sections.glossary_terms_for_chapter(cn)


def _glossary_hits(packages: dict) -> list[str]:
    """Glossary terms that occur in this chapter's package/class summaries."""
    return lead_sections.glossary_hits(packages)


def _space(text: str) -> str:
    """Normalise CJK/Latin spacing in prose; tables and fences stay untouched."""
    return lead_sections.space_text(text)
