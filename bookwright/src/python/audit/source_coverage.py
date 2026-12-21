#!/usr/bin/env python3
"""Coverage matrix: public packages, substantive units and key APIs against chapters and prose.

For every non-test package in `state/source-inventory.json`, every public substantive
unit (type/function, tests and constants excluded by the source-model rules) and every
declared public API entry, this builds a deterministic matrix with two separate
questions. "Declared public API entry" means the adapter's own public surface: an
unexported helper (for Go, a lower-case method name) belongs to the type's size but
not to the matrix, so coverage never demands prose evidence for language-private
helpers. Deterministic chapters list the same public surface from `outline.json`'s
`api_surface` rows, keeping the matrix and the manuscript evidence on one definition.

  covered   is the item claimed by a chapter mapping (`book.toml [chapters.packages]`,
            or the resolved chapter packages in `state/outline.json` when book.toml
            declares none)?
  evidence  does the configured manuscript mention it — selector, symbol/API name,
            package path or source coordinate spanning one of its lines?

Matching is generic: names come from the inventory, source suffixes from `[sources]`
configuration, and coordinates use the shared `_mdutil.source_span_re` shape. No book,
repository or language vocabulary is spelled here.

A book with no source inventory is skipped gracefully: the report says `no-inventory`
and exits 0, because there is nothing to judge. An outline is optional too: when it is
absent the chapter mapping comes from book.toml alone.

Usage:
  python audit/source_coverage.py
  python audit/source_coverage.py --json
  python audit/source_coverage.py --report-only
  python audit/source_coverage.py --json --report-only

Exit codes: 0 every public package, unit and API has a chapter mapping and manuscript
evidence (or the book has no inventory, or `--report-only` was passed), 1 at least one
item is missing its mapping or evidence, 2 invalid inventory JSON or usage error.
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _fsutil, _mdutil, _sourceclass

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
TEXT_ITEM_LIMIT = 40


def _display_path(path: str) -> str:
    """Path relative to the toolchain root when inside it, else as given."""
    try:
        rel = os.path.relpath(path, _config.TOOLCHAIN_ROOT)
    except ValueError:  # pragma: no cover - different drive on Windows
        return path
    return rel if not rel.startswith("..") else path


def _is_test_package(name: str, path: str = "") -> bool:
    """Whether a package name or declared path is test/example/scaffold auxiliary code."""
    return _sourceclass.is_nonproduction_package(name, path)


def _is_test_unit(unit: dict) -> bool:
    """Whether a unit lives in a test file or under an auxiliary directory."""
    file_value = str(unit.get("file") or "").replace("\\", "/")
    rel_value = str(unit.get("rel") or "").replace("\\", "/")
    if _sourceclass.is_test_filename(file_value or rel_value):
        return True
    return _sourceclass.is_nonproduction_path(rel_value or file_value)


def _unit_kind(unit: dict) -> str:
    """Normalise adapter spellings into type, function, const or unknown."""
    raw = str(unit.get("kind") or "").strip().lower()
    if raw in DATA_KINDS:
        return "const"
    if raw in FUNCTION_KINDS:
        return "function"
    if raw in TYPE_KINDS or not raw:
        return "type"
    return "unknown"


def _public_api_count(unit: dict) -> int:
    if unit.get("public") is False:
        return 0
    names = {str(name) for name in (unit.get("api") or []) if str(name)}
    names.update(str(name) for name, _line in _api_names(unit))
    return max(len(names), int(unit.get("public_methods") or 0))


def _is_public(unit: dict) -> bool:
    """A public unit; older rows without the flag fall back to their API surface."""
    if "public" in unit:
        return bool(unit.get("public"))
    return _public_api_count(unit) > 0


def _is_substantive(unit: dict) -> bool:
    """Type/function production unit: tests and data constants are not chapter subjects."""
    return not _is_test_unit(unit) and _unit_kind(unit) != "const"


def _units_of(package_info: dict | None) -> list[dict]:
    source = package_info or {}
    rows = source.get("classes")
    if rows is None:
        rows = source.get("key_classes")
    return [row for row in (rows or []) if isinstance(row, dict) and row.get("name")]


def _load_json(path: str) -> tuple[object | None, str | None]:
    """(payload, error) for an optional JSON state file."""
    if not os.path.isfile(path):
        return None, None
    try:
        return json.loads(_fsutil.read_text(path)), None
    except (OSError, ValueError) as exc:
        return None, f"{_display_path(path)}: {exc}"


def _outline_selectors(outline: object, packages: dict) -> dict[str, list[str]]:
    """Chapter selectors derived from outline.json when book.toml carries no mapping.

    A chapter entry whose package keeps the whole inventory package size (lines and
    files equal) is a full-package selection; a split chapter maps its resolved
    `key_classes` as unit selectors instead.
    """
    chapters = outline.get("chapters") if isinstance(outline, dict) else None
    if not isinstance(chapters, list):
        return {}
    mapping: dict[str, list[str]] = {}
    for chapter in chapters:
        if not isinstance(chapter, dict):
            continue
        file_name = str(chapter.get("file") or "")
        selectors: list[str] = []
        for package, entry in (chapter.get("packages") or {}).items():
            package = str(package)
            entry = entry if isinstance(entry, dict) else {}
            source = packages.get(package) or {}
            whole = not entry.get("key_classes") or (
                entry.get("lines") == source.get("lines")
                and entry.get("files") == source.get("files")
            )
            if whole:
                selectors.append(package)
                continue
            for unit in entry.get("key_classes") or []:
                if isinstance(unit, dict) and unit.get("name"):
                    selectors.append(f"{package}@{unit['name']}")
        if selectors:
            mapping[file_name] = selectors
    return mapping


def _chapter_mapping(packages: dict, outline: object) -> tuple[dict[str, list[str]], str]:
    """(chapter file -> selectors, where the mapping came from)."""
    try:
        raw = _config.chapter_packages()
    except Exception:  # a fixture with a minimal book.toml has no chapter table
        raw = {}
    mapping = {
        str(chapter): [str(selector) for selector in (selectors or [])]
        for chapter, selectors in raw.items()
        if isinstance(selectors, list)
    }
    if any(mapping.values()):
        return mapping, "book.toml"
    derived = _outline_selectors(outline, packages)
    if derived:
        return derived, "outline"
    return mapping, "none"


def _selector_index(
    mapping: dict[str, list[str]],
) -> tuple[dict[str, list[str]], dict[str, dict[str, list[str]]]]:
    """(package -> full-selection chapters, package -> unit -> selector chapters)."""
    full: dict[str, list[str]] = {}
    units: dict[str, dict[str, list[str]]] = {}
    for chapter, selectors in mapping.items():
        for selector in selectors:
            if "@" in selector:
                package, unit = selector.split("@", 1)
                units.setdefault(package, {}).setdefault(unit, []).append(chapter)
            elif selector:
                full.setdefault(selector, []).append(chapter)
    return full, units


@functools.lru_cache(maxsize=4096)
def _token_pattern(token: str) -> re.Pattern[str]:
    """An identifier/path token that is not part of a longer identifier."""
    return re.compile(r"(?<![\w$])" + re.escape(token) + r"(?![\w$])")


def _has_token(text: str, token: str) -> bool:
    return bool(token) and bool(_token_pattern(token).search(text))


def _word_boundary(text: str, index: int, token: str) -> bool:
    before = text[index - 1] if index > 0 else ""
    after_at = index + len(token)
    after = text[after_at] if after_at < len(text) else ""
    return (not before or not (before.isalnum() or before in "_$")) and (
        not after or not (after.isalnum() or after in "_$")
    )


def _substring_token(text: str, token: str) -> bool:
    start = 0
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        if _word_boundary(text, found, token):
            return True
        start = found + 1


class TokenIndex:
    """Cached token membership over one manuscript text."""

    WORD_RE = re.compile(r"[\w$]+")

    def __init__(self, text: str):
        self.text = text
        self.words = set(self.WORD_RE.findall(text))
        self.cache: dict[str, bool] = {}

    def has_token(self, token: str) -> bool:
        token = str(token or "")
        if not token:
            return False
        cached = self.cache.get(token)
        if cached is not None:
            return cached
        if re.fullmatch(r"[\w$]+", token):
            found = token in self.words
        else:
            found = _substring_token(self.text, token)
        self.cache[token] = found
        return found


def _api_names(unit: dict) -> list[tuple[str, int | None]]:
    """Public API entries declared by a unit, deterministic and deduplicated."""
    lines = unit.get("api_lines") or {}
    names: set[str] = set()
    for raw in unit.get("api") or []:
        name = str(raw)
        if name:
            names.add(name)
    for raw in lines:
        name = str(raw)
        if name:
            names.add(name)
    if not names:
        return []
    out: list[tuple[str, int | None]] = []
    for name in sorted(names):
        line = lines.get(name)
        try:
            lineno = int(line) if line is not None else None
        except (TypeError, ValueError):
            lineno = None
        out.append((name, lineno))
    return out


def _coordinates(text: str) -> list[tuple[str, int, int]]:
    """Cited `path:start-end` spans, using the book's configured source suffixes."""
    try:
        suffixes = tuple(_config.current().source_suffixes())
    except Exception:
        suffixes = ()
    pattern = _mdutil.source_span_re(suffixes)
    found: list[tuple[str, int, int]] = []
    for match in pattern.finditer(text):
        path = str(match.group("path") or "").replace("\\", "/")
        try:
            start = int(match.group("start"))
            end = int(match.group("end") or start)
        except (TypeError, ValueError):
            continue
        found.append((path, start, end))
    return found


