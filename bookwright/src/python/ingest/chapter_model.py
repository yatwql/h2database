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


def _public_entry_count(info: Mapping, label: str, members: list[dict]) -> int:
    surface = info.get("api_surface")
    if isinstance(surface, list) and surface:
        keys = {
            (str(row.get("unit") or ""), str(row.get("api") or ""))
            for row in surface
            if isinstance(row, Mapping) and row.get("api") and _file_label(row.get("rel")) == label
        }
        return len(keys)
    return sum(public_api_count(unit) for unit in members if unit_kind(unit) != "const")


def internal_groups(info: Mapping | None) -> list[dict]:
    """File groups with canonical unit counts and deduped public entries."""
    if not isinstance(info, Mapping):
        return []
    units = chapter_facts.unit_rows(info)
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

    def size(record: Mapping) -> int:
        return int(record.get("lines") or 0) or sum(
            int(unit.get("lines") or 0) for unit in record.get("members") or []
        )

    ordered = sorted(files.values(), key=lambda item: (-size(item), item["label"]))
    out: list[dict] = []
    for record in ordered:
        members = list(record.get("members") or [])
        count = _public_entry_count(info, str(record["label"]), members) if members else 0
        out.append(
            {
                "label": record["label"],
                "rel": record.get("rel") or record["label"],
                "lines": size(record),
                "public_entries": count,
                "units": len(members),
                "summary": (
                    f"{len(members)} 个单元 · {size(record):,} 行 · 公开入口 {count} 个"
                    if members
                    else (f"{size(record):,} 行" if size(record) else "")
                ),
                "items": [
                    {
                        "name": str(unit.get("name") or ""),
                        "kind": unit_kind(unit),
                        "lines": int(unit.get("lines") or 0),
                        "public_entries": public_api_count(unit),
                        "detail": (
                            f"{_KIND_LABELS.get(unit_kind(unit), '单元')} · "
                            f"{int(unit.get('lines') or 0):,} 行 · "
                            f"{public_api_count(unit)} 公开入口"
                        ),
                    }
                    for unit in members[:6]
                ],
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
            if str(item[1].get("name") or "")
            and str(item[1].get("name") or "") in str(title or "")
        ]
        package, unit = max(
            named or candidates,
            key=lambda item: (
                (len(str(item[1].get("name") or "")) if named else 0),
                int(item[1].get("lines") or 0),
                str(item[1].get("name") or ""),
            ),
        )
        main = {
            "package": package,
            "name": str(unit.get("name") or ""),
            "kind": unit_kind(unit),
            "anchor": (
                f"{_file_rel(unit.get('rel') or unit.get('file'))}:{int(unit.get('line') or 0)}"
                if unit.get("rel") or unit.get("file")
                else ""
            ),
            "lines": int(unit.get("lines") or 0),
            "public_entries": public_api_count(unit),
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
