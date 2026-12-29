#!/usr/bin/env python3
"""Selection and heading counts for the module-map core-type tables.

The type-table intro quotes how many types it shows; the count has to come from the
rows the renderer actually selected, never from the configured cap. Keeping the
selection here gives the appendix one place to compute both.
"""

from __future__ import annotations

from ingest import chapter_facts


def select_packages(pkgs_sorted: list, *, max_classes: int, max_rows: int) -> list[tuple]:
    """(package, info, classes, types, functions, constants, remainder, counts) in table order.

    The unit roster is `chapter_facts` so the shown tables, the remainder line and the
    §8 classification counts all speak about the same set of selected units.
    """
    cap = max(0, int(max_classes))
    selections: list[tuple] = []
    for pkg, info in pkgs_sorted:
        facts = chapter_facts.package_facts(info, limit=cap)
        if not facts["units"]:
            continue
        shown = facts["shown_groups"]
        selections.append(
            (
                pkg,
                info,
                facts["shown"],
                shown["types"],
                shown["functions"],
                shown["constants"],
                facts["remainder"],
                facts["counts"],
            )
        )
    return selections


def heading_count(selections: list, *, max_rows: int) -> int:
    """The number of type rows the largest shown type table actually carries."""
    limit = max(1, int(max_rows))
    return max((min(len(row[3]), limit) for row in selections), default=0)
