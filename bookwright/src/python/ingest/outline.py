#!/usr/bin/env python3
"""Plan the manuscript outline from the source inventory (stage 1).

Reads ``state/source-inventory.json`` from the book's state (produced by
``digest.py``) plus the chapter -> package mapping in
``book.toml`` and writes ``state/outline.json``:
per chapter, the packages it must cover with their size and key classes.

This module is the inventory's only reader downstream of the digest: the outline carries
the failure and invariant rows themselves, not a count of them, because the blocks that
print them have to say what the row cap hides. ``chapters.py`` therefore reads the outline
and nothing else — parsing the 1.5 MB inventory there duplicated lists this file already
copied, and bought nothing the chapter renders.

Usage:
  python outline.py            # write the outline
  python outline.py --json     # print it
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import source_model
from lib import _config, _errors, _fsutil


def inventory_path() -> str:
    """The inventory the outline is derived from, resolved when used."""
    return _config.state_path("source-inventory.json")


def outline_path() -> str:
    """Where this book keeps its outline."""
    return _config.state_path("outline.json")


def _selector(value: str) -> tuple[str, str]:
    """Split a `package@unit` selector; bare package names have an empty unit."""
    if "@" in value:
        package, unit = value.split("@", 1)
        return package, unit
    return value, ""


def ownership_conflicts(mapping: dict[str, list[str]]) -> dict[str, list[str]]:
    """Packages or units claimed by more than one chapter (single-owner rule)."""
    owners: dict[str, list[str]] = {}
    full_owners: dict[str, list[str]] = {}
    for chapter, packages in mapping.items():
        for selector in packages:
            package, unit = _selector(selector)
            key = f"{package}@{unit}" if unit else package
            owners.setdefault(key, []).append(chapter)
            if not unit:
                full_owners.setdefault(package, []).append(chapter)
    conflicts = {key: vals for key, vals in owners.items() if len(vals) > 1}
    for package, vals in full_owners.items():
        if len(vals) == 1:
            continue
        conflicts.setdefault(package, vals)
    for key, vals in owners.items():
        package, unit = _selector(key)
        if (
            unit
            and len(vals) == 1
            and package in full_owners
            and vals[0] not in full_owners[package]
        ):
            conflicts[key] = [*full_owners[package], *vals]
    return conflicts


def _norm_path(value: object) -> str:
    return str(value or "").replace("\\", "/")


def _is_test_path(path: object) -> bool:
    """Whether a source coordinate lives in a test file or test directory."""
    rel = _norm_path(path)
    if not rel:
        return False
    return source_model.is_test_unit({"file": os.path.basename(rel), "rel": rel})


def _production_paths(paths: list[dict] | None) -> list[dict]:
    """Call paths with both ends in production files; test chains are not chapter prose."""
    return [
        row
        for row in (paths or [])
        if not _is_test_path(row.get("entry_rel")) and not _is_test_path(row.get("sink_rel"))
    ]


def _selected_files(classes: list[dict]) -> set[str]:
    """Paths and basenames a unit selection covers, for filtering package-level facts."""
    found: set[str] = set()
    for row in classes or []:
        for key in ("rel", "file"):
            value = _norm_path(row.get(key))
            if value:
                found.add(value)
                found.add(os.path.basename(value))
    return found


def _matches_selected(rel: object, selected: set[str]) -> bool:
    path = _norm_path(rel)
    if not path:
        return False
    return path in selected or os.path.basename(path) in selected


def _fact_rows(
    rows: list[dict] | None, selected: set[str] | None, include_unscoped: bool
) -> list[dict]:
    """Failure/invariant rows that belong to production files of the selection."""
    kept: list[dict] = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        rel = _norm_path(row.get("rel"))
        if not rel:
            if include_unscoped:
                kept.append(row)
            continue
        if _is_test_path(rel):
            continue
        if selected is not None and not _matches_selected(rel, selected):
            continue
        kept.append(row)
    return kept


def _relevant_paths(paths: list[dict] | None, selected: set[str] | None) -> list[dict]:
    """Production call paths touching a selected unit's files (all when no split)."""
    rows = _production_paths(paths)
    if selected is None:
        return rows
    return [
        row
        for row in rows
        if _matches_selected(row.get("entry_rel"), selected)
        or _matches_selected(row.get("sink_rel"), selected)
    ]


