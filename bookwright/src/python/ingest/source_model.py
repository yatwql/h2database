#!/usr/bin/env python3
"""Language-agnostic source model built from a source inventory.

The language adapters emit a flat inventory: packages, unit rows, call paths,
dependency counts and fact lists. This module turns that structure into a ranked
model — package nodes, unit nodes, resolved call edges, dependency edges, failure and
invariant counts, and test-unit classification — and scores every node with generic
structural signals: substantive size, public API surface, call degree, dependency
fan-in and whether a documentation summary exists. No rule here names a book, a
repository or a language, so one model ranks any tree the adapters understand.
"""

from __future__ import annotations

import datetime
import math
import os
from collections.abc import Mapping

from ingest.source_activity import _activity_date, activity_score
from lib import _deps, _mdutil, _sourceclass

_normalized_path = _deps.normalized_path
_name_matches = _deps.name_matches
resolve_dependency = _deps.resolve_dependency

TEST_FILE_RE = _sourceclass.TEST_FILE_RE
TYPE_KINDS = frozenset(
    {
        "type",
        "class",
        "struct",
        "interface",
        "trait",
        "enum",
        "item",
        "record",
        "object",
        "typedef",
        "union",
        "typealias",
        "header",
    }
)
FUNCTION_KINDS = frozenset({"function", "func", "method", "fn", "constructor", "proto"})
DATA_KINDS = frozenset({"const", "constant", "var", "variable", "val", "static", "field"})
KIND_WEIGHTS = {"type": 2.0, "function": 1.2, "unknown": 1.0, "const": 0.0}
ROLE_LABELS = {"entry": "入口层", "core": "核心层", "foundation": "基础层", "module": "模块层"}
ROLE_PHRASES = {
    "entry": "入口编排",
    "core": "核心实现",
    "foundation": "基础支撑",
    "module": "组件实现",
}


def is_test_dependency(name: str) -> bool:
    """A bare auxiliary/test import (e.g. Go `testing`) excluded from external counts."""
    text = str(name or "").strip()
    if not text or "/" in text or "." in text:
        return False
    return is_test_package(text, "")


def is_test_package(name: str, path: str = "") -> bool:
    """Whether a package name or declared path is test/example/scaffold auxiliary code.

    Every package and path segment is checked, so `tests.benchmarks`, `docs_src.*`,
    a child of `jpms_test`, or a package under `src/test` or `test-shrinker` is
    auxiliary rather than production even when the last segment is not `test`.
    """
    return _sourceclass.is_nonproduction_package(name, path)


def is_test_unit(unit: dict) -> bool:
    """Whether a unit lives in a test or other auxiliary path, whatever its kind."""
    raw = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    base = str(unit.get("file") or unit.get("rel") or "")
    return bool(_sourceclass.is_test_filename(base) or _sourceclass.is_nonproduction_path(raw))


def unit_kind(unit: dict) -> str:
    """Normalise adapter spellings into type, function, const or unknown."""
    raw = str(unit.get("kind") or "").strip().lower()
    if raw in DATA_KINDS:
        return "const"
    if raw in FUNCTION_KINDS:
        return "function"
    if raw in TYPE_KINDS:
        return "type"
    if not raw:
        return "type"  # legacy class rows carry no kind
    return "unknown"


def is_substantive_unit(unit: dict) -> bool:
    """A production type/function unit: what a chapter title or walkthrough names."""
    return not is_test_unit(unit) and unit_kind(unit) != "const"


def public_api_count(unit: Mapping[str, object]) -> int:
    """Number of public entry points a unit exposes.

    Delegates to the single claim-check definition so the API tables, chapter prose
    and consistency gate share one count (including exported methods of an unexported
    type).
    """
    from lib.book_claims import public_api_count as _shared

    return _shared(dict(unit))


def package_public_entries(info: dict) -> int:
    """Public API entry count for one package/chapter selection, one source of truth.

    Prefers the outline's deduplicated `api_surface` rows when present (the same rows the
    API tables print); otherwise sums `public_api_count` over production units so an
    unexported type's exported-looking methods are not promoted to public entries.
    """
    surface = info.get("api_surface") if isinstance(info, dict) else None
    if isinstance(surface, list) and surface:
        keys = {
            (str(row.get("unit") or ""), str(row.get("api") or ""))
            for row in surface
            if isinstance(row, dict) and row.get("api")
        }
        return len(keys)
    units = _units_of(info or {}, "unit_surface") or _units_of(info or {})
    return sum(public_api_count(unit) for unit in units if not is_test_unit(unit))


