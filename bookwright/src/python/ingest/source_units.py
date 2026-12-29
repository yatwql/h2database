#!/usr/bin/env python3
"""Unit classification, public-API counting and call-path resolution.

The structural vocabulary shared by the source model and the prose generators:
adapter kind spellings, test/auxiliary classification, public entry counts, and
mapping a recorded call-path endpoint back to the unit that owns it.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from lib import _sourceclass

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
    units = (
        _units_of(info or {}, "chapter_units")
        or _units_of(info or {}, "unit_surface")
        or _units_of(info or {})
    )
    return sum(public_api_count(unit) for unit in units if not is_test_unit(unit))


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
