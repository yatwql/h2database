#!/usr/bin/env python3
"""Cross-section consistency gate: one fact set must agree across chapters, figures, tables and back matter.

The audit reads the source inventory, the outline overview and the rendered chapters, then
checks the numbers and references a reader can compare across sections: production
package/file/line totals, project-internal vs external dependency counts, public entry
counts (unexported helpers excluded), chapter ownership and cross-index references,
`§` section references, glossary public-entry counts, duplicate index entries, and prose
that claims no call path was recorded while a path table exists.

A book with no inventory is skipped gracefully (status `no-inventory`, exit 0). No book,
repository or language vocabulary is spelled here: every expected fact comes from the
inventory/outline and the configured chapter mapping.

Usage:
  python audit/book_consistency.py
  python audit/book_consistency.py --json

Exit codes: 0 every invariant agrees (or no inventory), 1 at least one contradiction,
2 invalid input JSON.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import (
    _config,
    _deps,
    _errors,
    _fsutil,
    _mdutil,
    _prose_rules,
    _sourceclass,
    book_claims,
    consistency_checks,
    figurequality,
)
from lib._llm_contract import BOILERPLATE_PATTERNS, UNIVERSAL_CLEANUP_RE

DATA_KINDS = frozenset({"const", "constant", "var", "variable", "val", "static", "field"})
FUNCTION_KINDS = frozenset({"function", "func", "method", "fn", "constructor", "proto"})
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


def _is_test_package(name: str, path: str = "") -> bool:
    return _sourceclass.is_nonproduction_package(name, path)


def _is_test_dependency(name: str) -> bool:
    text = str(name or "").strip()
    return not ("/" in text or "." in text) and _is_test_package(text)


def _is_test_unit(unit: dict) -> bool:
    raw = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    base = str(unit.get("file") or unit.get("rel") or "")
    return bool(_sourceclass.is_test_filename(base) or _sourceclass.is_nonproduction_path(raw))


def _unit_kind(unit: dict) -> str:
    raw = str(unit.get("kind") or "").strip().lower()
    if raw in DATA_KINDS:
        return "const"
    if raw in FUNCTION_KINDS:
        return "function"
    return "type" if raw in TYPE_KINDS or not raw else "unknown"


def _public_api_count(unit: dict) -> int:
    return book_claims.public_api_count(unit)


def _units_of(info: dict) -> list[dict]:
    rows = info.get("classes")
    if rows is None:
        rows = info.get("key_classes")
    return [row for row in (rows or []) if isinstance(row, dict) and row.get("name")]


def _package_public_entries(info: dict) -> int:
    surface = info.get("api_surface") if isinstance(info, dict) else None
    if isinstance(surface, list) and surface:
        keys = {
            (str(row.get("unit") or ""), str(row.get("api") or ""))
            for row in surface
            if isinstance(row, dict) and row.get("api")
        }
        return len(keys)
    units = info.get("unit_surface") or info.get("classes") or info.get("key_classes") or []
    return sum(
        _public_api_count(unit)
        for unit in units
        if isinstance(unit, dict) and not _is_test_unit(unit)
    )


def _inventory_stats(inventory: dict) -> dict:
    packages = inventory.get("packages") if isinstance(inventory, dict) else {}
    packages = packages if isinstance(packages, dict) else {}
    clean = {
        str(name): info
        for name, info in packages.items()
        if isinstance(info, dict) and not _is_test_package(str(name), str(info.get("path") or ""))
    }
    tests = inventory.get("test_totals") if isinstance(inventory, dict) else {}
    tests = tests if isinstance(tests, dict) else {}
    return {
        "packages": len(clean),
        "files": sum(int(info.get("files") or 0) for info in clean.values()),
        "lines": sum(int(info.get("lines") or 0) for info in clean.values()),
        "test_files": int(tests.get("files") or 0),
        "test_lines": int(tests.get("lines") or 0),
    }


def _profiles(inventory: dict) -> dict[str, dict]:
    packages = inventory.get("packages") if isinstance(inventory, dict) else {}
    packages = packages if isinstance(packages, dict) else {}
    clean = {str(name): info if isinstance(info, dict) else {} for name, info in packages.items()}
    profiles: dict[str, dict] = {}
    for name, info in clean.items():
        if _is_test_package(name, str(info.get("path") or "")):
            continue
        internal: list[dict] = []
        external: list[dict] = []
        for dep, count in (info.get("depends_on") or {}).items():
            if _is_test_dependency(str(dep)):
                continue
            target, resolved = _deps.resolve_dependency(str(dep), clean, exclude=name)
            if resolved and target != name:
                target_info = clean.get(target) or {}
                if _is_test_package(target, str(target_info.get("path") or "")):
                    continue
                internal.append({"target": target, "weight": int(count or 0)})
            elif target != name:
                external.append({"target": target, "weight": int(count or 0)})
        profiles[name] = {
            "internal_dependencies": internal,
            "external_dependencies": external,
        }
    return profiles


STAT_ROW_RE = re.compile(r"^\|\s*`?([^|`]+?)`?\s*\|")
FULL_TOTALS_RE = re.compile(r"全书共\s*(\d+)\s*个包、\s*([\d,]+)\s*个文件、\s*([\d,]+)\s*行实现")
# `本章覆盖 N 个包、M 行实现` is the covering claim; a scoped chapter reports the
# span of its selected units, so the optional `（…行…单元声明跨度）` clause marks it.
CHAPTER_COVER_RE = re.compile(r"(?<![\u4e00-\u9fff])本章覆盖\s*(\d+)\s*个包、\s*([\d,]+)\s*行实现")
# A scoped chapter states the implementation lines of its units, not the package total,
# and says so in the same sentence: those lines are already explained, so the package-total
# comparison does not apply to them.
SCOPED_SPAN_RE = re.compile(r"\d[\d,]*\s*行为(?:所选)?单元?的?(?:声明跨度|实现行)")
SECTION_REF_RE = re.compile(r"§\s*(\d+(?:\.\d+)*)")
# A fact-table row ends with one source coordinate; a `§` inside its quoted source
# text is an upstream comment reference, not a chapter section citation.
FACT_TABLE_ROW_RE = re.compile(r"^\|.*\|\s*`[A-Za-z0-9_./\\-]+\.[A-Za-z0-9_]+:\d+`\s*\|\s*$")
HEADING_NUMBER_RE = re.compile(r"^#{2,4}\s+(\d+(?:\.\d+)*)\s+", re.MULTILINE)
PKG_ROW_RE = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*([\d,]+)\s*\|\s*([\d,]+)\s*\|")
OVERVIEW_PKG_RE = re.compile(
    r"^\|\s*`([^`]+)`\s*\|\s*[^|]+\|\s*([\d,]+)\s*\|\s*([\d,]+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|"
)
UNIT_TABLE_HEADER_RE = re.compile(
    r"\|\s*(?:类型|函数)\s*\|\s*行数\s*\|\s*(?:公开方法|公开入口)\s*\|"
)
UNIT_ROW_RE = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*([\d,]+)\s*\|\s*(\d+)\s*\|\s*([^|]*)\|")


def _int(value: object) -> int:
    try:
        return int(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return 0


def _load_json(path: str) -> tuple[object, str | None]:
    if not os.path.isfile(path):
        return None, None
    try:
        return json.loads(_fsutil.read_text(path)), None
    except json.JSONDecodeError as exc:
        return None, f"{path}: {exc}"


def _chapter_rows() -> list[tuple[str, int, str]]:
    """(file name, chapter number, text) for every configured chapter present."""
    numbering = _config.chapter_numbering()
    out: list[tuple[str, int, str]] = []
    for path in _config.chapter_files(include_cover=False):
        name = os.path.basename(path)
        if not name.startswith("ch") or not os.path.isfile(path):
            continue
        numbers = numbering.get(name) or [0]
        try:
            number = int(numbers[0])
        except (TypeError, ValueError, IndexError):
            number = 0
        try:
            out.append((name, number, _fsutil.read_text(path)))
        except OSError:
            continue
    return out


def _chapter_packages() -> dict[str, list[str]]:
    mapping = _config.chapter_packages()
    return {str(name): [str(item) for item in values] for name, values in mapping.items()}


def _base_packages(selectors: list[str]) -> list[str]:
    seen: list[str] = []
    for selector in selectors:
        base = selector.split("@", 1)[0]
        if base not in seen:
            seen.append(base)
    return seen


def _unit_index(inventory: dict) -> dict[str, list[dict]]:
    return book_claims.unit_index(inventory)


def _table_rows(text: str, header_re: re.Pattern[str]) -> list[list[str]]:
    lines = text.splitlines()
    rows: list[list[str]] = []
    for index, line in enumerate(lines):
        if not header_re.search(line):
            continue
        cursor = index + 2
        while cursor < len(lines) and lines[cursor].strip().startswith("|"):
            cells = [cell.strip() for cell in lines[cursor].strip().strip("|").split("|")]
            rows.append(cells)
            cursor += 1
    return rows


def _add(violations: list[dict], code: str, file: str, message: str) -> None:
    violations.append({"code": code, "file": file, "message": message})


def _check_overview(inventory: dict, outline: object, violations: list[dict]) -> None:
    overview = outline.get("overview") if isinstance(outline, dict) else None
    if not isinstance(overview, dict):
        return
    stats = _inventory_stats(inventory)
    expected = {
        "package_count": stats["packages"],
        "total_files": stats["files"],
        "total_lines": stats["lines"],
    }
    for key, value in expected.items():
        if _int(overview.get(key)) != value:
            _add(
                violations,
                "overview-total",
                "state/outline.json",
                f"overview {key}={overview.get(key)} != inventory {value}",
            )
    profiles = _profiles(inventory)
    raw_overview_packages = overview.get("packages")
    packages: dict = raw_overview_packages if isinstance(raw_overview_packages, dict) else {}
    raw_inventory_packages = inventory.get("packages")
    inventory_packages: dict = (
        raw_inventory_packages if isinstance(raw_inventory_packages, dict) else {}
    )
    for name, row in packages.items():
        if isinstance(row, dict) and isinstance(inventory_packages.get(name), dict):
            _check_overview_package(name, row, inventory_packages[name], profiles, violations)


def _check_overview_package(
    name: str,
    row: dict,
    raw: dict,
    profiles: dict[str, dict],
    violations: list[dict],
) -> None:
    profile = profiles.get(name) or {}
    internal = len(profile.get("internal_dependencies") or [])
    external = len(profile.get("external_dependencies") or [])
    if len(row.get("internal_depends_on") or {}) != internal:
        _add(
            violations,
            "dependency-count",
            "state/outline.json",
            f"{name}: internal dependencies {len(row.get('internal_depends_on') or {})} != {internal}",
        )
    if len(row.get("external_depends_on") or {}) != external:
        _add(
            violations,
            "dependency-count",
            "state/outline.json",
            f"{name}: external dependencies {len(row.get('external_depends_on') or {})} != {external}",
        )
    for key, actual in (("files", _int(raw.get("files"))), ("lines", _int(raw.get("lines")))):
        if _int(row.get(key)) != actual:
            _add(
                violations,
                "package-stat",
                "state/outline.json",
                f"{name}: {key} {row.get(key)} != {actual}",
            )


def _expected_package_stats(
    name: str, inventory: dict, profiles: dict[str, dict]
) -> tuple[int, int, int, int] | None:
    packages = inventory.get("packages") if isinstance(inventory, dict) else {}
    raw = packages.get(name) if isinstance(packages, dict) else None
    if not isinstance(raw, dict):
        return None
    profile = profiles.get(name) or {}
    return (
        _int(raw.get("files")),
        _int(raw.get("lines")),
        len(profile.get("internal_dependencies") or []),
        len(profile.get("external_dependencies") or []),
    )


def _check_chapter_tables(
    text: str,
    chapter: str,
    inventory: dict,
    profiles: dict[str, dict],
    violations: list[dict],
) -> None:
    for cells in _table_rows(text, re.compile(r"^\|\s*包\s*\|\s*(?:文件数|分层)")):
        if not cells or len(cells) < 3:
            continue
        match = PKG_ROW_RE.match("| " + " | ".join(cells) + " |")
        if match:
            name = match.group(1)
            stats = _expected_package_stats(name, inventory, profiles)
            if stats is None:
                continue
            files, lines = stats[0], stats[1]
            if _int(match.group(2)) != files or _int(match.group(3)) != lines:
                _add(
                    violations,
                    "package-table",
                    chapter,
                    f"{name}: table files/lines {match.group(2)}/{match.group(3)} != {files}/{lines}",
                )
        _check_overview_row(
            "| " + " | ".join(cells) + " |", chapter, inventory, profiles, violations
        )
    units = _unit_index(inventory)
    for cells in _table_rows(text, UNIT_TABLE_HEADER_RE):
        if len(cells) < 3:
            continue
        match = UNIT_ROW_RE.match("| " + " | ".join(cells) + " |")
        if not match:
            continue
        name = match.group(1)
        candidates = units.get(name) or []
        if not candidates:
            continue
        methods = _int(match.group(3))
        expected = {_public_api_count(unit) for unit in candidates}
        if methods not in expected:
            _add(
                violations,
                "unit-public-count",
                chapter,
                f"{name}: public entries {methods} != inventory {sorted(expected)}",
            )
    _check_unit_table_order(text, chapter, violations)


def _check_unit_table_order(text: str, chapter: str, violations: list[dict]) -> None:
    """A table presented as scale-ordered must have non-increasing line counts."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not UNIT_TABLE_HEADER_RE.search(line):
            continue
        counts: list[int] = []
        cursor = index + 2
        while cursor < len(lines) and lines[cursor].strip().startswith("|"):
            cells = [cell.strip() for cell in lines[cursor].strip().strip("|").split("|")]
            if len(cells) >= 2:
                counts.append(_int(cells[1]))
            cursor += 1
        if any(right > left for left, right in zip(counts, counts[1:], strict=False)):
            _add(
                violations,
                "table-order",
                chapter,
                "unit table is not ordered by lines descending: " + str(counts),
            )


