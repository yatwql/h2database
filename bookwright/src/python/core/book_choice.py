#!/usr/bin/env python3
"""Core book discovery/selection shared by CLI, TUI and Web.

The channel only decides how to ask; which books exist, what the remembered
selection is, and how a name/path resolves live here, without importing
``lib._config`` (which refuses ambiguous containers at import time).
"""

from __future__ import annotations

import argparse
import os
import sys
import tomllib

from lib import _books


def tree_root() -> str:
    """The toolchain tree directory that owns its container of books."""
    return os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
    )


def entries(tree: str | None = None) -> list[dict[str, str]]:
    """Every book in the tree's container: root, directory name and title."""
    base = tree or tree_root()
    out: list[dict[str, str]] = []
    for root in _books.container_books(base):
        marker = _books.config_file_of(root)
        title = os.path.basename(root)
        try:
            with open(marker, "rb") as fh:
                title = str((tomllib.load(fh).get("book") or {}).get("title") or title)
        except (OSError, tomllib.TOMLDecodeError):
            pass
        out.append({"root": root, "name": os.path.basename(root), "title": title})
    return out


def active(tree: str | None = None) -> str:
    """The remembered selection for the tree's container, or ''."""
    return _books.active_book(tree or tree_root())


def remember(root: str, tree: str | None = None) -> None:
    """Persist one book as the default for non-interactive tools."""
    _books.remember_active_book(tree or tree_root(), root)


def resolve(selector: str, tree: str | None = None) -> str:
    """A path, directory name or remembered entry -> absolute book root or ''."""
    tree = tree or tree_root()
    value = selector.strip()
    if not value:
        remembered = active(tree)
        return remembered or ""
    if _books.config_file_of(value):
        return os.path.abspath(value)
    for entry in entries(tree):
        if entry["name"] == os.path.basename(value.rstrip(os.sep)) or entry["title"] == value:
            return entry["root"]
    return ""


def missing(tree: str | None = None) -> list[dict[str, str]]:
    """Books needing a choice: empty when selection is unambiguous."""
    tree = tree or tree_root()
    found = entries(tree)
    if len(found) <= 1 or active(tree):
        return []
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["list", "resolve", "remember"])
    parser.add_argument("selector", nargs="?", default="")
    args = parser.parse_args(argv)
    if args.command == "list":
        for entry in entries():
            print(f"{entry['name']}\t{entry['title']}\t{entry['root']}")
        return 0
    root = resolve(args.selector)
    if not root:
        print(f"error: 找不到书籍 {args.selector!r}", file=sys.stderr)
        return 2
    if args.command == "remember":
        remember(root)
    print(root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
