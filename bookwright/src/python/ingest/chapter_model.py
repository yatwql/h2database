#!/usr/bin/env python3
"""One chapter's canonical fact model: units, file groups, paths and counts.

All renderers and gates that quote a number or enumerate a chapter's units read this
model. It is derived from `chapter_facts` (full unit roster), `api_surface` (deduped
public entries) and `lib._path_counts` (recorded/parsed paths), so prose, tables,
figures, index and glossary cannot drift into separate recounts.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from ingest import chapter_facts
from ingest.source_units import public_api_count, unit_kind
from lib import _path_counts

_KIND_LABELS = {"type": "类型", "function": "函数", "const": "常量", "unknown": "单元"}


def _file_rel(value: object) -> str:
    return str(value or "").replace("\\", "/").strip()


def _file_label(value: object) -> str:
    path = _file_rel(value)
    return os.path.basename(path) if path else ""


def _unit_public_entry_counts(info: Mapping, units: list[dict]) -> dict[str, int]:
    """Per-unit public entry counts from the same source as the chapter total.

    When the outline carries deduplicated `api_surface` rows, each unit counts its
    distinct `(unit, api)` entries there (the same keys `chapter_facts` sums for the
    package total); otherwise each unit's `public_api_count` is the fallback.
    """
    names = [str(unit.get("name") or "") for unit in units]
    surface = info.get("api_surface")
    if isinstance(surface, list) and surface:
        apis: dict[str, set[str]] = {name: set() for name in names if name}
        for row in surface:
            if not isinstance(row, Mapping):
                continue
            name = str(row.get("unit") or "")
            api = str(row.get("api") or "")
            if api and name in apis:
                apis[name].add(api)
        return {name: len(found) for name, found in apis.items()}
    counts: dict[str, int] = {}
    for unit in units:
        name = str(unit.get("name") or "")
        if name and name not in counts:
            counts[name] = public_api_count(unit)
    return counts


def _public_entry_count(
    info: Mapping,
    label: str,
    members: list[dict],
    counts: Mapping[str, int] | None = None,
) -> int:
    """Public entries for one file group, summed from its units' shared counts."""
    if not label or not members:
        return 0
    per_unit = counts if counts is not None else _unit_public_entry_counts(info, members)
    return sum(int(per_unit.get(str(unit.get("name") or ""), 0)) for unit in members)


def _group_items(members: list[dict], unit_counts: Mapping[str, int]) -> list[dict]:
    items: list[dict] = []
    for unit in members[:6]:
        name = str(unit.get("name") or "")
        kind = unit_kind(unit)
        lines = int(unit.get("lines") or 0)
        entries = int(unit_counts.get(name, 0))
        kind_label = _KIND_LABELS.get(kind, "单元")
        if not chapter_facts.is_public_unit(unit):
            kind_label = f"包内{kind_label}"
        items.append(
            {
                "name": name,
                "kind": kind,
                "lines": lines,
                "public_entries": entries,
                "detail": f"{kind_label} · {lines:,} 行 · {entries} 公开入口",
            }
        )
    return items


def _entry_bits(members: list[dict], unit_counts: Mapping[str, int]) -> list[str]:
    bits: list[str] = []
    for unit in members:
        name = str(unit.get("name") or "")
        entries = int(unit_counts.get(name, 0))
        if name and entries > 0:
            bits.append(f"{name} {entries}")
    return bits


def _record_size(record: Mapping) -> int:
    return int(record.get("lines") or 0) or sum(
        int(unit.get("lines") or 0) for unit in record.get("members") or []
    )


def _group_summary(
    members: list[dict],
    unit_counts: Mapping[str, int],
    count: int,
    size: int,
) -> str:
    size_text = f"文件 {size:,} 行"
    if not members:
        return size_text if size else ""
    public_members = [unit for unit in members if chapter_facts.is_public_unit(unit)]
    internal_members = [unit for unit in members if not chapter_facts.is_public_unit(unit)]
    public_bits = _entry_bits(public_members, unit_counts)
    public_desc = f"（{'、'.join(public_bits)}）" if public_bits else ""
    if not internal_members:
        return f"{len(members)} 个单元 · {size_text} · 公开入口合计 {count} 个{public_desc}"
    internal_bits = _entry_bits(internal_members, unit_counts)
    internal_label = (
        "包内类型" if all(unit_kind(unit) == "type" for unit in internal_members) else "包内单元"
    )
    internal_names = "、".join(
        str(unit.get("name") or "") for unit in internal_members if str(unit.get("name") or "")
    )
    unit_part = (
        f"{len(public_members)} 个公开单元{public_desc}+ "
        f"{len(internal_members)} 个{internal_label} {internal_names}".rstrip()
    )
    if internal_bits:
        unit_part += f"（{'、'.join(internal_bits)}）"
    return f"{unit_part} · {size_text} · 公开入口合计 {count} 个"


