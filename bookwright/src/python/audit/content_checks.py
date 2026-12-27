#!/usr/bin/env python3
"""Content-layer book-quality helpers split out of `audit.book_quality`."""

from __future__ import annotations

import re

from lib import _config, _mdutil

FIGURE_CAPTION_RE = re.compile(r"^\*\*图\s*\d+-\d+[:：]", re.MULTILINE)


def _diagram_count(text: str) -> int:
    """Figure captions in one chapter file (numbered `图 N-M:` blocks)."""
    return len(FIGURE_CAPTION_RE.findall(text))



def _max_section_coords(text: str) -> int:
    """Most source coordinates in the prose of one numbered section (tables/fences excluded)."""
    best = 0
    current = 0
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if stripped.startswith(("## ", "### ")):
            current = 0
            continue
        if not stripped or stripped.startswith(("#", "|", "<!--")):
            continue
        current += _mdutil.coord_count(stripped)
        best = max(best, current)
    return best



def _duplicate_limit() -> float:
    """The duplicated-sentence ceiling: `prose.dup_bad`, the score band's bad end.

    One number for one reading. `[quality].max_duplicate_ratio` used to hold a second
    ceiling, so a change to one of them left the other judging the same ratio by a
    different line and nothing said which one was meant.
    """
    return float((_config.STYLE_POLICY.get("prose") or {}).get("dup_bad", 20))



def _duplicate_keys(sentences: list[str]) -> list[str]:
    """The key each sentence is deduplicated by; the same trim for every reading.

    Two sentences are the same sentence when their words are: the key drops punctuation
    and stops at 40 characters, so a sentence renamed in its tail still counts once. A key
    of 20 characters or fewer is too short to be evidence of repetition.
    """
    keys: list[str] = []
    for sentence in sentences:
        key = _mdutil.TERM_KEY_RE.sub("", sentence)[:40]
        if len(key) > 20:
            keys.append(key)
    return keys



def _content_defect_problems(body: dict, defects: dict, q: dict, check) -> None:
    """Configured content-layer ceilings: repetition, coverage, pointers, diagram overlap."""
    fact_limit = int(q.get("max_repeated_fact_sentences_per_chapter", 0) or 0)
    repeated = max(int(row.get("repeated_fact_sentences") or 0) for row in body.values())
    check(
        "repeated_fact_sentences",
        repeated <= fact_limit,
        f"max {repeated} > {fact_limit}",
    )
    coverage_floor = float(q.get("min_public_entry_coverage_pct", 80) or 0)
    with_entries = [row for row in body.values() if int(row.get("public_entries_total") or 0)]
    if coverage_floor > 0 and with_entries:
        low = min(float(row.get("public_entry_coverage_pct") or 0.0) for row in with_entries)
        check(
            "public_entry_coverage",
            low >= coverage_floor,
            f"min {low:.1f}% < {coverage_floor:g}%",
        )
    dangling = int(defects.get("dangling_pointers") or 0)
    dangling_limit = int(q.get("max_dangling_pointers", 0) or 0)
    check(
        "dangling_pointers",
        dangling <= dangling_limit,
        f"{dangling} > {dangling_limit}",
    )
    diagram_limit = int(q.get("max_duplicate_diagrams_per_chapter", 0) or 0)
    duplicated = max(int(row.get("duplicate_diagrams") or 0) for row in body.values())
    check(
        "figure_overlap",
        duplicated <= diagram_limit,
        f"max {duplicated} > {diagram_limit}",
    )


