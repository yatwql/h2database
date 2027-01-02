#!/usr/bin/env python3
"""What a chapter's lead owes the reader before the first section: goals, one listing, terms.

Three shapes the editorial profile counts — `learning_goals`, `code_listings`, `term_pairs` —
and that a generated chapter therefore has to carry from the first line. Split out of
`ingest/chapters.py` the way `api_sections` and `risk_sections` are: pure assembly over the
inventory plus, for the listing, `lib/_excerpt.py`, which reads the analysed tree.

Two rules hold across all three: a shape is written only from evidence the chapter already
has (a package it owns, a coordinate the inventory recorded, an alias the glossary states),
and a shape with no evidence is omitted rather than filled with a plausible line.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from ingest import chapter_facts, design_excerpts, lead_terms, source_model
from lib import _config, _errors, _excerpt, _fsutil, _glossary, _mdutil


# The wording lives in `data/templates/templates.toml`; a caller passes the book's
# renderer (`tpl`) in. This default keeps the module usable without one.
def _plain(_key: str, fallback: str, **facts: object) -> str:
    try:
        return fallback.format(**facts)
    except (KeyError, IndexError):
        return fallback


def section_label(key: str, fallback: str) -> str:
    """The display name of a chapter section, from this book's language pack."""
    return str((_config.current().language().get("sections") or {}).get(key) or fallback)


def goals_block(
    packages: dict, tpl: Callable[..., str] | None = None, *, num: int = 0
) -> list[str]:
    """The chapter's goal items, one per package or entry, in the lead block.

    A goal is a thing the reader should be able to say after the chapter, and the only
    things a generator can honestly promise are the ones it can point at: the packages the
    chapter owns and one entry each. Fewer than three packages is filled from their public
    methods, so the block is never thinner than the floor it is measured against.
    """
    render = tpl or _plain
    scope = f"第{num}章" if num > 0 else "本章"
    goals: list[str] = []
    for pkg, info in sorted(packages.items(), key=lambda kv: -kv[1]["lines"]):
        pkg_scope = source_model.chapter_scope({pkg: info})
        goals.append(
            render(
                "goals_package",
                "说清{scope} `{pkg}` 中本章 {units} 个单元的职责边界（{files} 个文件、{lines} 行实现）",
                pkg=pkg,
                units=pkg_scope["units"],
                files=pkg_scope["files"] if pkg_scope["scoped"] else info["files"],
                lines=f"{pkg_scope['lines']:,}",
                scope=scope,
            )
        )
        if len(goals) >= 5:
            break
    if len(goals) < 3:
        for pkg, info in sorted(packages.items(), key=lambda kv: -kv[1]["lines"]):
            for cls in chapter_facts.substantive_rows(info)[:2]:
                if source_model.public_api_count(cls) == 0:
                    continue
                goals.append(
                    render(
                        "goals_type",
                        "说清{scope} `{cls}` 的 {entries} 个公开入口（{lines} 行实现）与它在 `{pkg}` 里的位置",
                        cls=cls["name"],
                        pkg=pkg,
                        scope=scope,
                        entries=source_model.public_api_count(cls),
                        lines=f"{int(cls.get('lines') or 0):,}",
                    )
                )
                if len(goals) >= 3:
                    break
            if len(goals) >= 3:
                break
    if not goals:
        return []
    label = section_label("goals", "学习目标")
    return [f"> **{label}**:"] + [f"> - {goal}" for goal in goals[:5]] + [""]


def source_fence(
    packages: dict,
    tpl: Callable[..., str] | None = None,
    *,
    seen: set[str] | None = None,
) -> list[str]:
    """One verified source listing for the chapter, or [] when the tree cannot supply it.

    The lines come from the analysed tree through `lib/_excerpt.py`, so the block is the span
    it cites; a chapter whose packages expose no coordinate gets nothing rather than an
    invented listing. ``seen`` shares the signature key across chapters so a method already
    fenced in an earlier chapter is not repeated as the lead listing.
    """
    for _pkg, info in sorted(packages.items(), key=lambda kv: -kv[1]["lines"]):
        for cls in (info.get("key_classes") or [])[:3]:
            rel = cls.get("rel") or ""
            api_lines = cls.get("api_lines") or {}
            lines = [int(value) for value in api_lines.values() if str(value).isdigit()]
            first = min(lines) if lines else 0
            if not rel or not first:
                continue
            block = design_excerpts.capped_block(rel, first)
            if not isinstance(block, str) or not block:
                span = _excerpt.first_span(rel, first)
                if span is None:
                    continue
                block = _excerpt.block(rel, span[0], span[1])
            if isinstance(block, str) and block:
                key = design_excerpts.block_identity(block)
                if seen is not None:
                    if key in seen:
                        continue
                    seen.add(key)
                lead = (tpl or _plain)(
                    "fence_lead",
                    "下面这段 `{cls}` 的入口代码，为后面的讨论提供了具体锚点：",
                    pkg=str(_pkg or ""),
                    cls=str(cls.get("name") or ""),
                )
                return [lead, "", block, ""]
    return []


def blob(packages: dict) -> str:
    """Everything this chapter's inventory states, lowercased, for a term to be found in."""
    return " ".join(
        [info["summary"] or "" for info in packages.values()]
        + [c["summary"] or "" for info in packages.values() for c in info["key_classes"]]
        + [c["name"] for info in packages.values() for c in info["key_classes"]]
        + list(packages)
    ).lower()


def alias_pairs_in(packages: dict) -> list[tuple[str, str]]:
    """`(中文, English)` for the glossary aliases this chapter's evidence carries."""
    text = blob(packages)
    return [
        (zh, en)
        for zh, en in _glossary.aliases(_config.book_path("glossary.toml")).items()
        if en and en.lower() in text
    ]