def _check_overview_row(
    line: str,
    chapter: str,
    inventory: dict,
    profiles: dict[str, dict],
    violations: list[dict],
) -> None:
    match = OVERVIEW_PKG_RE.match(line)
    if not match:
        return
    name = match.group(1)
    stats = _expected_package_stats(name, inventory, profiles)
    if stats is None:
        return
    files, lines, internal, external = stats
    stated = tuple(_int(match.group(index)) for index in (2, 3, 4, 5))
    if stated != (files, lines, internal, external):
        _add(
            violations,
            "overview-table",
            chapter,
            f"{name}: overview row disagrees with inventory counts",
        )


def _chapter_owned_package(chapter: str) -> str | None:
    mapping = _chapter_packages()
    for name, selectors in mapping.items():
        if name != chapter:
            continue
        bases = _base_packages(selectors)
        if len(bases) == 1:
            return bases[0]
    return None


def _check_chapter_prose(
    text: str,
    chapter: str,
    number: int,
    inventory: dict,
    profiles: dict[str, dict],
    violations: list[dict],
    headings_by_number: dict[int, set[str]] | None = None,
    all_headings: set[str] | None = None,
) -> None:
    stats = _inventory_stats(inventory)
    match = FULL_TOTALS_RE.search(text)
    if match:
        stated = (_int(match.group(1)), _int(match.group(2)), _int(match.group(3)))
        expected = (stats["packages"], stats["files"], stats["lines"])
        if stated != expected:
            _add(
                violations,
                "global-total",
                chapter,
                f"book totals {stated} != inventory {expected}",
            )
    cover = CHAPTER_COVER_RE.search(text)
    owned = _chapter_owned_package(chapter)
    if cover and owned:
        packages = inventory.get("packages") if isinstance(inventory.get("packages"), dict) else {}
        if isinstance(packages, dict) and isinstance(packages.get(owned), dict):
            raw = packages[owned]
            # A scoped chapter states its units' declaration span, not the package total:
            # the next clause names that span explicitly, so compare against it.
            declared = _int(raw.get("selected_lines")) or _int(raw.get("lines"))
            scoped_span = bool(SCOPED_SPAN_RE.search(text))
            if not scoped_span and (_int(cover.group(1)), _int(cover.group(2))) != (1, declared):
                _add(
                    violations,
                    "chapter-cover",
                    chapter,
                    f"chapter cover counts {cover.group(1)}/{cover.group(2)} != 1/{raw.get('lines')}",
                )
    _check_dependency_prose(text, chapter, owned, profiles, violations)
    prose = _cross_ref_prose(text)
    headings = set(HEADING_NUMBER_RE.findall(text))
    by_number = headings_by_number or {}
    for match in re.finditer(r"§\s*(\d+(?:\.\d+)*)", prose):
        ref = match.group(1)
        context = prose[max(0, match.start() - 48) : match.start()]
        mentioned = re.findall(r"第\s*(\d+)\s*章", context)
        target = int(mentioned[-1]) if mentioned else number
        target_headings = by_number.get(target, headings)
        if target_headings and ref not in target_headings and ref not in (all_headings or set()):
            _add(
                violations,
                "section-ref",
                chapter,
                f"§{ref} does not name a section heading in chapter {target}",
            )
    _check_path_contradiction(text, prose, chapter, violations)
    _check_generated_fragments(text, chapter, violations)
    _check_rank_claims(text, chapter, inventory, violations)
    _check_cross_index(text, chapter, number, violations)


