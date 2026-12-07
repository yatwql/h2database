#!/usr/bin/env python3
"""One font program per face, by welding the parts' subsets into one code space.

Why welding instead of subsetting: the glyph bytes are copied out of the parts' own
programs — the outlines Chromium drew — into a new program whose header tables come from
one part (that face's first). Composite glyphs have their component ids rewritten; `hmtx`
is rebuilt from the widths the parts stated; `loca` and `maxp` are recomputed by the
writer. No source font file is needed, and no glyph is re-chosen: re-subsetting from the
font file would have to guess which variant Chromium picked, which no gate could see.

What a weld costs, and why there is a cache: `weld` is a pure function of the plan
(`render/pdf_font_plan.py`) and the parts' programs, and it is nearly the whole cost of the
pass (61s of `to_pdf`'s 152s on this book). `welded_program` therefore looks the result up
by the key of its inputs first: a hit hands back the very bytes a weld would have produced,
so the pass writes what it wrote last time rather than something merely equivalent. The
cache is consulted per face, inside one pass, so a hit is a parenthesis on the pass's one
line (`render/pdf_font_merge.summary_line`) and never a line of its own.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import os
from collections.abc import Callable
from typing import Any

from lib import _config
from render import pdf_font_plan

CACHE_DIR = "weld"
PROGRAM_MAGIC = (b"\x00\x01\x00\x00", b"true", b"OTTO", b"ttcf")
# tables that name glyphs: a welded program has a different glyph set, so any table
# written against the part's numbering is dropped rather than left to disagree with it
_GLYPH_TABLES = (
    "cmap",
    "post",
    "kern",
    "hdmx",
    "LTSH",
    "VDMX",
    "vmtx",
    "VORG",
    "GSUB",
    "GPOS",
    "GDEF",
    "MATH",
    "JSTF",
    "morx",
    "kerx",
    "gvar",
    "HVAR",
    "MVAR",
)


def cache_enabled() -> bool:
    """Whether a welded program may be reused; `BOOK_WELD_CACHE=0` forces the weld.

    The variable is read by name rather than through a constant: `test_env_registry`
    scans the sources for `BOOK_*` reads to keep every switch documented, and a name
    behind a constant is a switch that scan cannot see.
    """
    return os.environ.get("BOOK_WELD_CACHE", "").strip().lower() not in (
        "0",
        "false",
        "no",
        "off",
    )


def weld_key(plan: dict) -> str:
    """What one welded program is a function of: the parts' programs and the template.

    The plan's cid table already names, for every new code, which (program digest, glyph
    id) it draws; the widths and the characters are the rest of what `weld` reads, and the
    template is the program whose header tables are copied. Nothing else goes in, so only
    a change to one of the parts' programs — or to the template — moves the key.
    """
    lines = [f"template {plan['template']}"]
    for index, source in enumerate(plan["sources"]):
        if not index:
            continue  # cid 0 is the template's own `.notdef`
        lines.append("-" if source is None else f"{source[0]} {source[1]}")
    lines.append("widths " + " ".join(repr(width) for width in plan["widths"]))
    lines.append("text " + " ".join(repr(char) for char in plan["text"]))
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def cache_path(key: str) -> str:
    """Where the welded program for `key` lives: scratch, so losing it costs a weld."""
    return os.path.join(_config.tmp_dir(), CACHE_DIR, f"{key}.ttf")


def looks_like_program(data: bytes) -> bool:
    """Whether these bytes could be an sfnt program at all.

    The check is the signature, not the contents: a truncated or half-written entry is
    what a cache goes wrong as, and embedding one would put a broken font in the PDF.
    """
    return len(data) >= 4 and data[:4] in PROGRAM_MAGIC


def cached_program(key: str) -> bytes | None:
    """The stored program for `key`, or None when there is no usable entry."""
    try:
        with open(cache_path(key), "rb") as handle:
            data = handle.read()
    except OSError:
        return None
    return data if looks_like_program(data) else None


def store_program(key: str, data: bytes) -> None:
    """Keep one welded program for the next run; a cache it cannot write is no failure."""
    path = cache_path(key)
    tmp = path + ".tmp"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "wb") as handle:
            handle.write(data)
        os.replace(tmp, path)
    except OSError:
        with contextlib.suppress(OSError):
            os.remove(tmp)


def welded_program(plan: dict, program: Callable[[str], bytes]) -> tuple[bytes, str, bool]:
    """One face's welded program: from the cache when the inputs are unchanged.

    `weld` is a pure function of the plan and the parts' programs, and it is nearly the
    whole cost of the pass (61s of `to_pdf`'s 152s on this book). A hit skips it and hands
    back the very bytes a weld would have produced, so the pass writes what it wrote last
    time rather than something merely equivalent.
    """
    key = weld_key(plan)
    if cache_enabled():
        cached = cached_program(key)
        if cached is not None:
            return cached, "", True
    program_bytes, problem = weld(plan, program)
    if not problem and cache_enabled():
        store_program(key, program_bytes)
    return program_bytes, problem, False


def weld_all(plans: dict, program, log, name: str, result: dict) -> dict | None:
    """Every face's program, or None when one of them cannot be welded.

    Says nothing here: the cache is consulted per face *inside* one pass, so a hit count
    said at this point reads as a pass of its own and the artifact then looks welded
    twice. The count travels in `result` and is said once, by
    `render/pdf_font_merge.summary_line`.
    """
    welded: dict[str, bytes] = {}
    reused = 0
    for face, plan in plans.items():
        program_bytes, face_problem, hit = welded_program(plan, program)
        if face_problem:
            result["reason"] = f"面 {face} 焊接失败（{face_problem}）"
            log.info("字体合并放弃：%s（%s）", name, result["reason"])
            return None
        reused += int(hit)
        welded[face] = program_bytes
    result["reused"] = reused
    result["reused_of"] = len(plans)
    return welded


# ---- the weld: one program per face ---------------------------------------


def weld(plan: dict, program: Callable[[str], bytes]) -> tuple[bytes, str]:
    """The face's glyphs, copied out of the parts' programs in the new code order."""
    from fontTools.ttLib import TTFont  # noqa: PLC0415 - optional dependency

    fonts: dict[str, Any] = {}

    def font_for(digest: str):
        if digest not in fonts:
            fonts[digest] = TTFont(io.BytesIO(program(digest)), lazy=True)
        return fonts[digest]

    try:
        template = font_for(plan["template"])
        glyphs: dict[str, Any] = {
            ".notdef": copy.deepcopy(template["glyf"][template.getGlyphOrder()[0]])
        }
        names = [".notdef"]
        index = 0
        while index < len(plan["sources"]):
            if index:
                origin = plan["sources"][index]
                if origin is None:  # an unassigned code draws the placeholder
                    glyph = copy.deepcopy(glyphs[".notdef"])
                else:
                    digest, gid = origin
                    source = font_for(digest)
                    glyph = copy.deepcopy(source["glyf"][source.getGlyphOrder()[gid]])
                    if glyph.isComposite():
                        for component in glyph.components:
                            component.glyphName = (
                                f"c{_component_cid(plan, digest, component, source)}"
                            )
                glyphs[f"c{index}"] = glyph
                names.append(f"c{index}")
            index += 1
        upem = template["head"].unitsPerEm
        metrics = {
            name: _metric(glyphs[name], round(plan["widths"][index] * upem / 1000), upem)
            for index, name in enumerate(names)
        }
        return _program(template, names, glyphs, metrics), ""
    except Exception as error:  # a program the writer cannot read cannot be welded
        return b"", str(error)
    finally:
        for font in fonts.values():
            font.close()


def _component_cid(plan: dict, digest: str, component: Any, source: Any) -> int:
    """The new code of one composite glyph's component.

    A component is a glyph nothing spells: the part's subset still embeds it so the
    outline can be drawn. It gets a code of its own, from the same identity table, the
    first time a composite points at it.
    """
    record = plan["records"][digest]
    order = {name: gid for gid, name in enumerate(source.getGlyphOrder())}
    gid = order[component.glyphName]
    key = (record["glyphs"][gid], record["widths"][gid], None)
    cid = plan["cid_of"].get(key)
    if cid is None:
        cid = pdf_font_plan.allocate(plan, key, digest, gid)
        if cid is None:
            raise ValueError(f"面 {plan['face']} 的字形超过 {pdf_font_plan.MAX_CODES}")
    return cid


def _metric(glyph: Any, advance: int, upem: int) -> tuple[int, int]:
    """(advance, left side bearing) for `hmtx`, in the program's own units."""
    try:
        left = int(glyph.xMin)
    except (AttributeError, TypeError, ValueError):
        left = 0
    return (min(advance, 0xFFFF), min(max(left, -0x8000), 0x7FFF))


def _program(template: Any, names: list[str], glyphs: dict, metrics: dict) -> bytes:
    """The welded program: a part's header, the union's outlines, recomputed `loca`."""
    from fontTools.ttLib.tables._h_m_t_x import table__h_m_t_x  # noqa: PLC0415 - optional

    welded = copy.deepcopy(template)
    welded.setGlyphOrder(names)
    table = welded["glyf"]
    table.glyphOrder = names
    table.glyphs = glyphs
    hmtx = table__h_m_t_x()
    hmtx.metrics = metrics
    welded["hmtx"] = hmtx
    for tag in _GLYPH_TABLES:
        if tag in welded:
            del welded[tag]
    out = io.BytesIO()
    welded.save(out)
    return out.getvalue()
