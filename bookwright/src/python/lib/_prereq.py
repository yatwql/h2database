#!/usr/bin/env python3
"""Add forward-reference signposts to generated chapters.

A citation of a type whose owning chapter comes later is allowed only when the paragraph
names that chapter (`第N章`). The deterministic writer and the LLM section replacer both
pass their prose through `signpost_text`, so the gate sees the same convention a reviewer
expects instead of leaving an unexplained forward name in a paragraph.
"""

from __future__ import annotations

import json
import os
import re

from lib import _config, _fsutil, _mdutil

SPAN_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_.]*)`")


def inventory() -> dict:
    path = _config.state_path("source-inventory.json")
    if not os.path.isfile(path):
        return {}
    try:
        return json.loads(_fsutil.read_text(path))
    except (OSError, json.JSONDecodeError):
        return {}


def owner_map() -> dict[str, list[int]]:
    """Type name -> chapter numbers of the package file that owns it."""
    owners: dict[str, list[int]] = {}
    numbering = _config.chapter_numbering()
    inv = inventory().get("packages") or {}
    for chapter, packages in _config.chapter_packages().items():
        chapter_nos = numbering.get(chapter) or [0]
        full: set[str] = set()
        units: dict[str, set[str]] = {}
        for selector in packages:
            package, unit = (selector.split("@", 1) + [""])[:2]
            if unit:
                units.setdefault(package, set()).add(unit)
            else:
                full.add(package)
        for package in full:
            units.pop(package, None)
        for package, selected in units.items():
            entry = inv.get(package) or {}
            for unit in entry.get("classes") or []:
                if unit["name"] in selected:
                    owners.setdefault(unit["name"], chapter_nos)
        for package in full:
            entry = inv.get(package) or {}
            for unit in entry.get("classes") or []:
                owners.setdefault(unit["name"], chapter_nos)
    return owners


def _units(lines: list[str]) -> list[list[int]]:
    mask = _mdutil.fence_mask(lines)
    caption = _mdutil.figure_shapes()["caption"]
    units: list[list[int]] = []
    kept: list[int] = []

    def flush() -> None:
        if kept:
            units.append(list(kept))
            kept.clear()

    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or mask[index] or _mdutil.HEADING_PREFIX_RE.match(stripped):
            flush()
            continue
        if (
            caption.match(stripped)
            or _mdutil.IMAGE_FIGURE_RE.match(line)
            or _mdutil.table_row(stripped)
        ):
            flush()
            units.append([index])
            continue
        if _mdutil.LIST_OR_QUOTE_RE.match(stripped):
            flush()
        kept.append(index)
    flush()
    return units


def signpost_text(
    text: str, chapter_no: int, owners: dict[str, list[int]] | None = None
) -> str:
    """Point earlier chapters at later owners: `` `Name` `` -> `` `Name`（第N章）``."""
    owners = owner_map() if owners is None else owners
    forward = {
        name: nos
        for name, nos in owners.items()
        if len(name) >= 4 and nos and min(nos) > chapter_no
    }
    if not forward:
        return text
    lines = text.split("\n")
    for unit in _units(lines):
        for name, nos in forward.items():
            if not any(f"`{name}`" in lines[i] for i in unit):
                continue
            joined = "\n".join(lines[i] for i in unit)
            if not any(re.search(rf"第\s*{n}\s*章", joined) for n in nos):
                tag = f"（第{nos[0]}章）"
                for index in unit:
                    needle = f"`{name}`"
                    if needle in lines[index]:
                        lines[index] = lines[index].replace(needle, needle + tag, 1)
                        break
    return "\n".join(lines)