def _cross_ref_prose(text: str) -> str:
    """Chapter prose with code/quoted source material removed.

    A source comment may itself contain a `§` reference (for example `见 technical §9`),
    and `§` inside a code fence, an inline code span, a `「…」` quote or a fact-table row
    is source text rather than the book's own navigation. Mask those before reading
    `§N.M` references so a quoted comment cannot fail the section-reference check.
    """
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"<!--\s*generated:[^>]*-->.*?<!--\s*/generated\s*-->", "", text, flags=re.S)
    text = re.sub(r"「[^」]*」", "", text, flags=re.S)
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("|") and FACT_TABLE_ROW_RE.match(line.strip()):
            continue
        if any(marker in line for marker in ("不变量", "注释一项", "约束侧", "失败入口", "示例 `")):
            continue
        cleaned = re.sub(r"`[^`\n]*`", "", line)
        lines.append(re.sub(r"「[^」]*」", "", cleaned))
    return "\n".join(lines)


def _check_dependency_prose(
    text: str,
    chapter: str,
    owned: str | None,
    profiles: dict[str, dict],
    violations: list[dict],
) -> None:
    profile = profiles.get(owned) if owned else None
    if not isinstance(profile, dict):
        return
    internal = len(profile.get("internal_dependencies") or [])
    external = len(profile.get("external_dependencies") or [])
    patterns = (
        (re.compile(r"项目内依赖\s*(\d+)\s*个"), internal, "internal"),
        (re.compile(r"项目内依赖为\s*(\d+)\s*个"), internal, "internal"),
        (re.compile(r"标准库/第三方导入\s*(\d+)\s*个"), external, "external"),
        (re.compile(r"外部/标准库导入为\s*(\d+)\s*个"), external, "external"),
        (re.compile(r"外部/标准库导入有\s*(\d+)\s*个"), external, "external"),
        (re.compile(r"外部依赖\s*(\d+)\s*条"), external, "external"),
    )
    for pattern, expected, label in patterns:
        for found in pattern.finditer(text):
            if _int(found.group(1)) != expected:
                _add(
                    violations,
                    "dependency-prose",
                    chapter,
                    f"{label} dependency prose {found.group(1)} != {expected}",
                )
                break


