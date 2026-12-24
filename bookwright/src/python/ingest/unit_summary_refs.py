#!/usr/bin/env python3
"""Where each unit's source summary is first quoted in a generated chapter.

The mechanism-overview lead quotes the source summary of its first few core units
once. Later sections either quote a summary once (when it was not introduced there)
or point back to the section that already quoted it. Keeping the rule in one helper
makes every section and the repetition gate agree on the first occurrence.
"""

from __future__ import annotations

from collections.abc import Mapping


def overview_quoted_names(units: object, limit: int = 3) -> set[str]:
    """Unit names whose source summary is quoted in the mechanism-overview lead."""
    names: set[str] = set()
    count = 0
    if not isinstance(units, (list, tuple)):
        return names
    for raw in units:
        if not isinstance(raw, Mapping):
            continue
        if str(raw.get("kind") or "unknown") in ("const", "constant", "variable"):
            continue
        count += 1
        name = str(raw.get("name") or "")
        if name and str(raw.get("summary") or "").strip():
            names.add(name)
        if count >= limit:
            break
    return names


def summary_refs(units: object, *, overview_ref: str, detail_ref: str) -> dict[str, str]:
    """Unit name -> cross-reference of where its source summary is first quoted."""
    overview = overview_quoted_names(units)
    refs: dict[str, str] = {}
    if not isinstance(units, (list, tuple)):
        return refs
    for raw in units:
        if not isinstance(raw, Mapping):
            continue
        name = str(raw.get("name") or "")
        if name and str(raw.get("summary") or "").strip():
            refs[name] = overview_ref if name in overview else detail_ref
    return refs