def _chapter_texts() -> list[tuple[str, str]]:
    """(chapter/back-matter file name, text) for every present manuscript file."""
    paths = [*_config.chapter_files(include_cover=False), *_config.back_matter()]
    out: list[tuple[str, str]] = []
    for path in paths:
        if not os.path.isfile(path):
            continue
        try:
            out.append((os.path.basename(path), _fsutil.read_text(path)))
        except OSError:
            continue
    return out


class EvidenceIndex:
    """Manuscript-level evidence lookup for names, selectors and coordinates.

    Coordinates are indexed by their normalized path and basename once, and token
    membership is cached, so a large chapter set does not rescan the manuscript for
    every package/unit/API row.
    """

    def __init__(self, chapters: list[tuple[str, str]]):
        self.chapters = chapters
        self.text = "\n".join(text for _name, text in chapters)
        self.tokens = TokenIndex(self.text)
        self.coords = _coordinates(self.text)
        self._coords_by_key: dict[str, list[tuple[str, int, int]]] = {}
        for path, start, end in self.coords:
            for key in {path, os.path.basename(path)}:
                if key:
                    self._coords_by_key.setdefault(key, []).append((path, start, end))

    def _coord_files(self, unit: dict, line: int | None = None) -> list[str]:
        rel = str(unit.get("rel") or "").replace("\\", "/")
        base = os.path.basename(str(unit.get("file") or rel))
        wanted = {value for value in (rel, base) if value}
        if not wanted:
            return []
        hit: list[str] = []
        seen: set[tuple[str, int, int]] = set()
        for key in wanted:
            for row in self._coords_by_key.get(key, ()):
                if row in seen:
                    continue
                seen.add(row)
                path, start, end = row
                if line is not None and not (start <= line <= end):
                    continue
                hit.append(path)
        return hit

    def package_forms(self, package: str, selectors: list[str]) -> list[str]:
        forms: list[str] = []
        if any(selector in self.text for selector in selectors if selector):
            forms.append("selector")
        if self.tokens.has_token(package):
            forms.append("name")
        return forms

    def unit_forms(self, package: str, unit: dict) -> list[str]:
        name = str(unit.get("name") or "")
        forms: list[str] = []
        if package and name and f"{package}@{name}" in self.text:
            forms.append("selector")
        if self.tokens.has_token(name):
            forms.append("name")
        if self._coord_files(unit):
            forms.append("coordinate")
        return forms

    def api_forms(self, unit: dict, api: str, line: int | None) -> list[str]:
        unit_name = str(unit.get("name") or "")
        forms: list[str] = []
        if unit_name and self.tokens.has_token(f"{unit_name}.{api}"):
            forms.append("qualified")
        if self.tokens.has_token(api):
            forms.append("name")
        if line is not None and self._coord_files(unit, line):
            forms.append("coordinate")
        return forms


