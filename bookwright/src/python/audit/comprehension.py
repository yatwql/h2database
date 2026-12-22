#!/usr/bin/env python3
"""Reader-side gate: the rates that say a section can be followed, judged with a ratchet.

Three proxies are stable enough to gate: a section opens with a conclusion, an excerpt is
followed by an explanation, a figure is referred to by the prose. The floors live in
`style.json [comprehension]` (percent; 0 means "report only") and the per-chapter rates
are recorded in `data/baselines/`, so a chapter may improve freely and never quietly slip
back. The other three proxies stay report-only: judging them needs semantics, not
counting.

The measurement itself is `lib/reader.py` — the proposal valve re-measures with the same
functions before it accepts a rewrite.

Usage:
  python audit/comprehension.py                 # report per chapter
  python audit/comprehension.py --check         # judge floors + ratchet (the gate step)
  python audit/comprehension.py --update-baseline
  python audit/comprehension.py --json
  python audit/comprehension.py --target 'ch6*.md'
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _facts, _fsutil, reader

# What this gate reads, for `audit/judgement_map.py`: 术语首现按段落判，段内有定义标记即算；「：」本身就是标记之一.
READS = {
    "unit": "paragraph",
    "marks": "：是指指的是即",
    "baseline": "comprehension",
    "writer": "--update-baseline",
}

# Re-exported so the gate and its tests read one name; the bodies live in lib/reader.py.
METRICS = reader.METRICS
save_baseline = reader.save_baseline
measure_chapter = reader.measure_chapter
chapter_blocks = reader.chapter_blocks
summarise = reader.summarise
floors = reader.floors
problems = reader.problems
obstacles = reader.obstacles
settings = reader.settings


def _rows(target: str | None) -> list[dict]:
    paths = (
        sorted(glob.glob(os.path.join(_config.MANUSCRIPT_DIR, target)))
        if target
        else _config.chapter_files(include_cover=False)
    )
    rows: list[dict] = []
    config = settings()
    for path in paths:
        if not os.path.isfile(path):
            continue
        lines = _facts.strip_type_index(_fsutil.read_text(path)).splitlines()
        for title, block in chapter_blocks(lines):
            row = measure_chapter(title, block, config)
            row["file"] = os.path.basename(path)
            rows.append(row)
    return rows


def explain_terms(target: str | None) -> int:
    """Print, per chapter, the terms whose first paragraph does not define them.

    The rate says a chapter fell below its record; it does not say which term to look at.
    This does: the term, and the paragraph a reader meets it in, so the fix is a rewrite
    of one paragraph rather than a hunt through the chapter.
    """
    config = settings()
    paths = (
        sorted(glob.glob(os.path.join(_config.MANUSCRIPT_DIR, target)))
        if target
        else _config.chapter_files(include_cover=False)
    )
    total = 0
    for path in paths:
        if not os.path.isfile(path):
            continue
        lines = _facts.strip_type_index(_fsutil.read_text(path)).splitlines()
        for title, block in chapter_blocks(lines):
            details = reader.term_details(block, config)
            missing = [item for item in details if not item["defined"]]
            total += len(missing)
            if not missing:
                continue
            print(
                f"{title}（{os.path.basename(path)}）：{len(missing)}/{len(details)} "
                "个术语的首现段落没有定义标记"
            )
            for item in missing:
                print(f"  - {item['term']}：{item['paragraph']}")
    if not total:
        print("每个术语的首现段落都带定义标记")
    return 0


def note_drift(rows: list[dict]) -> None:
    """Name chapters whose recorded rates and today's reading disagree; a prompt only."""
    recorded = reader.recorded()
    for row in rows:
        prior = recorded.get(row["chapter"])
        if not prior:
            continue
        current = {key: float(row.get(key) or 0) for key, _label in reader.METRICS}
        for line in _baseline.drift(current, prior, pct=_baseline.drift_pct()):
            print(
                f"  复核：{row['chapter']} {line}（记录值与实测差得远；重记走 --update-baseline）"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--explain",
        action="store_true",
        help="print the terms whose first paragraph does not define them",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="judge the book-level floors and the per-chapter ratchet",
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="record the current per-chapter rates (the ratchet)",
    )
    parser.add_argument("--target", metavar="GLOB", help="restrict to matching manuscript files")
    args = parser.parse_args(argv)

    if args.explain:
        return explain_terms(args.target)

    rows = _rows(args.target)

    if args.update_baseline:
        save_baseline(rows)
        print(
            f"已记录 {len(rows)} 章的读者侧读数 → "
            f"{os.path.relpath(reader.baseline_path(), _config.TOOLCHAIN_ROOT)}"
        )
        return 0

    if args.check:
        found = problems(rows)
        if args.json:
            print(
                json.dumps(
                    {
                        "count": len(found),
                        "problems": found,
                        "book": summarise(rows),
                        "floors": floors(),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 1 if found else 0
        book = summarise(rows)
        for key, label in METRICS:
            floor = floors().get(key, 0)
            marker = f"（下限 {floor:.1f}%）" if floor else "（只报数）"
            print(f"  {label:<10} {book[key]:>6.1f}% {marker}")
        if found:
            print(f"\n读者侧问题 {len(found)} 处：")
            for problem in found:
                print(f"  - {problem}")
            return 1
        note_drift(rows)
        print("\n✅ 读者侧读数不低于下限与记录值")
        return 0

    if args.json:
        print(json.dumps({"chapters": rows}, ensure_ascii=False, indent=2))
        return 0
    if not rows:
        print("  没有可度量的章节")
        return 0
    print(f"读者侧度量：{len(rows)} 章（阈值默认 0 = 只报数）\n")
    print("  " + f"{'章':<18}" + "  ".join(f"{label:>8}" for _key, label in METRICS))
    for row in rows:
        print(
            "  "
            + f"{row['chapter'][:16]:<18}"
            + "  ".join(f"{row[key]:>8.1f}" for key, _label in METRICS)
        )
    print("\n每章最弱三项（修改入口）：")
    for row in rows:
        weak = "、".join(f"{label} {value:.0f}%" for label, value in obstacles(row))
        print(f"  {row['chapter'][:16]:<18} {weak}")
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
