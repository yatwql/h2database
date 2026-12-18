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

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil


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


def _merged_entry(
    target: dict, source: dict, classes: list[dict] | None, facts: bool = True
) -> None:
    """Fold one resolved package or unit selection into the chapter's package entry."""
    if not target:
        target.update(
            {
                "lines": 0 if classes is not None else source.get("lines", 0),
                "files": source.get("files", 0),
                "summary": source.get("summary", ""),
                "depends_on": source.get("depends_on") or {},
                "failures": [],
                "invariants": [],
                "paths": [],
                "key_classes": [],
            }
        )
    if facts:
        target["failures"] = source.get("failures") or []
        target["invariants"] = source.get("invariants") or []
        target["paths"] = source.get("paths") or []
    if classes is None:
        target["key_classes"].extend(_class_rows(source.get("classes") or []))
        target["lines"] = source.get("lines", target["lines"])
        target["files"] = source.get("files", target["files"])
    else:
        target["key_classes"].extend(_class_rows(classes))
        target["lines"] = int(target.get("lines") or 0) + sum(
            int(c.get("lines") or 0) for c in classes
        )


def _class_rows(classes: list[dict]) -> list[dict]:
    return [
        {
            "name": c["name"],
            "lines": c["lines"],
            "summary": c["summary"],
            "public_methods": c["public_methods"],
            "rel": c.get("rel", ""),
            "api": c.get("api", []),
            "api_lines": c.get("api_lines", {}),
        }
        for c in classes[:8]
    ]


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
            _merged_entry(slot, entry, chosen, facts=unit == first_unit)
            continue
        seen_full.add(package)
        resolved[package] = {}
        _merged_entry(resolved[package], entry, None)
    for slot in resolved.values():
        slot["key_classes"] = sorted(
            slot.get("key_classes") or [], key=lambda c: -int(c.get("lines") or 0)
        )[:8]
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
        mapping[names[0]] = sorted(packages)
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
    conflicts = ownership_conflicts(mapping)
    return {
        "ownership_conflicts": conflicts,
        "source_root": inventory["root"],
        "source_totals": inventory["totals"],
        "chapters": chapters,
    }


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
