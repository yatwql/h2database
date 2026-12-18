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
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api_sections import api_section
from appendix import TYPE_EMOJI
from factblocks import mark_block as _gen
from ingest import lead_sections
from lib import _errors, _fsutil, _mdutil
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


# Set once, from the CLI: whether the lead-in and summary may be written by the LLM.
# Facts, coordinates, tables and exercises never are - they come from the inventory.
_USE_LLM = False
PROSE_LIMIT = 220


def set_request_llm(on: bool) -> None:
    """Record whether this run asked for LLM drafts."""
    global _USE_LLM
    _USE_LLM = on


def request_llm() -> bool:
    """Whether this run asked for LLM drafts."""
    return _USE_LLM


def prose_enabled() -> bool:
    """Whether prose generation is switched on for this run."""
    return bool(_USE_LLM or os.environ.get("BOOK_LLM_INGEST") == "1" or _config.llm_ingest_prose())


def prose(kind: str, fallback: str, enabled: bool | None = None, **facts) -> str:
    """One prose paragraph: deterministic by default, LLM-drafted on request.

    Only narrative sentences pass through here. The provider result is reduced
    to a single plain paragraph (no fences, headings or bullet marks) so it can
    never inject structure the gates rely on; any failure falls back to the
    deterministic text instead of breaking the ingest step.
    """
    if enabled is None:
        enabled = prose_enabled()
    if not enabled:
        return fallback
    try:
        # lazy: the offline path stays stdlib-only
        from lib import _llm, _llm_contract

        scenario = "chapter-draft" if kind in ("lead", "section") else "summary"
        prompt = _prose_prompt(kind, facts)
        text = _llm.complete(prompt, scenario=scenario)
    except Exception as exc:
        print(f"  [warn] LLM prose unavailable ({exc}); using deterministic text", file=sys.stderr)
        return fallback
    body: list[str] = []
    in_fence = False
    for line in (text or "").splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        stripped = line.strip(" #>*\t")
        if stripped:
            body.append(stripped)
    rules = _llm_contract.contract(kind)
    # the task's own budget, not a constant: a list task asks for more room than a
    # one-paragraph lead-in, and cutting it at the paragraph limit truncates mid-item
    limit = int(rules.get("max_chars") or PROSE_LIMIT)
    if rules.get("single_paragraph", True):
        cleaned = " ".join(item.lstrip("- ").strip() for item in body).replace("`", "")[:limit]
    else:
        # a list task keeps one item per line: flattening it would delete the very shape
        # the editorial profile counts, and no gate could tell the difference afterwards
        cleaned = "\n".join(f"- {item.lstrip('- ').strip()}" for item in body)[:limit]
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
    pkgs_sorted = sorted(packages.items(), key=lambda kv: -kv[1]["lines"])
    total_lines = sum(p["lines"] for p in packages.values()) or 1
    cross_num, cross_name = cross
    ctx = _chapter_context(cn, packages, pkgs_sorted, total_lines, invariant_words)
    ctx["cross"] = cross
    out = _map_sections(cn, packages, ctx)
    out += _api_sections(cn, ctx)
    out += risk_sections(cn, ctx, table=_table, mark=_gen, cap=MAX_TABLE_ROWS)
    reading, cn_tradeoff = _reading_sections(cn, cross_num, cross_name, ctx)
    out += reading
    out += _tradeoff_sections(cn, ctx, cn_tradeoff)
    out += _deep_dive_sections(cn, ctx, cn_tradeoff)
    next_no = cn_tradeoff + 3
    terms, next_no = lead_sections.term_sections(
        cn, packages, next_no, hits=_glossary_hits, cited=glossary_terms_for_chapter, tpl=tpl
    )
    out += terms
    knowledge = knowledge_block(cn, pkgs_sorted, next_no)
    if knowledge:
        out += knowledge
        next_no += 1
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
) -> dict:
    """The facts every section of this chapter body quotes."""
    top_pkg, top_info = (
        pkgs_sorted[0]
        if pkgs_sorted
        else ("—", {"lines": 0, "files": 0, "key_classes": [], "depends_on": {}})
    )
    second_pkg, second_info = pkgs_sorted[1] if len(pkgs_sorted) > 1 else (top_pkg, top_info)
    big = (
        top_info["key_classes"][0]
        if top_info.get("key_classes")
        else {"name": "—", "lines": 0, "public_methods": 0, "api": []}
    )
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
        "take": int(_generation().get("max_classes_per_package", 4)),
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