def _package_row(
    package: str,
    chapters: list[str],
    selectors: list[str],
    evidence: EvidenceIndex,
) -> dict:
    forms = evidence.package_forms(package, selectors)
    return {
        "package": package,
        "mapped": bool(chapters),
        "chapters": chapters,
        "evidence": bool(forms),
        "evidence_forms": forms,
    }


def _unit_row(
    package: str,
    unit: dict,
    full_chapters: list[str],
    unit_chapters: list[str],
    evidence: EvidenceIndex,
) -> dict:
    chapters = sorted(set(full_chapters) | set(unit_chapters))
    forms = evidence.unit_forms(package, unit)
    return {
        "package": package,
        "unit": str(unit.get("name") or ""),
        "kind": _unit_kind(unit),
        "public_api": _public_api_count(unit),
        "mapped": bool(chapters),
        "chapters": chapters,
        "evidence": bool(forms),
        "evidence_forms": forms,
    }


def _api_row(
    package: str,
    unit: dict,
    api: str,
    line: int | None,
    mapped_chapters: list[str],
    evidence: EvidenceIndex,
) -> dict:
    forms = evidence.api_forms(unit, api, line)
    return {
        "package": package,
        "unit": str(unit.get("name") or ""),
        "api": api,
        "line": line,
        "mapped": bool(mapped_chapters),
        "chapters": mapped_chapters,
        "evidence": bool(forms),
        "evidence_forms": forms,
    }