def _check_path_contradiction(text: str, prose: str, chapter: str, violations: list[dict]) -> None:
    heading = re.search(r"^#{2,4}\s+\d+(?:\.\d+)*\s+调用路径", text, re.MULTILINE)
    if heading:
        tail = text[heading.end() :]
        next_heading = re.search(r"^#{1,4}\s", tail, re.MULTILINE)
        section = tail[: next_heading.start()] if next_heading else tail
        resolved = any(
            ("→" in line or "->" in line) and "静态解析中断" not in line
            for line in section.splitlines()
        )
        if resolved and re.search(r"未记录(?:到)?生产调用路径", prose):
            _add(
                violations,
                "path-contradiction",
                chapter,
                "prose says no production call path was recorded while a path table exists",
            )
    if "未记录到类型间调用边" in text and "调用路径" in text:
        _add(
            violations,
            "edge-contradiction",
            chapter,
            "figure claims no cross-type call edge while the chapter carries call paths",
        )


MAX_FILE_RE = re.compile(r"最大文件\s*`([^`]+)`\s*(?:为|有)\s*([\d,]+)\s*行")
MAX_UNIT_RE = re.compile(r"最大(?:的)?类型\s*`?([A-Za-z_]\w*)`?")


def _check_rank_claims(text: str, chapter: str, inventory: dict, violations: list[dict]) -> None:
    """Check explicit largest-file/unit claims against the owned package's inventory."""
    owned = _chapter_owned_package(chapter)
    packages = inventory.get("packages") if isinstance(inventory, dict) else {}
    raw = packages.get(owned) if owned and isinstance(packages, dict) else None
    if not isinstance(raw, dict):
        return
    file_lines = raw.get("file_lines") if isinstance(raw.get("file_lines"), dict) else {}
    if file_lines:
        best = max(file_lines.items(), key=lambda item: (int(item[1] or 0), str(item[0])))
        for match in MAX_FILE_RE.finditer(text):
            claimed = match.group(1).split("/")[-1]
            count = _int(match.group(2))
            if claimed != best[0].split("/")[-1] or count != int(best[1] or 0):
                _add(
                    violations,
                    "fact-claim",
                    chapter,
                    f"largest file claim {claimed}/{count} != {best[0]}/{best[1]}",
                )
    for match in MAX_UNIT_RE.finditer(text):
        claimed = match.group(1)
        units = [
            row
            for row in (raw.get("classes") or raw.get("key_classes") or [])
            if isinstance(row, dict) and row.get("name")
        ]
        if not units:
            continue
        best_unit = max(units, key=lambda row: (int(row.get("lines") or 0), str(row.get("name"))))
        if claimed != str(best_unit.get("name")):
            _add(
                violations,
                "fact-claim",
                chapter,
                f"largest type claim {claimed} != {best_unit.get('name')}",
            )


