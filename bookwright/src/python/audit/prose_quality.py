#!/usr/bin/env python3
"""Prose-level quality scoring for a technical book.

Structural gates answer "is the book valid"; this answers "does it read like a
professional software book": sentence length distribution, paragraph shape,
list/bullet ratio, example density, section depth, table hygiene, terminology
linkage, navigation and uniqueness.

Each dimension scores 0-100; the report prints the composite and the weakest
dimensions. Thresholds live in style.json -> [prose]; the length above which a sentence
counts as long is a reading of its own and lives in base.json -> [toolchain].

Usage:
  python prose_quality.py            # report + exit code
  python prose_quality.py --json
  python prose_quality.py --warn-only
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import (
    _baseline,
    _config,
    _errors,
    _fsutil,
    _mdutil,
    _sentences,
)
from lib import (
    metrics as _metrics,
)

# What this gate reads, for `audit/judgement_map.py`: 句子按合并后的段落读（折行不动读数），行数类指标仍按物理行.
READS = {
    "unit": "paragraph / line",
    "marks": "。！？",
    "baseline": "prose_chapters",
    "writer": "--update-baseline",
}

LIST_RE = _mdutil.LIST_ITEM_PREFIX_RE

# A sentence this long reads as a run-on. The bounded reading is the same for every book,
# but the boundary is a property of the book's prose, so `[toolchain] long_sentence_chars`
# decides it and this literal is only the fallback a book that does not set the key gets.
LONG_SENTENCE_CHARS = 60


def long_sentence_chars() -> int:
    """Chars above which a sentence counts as long (config first, declared fallback)."""
    try:
        return int(_config.THRESHOLDS.get("long_sentence_chars", LONG_SENTENCE_CHARS))
    except (TypeError, ValueError):  # a mistyped knob is not a reason to lose the report
        return LONG_SENTENCE_CHARS


def _score(value: float, good: float, bad: float, *, higher_is_better: bool = True) -> float:
    """Linear score between the 'good' and 'bad' anchors, clamped to 0-100."""
    if higher_is_better:
        if value >= good:
            return 100.0
        if value <= bad:
            return 0.0
        return 100.0 * (value - bad) / max(1e-9, good - bad)
    if value <= good:
        return 100.0
    if value >= bad:
        return 0.0
    return 100.0 * (bad - value) / max(1e-9, bad - good)


def _table_metrics(text: str) -> tuple[int, int, int]:
    """(body rows, empty cells, ragged rows) for every table in the text.

    Consecutive rows are grouped so column counts are compared per table rather
    than across the whole file.
    """
    tables: list[list[str]] = []
    current: list[str] = []
    for line in text.split("\n"):
        if line.startswith("|"):
            current.append(line)
        elif current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)

    rows_with_cells = 0
    empty_cells = 0
    ragged = 0
    for table in tables:
        body = [r for r in table if not re.match(r"^\|[\s:|-]+\|$", r)]
        rows_with_cells += len(body)
        if not body:
            continue
        # one authority for cell boundaries: `lib/_mdutil.table_cells` honours `\|`,
        # so an escaped pipe is a cell's content and not a ragged row
        cells = [_mdutil.table_cells(r) for r in body]
        widths = {len(row) for row in cells}
        if len(widths) > 1:
            ragged += len(body)
        empty_cells += sum(1 for row in cells if any(not cell for cell in row))
    return rows_with_cells, empty_cells, ragged


def _sentence_counts(sentences: list[str]) -> dict:
    """The four sentence-level numbers one file contributes."""
    count = max(1, len(sentences))
    limit = long_sentence_chars()
    return {
        "sentences": len(sentences),
        "avg_sentence": round(sum(map(len, sentences)) / count, 1),
        "long_sentence_chars": limit,
        "long_sentence_ratio": round(100 * sum(1 for s in sentences if len(s) > limit) / count, 1),
    }


def _file_metrics(path: str) -> tuple[str, dict, list[str], int]:
    """(name, metrics, duplicate keys, bad rows) for one manuscript file.

    ``bad rows`` counts rows with an empty cell plus the rows of a ragged table:
    both make a table unreadable in the rendered book.
    """
    text = _fsutil.read_text(path)
    name = os.path.basename(path)
    prose = _mdutil.prose_only(text)
    prose_lines = [line for line in prose.split("\n") if line.strip()]
    # the sentences come from the rejoined paragraphs, so the manuscript's line wrap
    # moves no reading: `lines`, `paragraphs` and `bullet_ratio` stay per physical line
    sentences = _sentences.prose_sentences(text)
    paragraphs = [b for b in re.split(r"\n\s*\n", prose) if b.strip()]
    bullets = len(LIST_RE.findall(prose))
    rows_with_cells, empty_cells, ragged = _table_metrics(text)

    dup_keys = []
    for sentence in sentences:
        key = _mdutil.TERM_KEY_RE.sub("", sentence)[:40]
        if len(key) > 20:
            dup_keys.append(key)

    metrics = {
        "lines": len(prose_lines),
        **_sentence_counts(sentences),
        "paragraphs": len(paragraphs),
        "avg_paragraph": round(sum(len(p) for p in paragraphs) / max(1, len(paragraphs)), 1),
        "bullet_ratio": round(100 * bullets / max(1, len(prose_lines)), 1),
        "coords": _mdutil.coord_count(text),
        "h2": len(_mdutil.HEADING_LEVEL_RE[2].findall(text)),
        "h3": len(_mdutil.HEADING_LEVEL_RE[3].findall(text)),
        "table_rows": rows_with_cells,
        "empty_cells": empty_cells,
        "thin_sections": _metrics.manuscript(path)["thin_sections"],
    }
    return name, metrics, dup_keys, empty_cells + ragged


def _totals(
    per_file: dict[str, dict], dup_index: dict[str, set[str]], all_rows: int, bad_rows: int
) -> dict:
    duplicated = sum(1 for files in dup_index.values() if len(files) > 1)
    dupe_ratio = round(100 * duplicated / max(1, len(dup_index)), 1)
    body = {name: v for name, v in per_file.items() if name.startswith("ch")}
    body_metrics = body or per_file
    count = max(1, len(per_file))
    body_count = max(1, len(body_metrics))
    return {
        "files": len(per_file),
        "lines": sum(v["lines"] for v in per_file.values()),
        "coords": sum(v["coords"] for v in per_file.values()),
        # sentence readability is graded on body chapters; appendix narratives
        # are long-form case studies with a different tolerable shape
        "avg_sentence": round(
            sum(v["avg_sentence"] for v in body_metrics.values()) / body_count, 1
        ),
        "long_sentence_ratio": round(
            sum(v["long_sentence_ratio"] for v in body_metrics.values()) / body_count, 1
        ),
        # the length that counted as long, so the ratio above has a stated boundary
        "long_sentence_chars": long_sentence_chars(),
        "avg_paragraph": round(sum(v["avg_paragraph"] for v in per_file.values()) / count, 1),
        "bullet_ratio": round(sum(v["bullet_ratio"] for v in per_file.values()) / count, 1),
        "duplicate_ratio": dupe_ratio,
        "empty_cell_ratio": round(100 * bad_rows / max(1, all_rows), 1),
        "h3_per_file": round(sum(v["h3"] for v in per_file.values()) / count, 1),
        "coords_per_file": round(sum(v["coords"] for v in per_file.values()) / count, 1),
    }


def measure() -> dict:
    """Per-file and aggregate prose metrics."""
    per_file: dict[str, dict] = {}
    dup_index: dict[str, set[str]] = {}
    all_rows = 0
    bad_rows = 0

    for path in _config.chapter_files(include_cover=False):
        name, metrics, dup_keys, file_bad_rows = _file_metrics(path)
        all_rows += metrics["table_rows"]
        bad_rows += file_bad_rows
        for key in dup_keys:
            dup_index.setdefault(key, set()).add(name)
        per_file[name] = metrics

    return {"totals": _totals(per_file, dup_index, all_rows, bad_rows), "per_file": per_file}


def score(report: dict) -> tuple[float, dict[str, float]]:
    """Composite 0-100 score plus per-dimension scores."""
    t = report["totals"]
    p = _config.STYLE_POLICY.get("prose", {})
    dims = {
        "sentence_length": _score(
            t["avg_sentence"],
            p.get("avg_sentence_good", 28),
            p.get("avg_sentence_bad", 45),
            higher_is_better=False,
        ),
        "long_sentence_ratio": _score(
            t["long_sentence_ratio"],
            p.get("long_ratio_good", 8),
            p.get("long_ratio_bad", 30),
            higher_is_better=False,
        ),
        "paragraph_length": _score(
            t["avg_paragraph"],
            p.get("paragraph_good_min", 80),
            (_config.STYLE_POLICY.get("style_rules") or {}).get("max_paragraph_chars", 420),
            higher_is_better=True,
        ),
        "bullet_ratio": _score(
            t["bullet_ratio"],
            p.get("bullet_good", 12),
            p.get("bullet_bad", 60),
            higher_is_better=False,
        ),
        "example_density": _score(
            t["coords_per_file"], p.get("coords_good", 20), p.get("coords_bad", 4)
        ),
        "section_depth": _score(t["h3_per_file"], p.get("h3_good", 6), p.get("h3_bad", 0)),
        "uniqueness": _score(
            t["duplicate_ratio"], p.get("dup_good", 5), p.get("dup_bad", 20), higher_is_better=False
        ),
        "table_hygiene": _score(
            t["empty_cell_ratio"],
            p.get("table_good", 0),
            p.get("table_bad", 20),
            higher_is_better=False,
        ),
    }
    return round(sum(dims.values()) / len(dims), 1), {k: round(v, 1) for k, v in dims.items()}


BASELINE = "prose_chapters"  # base.json [baselines]; one long-sentence ratio per chapter


def chapter_ratchet(report: dict, *, update: bool = False) -> list[str]:
    """Chapters that read longer than their own record; `--update-baseline` records.

    A single cap for every chapter used to sit above this table. It could not decide
    anything — at 64% the worst chapter (23%) would have had to triple before it fired,
    while the same reading called a book bad at 31% — and two numbers for one question
    means the looser one answers. The record per chapter is the judgment: it moves only
    down, and it is the number the book agreed to.
    """
    current = {
        name: row["long_sentence_ratio"]
        for name, row in (report.get("per_file") or {}).items()
        if "long_sentence_ratio" in row
    }
    current_thin = {
        name: int(row.get("thin_sections") or 0)
        for name, row in (report.get("per_file") or {}).items()
        if "thin_sections" in row
    }
    path = _baseline.path_for(BASELINE)
    if update:
        _baseline.save_at(
            path,
            {
                "chapters": dict(sorted(current.items())),
                "thin_sections": dict(sorted(current_thin.items())),
            },
            note=(
                "Per-chapter long-sentence ratio and thin-section counts. "
                "Only review raises these numbers."
            ),
            gate="prose_quality",
            kind="counts",
            keyed_by="manuscript-file",
        )
        return []
    recorded = recorded_ratios(path)
    # A ratio of one-sentence granularity drifts by a tenth on an ordinary edit; a band
    # keeps that noise from failing the run, exactly as `pdf_cjk_spacing_tolerance` does
    # for the reading beside it. A real regression still has to be many sentences.
    band = float(_config.THRESHOLDS.get("prose_ratio_tolerance", 0.5))
    recorded_thin = recorded_thin_sections(path)
    problems = [
        f"{name}：长句比 {value:g}% > 记录 {recorded[name]:g}%（容差 {band:g} 个百分点）"
        for name, value in sorted(current.items())
        if name in recorded and value > float(recorded[name]) + band
    ]
    problems.extend(
        f"{name}：薄节 {value} > 记录 {recorded_thin[name]}"
        for name, value in sorted(current_thin.items())
        if name in recorded_thin and value > int(recorded_thin[name])
    )
    return problems


def recorded_ratios(path: str | None = None) -> dict[str, float]:
    """The per-chapter ratio this book agreed to; empty when nothing was recorded."""
    chapters = _baseline.load_at(path or _baseline.path_for(BASELINE)).get("chapters")
    return dict(chapters) if isinstance(chapters, dict) else {}


def recorded_thin_sections(path: str | None = None) -> dict[str, int]:
    """The per-chapter thin-section counts recorded beside the prose ratios."""
    thin = _baseline.load_at(path or _baseline.path_for(BASELINE)).get("thin_sections")
    return dict(thin) if isinstance(thin, dict) else {}


def unrecorded(report: dict, recorded: dict[str, float]) -> list[str]:
    """Chapters the ratchet holds no record for: no cap of their own, no fall to judge.

    `chapter_ratchet()` rightly judges only what the book agreed a number for, but the gap
    it leaves was invisible: a chapter that arrived after the last recording reads exactly
    like a chapter that held its number. The count ratchets have no such hole — a key the
    ledger never recorded counts as zero accepted, which is stricter, not looser
    (`lib._baseline.ratchet`) — so this line exists where the missing row means a pass.
    """
    return _baseline.unrecorded(
        sorted(
            name
            for name, row in (report.get("per_file") or {}).items()
            if "long_sentence_ratio" in row
        ),
        recorded,
    )


def note_unrecorded(report: dict) -> None:
    """Name the chapters the ratchet has no record for; silent when there are none.

    Called after the report's numbers, and after `--update-baseline` has rewritten the
    file: a recording that just happened leaves nothing to name, which is the one place
    the two kinds of silence can be told apart.
    """
    for name in unrecorded(report, recorded_ratios()):
        print(f"  未记录：{name}（基线里没有这一章，只报读数；--update-baseline 记下当前读数）")


def note_drift(report: dict) -> None:
    """Name chapters whose record and today's reading disagree; a prompt, not a verdict.

    The ratchet only sees a number rising past its record, so a record far *above* today's
    reading — the stale case — prints nothing and looks like a held one.
    """
    current = {
        name: row["long_sentence_ratio"]
        for name, row in (report.get("per_file") or {}).items()
        if "long_sentence_ratio" in row
    }
    for line in _baseline.drift(current, recorded_ratios(), pct=_baseline.drift_pct()):
        print(f"  复核：{line}（记录值与实测差得远；重记走 --update-baseline）")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--warn-only", action="store_true")
    parser.add_argument("--update-baseline", action="store_true")
    parser.add_argument(
        "--ratchet",
        action="store_true",
        help="judge only the per-chapter record and stop; the step the gates run",
    )
    args = parser.parse_args(argv)

    report = measure()
    if args.ratchet:
        # A gate step reads nothing but the ratchet: the composite is an editorial
        # scoreboard (the scorecard reads it), while this is the reading that catches
        # one chapter getting harder to read while the book average stands still.
        drops = chapter_ratchet(report, update=args.update_baseline)
        for line in drops:
            print(f"  FAIL {line}")
        note_unrecorded(report)
        if drops:
            print("\n记录只许降：把这一章的长句切开，或按评审重记（--update-baseline）。")
            return 1
        print("✅ 逐章长句比与薄节未超记录值")
        return 0
    composite, dims = score(report)
    try:
        target = float(_config.STYLE_POLICY.get("prose", {}).get("min_composite", 80))
    except (TypeError, ValueError):  # a mistyped knob is not a reason to lose the report
        target = 80.0

    if args.json:
        print(
            json.dumps(
                {"composite": composite, "dimensions": dims, "totals": report["totals"]},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if composite >= target or args.warn_only else 1

    print("=" * 72)
    print(f"技术图书文风评分  综合 {composite}/100  目标 {target}")
    print("=" * 72)
    for name, value in sorted(dims.items(), key=lambda kv: kv[1]):
        bar = "#" * int(value / 5)
        print(f"  {name:<22} {value:>5.1f}  {bar}")
    t = report["totals"]
    configured = "" if "long_sentence_chars" in _config.THRESHOLDS else "（默认值）"
    print(
        f"\n平均句长 {t['avg_sentence']} 字 | 长句比 {t['long_sentence_ratio']}%"
        f"（>{t['long_sentence_chars']} 字{configured}）| "
        f"段长 {t['avg_paragraph']} 字 | 列表占比 {t['bullet_ratio']}% | "
        f"每章坐标 {t['coords_per_file']} | 每章小节 {t['h3_per_file']} | "
        f"重复句 {t['duplicate_ratio']}%"
    )
    if args.update_baseline:
        chapter_ratchet(report, update=True)
    else:
        note_drift(report)
    per_file = report.get("per_file") or {}
    recorded = recorded_ratios()
    print("\n逐章长句比（记录值，只许降）：")
    for name, row in sorted(
        per_file.items(), key=lambda kv: -kv[1].get("long_sentence_ratio", 0.0)
    ):
        value = row.get("long_sentence_ratio", 0.0)
        was = recorded.get(name)
        mark = "FAIL" if was is not None and value > float(was) else "  ok"
        shown = f"记录 {float(was):g}%" if was is not None else "未记录"
        print(f"  {mark} {name:<34} {value:>5.1f}%  {shown}")
    drops = chapter_ratchet(report)
    for line in drops:
        print(f"  FAIL {line}")
    note_unrecorded(report)
    if drops and not args.warn_only:
        return 1
    if composite < target and not args.warn_only:
        print(f"\n未达目标（{composite} < {target}）")
        return 1
    print("\n✅ 文风评分达标")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