def internal_groups(info: Mapping | None) -> list[dict]:
    """File groups with canonical unit counts and deduped public entries."""
    if not isinstance(info, Mapping):
        return []
    units = chapter_facts.unit_rows(info)
    unit_counts = _unit_public_entry_counts(info, units)
    raw_lines = info.get("file_lines")
    file_lines = raw_lines if isinstance(raw_lines, Mapping) else {}
    files: dict[str, dict] = {}
    for rel, value in file_lines.items():
        path = _file_rel(rel)
        label = _file_label(path)
        if not label:
            continue
        record = files.setdefault(label, {"label": label, "rel": path, "lines": 0, "members": []})
        record["lines"] = max(record["lines"], int(value or 0))
    for unit in units:
        rel = _file_rel(unit.get("rel") or unit.get("file"))
        label = _file_label(rel) if rel else str(unit.get("name") or "")
        record = files.setdefault(label, {"label": label, "rel": rel, "lines": 0, "members": []})
        record["members"].append(unit)

    ordered = sorted(files.values(), key=lambda item: (-_record_size(item), item["label"]))
    out: list[dict] = []
    for record in ordered:
        members = list(record.get("members") or [])
        count = (
            _public_entry_count(info, str(record["label"]), members, unit_counts) if members else 0
        )
        items = _group_items(members, unit_counts)
        size = _record_size(record)
        summary = _group_summary(members, unit_counts, count, size)
        out.append(
            {
                "label": record["label"],
                "rel": record.get("rel") or record["label"],
                "lines": size,
                "public_entries": count,
                "units": len(members),
                "summary": summary,
                "items": items,
            }
        )
    return out


def build_chapter_model(
    packages: Mapping | None,
    *,
    chapter_file: str = "",
    title: str = "",
    package_labels: Mapping[str, str] | None = None,
) -> dict:
    """Return the serializable fact model for one chapter."""
    clean = {
        str(name): info for name, info in (packages or {}).items() if isinstance(info, Mapping)
    }
    roster = chapter_facts.chapter_roster(clean)
    totals = roster["totals"]
    substantive = sum(len(entry["substantive"]) for entry in roster["packages"].values())
    public_units = sum(len(entry["public_units"]) for entry in roster["packages"].values())
    files: list[dict] = []
    package_rows: list[dict] = []
    for name, info in sorted(clean.items()):
        groups = internal_groups(info)
        files.extend(groups)
        entry = roster["packages"][name]
        package_rows.append(
            {
                "name": name,
                "label": (package_labels or {}).get(name, name),
                "files": int(info.get("files") or 0),
                "lines": int(info.get("lines") or 0),
                "units": entry["counts"]["all"],
                "types": entry["counts"]["types"],
                "functions": entry["counts"]["functions"],
                "constants": entry["counts"]["constants"],
                "public_units": entry["counts"]["public_units"],
                "public_entries": entry["counts"]["public_entries"],
            }
        )
    main = None
    candidates = [
        (package, unit)
        for package, info in sorted(clean.items())
        for unit in chapter_facts.substantive_rows(info)
    ]
    if candidates:
        named = [
            item
            for item in candidates
            if str(item[1].get("name") or "") and str(item[1].get("name") or "") in str(title or "")
        ]
        package, unit = max(
            named or candidates,
            key=lambda item: (
                (len(str(item[1].get("name") or "")) if named else 0),
                int(item[1].get("lines") or 0),
                str(item[1].get("name") or ""),
            ),
        )
        unit_name = str(unit.get("name") or "")
        main_counts = _unit_public_entry_counts(clean[package], [unit])
        main = {
            "package": package,
            "name": unit_name,
            "kind": unit_kind(unit),
            "anchor": (
                f"{_file_rel(unit.get('rel') or unit.get('file'))}:{int(unit.get('line') or 0)}"
                if unit.get("rel") or unit.get("file")
                else ""
            ),
            "lines": int(unit.get("lines") or 0),
            "public_entries": int(main_counts.get(unit_name, 0)),
        }
    path_stats = _path_counts.chapter_path_stats(clean)
    counts = {
        "packages": totals["packages"],
        "all_units": totals["all"],
        "core_units": substantive,
        "types": totals["types"],
        "functions": totals["functions"],
        "constants": totals["constants"],
        "public_units": public_units,
        "public_entries": totals["public_entries"],
    }
    return {
        "schema": 1,
        "chapter_file": str(chapter_file or ""),
        "title": str(title or ""),
        "counts": counts,
        "packages": package_rows,
        "files": files,
        "paths": dict(path_stats),
        "main_unit": main or {},
    }