def _check_generated_fragments(text: str, chapter: str, violations: list[dict]) -> None:
    """Catch degraded template prose, empty headings/labels and half explanations."""
    raw_body = _mdutil.strip_fences(text)
    body = re.sub(r"`[^`\n]*`", "", raw_body)
    for pattern in BOILERPLATE_PATTERNS:
        match = re.search(pattern, body)
        if match:
            _add(
                violations,
                "boilerplate-prose",
                chapter,
                f"generic template sentence: {match.group(0)}",
            )
            break
    _check_empty_headings(text, chapter, violations)
    _check_empty_sections(text, chapter, violations)
    _check_duplicate_tables(text, chapter, violations)
    token = re.search(r"\{\{[a-z_]+\}\}", text)
    if token:
        _add(
            violations,
            "unreplaced-placeholder",
            chapter,
            f"unreplaced template placeholder {token.group(0)}",
        )
    if "：—" in body or ": —" in body:
        _add(violations, "placeholder-dash", chapter, "placeholder `：—` left in prose")
    cleanup = UNIVERSAL_CLEANUP_RE.search(body)
    if cleanup:
        _add(
            violations,
            "unproven-cleanup-claim",
            chapter,
            f"universal failure cleanup claim: {cleanup.group(0)}",
        )
    if re.search(r"(?m)^\s*\d+\.\s*$", body):
        _add(violations, "empty-item", chapter, "numbered checklist item has no text")
    _check_paragraph_fragments(raw_body, chapter, violations)
    _check_half_explanations(body.splitlines(), chapter, violations)
    for item in [
        *consistency_checks.template_field_slot_violations(chapter, raw_body),
        *consistency_checks.ragged_table_violations(chapter, raw_body),
    ]:
        _add(violations, item["code"], item["file"], item["message"])


