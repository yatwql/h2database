#!/usr/bin/env python3
"""Filesystem helpers for the delivery toolchain.

Every helper converts an ``OSError`` (missing file, permissions, bad
directory) into a single :class:`lib._errors.ToolError`, so the callers stay
free of per-call try/except noise while the message and the exit code travel
together to the entry point. The one exception is the scratch prune
(``prune_scratch``), which turns every ``OSError`` into a kept file instead: a
build must not fail over scratch it was trying to throw away.
"""

from __future__ import annotations

import contextlib
import glob
import io
import json
import os
import stat
import sys
import time
from typing import Any

try:  # `lib/` is also put on sys.path by scripts that import siblings directly
    from ._errors import ToolError
    from ._lazy import config as _config
except ImportError:  # pragma: no cover - only the standalone import path
    from _errors import ToolError
    from _lazy import config as _config


def _die(action: str, path: str, exc: Exception) -> None:
    raise ToolError(f"error: cannot {action} {path}: {exc}")


def read_text(path: str) -> str:
    """Return the whole UTF-8 file, or exit with a clean message."""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError as exc:
        _die("read", path, exc)
    raise AssertionError("unreachable")  # pragma: no cover


def read_lines(path: str) -> list[str]:
    """Return the file as lines, or exit with a clean message."""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.readlines()
    except OSError as exc:
        _die("read", path, exc)
    raise AssertionError("unreachable")  # pragma: no cover


def read_text_raw(path: str) -> str:
    """Read UTF-8 text; OSError propagates so callers keep their handlers."""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError as exc:
        exc.add_note(f"while reading {path}")
        raise


def read_lines_raw(path: str) -> list[str]:
    """Read lines; OSError propagates so callers keep their handlers."""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.readlines()
    except OSError as exc:
        exc.add_note(f"while reading {path}")
        raise


# Test isolation: with BOOK_TEST_GUARD=<toolchain root> set, the suite may not write
# anywhere inside a production book (including tmp/cache/state/dist), nor into the
# tree's logs, artifacts or scratch. Fixture books live in temp dirs and are unaffected;
# a stray write against the checked-out book raises instead of polluting production.
GUARDED_SUFFIXES = (
    "books",  # every real book: manuscript, baselines, dist, state, cache, tmp
    "data/manuscript",  # the hand-written text, on a single-book tree
    "data/baselines",  # the reviewed floors
    "data/snapshots",  # the frozen history
    "data/archive",  # released ledgers
    "data/releases",  # release artifacts
    "data/state",  # derived state a rebuild reads back
    "data/tmp",  # tree-level scratch
    "logs",  # production logs: a suite that writes here buries the real runs
    "dist",  # production artifacts: a suite that writes here ships its own output
)


def _guard_write(path: str) -> None:
    root = os.environ.get("BOOK_TEST_GUARD")
    if not root:
        return
    target = os.path.abspath(path)
    guarded_root = os.path.abspath(root)
    for suffix in GUARDED_SUFFIXES:
        guarded = os.path.join(guarded_root, suffix)
        if target == guarded or target.startswith(guarded + os.sep):
            raise RuntimeError(
                f"test isolation: refusing to write {path} (guarded by BOOK_TEST_GUARD={root})"
            )


def write_text(path: str, text: str) -> None:
    """Write UTF-8 text, or exit with a clean message."""
    _guard_write(path)
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    except OSError as exc:
        _die("write", path, exc)


def load_json(path: str) -> Any:
    """Load a UTF-8 JSON file, or exit with a clean message."""
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except OSError as exc:
        _die("read", path, exc)
    except json.JSONDecodeError as exc:
        raise ToolError(f"error: invalid JSON in {path}: {exc}") from exc
    raise AssertionError("unreachable")  # pragma: no cover


def dump_json(path: str, payload: Any) -> None:
    """Write a JSON payload, or exit with a clean message."""
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    except OSError as exc:
        _die("write", path, exc)


def ensure_dir(path: str) -> None:
    """Create the directory for ``path`` if needed, or exit cleanly."""
    target = os.path.dirname(os.path.abspath(path)) or "."
    _guard_write(target)
    try:
        os.makedirs(target, exist_ok=True)
    except OSError as exc:
        _die("create directory", target, exc)


def python_files(root: str) -> list[str]:
    """Every ``*.py`` under ``root``, sorted, ignoring bytecode caches."""
    return sorted(
        p
        for p in glob.glob(os.path.join(root, "**", "*.py"), recursive=True)
        if "__pycache__" not in p
    )


def _outside(path: str, blocked: tuple[str, ...]) -> bool:
    """Whether ``path`` is neither one of the blocked subtrees nor inside one."""
    target = os.path.abspath(path)
    return not any(target == b or target.startswith(b + os.sep) for b in blocked)


def _used_at(info: os.stat_result) -> float:
    """When a scratch file was last written *or* read: for a cache, a hit is use."""
    return max(info.st_mtime, info.st_atime)


