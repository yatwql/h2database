#!/usr/bin/env python3
"""Render the complete public API coordinate catalog from the source inventory.

A generic reference appendix for any book: every non-test package, substantive
public unit and declared public API with its source coordinate. The text is
derived only from `state/source-inventory.json`; it names no book or repository.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import source_model
from lib import _config, _errors, _fsutil, _sourceclass


def _units_of(package_info: dict) -> list[dict]:
    rows = package_info.get("classes")
    if rows is None:
        rows = package_info.get("key_classes")
    return [row for row in (rows or []) if isinstance(row, dict) and row.get("name")]


def _is_test_package(name: str, path: str = "") -> bool:
    return _sourceclass.is_nonproduction_package(name, path)


def _is_substantive(unit: dict) -> bool:
    return not source_model.is_test_unit(unit) and source_model.unit_kind(unit) != "const"


def _is_public(unit: dict) -> bool:
    if "public" in unit:
        return bool(unit.get("public"))
    return source_model.public_api_count(unit) > 0


def _api_names(unit: dict) -> list[tuple[str, int | None]]:
    lines = unit.get("api_lines") or {}
    names: set[str] = set()
    for raw in unit.get("api") or []:
        if str(raw):
            names.add(str(raw))
    for raw in lines:
        if str(raw):
            names.add(str(raw))
    out: list[tuple[str, int | None]] = []
    for name in sorted(names):
        raw = lines.get(name)
        try:
            line = int(raw) if raw is not None else None
        except (TypeError, ValueError):
            line = None
        out.append((name, line))
    return out


def _build(inventory: dict) -> tuple[str, dict[str, int]]:
    packages = inventory.get("packages")
    packages = packages if isinstance(packages, dict) else {}
    lines = [
        "# 附录：公开 API 源码坐标总览",
        "",
        "> 由源码清单确定生成，按包与单元列出全部公开 API 与源码坐标；"
        "行号对应当前源码树。",
        "",
    ]
    counts = {"packages": 0, "units": 0, "apis": 0}
    for package in sorted(packages):
        raw = packages.get(package)
        info = raw if isinstance(raw, dict) else {}
        if _is_test_package(package, str(info.get("path") or "")):
            continue
        units = [
            unit
            for unit in _units_of(info)
            if _is_substantive(unit) and _is_public(unit)
        ]
        if not units:
            continue
        counts["packages"] += 1
        lines += [f"## {package}", ""]
        for unit in sorted(units, key=lambda row: str(row.get("name") or "")):
            name = str(unit.get("name") or "")
            rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
            line = unit.get("line")
            coord = f"`{rel}:{line}`" if rel and line else (f"`{rel}`" if rel else "")
            counts["units"] += 1
            lines.append(f"### `{name}`" + (f" — {coord}" if coord else ""))
            lines.append("")
            for api, api_line in _api_names(unit):
                counts["apis"] += 1
                api_coord = ""
                if rel and api_line:
                    api_coord = f" — `{rel}:{api_line}`"
                elif rel:
                    api_coord = f" — `{rel}`"
                label = name if api == name else f"{name}.{api}"
                lines.append(f"- `{label}`{api_coord}")
            lines.append("")
    lines += [f"总计：{counts['packages']} 个公开包、{counts['units']} 个实质单元、{counts['apis']} 个公开 API。", ""]
    return "\n".join(lines), counts


def build_catalog() -> tuple[str, dict[str, int]]:
    path = _config.state_path("source-inventory.json")
    try:
        inventory = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError) as exc:
        raise _errors.ToolError(f"error: cannot read inventory {path}: {exc}", 2) from exc
    if not isinstance(inventory, dict):
        raise _errors.ToolError(f"error: inventory must be an object: {path}", 2)
    return _build(inventory)


def write_catalog(out: str, *, dry_run: bool = False) -> dict:
    text, counts = build_catalog()
    target = os.path.abspath(out)
    changed = not os.path.isfile(target) or _fsutil.read_text(target) != text
    if changed and not dry_run:
        _fsutil.ensure_dir(target)
        _fsutil.write_text(target, text)
    return {"path": target, "written": bool(changed and not dry_run), "changed": changed, **counts}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", required=True, help="output markdown path (book-relative or absolute)")
    parser.add_argument("--dry-run", action="store_true", help="report only, write nothing")
    parser.add_argument("--json", action="store_true", help="print structured summary")
    args = parser.parse_args(argv)
    target = args.out if os.path.isabs(args.out) else os.path.join(_config.current().root, args.out)
    summary = write_catalog(target, dry_run=args.dry_run)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(
            f"API catalog: {summary['packages']} packages, {summary['units']} units, "
            f"{summary['apis']} APIs → {summary['path']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main))