def _map_sections(cn: int, packages: dict, ctx: dict) -> list[str]:
    """§1 module map and §2 core types: what the chapter is made of."""
    facts = ctx["facts"]
    facts_intro = ctx["facts_intro"]
    pkgs_sorted = ctx["pkgs_sorted"]
    L: list[str] = []
    L += [
        f"## {cn}.1 模块版图",
        "",
        tpl("map_intro", "本章覆盖 {pkgs} 个包、{lines} 行实现。", **facts_intro),
        "",
    ]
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

    L += [
        f"## {cn}.2 核心类型",
        "",
        tpl("types_intro", "每个包取规模最大的若干类型，列出规模、公开方法数与自述职责。", **facts),
        "",
    ]
    for idx, (pkg, info) in enumerate(pkgs_sorted, start=1):
        if not info["key_classes"]:
            continue
        L += [f"### {cn}.2.{idx} `{pkg}`", ""]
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
                    for c in info["key_classes"][
                        : int(_generation().get("max_classes_per_package", 4))
                    ]
                ],
            ),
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
    L += [
        f"## {cn}.4 阅读路径",
        "",
        tpl("path_intro", "从 `{top}` 先读骨架类，再沿依赖下钻。", **facts),
        "",
        (f"1. 先读 `{first_pkg}` 的 package-info 与 `{big['name']}`，建立第{cn}章的职责边界。"),
        (
            f"2. 再读 `{big['name']}` 的 {big.get('public_methods', 0)} 个公开入口，"
            f"确认它对 `{dep_head}` 的调用方向与加锁方式。"
        ),
        (f"3. 最后读 `{last_pkg}`（本章最小包，{last_lines:,} 行）的实现，关注容量与失败路径。"),
        "",
        f"跨章衔接请对照第{cross_num}章《{cross_name}》。",
        "",
    ]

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


def _tradeoff_sections(cn: int, ctx: dict, cn_tradeoff: int) -> list[str]:
    """Design trade-offs and the misreading they invite."""
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    second_pkg = ctx["second_pkg"]
    second_info = ctx["second_info"]
    big = ctx["big"]
    dep_head = ctx["dep_head"]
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
            f"它对外声明 {info_dep_count(top_info)} 个 `{_pkg_prefix()}` 依赖，"
            f"最重的是 `{dep_head}`。依赖越集中，越说明它是被复用的底座。"
        ),
        "",
        (
            f"与 `{second_pkg}`（{second_info['lines']:,} 行）的分工是本章最该记住的边界。"
            "前者偏实现，后者偏编排。合并会打散扩展点。"
        ),
        "",
        f"## {cn}.{cn_tradeoff + 1} 常见误区",
        "",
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
        (
            f"- **误区**：`{top_pkg}` 与 `{second_pkg}` 可以互换。\n"
            f"  **为什么**：前者 {top_info['files']} 个文件、后者 {second_info['files']} 个，"
            "扩展点分布不同，替换会打散边界。"
        ),
        "",
    ]
    return L


def _source_excerpt(cls: dict, limit: int = 60) -> str:
    """A bounded source excerpt around one class declaration, for a walkthrough draft."""
    rel = str(cls.get("rel") or "")
    if not rel:
        return ""
    try:
        root = _config.source_tree("src_main")
    except Exception:
        return ""
    try:
        lines = _fsutil.read_text_raw(os.path.join(root, rel)).split("\n")
    except OSError:
        return ""
    name = str(cls.get("name") or "")
    start = 0
    if name:
        name_re = re.compile(rf"\b{re.escape(name)}\b")
        kind_re = re.compile(r"\b(type|class|struct|enum|interface|trait|func)\b")
        for idx, line in enumerate(lines[:200]):
            if name_re.search(line) and kind_re.search(line):
                start = idx
                break
    return "\n".join(lines[start : start + limit])[:4000]


