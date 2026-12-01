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
HREF_RE = re.compile(r"href=\"#([^\"]+)\"")
# the two navigation blocks list the headings in document order, so their i-th link is
# the i-th heading: position is a stronger key than the id they happen to carry
NAV_RE = re.compile(r"(<nav id=\"(?:toc-page-nav|sidebar)\">)(.*?)(</nav>)", re.S)


def unique_ids(html: str) -> tuple[str, int]:
    """Return (html with unique ids and ordered links, number of ids renamed)."""
    order: list[tuple[str, str]] = []
    seen: dict[str, int] = {}

    def rename(match: re.Match) -> str:
        tag, attrs, ident = match.group(1), match.group(2), match.group(3)
        count = seen.get(ident, 0) + 1
        seen[ident] = count
        new = ident if count == 1 else f"{ident}-{count}"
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
    numbered = [index for index, (old, new) in enumerate(order) if old != new]
    if not numbered:
        return result, 0

    def relink_nav(match: re.Match) -> str:
        head, body, tail = match.group(1), match.group(2), match.group(3)
        counter = {"index": 0}

        def relink(link: re.Match) -> str:
            index = counter["index"]
            counter["index"] += 1
            return f'href="#{ids[index]}"' if index < len(ids) else link.group(0)

        return head + HREF_RE.sub(relink, body) + tail

    result = NAV_RE.sub(relink_nav, result)
    return result, len(numbered)
