#!/usr/bin/env python3
"""Audit ASCII diagrams inside ```text fenced blocks.

Checks that no other gate covers:

  WIDE_LINE    rendered width (CJK counts as 2 columns) exceeds the print budget
               (a figure's `源：`/`省略：`/`示意：` rows are annotations, not art:
               they are exempt from the budget, and judged by every other check)
  TRAILING_WS  trailing whitespace inside a diagram (invisible in editors,
               visible in print when the block wraps)
  TAB_CHAR     a tab inside a diagram (breaks column alignment)
  MIXED_BOX    one diagram mixes box-drawing borders (─│┌┐└┘├┤) with ASCII
               `+--+` borders, which renders ragged

Width budget: book.toml -> [thresholds].ascii_max_cols.

Existing violations are recorded in
``bookwright/docs/managements/ascii-baseline.json`` so the gate only fails on NEW
ones. After deliberately fixing or adding diagrams:

  python diagrams.py --update-baseline

Usage:
  python diagrams.py                 # report; exit 1 on new violations
  python diagrams.py --json          # machine readable
  python diagrams.py --target 'ch3*.md'
  python diagrams.py --update-baseline
"""

from __future__ import annotations

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import argparse
import glob
import hashlib
import json
import os
import re
import sys

from lib import _baseline, _config, _errors, _fsutil, _mdfigures, _mdutil

_ASCII_BORDER_RE = re.compile(r"^\s*\+[-+]{2,}\+\s*$")
_ASCII_EDGE_RE = _mdutil.TABLE_ROW_RE
_BOX_EDGE_RE = re.compile(r"^\s*[┌└├│┏┗┣╔╚╠].*[┐┘┤│┓┛┫╗╝╣]\s*$")

Violation = tuple[str, int, str, str]  # file, line, kind, detail


display_width = _mdutil.display_width  # the rule lives in lib/_mdutil now


_IMAGE_RE = _mdutil.IMAGE_FIGURE_RE


_ALT_FORBIDDEN = "()[]"
_FALLBACK_MARK = _mdfigures.ASCII_MARK


def misplaced_markers(pattern: str | None = None) -> list[Violation]:
    """A fallback marker that does not sit directly above an ASCII fence.

    The pair form is `![alt](asset)` / `<!-- ascii-fallback -->` / fence, in that
    order. A marker somewhere else means the wrong fence is paired with the picture —
    that is how one figure ended up drawing another figure's content, twice.
    """
    problems: list[Violation] = []
    for path in target_files(pattern):
        lines = _fsutil.read_lines(path)
        for index, line in enumerate(lines):
            if line.strip() != _FALLBACK_MARK:
                continue
            following = [item for item in lines[index + 1 : index + 4] if item.strip()]
            if not following or not _mdfigures.drawing_fence(following[0]):
                problems.append(
                    (
                        path,
                        index + 1,
                        "MISPLACED_MARKER",
                        f"第 {index + 1} 行：标记后面不是 ```text 围栏",
                    )
                )
                continue
            above = [item for item in lines[max(0, index - 3) : index] if item.strip()]
            if not above or not _IMAGE_RE.match(above[-1]):
                problems.append(
                    (
                        path,
                        index + 1,
                        "MISPLACED_MARKER",
                        f"第 {index + 1} 行：标记上面不是图片引用",
                    )
                )
    return problems


def image_figure_problems(pattern: str | None = None) -> list[Violation]:
    """Picture figures whose alt text would break the parser.

    `alt` has to survive the inline-image regex; a `(` or `[` inside it truncates the
    match and the picture renders as text. The rule is cheap and the failure is silent,
    which is exactly the pair a gate is for.
    """
    problems: list[Violation] = []
    for path, lineno in image_figures(pattern):
        line = _fsutil.read_lines(path)[lineno - 1]
        label = line.split("](")[0].lstrip("![").strip()
        bad = [ch for ch in _ALT_FORBIDDEN if ch in label]
        if bad:
            problems.append(
                (path, lineno, "ALT_CHARSET", f"alt 含 {''.join(bad)}：会把图片语法截断")
            )
    return problems


def image_figures(pattern: str | None = None) -> list[tuple[str, int]]:
    """Figure sources this gate does not judge: `![alt](path)` lines.

    A picture is a legal figure source (see the diagram-upgrade design), and this gate
    only has an opinion about ASCII width — so it counts them and says so. Silence is
    what would be wrong: a figure that no gate looks at is a figure nobody checks.
    """
    found: list[tuple[str, int]] = []
    for path in target_files(pattern):
        for lineno, line in enumerate(_fsutil.read_lines(path), start=1):
            if _IMAGE_RE.match(line):
                found.append((path, lineno))
    return found


def text_blocks(lines: list[str]) -> list[tuple[int, list[str]]]:
    """Return (1-based first line, lines) for ```text and bare ``` fences."""
    blocks: list[tuple[int, list[str]]] = []
    lang: str | None = None
    start = 0
    current: list[str] = []
    for idx, raw in enumerate(lines, start=1):
        stripped = raw.rstrip("\n")
        indent = len(stripped) - len(stripped.lstrip(" "))
        if indent <= 3 and stripped.lstrip().startswith("```"):
            if lang is None:
                lang = stripped.strip()[3:].strip()
                start = idx + 1
                current = []
            else:
                if lang in ("", "text"):
                    blocks.append((start, current))
                lang = None
                current = []
            continue
        if lang is not None:
            current.append(stripped)
    return blocks


