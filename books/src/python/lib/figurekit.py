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


def project_classes(packages: dict[str, dict]) -> set[str]:
    """Every class the inventory recorded — what counts as "one of ours" in a chain.

    A call chain that wanders into `Arrays.fill` or `Thread.yield` tells a reader nothing
    about this book's subject, so the chain keeps only calls on classes the digest found.
    """
    names: set[str] = set()
    for entry in packages.values():
        for item in entry.get('classes') or []:
            name = item.get('name') if isinstance(item, dict) else None
            if name:
                names.add(str(name))
    return names


def excerpt_chain(lines: list[str], *, section: str | None = None,
                  limit: int = 8, require_anchor: bool = True,
                  keep: set[str] | None = None) -> list[tuple[str, str]]:
    """(call, anchor) for the calls shown inside verified excerpts, in reading order.

    A chain is drawn from what the manuscript already proves: a fenced block whose header
    cites `file:start-end` is an excerpt somebody checked against the source, and the
    `Class.method(` calls inside it are the steps. Nothing is inferred — a call the
    excerpt does not show is a call the chain does not claim, and (with `require_anchor`,
    the default) a call whose fence cites no coordinate is left out rather than shown
    without a source the reader could open.
    """
    from lib import _config  # noqa: PLC0415 - suffixes are configuration, read per call

    ref_re = _mdutil.source_ref_re(tuple(_config.source_suffixes()))
    mask = _mdutil.fence_mask(lines)
    if section:
        wanted = section.strip()
        headings = _mdutil.heading_lines(lines)
        start = next((line for line, _level, title in headings if wanted in title), None)
        if start is None:
            return []
        end = len(lines)
        for line, _level, _title in headings:
            if line > start:
                end = line
                break
        low, high = start, end
    else:
        low, high = 0, len(lines)

    steps: list[tuple[str, str]] = []
    index = low
    while index < high:
        if not mask[index] or (index and mask[index - 1]):
            index += 1
            continue
        # the citation sits above the fence (prose line) or as its first line (`// F.java:1-2`)
        header = next((raw for raw in reversed(lines[max(low, index - 4):index])
                       if ref_re.search(raw)), '')
        inside = ref_re.search(lines[index + 1]) if index + 1 < high else None
        above = ref_re.search(header) if header else None
        chosen = inside or above
        anchor = chosen.group(0) if chosen else ''
        cursor = index + 1
        anchor_here = anchor
        while cursor < len(lines) and mask[cursor]:
            # a coordinate comment inside the fence belongs to the calls below it
            located = ref_re.search(lines[cursor])
            if located:
                anchor_here = located.group(0)
            for match in _mdutil.SYMBOL_RE.finditer(lines[cursor]):
                if keep is not None and match.group(1) not in keep:
                    continue      # a library call is not a step of this project's chain
                if require_anchor and not anchor_here:
                    continue      # a step nobody can look up is not a step a chain may claim
                call = f'{match.group(1)}.{match.group(2)}(…'
                if steps and steps[-1][0] == call:
                    continue
                steps.append((call, anchor_here or '（无出处）'))
                if len(steps) >= limit:
                    return steps
            cursor += 1
        index = max(cursor, index + 1)
    return steps


def fence(lines: list[str], lang: str = 'text') -> list[str]:
    """Wrap diagram rows in the fenced block the renderer and `diagrams.py` expect."""
    return [f'```{lang}', *lines, '```']


def block(name: str, lines: list[str]) -> list[str]:
    """The generated-block envelope: markers first, so a refresh can find it again."""
    return [f'<!-- generated:figure:{name} -->', *lines, '<!-- /generated -->']
