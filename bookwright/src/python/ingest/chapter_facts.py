#!/usr/bin/env python3
"""One canonical unit roster per chapter, shared by prose, tables, index and glossary.

Every section that names a chapter's units, counts its types/functions/constants or
prints a capped unit table reads the same roster from here. The outline records the
full selected unit list under `chapter_units`; `key_classes` stays as the compact
top-N view for legacy callers. When an older package entry has no `chapter_units`,
the roster falls back to `key_classes`.
"""

from __future__ import annotations

from collections.abc import Mapping

from ingest.source_units import (
    is_substantive_unit,
    is_test_unit,
    package_public_entries,
    public_api_count,
    unit_kind,
)


def unit_rows(info: Mapping | None) -> list[dict]:
    """Every production unit selected for this chapter package, one copy per name."""
    if not isinstance(info, Mapping):
        return []
    rows = info.get("chapter_units")
    if not isinstance(rows, list):
        rows = info.get("key_classes")
    if not isinstance(rows, list):
        rows = info.get("classes")
    out: list[dict] = []
    seen: set[str] = set()
    for row in rows or []:
        if not isinstance(row, Mapping):
            continue
        name = str(row.get("name") or "").strip()
        if not name or name in seen or is_test_unit(dict(row)):
            continue
        seen.add(name)
        item = dict(row)
        item["name"] = name
        item["kind"] = unit_kind(item)
        out.append(item)
    return out


def _display_key(row: Mapping) -> tuple:
    return (-int(row.get("lines") or 0), str(row.get("name") or ""))


def display_rows(info: Mapping | None, limit: int = 0) -> list[dict]:
    """Roster in display order (largest first, name tie-break), optionally capped."""
    rows = sorted(unit_rows(info), key=_display_key)
    if limit and int(limit) > 0:
        rows = rows[: int(limit)]
    return rows


def substantive_rows(info: Mapping | None) -> list[dict]:
    """Types/functions of the package in display order (fallback: all units)."""
    rows = sorted(unit_rows(info), key=_display_key)
    substantive = [row for row in rows if is_substantive_unit(row)]
    return substantive or rows


def is_public_unit(row: Mapping) -> bool:
    """Whether a unit has a public surface (explicit flag, else public API count)."""
    raw = row.get("public")
    if raw is None:
        return public_api_count(dict(row)) > 0
    return bool(raw)


def public_substantive_rows(info: Mapping | None) -> list[dict]:
    """Public types/functions of the package in display order."""
    return [row for row in substantive_rows(info) if is_public_unit(row)]


def split_kinds(rows: list[dict]) -> dict[str, list[dict]]:
    """Partition rows into the three tables a chapter prints (unknown joins types)."""
    types: list[dict] = []
    functions: list[dict] = []
    constants: list[dict] = []
    for row in rows:
        kind = unit_kind(row)
        if kind == "function":
            functions.append(row)
        elif kind == "const":
            constants.append(row)
        else:
            types.append(row)
    return {"types": types, "functions": functions, "constants": constants}


def package_facts(info: Mapping | None, *, limit: int = 0) -> dict:
    """Canonical counts and capped display groups for one chapter package."""
    rows = unit_rows(info)
    groups = split_kinds(rows)
    shown = display_rows(info, limit)
    shown_names = {str(row.get("name") or "") for row in shown}
    remainder = [row for row in rows if str(row.get("name") or "") not in shown_names]
    substantive = substantive_rows(info)
    public_units = public_substantive_rows(info)
    return {
        "units": rows,
        "types": groups["types"],
        "functions": groups["functions"],
        "constants": groups["constants"],
        "shown": shown,
        "shown_groups": split_kinds(shown),
        "remainder": remainder,
        "substantive": substantive,
        "public_units": public_units,
        "counts": {
            "units": len(substantive),
            "all": len(rows),
            "types": len(groups["types"]),
            "functions": len(groups["functions"]),
            "constants": len(groups["constants"]),
            "public_units": len(public_units),
            "public_entries": package_public_entries(dict(info or {})),
        },
    }


def chapter_roster(packages: Mapping | None, *, limit: int = 0) -> dict:
    """The chapter-wide roster: per-package facts plus summed totals."""
    clean = {
        str(name): info for name, info in (packages or {}).items() if isinstance(info, Mapping)
    }
    entries = {name: package_facts(info, limit=limit) for name, info in clean.items()}
    totals = {
        "packages": len(clean),
        "units": sum(entry["counts"]["units"] for entry in entries.values()),
        "all": sum(entry["counts"]["all"] for entry in entries.values()),
        "types": sum(entry["counts"]["types"] for entry in entries.values()),
        "functions": sum(entry["counts"]["functions"] for entry in entries.values()),
        "constants": sum(entry["counts"]["constants"] for entry in entries.values()),
        "public_entries": sum(entry["counts"]["public_entries"] for entry in entries.values()),
    }
    return {"packages": entries, "totals": totals}