def _mixes_borders(block: list[str]) -> bool:
    """True when one diagram uses both box-drawing and ASCII borders."""
    has_box = any(_BOX_EDGE_RE.match(line) for line in block)
    has_ascii = any(_ASCII_BORDER_RE.match(line) or _ASCII_EDGE_RE.match(line) for line in block)
    return has_box and has_ascii


def audit_file(path: str, max_cols: int) -> list[Violation]:
    out: list[Violation] = []
    lines = _fsutil.read_lines(path)
    for start, block in text_blocks(lines):
        if _mixes_borders(block):
            out.append((path, start, "MIXED_BOX", "diagram mixes box-drawing and ASCII borders"))
        for offset, line in enumerate(block):
            lineno = start + offset
            if line != line.rstrip():
                out.append((path, lineno, "TRAILING_WS", "trailing whitespace inside diagram"))
            if "\t" in line:
                out.append((path, lineno, "TAB_CHAR", "tab character inside diagram"))
            if not _mdfigures.statement_row(line):
                # A `源：`/`省略：`/`示意：` row states something about the drawing, it
                # does not draw: a long annotation is not a wide picture, and failing it
                # here would push a writer to under-declare rather than to redraw.
                width = display_width(line)
                if width > max_cols:
                    out.append((path, lineno, "WIDE_LINE", f"width {width} > {max_cols} columns"))
    return out


def target_files(pattern: str | None) -> list[str]:
    if pattern:
        return sorted(glob.glob(os.path.join(_config.MANUSCRIPT_DIR, pattern)))
    return [p for p in _config.all_manuscript_files() if p.endswith(".md")]


def scan(pattern: str | None = None) -> list[Violation]:
    max_cols = int(_config.THRESHOLDS.get("ascii_max_cols", 100))
    violations: list[Violation] = []
    for path in target_files(pattern):
        violations.extend(audit_file(path, max_cols))
    return sorted(violations, key=lambda v: (v[0], v[1], v[2]))


def _line_text(path: str, lineno: int) -> str:
    try:
        return _fsutil.read_lines(path)[lineno - 1].rstrip()
    except (SystemExit, IndexError):
        return ""


def _key(path: str, lineno: int, kind: str) -> str:
    digest = hashlib.sha256(_line_text(path, lineno).strip().encode("utf-8"))
    return f"{_config.manuscript_rel(path)}::{kind}::{digest.hexdigest()[:12]}"


def baseline_path() -> str:
    """The accepted-violations file, resolved per call so an edition keeps its own."""
    return _baseline.path_for("ascii")


def save_baseline(violations: list[Violation]) -> None:
    """Record today's violations, under the envelope the inventory reads.

    `gate` and `keyed_by` describe the file, not this run: without them the writer left
    them empty, and `manuscript/baselines.py --check` could no longer say which gate owns
    the file or what a key means.
    """
    _baseline.save_at(
        baseline_path(),
        {"accepted": sorted({_key(p, line, kind) for p, line, kind, _d in violations})},
        note="Accepted ASCII diagram violations. Refresh with --update-baseline.",
        gate="ascii",
        kind="accepted",
        keyed_by="file::rule::content-hash",
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--target", metavar="GLOB", help="restrict to matching files")
    parser.add_argument(
        "--update-baseline", action="store_true", help="record the current violations as accepted"
    )
    args = parser.parse_args(argv)

    violations = (
        scan(args.target) + image_figure_problems(args.target) + misplaced_markers(args.target)
    )
    pictures = image_figures(args.target)

    if args.update_baseline:
        save_baseline(violations)
        print(
            f"baseline updated: {len(violations)} accepted -> "
            f"{os.path.relpath(baseline_path(), _config.TOOLCHAIN_ROOT)}"
        )
        return 0

    accepted = _baseline.load_accepted(baseline_path())
    new = [v for v in violations if _key(v[0], v[1], v[2]) not in accepted]

    if args.json:
        print(
            json.dumps(
                {
                    "count": len(violations),
                    "new": len(new),
                    "image_figures": len(pictures),
                    "violations": [
                        {
                            "file": _config.manuscript_rel(p),
                            "line": line,
                            "kind": kind,
                            "detail": detail,
                            "new": _key(p, line, kind) not in accepted,
                        }
                        for p, line, kind, detail in violations
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not new else 1

    if not new:
        suffix = (
            f"，另 {len(pictures)} 个图片型图源（不受 ASCII 宽度约束，本门禁不受理）"
            if pictures
            else ""
        )
        print(f"✅ ASCII 图检查通过（已知 {len(violations)} 项在基线内{suffix}）")
        return 0

    by_kind: dict[str, int] = {}
    for _p, _line, kind, _detail in new:
        by_kind[kind] = by_kind.get(kind, 0) + 1
    print("=" * 72)
    print(
        f"ASCII 图质量审计  新增违规：{len(new)}（已知 {len(violations) - len(new)}）  "
        + "  ".join(f"{k}={v}" for k, v in sorted(by_kind.items()))
    )
    print("=" * 72)
    for path, line, kind, detail in new[:60]:
        print(f"  {_config.manuscript_rel(path)}:{line}  [{kind}] {detail}")
    if len(new) > 60:
        print(f"  ... and {len(new) - 60} more")
    print("  (review, then: --update-baseline)")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