def _extend_unique(target: dict, key: str, rows: list[dict]) -> None:
    """Append rows not already present, so selectors sharing a chapter never duplicate."""
    existing = target[key]
    seen = {json.dumps(row, sort_keys=True, ensure_ascii=False) for row in existing}
    for row in rows:
        signature = json.dumps(row, sort_keys=True, ensure_ascii=False)
        if signature not in seen:
            seen.add(signature)
            existing.append(row)


def _unit_surface_rows(classes: list[dict]) -> list[dict]:
    """Every public substantive production unit in a selection, with its coordinate.

    Chapters must name every unit the coverage matrix checks; the type tables cap
    their rows for readability, this index is the complete evidence list behind them.
    """
    rows: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for unit in classes or []:
        if not isinstance(unit, dict) or not unit.get("name"):
            continue
        if source_model.is_test_unit(unit) or source_model.unit_kind(unit) == "const":
            continue
        unit_name = str(unit.get("name") or "")
        rel = _norm_path(unit.get("rel") or unit.get("file"))
        if not rel:
            continue
        public = bool(unit.get("public", source_model.public_api_count(unit) > 0))
        if not public:
            continue
        raw_lines = unit.get("api_lines")
        api_lines: dict = raw_lines if isinstance(raw_lines, dict) else {}
        lines = [_int(value) for value in api_lines.values() if _int(value) > 0]
        line = _int(unit.get("line")) or (min(lines) if lines else 0)
        key = (unit_name, rel)
        if key in seen:
            continue
        seen.add(key)
        rows.append(
            {
                "unit": unit_name,
                "kind": str(unit.get("kind") or ""),
                "rel": rel,
                "line": line,
            }
        )
    return rows


def _api_surface_rows(classes: list[dict]) -> list[dict]:
    """Every public API entry in a unit selection, with its production coordinate."""
    rows: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for unit in classes or []:
        if not isinstance(unit, dict) or not unit.get("public"):
            continue
        if source_model.is_test_unit(unit):
            continue
        unit_name = str(unit.get("name") or "")
        rel = _norm_path(unit.get("rel") or unit.get("file"))
        if not unit_name or not rel:
            continue
        raw_lines = unit.get("api_lines")
        api_lines: dict = raw_lines if isinstance(raw_lines, dict) else {}
        raw_summaries = unit.get("api_summaries")
        summaries: dict = raw_summaries if isinstance(raw_summaries, dict) else {}
        names = {str(item) for item in (unit.get("api") or []) if str(item)}
        names.update(str(item) for item in api_lines if str(item))
        for api in sorted(names):
            key = (unit_name, api)
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "unit": unit_name,
                    "api": api,
                    "kind": str(unit.get("kind") or ""),
                    "rel": rel,
                    "line": _int(api_lines.get(api)),
                    "summary": str(summaries.get(api) or ""),
                }
            )
    return rows


def _init_merged_entry(target: dict, source: dict) -> None:
    # Keep package's real size even for unit-split chapters.
    target.update(
        {
            "lines": source.get("lines", 0),
            "files": source.get("files", 0),
            "selected_lines": 0,
            "path": source.get("path", ""),
            "file_lines": dict(source.get("file_lines") or {}),
            "summary": source.get("summary", ""),
            "depends_on": source.get("depends_on") or {},
            "failures": [],
            "invariants": [],
            "rationales": [],
            "paths": [],
            "key_classes": [],
            "chapter_units": [],
            "unit_surface": [],
            "api_surface": [],
            "selected_files": [],
        }
    )


