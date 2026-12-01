#!/usr/bin/env python3
"""Unique ids in the assembled HTML, and links that reach the definition they name.

A book repeats headings: an index runs A–Z, and so does the glossary beside it, so both
emit `<h2 id="a">`. Two elements with one id is invalid markup, and every `href="#a"`
then lands on the first of them — the reader clicks the index letter "A" and is taken to
the glossary's.

The fix cannot live in the heading renderer: chapters are cached as fragments, built in
isolation, so nothing there can see a collision with another chapter. It runs on the
assembled document instead — duplicate ids get a numbered suffix, and the n-th link to a
repeated id is pointed at the n-th definition, which is the order both lists were
written in.
"""

from __future__ import annotations

import re

HEADING_ID_RE = re.compile(r"<(h[1-6])\b([^>]*?) id=\"([^\"]+)\"")
ID_ATTR_RE = re.compile(r'id="([^"]+)"')
HREF_RE = re.compile(r"href=\"#([^\"]+)\"")
# the two navigation blocks list the headings in document order, so their i-th link is
# the i-th heading: position is a stronger key than the id they happen to carry
NAV_RE = re.compile(r"(<nav id=\"(?:toc-page-nav|sidebar)\">)(.*?)(</nav>)", re.S)


def unique_ids(html: str) -> tuple[str, int]:
    """Return (html with unique ids and ordered links, number of ids renamed)."""
    # every id the document already carries is unavailable as a suffix: renaming the
    # second `a` to `a-2` must not collide with a heading the document calls `a-2`
    reserved = set(ID_ATTR_RE.findall(html))
    order: list[tuple[str, str]] = []
    used: set[str] = set()

    def rename(match: re.Match) -> str:
        tag, attrs, ident = match.group(1), match.group(2), match.group(3)
        new = ident
        if ident in used:
            suffix = 2
            while f"{ident}-{suffix}" in reserved or f"{ident}-{suffix}" in used:
                suffix += 1
            new = f"{ident}-{suffix}"
        used.add(new)
        order.append((ident, new))
        return f'<{tag}{attrs} id="{new}"'

    renamed_html = HEADING_ID_RE.sub(rename, html)
    if not any(old != new for old, new in order):
        return html, 0
    plan: dict[str, list[str]] = {}
    for old, new in order:
        plan.setdefault(old, []).append(new)
    taken: dict[str, int] = {}

    def point(match: re.Match) -> str:
        ident = match.group(1)
        targets = plan.get(ident)
        if not targets or len(targets) == 1:
            return match.group(0)
        index = taken.get(ident, 0)
        taken[ident] = index + 1
        target = targets[min(index, len(targets) - 1)]
        return f'href="#{target}"'

    result = HREF_RE.sub(point, renamed_html)
    ids = [new for _old, new in order]

    def relink_nav(match: re.Match) -> str:
        head, body, tail = match.group(1), match.group(2), match.group(3)
        counter = {"index": 0}

        def relink(link: re.Match) -> str:
            index = counter["index"]
            counter["index"] += 1
            return f'href="#{ids[index]}"' if index < len(ids) else link.group(0)

        return head + HREF_RE.sub(relink, body) + tail

    result = NAV_RE.sub(relink_nav, result)
    return result, sum(1 for old, new in order if old != new)
