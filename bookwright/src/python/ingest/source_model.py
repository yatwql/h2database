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

from lib import _sourceclass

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
ACTIVITY_COMMIT_WEIGHT = 0.3
ACTIVITY_RECENCY_WEIGHT = 0.6
ACTIVITY_RECENCY_DAYS = 180.0
ACTIVITY_COMMIT_CAP = 200
ROLE_LABELS = {"entry": "入口层", "core": "核心层", "foundation": "基础层", "module": "模块层"}
ROLE_PHRASES = {
    "entry": "入口编排",
    "core": "核心实现",
    "foundation": "基础支撑",
    "module": "组件实现",
}


def _activity_date(activity: object) -> datetime.date | None:
    if not isinstance(activity, dict):
        return None
    raw = str(activity.get("last_change") or "").strip()[:10]
    if not raw:
        return None
    try:
        return datetime.date.fromisoformat(raw)
    except ValueError:
        return None


def activity_score(activity: object, *, latest: datetime.date | None = None) -> float:
    """Bounded bonus from recent commit volume and recency; missing activity is 0.

    Recency is measured against the newest change among the model's packages when
    ``latest`` is supplied, keeping the score deterministic for a given inventory.
    """
    if not isinstance(activity, dict):
        return 0.0
    try:
        commits = max(0, int(activity.get("commits") or 0))
    except (TypeError, ValueError):
        commits = 0
    if commits <= 0:
        return 0.0
    bonus = ACTIVITY_COMMIT_WEIGHT * math.log2(min(commits, ACTIVITY_COMMIT_CAP) + 1)
    changed = _activity_date(activity)
    if changed is not None:
        reference = latest if isinstance(latest, datetime.date) else changed
        age_days = max(0, (reference - changed).days)
        bonus += ACTIVITY_RECENCY_WEIGHT * math.exp(-age_days / ACTIVITY_RECENCY_DAYS)
    return bonus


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


def public_api_count(unit: dict) -> int:
    """Number of public entry points a unit exposes."""
    count = max(len(unit.get("api") or []), int(unit.get("public_methods") or 0))
    if count == 0 and unit.get("public"):
        count = 1
    return count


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