def _merged_entry(
    target: dict,
    source: dict,
    classes: list[dict] | None,
    *,
    include_unscoped: bool = True,
) -> None:
    """Fold one resolved package or unit selection into the chapter's package entry."""
    selected = None if classes is None else _selected_files(classes)
    paths = _relevant_paths(source.get("paths"), selected)
    selected_classes = list(source.get("classes") or []) if classes is None else list(classes)
    if not target:
        _init_merged_entry(target, source)
    _extend_unique(
        target, "failures", _fact_rows(source.get("failures"), selected, include_unscoped)
    )
    _extend_unique(
        target, "invariants", _fact_rows(source.get("invariants"), selected, include_unscoped)
    )
    target.setdefault("rationales", [])
    _extend_unique(
        target, "rationales", _fact_rows(source.get("rationales"), selected, include_unscoped)
    )
    _extend_unique(target, "paths", paths)
    _extend_unique(target, "unit_surface", _unit_surface_rows(selected_classes))
    _extend_unique(target, "api_surface", _api_surface_rows(selected_classes))
    for unit in selected_classes or []:
        rel = _norm_path(unit.get("rel") or unit.get("file")) if isinstance(unit, dict) else ""
        if rel and rel not in target["selected_files"]:
            target["selected_files"].append(rel)
    if source.get("interface_impls"):
        target.setdefault("interface_impls", [])
        for row in source.get("interface_impls") or []:
            if row not in target["interface_impls"]:
                target["interface_impls"].append(row)
    if classes is None:
        target["key_classes"].extend(_class_rows(selected_classes, paths))
        target["lines"] = source.get("lines", target["lines"])
        target["files"] = source.get("files", target["files"])
    else:
        target["key_classes"].extend(_class_rows(classes, paths))
        target["selected_lines"] = int(target.get("selected_lines") or 0) + sum(
            int(c.get("lines") or 0) for c in classes
        )
        target["lines"] = source.get("lines", target["lines"])
        target["files"] = source.get("files", target["files"])


def _class_rows(classes: list[dict], paths: list[dict] | None = None) -> list[dict]:
    ranked = source_model.ranked_units({"classes": classes, "paths": paths or []})
    return [
        {
            "name": c["name"],
            "kind": c.get("kind", ""),
            "public": bool(c.get("public", False)),
            "line": _int(c.get("line")),
            "lines": c.get("lines", 0),
            "summary": c.get("summary", ""),
            "public_methods": c.get("public_methods", 0),
            "rel": c.get("rel", ""),
            "api": c.get("api", []),
            "api_lines": c.get("api_lines", {}),
            **(
                {"api_summaries": dict(c.get("api_summaries") or {})}
                if c.get("api_summaries")
                else {}
            ),
            **(
                {"method_lines": dict(c.get("method_lines") or {})} if c.get("method_lines") else {}
            ),
            **(
                {"fields": [dict(row) for row in (c.get("fields") or []) if isinstance(row, dict)]}
                if c.get("fields")
                else {}
            ),
        }
        for c in ranked
    ]


OVERVIEW_UNITS_MAX = 12
OVERVIEW_PATHS_MAX = 12
OVERVIEW_EXAMPLES_MAX = 5


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _overview_unit(unit: dict, package: str) -> dict:
    """One ranked substantive unit as the global overview carries it."""
    return {
        "package": package,
        "name": str(unit.get("name") or ""),
        "kind": str(unit.get("kind") or ""),
        "public": bool(unit.get("public", False)),
        "line": _int(unit.get("line")),
        "lines": _int(unit.get("lines")),
        "summary": str(unit.get("summary") or ""),
        "public_methods": _int(unit.get("public_methods")),
        "rel": _norm_path(unit.get("rel")),
        "file": _norm_path(unit.get("file")),
        "api": [str(item) for item in (unit.get("api") or [])],
        "api_lines": dict(unit.get("api_lines") or {}),
        **(
            {"fields": [dict(row) for row in (unit.get("fields") or []) if isinstance(row, dict)]}
            if unit.get("fields")
            else {}
        ),
        **(
            {"method_lines": dict(unit.get("method_lines") or {})}
            if unit.get("method_lines")
            else {}
        ),
        "importance": round(float(unit.get("importance") or 0.0), 4),
    }


def _theme_counts(rows: list[dict], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        label = str(row.get(key) or row.get("type") or "unknown").strip() or "unknown"
        counts[label] = counts.get(label, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))


def _selected_path_files(info: dict) -> set[str] | None:
    """Paths and basenames a unit selection covers; None when the package is whole."""
    selected = info.get("selected_files")
    if not isinstance(selected, list):
        return None
    return {str(name) for name in selected} | {os.path.basename(str(name)) for name in selected}


def chapter_path_total(packages: object) -> int:
    """The path total a chapter entry records, matching the consistency gate's count.

    A combined chapter file splits its packages over several chapter numbers, but the
    outline entry's path rows still cover the whole file. Both the rendered prose total
    and the gate must count the same non-broken rows within each package's selection.
    """
    if not isinstance(packages, dict):
        return 0
    total = 0
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        files = _selected_path_files(info)
        for row in info.get("paths") or []:
            if not isinstance(row, dict) or str(row.get("broken_at") or "").strip():
                continue
            if files is not None:
                entry_rel = str(row.get("entry_rel") or "")
                if entry_rel not in files and os.path.basename(entry_rel) not in files:
                    continue
            total += 1
    return total