def chapter_scope(packages: Mapping[str, object] | None) -> dict:
    """What one chapter actually covers: selected units/lines vs the owning package totals.

    The single definition used by the lead, goals, overview, map intro and summary so a
    unit-scoped chapter never quotes its package's line count as its own coverage.
    """
    if isinstance(packages, Mapping):
        raw_infos = list(packages.values())
    elif isinstance(packages, (list, tuple)):
        raw_infos = list(packages)
    else:
        raw_infos = []
    infos = [info for info in raw_infos if isinstance(info, Mapping)]
    package_lines = sum(int(info.get("lines") or 0) for info in infos)
    package_files = sum(int(info.get("files") or 0) for info in infos)
    selected_lines = sum(int(info.get("selected_lines") or 0) for info in infos)
    selected_files: set[str] = set()
    for info in infos:
        for rel in info.get("selected_files") or []:
            text = str(rel or "").replace("\\", "/")
            if text:
                selected_files.add(text)
    units = 0
    for info in infos:
        members = substantive_units(dict(info), units_key="key_classes")
        units += len(members)
    scoped = selected_lines > 0 or bool(selected_files)
    lines = selected_lines if selected_lines > 0 else package_lines
    files = len(selected_files) if scoped and selected_files else package_files
    selected_file_lines = 0
    for info in infos:
        detail = info.get("file_lines")
        if not isinstance(detail, Mapping):
            continue
        for name in info.get("selected_files") or []:
            selected_file_lines += int(detail.get(str(name)) or 0)
    return {
        "packages": len(infos),
        "units": units,
        "lines": lines,
        "files": files,
        "package_lines": package_lines,
        "package_files": package_files,
        "selected_file_lines": selected_file_lines,
        "scoped": scoped,
    }


def _documented(unit: dict) -> bool:
    return bool(str(unit.get("summary") or "").strip())


def unit_importance(
    unit: dict,
    *,
    call_degree: int = 0,
    fan_in: int = 0,
    activity: dict | None = None,
    latest: datetime.date | None = None,
) -> float:
    """Deterministic importance score from generic structural signals only."""
    kind = unit_kind(unit)
    lines = max(0, int(unit.get("lines") or 0))
    api = min(public_api_count(unit), 8)
    degree = min(max(0, int(call_degree)), 8)
    fan = min(max(0, int(fan_in)), 5)
    own = unit.get("activity") if isinstance(unit.get("activity"), dict) else activity
    return (
        KIND_WEIGHTS.get(kind, 1.0)
        + math.log2(lines + 1)
        + 2.0 * api
        + 1.2 * degree
        + 1.5 * fan
        + (1.0 if _documented(unit) else 0.0)
        + activity_score(own, latest=latest)
    )


def unit_matches_file(unit: dict, where: str) -> bool:
    """Whether a path coordinate or basename names the file a unit lives in."""
    if not where:
        return False
    candidates = {
        str(unit.get("rel") or "").replace("\\", "/"),
        str(unit.get("file") or "").replace("\\", "/"),
    }
    candidates.discard("")
    if where in candidates:
        return True
    base = os.path.basename(where)
    return bool(base) and base in {os.path.basename(path) for path in candidates}


def unit_has_method(unit: dict, method: str) -> bool:
    """Whether a method name appears in a unit's public API surface."""
    if not method:
        return False
    if method in (unit.get("api_lines") or {}):
        return True
    return any(str(name) == method for name in (unit.get("api") or []))


