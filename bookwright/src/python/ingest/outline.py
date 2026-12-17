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


def ownership_conflicts(mapping: dict[str, list[str]]) -> dict[str, list[str]]:
    """Packages claimed by more than one chapter (single-owner rule)."""
    owners: dict[str, list[str]] = {}
    for chapter, packages in mapping.items():
        for package in packages:
            owners.setdefault(package, []).append(chapter)
    return {package: chapters for package, chapters in owners.items() if len(chapters) > 1}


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
        resolved = {}
        missing = []
        for pkg in wanted:
            entry = packages.get(pkg)
            if entry is None:
                missing.append(pkg)
                continue
            resolved[pkg] = {
                "lines": entry["lines"],
                "files": entry["files"],
                "summary": entry["summary"],
                "depends_on": entry.get("depends_on", {}),
                # empty for a language whose adapter does not extract them; the chapter
                # renderer then prints an empty block instead of failing
                "failures": entry.get("failures") or [],
                "invariants": entry.get("invariants") or [],
                "paths": entry.get("paths") or [],
                "key_classes": [
                    {
                        "name": c["name"],
                        "lines": c["lines"],
                        "summary": c["summary"],
                        "public_methods": c["public_methods"],
                        "rel": c.get("rel", ""),
                        "api": c.get("api", []),
                        "api_lines": c.get("api_lines", {}),
                    }
                    # the per-class guide asks for up to 8 rows on a two-package
                    # chapter; the cap here is that guide's maximum, not a taste
                    for c in entry["classes"][:8]
                ],
            }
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
