#!/usr/bin/env python3
"""Deterministic 0-100 book quality score from existing reports and the manuscript.

The score combines five readings that already have owners in the audit layer, so it
adds no second threshold of its own:

  coverage     source-coverage matrix completeness (packages, substantive units,
               key APIs mapped and evidenced), when a source inventory exists
  crossrefs    cross-reference resolution and the configured density floor
  placeholders placeholder drawing fences reported by `audit/placeholders.py`
  contamination test-file paths, test packages and test-unit selectors in prose
  depth        declared chapters present and their average non-blank line count
               against the book's configured `chapter_lines` floor

A book with no manuscript yields `no-manuscript` and score 0; a book with no source
inventory is scored on the remaining readings and says coverage was unavailable.
No book, repository or language vocabulary is spelled here.

Usage:
  python audit/book_score.py
  python audit/book_score.py --json

Exit codes: 0 the report was produced (the score is a reading, not a verdict),
2 invalid inventory JSON or usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit import book_quality, crossrefs, placeholders, source_coverage
from lib import _config, _errors, _fsutil, _mdutil

WEIGHTS = {
    "coverage": 40.0,
    "crossrefs": 20.0,
    "placeholders": 15.0,
    "contamination": 15.0,
    "depth": 10.0,
}
TEST_PATH_RE = re.compile(
    r"(?<![\w./-])("
    r"(?:[\w.-]+/)*(?:tests?|__tests__|spec)/[\w./-]+"
    r"|test_[A-Za-z0-9_]+"
    r"|[A-Za-z0-9_]+_test\.[A-Za-z0-9]+"
    r"|[A-Za-z0-9_]+\.(?:test|spec)\.(?:js|jsx|ts|tsx|mjs|cjs|py|java|kt|kts|go|rs|c|cc|cpp|cs|rb|php|swift|scala)"
    r"|[A-Za-z0-9_]+_spec\.[A-Za-z0-9]+"
    r")"
)
CONTAMINATION_STEP = 0.25
# Bare auxiliary directory names are ordinary English words in prose/URLs (`docs.python.org`);
# only qualified package names or real test names prove an auxiliary package leaked in.
AMBIGUOUS_AUXILIARY = frozenset(
    {
        "docs",
        "doc",
        "scripts",
        "script",
        "examples",
        "spec",
        "fixtures",
        "fixture",
        "demo",
        "demos",
        "samples",
        "benchmark",
        "benchmarks",
    }
)


def _has_token(text: str, token: str) -> bool:
    if not token:
        return False
    return source_coverage._has_token(text, token)


def _is_test_path(path: str) -> bool:
    """Whether a path names test code, using the shared path/filename classification.

    A production module whose name merely begins with `test_` (a test runner or a
    coverage report collector) lives under its package tree and is not test code; test
    files are recognised by directory segments and test suffixes instead.
    """
    text = str(path or "").replace("\\", "/")
    return source_coverage._is_test_unit({"file": os.path.basename(text), "rel": text})


def _chapters() -> list[tuple[str, str]]:
    """(file name, text) for configured chapters present on disk."""
    found: list[tuple[str, str]] = []
    for path in _config.chapter_files(include_cover=False):
        if not os.path.isfile(path):
            continue
        try:
            text = _fsutil.read_text(path)
        except OSError:
            continue
        if text.strip():
            found.append((os.path.basename(path), text))
    return found


def _inventory_packages() -> dict:
    path = _config.state_path("source-inventory.json")
    if not os.path.isfile(path):
        return {}
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError):
        return {}
    packages = payload.get("packages") if isinstance(payload, dict) else None
    return packages if isinstance(packages, dict) else {}


def _coverage_component() -> dict:
    report, _code = source_coverage.build_report()
    maximum = WEIGHTS["coverage"]
    if report.get("status") != "ok":
        return {
            "score": 0.0,
            "max": maximum,
            "available": False,
            "reason": report.get("status"),
        }
    summary = report["summary"]
    total = summary["packages"] + summary["units"] + summary["apis"]
    missing = summary["missing_packages"] + summary["missing_units"] + summary["missing_apis"]
    complete = max(0, total - missing)
    ratio = 1.0 if total == 0 else complete / total
    return {
        "score": maximum * ratio,
        "max": maximum,
        "available": True,
        "total": total,
        "complete": complete,
        "missing": missing,
        "packages": report["counts"]["packages"],
        "units": report["counts"]["units"],
        "apis": report["counts"]["apis"],
    }


def _crossrefs_component(chapters: list[tuple[str, str]]) -> dict:
    maximum = WEIGHTS["crossrefs"]
    titles = crossrefs.chapter_titles()
    references = crossrefs.references()
    errors = [
        {"file": name, "target": target, "title": title}
        for name, target, title in references
        if target not in titles or titles[target][0] != title
    ]
    minimum = int(_config.THRESHOLDS.get("chapters_min_cross_refs", 2))
    blocks, _unattributed = crossrefs.chapter_blocks()
    counts: dict[int, int] = {}
    for number, _name, text in blocks:
        counts[number] = counts.get(number, 0) + len(crossrefs.REF_RE.findall(text))
    if counts:
        thin = sorted(number for number, count in counts.items() if count < minimum)
        density = 1.0 - len(thin) / len(counts)
    elif minimum > 0 and chapters:
        thin = [0]
        density = 0.0
    else:
        thin = []
        density = 1.0
    resolution = 1.0 if not references else 1.0 - len(errors) / len(references)
    return {
        "score": maximum * (0.6 * resolution + 0.4 * density),
        "max": maximum,
        "references": len(references),
        "errors": errors,
        "minimum": minimum,
        "thin_chapters": thin,
        "chapters": len(counts) or len(chapters),
    }


def _placeholders_component(chapters: list[tuple[str, str]]) -> dict:
    maximum = WEIGHTS["placeholders"]
    found = placeholders.scan()
    count = len(found)
    total_chapters = max(1, len(chapters))
    ratio = max(0.0, 1.0 - count / total_chapters)
    return {
        "score": maximum * ratio,
        "max": maximum,
        "count": count,
        "files": sorted({placeholders.manuscript_rel(item.file) for item in found}),
    }


def _production_names(packages: dict) -> set[str]:
    """Unit and API names declared by production packages."""
    names: set[str] = set()
    for package, info in packages.items():
        source = info if isinstance(info, dict) else {}
        if source_coverage._is_test_package(str(package), str(source.get("path") or "")):
            continue
        for unit in source_coverage._units_of(source):
            if source_coverage._is_test_unit(unit):
                continue
            name = str(unit.get("name") or "")
            if name:
                names.add(name)
            names.update(str(api) for api in unit.get("api") or [] if api)
    return names


def _production_files(packages: dict) -> tuple[set[str], set[str]]:
    """Production file paths and basenames/stems, for legitimising `test_*` modules."""
    paths: set[str] = set()
    names: set[str] = set()
    for package, info in packages.items():
        source = info if isinstance(info, dict) else {}
        if source_coverage._is_test_package(str(package), str(source.get("path") or "")):
            continue
        for unit in source_coverage._units_of(source):
            if source_coverage._is_test_unit(unit):
                continue
            for key in ("rel", "file"):
                value = str(unit.get(key) or "").replace("\\", "/").strip()
                if not value:
                    continue
                base = os.path.basename(value)
                paths.add(value)
                names.add(base)
                names.add(os.path.splitext(base)[0])
    return paths, names


def _prose_text(text: str) -> str:
    """Chapter text outside fenced code, where quoted source is not prose."""
    lines = str(text or "").splitlines()
    mask = _mdutil.fence_mask(lines)
    return "\n".join(line for line, fenced in zip(lines, mask, strict=True) if not fenced)


def _test_contamination(text: str, packages: dict) -> list[str]:
    findings: set[str] = set()
    text = _prose_text(text)
    tokens = source_coverage.TokenIndex(text)
    production_names = _production_names(packages)
    production_paths, production_files = _production_files(packages)
    for match in TEST_PATH_RE.finditer(text):
        value = match.group(1).replace("\\", "/")
        if value in production_paths or value in production_files:
            continue
        if os.path.basename(value.rstrip("/")) in production_files:
            continue
        bare = "/" not in value and "." not in value
        # A production unit legitimately named `test_*` is not leaked test code.
        if bare and value in production_names:
            continue
        findings.add(value)
    try:
        suffixes = tuple(_config.current().source_suffixes())
    except Exception:
        suffixes = ()
    if suffixes:
        for match in _mdutil.source_span_re(suffixes).finditer(text):
            path = str(match.group("path") or "").replace("\\", "/")
            if path in production_paths or os.path.basename(path) in production_files:
                continue
            if _is_test_path(path):
                findings.add(path)
    for package, info in packages.items():
        package = str(package)
        source = info if isinstance(info, dict) else {}
        if not tokens.has_token(package):
            # A selector `package@unit` carries the package prefix, so neither the
            # package nor any of its units can appear without the package token.
            continue
        if source_coverage._is_test_package(package, str(source.get("path") or "")):
            name_auxiliary = source_coverage._is_test_package(package)
            if name_auxiliary and package.strip().lower() not in AMBIGUOUS_AUXILIARY:
                findings.add(package)
        for unit in source_coverage._units_of(source):
            if not source_coverage._is_test_unit(unit):
                continue
            name = str(unit.get("name") or "")
            if name and tokens.has_token(f"{package}@{name}"):
                findings.add(f"{package}@{name}")
    return sorted(findings)


def _contamination_component(chapters: list[tuple[str, str]], packages: dict) -> dict:
    maximum = WEIGHTS["contamination"]
    text = "\n".join(body for _name, body in chapters)
    findings = _test_contamination(text, packages)
    ratio = max(0.0, 1.0 - CONTAMINATION_STEP * len(findings))
    return {
        "score": maximum * ratio,
        "max": maximum,
        "count": len(findings),
        "findings": findings,
    }


def _depth_component(chapters: list[tuple[str, str]]) -> dict:
    maximum = WEIGHTS["depth"]
    declared = _config.chapter_files(include_cover=False)
    declared_count = len(declared) or len(chapters)
    present_ratio = len(chapters) / max(1, declared_count)
    line_counts = [len([line for line in body.split("\n") if line.strip()]) for _, body in chapters]
    average_lines = sum(line_counts) / len(line_counts) if line_counts else 0.0
    floor, _ceiling, _declared = book_quality.chapter_lines_band()
    target = max(1, floor)
    depth_ratio = min(1.0, average_lines / target)
    score = maximum * (0.4 * present_ratio + 0.6 * depth_ratio)
    return {
        "score": score,
        "max": maximum,
        "declared": declared_count,
        "present": len(chapters),
        "average_lines": round(average_lines, 1),
        "target_lines": target,
    }


def _empty_report(status: str, reason: str) -> dict:
    components = {key: {"score": 0.0, "max": maximum} for key, maximum in WEIGHTS.items()}
    return {
        "status": status,
        "score": 0.0,
        "components": components,
        "findings": [reason],
    }


def score() -> dict:
    """Compute the deterministic book score for the configured book."""
    chapters = _chapters()
    if not chapters:
        return _empty_report("no-manuscript", "没有可评分的手稿章节")
    packages = _inventory_packages()
    components = {
        "coverage": _coverage_component(),
        "crossrefs": _crossrefs_component(chapters),
        "placeholders": _placeholders_component(chapters),
        "contamination": _contamination_component(chapters, packages),
        "depth": _depth_component(chapters),
    }
    total = sum(float(component["score"]) for component in components.values())
    findings: list[str] = []
    if not components["coverage"].get("available"):
        findings.append("没有 source inventory：覆盖分按不可用计 0")
    for item in components["crossrefs"]["errors"][:5]:
        findings.append(f"跨章引用失效：{item['file']} -> 第{item['target']}章《{item['title']}》")
    if components["placeholders"]["count"]:
        findings.append(f"空壳图 {components['placeholders']['count']} 处")
    if components["contamination"]["count"]:
        findings.append(f"测试污染 {components['contamination']['count']} 处")
    return {
        "status": "ok",
        "score": round(max(0.0, min(100.0, total)), 1),
        "components": components,
        "findings": findings,
    }


def _print_text(report: dict) -> None:
    if report["status"] == "no-manuscript":
        print(f"书籍质量评分：0.0 / 100（{report['findings'][0]}）")
        return
    print(f"书籍质量评分：{report['score']:.1f} / 100")
    labels = {
        "coverage": "覆盖",
        "crossrefs": "跨章引用",
        "placeholders": "空壳图",
        "contamination": "测试污染",
        "depth": "章节深度",
    }
    for key, label in labels.items():
        component = report["components"][key]
        print(f"  {label:<8} {float(component['score']):5.1f} / {float(component['max']):.0f}")
    if report["findings"]:
        print("读数：")
        for line in report["findings"]:
            print(f"  - {line}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 report produced, 2 invalid inventory or usage error",
    )
    parser.add_argument("--json", action="store_true", help="print the score report as JSON")
    args = parser.parse_args(argv)

    report = score()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_text(report)
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
