#!/usr/bin/env python3
"""TUI presentation of the shared book choice (the picker screen)."""

from __future__ import annotations

import os
import sys


def choose_book(tree: str | None = None) -> int:
    """Select a book in the TUI itself when the container holds several."""
    from core import book_choice
    from lib import _config

    from app import keys
    from app.tui import _key, clear_screen

    entries = book_choice.entries(tree)
    if not entries:
        print("error: 书库中没有书", file=sys.stderr)
        return 2
    if len(entries) == 1:
        chosen = entries[0]["root"]
        os.environ["BOOK_ROOT"] = chosen
        book_choice.remember(chosen, tree)
        _config.reset(_config.Config(chosen))
        return 0
    remembered = book_choice.active(tree)
    cursor = next((index for index, entry in enumerate(entries) if entry["root"] == remembered), 0)
    while True:
        lines = ["\n 选择书籍", ""]
        for index, entry in enumerate(entries):
            mark = "❯" if index == cursor else " "
            lines.append(f"  {mark} [{index + 1}] {entry['title']}  ({entry['name']})")
        lines += [
            "",
            f" {_key('↑/↓')} 选择 · {_key('Enter')} 打开 · [数字键] 直达 · [q] / {_key('Esc')} 退出",
        ]
        clear_screen()
        sys.stdout.write("\n".join(lines) + "\n")
        sys.stdout.flush()
        key = keys.normalize(keys.read_key())
        if key == keys.KEY_UP:
            cursor = (cursor - 1) % len(entries)
        elif key == keys.KEY_DOWN:
            cursor = (cursor + 1) % len(entries)
        elif key == keys.KEY_ENTER or (key.isdigit() and 1 <= int(key) <= len(entries)):
            chosen = (
                entries[cursor]["root"] if key == keys.KEY_ENTER else entries[int(key) - 1]["root"]
            )
            os.environ["BOOK_ROOT"] = chosen
            book_choice.remember(chosen, tree)
            _config.reset(_config.Config(chosen))
            return 0
        elif key in ("q", keys.KEY_ESC, keys.KEY_CTRL_C):
            return 2


def ensure_book() -> int:
    """Bind the session to one book; list choices when several need a decision.

    A single book or remembered one starts directly. Only a real terminal gets the
    picker; a pipe or CI run gets the list and status 2 instead of waiting for a key.
    """
    from core import book_choice
    from lib import _config

    try:
        _config.current()
        return 0
    except _config.ConfigError:
        pass
    entries = book_choice.entries()
    if not entries:
        print("error: 书库中没有书", file=sys.stderr)
        return 2
    if len(entries) == 1:
        chosen = entries[0]["root"]
        os.environ["BOOK_ROOT"] = chosen
        book_choice.remember(chosen)
        _config.reset(_config.Config(chosen))
        return 0
    if sys.stdin.isatty() and sys.stdout.isatty():
        return choose_book()
    print("error: 有多本书，用 --book <目录名或路径> 选择：", file=sys.stderr)
    for entry in entries:
        print(f"  - {entry['title']}  ({entry['name']})", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    return choose_book()


if __name__ == "__main__":
    sys.exit(main())