def _flush_paragraph(paragraphs: list[str], chapter: str, violations: list[dict]) -> bool:
    if not paragraphs:
        return False
    joined = " ".join(paragraphs)
    paragraphs.clear()
    for sentence in re.split(r"(?<=[。！？])", joined):
        piece = sentence.strip()
        if not piece:
            continue
        fragment = _prose_rules.sentence_fragment_code(piece)
        if fragment == "action":
            _add(violations, "truncated-sentence", chapter, f"半句截断：{piece[:60]}")
            return True
        if fragment == "subjectless":
            _add(violations, "truncated-sentence", chapter, f"无主语残句：{piece[:60]}")
            return True
    return False


def _check_paragraph_fragments(raw_body: str, chapter: str, violations: list[dict]) -> None:
    paragraphs: list[str] = []
    for raw_line in raw_body.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith(("#", "|", "<!--", ">", "```")):
            if _flush_paragraph(paragraphs, chapter, violations):
                return
            continue
        paragraphs.append(stripped)
    _flush_paragraph(paragraphs, chapter, violations)


def _check_half_explanations(lines: list[str], chapter: str, violations: list[dict]) -> None:
    for index, line in enumerate(lines):
        if not re.match(r"^\s*\*\*为什么\*\*\s*[:：]\s*$", line):
            continue
        following = lines[index + 1].strip() if index + 1 < len(lines) else ""
        if not following or following.startswith(("#", "- ", "* ", "**", "|", "```")):
            _add(violations, "half-explanation", chapter, "misconception has no 为什么 answer")
            break