def resolve_path_unit(
    ref: object,
    rel: object,
    units: list[dict],
    names: set[str],
    line: object = None,
) -> str | None:
    """Map a call-path endpoint to the unit that owns it.

    Real rows name a method and the file it lives in; synthetic rows name
    `Class.Method`. A unit-name prefix wins first, then a file match combined with
    `api`/`api_lines` or the declaration span, then a file's unique unit.
    """
    text = str(ref or "").strip()
    if not text:
        return None
    head = text.split(".", 1)[0]
    if "." in text and head in names:
        return head
    method = text.rsplit(".", 1)[-1]
    where = str(rel or "").replace("\\", "/")
    candidates = (
        [unit for unit in units if unit_matches_file(unit, where)] if where else list(units)
    )
    if candidates:
        api_lines = [unit for unit in candidates if method in (unit.get("api_lines") or {})]
        if len(api_lines) == 1:
            return str(api_lines[0]["name"])
        exposed = [unit for unit in candidates if unit_has_method(unit, method)]
        if len(exposed) == 1:
            return str(exposed[0]["name"])
        if len(candidates) == 1:
            return str(candidates[0]["name"])
        try:
            lineno = int(line) if isinstance(line, (int, float, str)) else 0
        except (TypeError, ValueError):
            lineno = 0
        if lineno > 0:
            spans = [
                unit
                for unit in candidates
                if int(unit.get("line") or 0) > 0
                and int(unit.get("line") or 0)
                <= lineno
                < int(unit.get("line") or 0) + max(1, int(unit.get("lines") or 0))
            ]
            if len(spans) == 1:
                return str(spans[0]["name"])
    if where:
        return None
    return head if head in names else None


def _units_of(package_info: dict, units_key: str = "classes") -> list[dict]:
    rows = package_info.get(units_key)
    if rows is None and units_key == "classes":
        rows = package_info.get("key_classes")
    return [row for row in (rows or []) if isinstance(row, dict) and row.get("name")]


def path_unit_edges(package_info: dict, units: list[dict] | None = None) -> list[tuple[str, str]]:
    """Resolved (entry, sink) unit-name edges from a package's call paths."""
    rows = list(units) if units is not None else _units_of(package_info)
    rows = [row for row in rows if row.get("name")]
    names = {str(row["name"]) for row in rows}
    edges: list[tuple[str, str]] = []
    for path in package_info.get("paths") or []:
        entry = resolve_path_unit(
            path.get("entry"), path.get("entry_rel"), rows, names, path.get("entry_line")
        )
        sink = resolve_path_unit(
            path.get("sink"), path.get("sink_rel"), rows, names, path.get("sink_line")
        )
        if entry and sink:
            edges.append((entry, sink))
    return edges


def call_degrees(
    package_info: dict, units: list[dict], *, include_self: bool = False
) -> dict[str, int]:
    """Distinct call neighbours per unit name (in+out degree).

    The reader-facing degree excludes self calls: a self call is not a collaboration
    edge between two units, so counting it made prose claim one more call association
    than the type-collaboration diagram, which only draws edges between distinct
    units. Ranking may keep the raw degree (``include_self=True``) so importance does
    not shift with a prose-count definition change.
    """
    neighbours: dict[str, set[str]] = {}
    for entry, sink in path_unit_edges(package_info, units):
        if entry == sink and not include_self:
            continue
        neighbours.setdefault(entry, set()).add(sink)
        neighbours.setdefault(sink, set()).add(entry)
    return {name: len(found) for name, found in neighbours.items()}


def _ranked(
    units: list[dict],
    degrees: dict[str, int],
    fan_in: int,
    *,
    activity: dict | None = None,
    latest: datetime.date | None = None,
    rank_degrees: dict[str, int] | None = None,
) -> list[dict]:
    ranked: list[dict] = []
    for unit in units:
        if is_test_unit(unit):
            continue
        name = str(unit.get("name") or "")
        row = dict(unit)
        row["kind"] = unit_kind(unit)
        row["test"] = False
        row["call_degree"] = int(degrees.get(name, 0))
        row["activity"] = dict(unit.get("activity") or activity or {})
        row["importance"] = unit_importance(
            unit,
            call_degree=int((rank_degrees or degrees).get(name, 0)),
            fan_in=fan_in,
            activity=activity,
            latest=latest,
        )
        ranked.append(row)
    ranked.sort(
        key=lambda row: (
            -float(row["importance"]),
            -int(row.get("lines") or 0),
            str(row.get("name") or ""),
        )
    )
    return ranked


def ranked_units(
    package_info: dict,
    *,
    units_key: str = "classes",
    fan_in: int = 0,
    latest: datetime.date | None = None,
) -> list[dict]:
    """Non-test units of one package, most important first, with importance attached."""
    units = _units_of(package_info, units_key)
    activity = package_info.get("activity") if isinstance(package_info, dict) else None
    return _ranked(
        units,
        call_degrees(package_info, units),
        fan_in,
        activity=activity if isinstance(activity, dict) else None,
        latest=latest,
        rank_degrees=call_degrees(package_info, units, include_self=True),
    )


