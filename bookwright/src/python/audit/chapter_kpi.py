#!/usr/bin/env python3
"""One row per chapter: the five readings that show which chapter is the thin one.

A chapter can be thin in five different places, and every one of them is already measured
somewhere in the toolchain: source coordinates and figures per thousand lines
(`lib/metrics.py`), exercises (`lib/_mdutil.EXERCISE_RE`, the shape
`audit/book_quality.py` counts), the share of glossary terms whose first paragraph defines
them (`lib/reader.py`), and the average sentence (`lib/_sentences.py`). Read one at a
time, they never line up — nobody sees that the same chapter is thin in three of them.

This script prints them as one table, a chapter to a row, and names the reading each
column came from. It is a report, not a gate: no threshold judges a chapter and the exit
code does not depend on the numbers. Its one mark is `↓` on a cell below `LOW_RATIO` of
that column's cross-chapter mean, and only for the columns that carry a count or a rate;
average sentence length is shown and never judged.

A column a chapter has no reading for prints `—`, and the column mean skips it: a missing
reading is not a reading of nothing.

Usage:
  python audit/chapter_kpi.py            # the table
  python audit/chapter_kpi.py --json     # the same rows, structured

Exit codes: 0 always — a report states numbers, it does not judge them; 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdutil, _sentences, metrics, reader

# How far below its column's cross-chapter mean a cell has to sit to earn the mark. The
# number is the rule, so it is named once: the table, the printed rule and `--json` all
# quote this constant, and a reader who disagrees changes one line.
LOW_RATIO = 0.5

# The columns the mark applies to: two densities, a count and a rate. Average sentence
# length is a shape of the prose, not a share of the effort, so it is shown unjudged.
JUDGED = ("coords_per_k", "figures_per_k", "exercises", "term_defined_rate")
DISPLAY_ONLY = ("avg_sentence",)

# (key, table label): the order a reader scans the row in.
COLUMNS = (
    ("chapter", "章"),
    ("lines", "行数"),
    ("coords_per_k", "坐标/千行"),
    ("figures_per_k", "图/千行"),
    ("exercises", "练习数"),
    ("term_defined_rate", "术语首现定义率%"),
    ("avg_sentence", "均句（字）"),
)

# Which measurement each column comes from. One dict, two readers: the `来源` lines under
# the table and the `sources` field of `--json`, so the two cannot describe a column
# differently.
SOURCES = {
    "lines": "lib/metrics.py manuscript_tree()['chapters'] 的 lines",
    "coords_per_k": "lib/metrics.py manuscript_tree()['chapters'] 的 coords ÷ lines × 1000",
    "figures_per_k": "lib/metrics.py manuscript_tree()['chapters'] 的 figures ÷ lines × 1000",
    "exercises": "lib/_mdutil.py EXERCISE_RE 的匹配行数（audit/book_quality.py 数的同一个形状）",
    "term_defined_rate": "lib/reader.py measure_chapter()['term_defined_rate']",
    "avg_sentence": "lib/_sentences.py prose_sentences() 分句后取字符均值（只展示，不判）",
}


def chapter_number(title: str) -> int | None:
    """The number a level-1 chapter heading carries, or `None` for an unnumbered one."""
    found = _mdutil.CHAPTER_REF_RE.search(title)
    return int(found.group(1)) if found else None


def per_1000(value: int | None, lines: int | None) -> float | None:
    """A count per thousand lines of the chapter it was counted in."""
    if value is None or not lines:
        return None
    return round(float(value) / lines * 1000, 2)


def avg_sentence_chars(sentences: list[str]) -> float | None:
    """The average length of a chapter's sentences, in characters."""
    if not sentences:
        return None
    return round(sum(map(len, sentences)) / len(sentences), 1)


def chapter_reading(title: str, lines: list[str], config: dict, measured: dict | None) -> dict:
    """One chapter's row, every cell taken from the function that owns that reading.

    `measured` is this chapter's entry in `metrics.manuscript_tree()['chapters']`, or
    `None` when the chapter is unnumbered and no per-chapter measurement covers it.
    """
    counted = measured or {}
    text = "\n".join(lines)
    rates = reader.measure_chapter(title, lines, config)
    return {
        "chapter": title,
        "number": chapter_number(title),
        "lines": counted.get("lines"),
        "coords_per_k": per_1000(counted.get("coords"), counted.get("lines")),
        "figures_per_k": per_1000(counted.get("figures"), counted.get("lines")),
        "exercises": len(_mdutil.EXERCISE_RE.findall(text)),
        # `term_defined_rate` is 0.0 for a chapter that meets no glossary term: no term
        # seen is not a rate of zero, so the cell stays empty.
        "term_defined_rate": rates["term_defined_rate"] if rates["terms"] else None,
        "avg_sentence": avg_sentence_chars(_sentences.prose_sentences(text)),
    }


