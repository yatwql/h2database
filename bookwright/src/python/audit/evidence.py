#!/usr/bin/env python3
"""Evidence density: how much of a chapter a reader can check against the source.

`claims.py` judges one sentence; this judges a chapter. Three numbers say whether the
analysis is backed by the tree or merely sounds like it:

    coords      `path.ext:line` references per 1000 manuscript lines
    symbols     `Class.method(` claims per 1000 manuscript lines
    coverage    share of substantive paragraphs that carry either, or a `Class` in code

Thresholds live in `style.json [evidence]` and default to 0, which means *report only*:
the iteration that adds this measurement records where the book stands before any floor is
enforced. A threshold of 0 never fails; a positive one fails the chapter that is below it.

Modes:
  default   per-chapter numbers, marker of the threshold in force
  --json    the same numbers, machine-readable

Exit codes: 0 ok (or report-only), 1 a chapter is below a positive threshold.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _facts, _fsutil, _mdfigures, _mdutil

HEADING_RE = _mdutil.HEADING_PREFIX_RE
TABLE_RE = _mdutil.TABLE_PREFIX_RE
PARAGRAPH_MIN = 80


def thresholds() -> dict:
    """The floors in force, from the book's own policy."""
    table = _config.current().style_policy.get("evidence") or {}
    return {
        "coords": float(table.get("min_coords_per_1000_chars") or 0),
        "symbols": float(table.get("min_symbols_per_1000_chars") or 0),
        "coverage": float(table.get("min_paragraph_coverage_pct") or 0),
    }


def paragraphs(text: str) -> list[str]:
    """Substantive paragraphs: prose only, no fences, tables or headings."""
    out: list[str] = []
    buffer: list[str] = []
    lines = text.splitlines()
    in_fence = _mdutil.fence_mask(lines)
    for index, line in enumerate(lines):
        if in_fence[index]:
            buffer = []
            continue
        if HEADING_RE.match(line) or TABLE_RE.match(line):
            continue
        if line.strip():
            buffer.append(line.strip())
            continue
        joined = " ".join(buffer).strip()
        if len(joined) >= PARAGRAPH_MIN:
            out.append(joined)
        buffer = []
    joined = " ".join(buffer).strip()
    if len(joined) >= PARAGRAPH_MIN:
        out.append(joined)
    return out


def measured(path: str) -> dict:
    """The three numbers for one manuscript file.

    A relative path is read from the book root, so a caller can name a chapter the way the
    manuscript does instead of carrying an absolute path around.
    """
    target = path if os.path.isabs(path) else os.path.join(_config.TOOLCHAIN_ROOT, path)
    text = _facts.strip_type_index(_fsutil.read_text(target))
    # a figure's statement rows (源 / 省略 / 示意) are metadata the book now carries: they
    # add lines without adding prose or symbols, so counting them as body text would make
    # a chapter's density fall as its figures become honest
    body_lines = [row for row in text.splitlines() if not _mdfigures.statement_row(row)]
    lines = max(len(body_lines), 1)
    # The denominator is characters, not lines. A line is a typographic decision — the same
    # chapter wrapped at 60 columns has a third more lines and the same evidence — so a
    # reading per 1000 lines punishes wrapping and rewards leaving paragraphs unwrapped.
    chars = max(len("".join(body_lines).replace(" ", "")), 1)
    coords = len(_mdutil.source_ref_re(tuple(_config.source_suffixes())).findall(text))
    symbols = len(_mdutil.SYMBOL_RE.findall(text))
    bodies = paragraphs(text)
    backed = [
        body
        for body in bodies
        if _mdutil.source_ref_re(tuple(_config.source_suffixes())).search(body)
        or _mdutil.SYMBOL_RE.search(body)
        or _mdutil.CLASS_RE.search(body)
    ]
    coverage = round(len(backed) * 100 / len(bodies)) if bodies else 0
    return {
        "lines": lines,
        "coords": coords,
        "symbols": symbols,
        "paragraphs": len(bodies),
        "coverage_pct": coverage,
        "chars": chars,
        "coords_per_1000_chars": round(coords * 1000 / chars, 3),
        "symbols_per_1000_chars": round(symbols * 1000 / chars, 3),
    }


def measure() -> dict[str, dict]:
    """Per manuscript file, in reading order."""
    return {
        os.path.basename(path): measured(path)
        for path in _config.chapter_files(include_cover=False)
    }


def shortfalls(numbers: dict[str, dict], floors: dict) -> list[str]:
    """Chapters below a positive floor; a floor of 0 means report only."""
    out: list[str] = []
    for name, row in numbers.items():
        if floors["coords"] and row["coords_per_1000_chars"] < floors["coords"]:
            out.append(
                f"{name}: {row['coords_per_1000_chars']} coords/1000 chars (floor {floors['coords']})"
            )
        if floors["symbols"] and row["symbols_per_1000_chars"] < floors["symbols"]:
            out.append(
                f"{name}: {row['symbols_per_1000_chars']} symbols/1000 chars (floor {floors['symbols']})"
            )
        if floors["coverage"] and row["coverage_pct"] < floors["coverage"]:
            out.append(
                f"{name}: {row['coverage_pct']}% paragraphs backed "
                f"(floor {floors['coverage']:.0f}%)"
            )
    return out


def render(numbers: dict[str, dict], floors: dict, below: list[str]) -> str:
    active = any(floors.values())
    lines = ["# 依据密度（按章）", ""]
    lines.append("| 文件 | 行数 | 坐标 | 坐标/千字符 | 符号/千字符 | 段落依据率 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for name, row in numbers.items():
        lines.append(
            f"| `{name}` | {row['lines']} | {row['coords']} | "
            f"{row['coords_per_1000_chars']} | {row['symbols_per_1000_chars']} | "
            f"{row['coverage_pct']}% |"
        )
    lines.append("")
    lines.append(
        "阈值："
        + (
            "未启用（只报数）"
            if not active
            else f"坐标 {floors['coords']}/千字符、符号 {floors['symbols']}/千字符、"
            f"段落依据率 {floors['coverage']:.0f}%"
        )
    )
    for problem in below:
        lines.append(f"  FAIL {problem}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    numbers = measure()
    floors = thresholds()
    below = shortfalls(numbers, floors)
    if args.json:
        print(
            json.dumps(
                {"files": numbers, "thresholds": floors, "below": below},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if below else 0
    print(render(numbers, floors, below))
    return 1 if below else 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