def _item_complete(row: dict) -> bool:
    return bool(row.get("mapped") and row.get("evidence"))


def _summarize(rows: list[dict]) -> dict:
    return {
        "total": len(rows),
        "mapped": sum(1 for row in rows if row.get("mapped")),
        "evidence": sum(1 for row in rows if row.get("evidence")),
        "missing": sum(1 for row in rows if not _item_complete(row)),
    }


def build_matrix(inventory: dict, mapping: dict[str, list[str]], evidence: EvidenceIndex) -> dict:
    """The deterministic package/unit/API rows from an inventory and a chapter mapping."""
    full, units_map = _selector_index(mapping)
    packages = inventory.get("packages") if isinstance(inventory, dict) else None
    packages = packages if isinstance(packages, dict) else {}
    package_rows: list[dict] = []
    unit_rows: list[dict] = []
    api_rows: list[dict] = []
    for package in sorted(packages):
        raw_info = packages.get(package)
        info: dict = raw_info if isinstance(raw_info, dict) else {}
        if _is_test_package(package, str(info.get("path") or "")):
            continue
        all_units = _units_of(info)
        full_chapters = sorted(set(full.get(package) or []))
        package_chapters = set(full_chapters)
        package_selectors = [package] if full_chapters else []
        for unit_name, chapters in (units_map.get(package) or {}).items():
            package_chapters.update(chapters)
            if chapters:
                package_selectors.append(f"{package}@{unit_name}")
        package_rows.append(
            _package_row(package, sorted(package_chapters), package_selectors, evidence)
        )
        for unit in sorted(all_units, key=lambda row: str(row.get("name") or "")):
            if not _is_substantive(unit) or not _is_public(unit):
                continue
            unit_name = str(unit.get("name") or "")
            unit_chapters = sorted(set(units_map.get(package, {}).get(unit_name) or []))
            mapped_chapters = sorted(set(full_chapters) | set(unit_chapters))
            unit_rows.append(_unit_row(package, unit, full_chapters, unit_chapters, evidence))
            for api, line in _api_names(unit):
                api_rows.append(_api_row(package, unit, api, line, mapped_chapters, evidence))
    return {
        "packages": package_rows,
        "units": unit_rows,
        "apis": api_rows,
    }


