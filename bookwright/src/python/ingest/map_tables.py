#!/usr/bin/env python3
"""Selection and heading counts for the module-map core-type tables.

The type-table intro quotes how many types it shows; the count has to come from the
rows the renderer actually selected, never from the configured cap. Keeping the
selection here gives the appendix one place to compute both.
"""

from __future__ import annotations

from ingest import source_model


def select_packages(pkgs_sorted: list, *, max_classes: int, max_rows: int) -> list[tuple]:
    """(package, info, classes, types, functions, constants) rows in table order."""
    cap = max(0, int(max_classes))
    selections: list[tuple] = []
    for pkg, info in pkgs_sorted:
        rows = info.get("key_classes") or []
        if not rows:
            continue
        classes = sorted(
            rows[:cap],
            key=lambda c: (-int(c.get("lines") or 0), str(c.get("name") or "")),
        )
        types = [c for c in classes if source_model.unit_kind(c) in ("type", "unknown")]
        functions = [c for c in classes if source_model.unit_kind(c) == "function"]
        constants = [c for c in classes if source_model.unit_kind(c) == "const"]
        selections.append((pkg, info, classes, types, functions, constants))
    return selections


def heading_count(selections: list, *, max_rows: int) -> int:
    """The number of type rows the largest shown type table actually carries."""
    limit = max(1, int(max_rows))
    return max((min(len(row[3]), limit) for row in selections), default=0)