def _walkthrough_paragraphs(cn: int, pkgs_sorted: list) -> list[str]:
    """Per-class LLM walkthrough paragraphs grounded in a source excerpt."""
    if not prose_enabled():
        return []
    out: list[str] = []
    for pkg, info in pkgs_sorted:
        for cls in (info.get("key_classes") or [])[:3]:
            if len(out) >= 3:
                return out
            name = str(cls.get("name") or "")
            if not name:
                continue
            api_lines = cls.get("api_lines") or {}
            api = next((item for item in (cls.get("api") or []) if item in api_lines), "")
            symbol = f"{name}.{api}" if api else name
            rel = str(cls.get("rel") or "")
            anchor = f"{rel}:{api_lines[api]}" if rel and api else rel or symbol
            paragraph = prose(
                "section",
                "",
                chapter=cn,
                cls=name,
                pkg=pkg,
                lines=f"{int(cls.get('lines') or 0):,}",
                methods=cls.get("public_methods", 0),
                summary=cls.get("summary") or "无",
                symbols=symbol,
                anchors=anchor,
                excerpt=_source_excerpt(cls) or "（无源码节选）",
            )
            if paragraph:
                out.append(paragraph)
    return out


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
            "- `{top}` 占本章 {share}% 的实现行数。",
            f"- `{{top}}` 依赖 {{deps}} 个 `{_pkg_prefix()}` 包，`{{dep}}` 最频繁。",
            "- `{big}` 有 {methods} 个公开方法，是本章主干。",
        ]
    for item in deep_items:
        deep = {
            "top": facts["top"],
            "share": share,
            "deps": info_dep_count(top_info),
            "dep": dep_head,
            "big": big["name"],
            "methods": big.get("public_methods", 0),
            "prefix": _pkg_prefix(),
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
        f"- 本章覆盖 {len(packages)} 个包、{total_lines:,} 行。",
        pkgs=len(packages),
        lines=f"{total_lines:,}",
        top=top_pkg,
    )
    L += [
        f"## {cn}.{cn_summary} 本章小结",
        "",
        summary_line,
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
        (
            f"- 对照 `{second_pkg}`（{second_info.get('lines', 0):,} 行）："
            f"两者的{aspect}策略不同，差异落在 "
            f"`{big['name']}` 的 {big.get('public_methods', 0)} 个公开方法里。"
        ),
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
    second_pkg = ctx["second_pkg"]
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
            f"读完本章，先自问三个问题。能否不看正文画出 `{top_pkg}` 与 "
            f"`{second_pkg}` 的调用方向？`{big['name']}` 是否涉及并发，"
            "依据是锁、可见性还是不可变？"
        ),
        "",
        (
            f"再进一步，能否用一个入口把 `{top_pkg}` 的调用链讲到落盘或返回，"
            f"并说清 `{top_pkg}` 与 `{second_pkg}` 合并会丢掉哪个扩展点？"
        ),
        "",
        (f"最后一条留给判断力：若 `{top_pkg}` 的注释与实现对不上，你信哪一边，为什么？"),
        "",
    ]

    L += cross_index_block(cn, list(packages), cn_summary + 3)
    L += [
        f"## {cn}.{cn_summary + 3} 延展阅读",
        "",
        (f"- 详见第{cross_num}章《{cross_name}》。"),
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
    for index in range(int(_generation().get("exercises_per_chapter", 4))):
        pkg, info = picks[index % len(picks)]
        classes = [c["name"] for c in info.get("key_classes") or []]
        cls = classes[0] if classes else "主入口"
        cls2 = classes[1] if len(classes) > 1 else "相邻工具类型"
        stem = stems[index % len(stems)].format(pkg=f"`{pkg}`", cls=f"`{cls}`", cls2=f"`{cls2}`")
        emoji = TYPE_EMOJI[index % 3]
        stars = "★" * (index + 1)
        items += [
            f"**{index + 1}. {emoji}{stars} {stem}**",
            "",
            (
                f"> 提示：第{cn}章 §{cn}.2 的表格给出 `{cls}` 的规模与公开方法数，"
                "先按那一行定位再进源码。"
            ),
            f"> 回顾：§{cn}.2 核心类型",
            "",
        ]
    return items


def knowledge_block(cn: int, pkgs_sorted: list[tuple[str, dict]], number: int) -> list[str]:
    """Per-chapter knowledge table (types, size, API count, responsibility)."""
    rows = []
    for pkg, info in pkgs_sorted[:6]:
        for cls in (info.get("key_classes") or [])[:2]:
            rows.append(
                [
                    f"`{cls['name']}`",
                    f"`{pkg}`",
                    f"{cls['lines']:,}",
                    f"{cls['public_methods']}",
                    cls["summary"] or UNKNOWN_CELL,
                ]
            )
    if not rows:
        return []
    out = [f"## {cn}.{number} 知识点清单", ""]
    out += _gen(
        "knowledge",
        [
            "下表汇总本章必须记住的类型，按包分组；规模与公开方法数用于排阅读顺序。",
            "",
            *_table(["类型", "包", "行数", "公开方法", "职责"], rows),
        ],
    )
    return out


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


def render_chapter(ch: dict, table: dict | None = None) -> str:
    """Render one chapter; `table` is the book's chapter table (read when not given)."""
    name = ch["file"]
    spec = (_spec_table() if table is None else table).get(name)
    if not spec:
        return ""
    packages = ch["packages"]
    items = sorted(packages.items(), key=lambda kv: -kv[1]["lines"])
    out: list[str] = []
    for idx, (num, title) in enumerate(spec):
        # split packages across the chapter numbers in a combined file
        if len(spec) == 1:
            subset = dict(items)
        else:
            chunk = (len(items) + len(spec) - 1) // len(spec)
            subset = dict(items[idx * chunk : (idx + 1) * chunk]) or dict(items)
        nxt = spec[idx + 1][0] if idx + 1 < len(spec) else spec[0][0] + (1 if len(spec) == 1 else 0)
        cross = (str(nxt), title if nxt == num else _cross_title(spec, nxt))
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
        out += _sections(num, title, subset, cross, ch.get("invariant_words") or ())
    return "\n".join(out)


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
    text = _fsutil.read_text(_config.glossary_path())
    entries = re.split(r"^- \*\*", text, flags=re.MULTILINE)[1:]
    hits = []
    for entry in entries:
        term = entry.split("**", 1)[0].strip()
        if re.search(rf"第{cn}章", entry):
            hits.append(term)
    return hits


# Read once per book, not once per process: the same reason CHAPTER_SPEC is a mapping.
_GLOSSARY: tuple[str, list[str]] | None = None


def _glossary_hits(packages: dict) -> list[str]:
    """Glossary terms that occur in this chapter's package/class summaries."""
    global _GLOSSARY
    root = _config.TOOLCHAIN_ROOT
    if _GLOSSARY is None or _GLOSSARY[0] != root:
        try:
            text = _fsutil.read_text(_config.glossary_path())
        except _errors.ToolError:
            # A book without a glossary links nothing; that is a state, not an error.
            text = ""
        terms = [t.strip() for t in re.findall(r"^- \*\*([^*]+)\*\*", text, re.MULTILINE)]
        _GLOSSARY = (root, terms)
    text = lead_sections.blob(packages)
    return [t for t in _GLOSSARY[1] if t.lower() in text]


def _space(text: str) -> str:
    """Normalise CJK/Latin spacing in prose; tables and fences stay untouched."""
    out = []
    in_fence = False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence or line.lstrip().startswith("#"):
            out.append(line)
            continue
        out.append(_mdutil.space_cjk_latin(line))
    return "\n".join(out)