def term_pair(term: str) -> str:
    """`中文（English）` for a term the glossary translates, else the term as written.

    A hit term is usually the English name the source uses (`MVMap`), and the glossary's
    `[aliases]` map the other way (`多版本映射 = "MVMap"`). Reading it backwards is what turns
    a bare identifier into the pair a Chinese reader needs: the word they know and the
    spelling the source uses, in one line.
    """
    aliases = _glossary.aliases(_config.book_path("glossary.toml"))
    if term in aliases:
        return f"{term}（{aliases[term]}）"
    for chinese, english in aliases.items():
        if english == term:
            return f"{chinese}（{english}）"
    return term


def _term_lines(
    cn: int, hit_terms: list[str], packages: dict, definitions, evidence, pattern
) -> list[str]:
    lines: list[str] = []
    seen_terms: set[str] = set()
    for term in hit_terms:
        key = str(term)
        if key in seen_terms:
            continue
        line = lead_terms.term_line(
            term_pair(term),
            cn,
            packages=packages,
            definitions=definitions,
            evidence=evidence,
            pattern=pattern,
        )
        if not line:
            continue
        other = re.search(r"第(\d+)章涉及", line)
        if other and int(other.group(1)) != cn:
            continue
        seen_terms.add(key)
        lines.append(line)
        if len(lines) >= 8:
            break
    return lines


def term_sections(
    cn: int,
    packages: dict,
    number: int,
    *,
    hits: Callable[[dict], list[str]],
    cited: Callable[[int], list[str]],
    tpl: Callable[..., str] | None = None,
) -> tuple[list[str], int]:
    """Terminology block; returns the block and the next free heading number.

    Chapters without a term hit skip the block, so the counter only advances when
    a heading was actually emitted.
    """
    L: list[str] = []
    # the pairs the chapter's own evidence supports come first: an alias whose English side
    # appears in this chapter's package or class names. The list is capped below, and a bare
    # identifier would otherwise push the one line that carries both sides out of it.
    pairs = [chinese for chinese, _english in alias_pairs_in(packages)]
    hit_terms = pairs + [t for t in hits(packages) if t not in pairs]
    cited_terms = cited(cn)
    for term in cited_terms:
        if term not in hit_terms:
            hit_terms.append(term)
    if hit_terms:
        render = tpl or _plain
        definitions = lead_terms.glossary_definitions()
        evidence = lead_terms.evidence_index(packages)
        pattern = lead_terms.template_pattern()
        lines = _term_lines(cn, hit_terms, packages, definitions, evidence, pattern)
        if not lines:
            return L, number
        L += [
            f"## {cn}.{number} 术语对照",
            "",
            render("terms_intro", f"第{cn}章出现的专业术语与书末术语表的对应关系：", num=cn),
            "",
            *lines,
            "",
        ]
        return L, number + 1
    return L, number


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


def _term_occurs(term: str, text: str) -> bool:
    value = str(term or "")
    if not value:
        return False
    if re.search(r"[A-Za-z0-9_]", value):
        return (
            re.search(
                rf"(?<![A-Za-z0-9_.]){re.escape(value)}(?![A-Za-z0-9_])",
                text,
                re.IGNORECASE,
            )
            is not None
        )
    return value in text


def glossary_hits(packages: dict) -> list[str]:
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
    text = blob(packages)
    return [t for t in _GLOSSARY[1] if _term_occurs(t, text)]


def map_narrative(top_pkg: str, top_info: dict, cn: int = 0) -> str:
    """One evidence-grounded paragraph naming the chapter's reading axis."""
    units = chapter_facts.substantive_rows(top_info)[:3]
    unit_names = "、".join(f"`{unit['name']}`" for unit in units) or "暂无类型"
    internal_map, external_map = source_model.dependency_split(top_pkg, top_info)
    internal_names = list(internal_map)[:3]
    external_names = list(external_map)[:3]
    if internal_names:
        dep_text = "项目内依赖以 " + "、".join(f"`{name}`" for name in internal_names) + " 为主"
    else:
        dep_text = "没有记录项目内包依赖"
    reverse = top_info.get("reverse_dependencies")
    if isinstance(reverse, list) and reverse:
        dep_text += "；被项目内包 " + "、".join(f"`{name}`" for name in reverse[:3]) + " 依赖"
    if external_names:
        dep_text += (
            f"；第{cn}章标准库/第三方导入包括 "
            + "、".join(f"`{name}`" for name in external_names)
            + "，不计入项目内耦合"
        )
    role = top_info.get("role")
    role_text = f"，属{source_model.role_label(role)}" if role else ""
    return (
        f"从职责边界看，`{top_pkg}` 是本章的阅读主轴{role_text}："
        f"它包含 {top_info.get('files', 0)} 个生产文件、"
        f"{top_info.get('lines', 0):,} 行实现，核心单元集中在 {unit_names}；{dep_text}。"
    )


def type_narrative(pkg: str, classes: list[dict]) -> str:
    """One evidence-grounded paragraph introducing a package's candidate types."""
    kinds = {source_model.unit_kind(row) for row in classes}
    kind_text = (
        "类型与函数混合"
        if {"type", "function"} <= kinds
        else ("函数入口" if "function" in kinds else "类型族")
    )
    lead_names = "、".join(f"`{row['name']}`" for row in classes[:2])
    return (
        f"`{pkg}` 的{kind_text}以 {lead_names} 为先导；"
        "下表按行数列出核心类型，行数与公开方法数用于安排阅读顺序。"
    )


def space_text(text: str) -> str:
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
