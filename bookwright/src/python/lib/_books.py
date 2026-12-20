#!/usr/bin/env python3
"""Where a book is, and which book a process is on.

Three layouts name a book root: the standard one (`data/book/book.toml`), a book
inside a container (`data/books/<name>/book/book.toml`), and the flat one
(`book.toml` at the root). A tree is a *container* when it holds
`data/books/<name>/` directories that are books; the shared policy and the language
packs stay with the tree, and only what `[paths]` names belongs to the book.

Keeping this here rather than in `_config` keeps the configuration object about
values: `_config` imports these names and re-exports them, so every existing
`_config.config_file_of(...)` call still resolves to one implementation.
"""

from __future__ import annotations

import json
import os

BOOK_CONFIG = "book.toml"
BOOK_MARKER = os.path.join("data", "book", BOOK_CONFIG)
BOOKS_SUBDIR = os.path.join("data", "books")

__all__ = [
    "BOOK_CONFIG",
    "BOOK_MARKER",
    "BOOKS_SUBDIR",
    "config_file_of",
    "container_books",
    "container_dir",
    "tree_root_of",
    "unique_book",
    "active_book",
    "remember_active_book",
]


def config_file_of(path: str) -> str:
    """The book configuration inside ``path`` ('' when it is not a book)."""
    absolute = os.path.abspath(path)
    candidates = [os.path.join(absolute, BOOK_MARKER)]
    # `book/book.toml` only names a book inside a container. A container is a
    # directory whose own parent is a tree (it holds `data/config`) and whose child
    # is the book: without that test a legacy tree's `data/` would look like a book
    # of its own, because its child `data/book/book.toml` is the standard marker.
    # `book/book.toml` names a book either inside a container or inside a directory
    # that is shaped like a tree of its own (it carries `data/config`); the standard
    # `data/book/book.toml` was tried first, so a legacy tree is unaffected.
    container = os.path.dirname(absolute)
    if os.path.basename(container) == os.path.basename(BOOKS_SUBDIR) or os.path.isdir(
        os.path.join(absolute, "data", "config")
    ):
        # `meta/` is where a book keeps its identity; `book/` is the older name for
        # the same directory and stays accepted so an existing tree keeps loading.
        candidates.append(os.path.join(absolute, "meta", BOOK_CONFIG))
        candidates.append(os.path.join(absolute, "book", BOOK_CONFIG))
    candidates.append(os.path.join(absolute, BOOK_CONFIG))
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return ""


def container_dir(tree: str) -> str:
    """Where the books of a container tree live (`[paths] books`, default `books`).

    Read from the tree's policy rather than fixed here: a tree that keeps its books
    somewhere else says so in `base.json`, the same way it says where snapshots and
    baselines live.
    """
    rel = BOOKS_SUBDIR
    try:
        with open(os.path.join(tree, "data", "config", "base.json"), encoding="utf-8") as fh:
            rel = str((json.load(fh).get("paths") or {}).get("books") or BOOKS_SUBDIR)
    # 树里没有可读的配置时按默认书目目录处理
    except (OSError, ValueError):
        pass
    return os.path.join(tree, rel)


def container_books(tree: str) -> list[str]:
    """Book roots under ``tree``'s container directory, by name.

    An empty list means the tree is not a container, so the legacy single-book
    layouts keep working unchanged.
    """
    base = container_dir(tree)
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return []
    return [os.path.join(base, name) for name in names if config_file_of(os.path.join(base, name))]


ACTIVE_MARKER = ".active"


def _active_file(tree: str) -> str:
    # The test suite points the checkout's own active marker at a private copy, so a
    # run neither reads nor writes the operator's `books/.active`. Temp containers
    # keep their own marker.
    guard = os.environ.get("BOOK_TEST_GUARD")
    override = os.environ.get("BOOK_ACTIVE_FILE")
    if override and guard:
        root = os.path.abspath(os.path.dirname(os.path.abspath(guard)))
        target = os.path.abspath(tree)
        if target == root or target.startswith(root + os.sep):
            return override
    return os.path.join(container_dir(tree), ACTIVE_MARKER)


def active_book(tree: str) -> str:
    """The last book chosen in this container, or '' when none is valid."""
    try:
        with open(_active_file(tree), encoding="utf-8") as fh:
            name = fh.read().strip()
    except OSError:
        return ""
    if not name or os.path.basename(name) != name:
        return ""
    root = os.path.join(container_dir(tree), name)
    return os.path.abspath(root) if config_file_of(root) else ""


def remember_active_book(tree: str, root: str) -> None:
    """Persist one container book as the default for non-interactive tools."""
    absolute = os.path.abspath(root)
    base = os.path.abspath(container_dir(tree))
    if os.path.dirname(absolute) != base or not config_file_of(absolute):
        return
    try:
        os.makedirs(base, exist_ok=True)
        with open(_active_file(tree), "w", encoding="utf-8") as fh:
            fh.write(os.path.basename(absolute) + "\n")
    except OSError:
        return


def unique_book(tree: str) -> str:
    """The one book of a container tree, or an error naming the choice to make."""
    books = container_books(tree)
    if len(books) == 1:
        return books[0]
    names = ", ".join(os.path.basename(path) for path in books)
    raise ValueError(
        f"{os.path.relpath(container_dir(tree))} 里有 {len(books)} 本书（{names}），用 --book 指定"
    )


def tree_root_of(root: str) -> str:
    """The tree a book belongs to: nearest ancestor holding `data/config`.

    A single-book tree is its own tree. A book under `data/books/<name>/` walks up
    to the checkout that owns the shared policy, which is what lets several books
    share one configuration without copying it.
    """
    current = os.path.abspath(root)
    while True:
        if os.path.isdir(os.path.join(current, "data", "config")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return os.path.abspath(root)
        current = parent
