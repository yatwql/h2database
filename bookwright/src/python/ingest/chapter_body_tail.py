"""Deep-dive and summary section builders extracted from chapter_body."""

from __future__ import annotations

import contextlib

from ingest import (
    chapter_sections,
    design_fallbacks,
    design_sections,
    reference_brief,
    source_model,
)
from lib._lazy import config as _config


def pkg_prefix() -> str:
    """The source package prefix this book declares."""
    return _config.SOURCES.get("package_prefix") or "unknown"


def generation() -> dict:
    """Generation limits from the policy, read when asked."""
    return _config.POLICY.get("generation", {})


def templates() -> dict:
    """Prose templates, read when asked."""
    return _config.templates()


def figure_width() -> int:
    """Display-column budget for generated diagrams (`ascii_max_cols`)."""
    try:
        return int(_config.THRESHOLDS.get("ascii_max_cols", 100))
    except (TypeError, ValueError):
        return 100


def _deep_dive_lines(
    mod,
    facts: dict,
    top_info: dict,
    big: dict,
    dep_head: str,
    share: int,
    internal: dict,
    external: dict,
    api_ref: str,
) -> list[str]:
    items = mod._templates().get("deep_dive")
    if not isinstance(items, list):
        items = [
            "- `{top}` 占本章 {share}% 的包实现行数，公开单元 {units} 个；坐标见 {api_ref}。",
            "- 项目内依赖 {deps} 个、外部/标准库导入 {external} 个；反向依赖只按项目内包图统计。",
            "- 主单元 `{big}` 有 {methods} 个公开入口、调用关联 {degree} 条。",
        ]
    prefix = mod._pkg_prefix()
    scope = f" `{prefix}` " if prefix != "unknown" else "外部依赖"
    units = sum(
        1
        for u in (top_info.get("key_classes") or [])
        if isinstance(u, dict)
        and source_model.is_substantive_unit(u)
        and u.get("public") is not False
    )
    deep = {
        "num": facts["num"],
        "top": facts["top"],
        "share": share,
        "deps": len(internal),
        "external": len(external),
        "units": units,
        "dep": dep_head,
        "big": big["name"],
        "methods": source_model.public_api_count(big),
        "degree": big.get("call_degree", 0),
        "files": top_info.get("files", 0),
        "prefix": prefix if prefix != "unknown" else "外部依赖",
        "scope": scope,
        "api_ref": api_ref,
    }
    out: list[str] = []
    for item in items:
        line = str(item)
        with contextlib.suppress(KeyError, IndexError):
            line = line.format(**deep)
        out.append(line)
    return out


def _deep_dive_sections(
    cn: int, ctx: dict, cn_tradeoff: int, *, number: int | None = None, mod=None
) -> list[str]:
    """Deep reading: evidence numbers plus unit-covered source walkthroughs."""
    if mod is None:
        from ingest import chapter_body as mod  # noqa: PLC0415
    facts = ctx["facts"]
    top_info = ctx["top_info"]
    big = ctx["big"]
    dep_head = ctx["dep_head"]
    total_lines = ctx["total_lines"]
    pkgs_sorted = ctx["pkgs_sorted"]
    internal = chapter_sections.internal_dependencies(top_info)
    external = chapter_sections.external_dependencies(top_info)
    heading_no = cn_tradeoff + 2 if number is None else int(number)
    api_ref = reference_brief.section_ref("api_coords", cn)
    L: list[str] = []
    share = round(100 * top_info.get("lines", 0) / max(1, total_lines))
    L += [f"## {cn}.{heading_no} 深读要点", ""]
    L += _deep_dive_lines(mod, facts, top_info, big, dep_head, share, internal, external, api_ref)
    limit = int(mod._generation().get("max_walkthrough_units", 6))
    walkthrough = mod._walkthrough_paragraphs(cn, pkgs_sorted)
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
    index = 1
    if walkthrough:
        L += ["", f"### {cn}.{heading_no}.{index} 源码精读", ""]
        index += 1
        for paragraph in walkthrough:
            L += [paragraph, ""]
    else:
        L += [""]
    core = design_sections.core_mechanism_section(
        cn, heading_no, mod._evidence_for(ctx), sub_index=index
    )
    if core:
        L += core
        index += 1
    if design_sections._excerpt_limit() > 0 and candidates:
        extras = design_sections._excerpt_lines(
            cn, heading_no, index, [unit for _pkg, unit in candidates], ctx=ctx
        )
        if extras:
            L += ["", *extras]
    return L