def prune_scratch(roots: tuple[str, ...], cutoff: float, never: tuple[str, ...] = ()) -> dict:
    """Remove scratch files last used before ``cutoff``, and the directories that empties.

    The one helper here that must not fail its caller: a scratch tree that is missing,
    read-only or being written by another process is scratch either way, so an
    ``OSError`` keeps the file rather than raising. Only ``roots`` are walked — a path
    outside them is never named, and a subtree in ``never`` is not entered even when it
    sits inside a root; only regular files are removed (a symlink is skipped and never
    followed, so a link cannot make this reach outside the tree). A root that is itself a
    symlink is skipped rather than followed: ``data/tmp -> /big/scratch`` names a tree this
    build does not own, and emptying it at the target is the one reach the link would buy.
    A root reached through a link higher up is resolved first, so the ``never`` comparison
    sees where it actually lands. A directory goes only when this call left it empty.

    The stamp is the later of write time and read time. ``tmp/weld/`` is a cache keyed by
    the digest of the inputs a welded font program is a function of
    (``render/pdf_font_program.py``): a hit hands back the bytes stored for those inputs
    without rewriting the entry, so written-time alone would age out exactly the entries
    the unchanged manuscript keeps reusing, and pay for a re-weld on the next build. A
    file an earlier run read is one the next run can reuse, so a read keeps it too.

    Returns the counts a caller logs once: ``{"files", "dirs", "bytes"}``.
    """
    blocked = tuple(os.path.realpath(path) for path in never)
    counts = {"files": 0, "dirs": 0, "bytes": 0}
    for root in roots:
        if os.path.islink(root):
            continue
        top = os.path.realpath(root)
        if not _outside(top, blocked) or not os.path.isdir(top):
            continue
        emptied: set[str] = set()
        for dirpath, dirnames, filenames in os.walk(top):
            dirnames[:] = [
                name for name in dirnames if _outside(os.path.join(dirpath, name), blocked)
            ]
            if not _outside(dirpath, blocked):
                continue
            for name in filenames:
                path = os.path.join(dirpath, name)
                try:
                    info = os.lstat(path)
                except OSError:
                    continue
                if not stat.S_ISREG(info.st_mode) or _used_at(info) >= cutoff:
                    continue
                try:
                    os.remove(path)
                except OSError:
                    continue
                counts["files"] += 1
                counts["bytes"] += info.st_size
                emptied.add(dirpath)
        counts["dirs"] += _drop_emptied(emptied, top, blocked)
    return counts


def _drop_emptied(emptied: set[str], top: str, blocked: tuple[str, ...]) -> int:
    """Remove the directories this prune emptied, walking up while they stay empty."""
    removed = 0
    for start in sorted(emptied, key=len, reverse=True):
        current = start
        while current != top and _outside(current, blocked):
            try:
                if os.listdir(current):
                    break
                os.rmdir(current)
            except OSError:
                break
            removed += 1
            current = os.path.dirname(current)
    return removed


def scratch_dirs() -> tuple[str, ...]:
    """The two trees a build writes scratch into: this book's `tmp/`, then the tree's own.

    Both are gitignored and regenerated, which is what makes expiry safe. `cache/`,
    `dist/`, `state/` and the manuscript are read back by a later step and are not
    scratch, whatever they sit next to.
    """
    roots = (_config.tmp_dir(), os.path.join(_config.TOOLCHAIN_ROOT, "data", "tmp"))
    return tuple(dict.fromkeys(os.path.abspath(root) for root in roots))


def tmp_retention_days() -> int:
    """How long scratch survives: `base.json [tmp] retention_days`, else the archive window.

    The fallback is `[archive] retention_days` because both answer the same question —
    how much history this tree keeps — so a book that shortened one does not silently
    get a different answer from the other.
    """
    policy = _config.POLICY
    days = (policy.get("tmp") or {}).get("retention_days")
    if days is None:
        days = (policy.get("archive") or {}).get("retention_days", 45)
    try:
        return max(1, int(days))
    except (TypeError, ValueError):
        return 45


def expire_scratch() -> dict:
    """Age both scratch trees out, returning the counts the caller logs once.

    Called where a build already starts, so it costs nothing extra: the build is about
    to write into these trees anyway, and this is one directory walk with no rendering.
    """
    return prune_scratch(
        scratch_dirs(),
        time.time() - tmp_retention_days() * 86400,
        never=(_config.DIST_DIR, _config.MANUSCRIPT_DIR, _config.state_dir(), _config.cache_dir()),
    )


def pin_stdout_utf8() -> None:
    """Best-effort UTF-8 stdout.

    Safe to call from any module and any number of times: it is a no-op when
    stdout already speaks UTF-8 (or cannot be wrapped, e.g. under a test
    harness that replaced sys.stdout).
    """
    stream = sys.stdout
    encoding = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
    if encoding.startswith("utf8"):
        return
    buffer = getattr(stream, "buffer", None)
    if buffer is None:
        return
    with contextlib.suppress(AttributeError, ValueError):
        sys.stdout = io.TextIOWrapper(buffer, encoding="utf-8", line_buffering=True)
