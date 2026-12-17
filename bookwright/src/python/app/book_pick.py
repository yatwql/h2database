#!/usr/bin/env python3
"""Pick the book to run on when the container holds several.

Run before importing the app: ``lib._config`` refuses to guess when a container
has several books, and that refusal at import time would be a traceback before
any screen is drawn. The launchers call this first; an explicit ``--book`` or
``BOOK_ROOT`` skips the picker. On a TTY it lists books and prints the chosen
root on stdout for the shell to export; without a TTY it prints the list and
exits 2.
"""

from __future__ import annotations

import json
import os
import sys
import tomllib
from collections.abc import Mapping

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import _books

from app import keys


def _container_dir(tree: str) -> str:
    rel = _books.BOOKS_SUBDIR
    try:
        with open(os.path.join(tree, "data", "config", "base.json"), encoding="utf-8") as fh:
            rel = str((json.load(fh).get("paths") or {}).get("books") or rel)
    except (OSError, ValueError):
        pass
    return os.path.join(tree, rel)


def books_in_tree(tree: str) -> list[str]:
    roots: list[str] = []
    base = _container_dir(tree)
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return roots
    for name in names:
        root = os.path.join(base, name)
        if os.path.isdir(root) and _books.config_file_of(root):
            roots.append(root)
    return roots


def title_of(root: str) -> str:
    marker = _books.config_file_of(root)
    try:
        with open(marker, "rb") as fh:
            return str((tomllib.load(fh).get("book") or {}).get("title") or os.path.basename(root))
    except (OSError, tomllib.TOMLDecodeError):
        return os.path.basename(root)


def choose(tree: str, argv: list[str], env: Mapping[str, str] | None = None) -> str:
    env = env if env is not None else os.environ
    if env.get("BOOK_ROOT") or any(arg == "--book" or arg.startswith("--book=") for arg in argv):
        return ""
    roots = books_in_tree(tree)
    if len(roots) <= 1:
        return ""
    # stdout is captured by the launcher for the chosen path; the menu uses stderr
    if not (sys.stdin.isatty() and sys.stderr.isatty()):
        for index, root in enumerate(roots, 1):
            print(f"  [{index}] {title_of(root)}  ({os.path.basename(root)})", file=sys.stderr)
        print("多本书：用 --book <目录名> 或 BOOK_ROOT 指定一本", file=sys.stderr)
        raise SystemExit(2)
    chosen = _pick_interactive(tree, roots)
    return chosen


def _pick_interactive(tree: str, roots: list[str]) -> str:
    """A menu consistent with the TUI: arrows move, digits and Enter choose."""
    cursor = 0
    while True:
        rows = [
            f"  {'❯' if i == cursor else ' '} [{i + 1}] {title_of(root)}  ({os.path.basename(root)})"
            for i, root in enumerate(roots)
        ]
        frame = "\n".join(
            [
                "\033[H\033[2J",
                " 选择书籍",
                "",
                *rows,
                "",
                " [↑/↓] 选择 · [Enter] 打开 · [数字键] 直达 · [q] / [Esc] 退出",
            ]
        )
        sys.stderr.write(frame)
        sys.stderr.flush()
        key = keys.normalize(keys.read_key())
        if key == keys.KEY_UP:
            cursor = (cursor - 1) % len(roots)
        elif key == keys.KEY_DOWN:
            cursor = (cursor + 1) % len(roots)
        elif key == keys.KEY_ENTER:
            chosen = roots[cursor]
            _remember(tree, chosen)
            return chosen
        elif key in ("q", keys.KEY_ESC, keys.KEY_CTRL_C):
            raise SystemExit(2)
        elif key.isdigit() and 1 <= int(key) <= len(roots):
            chosen = roots[int(key) - 1]
            _remember(tree, chosen)
            return chosen


def _remember(tree: str, root: str) -> None:
    _books.remember_active_book(tree, root)


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if not args:
        print("usage: book_pick.py <toolchain_root> [launcher args...]", file=sys.stderr)
        return 2
    tree = args[0]
    chosen = choose(tree, args[1:])
    if chosen:
        print(chosen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
