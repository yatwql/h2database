#!/usr/bin/env python3
"""Report content coverage gaps and duplicate source excerpts for any book.

This is a read-only planning aid: it turns `source_coverage`'s matrix into a
package/chapter priority list and locates repeated fenced excerpts. It names no
book, repository or language; all names come from the book's state and config.

Usage:
  python audit/content_gaps.py
  python audit/content_gaps.py --json
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit import source_coverage
from lib import _config, _errors, _fsutil


def _load_json(path: str) -> dict:
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _chapter_packages(outline: dict) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = {}
    for chapter in outline.get("chapters") or []:
        if not isinstance(chapter, dict):
            continue
        name = str(chapter.get("file") or "")
        if not name:
            continue
        packages = chapter.get("packages")
        if not isinstance(packages, dict):
            continue
        for package in packages:
            mapping.setdefault(str(package), []).append(name)
    return {key: sorted(set(value)) for key, value in mapping.items()}


def _duplicate_blocks() -> list[dict]:
    """Fenced blocks repeated across the configured chapters, with locations."""
    seen: dict[str, list[dict]] = {}
    for path in _config.chapter_files(include_cover=False):
        if not os.path.isfile(path):
            continue
        name = os.path.basename(path)
        lines = _fsutil.read_lines(path)
        index = 0
        while index < len(lines):
            if not lines[index].lstrip().startswith("```"):
                index += 1
                continue
            start = index + 1
            index += 1
            body: list[str] = []
            while index < len(lines) and not lines[index].lstrip().startswith("```"):
                body.append(lines[index])
                index += 1
            end = index + 1
            index += 1
            text = "\n".join(body).strip("\n")
            if not text.strip():
                continue
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            seen.setdefault(digest, []).append(
                {"file": name, "start": start, "end": end, "chars": len(text)}
            )
    rows: list[dict] = []
    for digest, locations in seen.items():
        if len(locations) > 1:
            rows.append({"digest": digest[:12], "locations": locations})
    return sorted(rows, key=lambda row: (-len(row["locations"]), row["digest"]))


def build_report() -> dict:
    """Aggregate missing coverage by package/chapter plus duplicate excerpt locations."""
    coverage, _code = source_coverage.build_report()
    inventory = _load_json(_config.state_path("source-inventory.json"))
    outline = _load_json(_config.state_path("outline.json"))
    chapters = _chapter_packages(outline)
    raw_packages = inventory.get("packages")
    packages: dict = raw_packages if isinstance(raw_packages, dict) else {}
    missing_packages = set((coverage.get("missing") or {}).get("packages") or [])
    missing_units = collections.Counter(
        str(item).split("@", 1)[0] for item in (coverage.get("missing") or {}).get("units") or []
    )
    missing_apis = collections.Counter(
        str(item).split("@", 1)[0] for item in (coverage.get("missing") or {}).get("apis") or []
    )
    rows: list[dict] = []
    for name, raw in packages.items():
        info = raw if isinstance(raw, dict) else {}
        units = int(missing_units.get(str(name), 0))
        apis = int(missing_apis.get(str(name), 0))
        lines = int(info.get("lines") or 0)
        rows.append(
            {
                "package": str(name),
                "lines": lines,
                "files": int(info.get("files") or 0),
                "chapters": chapters.get(str(name), []),
                "missing_package": str(name) in missing_packages,
                "missing_units": units,
                "missing_apis": apis,
                "priority": apis * 100 + units * 10 + lines // 100,
            }
        )
    rows.sort(key=lambda row: (-int(row["priority"]), row["package"]))
    by_chapter: dict[str, dict[str, int]] = {}
    for row in rows:
        if not (row["missing_package"] or row["missing_units"] or row["missing_apis"]):
            continue
        keys = row["chapters"] or ["<unassigned>"]
        for key in keys:
            bucket = by_chapter.setdefault(key, {"packages": 0, "units": 0, "apis": 0})
            bucket["packages"] += int(bool(row["missing_package"]))
            bucket["units"] += int(row["missing_units"])
            bucket["apis"] += int(row["missing_apis"])
    summary = dict(coverage.get("summary") or {})
    return {
        "summary": summary,
        "packages": rows,
        "by_chapter": dict(sorted(by_chapter.items(), key=lambda item: -sum(item[1].values()))),
        "duplicate_excerpts": _duplicate_blocks(),
        "baseline": {
            "inventory": _config.state_path("source-inventory.json"),
            "outline": _config.state_path("outline.json"),
        },
    }


def _print_text(report: dict) -> None:
    summary = report["summary"]
    print(
        "内容缺口报告：包缺口 "
        f"{summary.get('missing_packages', 0)}/{summary.get('packages', 0)}，"
        f"单元缺口 {summary.get('missing_units', 0)}/{summary.get('units', 0)}，"
        f"API 缺口 {summary.get('missing_apis', 0)}/{summary.get('apis', 0)}"
    )
    print("按章节归属（包/单元/API 缺口）：")
    for chapter, counts in report["by_chapter"].items():
        print(
            f"  {chapter}: packages={counts['packages']} "
            f"units={counts['units']} apis={counts['apis']}"
        )
    print("高优先包（前 15）：")
    for row in report["packages"][:15]:
        print(
            f"  {row['package']} priority={row['priority']} lines={row['lines']} "
            f"missing_units={row['missing_units']} missing_apis={row['missing_apis']} "
            f"chapters={','.join(row['chapters']) or '-'}"
        )
    duplicates = report["duplicate_excerpts"]
    print(f"重复源码摘录：{len(duplicates)} 组")
    for row in duplicates[:10]:
        places = ", ".join(
            f"{loc['file']}:{loc['start']}-{loc['end']}" for loc in row["locations"]
        )
        print(f"  {row['digest']} -> {places}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--json", action="store_true", help="print structured JSON")
    args = parser.parse_args(argv)
    report = build_report()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_text(report)
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main))
