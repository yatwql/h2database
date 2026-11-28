#!/usr/bin/env python3
"""Deterministic diagram text, drawn from measurements instead of prose.

A picture in this book is an ASCII block, so it can be generated, diffed and verified
like any other text: every edge carries the count it came from, the order is fixed, and
two runs over the same inventory produce the same bytes. What the model may add is the
choice of form and the caption — never the edges, which would be invented.

The shapes come from the source inventory (`depends_on` counts from the language
adapter) and from `[chapters.packages]` (single-owner mapping), so the diagram cannot
disagree with the tables beside it.
"""

from __future__ import annotations

from lib import _mdutil

ARROW = '─'
HEAD = '▶'


def _fit(text: str, width: int) -> str:
    """Clip one row to the print budget, marking the cut so it is not silent."""
    if _mdutil.display_width(text) <= width:
        return text
    trimmed = text
    while trimmed and _mdutil.display_width(trimmed + '…') > width:
        trimmed = trimmed[:-1]
    return trimmed + '…'


def dependency_graph(packages: dict[str, dict], *, only: list[str] | None = None,
                     width: int = 100, max_edges: int = 12) -> list[str]:
    """Edges of the package graph, heaviest first, each annotated with its count.

    `only` restricts the *sources* to the packages a chapter owns; targets stay whatever
    the inventory recorded, because an arrow that leaves the chapter is exactly what a
    reader needs to see. Every line is `source ──n──▶ target`, sorted by source then by
    count, so the same inventory always renders the same block.
    """
    rows: list[tuple[str, int, str]] = []
    for name in sorted(only if only is not None else packages):
        entry = packages.get(name) or {}
        for target, count in (entry.get('depends_on') or {}).items():
            try:
                weight = int(count)
            except (TypeError, ValueError):
                continue          # an unreadable count is not an edge a reader can trust
            rows.append((name, weight, str(target)))
    rows.sort(key=lambda row: (row[0], -row[1], row[2]))
    if not rows:
        return ['（没有记录到跨包引用）']
    kept = rows[:max_edges]
    label_width = max(len(row[0]) for row in kept)
    lines: list[str] = []
    for source, count, target in kept:
        arrow = f"{ARROW * 2}{count:>4}{ARROW * 2}{HEAD}"
        lines.append(_fit(f'{source:<{label_width}} {arrow} {target}', width))
    if len(rows) > len(kept):
        lines.append(_fit(f'… 其余 {len(rows) - len(kept)} 条引用见包表', width))
    return lines


def call_chain(steps: list[tuple[str, str]], *, width: int = 100) -> list[str]:
    """A vertical chain: one step per row, each with the anchor it was taken from."""
    if not steps:
        return ['（没有可供串联的调用点）']
    label_width = max(len(label) for label, _anchor in steps)
    lines: list[str] = []
    for index, (label, anchor) in enumerate(steps):
        prefix = '  ' if index == 0 else '↓ '
        lines.append(_fit(f'{prefix}{label:<{label_width}}  {anchor}', width))
    return lines


def fence(lines: list[str], lang: str = 'text') -> list[str]:
    """Wrap diagram rows in the fenced block the renderer and `diagrams.py` expect."""
    return [f'```{lang}', *lines, '```']


def block(name: str, lines: list[str]) -> list[str]:
    """The generated-block envelope: markers first, so a refresh can find it again."""
    return [f'<!-- generated:figure:{name} -->', *lines, '<!-- /generated -->']
