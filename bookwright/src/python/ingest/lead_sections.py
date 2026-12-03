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

from collections.abc import Callable

from lib import _config, _excerpt, _glossary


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


def goals_block(packages: dict, tpl: Callable[..., str] | None = None) -> list[str]:
    """The chapter's goal items, one per package or entry, in the lead block.

    A goal is a thing the reader should be able to say after the chapter, and the only
    things a generator can honestly promise are the ones it can point at: the packages the
    chapter owns and one entry each. Fewer than three packages is filled from their public
    methods, so the block is never thinner than the floor it is measured against.
    """
    render = tpl or _plain
    goals: list[str] = []
    for pkg, info in sorted(packages.items(), key=lambda kv: -kv[1]["lines"]):
        goals.append(
            render(
                "goals_package",
                "说清 `{pkg}` 的职责边界（{files} 个文件、{lines} 行实现）",
                pkg=pkg,
                files=info["files"],
                lines=f"{info['lines']:,}",
            )
        )
        if len(goals) >= 5:
            break
    if len(goals) < 3:
        for pkg, info in sorted(packages.items(), key=lambda kv: -kv[1]["lines"]):
            for cls in (info.get("key_classes") or [])[:2]:
                goals.append(
                    render(
                        "goals_type",
                        "说清 `{cls}` 的入口与它在 `{pkg}` 里的位置",
                        cls=cls["name"],
                        pkg=pkg,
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


def source_fence(packages: dict, tpl: Callable[..., str] | None = None) -> list[str]:
    """One verified source listing for the chapter, or [] when the tree cannot supply it.

    The lines come from the analysed tree through `lib/_excerpt.py`, so the block is the span
    it cites; a chapter whose packages expose no coordinate gets nothing rather than an
    invented listing.
    """
    for _pkg, info in sorted(packages.items(), key=lambda kv: -kv[1]["lines"]):
        for cls in (info.get("key_classes") or [])[:3]:
            rel = cls.get("rel") or ""
            first = min((cls.get("api_lines") or {}).values() or [0])
            if not rel or not first:
                continue
            span = _excerpt.first_span(rel, first)
            if span is None:
                continue
            block = _excerpt.block(rel, span[0], span[1])
            if block:
                lead = (tpl or _plain)("fence_lead", "本章的核心类型从一个入口看起：")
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


def term_sections(
    cn: int,
    packages: dict,
    cn_tradeoff: int,
    *,
    hits: Callable[[dict], list[str]],
    cited: Callable[[int], list[str]],
    tpl: Callable[..., str] | None = None,
) -> tuple[list[str], int]:
    """Terminology block; returns the number the summary heading uses.

    Chapters without a term hit skip the block, which shifts every following
    heading number by one, so the caller gets the number back.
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
        L += [
            f"## {cn}.{cn_tradeoff + 2} 术语对照",
            "",
            render("terms_intro", "本章出现的专业术语与书末术语表的对应关系："),
            "",
        ]
        L += [
            render(
                "term_line",
                "- **{term}**：详见[术语表](back/glossary.md)对应条目。",
                term=term_pair(t),
            )
            for t in hit_terms[:8]
        ] + [""]
        cn_summary = cn_tradeoff + 3
    else:
        cn_summary = cn_tradeoff + 2
    return L, cn_summary
