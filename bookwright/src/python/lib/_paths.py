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
    base_policy: dict
    baselines: dict
    edition: str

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

    def snapshots_dir(self) -> str:
        """Where the frozen snapshots live (`base.json [paths].snapshots`).

        The tree-level policy decides it, and three readers used to spell the same
        default themselves: one place here means a book that moves its snapshots
        moves them for the archive writer, the volume ledger and the gates at once.
        """
        rel = str((self.base_policy.get("paths") or {}).get("snapshots") or "data/snapshots")
        return os.path.join(self.tree_root, rel)

    def archive_dir(self) -> str:
        """Where archived reports and releases go (`base.json [archive].dir`)."""
        rel = str((self.base_policy.get("archive") or {}).get("dir") or "data/archive")
        return os.path.join(self.tree_root, rel)

    def reports_dir(self) -> str:
        """Where test reports go (`base.json [reports].dir`)."""
        rel = str((self.base_policy.get("reports") or {}).get("dir") or "test-reports")
        return os.path.join(self.tree_root, rel)

    def baseline_path(self, name: str) -> str:
        """A configured baseline file, scoped to this edition: two floors, two texts."""
        rel = self.baselines.get(name)
        if not rel:
            raise PathError(f"config.json: missing [baselines].{name}")
        # The map names the file, not the directory: the floors live in the book's own
        # `baselines/` (one book, one set of floors), and a value that names a directory
        # of its own is taken relative to the book root.
        leaf = os.path.basename(rel)
        rel = os.path.join(os.path.dirname(rel), leaf) if os.path.dirname(rel) else leaf
        # This book's current floors: the map names the file, `baseline_dir()` places it.
        folder = self.baseline_dir()
        leaf = os.path.basename(rel)
        return (
            os.path.join(folder, self.edition, leaf) if self.edition else os.path.join(folder, leaf)
        )

    def baseline_dir(self) -> str:
        """Directory holding the reviewed-issue baselines."""
        base = self._tree_rel("baselines", "data/baselines")
        return os.path.join(base, self.edition) if self.edition else base

    def diagram_asset(self, src: str) -> str | None:
        """Absolute path of a diagram asset named in the manuscript, or None.

        The reference is written relative to the manuscript tree (that is how
        `links.py` reads every other path). Anything that climbs out of it — `..`, an
        absolute path, a scheme — is not an asset this toolchain will inline.
        """
        name = (src or "").strip()
        if not name or "://" in name or name.startswith(("/", "data:")):
            return None
        rel = os.path.normpath(name)
        if rel.startswith(".."):
            return None
        return os.path.join(self._path("manuscript"), rel)

    def diagrams_dir(self) -> str:
        """Where the picture assets live (`[paths] diagrams`, default `assets/diagrams`)."""
        return self._rel("diagrams", "assets/diagrams")