def substantive_units(
    package_info: dict, *, units_key: str = "classes", fan_in: int = 0
) -> list[dict]:
    """Ranked units that can lead prose: types/functions before data constants."""
    ranked = ranked_units(package_info, units_key=units_key, fan_in=fan_in)
    substantive = [row for row in ranked if is_substantive_unit(row)]
    return substantive or ranked


def _dependency_edges(packages: dict) -> tuple[list[dict], dict[str, int]]:
    edges: list[dict] = []
    importers: dict[str, set[str]] = {}
    for name, info in packages.items():
        info_dict = info if isinstance(info, dict) else {}
        if is_test_package(str(name), str(info_dict.get("path") or "")):
            continue
        for dep, count in (info_dict.get("depends_on") or {}).items():
            if is_test_dependency(str(dep)):
                continue
            target, resolved = resolve_dependency(str(dep), packages, exclude=str(name))
            if resolved:
                target_info = packages.get(target) or {}
                if is_test_package(target, str(target_info.get("path") or "")):
                    continue
                if target == str(name):
                    continue
            internal = resolved and target != str(name)
            edges.append(
                {
                    "source": str(name),
                    "target": target,
                    "weight": int(count or 0),
                    "internal": internal,
                }
            )
            if internal:
                importers.setdefault(target, set()).add(str(name))
    fan_in = {name: len(importers.get(name) or set()) for name in packages}
    return edges, fan_in


def dependency_profiles(packages: dict) -> dict[str, dict]:
    """Per-package dependency shape from one global package map.

    Every consumer that talks about direction, fan-in or package role reads this one
    projection, so chapter prose cannot claim a package is imported nowhere while the
    global graph shows an importing package, and standard-library imports are never
    counted as project coupling. Test/auxiliary packages stay out of the graph.
    """
    clean: dict[str, dict] = {
        str(name): (info if isinstance(info, dict) else {})
        for name, info in (packages or {}).items()
    }
    edges, fan_in = _dependency_edges(clean)
    reverse: dict[str, list[str]] = {name: [] for name in clean}
    outgoing: dict[str, list[dict]] = {name: [] for name in clean}
    for edge in edges:
        source = str(edge.get("source") or "")
        target = str(edge.get("target") or "")
        if source not in clean:
            continue
        outgoing.setdefault(source, []).append(edge)
        if edge.get("internal"):
            reverse.setdefault(target, [])
            if source not in reverse[target]:
                reverse[target].append(source)
    profiles: dict[str, dict] = {}
    for name, info in clean.items():
        if is_test_package(name, str(info.get("path") or "")):
            continue
        internal_rows: list[dict] = []
        external_rows: list[dict] = []
        for edge in outgoing.get(name, []):
            target = str(edge.get("target") or "")
            weight = int(edge.get("weight") or 0)
            if edge.get("internal"):
                target_role = package_role(
                    int(fan_in.get(target, 0)),
                    sum(1 for row in outgoing.get(target, []) if row.get("internal")),
                )
                internal_rows.append(
                    {
                        "target": target,
                        "weight": weight,
                        "role": target_role,
                        "role_label": role_label(target_role),
                    }
                )
            else:
                external_rows.append({"target": target, "weight": weight})
        internal_rows.sort(key=lambda row: (-row["weight"], row["target"]))
        external_rows.sort(key=lambda row: (-row["weight"], row["target"]))
        role = package_role(int(fan_in.get(name, 0)), len(internal_rows))
        profiles[name] = {
            "name": name,
            "fan_in": int(fan_in.get(name, 0)),
            "reverse_dependencies": sorted(reverse.get(name) or []),
            "internal_dependencies": internal_rows,
            "external_dependencies": external_rows,
            "role": role,
            "role_label": role_label(role),
        }
    return profiles


