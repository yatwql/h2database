#!/usr/bin/env python3
"""Which old code becomes which new code: one plan per face, before any program exists.

Why a plan first: the split renderer cuts every face once per part and each cut renumbers
its glyphs, so the same outline carries a different code in every part. Identity is the
outline, not the number — a new code is allocated per (outline, width, character): the
outline says which shape is drawn, the width and the character say that the code means the
same thing in every part that uses it. Two parts describing one outline differently is the
conflict the design refuses to vote on, and it abandons the pass (`design.md` §R5).

What one plan states: the template program (that face's first part carries the header
tables a weld copies), the digest → old code → new code table the page rewrite dials, and
the new code table itself — `sources` (the program digest and glyph id each code draws),
`widths` and `text`. Code 0 is the template's own `.notdef` and is never reallocated.

Two refusals are settled here rather than while welding, because both are about a table
the parts stated and neither may be guessed at: a code the part's program has no glyph or
width for is skipped and counted (`unmapped`), and a face whose codes would pass
`MAX_CODES` refuses the pass. `render/pdf_font_program.py` reads the plan; it decides
nothing this module has not.
"""

from __future__ import annotations

from typing import Any

# CID 0 is `.notdef`: Identity-H codes and TrueType glyph ids are both 16 bits wide, so
# one past this cannot be spelled in a content stream at all
MAX_CODES = 0xFFFF
# The one code a reader is entitled to read as a word gap. A face whose `/ToUnicode` has
# no space leaves the reader's space code at `" "`, and every glyph spelled 0x20 then
# takes that reader's own space width instead of the `/W` entry — pypdf's gap test counts
# the glyph as 1/5 em wide and inserts a space after it wherever the run moves further.
# So the code is only ever given to the character it names; otherwise it stays unassigned.
SPACE_CODE = 0x20
SPACE = " "


def face_plans(tables: list[dict]) -> tuple[dict, str]:
    """One plan per face: its template, its code translation and its new code table."""
    faces: dict[str, list[tuple[str, dict]]] = {}
    for table in tables:
        for digest, record in table.items():
            if record.get("skip"):
                return {}, f"面 {record['face']} 未采集（{record['skip']}）"
            faces.setdefault(record["face"], []).append((digest, record))
    plans: dict[str, dict] = {}
    for face, entries in faces.items():
        planned = face_plan(face, entries)
        if isinstance(planned, str):
            return {}, planned
        plans[face] = planned
    return plans, ""


def face_plan(face: str, entries: list[tuple[str, dict]]) -> dict | str:
    """The union of one face's parts, or the reason there is none.

    A new code is allocated per (outline, width, character): the outline says which shape
    is drawn, the other two say that the code means the same thing in every part that
    uses it. Two parts describing one outline differently is the conflict the design
    refuses to vote on.
    """
    first = entries[0][1]
    plan: dict[str, Any] = {
        "face": face,
        "template": entries[0][0],
        "records": {digest: record for digest, record in entries},
        "cid_of": {},
        "sources": [None],  # cid → (program digest, glyph id); cid 0 is the template's notdef
        "widths": [first["widths"][0] if len(first["widths"]) else 1000.0],
        "text": [None],
        "codes": {},
        "unmapped": 0,
    }
    for digest, record in entries:
        mapping = plan["codes"].setdefault(digest, {})
        mapping.setdefault(0, 0)  # `.notdef` keeps its reserved code
        for code in sorted(record["unicode"]):
            if code >= len(record["glyphs"]) or code >= len(record["widths"]):
                # A code the subset has no glyph (or no width) for cannot be merged: the
                # part's CMap names a character its program does not draw. Skipping it is
                # the same refusal as a face we cannot describe -- a fabricated width
                # would be a guess -- and it must not take the whole weld down.
                plan["unmapped"] += 1
                continue
            identity = record["glyphs"][code]
            key = (identity, record["widths"][code], record["unicode"][code])
            cid = plan["cid_of"].get(key)
            if cid is None:
                cid = allocate(plan, key, digest, code)
                if cid is None:
                    return f"面 {face} 的字形超过 {MAX_CODES}"
            mapping[code] = cid
    return plan


def allocate(plan: dict, key: tuple, digest: str, gid: int) -> int | None:
    """Give one (outline, width, character) its new code; None past the two-byte limit."""
    if len(plan["sources"]) > MAX_CODES:
        return None
    if len(plan["sources"]) == SPACE_CODE and key[2] != SPACE:
        unassigned(plan)
    cid = len(plan["sources"])
    plan["cid_of"][key] = cid
    plan["sources"].append((digest, gid))
    plan["widths"].append(key[1])
    plan["text"].append(key[2])
    return cid


def unassigned(plan: dict) -> None:
    """Leave one code drawing nothing but its `.notdef` placeholder (see `SPACE_CODE`).

    The code keeps the face's default width, which `/W` therefore does not state, and no
    `/ToUnicode` entry — so a reader that asks what the code says finds a gap, never a
    glyph it would measure as one.
    """
    plan["sources"].append(None)
    plan["widths"].append(plan["widths"][0])
    plan["text"].append(None)
