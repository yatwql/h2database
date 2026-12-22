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
from collections.abc import Callable, Mapping

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import mechanism_dossier, source_model
from lib import _config, _errors, _excerpt, _fsutil, write_checks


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
                }
            )
    return rows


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
        target.update(
            {
                # A chapter entry always states the package's real size. A unit-split
                # chapter narrows which units it covers; it must not turn the sum of
                # their declaration spans into a different package line count.
                "lines": source.get("lines", 0),
                "files": source.get("files", 0),
                "selected_lines": 0,
                "path": source.get("path", ""),
                "file_lines": dict(source.get("file_lines") or {}),
                "summary": source.get("summary", ""),
                "depends_on": source.get("depends_on") or {},
                "failures": [],
                "invariants": [],
                "paths": [],
                "key_classes": [],
                "unit_surface": [],
                "api_surface": [],
                "selected_files": [],
            }
        )
    _extend_unique(
        target, "failures", _fact_rows(source.get("failures"), selected, include_unscoped)
    )
    _extend_unique(
        target, "invariants", _fact_rows(source.get("invariants"), selected, include_unscoped)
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
            "lines": c["lines"],
            "summary": c["summary"],
            "public_methods": c["public_methods"],
            "rel": c.get("rel", ""),
            "api": c.get("api", []),
            "api_lines": c.get("api_lines", {}),
        }
        for c in ranked[:8]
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
        "importance": round(float(unit.get("importance") or 0.0), 4),
    }


def _theme_counts(rows: list[dict], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        label = str(row.get(key) or row.get("type") or "unknown").strip() or "unknown"
        counts[label] = counts.get(label, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))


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
        slot["key_classes"] = source_model.ranked_units(
            {"classes": slot.get("key_classes") or [], "paths": slot.get("paths") or []}
        )[:8]
        for row in slot["key_classes"]:
            row.pop("importance", None)
            row.pop("call_degree", None)
            row.pop("test", None)
    return resolved, missing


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


def _core_norm_rel(value: object) -> str:
    return str(value or "").replace("\\", "/")


def _core_is_test_rel(rel: object) -> bool:
    path = _core_norm_rel(rel)
    if not path:
        return False
    return source_model.is_test_unit({"file": os.path.basename(path), "rel": path})


def _core_anchor(rel: object, line: object) -> str:
    path = _core_norm_rel(rel)
    try:
        lineno = int(str(line)) if str(line or "").strip() else 0
    except (TypeError, ValueError):
        lineno = 0
    if not path:
        return ""
    return f"{path}:{lineno}" if lineno > 0 else path


def _core_method_excerpt(_call: str, anchor: str) -> str:
    rel, sep, line = str(anchor or "").rpartition(":")
    if not sep or not rel or not line.isdigit():
        return ""
    try:
        return _excerpt.complete_text(rel, int(line)) or ""
    except (OSError, ValueError):
        return ""


def _core_unit_owner_for(pkg_info: Mapping, symbol: str, rel: str, line: int) -> str:
    units = source_model.substantive_units(dict(pkg_info), units_key="key_classes") or list(
        pkg_info.get("key_classes") or []
    )
    names = {str(unit.get("name") or "") for unit in units if isinstance(unit, Mapping)}
    if "." in symbol:
        head = symbol.split(".", 1)[0]
        if head in names:
            return head
    resolved = source_model.resolve_path_unit(symbol, rel, units, names, line)
    if resolved and str(resolved) in names:
        return str(resolved)
    head = symbol.split(".", 1)[0] if "." in symbol else ""
    return head if head in names else ""


