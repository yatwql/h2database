#!/usr/bin/env python3
"""Enforce file-length budgets so files stay reviewable.

Budgets (lines, from style.json -> [limits]):
  sources    bookwright/src/python/**  default 1000, warn 700
  tests      bookwright/src/test/**     default 1200, warn 900
  docs       bookwright/**/*.md         default 1200, warn 900

The growth ledger (review-findings.md) is checked too: a registered row must name an
existing file, and the file may not have grown past that number by more than
`ledger_growth` lines (`style.json [limits]`). The recorded length is compared against
`data/state/file-length.json` when it exists, because the row is what CI reads on a
fresh checkout and the state is what a local run last wrote.

Exit 1 when a hard budget is exceeded, or when a file grew past its ledger row by more
than the allowance.

Usage:
  python file_length.py
  python file_length.py --json

Writing the ledger is not this script's job: a gate measures and judges, while editing
a management document belongs to `core/ledger.py` (`make.py ledger`).
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _file_length, _fsutil

DEFAULTS = {
    "sources": {"limit": 1000, "warn": 700},
    "tests": {"limit": 1200, "warn": 900},
    "docs": {"limit": 1200, "warn": 900},
    # narrative appendices legitimately grow beyond the doc budget
    "manuscript": {"limit": 2000, "warn": 1500},
}


def check_ledger(book_root: str | None = None) -> list[dict]:
    """Registered growth table rows stay true, and growth is not silently absorbed.

    Two questions, deliberately separate: a registered file that is gone is a broken
    ledger, and a file that has grown past the threshold since the ledger was last
    written is an out-of-date one. A row that disagrees by a few lines is neither —
    comparing every row against its exact count is what made this check demand a
    manual transcription on every run.
    """
    root = book_root or _config.TOOLCHAIN_ROOT
    path = os.path.join(root, _file_length.ledger_rel())
    if not os.path.isfile(path):
        return []
    limit = _file_length.growth_limit()
    state = _file_length.read_state(_file_length.state_path(book_root))
    out: list[dict] = []
    for lineno, line in enumerate(_fsutil.read_lines(path), start=1):
        match = _file_length.LEDGER_ROW_RE.match(line)
        if match is None:
            continue
        name, stated = match.group(2), int(match.group(4))
        target = os.path.join(root, name)
        if not os.path.isfile(target):
            out.append(
                {
                    "kind": "LEDGER",
                    "file": _file_length.ledger_rel(),
                    "line": lineno,
                    "detail": f"{name} is registered but does not exist",
                }
            )
            continue
        actual = len(_fsutil.read_lines(target))
        baseline = state.get(name, stated)
        if actual - baseline > limit:
            out.append(
                {
                    "kind": "LEDGER",
                    "file": _file_length.ledger_rel(),
                    "line": lineno,
                    "detail": f"{name} 较登记时增长 {actual - baseline} 行"
                    f"（登记 {stated} / 实测 {actual}），"
                    "跑 make.py ledger 写回",
                }
            )
    return out


def budgets() -> dict:
    limits = _config.STYLE_POLICY.get("limits") or {}
    return {kind: {**values, **limits.get(kind, {})} for kind, values in DEFAULTS.items()}


def check_declared_budgets() -> list[dict]:
    """Every budget kind declares its limit in the config, not only in a default.

    A default nobody restated is a threshold living in code, which is what the
    configuration rule forbids; it also leaves the documented numbers with nothing
    to point a reader at.
    """
    limits = _config.STYLE_POLICY.get("limits") or {}
    return [
        {"kind": "BUDGET", "detail": f"{kind} budget has no [limits] entry"}
        for kind in DEFAULTS
        if kind not in limits
    ]


def _prefixes(*paths: str) -> tuple[str, ...]:
    """Absolute, case-normalised prefixes for a startswith test.

    `glob` and `os.path.join` agree on macOS and Linux and disagree on Windows (case of
    the drive letter, separator style), so the exclusion list is normalised on both
    sides rather than compared as text.
    """
    return tuple(os.path.normcase(os.path.abspath(path)) for path in paths)


def _under(path: str, prefixes: tuple[str, ...]) -> bool:
    return os.path.normcase(os.path.abspath(path)).startswith(prefixes)


def targets() -> list[tuple[str, str]]:
    root = _config.TOOLCHAIN_ROOT
    out: list[tuple[str, str]] = []
    out += [
        (p, "sources")
        for p in glob.glob(os.path.join(root, "src", "python", "**", "*.py"), recursive=True)
    ]
    out += [
        (p, "tests")
        for p in glob.glob(os.path.join(root, "src", "test", "**", "*.py"), recursive=True)
    ]
    # The manuscript directory comes from the book, not from a path the scanner
    # assumes: a book may keep it anywhere `[paths] manuscript` says.
    manuscript = _config.MANUSCRIPT_DIR
    skip = _prefixes(*_config.excluded_dirs())
    docs = [
        p
        for p in glob.glob(os.path.join(root, "**", "*.md"), recursive=True)
        if not _under(p, _prefixes(manuscript)) and not _under(p, skip)
    ]
    out += [(p, "docs") for p in docs]
    out += [
        (p, "manuscript") for p in glob.glob(os.path.join(manuscript, "**", "*.md"), recursive=True)
    ]
    return sorted(set(out))


def scan(limits: dict) -> tuple[list[dict], list[dict]]:
    """Files over their budget, and files only past the warning line."""
    over, warn = [], []
    for path, kind in targets():
        lines = len(_fsutil.read_lines(path))
        name = os.path.relpath(path, os.path.join(_config.TOOLCHAIN_ROOT, ".."))
        if lines > limits[kind]["limit"]:
            over.append(
                {"file": name, "kind": kind, "lines": lines, "limit": limits[kind]["limit"]}
            )
        elif lines > limits[kind]["warn"]:
            warn.append({"file": name, "kind": kind, "lines": lines, "warn": limits[kind]["warn"]})
    return over, warn


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    over, warn = scan(budgets())
    ledger = check_ledger()
    undeclared = check_declared_budgets()
    code = 0 if not over and not ledger and not undeclared else 1
    if args.json:
        print(
            json.dumps(
                {"over": over, "warn": warn, "ledger": ledger, "undeclared": undeclared},
                ensure_ascii=False,
                indent=2,
            )
        )
        return code

    for item in warn:
        print(f"  warn  {item['file']}  {item['lines']} 行 > 提醒线 {item['warn']}")
    for item in ledger:
        print(f"  ledger  {item['file']}:{item['line']}  {item['detail']}")
    for item in undeclared:
        print(f"  budget  {item['detail']}")
    if not code:
        print("✅ 文件长度预算通过")
        return 0
    if over:
        print(f"超出长度上限 {len(over)} 个文件：")
        for item in over:
            print(f"  over  {item['file']}  {item['lines']} 行 > {item['limit']}（{item['kind']}）")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