def _summary_sections(
    cn: int, packages: dict, ctx: dict, cn_summary: int, *, mod=None
) -> list[str]:
    """Chapter summary and exercise block."""
    if mod is None:
        from ingest import chapter_body as mod  # noqa: PLC0415
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    total_lines = ctx["total_lines"]
    pkgs_sorted = ctx["pkgs_sorted"]
    big = ctx["big"]
    big_name = str(big.get("name") or "")
    internal = chapter_sections.internal_dependencies(top_info)
    external = chapter_sections.external_dependencies(top_info)
    L: list[str] = []
    scope = source_model.chapter_scope(packages)
    evidence = mod._evidence_for(ctx) if hasattr(mod, "_evidence_for") else {}
    unit_names = [
        str(unit.get("name") or "")
        for unit in (evidence.get("units") or [])
        if isinstance(unit, dict) and unit.get("name")
    ]
    if not unit_names and big_name:
        unit_names = [big_name]
    if scope["scoped"]:
        coverage_sentence = (
            f"本章覆盖 {scope['packages']} 个包中的 {scope['units']} 个核心单元"
            f"（{scope['files']} 个文件、{scope['lines']:,} 行），主干为 `{top_pkg}`。"
        )
    else:
        coverage_sentence = (
            f"本章覆盖 {len(packages)} 个包、{total_lines:,} 行，主干为 `{top_pkg}`。"
        )
    unit_bits = []
    for unit in (evidence.get("units") or [])[:3]:
        if not isinstance(unit, dict):
            continue
        name = str(unit.get("name") or "")
        if not name:
            continue
        entries = int(unit.get("public_api") or 0)
        kind = str(unit.get("kind") or "unit")
        if entries:
            unit_bits.append(f"`{name}`（{kind}，{entries} 个公开入口）")
        else:
            unit_bits.append(f"`{name}`（包内{kind}，无公开入口）")
    mechanisms = [m for m in (evidence.get("mechanisms") or []) if isinstance(m, dict)]
    mechanism_name = str(mechanisms[0].get("entry") or "") if mechanisms else ""
    mechanism_anchor = str(mechanisms[0].get("entry_anchor") or "") if mechanisms else ""
    topic_bits = [coverage_sentence.rstrip("。")]
    if unit_bits:
        topic_bits.append("核心单元包括 " + "、".join(unit_bits[:3]))
    if mechanism_name:
        where = f"（`{mechanism_anchor}`）" if mechanism_anchor else ""
        topic_bits.append(f"主路径围绕机制 `{mechanism_name}`{where} 展开")
    summary_fallback = "；".join(topic_bits) + "。"
    summary_line = mod.prose(
        "summary",
        summary_fallback,
        pkgs=len(packages),
        lines=f"{scope['lines']:,}",
        top=top_pkg,
        chapter=str(ctx.get("chapter_title") or f"第{cn}章"),
        units="、".join(unit_names[:4]) or str(top_pkg),
        symbols="、".join(evidence.get("symbols") or unit_names[:4]),
        anchors="、".join(evidence.get("anchors") or []),
        foreign_symbols=design_fallbacks._foreign_symbols(ctx),
        required_facts="、".join(unit_names[:2]),
    )
    api_ref = reference_brief.section_ref("api_coords", cn)
    types_ref = reference_brief.section_ref("core_types", cn)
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
            f"规模上，所属包 `{top_pkg}` 共 {top_info.get('files', 0)} 个生产文件、"
            f"{total_lines:,} 行，与 {trunk} 构成本章主干范围；"
            f"记录项目内依赖 {len(internal)} 个、标准库/第三方导入 {len(external)} 个。"
        ),
        f"- 关键入口与源码坐标见 {api_ref}；本章记录不变量 {len(evidence.get('invariants') or [])} 条、"
        f"失败入口 {len(evidence.get('failures') or [])} 条。",
        f"- 单元规模与源码注释职责在 {types_ref} 表格列出。",
        "",
    ]

    L += [f"## {cn}.{cn_summary + 1} 延伸思考", ""]
    L += chapter_sections.exercise_block(cn, pkgs_sorted)
    return L