def _overview_paths(entries: dict[str, dict]) -> tuple[list[dict], int]:
    """Representative production call paths from every non-test package."""
    by_entry: dict[tuple, list[dict]] = {}
    total = 0
    for package, info in entries.items():
        for row in _production_paths(info.get("paths")):
            if str(row.get("broken_at") or "").strip():
                continue
            entry = str(row.get("entry") or "").strip()
            sink = str(row.get("sink") or "").strip()
            if not entry or not sink:
                continue
            item = {
                "package": package,
                "entry": entry,
                "entry_rel": _norm_path(row.get("entry_rel")),
                "entry_line": _int(row.get("entry_line")),
                "sink": sink,
                "sink_rel": _norm_path(row.get("sink_rel")),
                "sink_line": _int(row.get("sink_line")),
                "hops": max(0, _int(row.get("hops"))),
            }
            total += 1
            key = (package, entry, item["entry_rel"], item["entry_line"])
            by_entry.setdefault(key, []).append(item)
    chosen: list[dict] = []
    for group in by_entry.values():
        group.sort(
            key=lambda r: (
                r["hops"] or 999,
                r["sink"],
                r["sink_rel"],
                r["sink_line"],
            )
        )
        chosen.append(group[0])
    chosen.sort(
        key=lambda r: (
            r["hops"] or 999,
            r["entry"],
            r["sink"],
            r["entry_rel"],
            r["entry_line"],
            r["sink_rel"],
            r["sink_line"],
            r["package"],
        )
    )
    return chosen[:OVERVIEW_PATHS_MAX], total


def overview_of(packages: dict) -> dict:
    """Whole-book overview: non-test packages, ranked units, paths and fact counts."""
    source = {str(name): info for name, info in (packages or {}).items() if isinstance(info, dict)}
    model = source_model.SourceModel(source)
    profiles = source_model.dependency_profiles(source)
    entries: dict[str, dict] = {}
    ranked_units: list[dict] = []
    failures: list[dict] = []
    invariants: list[dict] = []
    for package in sorted(model.packages):
        raw = source.get(package) or {}
        if source_model.is_test_package(package, str(raw.get("path") or "")):
            continue
        node = model.package_node(package)
        units = [
            unit
            for unit in model.package_units.get(package, [])
            if source_model.is_substantive_unit(unit)
        ]
        units.sort(
            key=lambda unit: (
                -float(unit.get("importance") or 0.0),
                -_int(unit.get("lines")),
                str(unit.get("name") or ""),
            )
        )
        normalized = [_overview_unit(unit, package) for unit in units]
        raw_deps = raw.get("depends_on")
        deps: dict = dict(raw_deps) if isinstance(raw_deps, dict) else {}
        depends_on = {
            str(name): _int(count)
            for name, count in sorted(deps.items(), key=lambda item: str(item[0]))
        }
        package_failures = [
            {**row, "package": package}
            for row in _fact_rows(raw.get("failures"), None, True)
            if isinstance(row, dict)
        ]
        package_invariants = [
            {**row, "package": package}
            for row in _fact_rows(raw.get("invariants"), None, True)
            if isinstance(row, dict)
        ]
        profile = profiles.get(package) or {}
        internal = {
            str(row["target"]): _int(row.get("weight"))
            for row in profile.get("internal_dependencies") or []
        }
        external = {
            str(row["target"]): _int(row.get("weight"))
            for row in profile.get("external_dependencies") or []
        }
        entries[package] = {
            "lines": _int(raw.get("lines")),
            "files": _int(raw.get("files")),
            "path": str(raw.get("path") or ""),
            "file_lines": {
                str(key): _int(value) for key, value in (raw.get("file_lines") or {}).items()
            },
            "summary": str(raw.get("summary") or ""),
            "depends_on": depends_on,
            "internal_depends_on": internal,
            "external_depends_on": external,
            "paths": _relevant_paths(raw.get("paths"), None),
            "key_classes": normalized[:8],
            "role": str(profile.get("role") or node.get("role") or "module"),
            "role_label": str(
                profile.get("role_label") or source_model.role_label(node.get("role"))
            ),
            "importance": round(float(node.get("importance") or 0.0), 4),
            "fan_in": _int(profile.get("fan_in", node.get("fan_in"))),
            "reverse_dependencies": list(profile.get("reverse_dependencies") or []),
            "failure_count": len(package_failures),
            "invariant_count": len(package_invariants),
        }
        ranked_units.extend(normalized)
        failures.extend(package_failures)
        invariants.extend(package_invariants)
    ranked_units.sort(
        key=lambda row: (
            -float(row.get("importance") or 0.0),
            -_int(row.get("lines")),
            row["name"],
            row["package"],
        )
    )
    paths, path_total = _overview_paths(entries)
    failures.sort(
        key=lambda row: (
            row["package"],
            _norm_path(row.get("rel")),
            _int(row.get("line")),
            str(row.get("reason") or ""),
            str(row.get("type") or ""),
        )
    )
    invariants.sort(
        key=lambda row: (
            row["package"],
            _norm_path(row.get("rel")),
            _int(row.get("line")),
            str(row.get("text") or ""),
            str(row.get("kind") or ""),
        )
    )
    return {
        "package_count": len(entries),
        "total_lines": sum(info["lines"] for info in entries.values()),
        "total_files": sum(info["files"] for info in entries.values()),
        "packages": entries,
        "unit_count": len(ranked_units),
        "units": ranked_units[:OVERVIEW_UNITS_MAX],
        "paths": paths,
        "path_count": path_total,
        "failure_count": len(failures),
        "invariant_count": len(invariants),
        "failure_modes": _theme_counts(failures, "mode"),
        "failure_types": _theme_counts(failures, "type"),
        "invariant_kinds": _theme_counts(invariants, "kind"),
        "failure_examples": failures[:OVERVIEW_EXAMPLES_MAX],
        "invariant_examples": invariants[:OVERVIEW_EXAMPLES_MAX],
    }


