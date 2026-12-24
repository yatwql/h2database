#!/usr/bin/env python3
"""Book-level quality metrics for a generated manuscript.

Complements the structural gates with the metrics that decide whether the
manuscript reads like a technical book: boilerplate duplication across
chapters, fact density, the four-layer information ladder, table size, sentence
length, terminology linkage, cross references and exercise spread.

Thresholds live in bookwright/data/config/base.json -> [quality]; the length above which
a line counts as overlong is a reading of its own and lives in [toolchain].

Usage:
  python book_quality.py            # report + exit code
  python book_quality.py --json     # machine-readable
  python book_quality.py --warn-only  # never fail
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit import quality_defects
from lib import (
    _baseline,
    _config,
    _errors,
    _facts,
    _fsutil,
    _mdutil,
    _sentences,
    book_claims,
    write_checks,
)

_core_method_demand = write_checks.core_method_demand
_mechanism_depth = write_checks.mechanism_depth

# What this gate reads, for `audit/judgement_map.py`: 长行按物理行数，均句按合并后的句子读；两者共用同一份正文归约.
READS = {
    "unit": "line / sentence",
    "marks": "—",
    "baseline": "chapter-lines",
    "writer": "--update-baseline",
}

# The growth ratchet's file. `base.json [baselines]` does not name it, so `path_for`
# resolves it to `<book>/baselines/chapter-lines.json`.
BASELINE_NAME = "chapter-lines"
NARRATIVE_BASELINE = "narrative.json"

# The four-layer information ladder is one book's table of contents, not the toolchain's
# opinion: `book.toml [chapters] ladder` names the layers this book uses. A book that
# declares none is not judged on it — its chapters may be organised any other way — and the
# report says `n/a` rather than `0/4`, so a missing ladder cannot read as a missing layer.
DEFAULT_LADDER = ("模块版图", "核心类型", "关键 API 与源码坐标", "阅读路径")

def ladder_names() -> tuple[str, ...]:
    """The layer headings this book declares, or `()` when it uses none."""
    try:
        declared = _config.current().book_section("chapters").get("ladder")
    except (_config.ConfigError, KeyError, TypeError):
        return ()
    if declared is None:
        return DEFAULT_LADDER
    return tuple(str(name) for name in declared if str(name).strip())

# The exercise shape lives in `_mdutil`, where the ledger that reports it per chapter also
# reads it: one regex, one count of what an exercise line is.
EXERCISE_RE = _mdutil.EXERCISE_RE

H2_RE = re.compile(r"^## \d+\.(\d+)\s+(.+)$", re.MULTILINE)
H3_RE = re.compile(r"^### \d+\.(\d+)\.(\d+)\s+", re.MULTILINE)
TITLE_RE = re.compile(r"^#\s+(?:第\s*\d+\s*章\s*)?(.+)$", re.MULTILINE)
FIGURE_CAPTION_RE = re.compile(r"^\*\*图\s*\d+-\d+[:：]", re.MULTILINE)

def _title_chars(text: str) -> int:
    """Visible chapter title length after the chapter number, ignoring markup."""
    match = TITLE_RE.search(text)
    return len(match.group(1).strip()) if match else 0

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

def _bare_diagrams(text: str) -> int:
    """Fenced box diagrams with several boxes but no relationship arrow/label.

    A figure that only names boxes cannot explain structure or flow; empty single-box
    listings with one package are not counted as bare diagrams.
    """
    count = 0
    for match in FENCE_BLOCK_RE.finditer(text):
        body = match.group(1)
        boxes = sum(line.count("┌") for line in body.splitlines())
        arrows = sum(
            1
            for line in body.splitlines()
            if any(token in line for token in ("▶", "→", "->", "▼", "├─", "调用", "依赖", "分支"))
        )
        if boxes >= 2 and arrows == 0:
            count += 1
    return count

# How long a chapter of *this* book runs is a property of its subject, not of the
# toolchain: a band written for a short book judges a long one red forever, and widening
# the global default only passes the next short book. So the book declares the pair in
# `book.toml [quality] chapter_lines`, and `style.json [quality] min/max_chapter_lines`
# is what a book that declares none falls back to — the report says which one judged it.
DEFAULT_CHAPTER_LINES = (150, 450)

def chapter_lines_band() -> tuple[int, int, bool]:
    """(floor, ceiling, declared?) for one body chapter's non-blank line count.

    The count is non-blank lines, the same reading `code_density` and `content_volume`
    use, and it is measured per **file**: one file often holds two chapters, so a band
    stated in chapters would be a band nobody can check.
    """
    quality = _config.POLICY.get("quality") or {}
    fallback = (
        int(quality.get("min_chapter_lines", DEFAULT_CHAPTER_LINES[0])),
        int(quality.get("max_chapter_lines", DEFAULT_CHAPTER_LINES[1])),
    )
    try:
        declared = _config.current().book_section("quality").get("chapter_lines")
    except (_config.ConfigError, KeyError, TypeError):
        return (*fallback, False)
    if not isinstance(declared, (list, tuple)) or len(declared) != 2:
        return (*fallback, False)
    try:
        floor, ceiling = int(declared[0]), int(declared[1])
    except (TypeError, ValueError):
        return (*fallback, False)
    return (floor, ceiling, True) if 0 < floor <= ceiling else (*fallback, False)

def growth_limit_pct() -> float:
    """How much longer than its recorded count a body file may run, in percent.

    The band cannot see growth: a file long because the book is long sits inside any band
    wide enough to hold it, so a chapter that doubled overnight stays green. The baseline
    records today's count per file and the gate judges growth against it.
    """
    return float((_config.POLICY.get("quality") or {}).get("max_chapter_growth_pct", 10))

# A line this long reads as a wall of characters rather than a sentence. The bounded
# reading is the same one for every book, but the boundary is a property of the book's
# typography, so `[toolchain] long_line_chars` decides it and this literal is only the
# fallback a book that does not set the key gets.
LONG_LINE_CHARS = 160

def long_line_chars() -> int:
    """Chars above which a line counts as overlong (config first, declared fallback)."""
    try:
        return int(_config.THRESHOLDS.get("long_line_chars", LONG_LINE_CHARS))
    except (TypeError, ValueError):  # a mistyped knob is not a reason to lose the report
        return LONG_LINE_CHARS

def _measured_sentences(text: str) -> list[str]:
    """The sentences of the running prose, for the average-length reading.

    Read through `_mdutil.prose_sentences`, the toolchain's one reader of "what is a
    sentence here": a fenced block, a table row, a caption, a heading and a four-space
    indented code block are layout, not writing, and a line the author wrapped is one
    sentence with the line it was wrapped from. Passing them through measured the
    drawings as prose — an ASCII diagram drawn at four spaces of indent counted as one
    1750-character sentence, and 178 such blocks carried 11% of the sentence pool.
    """
    return _sentences.prose_sentences(text, min_chars=8)

def _avg_sentence_limit(_quality: dict) -> float:
    """The one place a paragraph's average sentence length is judged too long.

    `prose.avg_sentence_bad` is the band's bad end and the only declaration of the
    number; this gate reads it rather than keeping a second copy.
    """
    return float((_config.STYLE_POLICY.get("prose") or {}).get("avg_sentence_bad", 45))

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

def merged_duplicates() -> dict | None:
    """The duplicated-sentence reading of the merged document, or `None` if not built.

    `duplicate_ratio` reads the chapter files, so a sentence repeated *inside* one file —
    the header a generated block writes again for every figure — counts for nothing
    there, while a reader of the merged document meets every one of them. One artifact is
    one file, so the same formula counts a key that repeats within it: repeated keys over
    distinct keys, judged by the same ceiling (`prose.dup_bad`) as the manuscript reading.

    A build that has not run yet leaves no merged document. That is a missing reading, not
    a clean one, so the report says so instead of passing quietly.
    """
    path = _config.merged_md()
    if not os.path.isfile(path):
        return None
    sentences = _measured_sentences(_fsutil.read_text(path))
    counts = Counter(_duplicate_keys(sentences))
    repeated = sum(1 for count in counts.values() if count > 1)
    return {
        "name": os.path.basename(path),
        "sentences": len(sentences),
        "duplicate_sentences": repeated,
        "duplicate_ratio": round(100 * repeated / max(1, len(counts)), 1),
    }

reader_view_markers = book_claims.reader_view_markers
template_line_reading = book_claims.template_line_reading

def _prose_for_long_lines(line: str) -> bool:
    """Whether an overlong line is prose: the wrapper and this gate read one rule."""
    return _mdutil.long_line_prose(line, limit_chars=long_line_chars())

NARRATIVE_SECTION_LABELS = (
    "机制总览",
    "经典设计与风险要点",
    "关键流程与协作机制",
    "经典设计与权衡",
    "深读要点",
)

def narrative_metrics(text: str) -> dict:
    """Narrative-vs-structure reading for one chapter file.

    Headings, fenced diagrams/code and markdown table rows are structure; every
    other non-blank line (paragraphs, blockquotes, list items) is narrative.
    """
    lines = [line for line in text.split("\n") if line.strip()]
    in_fence = False
    table = fence = heading = narrative = 0
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            fence += 1
            in_fence = not in_fence
            continue
        if in_fence:
            fence += 1
            continue
        if stripped.startswith("|"):
            table += 1
            continue
        if stripped.startswith("#"):
            heading += 1
            continue
        narrative += 1
    total = len(lines)
    structure = table + fence + heading
    return {
        "narrative_lines": narrative,
        "structure_lines": structure,
        "table_lines": table,
        "fence_lines": fence,
        "heading_lines": heading,
        "narrative_ratio": round(narrative / max(1, total), 3) if total else 0.0,
    }

def _mechanism_section_count(text: str) -> int:
    """Number of mechanism-first narrative headings present in one chapter file."""
    count = 0
    for line in text.split("\n"):
        if not re.match(r"^#{2,4}\s", line):
            continue
        if any(label in line for label in NARRATIVE_SECTION_LABELS):
            count += 1
    return count

def reviewer_readiness(report: dict, problems: Sequence[str] | None = None) -> dict:
    """Reviewer-readiness reading: narrative lead, mechanism sections and gate health."""
    q = _config.POLICY.get("quality") or {}
    totals = report.get("totals") or {}
    per_file = report.get("per_file") or {}
    body = {name: row for name, row in per_file.items() if name.startswith("ch")}
    ratio = float(totals.get("narrative_ratio") or 0.0)
    configured_ratio = float(q.get("narrative_ratio_min", 0) or 0.0)
    configured_mech = int(q.get("mechanism_sections_min", 0) or 0)
    target_ratio = configured_ratio if configured_ratio > 0 else 0.45
    target_mech = configured_mech if configured_mech > 0 else 1
    min_mech = min((int(row.get("mechanism_sections") or 0) for row in body.values()), default=0)
    mechanism_counts = [int(row.get("mechanism_sections") or 0) for row in body.values()]
    narrative_pass = ratio >= target_ratio
    mechanism_pass = bool(body) and min_mech >= target_mech
    problem_list = list(problems or [])
    problem_pass = not problem_list
    narrative_score = min(1.0, ratio / target_ratio) if target_ratio > 0 else 1.0
    mechanism_score = (
        min(1.0, sum(mechanism_counts) / (target_mech * max(1, len(body)))) if body else 0.0
    )
    problem_score = 1.0 if problem_pass else max(0.0, 1.0 - len(problem_list) / 5)
    score = round(100 * (0.45 * narrative_score + 0.25 * mechanism_score + 0.30 * problem_score), 1)
    return {
        "score": score,
        "ready": bool(body) and narrative_pass and mechanism_pass and problem_pass,
        "checks": {
            "narrative_ratio": narrative_pass,
            "mechanism_sections": mechanism_pass,
            "quality_problems": problem_pass,
        },
        "targets": {"narrative_ratio_min": target_ratio, "mechanism_sections_min": target_mech},
        "measured": {
            "narrative_ratio": ratio,
            "min_mechanism_sections": min_mech,
            "mechanism_sections": int(totals.get("mechanism_sections") or 0),
            "problems": len(problem_list),
        },
    }

FENCE_BLOCK_RE = re.compile(r"^```[^\n]*\n(.*?)\n```[ \t]*$", re.M | re.S)

def _fence_bodies(text: str) -> list[str]:
    """Fenced block bodies long enough to be a source excerpt or a diagram."""
    return [
        match.group(1).strip()
        for match in FENCE_BLOCK_RE.finditer(text)
        if len(match.group(1).strip()) >= 20
    ]

def _duplicate_fences(text: str) -> int:
    """Excess identical fenced blocks inside one chapter file (same source excerpt twice)."""
    counts = Counter(_fence_bodies(text))
    return sum(count - 1 for count in counts.values() if count > 1)

def _cross_chapter_duplicate_fences(blocks_by_file: dict[str, set[str]]) -> int:
    """Excess identical fenced blocks repeated in more than one chapter file."""
    owners: dict[str, set[str]] = {}
    for block, files in blocks_by_file.items():
        owners.setdefault(block, set()).update(files)
    return sum(len(files) - 1 for files in owners.values() if len(files) > 1)

def _outline_mechanism_stats() -> dict[str, dict]:
    """Per-chapter mechanism facts from the derived outline: entries, paths, steps, sinks."""
    path = _config.state_path("outline.json")
    if not os.path.isfile(path):
        return {}
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError, TypeError):
        return {}
    chapters = payload.get("chapters") if isinstance(payload, dict) else None
    if not isinstance(chapters, list):
        return {}
    out: dict[str, dict] = {}
    for chapter in chapters:
        if not isinstance(chapter, dict):
            continue
        packages = chapter.get("packages")
        if not isinstance(packages, dict):
            continue
        counts: dict[str, int] = {}
        sinks: set[str] = set()
        summaries: list[str] = []
        paths = steps = 0
        clean_packages = {str(k): v for k, v in packages.items() if isinstance(v, dict)}
        for info in clean_packages.values():
            for cls in info.get("key_classes") or []:
                if isinstance(cls, dict) and str(cls.get("summary") or "").strip():
                    summaries.append(str(cls["summary"]))
        core_required = _core_method_demand(clean_packages)
        for info in clean_packages.values():
            for row in info.get("paths") or []:
                if not isinstance(row, dict) or str(row.get("broken_at") or "").strip():
                    continue
                paths += 1
                steps += len(row.get("steps") or [])
                entry = str(row.get("entry") or "").strip()
                sink = str(row.get("sink") or "").strip()
                if entry:
                    counts[entry] = counts.get(entry, 0) + 1
                if sink:
                    sinks.add(sink)
        internal_edges, failure_count = quality_defects.chapter_expectations(clean_packages)
        if paths or core_required or internal_edges or failure_count:
            ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
            out[str(chapter.get("file") or "")] = {
                "entries": [name for name, _count in ranked[:3]],
                "paths": paths,
                "steps": steps,
                "sinks": len(sinks),
                "core_methods": core_required,
                "internal_edges": internal_edges,
                "failure_count": failure_count,
                "unit_summaries": summaries,
                "reference_packages": quality_defects.reference_packages(clean_packages),
            }
    return out

def _mechanism_keyword_coverage(text: str, entries: list[str]) -> tuple[int, int]:
    """(covered, total): top mechanism entries explained with state/branch/step evidence."""
    if not entries:
        return 0, 0
    return write_checks.mechanism_entry_coverage(text, list(entries))


CHAIN_ARROW_RE = re.compile(r"→|->")

def _mechanism_chain_lines(text: str) -> int:
    """Prose lines that narrate an ordered call chain (two or more arrows outside fences/tables)."""
    count = 0
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not stripped or stripped.startswith(("|", "#", "<!--")):
            continue
        if len(CHAIN_ARROW_RE.findall(stripped)) >= 2:
            count += 1
    return count

def _fence_count(text: str) -> int:
    """Number of fenced blocks in one chapter file."""
    return sum(1 for line in text.splitlines() if line.lstrip().startswith("```")) // 2

def _table_row_count(text: str) -> int:
    """Table body/header rows in one chapter file, separator rows excluded."""
    count = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or stripped.startswith("|---"):
            continue
        if set(stripped.replace("|", "").replace("-", "").replace(":", "").strip()) == set():
            continue
        count += 1
    return count

def _shape_means(per_file: dict) -> dict:
    """Means over body chapters (``ch*`` files): the shape thresholds are book-level."""
    body = [
        row for name, row in per_file.items() if name.startswith("ch") and isinstance(row, dict)
    ]
    if not body:
        return {"chapters": 0, "level2": 0.0, "level3": 0.0, "fences": 0.0, "table_rows": 0.0}
    n = len(body)
    return {
        "chapters": n,
        "level2": round(sum(int(row.get("h2") or 0) for row in body) / n, 2),
        "level3": round(sum(int(row.get("h3") or 0) for row in body) / n, 2),
        "fences": round(sum(int(row.get("fences") or 0) for row in body) / n, 2),
        "table_rows": round(sum(int(row.get("table_rows") or 0) for row in body) / n, 2),
    }

def measure() -> dict:
    """Compute the metrics for the current manuscript."""
    terms = [
        t.strip()
        for t in re.findall(
            r"^- \*\*([^*]+)\*\*", _fsutil.read_text(_config.glossary_path()), re.MULTILINE
        )
    ]
    dup_index: dict[str, set[str]] = {}
    prose_lines: list[str] = []
    per_file: dict[str, dict] = {}
    lines: list[str] = []
    sentences: list[str] = []

    ladder = ladder_names()
    outline_stats = _outline_mechanism_stats()
    fence_files: dict[str, set[str]] = {}
    chapter_texts: dict[str, str] = {}
    for path in _config.chapter_files(include_cover=False):
        enabled = os.path.isfile(path)
        if not enabled:
            continue
        text = _facts.strip_type_index(_fsutil.read_text(path))
        name = os.path.basename(path)
        chapter_texts[name] = text
        for block in _fence_bodies(text):
            fence_files.setdefault(block, set()).add(name)
        chapter_mechanism = outline_stats.get(name) or {}
        defects = quality_defects.chapter_defects(
            text,
            expected_edges=int(chapter_mechanism.get("internal_edges") or 0),
            expected_failures=int(chapter_mechanism.get("failure_count") or 0),
            unit_summaries=list(chapter_mechanism.get("unit_summaries") or []),
            glossary_terms=terms,
            expected_packages=chapter_mechanism.get("reference_packages") or [],
        )
        covered, total = _mechanism_keyword_coverage(
            text, list(chapter_mechanism.get("entries") or [])
        )
        core_required = list(chapter_mechanism.get("core_methods") or [])
        depth_details = write_checks.mechanism_depth_details(text, core_required)
        depth_covered = len(depth_details["covered"])
        depth_total = depth_details["total"]
        depth_methods = depth_details["covered"]
        file_lines = [line for line in text.split("\n") if line.strip()]
        lines += file_lines
        # The overlong-line reading is about prose that reads as a wall of characters. A
        # table row is a row of cells and a caption is one labelled line: neither is a
        # sentence a reader parses left to right, and counting them would push a book to
        # wrap tables to satisfy a rule about paragraphs.
        prose_lines += [line for line in text.split("\n") if _prose_for_long_lines(line)]
        file_sentences = _measured_sentences(text)
        sentences += file_sentences
        for key in _duplicate_keys(file_sentences):
            dup_index.setdefault(key, set()).add(name)
        narrative = narrative_metrics(text)
        per_file[name] = {
            "lines": len(file_lines),
            "coords": _mdutil.coord_count(text),
            "narrative_lines": narrative["narrative_lines"],
            "structure_lines": narrative["structure_lines"],
            "table_lines": narrative["table_lines"],
            "fence_lines": narrative["fence_lines"],
            "narrative_ratio": narrative["narrative_ratio"],
            "mechanism_sections": _mechanism_section_count(text),
            "ladder": sum(
                bool(re.search(rf"## \d+\.\d+ {re.escape(stage)}", text)) for stage in ladder
            ),
            "max_table_rows": write_checks.max_table_rows(text),
            "cross_refs": len(re.findall(r"详见第\d+章", text)),
            "exercises": len(EXERCISE_RE.findall(text)),
            "terms": sum(1 for term in terms if term in text),
            "h2": len(H2_RE.findall(text)),
            "duplicate_fences": _duplicate_fences(text),
            "mechanism_keyword_total": total,
            "mechanism_keyword_covered": covered,
            "mechanism_keyword_coverage": round(100 * covered / total, 1) if total else None,
            "mechanism_paths": int(chapter_mechanism.get("paths") or 0),
            "mechanism_steps": int(chapter_mechanism.get("steps") or 0),
            "mechanism_sinks": int(chapter_mechanism.get("sinks") or 0),
            "mechanism_depth_total": depth_total,
            "mechanism_depth_covered": depth_covered,
            "mechanism_depth_methods": depth_methods,
            "mechanism_depth_state": len(depth_details["state"]),
            "mechanism_depth_branch": len(depth_details["branch"]),
            "mechanism_depth_step": len(depth_details["step"]),
            "mechanism_depth_missing": depth_details["missing"],
            "mechanism_depth_pct": (
                round(100 * depth_covered / depth_total, 1) if depth_total else None
            ),
            "title_chars": _title_chars(text),
            "diagrams": _diagram_count(text),
            "max_section_coords": _max_section_coords(text),
            "bare_diagrams": _bare_diagrams(text),
            "mechanism_chains": _mechanism_chain_lines(text),
            "h3": len(H3_RE.findall(text)),
            "fences": _fence_count(text),
            "table_rows": _table_row_count(text),
            **defects,
        }

    duplicated = sum(1 for key, files in dup_index.items() if len(files) > 1)
    cross_chapter_fences = _cross_chapter_duplicate_fences(fence_files)
    template = template_line_reading(chapter_texts)
    keyword_total = sum(int(v["mechanism_keyword_total"]) for v in per_file.values())
    keyword_covered = sum(int(v["mechanism_keyword_covered"]) for v in per_file.values())
    limit = long_line_chars()
    narrative_lines = sum(v["narrative_lines"] for v in per_file.values())
    structure_lines = sum(v["structure_lines"] for v in per_file.values())
    total_lines = max(1, narrative_lines + structure_lines)
    report = {
        "totals": {
            "files": len(per_file),
            "lines": len(lines),
            "sentences": len(sentences),
            "avg_sentence_chars": round(sum(map(len, sentences)) / max(1, len(sentences)), 1),
            "long_line_chars": limit,
            "long_lines": sum(1 for line in prose_lines if len(line) > limit),
            "coords": sum(v["coords"] for v in per_file.values()),
            "duplicate_sentences": duplicated,
            "duplicate_ratio": round(100 * duplicated / max(1, len(dup_index)), 1),
            "exercises": sum(v["exercises"] for v in per_file.values()),
            "table_rows": sum(v["max_table_rows"] for v in per_file.values()),
            "narrative_lines": narrative_lines,
            "structure_lines": structure_lines,
            "narrative_ratio": round(narrative_lines / total_lines, 3),
            "mechanism_sections": sum(v["mechanism_sections"] for v in per_file.values()),
            "duplicate_fences": sum(v["duplicate_fences"] for v in per_file.values()),
            "cross_chapter_duplicate_fences": cross_chapter_fences,
            "duplicate_excerpts": sum(v["duplicate_fences"] for v in per_file.values())
            + cross_chapter_fences,
            "mechanism_keyword_total": keyword_total,
            "mechanism_keyword_covered": keyword_covered,
            "mechanism_keyword_coverage": (
                round(100 * keyword_covered / keyword_total, 1) if keyword_total else None
            ),
            "mechanism_paths": sum(int(v.get("mechanism_paths") or 0) for v in per_file.values()),
            "mechanism_steps": sum(int(v.get("mechanism_steps") or 0) for v in per_file.values()),
            "mechanism_sinks": sum(int(v.get("mechanism_sinks") or 0) for v in per_file.values()),
            "mechanism_chains": sum(v["mechanism_chains"] for v in per_file.values()),
            "diagrams": sum(int(v.get("diagrams") or 0) for v in per_file.values()),
            "bare_diagrams": sum(int(v.get("bare_diagrams") or 0) for v in per_file.values()),
            "template_lines": template["template_lines"],
            "template_line_ratio": template["template_line_ratio"],
            "cross_chapter_template_lines": template["cross_chapter_template_lines"],
            "shape": _shape_means(per_file),
            "defects": quality_defects.totals(per_file),
        },
        "per_file": per_file,
        "merged": merged_duplicates(),
        "reader_view": reader_view_markers(),
    }
    report["reviewer_readiness"] = reviewer_readiness(report, None)
    return report

def _body_problems(body: dict, per_file: dict, ladder: Sequence[str], q: dict, check) -> None:
    """The per-chapter floors: coordinates, ladder, length, growth, tables, refs, terms."""
    coord_floor = q.get("min_coords_per_chapter")
    if coord_floor is not None:
        check(
            "chapter_coords",
            min(v["coords"] for v in body.values()) >= int(coord_floor),
            f"min {min(v['coords'] for v in body.values())}",
        )
    if ladder:
        check(
            "chapter_ladder",
            all(v["ladder"] == len(ladder) for v in body.values()),
            f"a body chapter misses a ladder layer (of {len(ladder)})",
        )
    lines_min, lines_max, _declared = chapter_lines_band()
    check(
        "chapter_length",
        all(lines_min <= v["lines"] <= lines_max for v in body.values()),
        f"outside {lines_min}-{lines_max} 非空行: "
        f"{[n for n, v in body.items() if not lines_min <= v['lines'] <= lines_max]}",
    )
    recorded = _baseline.load_counts(BASELINE_NAME)
    if recorded is not None:
        limit = growth_limit_pct()
        # a file the ledger never recorded has a recorded count of zero, so a new one
        # is growth: a chapter cannot pass by being absent from the baseline
        grown = [
            f"{n}: {v['lines']} 非空行 > 记录值 {recorded.get(n, 0)} 的 +{limit:g}%"
            for n, v in sorted(body.items())
            if v["lines"] > recorded.get(n, 0) * (1 + limit / 100)
        ]
        check("chapter_growth", not grown, "; ".join(grown))
    check(
        "table_rows",
        max(v["max_table_rows"] for v in per_file.values()) <= write_checks.table_row_budget(),
        f"max {max(v['max_table_rows'] for v in per_file.values())}",
    )
    check(
        "cross_refs",
        all(v["cross_refs"] >= 1 for v in per_file.values()),
        "a file has no cross reference",
    )
    check(
        "terms",
        min(v["terms"] for v in per_file.values()) >= q.get("min_terms_per_chapter", 5),
        f"min {min(v['terms'] for v in per_file.values())}",
    )
    # the floor lives in `[thresholds]` and `exercises.py` judges the same number;
    # a second copy under [quality] let a chapter pass one gate and fail the other
    floor = int(_config.THRESHOLDS.get("exercises_min_per_chapter", 3))
    check(
        "exercises",
        min(v["exercises"] for v in per_file.values()) >= floor,
        f"min {min(v['exercises'] for v in per_file.values())} < {floor}",
    )

def _shape_problems(totals: dict, quality: dict, check) -> None:
    shape = totals.get("shape") or {}
    for label, key, bound, word in (
        ("shape_level2", "max_level2_per_chapter", "level2", ">"),
        ("shape_level3", "min_level3_per_chapter", "level3", "<"),
        ("shape_fences", "min_fences_per_chapter", "fences", "<"),
        ("shape_table_rows", "max_table_rows_per_chapter", "table_rows", ">"),
    ):
        limit = float(quality.get(key, 0) or 0)
        if limit <= 0:
            continue
        value = float(shape.get(bound) or 0.0)
        ok = value <= limit if word == ">" else value >= limit
        check(label, ok, f"mean {value} {word} {limit} per chapter")

def failures(report: dict) -> list[str]:
    """Threshold checks from config.json -> [quality]."""
    q = _config.POLICY.get("quality", {})
    totals, per_file = report["totals"], report["per_file"]
    problems: list[str] = []

    def check(name: str, ok: bool, detail: str) -> None:
        if not ok:
            problems.append(f"{name}: {detail}")

    ladder = ladder_names()
    body = {n: v for n, v in per_file.items() if n.startswith("ch")}
    check(
        "duplicate_ratio",
        totals["duplicate_ratio"] <= _duplicate_limit(),
        f"{totals['duplicate_ratio']}% > {_duplicate_limit()}%",
    )
    merged = report.get("merged")
    if merged is not None:
        check(
            "merged_duplicate_ratio",
            merged["duplicate_ratio"] <= _duplicate_limit(),
            f"合并稿 {merged['name']} 重复句比 {merged['duplicate_ratio']}%"
            f"（{merged['duplicate_sentences']} 句）> {_duplicate_limit()}%",
        )
    if q.get("max_template_line_ratio") is not None:
        max_template = float(q["max_template_line_ratio"])
        check(
            "template_line_ratio",
            float(totals.get("template_line_ratio") or 0.0) <= max_template,
            f"{totals.get('template_line_ratio')}% > {max_template:g}%",
        )
    if q.get("max_cross_chapter_template_lines") is not None:
        max_cross = int(q["max_cross_chapter_template_lines"])
        repeated_lines = int(totals.get("cross_chapter_template_lines") or 0)
        check(
            "cross_chapter_template_lines",
            repeated_lines <= max_cross,
            f"{repeated_lines} > {max_cross}",
        )
    reader_view = report.get("reader_view")
    if reader_view is not None and q.get("max_reader_markers") is not None:
        max_markers = int(q["max_reader_markers"])
        check(
            "reader_view_markers",
            int(reader_view.get("count") or 0) <= max_markers,
            f"{reader_view.get('name')} 含 {reader_view.get('count')} 个内部标记 > {max_markers}",
        )
    check(
        "avg_sentence_chars",
        totals["avg_sentence_chars"] <= _avg_sentence_limit(q),
        f"{totals['avg_sentence_chars']} > {_avg_sentence_limit(q)}",
    )
    check(
        "long_lines",
        totals["long_lines"] <= q.get("max_long_lines", 40),
        f"{totals['long_lines']} > {q.get('max_long_lines', 40)}",
    )
    narrative_floor = float(q.get("narrative_ratio_min", 0) or 0)
    if narrative_floor > 0:
        check(
            "narrative_ratio",
            float(totals.get("narrative_ratio") or 0.0) >= narrative_floor,
            f"{totals.get('narrative_ratio')} < {narrative_floor}",
        )
    mechanism_floor = int(q.get("mechanism_sections_min", 0) or 0)
    if mechanism_floor > 0 and body:
        low = min(int(row.get("mechanism_sections") or 0) for row in body.values())
        check(
            "mechanism_sections",
            low >= mechanism_floor,
            f"min {low} < {mechanism_floor}",
        )
    if q.get("max_duplicate_excerpts") is not None:
        limit_excerpts = int(q.get("max_duplicate_excerpts") or 0)
        check(
            "duplicate_excerpts",
            int(totals.get("duplicate_excerpts") or 0) <= limit_excerpts,
            f"{totals.get('duplicate_excerpts')} > {limit_excerpts}",
        )
    keyword_floor = float(q.get("min_mechanism_keyword_pct", 0) or 0)
    if (
        keyword_floor > 0
        and body
        and (
            mechanism_floor > 0
            or any(int(row.get("mechanism_sections") or 0) for row in body.values())
        )
    ):
        values = [
            float(row.get("mechanism_keyword_coverage"))
            for row in body.values()
            if row.get("mechanism_keyword_coverage") is not None
        ]
        if values:
            low_pct = min(values)
            check(
                "mechanism_keyword_coverage",
                low_pct >= keyword_floor,
                f"min {low_pct:.1f}% < {keyword_floor:g}%",
            )
    depth_floor = float(q.get("min_mechanism_depth_pct", 0) or 0)
    if depth_floor > 0 and body:
        depth_rows = [row for row in body.values() if int(row.get("mechanism_depth_total") or 0)]
        if depth_rows:
            low_pct = min(float(row.get("mechanism_depth_pct") or 0.0) for row in depth_rows)
            check(
                "mechanism_depth",
                low_pct >= depth_floor,
                f"core mechanism entry/state coverage {low_pct:.1f}% < {depth_floor:g}%",
            )
        if depth_rows:
            thin = []
            for dim in ("state", "branch", "step"):
                covered_dim = sum(int(row.get(f"mechanism_depth_{dim}") or 0) for row in depth_rows)
                total_dim = sum(int(row.get("mechanism_depth_total") or 0) for row in depth_rows)
                if total_dim and covered_dim / total_dim < 0.5:
                    thin.append(f"{dim} {covered_dim}/{total_dim}")
            check(
                "mechanism_dimensions",
                not thin,
                "core methods lack concrete evidence: " + "、".join(thin),
            )
    min_diagrams = int(q.get("min_diagrams_per_chapter", 0) or 0)
    if min_diagrams > 0 and body:
        low_diagrams = min(int(row.get("diagrams") or 0) for row in body.values())
        check(
            "chapter_diagrams",
            low_diagrams >= min_diagrams,
            f"min {low_diagrams} < {min_diagrams}",
        )
    max_title = int(q.get("max_title_chars", 0) or 0)
    if max_title > 0 and body:
        longest = max(int(row.get("title_chars") or 0) for row in body.values())
        check("chapter_title_chars", longest <= max_title, f"max {longest} > {max_title}")
    max_coords = int(q.get("max_coordinates_per_prose_section", 0) or 0)
    if max_coords > 0 and body:
        densest = max(int(row.get("max_section_coords") or 0) for row in body.values())
        check(
            "section_coordinate_density",
            densest <= max_coords,
            f"max {densest} > {max_coords}",
        )
    max_bare = int(q.get("max_bare_diagrams", 0) or 0)
    if max_bare >= 0 and body:
        bare = sum(int(row.get("bare_diagrams") or 0) for row in body.values())
        check("bare_diagrams", bare <= max_bare, f"{bare} > {max_bare}")
    _shape_problems(totals, q, check)
    defects = totals.get("defects") or {}
    for label, key in quality_defects.GATE_DEFECT_LABELS:
        value = int(defects.get(key) or 0)
        check(label, value == 0, f"{value} 处")
    if body:
        _body_problems(body, per_file, ladder, q, check)
    return problems

def record_growth_baseline(report: dict) -> int:
    """Write today's per-file non-blank line count as the growth ratchet's floor.

    Body files only: an appendix is a table a reader looks things up in, and a tenth more
    rows is an edit, not a chapter that ran away.
    """
    files = {
        name: value["lines"] for name, value in report["per_file"].items() if name.startswith("ch")
    }
    _baseline.save_at(
        _baseline.path_for(BASELINE_NAME),
        {"files": files},
        note="正文每文件的非空行数记录值：只许长 max_chapter_growth_pct，附录不在内。",
        gate="book_quality",
        kind="records",
        keyed_by="manuscript-path",
    )
    print(f"chapter-lines baseline updated: {len(files)} 个正文文件")
    return 0

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--warn-only", action="store_true", help="always exit 0")
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="record today's per-file non-blank line count as the growth baseline",
    )
    args = parser.parse_args(argv)

    report = measure()
    if args.update_baseline:
        return record_growth_baseline(report)
    problems = failures(report)
    report["reviewer_readiness"] = reviewer_readiness(report, problems)

    if args.json:
        print(json.dumps({"report": report, "problems": problems}, ensure_ascii=False, indent=2))
        return 0 if (not problems or args.warn_only) else 1

    t = report["totals"]
    configured = "" if "long_line_chars" in _config.THRESHOLDS else "（默认值）"
    lines_min, lines_max, declared = chapter_lines_band()
    print("=" * 72)
    print(
        f"技术图书质量度量  文件 {t['files']}  行 {t['lines']}  坐标 {t['coords']}  "
        f"重复句 {t['duplicate_sentences']}（{t['duplicate_ratio']}%）"
    )
    print(f"超长行 > {t['long_line_chars']} 字{configured}，共 {t['long_lines']} 行")
    merged = report.get("merged")
    if merged is None:
        print(
            f"重复句（合并稿）：{os.path.basename(_config.merged_md())} 未生成，"
            "跳过（build 后再判）"
        )
    else:
        print(
            f"重复句（合并稿）：{merged['duplicate_sentences']}"
            f"（{merged['duplicate_ratio']}%）← {merged['name']}"
        )
    readiness = report.get("reviewer_readiness") or {}
    print(
        f"叙述/结构比 {t['narrative_ratio']:.3f}（叙述 {t['narrative_lines']} 行 / "
        f"结构 {t['structure_lines']} 行），机制叙事小节 {t['mechanism_sections']} 个，"
        f"评审批阅就绪度 {readiness.get('score', 0)}（{readiness.get('ready')}）"
    )
    print(
        f"章长区间 {lines_min}-{lines_max} 非空行/文件"
        f"{'（书声明）' if declared else '（默认值：书未声明 chapter_lines）'}"
    )
    if _baseline.load_counts(BASELINE_NAME) is None:
        print("增速棘轮：未记录（只报读数，不判；`--update-baseline` 记账）")
    else:
        print(f"增速棘轮：相对记录值只许长 {growth_limit_pct():g}%")
    print("=" * 72)
    ladder = ladder_names()
    for name, v in report["per_file"].items():
        print(
            f"  {name:<34} 行 {v['lines']:>4}  坐标 {v['coords']:>3}  "
            f"阶梯 {v['ladder']}/{len(ladder) if ladder else 'n/a'}  "
            f"表 {v['max_table_rows']:>2}  引用 {v['cross_refs']}  练习 {v['exercises']}  术语 {v['terms']}"
        )
    if problems:
        print("\n未达标：")
        for problem in problems:
            print(f"  - {problem}")
        if not args.warn_only:
            return 1
    else:
        print("\n✅ 技术图书质量度量全部达标")
    return 0

if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
