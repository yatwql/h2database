#!/usr/bin/env python3
"""A book's directory holds the book's own files and nothing else.

The tree keeps the run log (`logs/`) and the shared half of the layout; a book keeps
its manuscript, its baselines and its artifacts. Nothing writes a book's directory from
the outside, so a directory that appears there is either a leftover from an older
layout or a component that resolved the book root where it meant the tree root — both
are worth a red gate, because the second one is how two logs start answering the same
question differently.

What is allowed is not a list here: it is `book.toml [paths]`, the same declaration
that tells the toolchain where the manuscript and the baselines are. An entry that
resolves outside the book root (`../../docs`, `..`) grants nothing, so a book that
points at the tree cannot whitelist a stray directory by accident.

Usage:
  python book_layout.py           # every book of the tree
  python book_layout.py --json

Exit codes:
  0  No book has an entry its `[paths]` does not name.
  1  At least one book holds an entry of its own; each is named with its parent.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tomllib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _books, _config, _fsutil

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def book_roots() -> list[str]:
    """Every book of the current tree, by root.

    A tree that is not a container still holds exactly one book: the tree's own child
    tree names it, so a legacy layout is judged by the same rule.
    """
    roots = _books.container_books(_config.TOOLCHAIN_ROOT)
    if roots:
        return roots
    try:
        return [_config.current().root]
    except _config.ConfigError:
        return []


def allowed_entries(root: str) -> set[str]:
    """Top-level names the book's own `[paths]` declares inside its root.

    The directory holding the configuration is allowed as well: `meta/book.toml` is the
    book's identity, and the older spelling of that directory is the same fact.
    """
    config_file = _books.config_file_of(root)
    license = {os.path.basename(os.path.dirname(config_file))} if config_file else set()
    try:
        with open(config_file, "rb") as handle:
            paths = tomllib.load(handle).get("paths") or {}
    except (OSError, tomllib.TOMLDecodeError):
        return license
    base = os.path.abspath(root)
    for value in paths.values():
        if not isinstance(value, str) or not value:
            continue
        target = os.path.abspath(os.path.join(base, value))
        if os.path.dirname(target) == base:
            license.add(os.path.basename(target))
    return license


def stray_entries(root: str) -> list[str]:
    """The entries of one book root its `[paths]` does not name."""
    allowed = allowed_entries(root)
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return []
    return [name for name in names if name not in allowed]


def findings() -> list[dict]:
    out: list[dict] = []
    for root in book_roots():
        strays = stray_entries(root)
        if not strays:
            continue
        out.append(
            {
                "book": os.path.basename(root),
                "root": root,
                "stray": strays,
                "allowed": sorted(allowed_entries(root)),
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Judge a book's directory against [paths].")
    parser.add_argument("--json", action="store_true", help="machine-readable summary")
    args = parser.parse_args(argv)
    _fsutil.pin_stdout_utf8()

    problems = findings()
    if args.json:
        print(json.dumps({"books": problems, "count": len(problems)}, ensure_ascii=False, indent=2))
        return 1 if problems else 0

    print("=" * 72)
    print("书目录归属检查")
    print("=" * 72)
    if not problems:
        print("每本书的顶层条目都在它自己的 [paths] 里")
        return 0
    for item in problems:
        print(f"\n{item['book']}（{item['root']}）")
        print(f"  未声明：{'、'.join(item['stray'])}")
        print(f"  允许  ：{'、'.join(item['allowed'])}")
    print("\n书籍目录只放书自己的文件：运行日志归树（`logs/`），共享目录用 `../../` 指。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