def _chapter_owners(
    mapping: dict, numbering: dict, packages: dict
) -> dict[tuple[str, str], list[int]]:
    """(package, unit) -> every chapter number that owns a unit of it.

    A single package split across unit chapters is owned by all of them: the first owner
    alone made cross-index tables and unit signposts claim the package lives in chapter 1.
    """
    owners: dict[tuple[str, str], list[int]] = {}

    def add(package: str, name: str, number: int) -> None:
        bucket = owners.setdefault((package, name), [])
        if number not in bucket:
            bucket.append(number)

    for chapter, selectors in mapping.items():
        numbers = numbering.get(chapter) or []
        if not numbers:
            continue
        number = _int(numbers[0])
        for selector in selectors:
            package, unit = _selector(selector)
            if unit:
                add(package, unit, number)
                continue
            raw_entry = packages.get(package)
            entry: dict = raw_entry if isinstance(raw_entry, dict) else {}
            for row in entry.get("classes") or []:
                if isinstance(row, dict) and row.get("name"):
                    add(package, str(row["name"]), number)
    for bucket in owners.values():
        bucket.sort()
    return owners


def _annotate_overview(overview: dict, owners: dict[tuple[str, str], list[int]]) -> None:
    """Attach every owning chapter to overview units/paths so mentions signpost."""
    for unit in overview.get("units") or []:
        chapters = owners.get((str(unit.get("package") or ""), str(unit.get("name") or "")))
        if chapters:
            unit["chapters"] = list(chapters)
            unit["chapter"] = chapters[0]
    for row in overview.get("paths") or []:
        package = str(row.get("package") or "")
        for side in ("entry", "sink"):
            name = str(row.get(side) or "").split(".", 1)[0]
            chapters = owners.get((package, name))
            if chapters:
                row[f"{side}_chapters"] = list(chapters)
                row[f"{side}_chapter"] = chapters[0]


def _resolve_chapter(wanted: list[str], packages: dict) -> tuple[dict, list[str]]:
    resolved: dict = {}
    missing: list[str] = []
    seen_full: set[str] = set()
    for selector in wanted:
        package, unit = _selector(selector)
        entry = packages.get(package)
        if entry is None:
            missing.append(selector)
            continue
        classes = entry.get("classes") or []
        if unit:
            chosen = [c for c in classes if c.get("name") == unit]
            if not chosen:
                missing.append(selector)
                continue
            if package in seen_full:
                continue
            slot = resolved.setdefault(package, {})
            first_unit = classes[0].get("name") if classes else None
            _merged_entry(slot, entry, chosen, include_unscoped=unit == first_unit)
            continue
        seen_full.add(package)
        resolved[package] = {}
        _merged_entry(resolved[package], entry, None)
    for slot in resolved.values():
        ranked = source_model.ranked_units(
            {"classes": slot.get("key_classes") or [], "paths": slot.get("paths") or []}
        )
        for row in ranked:
            row.pop("importance", None)
            row.pop("call_degree", None)
            row.pop("test", None)
        slot["chapter_units"] = [dict(row) for row in ranked]
        slot["key_classes"] = [dict(row) for row in ranked[:8]]
    return resolved, missing


