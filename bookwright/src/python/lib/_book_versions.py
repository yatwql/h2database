#!/usr/bin/env python3
"""The book's versions and the dates its parts last changed.

Mixed into :class:`lib._config.Config`: this is the one group that shells out
(``git log``) and reads file timestamps, and it answers two questions the
manuscript asks for its front matter — which tool/document/source versions this
book records, and when the toolchain and the manuscript were last touched.
"""

from __future__ import annotations

import datetime
import json
import os
import subprocess

GIT_TIMEOUT = 20


_MANIFEST_PATTERNS = {
    "pom.xml": r"<version>\s*([^<\s]+)\s*</version>",
    "pyproject.toml": r'^\s*version\s*=\s*"([^"]+)"',
    "Cargo.toml": r'^\s*version\s*=\s*"([^"]+)"',
}


class BookVersions:
    """Versions and last-change dates, resolved against the book's own tree."""

    # Provided by the book that mixes this in (lib._config.Config).
    root: str
    tree_root: str
    version: str
    sources: dict
    manuscript_dir: str
    _change_stamps: dict[str, str]

    def source_roots(self) -> list[dict[str, str]]: ...

    def state_path(self, name: str) -> str: ...

    def _last_change(self, rel_path: str) -> str:
        """ISO date of the last change under ``rel_path`` (git first, then mtime)."""
        cached = self._change_stamps.get(rel_path)
        if cached:
            return cached
        stamp = ""
        try:
            result = subprocess.run(
                ["git", "log", "-1", "--format=%cs", "--", rel_path],
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=GIT_TIMEOUT,
                check=False,
            )
            stamp = (result.stdout or "").strip()
        except (OSError, subprocess.SubprocessError):
            stamp = ""
        if not stamp:
            newest = 0.0
            root = os.path.join(self.root, rel_path)
            for base, _dirs, files in os.walk(root):
                for name in files:
                    try:
                        newest = max(newest, os.path.getmtime(os.path.join(base, name)))
                    except OSError:
                        continue
            stamp = datetime.date.fromtimestamp(newest).isoformat() if newest else ""
        self._change_stamps[rel_path] = stamp
        return stamp

    def tool_updated(self) -> str:
        """Date the toolchain code last changed (version bumps are not required)."""
        return self._last_change("src/python")

    def book_updated(self) -> str:
        """Date the manuscript last changed."""
        return self._last_change(os.path.relpath(self.manuscript_dir, self.root))

    def source_updated(self) -> str:
        """Date the configured source tree last changed (git path log, then mtime)."""
        # The source tree can live inside a larger repository (a monorepo also holding
        # the toolchain); `git log -1` without a path would report that repository's
        # HEAD instead of the last change under the configured source root.
        source_tree = getattr(self, "source_tree", None)
        try:
            base = source_tree("src_main") if source_tree else ""
        except Exception:
            base = ""
        if not base or not os.path.isdir(base):
            return ""
        try:
            result = subprocess.run(
                ["git", "-C", base, "log", "-1", "--format=%cs", "--", "."],
                capture_output=True,
                text=True,
                timeout=GIT_TIMEOUT,
                check=False,
            )
            stamp = (result.stdout or "").strip()
            if result.returncode == 0 and stamp:
                return stamp
        except (OSError, subprocess.SubprocessError):
            pass
        newest = 0.0
        for folder, _dirs, files in os.walk(base):
            for name in files:
                try:
                    newest = max(newest, os.path.getmtime(os.path.join(folder, name)))
                except OSError:
                    continue
        return datetime.date.fromtimestamp(newest).isoformat() if newest else ""

    def tool_version(self) -> str:
        """The toolchain's own version (independent of book and source)."""
        from lib._version import TOOL_VERSION

        return str(self.sources.get("tool_version") or TOOL_VERSION)

    def doc_version(self) -> str:
        """The document/manuscript version (book.toml [book].version)."""
        return self.version

    def source_versions(self) -> dict[str, str]:
        """Per-root source versions, keyed by label."""
        out: dict[str, str] = {}
        for entry in self.source_roots():
            out[entry["label"]] = entry["version"] or self.source_version()
        return out

    def source_version(self, root: str | None = None) -> str:
        """Version of the analyzed source tree.

        Resolution order: explicit ``[sources].version`` in base.json, then the
        language manifest of the configured source root (pom.xml /
        pyproject.toml / Cargo.toml). Returns 'unknown' when nothing is read.
        """
        explicit = self.sources.get("version")
        if explicit:
            return str(explicit)
        tree_root = getattr(self, "tree_root", self.root)
        if root:
            base = root if os.path.isabs(root) else os.path.join(tree_root, root)
        else:
            source_tree = getattr(self, "source_tree", None)
            try:
                base = source_tree("src_main") if source_tree else os.path.join(
                    tree_root, self.sources.get("src_main", "")
                )
            except Exception:
                base = os.path.join(tree_root, self.sources.get("src_main", ""))
        base = os.path.normpath(base)
        # manifests may sit next to the source root (maven) or inside it (rust/python)
        candidates: list[str] = []
        pom_root = self.sources.get("pom_root")
        if pom_root:
            candidates.append(os.path.normpath(os.path.join(tree_root, pom_root)))
        for folder in (base, os.path.dirname(base)):
            for name in ("pom.xml", "pyproject.toml", "Cargo.toml"):
                candidates.append(os.path.join(folder, name))
        for path in candidates:
            if not os.path.isfile(path):
                continue
            detail = _source_version_from(path, _MANIFEST_PATTERNS[os.path.basename(path)])
            if detail:
                return detail
        version = self._git_version(base)
        return version or "unknown"

    def _git_version(self, base: str) -> str:
        """Tag or short commit of the checked-out source tree, when it is a git repo."""
        directory = os.path.abspath(base)
        while True:
            if os.path.isdir(os.path.join(directory, ".git")):
                try:
                    result = subprocess.run(
                        ["git", "-C", directory, "describe", "--tags", "--always"],
                        capture_output=True,
                        text=True,
                        timeout=GIT_TIMEOUT,
                        check=False,
                    )
                except (OSError, subprocess.SubprocessError):
                    return ""
                detail = result.stdout.strip()
                return detail if result.returncode == 0 and detail else ""
            parent = os.path.dirname(directory)
            if parent == directory:
                return ""
            directory = parent

    def source_digest(self) -> str:
        """The content identity of the digested tree, as the inventory recorded it.

        Empty when the inventory is absent or predates the record: the digest is an
        additive field, so an older state file answers "not known" instead of raising.
        """
        try:
            with open(self.state_path("source-inventory.json"), encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, ValueError):
            return ""
        return str((payload or {}).get("source_digest") or "")

    def versions(self) -> dict:
        """The three versions the toolchain tracks, plus the tree's content identity.

        ``source`` is a string while one tree is digested and a label -> version map
        once several are, which is what the callers that print it already handle.
        ``source_digest`` names the bytes that reading saw; it is empty for several
        trees (there is no single identity to print) and for an inventory that predates
        the record.
        """
        roots = self.source_roots()
        single = len(roots) == 1
        return {
            "tool": self.tool_version(),
            "source": self.source_version() if single else self.source_versions(),
            "doc": self.doc_version(),
            "source_digest": self.source_digest() if single else "",
        }


def source_stamp(version: str, digest: str = "") -> str:
    """`source=<version>@<digest8>`: which tree one reading was taken against.

    The version is the tree's own label and does not move when its files do; the digest
    is what makes two readings under the same label distinguishable. Without a digest
    the stamp still names the version — a reading taken before the tree had an identity
    is labelled, not unlabelled — and with neither the answer is ''. Also empty for
    several trees: there is no single identity to name.
    """
    if not isinstance(version, str) or not version.strip():
        return ""
    version = version.strip()
    return f"source={version}@{digest}" if digest else f"source={version}"


def _source_version_from(path: str, pattern: str) -> str:
    """First regex capture in a manifest file (empty string when absent)."""
    import re as _re

    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return ""
    match = _re.search(pattern, text, _re.MULTILINE)
    return match.group(1).strip() if match else ""