def resolve_path_unit(ref: object, rel: object, units: list[dict], names: set[str]) -> str | None:
    """Map a call-path endpoint to the unit that owns it.

    Real rows name a method and the file it lives in; synthetic rows name
    `Class.Method`. A unit-name prefix wins first, then a file match combined with
    `api`/`api_lines`, then a file's unique unit.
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
        entry = resolve_path_unit(path.get("entry"), path.get("entry_rel"), rows, names)
        sink = resolve_path_unit(path.get("sink"), path.get("sink_rel"), rows, names)
        if entry and sink:
            edges.append((entry, sink))
    return edges


def call_degrees(package_info: dict, units: list[dict]) -> dict[str, int]:
    """Distinct call neighbours per unit name (in+out degree)."""
    neighbours: dict[str, set[str]] = {}
    for entry, sink in path_unit_edges(package_info, units):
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
) -> list[dict]:
    ranked: list[dict] = []
    for unit in units:
        if is_test_unit(unit):
            continue
        row = dict(unit)
        row["kind"] = unit_kind(unit)
        row["test"] = False
        row["call_degree"] = int(degrees.get(str(unit.get("name") or ""), 0))
        row["activity"] = dict(unit.get("activity") or activity or {})
        row["importance"] = unit_importance(
            unit,
            call_degree=row["call_degree"],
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
    )


def substantive_units(
    package_info: dict, *, units_key: str = "classes", fan_in: int = 0
) -> list[dict]:
    """Ranked units that can lead prose: types/functions before data constants."""
    ranked = ranked_units(package_info, units_key=units_key, fan_in=fan_in)
    substantive = [row for row in ranked if is_substantive_unit(row)]
    return substantive or ranked


def _normalized_path(value: object) -> str:
    return str(value or "").replace("\\", "/").strip("/")


def _name_matches(target: str, candidate: str) -> bool:
    if not target or not candidate:
        return False
    if target == candidate:
        return True
    return any(
        target.endswith(separator + candidate) or candidate.endswith(separator + target)
        for separator in ("/", ".")
    )


def resolve_dependency(target: str, packages: dict, exclude: str = "") -> tuple[str, bool]:
    """Resolve an import path to a project package, using path/prefix/suffix matches.

    Go imports name the full module path (`github.com/acme/bolt`), while the package
    key is the directory relative to the analysed root (`bolt` or `cmd/bolt`). Matching
    both the package name and its declared path by path segments resolves that without
    hard-coding a module prefix; the longest matching package key wins so
    `.../cmd/bolt` prefers `cmd/bolt` over `bolt`. `exclude` is the importing package:
    a short external name (`python`, `widget`) must not suffix-match the package itself.
    """
    raw = str(target or "")
    if raw in packages:
        return raw, True
    target_norm = _normalized_path(raw)
    if target_norm in packages:
        return target_norm, True
    scored: list[tuple[tuple[bool, int, int], str]] = []
    for raw_name, info in packages.items():
        name = str(raw_name)
        if exclude and name == exclude:
            continue
        candidates = [name]
        path = _normalized_path((info or {}).get("path") if isinstance(info, dict) else "")
        if path and path != "." and path not in candidates:
            candidates.append(path)
        for candidate in candidates:
            normalized = _normalized_path(candidate)
            if not _name_matches(target_norm, normalized):
                continue
            scored.append(
                (
                    (
                        normalized == target_norm,
                        len(normalized),
                        1 if normalized == name else 0,
                    ),
                    name,
                )
            )
            break
    if not scored:
        return raw, False
    scored.sort(key=lambda row: row[0], reverse=True)
    return scored[0][1], True


def _dependency_edges(packages: dict) -> tuple[list[dict], dict[str, int]]:
    edges: list[dict] = []
    fan_in: dict[str, int] = {name: 0 for name in packages}
    for name, info in packages.items():
        info_dict = info if isinstance(info, dict) else {}
        if is_test_package(str(name), str(info_dict.get("path") or "")):
            continue
        for dep, count in (info_dict.get("depends_on") or {}).items():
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
                fan_in[target] = fan_in.get(target, 0) + 1
    return edges, fan_in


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
    call_degree = sum(int(unit.get("call_degree") or 0) for unit in units)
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
            fan_in = int(self.packages[name]["fan_in"])
            activity = self.packages[name].get("activity") or {}
            for unit in production:
                unit["call_degree"] = degrees.get(str(unit.get("name") or ""), 0)
                unit["activity"] = dict(unit.get("activity") or activity)
                unit["importance"] = unit_importance(
                    unit,
                    call_degree=unit["call_degree"],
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
    """Grounded coordinates and symbol names for one unit's prose draft."""
    name = str(unit.get("name") or "")
    rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    api = [str(item) for item in (unit.get("api") or [])]
    api_lines = unit.get("api_lines") or {}
    anchors: list[str] = []
    try:
        decl_line = int(unit.get("line") or 0)
    except (TypeError, ValueError):
        decl_line = 0
    if rel and decl_line > 0:
        anchors.append(f"{rel}:{decl_line}")
    anchors.extend(f"{rel}:{api_lines[item]}" for item in api if item in api_lines and rel)
    if not anchors:
        anchors = [rel] if rel else []
    symbol_method = next((item for item in api if item in api_lines), "")
    symbol = f"{name}.{symbol_method}" if symbol_method else name
    anchor = anchors[0] if anchors else symbol
    return {
        "package": package or str(unit.get("package") or ""),
        "name": name,
        "kind": unit_kind(unit),
        "symbol": symbol,
        "anchor": anchor,
        "anchors": anchors or [symbol],
        "summary": str(unit.get("summary") or ""),
        "lines": int(unit.get("lines") or 0),
        "public_api": public_api_count(unit),
        "api": api,
    }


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