def _attach_profiles(chapters: list[dict], packages: dict) -> None:
    profiles = source_model.dependency_profiles(packages)
    for chapter in chapters:
        for package, entry in (chapter.get("packages") or {}).items():
            profile = profiles.get(str(package))
            if not profile:
                continue
            entry["role"] = profile["role"]
            entry["role_label"] = profile["role_label"]
            entry["fan_in"] = profile["fan_in"]
            entry["reverse_dependencies"] = profile["reverse_dependencies"]
            entry["internal_depends_on"] = {
                row["target"]: row["weight"] for row in profile["internal_dependencies"]
            }
            entry["external_depends_on"] = {
                row["target"]: row["weight"] for row in profile["external_dependencies"]
            }


def build_outline() -> dict:
    try:
        inventory = json.loads(_fsutil.read_text(inventory_path()))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"error: invalid inventory {inventory_path()}: {exc}") from exc
    packages = inventory["packages"]
    words = inventory.get("invariant_words") or []
    mapping = dict(_config.chapter_packages())
    names = _config.chapter_names(include_cover=False)
    if names and packages and not any(mapping.get(name) for name in names):
        production = [
            name
            for name in sorted(packages)
            if not source_model.is_test_package(
                name, str((packages.get(name) or {}).get("path") or "")
            )
        ]
        mapping[names[0]] = production or sorted(packages)
    chapters = []
    for name in names:
        wanted = mapping.get(name, [])
        resolved, missing = _resolve_chapter(wanted, packages)
        chapters.append(
            {
                "file": name,
                "packages": resolved,
                "missing_packages": missing,
                "source_lines": sum(p["lines"] for p in resolved.values()),
                # the word list the invariant scan matched, so a block can say what it
                # selected by instead of calling its rows every rule in the source
                "invariant_words": words,
            }
        )
    _attach_profiles(chapters, packages)
    conflicts = ownership_conflicts(mapping)
    overview = overview_of(packages)
    _annotate_overview(overview, _chapter_owners(mapping, _config.chapter_numbering(), packages))
    overview["first_chapter"] = names[0] if names else (chapters[0]["file"] if chapters else "")
    return {
        "ownership_conflicts": conflicts,
        "source_root": inventory["root"],
        "source_totals": inventory["totals"],
        "overview": overview,
        "chapters": chapters,
    }


from ingest.outline_targets import (  # noqa: E402,F401
    _core_anchor,
    _core_is_test_rel,
    _core_method_excerpt,
    _core_norm_rel,
    _core_unit_owner_for,
    core_mechanism_targets,
    core_mechanism_terms,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true", help="print instead of writing")
    args = parser.parse_args(argv)

    if not os.path.isfile(inventory_path()):
        print(f"error: run digest.py first ({inventory_path()} missing)", file=sys.stderr)
        return 2

    outline = build_outline()
    if args.json:
        print(json.dumps(outline, ensure_ascii=False, indent=2))
        return 0

    _fsutil.ensure_dir(outline_path())
    _fsutil.write_text(outline_path(), json.dumps(outline, ensure_ascii=False, indent=2) + "\n")
    print(f"outline -> {os.path.relpath(outline_path(), _config.TOOLCHAIN_ROOT)}")
    if outline["ownership_conflicts"]:
        print("warning: packages claimed by several chapters:")
        for package, chapters in sorted(outline["ownership_conflicts"].items()):
            print(f"  {package}: {', '.join(chapters)}")
    for ch in outline["chapters"]:
        mark = (
            " [missing: " + ", ".join(ch["missing_packages"]) + "]"
            if ch["missing_packages"]
            else ""
        )
        print(
            f"  {ch['file']:<34} {len(ch['packages']):>2} pkgs  "
            f"{ch['source_lines']:>7,} lines{mark}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
