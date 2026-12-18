#!/usr/bin/env python3
"""Core book discovery/selection shared by CLI, TUI and Web.

The channel only decides how to ask; which books exist, what the remembered
selection is, and how a name/path resolves live here, without importing
``lib._config`` (which refuses ambiguous containers at import time).
"""

from __future__ import annotations

import argparse
import os
import re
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


WORKFLOW_RE = re.compile(r"^book-(.+)-content\.yml$")


def _workflow_dir(tree: str) -> str:
    """The repository workflow directory above ``tree``, or '' outside one."""
    probe = os.path.abspath(tree)
    while True:
        candidate = os.path.join(probe, ".github", "workflows")
        if os.path.isdir(candidate):
            return candidate
        parent = os.path.dirname(probe)
        if parent == probe:
            return ""
        probe = parent


def cleanup_stale(tree: str | None = None) -> list[str]:
    """Remove orphan book workflows and repair a stale ``.active`` marker.

    Book-level CI files and the remembered selection are derived from the container
    books; when a book directory is deleted by hand those two leftovers would keep
    pointing at it, so startup clears the workflow and repairs or drops ``.active``.
    Returns the actions taken (for tests and startup notices).
    """
    tree = tree or tree_root()
    notes: list[str] = []
    container = _books.container_dir(tree)
    workflows = _workflow_dir(tree)
    if workflows:
        try:
            names = sorted(os.listdir(workflows))
        except OSError:
            names = []
        for name in names:
            match = WORKFLOW_RE.match(name)
            if not match:
                continue
            slug = match.group(1)
            if _books.config_file_of(os.path.join(container, slug)):
                continue
            try:
                os.remove(os.path.join(workflows, name))
                notes.append(f"removed stale workflow {name}")
            except OSError:
                pass
    marker = os.path.join(container, ".active")
    if os.path.isfile(marker):
        try:
            with open(marker, encoding="utf-8") as fh:
                remembered = fh.read().strip()
        except OSError:
            remembered = ""
        if remembered and not _books.active_book(tree):
            books = _books.container_books(tree)
            try:
                if len(books) == 1:
                    replacement = os.path.basename(books[0])
                    with open(marker, "w", encoding="utf-8") as fh:
                        fh.write(replacement + "\n")
                    notes.append(f"active: {remembered} -> {replacement}")
                else:
                    os.remove(marker)
                    notes.append(f"active: removed stale {remembered}")
            except OSError:
                pass
    return notes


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