def dependency_split(
    name: str,
    info: dict,
    packages: dict | None = None,
) -> tuple[dict[str, int], dict[str, int]]:
    """One authoritative internal/external split for one package.

    When the caller carries the whole package map, re-resolve from it so every section
    sees the same edges the global graph uses. A chapter-local entry without the map
    falls back to the maps the outline already attached, then to treating every raw
    import as external (the conservative reading when no package list is available).
    """
    source = {str(key): value for key, value in (packages or {}).items() if isinstance(value, dict)}
    if source and name not in source and isinstance(info, dict):
        source = {**source, name: info}
    if source:
        profile = dependency_profiles(source).get(name)
        if profile:
            internal = {
                str(row["target"]): int(row.get("weight") or 0)
                for row in profile.get("internal_dependencies") or []
            }
            external = {
                str(row["target"]): int(row.get("weight") or 0)
                for row in profile.get("external_dependencies") or []
            }
            return internal, external
    raw_internal = info.get("internal_depends_on") if isinstance(info, dict) else None
    raw_external = info.get("external_depends_on") if isinstance(info, dict) else None
    if isinstance(raw_internal, dict) or isinstance(raw_external, dict):
        return (
            {str(k): int(v or 0) for k, v in (raw_internal or {}).items()},
            {str(k): int(v or 0) for k, v in (raw_external or {}).items()},
        )
    raw = info.get("depends_on") if isinstance(info, dict) else None
    deps = {str(k): int(v or 0) for k, v in (raw or {}).items()} if isinstance(raw, dict) else {}
    return {}, deps


def production_stats(packages: dict, test_totals: dict | None = None) -> dict:
    """The single set of book-level counts every consumer quotes.

    Production totals exclude test/auxiliary packages; test files and lines are carried
    separately from the inventory's `test_totals`, never folded into production counts.
    """
    clean = {
        str(name): info
        for name, info in (packages or {}).items()
        if isinstance(info, dict) and not is_test_package(str(name), str(info.get("path") or ""))
    }
    units = [unit for info in clean.values() for unit in _units_of(info) if not is_test_unit(unit)]
    tests = test_totals if isinstance(test_totals, dict) else {}
    return {
        "packages": len(clean),
        "files": sum(int(info.get("files") or 0) for info in clean.values()),
        "lines": sum(int(info.get("lines") or 0) for info in clean.values()),
        "units": len([unit for unit in units if is_substantive_unit(unit)]),
        "public_units": len(
            [
                unit
                for unit in units
                if unit.get("public") is not False
                and (unit_kind(unit) != "const" or public_api_count(unit) > 0)
            ]
        ),
        "public_api": sum(public_api_count(unit) for unit in units),
        "test_files": int(tests.get("files") or 0),
        "test_lines": int(tests.get("lines") or 0),
    }


def inventory_stats(inventory: dict) -> dict:
    """`production_stats` over an inventory payload, including its `test_totals`."""
    packages = inventory.get("packages") if isinstance(inventory, dict) else {}
    test_totals = inventory.get("test_totals") if isinstance(inventory, dict) else {}
    return production_stats(packages if isinstance(packages, dict) else {}, test_totals)


def package_role(fan_in: int, internal_dependencies: int) -> str:
    """Generic narrative role from the dependency shape of a package."""
    if fan_in and internal_dependencies:
        return "core"
    if fan_in:
        return "foundation"
    if internal_dependencies:
        return "entry"
    return "module"


def role_label(role: object) -> str:
    """Display label for a package role, with the neutral fallback."""
    return ROLE_LABELS.get(str(role or "module"), "模块层")


def role_phrase(role: object) -> str:
    """Narrative phrase a chapter title/blurb can name for a package role."""
    return ROLE_PHRASES.get(str(role or "module"), "组件实现")


def package_importance(
    node: dict, units: list[dict], *, latest: datetime.date | None = None
) -> float:
    """Importance of a package from the same generic signals as its units."""
    lines = max(0, int(node.get("lines") or 0))
    public_api = sum(public_api_count(unit) for unit in units if not is_test_unit(unit))
    call_degree = sum(
        int(unit.get("_call_degree_rank", unit.get("call_degree")) or 0) for unit in units
    )
    return (
        math.log2(lines + 1)
        + min(public_api, 12)
        + 0.8 * min(call_degree, 12)
        + 1.5 * min(int(node.get("fan_in") or 0), 5)
        + (1.0 if str(node.get("summary") or "").strip() else 0.0)
        + 0.5 * min(len(units), 6)
        + activity_score(node.get("activity"), latest=latest)
    )


