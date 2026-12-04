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
]


def config_file_of(path: str) -> str:
    """The book configuration inside ``path`` ('' when it is not a book)."""
    absolute = os.path.abspath(path)
    candidates = [os.path.join(absolute, BOOK_MARKER)]
    # `book/book.toml` only names a book inside a container: without that guard a
    # legacy tree's `data/` directory would look like a book of its own, because its
    # child `data/book/book.toml` is exactly the standard marker.
    parent = os.path.dirname(absolute)
    if os.path.basename(parent) == "books" and os.path.basename(os.path.dirname(parent)) == "data":
        candidates.append(os.path.join(absolute, "book", BOOK_CONFIG))
    candidates.append(os.path.join(absolute, BOOK_CONFIG))
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return ""


def container_dir(tree: str) -> str:
    """Where the books of a container tree live (`data/books`)."""
    return os.path.join(tree, BOOKS_SUBDIR)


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
    return [
        os.path.join(base, name)
        for name in names
        if config_file_of(os.path.join(base, name))
    ]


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
