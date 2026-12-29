#!/usr/bin/env python3
"""One canonical path-count projection shared by outline, section prose and gates.

A chapter's path numbers have three names: how many rows the selected source slice
recorded, how many of them are statically resolvable, and how many survive the
readable table's dedupe/sink filters. Counting each one from a different loop is
what made a prose total smaller than the rows it claimed to retain.
"""

from __future__ import annotations

import os
from collections.abc import Mapping


def selected_files(info: Mapping | None) -> set[str] | None:
    """Files a unit-scoped package selection covers (relative names and basenames)."""
    if not isinstance(info, Mapping):
        return None
    selected = info.get("selected_files")
    if not isinstance(selected, list):
        return None
    out: set[str] = set()
    for name in selected:
        text = str(name or "").replace("\\", "/")
        if not text:
            continue
        out.add(text)
        out.add(os.path.basename(text))
    return out


def in_selection(rel: object, files: set[str] | None) -> bool:
    if files is None:
        return True
    text = str(rel or "").replace("\\", "/")
    return bool(text) and (text in files or os.path.basename(text) in files)


def chapter_path_stats(packages: object) -> dict[str, int]:
    """Recorded and statically resolvable path rows across one chapter's packages."""
    if isinstance(packages, Mapping):
        infos = list(packages.values())
    elif isinstance(packages, (list, tuple)):
        infos = list(packages)
    else:
        infos = []
    recorded = 0
    parsed = 0
    for info in infos:
        if not isinstance(info, Mapping):
            continue
        files = selected_files(info)
        for row in info.get("paths") or []:
            if not isinstance(row, Mapping):
                continue
            if not in_selection(row.get("entry_rel"), files):
                continue
            recorded += 1
            if not str(row.get("broken_at") or "").strip():
                parsed += 1
    return {"recorded": recorded, "parsed": parsed}