class SourceModel:
    """Package/unit graph built once from a whole inventory."""

    def __init__(self, packages: dict):
        self.packages: dict[str, dict] = {}
        self.units: dict[str, dict] = {}
        self.package_units: dict[str, list[dict]] = {}
        self.call_edges: list[tuple[str, str]] = []
        self.dependency_edges, fan_in = _dependency_edges(packages)
        self._paths: dict[str, list[dict]] = {}
        self.stats = {"failures": 0, "invariants": 0, "test_units": 0}
        self._activity_latest = self._latest_activity(packages)
        for name, info in packages.items():
            self._add_package(str(name), info or {}, fan_in.get(str(name), 0))
        self._score_units()
        self._score_packages()

    def _add_package(self, name: str, info: dict, fan_in: int) -> None:
        raw_activity = info.get("activity")
        activity: dict = dict(raw_activity) if isinstance(raw_activity, dict) else {}
        units = []
        for raw in _units_of(info):
            unit = dict(raw)
            unit["package"] = name
            unit["kind"] = unit_kind(raw)
            unit["public"] = bool(raw.get("public", public_api_count(raw) > 0))
            unit["test"] = is_test_unit(raw)
            unit["activity"] = dict(unit.get("activity") or activity)
            units.append(unit)
            self.units[f"{name}@{unit.get('name')}"] = unit
        self.package_units[name] = units
        self._paths[name] = list(info.get("paths") or [])
        failures = len(info.get("failures") or [])
        invariants = len(info.get("invariants") or [])
        self.stats["failures"] += failures
        self.stats["invariants"] += invariants
        self.stats["test_units"] += sum(1 for unit in units if unit["test"])
        self.packages[name] = {
            "name": name,
            "lines": int(info.get("lines") or 0),
            "files": int(info.get("files") or 0),
            "path": str(info.get("path") or ""),
            "summary": str(info.get("summary") or ""),
            "depends_on": dict(info.get("depends_on") or {}),
            "fan_in": fan_in,
            "failures": failures,
            "invariants": invariants,
            "unit_count": len(units),
            "public_api": sum(public_api_count(unit) for unit in units if not unit["test"]),
            "test": is_test_package(name, str(info.get("path") or "")),
            "activity": dict(activity),
        }

    @staticmethod
    def _latest_activity(packages: dict) -> datetime.date | None:
        dates = [
            day
            for info in packages.values()
            if isinstance(info, dict) and (day := _activity_date(info.get("activity")))
        ]
        return max(dates) if dates else None

    def _score_units(self) -> None:
        for name, units in self.package_units.items():
            production = [unit for unit in units if not unit["test"]]
            info = {"paths": self._paths.get(name) or []}
            degrees = call_degrees(info, production)
            rank_degrees = call_degrees(info, production, include_self=True)
            fan_in = int(self.packages[name]["fan_in"])
            activity = self.packages[name].get("activity") or {}
            for unit in production:
                unit_name = str(unit.get("name") or "")
                unit["call_degree"] = degrees.get(unit_name, 0)
                unit["_call_degree_rank"] = rank_degrees.get(unit_name, 0)
                unit["activity"] = dict(unit.get("activity") or activity)
                unit["importance"] = unit_importance(
                    unit,
                    call_degree=unit["_call_degree_rank"],
                    fan_in=fan_in,
                    activity=activity,
                    latest=self._activity_latest,
                )
            for entry, sink in path_unit_edges(info, production):
                self.call_edges.append((f"{name}@{entry}", f"{name}@{sink}"))

    def _score_packages(self) -> None:
        for name, node in self.packages.items():
            units = [unit for unit in self.package_units[name] if not unit["test"]]
            inner = [
                edge
                for edge in self.dependency_edges
                if edge["source"] == name and edge["internal"]
            ]
            node["role"] = package_role(node["fan_in"], len(inner))
            node["call_degree"] = sum(int(unit.get("call_degree") or 0) for unit in units)
            node["importance"] = package_importance(node, units, latest=self._activity_latest)

    def chapter_candidates(self) -> list[dict]:
        nodes = [node for node in self.packages.values() if not node["test"]]
        if not nodes:
            nodes = list(self.packages.values())
        return sorted(
            (dict(node) for node in nodes),
            key=lambda node: (-float(node["importance"]), -node["lines"], node["name"]),
        )

    def package_node(self, package: str) -> dict:
        return dict(self.packages.get(package) or {})


def chapter_candidates(packages: dict) -> list[dict]:
    """Ranked package nodes, test packages excluded unless nothing else exists."""
    return SourceModel(packages).chapter_candidates()


