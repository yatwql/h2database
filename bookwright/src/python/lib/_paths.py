#!/usr/bin/env python3
"""How a book turns `[paths]` values into absolute paths, and what they may reach.

Two facts decide every answer here: a `[paths]` value is relative to the book root,
and it must stay inside the *tree* — a book's own files under its root, the shared
half (`docs/`, `data/baselines/`, `data/templates/`) anywhere in the tree that owns
it. Outside the tree is refused, because that path is neither versioned nor reviewed.

This lives in its own module because `_config` is close to its line budget: the
values stay there, the rules are here, and `Config` mixes this in.
"""

from __future__ import annotations

import os


class PathError(RuntimeError):
    """A `[paths]` problem. `_config` re-exports this as `ConfigError`.

    Defined here, not imported from `_config`: a late import picks whichever
    `lib._config` module object is alive, and a fixture book leaves more than one.
    One class object means `except ConfigError` catches it from every module.
    """


class PathPlan:
    """`[paths]` resolution for one book (mixed into `Config`)."""

    root: str
    tree_root: str
    cfg: dict

    def _contained(self, path: str, key: str) -> str:
        """Refuse a [paths] entry that leaves the tree.

        A book's own files must stay under its root, but the shared half of the
        layout belongs to the tree a book sits in — a book inside
        `data/books/<name>/` that could not name those would have to copy them,
        which is how the two drift apart.
        """
        root = os.path.abspath(self.root)
        tree = os.path.abspath(self.tree_root)
        target = os.path.abspath(path)

        def inside(base: str) -> bool:
            return target == base or target.startswith(base + os.sep)

        # The book's own files stay under its root; the shared half of the layout
        # (`docs/`, `data/baselines/`, `data/templates/`) belongs to the tree, so a
        # container book reaches it with `..`. Outside the tree is refused: such a
        # path is neither versioned nor reviewed.
        if inside(root) or inside(tree):
            return os.path.normpath(path)
        raise PathError(f"book.toml: [paths].{key} escapes the tree {tree}: {path}")

    def _path(self, key: str) -> str:
        """A path declared in book.toml [paths]; absent keys are an error."""
        rel = (self.cfg.get("paths") or {}).get(key)
        if not rel:
            raise PathError(f"book.toml: missing [paths].{key}")
        return self._contained(os.path.join(self.root, rel), key)

    def _rel(self, key: str, default: str) -> str:
        """A path declared in book.toml [paths], with a fallback for new books."""
        rel = (self.cfg.get("paths") or {}).get(key) or default
        return self._contained(os.path.join(self.root, rel), key)

    def _tree_rel(self, key: str, default: str = "") -> str:
        """A path that belongs to the tree (shared by every book in it).

        No default means the key is required, exactly like `_path`: a book that
        names no documentation tree is unconfigured, not defaulted.
        """
        rel = (self.cfg.get("paths") or {}).get(key) or default
        if not rel:
            raise PathError(f"book.toml: missing [paths].{key}")
        path = rel if os.path.isabs(rel) else os.path.join(self.root, rel)
        return self._contained(path, key)