def _check_empty_headings(text: str, chapter: str, violations: list[dict]) -> None:
    """A bold section label must be followed by content before the next label/heading."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not re.match(r"^\*\*[^*]+\*\*$", stripped):
            continue
        cursor = index + 1
        empty = True
        while cursor < len(lines):
            nxt = lines[cursor].strip()
            if not nxt:
                cursor += 1
                continue
            if re.match(r"^#{1,5}\s+\S", nxt) or re.match(r"^\*\*[^*]+\*\*$", nxt):
                break
            empty = False
            break
        if empty:
            _add(
                violations,
                "empty-heading",
                chapter,
                f"label has no content: {stripped[:60]}",
            )


def _check_empty_sections(text: str, chapter: str, violations: list[dict]) -> None:
    """A `##` heading must carry body content before the next heading/end."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not re.match(r"^##\s+\S", stripped):
            continue
        cursor = index + 1
        empty = True
        while cursor < len(lines):
            nxt = lines[cursor].strip()
            if not nxt or nxt.startswith("<!--"):
                cursor += 1
                continue
            match = re.match(r"^(#{1,6})\s+\S", nxt)
            if match:
                if len(match.group(1)) > 2:
                    empty = False
                break
            empty = False
            break
        if empty:
            _add(violations, "empty-section", chapter, f"section has no body: {stripped[:60]}")


def _check_duplicate_tables(text: str, chapter: str, violations: list[dict]) -> None:
    """The same rendered table body must not be printed twice in one chapter."""
    blocks: list[list[str]] = []
    current: list[str] = []
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            current.append(stripped)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    seen: dict[str, int] = {}
    for block in blocks:
        body = [row for row in block if not _mdutil.TABLE_SEP_RE.match(row)]
        if len(body) < 2:
            continue
        key = "\n".join(body)
        if key in seen:
            _add(
                violations,
                "duplicate-table",
                chapter,
                f"same table body printed twice (first at table #{seen[key] + 1})",
            )
            continue
        seen[key] = len(seen)


def _check_cross_index(text: str, chapter: str, number: int, violations: list[dict]) -> None:
    mapping = _chapter_packages()
    numbering = _config.chapter_numbering()
    owners: dict[str, list[int]] = {}
    for file_name, selectors in mapping.items():
        numbers = numbering.get(file_name) or [0]
        try:
            owner_number = int(numbers[0])
        except (TypeError, ValueError, IndexError):
            owner_number = 0
        for base in _base_packages(selectors):
            bucket = owners.setdefault(base, [])
            if owner_number not in bucket:
                bucket.append(owner_number)
    for line in text.splitlines():
        match = re.match(r"^\|\s*`([^`]+)`\s*\|\s*(.+?)\s*\|$", line)
        if not match:
            continue
        name, cell = match.group(1), match.group(2)
        if "第" not in cell or "章" not in cell:
            continue
        sharing = owners.get(name)
        if not sharing or len(sharing) < 2:
            continue
        referenced = {int(token) for token in re.findall(r"第(\d+)章", cell)}
        missing = [owner for owner in sharing if owner not in referenced]
        if missing:
            _add(
                violations,
                "cross-index-owner",
                chapter,
                f"{name} row omits owning chapter(s) {missing}",
            )


def _check_back_matter(inventory: dict, outline: object, violations: list[dict]) -> None:
    glossary_path = _config.glossary_path()
    index_path = _config.index_path()
    units = _unit_index(inventory)
    packages = inventory.get("packages") if isinstance(inventory, dict) else {}
    packages = packages if isinstance(packages, dict) else {}
    if os.path.isfile(glossary_path):
        text = _fsutil.read_text(glossary_path)
        book_claims.check_back_matter(text, "back/glossary.md", violations)
        for line in text.splitlines():
            match = re.match(r"^- \*\*([^*]+)\*\*：(.*)$", line)
            if not match:
                continue
            term, body = match.group(1).strip(), match.group(2)
            count_match = re.search(r"公开入口\s*(\d+)\s*个", body)
            if not count_match:
                continue
            stated = _int(count_match.group(1))
            known: set[int] = set()
            for unit in units.get(term) or []:
                known.add(_public_api_count(unit))
            if term in packages and isinstance(packages[term], dict):
                known.add(_package_public_entries(packages[term]))
            if isinstance(outline, dict):
                for entry in outline.get("chapters") or []:
                    if not isinstance(entry, dict):
                        continue
                    chapter_pkgs = entry.get("packages") or {}
                    if not isinstance(chapter_pkgs, dict) or term not in chapter_pkgs:
                        continue
                    if isinstance(chapter_pkgs[term], dict):
                        known.add(_package_public_entries(chapter_pkgs[term]))
            if known and stated not in known:
                _add(
                    violations,
                    "glossary-count",
                    "back/glossary.md",
                    f"{term}: public entry count {stated} not in {sorted(known)}",
                )
    if os.path.isfile(index_path):
        text = _fsutil.read_text(index_path)
        book_claims.check_back_matter(text, "back/index.md", violations)
        seen_terms: dict[str, set[str]] = {}
        for line in text.splitlines():
            match = re.match(r"^- ([^—]+?) —— (.+)$", line)
            if not match:
                continue
            term, refs = match.group(1).strip(), match.group(2)
            if term in seen_terms and refs in seen_terms[term]:
                _add(
                    violations,
                    "index-duplicate",
                    "back/index.md",
                    f"duplicate index entry {term} with refs {refs}",
                )
            seen_terms.setdefault(term, set()).add(refs)