def evidence_for_unit(unit: dict, package: str = "") -> dict:
    """Grounded coordinates and symbol names for one unit's prose draft.

    A method symbol is paired with that method's own declaration line; a type's
    declaration line travels separately as ``declaration_anchor`` so a bullet about
    `Type` is never pinned to its first method (and a sentence about `Type.method`
    is never pinned to the type header).
    """
    name = str(unit.get("name") or "")
    rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    api = [str(item) for item in (unit.get("api") or [])]
    raw_api_lines = unit.get("api_lines")
    api_lines: dict[str, int] = {}
    if isinstance(raw_api_lines, dict):
        for key, value in raw_api_lines.items():
            try:
                line_number = int(value)
            except (TypeError, ValueError):
                continue
            if line_number > 0:
                api_lines[str(key)] = line_number
    kind = unit_kind(unit)
    try:
        decl_line = int(unit.get("line") or 0)
    except (TypeError, ValueError):
        decl_line = 0
    decl_anchor = f"{rel}:{decl_line}" if rel and decl_line > 0 else ""
    method_lines = [(item, api_lines[item]) for item in api if item in api_lines]
    if not method_lines:
        method_lines = sorted(api_lines.items(), key=lambda pair: (pair[1], pair[0]))
    if kind == "function":
        function_line = decl_line or (method_lines[0][1] if method_lines else 0)
        symbol = name
        anchor = f"{rel}:{function_line}" if rel and function_line > 0 else name
    elif method_lines:
        method, method_line = method_lines[0]
        symbol = f"{name}.{method}"
        anchor = f"{rel}:{method_line}" if rel else symbol
    elif decl_anchor:
        symbol = name
        anchor = decl_anchor
    else:
        symbol = name
        anchor = rel or symbol
    anchors: list[str] = []
    for item, line in method_lines:
        candidate = f"{rel}:{line}" if rel else f"{name}.{item}"
        if candidate not in anchors:
            anchors.append(candidate)
    if decl_anchor and decl_anchor not in anchors:
        anchors.append(decl_anchor)
    if not anchors:
        anchors = [rel] if rel else [symbol]
    fields: list[dict] = []
    for raw_field in unit.get("fields") or []:
        if not isinstance(raw_field, dict):
            continue
        field_name = str(raw_field.get("name") or "")
        if not field_name:
            continue
        try:
            field_line = int(raw_field.get("line") or 0)
        except (TypeError, ValueError):
            field_line = 0
        field_anchor = f"{rel}:{field_line}" if rel and field_line > 0 else ""
        fields.append(
            {
                "name": field_name,
                "type": str(raw_field.get("type") or ""),
                "comment": " ".join(str(raw_field.get("comment") or "").split()),
                "line": field_line,
                "anchor": field_anchor,
            }
        )
    return {
        "package": package or str(unit.get("package") or ""),
        "name": name,
        "kind": kind,
        "symbol": symbol,
        "anchor": anchor,
        "declaration_anchor": decl_anchor or anchor,
        "anchors": anchors,
        "api_anchors": {item: (f"{rel}:{line}" if rel else item) for item, line in method_lines},
        "summary": str(unit.get("summary") or ""),
        "lines": int(unit.get("lines") or 0),
        "public_api": public_api_count(unit),
        "api": api,
        "fields": fields,
    }


def evidence_data_models(
    pkgs_sorted: list, selected_files: set[str] | None = None, limit: int = 8
) -> list[dict]:
    """Type field models for the chapter's substantive units, with declaration coords."""
    rows: list[dict] = []
    wanted = (
        {str(item).replace("\\", "/") for item in selected_files}
        if selected_files is not None
        else None
    )
    for package, info in pkgs_sorted:
        if not isinstance(info, Mapping):
            continue
        for unit in substantive_units(dict(info), units_key="key_classes"):
            rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
            if wanted is not None and not (
                rel and (rel in wanted or os.path.basename(rel) in wanted)
            ):
                continue
            evidence = evidence_for_unit(unit, package=str(package))
            fields = [row for row in (evidence.get("fields") or []) if row.get("name")]
            if not fields:
                continue
            rows.append(
                {
                    "name": str(evidence.get("name") or ""),
                    "package": str(package),
                    "kind": str(evidence.get("kind") or ""),
                    "anchor": str(evidence.get("declaration_anchor") or ""),
                    "lines": int(evidence.get("lines") or 0),
                    "fields": fields,
                }
            )
    rows.sort(key=lambda row: (-row["lines"], row["package"], row["name"]))
    return rows[: max(1, int(limit))]


def _count_field(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str) and value.strip():
        try:
            return int(value.strip())
        except ValueError:
            return 0
    return 0