def _missing_lists(matrix: dict) -> dict:
    return {
        "packages": [row["package"] for row in matrix["packages"] if not _item_complete(row)],
        "units": [
            f"{row['package']}@{row['unit']}" for row in matrix["units"] if not _item_complete(row)
        ],
        "apis": [
            f"{row['package']}@{row['unit']}.{row['api']}"
            for row in matrix["apis"]
            if not _item_complete(row)
        ],
    }


def _counts(matrix: dict) -> dict:
    return {
        "packages": _summarize(matrix["packages"]),
        "units": _summarize(matrix["units"]),
        "apis": _summarize(matrix["apis"]),
    }


def _mechanism_summary(inventory: dict) -> dict:
    """Cross-function mechanism coverage from the inventory's resolved call paths.

    Reported next to the package/unit/API matrix so a book cannot look fully covered
    while its multi-hop call chains are all broken one hop out. ``resolved_ratio`` is
    kept explicit and broken paths are never trimmed out of the denominator.
    """
    packages = inventory.get("packages") if isinstance(inventory, dict) else {}
    packages = packages if isinstance(packages, dict) else {}
    rows: list[dict] = []
    for name, raw in packages.items():
        info = raw if isinstance(raw, dict) else {}
        if _is_test_package(str(name), str(info.get("path") or "")):
            continue
        rows.extend(row for row in (info.get("paths") or []) if isinstance(row, dict))
    total = len(rows)
    broken = sum(1 for row in rows if str(row.get("broken_at") or "").strip())
    resolved = total - broken
    multi_hop = sum(
        1
        for row in rows
        if not str(row.get("broken_at") or "").strip() and int(row.get("hops") or 0) >= 2
    )
    entries = {
        (str(row.get("entry") or ""), str(row.get("entry_rel") or ""))
        for row in rows
        if str(row.get("entry") or "")
    }
    resolved_entries = {
        (str(row.get("entry") or ""), str(row.get("entry_rel") or ""))
        for row in rows
        if not str(row.get("broken_at") or "").strip() and str(row.get("entry") or "")
    }
    return {
        "paths": total,
        "resolved": resolved,
        "broken": broken,
        "multi_hop": multi_hop,
        "entries": len(entries),
        "resolved_entries": len(resolved_entries),
        "resolved_ratio": round(resolved / total, 3) if total else 1.0,
        "entry_ratio": round(len(resolved_entries) / len(entries), 3) if entries else 1.0,
    }


def _empty_report(status: str, inventory_path: str, outline_path: str) -> dict:
    counts = {
        key: {"total": 0, "mapped": 0, "evidence": 0, "missing": 0}
        for key in ("packages", "units", "apis")
    }
    matrix = {"packages": [], "units": [], "apis": []}
    return {
        "status": status,
        "inventory": _display_path(inventory_path) if inventory_path else None,
        "outline": _display_path(outline_path) if outline_path else None,
        "mapping_source": "none",
        "counts": counts,
        "summary": {
            "packages": 0,
            "units": 0,
            "apis": 0,
            "missing_packages": 0,
            "missing_units": 0,
            "missing_apis": 0,
            "ok": True,
        },
        "mechanism": {
            "paths": 0,
            "resolved": 0,
            "broken": 0,
            "multi_hop": 0,
            "entries": 0,
            "resolved_entries": 0,
            "resolved_ratio": 1.0,
            "entry_ratio": 1.0,
        },
        **matrix,
        "missing": {"packages": [], "units": [], "apis": []},
    }


