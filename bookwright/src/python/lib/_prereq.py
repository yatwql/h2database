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


def _record_owner(owners: dict[str, list[int]], name: str, chapter_nos: list[int]) -> None:
    bucket = owners.setdefault(name, [])
    for number in chapter_nos:
        if number not in bucket:
            bucket.append(number)


def owners_from(inventory_data: dict, mapping: dict, numbering: dict) -> dict[str, list[int]]:
    """Type name -> chapter numbers of the package file that owns it.

    A name that is also a package name is left out: a same-named unit in another chapter
    must not tag the package reference with the unit's chapter and invent an ownership
    claim the consistency gate has to reject. Shared by the signpost writer and the
    PREREQ gate so both read the same ownership answer.
    """
    owners: dict[str, list[int]] = {}
    inv = inventory_data.get("packages") or {}
    package_names = {str(name) for name in inv}
    for selectors in mapping.values():
        package_names.update(str(selector).split("@", 1)[0] for selector in selectors)
    for chapter, packages in mapping.items():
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
                name = str(unit.get("name") or "")
                if name in selected and name not in package_names:
                    _record_owner(owners, name, chapter_nos)
        for package in full:
            entry = inv.get(package) or {}
            for unit in entry.get("classes") or []:
                name = str(unit.get("name") or "")
                if name and name not in package_names:
                    _record_owner(owners, name, chapter_nos)
    return owners


def owner_map() -> dict[str, list[int]]:
    """Type name -> chapter numbers of the package file that owns it."""
    return owners_from(inventory(), _config.chapter_packages(), _config.chapter_numbering())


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


def signpost_text(text: str, chapter_no: int, owners: dict[str, list[int]] | None = None) -> str:
    """Point earlier chapters at later owners: `` `Name` `` -> `` `Name`（第N章）``."""
    owners = owner_map() if owners is None else owners
    # Only exported type names carry a forward signpost: a lowercase identifier is a
    # field, parameter or package name (`pages`, `pgid`), not the type the owner map names.
    forward = {
        name: nos
        for name, nos in owners.items()
        if len(name) >= 4 and nos and min(nos) > chapter_no and name[:1].isupper()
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
                    line = lines[index]
                    position = 0
                    placed = False
                    while True:
                        position = line.find(needle, position)
                        if position < 0:
                            break
                        before = line[:position].rstrip()
                        after = line[position + len(needle) :].lstrip()
                        # `pages` is a *field* of Tx (`pages: map[pgid]*page`) and also the
                        # name of a type owned by chapter 5; a field model line names the
                        # field, not the type, so it carries no signpost. A real type
                        # mention (`TxStats`, `list`) is left for the signpost below.
                        if before.endswith(("的", ".")):
                            position += len(needle)
                            continue
                        if after[:1] in (":", "：") or (
                            "字段模型" in line and needle in line.split("字段模型")[1]
                        ):
                            position += len(needle)
                            continue
                        lines[index] = (
                            line[:position] + needle + tag + line[position + len(needle) :]
                        )
                        placed = True
                        break
                    if placed:
                        break
    return "\n".join(lines)
