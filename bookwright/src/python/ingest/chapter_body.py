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
from appendix import TYPE_EMOJI
from factblocks import mark_block as _gen
from ingest import architecture, design_sections, lead_sections, overview_sections, source_model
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


ASPECTS = ("性能与规模", "并发与一致性", "扩展与兼容", "演化与版本")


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


def _sections(
    cn: int,
    title: str,
    packages: dict,
    cross: tuple[str, str],
    invariant_words: tuple[str, ...] = (),
    source_name: str = "",
    overview: dict | None = None,
) -> list[str]:
    """Render the body sections for one chapter number.

    The numbers every section quotes are computed once in `_chapter_context`;
    the body is then assembled section group by section group, so each helper
    reads the same facts the previous group printed instead of deriving them
    again.

    `invariant_words` is the word list the adapter's comment scan matched; the
    invariant block quotes it, and it is empty for a language that records no comment
    invariants.
    """
    pkgs_sorted = _ranked_packages(packages)
    total_lines = sum(p["lines"] for p in packages.values()) or 1
    cross_num, cross_name = cross
    ctx = _chapter_context(cn, packages, pkgs_sorted, total_lines, invariant_words, source_name)
    ctx["cross"] = cross
    ctx["chapter_title"] = title
    ctx["chapter_file"] = source_name
    ctx["overview"] = overview
    out = _map_sections(cn, packages, ctx)
    out += _api_sections(cn, ctx)
    out += risk_sections(cn, ctx, table=_table, mark=_gen, cap=MAX_TABLE_ROWS)
    reading, cn_tradeoff = _reading_sections(cn, cross_num, cross_name, ctx)
    out += reading
    overview_lines = _overview_sections(cn, ctx, cn_tradeoff)
    if overview_lines:
        out += overview_lines
        cn_tradeoff += 1
    out += _tradeoff_sections(cn, ctx, cn_tradeoff)
    out += _deep_dive_sections(cn, ctx, cn_tradeoff)
    next_no = cn_tradeoff + 3
    design = _design_sections(cn, ctx, next_no)
    if design:
        out += design
        next_no += 1
    longform = _longform_sections(cn, ctx, next_no)
    if longform:
        out += longform
        next_no += 2
    terms, next_no = lead_sections.term_sections(
        cn, packages, next_no, hits=_glossary_hits, cited=glossary_terms_for_chapter, tpl=tpl
    )
    out += terms
    out += _summary_sections(cn, packages, ctx, next_no)
    out += _aspect_sections(cn, ctx, next_no)
    out += _checklist_sections(cn, packages, ctx, next_no)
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
    big = big_units[0] if big_units else {"name": "—", "lines": 0, "public_methods": 0, "api": []}
    deps_map = top_info.get("depends_on") or {}
    dep_head = next(iter(deps_map), "—")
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
    }
    facts_intro = {
        "num": cn,
        "pkgs": len(packages),
        "lines": f"{total_lines:,}",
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


def _map_sections(cn: int, packages: dict, ctx: dict) -> list[str]:
    """§1 module map and §2 core types: what the chapter is made of."""
    facts = ctx["facts"]
    facts_intro = ctx["facts_intro"]
    pkgs_sorted = ctx["pkgs_sorted"]
    if not packages:
        return [
            f"## {cn}.1 模块版图",
            "",
            *_gen("packages", ["本章暂无源码包可列出。"]),
            f"## {cn}.2 核心类型",
            "",
            "本章暂无公开类型可列出。",
        ]
    L: list[str] = []
    L += [
        f"## {cn}.1 模块版图",
        "",
        tpl("map_intro", "本章覆盖 {pkgs} 个包、{lines} 行实现。", **facts_intro),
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
        rest = ", ".join(f"`{p}`" for p, _ in pkgs_sorted[keep:])
        map_lines += [f"其余 {len(pkgs_sorted) - keep} 个包规模较小：{rest}。", ""]
    L += _gen("packages", map_lines)
    L += _figure_section(
        cn,
        ctx,
        architecture.architecture_figure(packages, width=_figure_width()),
        "architecture-map",
        "architecture_intro",
    )

    single = len(packages) == 1
    fallback = (
        "下表列出 `{top}` 的前 {take} 个类型，按规模降序。"
        if single
        else "每个包取规模最大的若干类型，列出规模、公开方法数与自述职责。"
    )
    L += [
        f"## {cn}.2 核心类型",
        "",
        tpl("types_intro_single" if single else "types_intro", fallback, **facts),
        "",
    ]
    for idx, (pkg, info) in enumerate(pkgs_sorted, start=1):
        if not info["key_classes"]:
            continue
        classes = info["key_classes"][: int(_generation().get("max_classes_per_package", 6))]
        L += [f"### {cn}.2.{idx} `{pkg}`", "", lead_sections.type_narrative(pkg, classes), ""]
        L += _gen(
            f"types-{idx}",
            _table(
                ["类型", "行数", "公开方法", "职责"],
                [
                    [
                        f"`{c['name']}`",
                        f"{c['lines']:,}",
                        f"{c['public_methods']}",
                        c["summary"] or UNKNOWN_CELL,
                    ]
                    for c in classes
                ],
            ),
        )
    L += _figure_section(
        cn,
        ctx,
        architecture.data_model_figure(packages, width=_figure_width()),
        "data-model",
        "data_model_intro",
    )
    return L


def _api_sections(cn: int, ctx: dict) -> list[str]:
    """§3 entries and coordinates; the assembly lives in `ingest/api_sections`."""
    return api_section(
        cn, ctx, tpl=tpl, table=_table, mark=_gen, dep_count=info_dep_count, max_rows=MAX_TABLE_ROWS
    )


def _reading_sections(cn: int, cross_num: str, cross_name: str, ctx: dict) -> tuple[list[str], int]:
    """§4 reading path and §5 dependency direction; also picks the trade-off number.

    The trade-off heading number depends on whether a dependency table was
    printed, so it leaves here as the second return value.
    """
    facts = ctx["facts"]
    top_pkg = ctx["top_pkg"]
    big = ctx["big"]
    dep_head = ctx["dep_head"]
    pkgs_sorted = ctx["pkgs_sorted"]
    L: list[str] = []
    # A chapter can map to no package at all (an empty or front-matter-only
    # outline); the reading path then falls back to the placeholders instead of
    # indexing an empty list.
    first_pkg = pkgs_sorted[0][0] if pkgs_sorted else top_pkg
    last_pkg = pkgs_sorted[-1][0] if pkgs_sorted else top_pkg
    last_lines = pkgs_sorted[-1][1].get("lines", 0) if pkgs_sorted else 0
    steps = [
        f"1. 先读 `{first_pkg}` 的包入口说明与 `{big['name']}`，建立第{cn}章的职责边界。",
        (
            f"2. 再读 `{big['name']}` 的 {big.get('public_methods', 0)} 个公开入口，"
            f"确认它对 `{dep_head}` 的调用方向与加锁方式。"
        ),
    ]
    if len(pkgs_sorted) > 1:
        steps.append(
            f"3. 最后读 `{last_pkg}`（本章最小包，{last_lines:,} 行）的实现，关注容量与失败路径。"
        )
    else:
        steps.append(
            f"3. 最后按 §{cn}.3 的坐标表补读 `{last_pkg}` 的其余实现，关注容量与失败路径。"
        )
    L += [
        f"## {cn}.4 阅读路径",
        "",
        tpl("path_intro", "从 `{top}` 先读骨架类，再沿依赖下钻。", **facts),
        "",
        *steps,
        "",
    ]
    if cross_num and cross_name:
        L += [f"跨章衔接详见第{cross_num}章《{cross_name}》。", ""]
    L += _figure_section(
        cn,
        ctx,
        architecture.call_flow_figure(ctx.get("packages") or {}, width=_figure_width()),
        "call-flow",
        "flow_intro",
    )

    dep_rows = []
    for pkg, info in pkgs_sorted:
        deps = info.get("depends_on") or {}
        if not deps:
            continue
        top = ", ".join(f"`{d}`" for d, _n in list(deps.items())[:4])
        dep_rows.append([f"`{pkg}`", top])
    if dep_rows:
        L += [f"## {cn}.5 依赖方向", ""]
        L += _gen(
            "deps",
            [
                (
                    "下表按源码中的 `import` 统计给出包间依赖，规模即耦合强度；"
                    "重构时优先看右侧出现频次最高的包。"
                ),
                "",
                *_table(["包", "依赖（前 4）"], dep_rows),
            ],
        )
        cn_tradeoff = 6
    else:
        cn_tradeoff = 5
    return L, cn_tradeoff


def _dependency_label() -> str:
    """How prose names dependencies when the book declares no package prefix."""
    prefix = _pkg_prefix()
    return f" `{prefix}`" if prefix != "unknown" else "外部"


def _misreading_items(ctx: dict) -> list[str]:
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    second_pkg = ctx["second_pkg"]
    second_info = ctx["second_info"]
    big = ctx["big"]
    items = [
        (
            f"- **误区**：把 `{top_pkg}` 的行数当作复杂度上限。\n"
            f"  **为什么**：`{big['name']}` 之外还有 {max(0, top_info['files'] - 1)} 个文件，"
            "其中多为类型族与样板，行数与理解成本不是一回事。"
        ),
        "",
        (
            f"- **误区**：只读 `{big['name']}` 的签名就能判断它的用法。\n"
            "  **为什么**：真正的约束写在调用方的加锁顺序里，签名看不出先后。"
        ),
        "",
    ]
    if len(ctx["pkgs_sorted"]) > 1:
        items += [
            (
                f"- **误区**：`{top_pkg}` 与 `{second_pkg}` 可以互换。\n"
                f"  **为什么**：前者 {top_info['files']} 个文件、后者 {second_info['files']} 个，"
                "扩展点分布不同，替换会打散边界。"
            ),
            "",
        ]
    return items


def _tradeoff_sections(cn: int, ctx: dict, cn_tradeoff: int) -> list[str]:
    """Design trade-offs and the misreading they invite."""
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    second_pkg = ctx["second_pkg"]
    second_info = ctx["second_info"]
    big = ctx["big"]
    dep_head = ctx["dep_head"]
    pkgs_sorted = ctx["pkgs_sorted"]
    decl_count = info_dep_count(top_info)
    L: list[str] = []
    L += [
        f"## {cn}.{cn_tradeoff} 设计权衡",
        "",
        (
            f"`{top_pkg}` 有 {top_info['files']} 个文件、{top_info['lines']:,} 行。"
            f"平均每文件 {top_info['lines'] // max(1, top_info['files']):,} 行。"
        ),
        "",
        (
            f"其中 `{big['name']}` 独占 {big['lines']:,} 行，"
            f"{big['public_methods']} 个公开方法。规模集中，风险也集中。"
        ),
        "",
        (
            f"它对外声明 {decl_count} 个{_dependency_label()}"
            f"依赖，最重的是 `{dep_head}`。依赖越集中，越说明它是被复用的底座。"
        ),
        "",
    ]
    if len(pkgs_sorted) > 1:
        L += [
            (
                f"与 `{second_pkg}`（{second_info['lines']:,} 行）的分工是本章最该记住的边界。"
                "前者偏实现，后者偏编排。合并会打散扩展点。"
            ),
            "",
        ]
    L += [f"## {cn}.{cn_tradeoff + 1} 常见误区", "", *_misreading_items(ctx)]
    return L


def _source_excerpt(cls: dict, limit: int = 60) -> str:
    """A bounded source excerpt around one class declaration, for a walkthrough draft."""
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


def _walkthrough_candidates(pkgs_sorted: list) -> list[tuple[str, dict]]:
    """(package, unit) pairs ordered by source-model importance across the chapter."""
    return design_sections._ranked_walkthrough_units(pkgs_sorted)


def _walkthrough_paragraphs(cn: int, pkgs_sorted: list) -> list[str]:
    """Per-class LLM walkthrough paragraphs grounded in a source excerpt."""
    return design_sections.walkthrough_paragraphs(
        cn,
        pkgs_sorted,
        enabled=prose_enabled(),
        prose_fn=prose,
        excerpt_fn=_source_excerpt,
        limit=int(_generation().get("max_walkthrough_units", 6)),
    )


def _deep_dive_sections(cn: int, ctx: dict, cn_tradeoff: int) -> list[str]:
    """§N deep reading: the numbers a reader should carry into the chapter."""
    facts = ctx["facts"]
    top_info = ctx["top_info"]
    big = ctx["big"]
    dep_head = ctx["dep_head"]
    total_lines = ctx["total_lines"]
    L: list[str] = []
    share = round(100 * top_info.get("lines", 0) / max(1, total_lines))
    L += [f"## {cn}.{cn_tradeoff + 2} 深读要点", ""]
    deep_items = _templates().get("deep_dive")
    if not isinstance(deep_items, list):
        deep_items = [
            "- 第{num}章里 `{top}` 占本章 {share}% 的实现行数。",
            "- 第{num}章 `{top}` 依赖 {deps} 个{scope}包，`{dep}` 最频繁。",
            "- 第{num}章主干 `{big}` 有 {methods} 个公开方法。",
        ]
    prefix = _pkg_prefix()
    scope = f" `{prefix}` " if prefix != "unknown" else "外部依赖"
    for item in deep_items:
        deep = {
            "num": facts["num"],
            "top": facts["top"],
            "share": share,
            "deps": info_dep_count(top_info),
            "dep": dep_head,
            "big": big["name"],
            "methods": big.get("public_methods", 0),
            "prefix": prefix if prefix != "unknown" else "外部依赖",
            "scope": scope,
        }
        line = str(item)
        with contextlib.suppress(KeyError, IndexError):
            line = line.format(**deep)  # a template naming a fact it was not given stays literal
        L += [line]
    walkthrough = _walkthrough_paragraphs(cn, ctx["pkgs_sorted"])
    if walkthrough:
        L += ["", f"### {cn}.{cn_tradeoff + 2}.1 源码精读", ""]
        for paragraph in walkthrough:
            L += [paragraph, ""]
    else:
        L += [""]
    return L


def _summary_sections(cn: int, packages: dict, ctx: dict, cn_summary: int) -> list[str]:
    """Chapter summary and exercise block."""
    top_pkg = ctx["top_pkg"]
    total_lines = ctx["total_lines"]
    pkgs_sorted = ctx["pkgs_sorted"]
    L: list[str] = []
    summary_line = prose(
        "summary",
        f"- 本章覆盖 {len(packages)} 个包、{total_lines:,} 行，主干为 `{top_pkg}`。",
        pkgs=len(packages),
        lines=f"{total_lines:,}",
        top=top_pkg,
    )
    L += [
        f"## {cn}.{cn_summary} 本章小结",
        "",
        summary_line,
        (
            f"回看全章，`{top_pkg}` 的 {len(pkgs_sorted)} 个包、{total_lines:,} 行实现由"
            f" `{ctx['big']['name']}` 牵头串联；把公开入口、调用路径与失败边界放在同一张图上，"
            "才能判断改动会向哪一层扩散。"
        ),
        f"- 关键入口与源码坐标见 §{cn}.3。",
        "- 职责优先取自注释，注释缺失处需结合调用点归纳。",
        "",
    ]

    L += [f"## {cn}.{cn_summary + 1} 延伸思考", ""]
    L += exercise_block(cn, pkgs_sorted)
    return L


def _aspect_sections(cn: int, ctx: dict, cn_summary: int) -> list[str]:
    """§N the per-chapter angle, plus the dependency detail behind it."""
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    second_pkg = ctx["second_pkg"]
    second_info = ctx["second_info"]
    big = ctx["big"]
    dep_head = ctx["dep_head"]
    pkgs_sorted = ctx["pkgs_sorted"]
    L: list[str] = []
    aspect = ASPECTS[cn % len(ASPECTS)]
    L += [
        f"## {cn}.{cn_summary + 2} 本章视角：{aspect}",
        "",
        (
            f"- 以「{aspect}」看 `{top_pkg}`：{top_info.get('files', 0)} 个文件、"
            f"{top_info.get('lines', 0):,} 行，本章只展开与{aspect}相关的入口。"
        ),
    ]
    if len(pkgs_sorted) > 1:
        L.append(
            f"- 对照 `{second_pkg}`（{second_info.get('lines', 0):,} 行）："
            f"两者的{aspect}策略不同，差异落在 "
            f"`{big['name']}` 的 {big.get('public_methods', 0)} 个公开方法里。"
        )
    L += [
        (
            f"- 若{aspect}假设被打破（{info_dep_count(top_info)} 个依赖变化），"
            f"最先受影响的调用链从 `{dep_head}` 进入。"
        ),
        "",
    ]

    dep_detail = []
    for pkg, info in pkgs_sorted:
        for target, count in list((info.get("depends_on") or {}).items())[:3]:
            dep_detail.append([f"`{pkg}`", f"`{target}`", str(count)])
    if dep_detail:
        L += [f"## {cn}.{cn_summary + 2}.1 依赖明细", ""]
        L += _gen(
            "dep-detail",
            [
                "按 `import` 出现次数排序，数值越大耦合越深，重构窗口越窄。",
                "",
                *_table(["来源包", "目标包", "次数"], dep_detail),
            ],
        )
    return L


def _checklist_sections(cn: int, packages: dict, ctx: dict, cn_summary: int) -> list[str]:
    """The reading checklist, the cross-index and the further-reading line."""
    top_pkg = ctx["top_pkg"]
    big = ctx["big"]
    cross_num, cross_name = ctx["cross"]
    L: list[str] = []
    checklist_items = int(_generation().get("checklist_items", 5))
    L += [
        f"## {cn}.{cn_summary + 2}.2 阅读检查清单",
        "",
        (f"本章给出 {checklist_items} 条自查项，逐条确认后再进入下一章。"),
        "",
        (
            f"读完本章，先自问两个问题。能否不看正文画出 `{top_pkg}` 的调用方向，"
            f"并说清 `{big['name']}` 的 {big.get('public_methods', 0)} 个公开入口分别落在哪条链上？"
            f"`{big['name']}` 是否涉及并发，依据是锁、可见性还是不可变？"
        ),
        "",
        (
            f"再进一步，能否用一个入口把 `{top_pkg}` 的调用链讲到落盘或返回，"
            "并指出其中一个可以被替换的扩展点？"
        ),
        "",
        (f"最后一条留给判断力：若 `{top_pkg}` 的注释与实现对不上，你信哪一边，为什么？"),
        "",
    ]

    cross_block = cross_index_block(cn, list(packages), cn_summary + 3)
    L += cross_block
    further = cn_summary + (4 if cross_block else 3)
    if cross_num and cross_name:
        reading_line = f"- 详见第{cross_num}章《{cross_name}》。"
    else:
        reading_line = "- 本书只有本章，暂无相邻章节可延伸。"
    L += [
        f"## {cn}.{further} 延展阅读",
        "",
        reading_line,
        "",
    ]
    return L


def exercise_block(cn: int, pkgs_sorted: list[tuple[str, dict]]) -> list[str]:
    """Four chapter-specific exercises derived from this chapter's own types."""
    items: list[str] = []
    picks = pkgs_sorted[:4] or [("—", {"key_classes": []})]
    stems = (
        "说明 {cls} 与 {cls2} 的分工差异。给出调用方向。",
        "{cls} 为什么独立成类型，而不是并入 {cls2}？",
        "以 {cls} 为入口，画出一次完整调用经过的包。",
        "只保留一个类型时，你留 {cls} 还是 {cls2}？说明代价。",
    )
    package_stems = (
        "以包 `{pkg}` 为入口，说明它的职责边界与依赖方向。",
        "包 `{pkg}` 没有独立类型或函数，这对全书结构意味着什么？",
        "从包 `{pkg}` 出发，列出它依赖与被依赖的包。",
        "若把包 `{pkg}` 合并进相邻包，会带来什么代价？",
    )
    for index in range(int(_generation().get("exercises_per_chapter", 4))):
        pkg, info = picks[index % len(picks)]
        classes = [c["name"] for c in info.get("key_classes") or []]
        if classes:
            cls = classes[0]
            cls2 = classes[1] if len(classes) > 1 else cls
            stem = stems[index % len(stems)].format(
                pkg=f"`{pkg}`", cls=f"`{cls}`", cls2=f"`{cls2}`"
            )
            hint = (
                f"> 提示：第{cn}章 §{cn}.2 的表格给出 `{cls}` 的规模与公开方法数，"
                "先按那一行定位再进源码。"
            )
        else:
            stem = package_stems[index % len(package_stems)].format(pkg=pkg)
            hint = f"> 提示：第{cn}章 §{cn}.2 的表格给出 `{pkg}` 的规模与职责，先按那一行定位再进源码。"
        emoji = TYPE_EMOJI[index % 3]
        stars = "★" * (index + 1)
        items += [
            f"**{index + 1}. {emoji}{stars} {stem}**",
            "",
            hint,
            f"> 回顾：§{cn}.2 核心类型",
            "",
        ]
    return items


def cross_index_block(cn: int, packages: list[str], nxt: int) -> list[str]:
    """Navigation table: each referenced package -> the chapter that owns it."""
    owners = _config.chapter_packages()
    chapter_titles = _config.chapter_titles()
    numbering = _config.chapter_numbering()
    owner_of: dict[str, tuple[int, str]] = {}
    for chapter, pkgs in owners.items():
        nums = numbering.get(chapter) or [0]
        names = chapter_titles.get(chapter) or [chapter]
        for package in pkgs:
            owner_of.setdefault(package.split("@", 1)[0], (nums[0], names[0]))
    rows = []
    for package in packages:
        owner = owner_of.get(package.split("@", 1)[0])
        if owner and owner[0] != cn:
            rows.append([f"`{package}`", f"第{owner[0]}章《{owner[1]}》"])
    if not rows:
        return []
    out = [f"## {cn}.{nxt} 跨章索引", ""]
    out += _gen(
        "cross-index",
        [
            "本章引用但不展开的包，按下面这张表跳到主责章节阅读。",
            "",
            *_table(["包", "主责章节"], rows),
        ],
    )
    return out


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
            return str(nxt), nxt_title
        if index > 0:
            prev, prev_title = chapters[index - 1]
            return str(prev), prev_title
        return None
    return None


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
                    "> **本章导读**：本章由源码清单汇总而成，覆盖 "
                    f"{len(packages)} 个包、{ch['source_lines']:,} 行实现；"
                    "读完应能说清这些包的职责边界与关键协作。"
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
                "> **术语参考**: 本章涉及的专业术语详见书末[术语表](back/glossary.md)。",
                "",
            ]
            out += lead_sections.goals_block(subset, tpl=tpl)

            out += lead_sections.source_fence(subset, tpl=tpl)
        out += _sections(
            num, title, subset, cross, ch.get("invariant_words") or (), name, overview=overview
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
    return len(info.get("depends_on") or {})


def glossary_terms_for_chapter(cn: int) -> list[str]:
    """Glossary terms whose entry cites this chapter number."""
    return lead_sections.glossary_terms_for_chapter(cn)


def _glossary_hits(packages: dict) -> list[str]:
    """Glossary terms that occur in this chapter's package/class summaries."""
    return lead_sections.glossary_hits(packages)


def _space(text: str) -> str:
    """Normalise CJK/Latin spacing in prose; tables and fences stay untouched."""
    return lead_sections.space_text(text)