def chapter_rows(blocks: list[tuple[str, list[str]]], measured: dict, config: dict) -> list[dict]:
    """Every chapter in reading order, one row each."""
    return [
        chapter_reading(
            title, lines, config, measured.get(chapter_number(title) or -1) if title else None
        )
        for title, lines in blocks
    ]


def column_means(rows: list[dict], columns: tuple[str, ...] = JUDGED) -> dict[str, float]:
    """Each column's cross-chapter mean, over the chapters that carry a reading."""
    means: dict[str, float] = {}
    for column in columns:
        values = [row[column] for row in rows if row.get(column) is not None]
        means[column] = round(sum(values) / len(values), 2) if values else 0.0
    return means


def low_cells(row: dict, means: dict[str, float]) -> list[str]:
    """The judged columns of this chapter that sit below `LOW_RATIO` of their mean."""
    return [
        column
        for column in JUDGED
        if row.get(column) is not None and row[column] < means[column] * LOW_RATIO
    ]


def report(rows: list[dict]) -> dict:
    """The rows, the means, the rule and the sources: what the table and `--json` print."""
    means = column_means(rows)
    return {
        "low_ratio": LOW_RATIO,
        "judged": list(JUDGED),
        "display_only": list(DISPLAY_ONLY),
        "means": means,
        "sources": dict(SOURCES),
        "chapters": [{**row, "low": low_cells(row, means)} for row in rows],
    }


def _cell(row: dict, key: str) -> str:
    """One cell as a reader writes it; `—` when the reading does not cover this chapter."""
    value = row.get(key)
    if value is None:
        return _mdutil.UNKNOWN_CELL
    if key == "chapter":
        return str(value)
    if key in ("coords_per_k", "figures_per_k", "avg_sentence"):
        return f"{value:.2f}" if key != "avg_sentence" else f"{value:.1f}"
    if key == "term_defined_rate":
        return f"{value:.1f}"
    return str(int(value))


def _pad(text: str, width: int, *, right: bool) -> str:
    """`text` padded to `width` print columns: a CJK character takes two of them."""
    fill = " " * max(width - _mdutil.display_width(text), 0)
    return fill + text if right else text + fill


def table(payload: dict) -> str:
    """The report as an aligned table, then the rule, the means and the sources."""
    header = [label for _key, label in COLUMNS]
    body = []
    for row in payload["chapters"]:
        cells = []
        for key, _label in COLUMNS:
            text = _cell(row, key)
            cells.append(f"{text} ↓" if key in row["low"] else text)
        body.append(cells)

    # the mark is part of the cell, so the column is as wide as its widest marked cell:
    # a number and the same number marked line up on the same decimal point
    widths = [
        max(_mdutil.display_width(row[index]) for row in [header, *body])
        for index in range(len(header))
    ]
    lines = [
        "  ".join(
            _pad(text, widths[index], right=index > 0) for index, text in enumerate(row)
        ).rstrip()
        for row in [header, *body]
    ]
    lines += ["", rule_line(payload), means_line(payload)]
    lines += [f"来源：{label} ← {source}" for label, source in source_lines()]
    return "\n".join(lines)


def rule_line(payload: dict) -> str:
    """The mark's rule, printed with the number it was applied with."""
    judged = "、".join(dict(COLUMNS)[column] for column in payload["judged"])
    shown = "、".join(dict(COLUMNS)[column] for column in payload["display_only"])
    return (
        f"判法：{judged} 低于该列跨章均值 {payload['low_ratio']:.0%} 时标 ↓（LOW_RATIO）；"
        f"{shown}只展示不判。这是报告，不设阈值、不影响退出码。"
    )


def means_line(payload: dict) -> str:
    """Each judged column's mean, so a reader can check a mark by hand."""
    cells = [f"{dict(COLUMNS)[column]} {payload['means'][column]:g}" for column in payload["judged"]]
    return "均值：" + "  ".join(cells)


def source_lines() -> list[tuple[str, str]]:
    """The `来源` lines: one per column, labelled as the table labels it."""
    return [(label, SOURCES[key]) for key, label in COLUMNS if key in SOURCES]


def collect() -> tuple[list[tuple[str, list[str]]], dict]:
    """This book's level-1 chapters, and `metrics`' per-chapter measurement beside them.

    Two readings, two enumerations: the chapters come from the manuscript's own level-1
    headings in the order the book declares its files, the per-chapter numbers from
    `metrics.manuscript_tree`, which reads the same headings by chapter number.
    """
    blocks = [
        (title, block)
        for path in _config.chapter_files(include_cover=False)
        for title, block in reader.chapter_blocks(_fsutil.read_lines(path))
    ]
    return blocks, metrics.manuscript_tree(_config.MANUSCRIPT_DIR)["chapters"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--json", action="store_true", help="输出同一份读数的结构")
    args = parser.parse_args(argv)

    blocks, measured = collect()
    payload = report(chapter_rows(blocks, measured, reader.settings()))
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(table(payload))
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
