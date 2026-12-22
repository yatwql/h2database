#!/usr/bin/env python3
"""Maintain a compact public-type coordinate index in each chapter.

Each chapter declares its packages in `[chapters.packages]`. For every substantive
public unit in those packages this script appends one table row with the unit's
name and its exact source span, so readers can jump to the type definition and the
coverage matrix can verify the unit and its API declarations. It lists types, not
API dumps, and keeps the block marked so re-runs stay idempotent.

Usage:
  BOOK_ROOT=books/<slug> python ingest/type_index.py [--dry-run] [--json]

Exit codes: 0 written (or would be), 2 missing inventory or usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import source_model
from lib import _config, _errors, _fsutil, _sourceclass

START_MARK = "<!-- type-index:start -->"
END_MARK = "<!-- type-index:end -->"


def _inventory() -> dict:
    path = _config.state_path("source-inventory.json")
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError) as exc:
        raise _errors.ToolError(f"error: cannot read inventory {path}: {exc}", 2) from exc
    if not isinstance(payload, dict):
        raise _errors.ToolError(f"error: inventory must be an object: {path}", 2)
    return payload


def _units(info: dict) -> list[dict]:
    rows = info.get("classes")
    if rows is None:
        rows = info.get("key_classes")
    return [row for row in (rows or []) if isinstance(row, dict) and row.get("name")]


def _is_test_package(name: str, path: str = "") -> bool:
    return _sourceclass.is_nonproduction_package(name, path)


def _public_units(package: str, info: dict) -> list[dict]:
    if _is_test_package(package, str(info.get("path") or "")):
        return []
    out: list[dict] = []
    for unit in _units(info):
        if source_model.is_test_unit(unit) or source_model.unit_kind(unit) == "const":
            continue
        if "public" in unit and not unit.get("public"):
            continue
        out.append(unit)
    return out


def _span(unit: dict) -> str:
    rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    rel = os.path.basename(rel) if rel else rel
    if not rel:
        return ""
    try:
        line = int(unit.get("line") or 0)
    except (TypeError, ValueError):
        line = 0
    try:
        count = int(unit.get("lines") or 0)
    except (TypeError, ValueError):
        count = 0
    if line > 0 and count > 0:
        return f"`{rel}:{line}-{line + count - 1}`"
    if line > 0:
        return f"`{rel}:{line}`"
    return f"`{rel}`"


def _paragraphs(rows: list[tuple[str, str, str]]) -> str:
    grouped: dict[str, list[str]] = {}
    for package, name, span in rows:
        label = f"`{name}`" + (f"（{span}）" if span else "")
        grouped.setdefault(package, []).append(label)
    return "\n".join(
        f"- `{package}`：" + "、".join(items) for package, items in sorted(grouped.items())
    )


def render_block(rows: list[tuple[str, str, str]]) -> str:
    if not rows:
        return ""
    body = [
        START_MARK,
        "本章公开类型的源码范围索引：",
        "",
        _paragraphs(rows),
        END_MARK,
    ]
    return "\n".join(body) + "\n"


def _split(text: str) -> tuple[str, str]:
    start = text.find(START_MARK)
    end = text.find(END_MARK)
    if start >= 0 and end > start:
        return text[:start], text[end + len(END_MARK) :]
    return text, ""


def merge(text: str, block: str) -> str:
    before, after = _split(text)
    if not block:
        if START_MARK in text and END_MARK in text:
            prefix = before.rstrip("\n")
            suffix = after.lstrip("\n")
            out = prefix if prefix else ""
            if suffix:
                out = f"{out}\n\n{suffix.rstrip()}\n" if out else suffix.rstrip() + "\n"
            return out
        return text
    if START_MARK in text and END_MARK in text:
        prefix = before.rstrip("\n")
        suffix = after.lstrip("\n")
        out = f"{prefix}\n\n{block.rstrip()}\n" if prefix else block
        if suffix:
            out = out.rstrip("\n") + "\n\n" + suffix.rstrip("\n") + "\n"
        return out
    base = text.rstrip("\n")
    return f"{base}\n\n{block}" if base else block


def _mentioned(text: str, token: str) -> bool:
    return bool(token) and bool(
        re.search(rf"(?<![A-Za-z0-9_$]){re.escape(token)}(?![A-Za-z0-9_$])", text)
    )


def _apis_mentioned(unit: dict, text: str) -> bool:
    name = str(unit.get("name") or "")
    raw_lines = unit.get("api_lines")
    lines: dict = raw_lines if isinstance(raw_lines, dict) else {}
    raw_api = unit.get("api")
    names = {str(item) for item in (raw_api if isinstance(raw_api, list) else []) if str(item)}
    names.update(str(item) for item in lines if str(item))
    for api in names:
        if not _mentioned(text, api) and not _mentioned(text, f"{name}.{api}"):
            return False
    return True


def _fully_mentioned(unit: dict, text: str) -> bool:
    return _mentioned(text, str(unit.get("name") or "")) and _apis_mentioned(unit, text)


def chapter_rows(chapter: str, selectors: list[str], inventory: dict) -> list[tuple[str, str, str]]:
    raw_packages = inventory.get("packages")
    packages: dict = raw_packages if isinstance(raw_packages, dict) else {}
    existing = ""
    path = _config.manuscript(chapter)
    if os.path.isfile(path):
        existing = _fsutil.read_text(path)
        if START_MARK in existing and END_MARK in existing:
            before, _after = _split(existing)
            existing = before
    wanted: list[str] = []
    for selector in selectors:
        package = str(selector).split("@", 1)[0]
        if package and package not in wanted:
            wanted.append(package)
    rows: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    for package in sorted(wanted):
        info = packages.get(package)
        if not isinstance(info, dict):
            continue
        for unit in sorted(
            _public_units(package, info), key=lambda row: str(row.get("name") or "")
        ):
            name = str(unit.get("name") or "")
            if not name or (package, name) in seen:
                continue
            if _fully_mentioned(unit, existing):
                continue
            seen.add((package, name))
            rows.append((package, name, _span(unit) if not _apis_mentioned(unit, existing) else ""))
    return sorted(rows, key=lambda row: (row[0], row[1].lower(), row[1]))


def write_index(*, dry_run: bool = False) -> dict:
    inventory = _inventory()
    mapping = _config.chapter_packages()
    changed: list[str] = []
    entries = 0
    for chapter, selectors in sorted(mapping.items()):
        if not isinstance(selectors, list):
            continue
        path = _config.manuscript(chapter)
        if not os.path.isfile(path):
            continue
        rows = chapter_rows(str(chapter), [str(x) for x in selectors], inventory)
        text = _fsutil.read_text(path)
        merged = merge(text, render_block(rows))
        if merged == text:
            continue
        changed.append(str(chapter))
        entries += len(rows)
        if not dry_run:
            _fsutil.write_text(path, merged)
    return {
        "chapters": changed,
        "entries": entries,
        "dry_run": dry_run,
        "written": bool(changed and not dry_run),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="report without writing")
    parser.add_argument("--json", action="store_true", help="print structured summary")
    args = parser.parse_args(argv)
    summary = write_index(dry_run=args.dry_run)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"type index: {summary['entries']} entries in {len(summary['chapters'])} chapter(s)")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main))