def core_mechanism_targets(
    pkgs_sorted: list,
    *,
    limit: int = 10,
    excerpt_fn: Callable[[str, str], str] | None = None,
) -> list[dict]:
    """Core mechanism methods a chapter must explain step by step.

    Derived from the chapter's selected units, their public methods and the resolved
    call-path endpoints/steps: allocation, release, read/write, split/rebalance/spill,
    commit/rollback and other verbs in the shared vocabulary. Each core type keeps at
    least one entry before the remaining slots are filled by rank.
    """
    candidates: dict[tuple[str, str, str], dict] = {}
    path_rows_by_owner: dict[tuple[str, str, str], list[dict]] = {}
    seen_path_rows: dict[tuple[str, str, str], set[tuple]] = {}
    owner_entries: dict[tuple[str, str], list[str]] = {}
    for pkg, info in pkgs_sorted:
        if not isinstance(info, Mapping):
            continue
        units = source_model.substantive_units(dict(info), units_key="key_classes")
        unit_names = {str(unit.get("name") or "") for unit in units}
        for raw in info.get("paths") or []:
            if not isinstance(raw, Mapping) or _core_is_test_rel(raw.get("entry_rel")):
                continue
            if str(raw.get("broken_at") or "").strip():
                continue
            for field in ("entry", "sink"):
                symbol = str(raw.get(field) or "").strip()
                if not symbol:
                    continue
                short = symbol.rsplit(".", 1)[-1]
                rel = _core_norm_rel(raw.get(f"{field}_rel"))
                try:
                    lineno = int(raw.get(f"{field}_line") or 0)
                except (TypeError, ValueError):
                    lineno = 0
                owner = _core_unit_owner_for(info, symbol, rel, lineno)
                if not owner or owner not in unit_names:
                    continue
                owner_key = (str(pkg), owner)
                if field == "entry":
                    entries = owner_entries.setdefault(owner_key, [])
                    if short and short not in entries:
                        entries.append(short)
                path_key = (str(pkg), owner, short)
                signature = (
                    raw.get("entry"),
                    raw.get("entry_line"),
                    raw.get("sink"),
                    raw.get("sink_line"),
                )
                if signature not in seen_path_rows.setdefault(path_key, set()):
                    seen_path_rows[path_key].add(signature)
                    path_rows_by_owner.setdefault(path_key, []).append(dict(raw))
                if not mechanism_dossier.is_core_mechanism(short):
                    continue
                anchor = _core_anchor(rel, lineno)
                full = symbol if "." in symbol else (f"{owner}.{short}" if owner else short)
                key = (str(pkg), owner, short)
                row = candidates.get(key)
                if row is None:
                    unit = next(
                        (u for u in units if str(u.get("name") or "") == owner),
                        {},
                    )
                    row = {
                        "package": str(pkg),
                        "owner": owner,
                        "method": short,
                        "symbol": full,
                        "anchor": anchor,
                        "paths": 0,
                        "sinks": [],
                        "importance": float(unit.get("importance") or 0.0),
                        "lines": int(unit.get("lines") or 0),
                        "public": bool(
                            short in (unit.get("api") or [])
                            or short in (unit.get("api_lines") or {})
                        ),
                    }
                    candidates[key] = row
                if raw.get("entry") and str(raw.get("entry")).rsplit(".", 1)[-1] == short:
                    row["anchor"] = row["anchor"] or anchor
                row["paths"] += 1
                sink = str(raw.get("sink") or "")
                if sink and sink not in row["sinks"]:
                    row["sinks"].append(sink)
        for unit in units:
            owner = str(unit.get("name") or "")
            if not owner:
                continue
            raw_api_lines = unit.get("api_lines")
            api_lines_map: dict = dict(raw_api_lines) if isinstance(raw_api_lines, dict) else {}
            all_apis = [str(item) for item in (unit.get("api") or [])]
            all_apis.extend(str(item) for item in api_lines_map)
            for api in all_apis:
                if not mechanism_dossier.is_core_mechanism(api):
                    continue
                rel = _core_norm_rel(unit.get("rel") or unit.get("file"))
                found_line = api_lines_map[api] if api in api_lines_map else None
                try:
                    decl_line = unit["line"] if "line" in unit else 0
                    lineno = int(found_line or decl_line or 0)
                except (TypeError, ValueError):
                    lineno = 0
                key = (str(pkg), owner, api)
                if key in candidates:
                    candidates[key]["public"] = True
                    candidates[key]["anchor"] = candidates[key]["anchor"] or _core_anchor(
                        rel, lineno
                    )
                    continue
                candidates[key] = {
                    "package": str(pkg),
                    "owner": owner,
                    "method": api,
                    "symbol": f"{owner}.{api}",
                    "anchor": _core_anchor(rel, lineno),
                    "paths": 0,
                    "sinks": [],
                    "importance": float(unit.get("importance") or 0.0),
                    "lines": int(unit.get("lines") or 0),
                    "public": True,
                }
            # Every core type keeps at least one target even when no verb-named method exists.
            if not any(
                pkg_key == str(pkg) and owner_key == owner
                for pkg_key, owner_key, _method in candidates
            ):
                fallback = next(iter(owner_entries.get((str(pkg), owner)) or []), "")
                if not fallback:
                    apis = all_apis
                    fallback = (
                        apis[0]
                        if apis
                        else (owner if str(unit.get("kind") or "") == "function" else "")
                    )
                if fallback:
                    rel = _core_norm_rel(unit.get("rel") or unit.get("file"))
                    found_line = api_lines_map.get(fallback)
                    try:
                        decl_line = unit["line"] if "line" in unit else 0
                        lineno = int(found_line or decl_line or 0)
                    except (TypeError, ValueError):
                        lineno = 0
                    symbol = fallback if fallback == owner else f"{owner}.{fallback}"
                    candidates[(str(pkg), owner, fallback)] = {
                        "package": str(pkg),
                        "owner": owner,
                        "method": fallback,
                        "symbol": symbol,
                        "anchor": _core_anchor(rel, lineno),
                        "paths": 0,
                        "sinks": [],
                        "importance": float(unit.get("importance") or 0.0),
                        "lines": int(unit.get("lines") or 0),
                        "public": fallback in all_apis,
                        "fallback": True,
                    }
    demand = write_checks.core_method_demand(
        {str(pkg): info for pkg, info in pkgs_sorted if isinstance(info, dict)}
    )
    for pkg, info in pkgs_sorted:
        if not isinstance(info, Mapping):
            continue
        units = source_model.substantive_units(dict(info), units_key="key_classes") or list(
            info.get("key_classes") or []
        )
        for method in demand:
            if any(row["method"] == method for row in candidates.values()):
                continue
            unit = next(
                (
                    item
                    for item in units
                    if item.get("name") == method
                    or method in (item.get("api") or [])
                    or method in (item.get("api_lines") or {})
                ),
                None,
            )
            entry_line = 0
            entry_rel = ""
            if unit is None:
                for raw in info.get("paths") or []:
                    if not isinstance(raw, Mapping):
                        continue
                    for field in ("entry", "sink"):
                        if str(raw.get(field) or "").rsplit(".", 1)[-1] != method:
                            continue
                        symbol = str(raw.get(field) or "")
                        rel = _core_norm_rel(raw.get(f"{field}_rel"))
                        line = _int(raw.get(f"{field}_line"))
                        owner = _core_unit_owner_for(info, symbol, rel, line)
                        unit = next(
                            (item for item in units if str(item.get("name") or "") == owner),
                            None,
                        )
                        if unit is not None:
                            entry_rel, entry_line = rel, line
                            break
                    if unit is not None:
                        break
            if unit is None:
                continue
            owner = str(unit.get("name") or "")
            rel = entry_rel or _core_norm_rel(unit.get("rel") or unit.get("file"))
            raw_lines = unit.get("api_lines")
            api_map: dict = dict(raw_lines) if isinstance(raw_lines, dict) else {}
            lineno = entry_line or _int(api_map.get(method)) or _int(unit.get("line"))
            symbol = method if method == owner else f"{owner}.{method}"
            candidates.setdefault(
                (str(pkg), owner, method),
                {
                    "package": str(pkg),
                    "owner": owner,
                    "method": method,
                    "symbol": symbol,
                    "anchor": _core_anchor(rel, lineno),
                    "paths": 0,
                    "sinks": [],
                    "importance": float(unit.get("importance") or 0.0),
                    "lines": _int(unit.get("lines")),
                    "public": method in (unit.get("api") or []) or method in api_map,
                },
            )
    rows = list(candidates.values())
    for row in rows:
        paths = path_rows_by_owner.get((row["package"], row["owner"], row["method"])) or []
        chain: list[dict] = []
        seen_steps: set[tuple[str, str]] = set()
        for raw in paths:
            raw_steps = raw.get("steps")
            if not isinstance(raw_steps, list):
                continue
            for step in raw_steps:
                if not isinstance(step, Mapping):
                    continue
                call = step.get("call")
                if not call:
                    continue
                anchor = str(step.get("anchor") or _core_anchor(step.get("rel"), step.get("line")))
                key = (str(call), anchor)
                if key in seen_steps:
                    continue
                seen_steps.add(key)
                chain.append({"call": str(call), "anchor": anchor})
            if len(chain) >= 6:
                break
        row["chain"] = chain[:6]
        row["rank"] = mechanism_dossier.core_mechanism_rank(
            row["method"], public=bool(row.get("public"))
        )
        lookup = excerpt_fn or _core_method_excerpt
        body = lookup(row["symbol"], row["anchor"]) or ""
        row["body_analysis"] = mechanism_dossier.analyze_body(body, row["anchor"], limit=10)
    rows.sort(
        key=lambda row: (
            -int(row.get("rank") or 0),
            -float(row.get("importance") or 0.0),
            -int(row.get("paths") or 0),
            -int(row.get("lines") or 0),
            str(row.get("owner") or ""),
            str(row.get("method") or ""),
        )
    )
    cap = max(1, int(limit))
    selected: list[dict] = []
    seen_owners: set[tuple[str, str]] = set()

    def add(row: dict) -> bool:
        if row in selected:
            return False
        selected.append(row)
        seen_owners.add((row["package"], row["owner"]))
        return len(selected) >= cap

    for method in demand:
        row = next((item for item in rows if item.get("method") == method), None)
        if row is not None and add(row):
            return selected
    for row in rows:
        owner_key = (row["package"], row["owner"])
        if owner_key in seen_owners:
            continue
        if add(row):
            return selected
    for row in rows:
        if add(row):
            break
    return selected


def core_mechanism_terms(core_mechanisms: list[dict]) -> tuple[list[str], list[str]]:
    """Symbol and anchor whitelist terms for the chapter's core mechanism targets."""
    symbols: list[str] = []
    anchors: list[str] = []
    for row in core_mechanisms:
        if not isinstance(row, Mapping):
            continue
        chain = [s for s in (row.get("chain") or []) if isinstance(s, Mapping)]
        for value in [row.get("symbol"), *(s.get("call") for s in chain)]:
            text = str(value or "")
            if text and text not in symbols:
                symbols.append(text)
        for value in [row.get("anchor"), *(s.get("anchor") for s in chain)]:
            text = str(value or "")
            if text and text not in anchors:
                anchors.append(text)
    return symbols, anchors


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