def _check_diagrams(
    rows: list[tuple[str, int, str]], violations: list[dict], inventory: dict | None = None
) -> None:
    seen: dict[str, str] = {}
    roots = figurequality.diagram_source_roots(inventory or {})
    source_index = figurequality.diagram_source_index(roots)
    for chapter, section, context, generated in figurequality.diagram_blocks(rows):
        if generated:
            violations.extend(
                figurequality.diagram_block_violations(
                    chapter, section, context, roots, source_index
                )
            )
        key = "\n".join(line.strip() for line in section.splitlines() if line.strip())
        if len(key) < 80:
            continue
        if key in seen:
            _add(violations, "diagram-duplicate", chapter, f"图与 {seen[key]} 逐字重复")
        else:
            seen[key] = chapter


def build_report() -> tuple[dict, int]:
    """Read the book's inventory/outline/manuscript and return (report, exit code)."""
    inventory_path = _config.state_path("source-inventory.json")
    outline_path = _config.state_path("outline.json")
    inventory, error = _load_json(inventory_path)
    if error:
        raise _errors.ToolError(f"error: invalid inventory {error}", 2)
    if not isinstance(inventory, dict):
        return {
            "status": "no-inventory",
            "inventory": None,
            "violations": [],
            "counts": {"violations": 0},
        }, 0
    outline, outline_error = _load_json(outline_path)
    if outline_error:
        raise _errors.ToolError(f"error: invalid outline {outline_error}", 2)
    violations: list[dict] = []
    profiles = _profiles(inventory)
    _check_overview(inventory, outline, violations)
    rows = _chapter_rows()
    numbering = _config.chapter_numbering()
    headings_by_number: dict[int, set[str]] = {}
    for chapter, number, text in rows:
        found = set(HEADING_NUMBER_RE.findall(text))
        for value in numbering.get(chapter) or [number]:
            try:
                headings_by_number.setdefault(int(value), set()).update(found)
            except (TypeError, ValueError):
                continue
    all_headings = set().union(*headings_by_number.values()) if headings_by_number else set()
    for chapter, number, text in rows:
        _check_chapter_tables(text, chapter, inventory, profiles, violations)
        _check_chapter_prose(
            text,
            chapter,
            number,
            inventory,
            profiles,
            violations,
            headings_by_number,
            all_headings,
        )
    _check_diagrams(rows, violations, inventory)
    book_claims.check_chapter_claims(rows, inventory, outline, violations)
    _check_back_matter(inventory, outline, violations)
    report = {
        "status": "ok",
        "inventory": _config.state_path("source-inventory.json"),
        "outline": _config.state_path("outline.json") if os.path.isfile(outline_path) else None,
        "violations": violations,
        "counts": {"violations": len(violations)},
    }
    return report, 0 if not violations else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)
    report, code = build_report()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    elif report["status"] == "no-inventory":
        print("跨节一致性：没有 source inventory，跳过")
    elif code == 0:
        print("跨节一致性：章节、图表、术语表与索引的数字和引用一致")
    else:
        print(f"跨节一致性：发现 {len(report['violations'])} 处矛盾")
        for item in report["violations"][:40]:
            print(f"  - [{item['code']}] {item['file']}: {item['message']}")
    return code


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