def build_report() -> tuple[dict, int]:
    """(report payload, exit code before --report-only)."""
    inventory_path = _config.state_path("source-inventory.json")
    outline_path = _config.state_path("outline.json")
    inventory, error = _load_json(inventory_path)
    if error:
        raise _errors.ToolError(f"error: invalid inventory {error}", 2)
    if not isinstance(inventory, dict):
        return _empty_report("no-inventory", inventory_path, outline_path), 0
    outline, _outline_error = _load_json(outline_path)
    raw_packages = inventory.get("packages")
    packages: dict = raw_packages if isinstance(raw_packages, dict) else {}
    mapping, source = _chapter_mapping(packages, outline)
    evidence = EvidenceIndex(_chapter_texts())
    matrix = build_matrix(inventory, mapping, evidence)
    counts = _counts(matrix)
    missing = _missing_lists(matrix)
    baseline = _baseline.load_raw("source_coverage")
    allowed: dict[str, object] = {}
    raw_missing = baseline.get("missing")
    if isinstance(raw_missing, dict):
        allowed = raw_missing
    known = {
        "packages": int(allowed.get("packages") or 0),  # type: ignore[arg-type]
        "units": int(allowed.get("units") or 0),  # type: ignore[arg-type]
        "apis": int(allowed.get("apis") or 0),  # type: ignore[arg-type]
    }
    current_missing = {
        "packages": len(missing["packages"]),
        "units": len(missing["units"]),
        "apis": len(missing["apis"]),
    }
    within_baseline = all(current_missing[k] <= known[k] for k in known)
    report = {
        "status": "ok",
        "inventory": _display_path(inventory_path),
        "outline": _display_path(outline_path) if os.path.isfile(outline_path) else None,
        "mapping_source": source,
        "counts": counts,
        "summary": {
            "packages": counts["packages"]["total"],
            "units": counts["units"]["total"],
            "apis": counts["apis"]["total"],
            "missing_packages": counts["packages"]["missing"],
            "missing_units": counts["units"]["missing"],
            "missing_apis": counts["apis"]["missing"],
            "known_missing": known if baseline else None,
            "within_baseline": within_baseline if baseline else None,
            "ok": within_baseline,
        },
        **matrix,
        "missing": missing,
        "mechanism": _mechanism_summary(inventory),
    }
    return report, 0 if report["summary"]["ok"] else 1


def _print_text(report: dict) -> None:
    if report["status"] == "no-inventory":
        print("源覆盖矩阵：没有 source inventory，跳过（无公开包可判）")
        return
    counts = report["counts"]
    summary = report["summary"]
    print(
        f"源覆盖矩阵：公开包 {summary['packages']} · 公开单元 {summary['units']} · "
        f"关键 API {summary['apis']}（章节映射来源：{report['mapping_source']}）"
    )
    for label, key in (("包", "packages"), ("单元", "units"), ("API", "apis")):
        row = counts[key]
        print(
            f"  {label}: 映射 {row['mapped']}/{row['total']} · "
            f"正文证据 {row['evidence']}/{row['total']} · 缺口 {row['missing']}"
        )
    mechanism = report.get("mechanism") or {}
    print(
        f"  调用机制: 可解析 {mechanism.get('resolved', 0)}/{mechanism.get('paths', 0)} 条"
        f"（多跳 {mechanism.get('multi_hop', 0)} · 中断 {mechanism.get('broken', 0)} · "
        f"入口覆盖 {mechanism.get('resolved_entries', 0)}/{mechanism.get('entries', 0)}）"
    )
    if summary["ok"]:
        if summary.get("known_missing"):
            known = summary["known_missing"]
            print(
                "  ✅ 覆盖缺口未超过已登记存量基线："
                f"包 {known.get('packages', 0)} · 单元 {known.get('units', 0)} · API {known.get('apis', 0)}"
            )
        else:
            print("  ✅ 公开包、实质单元与关键 API 均有章节映射与正文证据")
        return
    print("缺口明细：")
    for label, rows_key in (
        ("未覆盖包", "packages"),
        ("未覆盖单元", "units"),
        ("未覆盖 API", "apis"),
    ):
        names = report["missing"][rows_key]
        if not names:
            continue
        print(f"  {label}（{len(names)}）：")
        for name in names[:TEXT_ITEM_LIMIT]:
            print(f"    - {name}")
        if len(names) > TEXT_ITEM_LIMIT:
            print(f"    … 另 {len(names) - TEXT_ITEM_LIMIT} 项")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 complete/no inventory/report-only, 1 missing coverage, 2 invalid input",
    )
    parser.add_argument("--json", action="store_true", help="print the matrix as JSON")
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="always exit 0: report gaps without failing the run",
    )
    args = parser.parse_args(argv)

    report, code = build_report()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_text(report)
    if args.report_only:
        return 0
    return code


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