def unit_responsibility(unit: Mapping[str, object], *, limit: int = 120) -> str:
    """Grounded prose description of a unit: source summary, else declaration facts.

    An uncommented type used to leave a repeated placeholder in prose. The declaration
    kind, size, public entry count and call degree are facts the inventory already
    carries, so they can state what the unit exposes without guessing behaviour.
    """
    summary = " ".join(str(unit.get("summary") or "").split())
    if summary:
        return _mdutil.clip_complete(summary, limit)
    kind_labels = {"type": "类型", "function": "函数", "const": "常量", "constant": "常量"}
    kind = str(unit.get("kind") or "unknown")
    label = kind_labels.get(kind, "单元")
    lines = _count_field(unit.get("lines"))
    raw_public = unit.get("public_api")
    public = (
        _count_field(raw_public)
        if isinstance(raw_public, (int, float, str)) and str(raw_public).strip()
        else public_api_count(dict(unit))
    )
    degree = _count_field(unit.get("call_degree"))
    bits = [f"源码未附注释，按声明为{label}，{lines:,} 行、{public} 个公开入口"]
    if degree:
        bits.append(f"调用关联 {degree} 条")
    raw_api = unit.get("api")
    names: list[str] = []
    if isinstance(raw_api, list):
        names = [str(item) for item in raw_api if str(item)]
    elif isinstance(raw_api, tuple):
        names = [str(item) for item in raw_api if str(item)]
    elif isinstance(raw_api, set):
        names = [str(item) for item in raw_api if str(item)]
    if names:
        bits.append("对外入口包括 " + "、".join(f"`{item}`" for item in names[:3]))
    return "，".join(bits)


def production_packages(packages: dict) -> dict:
    """Packages that belong to the production surface (test/example/scaffold excluded)."""
    kept = {
        name: info
        for name, info in packages.items()
        if not is_test_package(name, str((info or {}).get("path") or ""))
    }
    return kept or dict(packages)


def has_production_units(info: dict) -> bool:
    """Whether a package can lead prose: it has at least one non-test unit."""
    return bool(substantive_units(info or {}))


def empty_package_host(name: str, info: dict, hosts: list[str], kept: dict) -> str:
    """Nearest non-empty package for an empty wrapper package (dependency, prefix, size)."""
    deps = {str(dep) for dep in (info.get("depends_on") or {})}
    parts = name.replace("/", ".").split(".")
    scored: list[tuple[tuple, str]] = []
    for host in hosts:
        host_info = kept.get(host) or {}
        host_deps = {str(dep) for dep in (host_info.get("depends_on") or {})}
        linked = 1 if host in deps or name in host_deps else 0
        host_parts = host.replace("/", ".").split(".")
        common = 0
        for left, right in zip(parts, host_parts, strict=False):
            if left != right:
                break
            common += 1
        scored.append(
            (
                (
                    linked,
                    1 if common else 0,
                    common,
                    int(host_info.get("lines") or 0),
                    int(host_info.get("files") or 0),
                ),
                host,
            )
        )
    if not scored:
        return ""
    return max(scored)[1]


def fold_empty_packages(plan: list[dict], kept: dict) -> list[dict]:
    """Attach zero-unit wrapper packages to a related chapter instead of an empty one."""
    empty = [name for name, info in kept.items() if not has_production_units(info)]
    hosts = [name for name in kept if name not in empty]
    if not empty or not hosts:
        return plan
    empty_set = set(empty)
    non_empty = [
        item
        for item in plan
        if any(
            str(selector).split("@", 1)[0] not in empty_set
            for selector in item.get("packages") or []
        )
    ]
    # A book with a single body chapter cannot carry the cross-chapter references the
    # density gate requires; keep the wrapper chapter rather than collapse to one.
    if len(non_empty) < 2:
        return plan
    for item in plan:
        item["packages"] = [
            selector
            for selector in item.get("packages") or []
            if str(selector).split("@", 1)[0] not in empty_set
        ]
    plan = [item for item in plan if item.get("packages")]
    owner: dict[str, dict] = {}
    for item in plan:
        for selector in item.get("packages") or []:
            owner.setdefault(str(selector).split("@", 1)[0], item)
    for name in sorted(empty):
        host = empty_package_host(name, kept.get(name) or {}, hosts, kept)
        target = owner.get(host)
        if target is None:
            continue
        packages = list(target.get("packages") or [])
        if name not in packages:
            packages.append(name)
        target["packages"] = packages
    return plan
