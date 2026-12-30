#!/usr/bin/env python3
"""What moved in the analyzed source tree since the last digest.

`digest.py` keeps the previous inventory beside the current one. Comparing the two
answers two different questions:

* did anything change at all — the inventory's recorded content identity
  (`source_digest`) answers that, and it is what the chapter renderer asks before
  refreshing fact blocks;
* what changed — added and removed packages, and how the totals moved. That is the
  part a person needs before deciding to re-run the analysis: "the source tree
  changed" says nothing about whether it was one file or one subsystem.

Both answers live here so the digest, the renderer and the TUI cannot drift apart.
"""

from __future__ import annotations

import datetime
import json
import os
from typing import Any

from lib import _fsutil
from lib._lazy import config as _config


def inventory_path(previous: bool = False) -> str:
    """The current (or the kept) source inventory."""
    name = "source-inventory.prev.json" if previous else "source-inventory.json"
    return _config.state_path(name)


def load(path: str) -> dict[str, Any]:
    """The inventory at ``path``, or an empty mapping when it cannot be read."""
    try:
        return json.loads(_fsutil.read_text(path))
    except (OSError, ValueError, SystemExit):
        # read_text turns a missing file into a clean exit; here absence is expected
        return {}


def source_version() -> str:
    """The analyzed tree's version, as the digest recorded it.

    The inventory is the digest's own record of the tree it walked, so it wins over
    the configured value, which a person can edit without re-digesting. An empty
    string means "not known" — callers leave the field alone rather than print
    ``unknown`` on a cover.
    """
    recorded = str(load(inventory_path()).get("source_version") or "")
    if recorded:
        return recorded
    try:
        resolved = _config.versions().get("source")
    except _config.ConfigError:
        return ""
    return resolved if isinstance(resolved, str) and resolved != "unknown" else ""


def content_identity(payload: dict[str, Any]) -> str:
    """The content identity an inventory records, '' for one that predates the record."""
    return str(payload.get("source_digest") or "")


def diff(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """What changed between two inventories: packages, files, lines."""
    old_packages = set(old.get("packages") or {})
    new_packages = set(new.get("packages") or {})

    def total(payload: dict[str, Any], key: str) -> int:
        raw = (payload.get("totals") or {}).get(key)
        return int(raw or 0)

    return {
        "added": sorted(new_packages - old_packages),
        "removed": sorted(old_packages - new_packages),
        "packages": total(new, "packages") - total(old, "packages"),
        "files": total(new, "files") - total(old, "files"),
        "lines": total(new, "lines") - total(old, "lines"),
    }


def _signed(value: int) -> str:
    return f"{value:+,}" if value else "0"


def summary(moved: dict[str, Any]) -> str:
    """One line: the packages that appeared or went, and how the totals moved."""
    parts = []
    if moved["added"]:
        shown = ", ".join(moved["added"][:3])
        more = f" 等 {len(moved['added'])} 个" if len(moved["added"]) > 3 else ""
        parts.append(f"新增包 {shown}{more}")
    if moved["removed"]:
        shown = ", ".join(moved["removed"][:3])
        more = f" 等 {len(moved['removed'])} 个" if len(moved["removed"]) > 3 else ""
        parts.append(f"移除包 {shown}{more}")
    parts.append(
        f"包 {_signed(moved['packages'])} / 文件 {_signed(moved['files'])}"
        f" / 行 {_signed(moved['lines'])}"
    )
    return "，".join(parts)


def _stamp(path: str) -> str:
    """The file's mtime as a date; empty when it cannot be read."""
    try:
        return datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat()
    except OSError:  # pragma: no cover - best effort
        return ""


def state_paths() -> tuple[str, str]:
    """(current, previous) inventory paths for the active book."""
    return inventory_path(), inventory_path(previous=True)


def preview_line(identity: str, current: str, previous: str) -> tuple[str, bool]:
    """('源码清单：…', changed) comparing the live source identity with stored state.

    The TUI runs this before an analysis action; without a live identity it falls
    back to the last digest pair. A live identity equal to the stored current
    inventory means the tree has not moved since that digest; a different one means
    it has, even if the stored pair still agrees with itself.
    """
    if not identity:
        return change_line(current, previous)
    if not os.path.isfile(current):
        return "源码清单：首次 ingest（无上次记录可比）", True
    current_payload = load(current)
    before = content_identity(current_payload)
    if not before:
        return change_line(current, previous)
    if before == identity:
        return f"源码清单：与上次一致（内容身份 {identity} 未变，事实块不应变）", False
    return f"源码清单：源码已变化（内容身份 {before} → {identity}，本次将重新 digest）", True


def change_line(current: str, previous: str) -> tuple[str, bool]:
    """('源码清单：…', changed) comparing the current inventory with the kept one.

    Both paths are arguments on purpose: this module must not hold a configuration of
    its own, or a caller that switched books would read the previous one's state.

    The verdict is the recorded content identity (`source_digest`) when both
    inventories carry one: it moves when the bytes move, and stays put when only an
    mtime or the tool version did. An inventory written before that record existed has
    none, so the older comparison stands — byte equality first, then the fields the
    digest wrote (packages, files, lines) — and both are reported the same way.
    """

    if not os.path.isfile(previous):
        return "源码清单：首次 ingest（无上次记录可比）", True
    try:
        _fsutil.read_text(previous)
        _fsutil.read_text(current)
    except OSError:
        return "源码清单：上次记录不可读，按已变化处理", True
    old, new = load(previous), load(current)
    # `updated_at` records when the digest ran, not what it saw: two readings of the
    # same tree differ in that field, so the pre-identity comparison ignores it.
    same = {k: v for k, v in old.items() if k != "updated_at"} == {
        k: v for k, v in new.items() if k != "updated_at"
    }
    when = _stamp(previous)
    tail = f"，上次分析 {when}" if when else ""
    before, after = content_identity(old), content_identity(new)
    if before and after:
        if before == after:
            return f"源码清单：与上次一致（内容身份 {after} 未变，事实块不应变）", False
        moved = summary(diff(old, new))
        return f"源码清单：已变化（内容身份 {before} → {after}，{moved}{tail}）", True
    if same:
        return "源码清单：与上次一致（源码树无变化，事实块不应变）", False
    moved = summary(diff(old, new))
    return f"源码清单：已变化（{moved}{tail}）", True


_UPDATED: dict[str, str] = {}


def updated_at(path: str) -> str:
    """The day the source inventory was recorded, as ``YYYY-MM-DD``.

    The header shows it so a reader can tell "this book describes a tree from last week"
    from "the tree moved under the book". The inventory records the day the digest ran
    (``updated_at``); records written before that field existed fall back to the file's
    own mtime. It never asks git, so commits to the toolchain in the same repository
    do not move the source date. Cached per path: the header redraws on every keypress.
    """
    if not path:
        return ""
    if path in _UPDATED:
        return _UPDATED[path]
    day = str(load(path).get("updated_at") or "")
    if not day:
        day = _stamp(path)
    _UPDATED[path] = day
    return day
