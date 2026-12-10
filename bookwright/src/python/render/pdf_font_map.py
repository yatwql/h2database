#!/usr/bin/env python3
"""Read every part's font space while the split renderer writes it.

Why this exists: Chromium cuts each face once per part, and every cut renumbers its
glyphs, so two parts spell the same character with different codes and neither part's
numbering says anything about the other's. Before the parts can be merged into one
glyph space something has to record what each part's codes meant, and the only moment
that is cheap is while the part is already on disk: `render/pdf_split.py` reads each
part for its page texts anyway, and the font dictionaries hang off the same reader.

What is recorded, per face and per part: for every code, the identity of the outline
that code draws, its advance width, and the character `/ToUnicode` claims for it. The
table is keyed by the digest of the face's font program, because that is what survives
the merge: after the pages are cloned into one document, a font object still carries
its own program bytes, so the merge can find each collected table from the object in
front of it without knowing which part the page came from.

Identity is the outline, not the character. `/ToUnicode` is precisely the layer that is
wrong when Chromium mis-codes a CJK subset (`render/pdf_text_layer.py` holds the
measurement), so keying on it would carry that mistake into the question "are these two
glyphs the same shape". The digest covers the parsed coordinates, the contour ends and
the on-curve flags — composite glyphs expanded first, so a component a later subset
renumbers does not split one glyph in two. Same outline, same identity, whatever the
codes say.

What this module does not do: it writes nothing. The tables travel from `render_parts`
to `merge` and the delivered bytes stay the ones the renderer wrote, whatever they hold.
A host without fontTools collects nothing, says so once, and the build continues
(`render/pdf_size.py` treats its own optional module the same way).
"""

from __future__ import annotations

import functools
import hashlib
import importlib.util
import io
import os
import re
import struct
from array import array
from typing import Any

from lib import _log
from pypdf import PdfReader

MODULE = "fontTools"

# 128 bits: the birthday bound over one book's few million glyphs is far below the
# chance of any other silent defect, and a digest is cheaper to carry than the payload
IDENTITY_BYTES = 16
# TrueType glyph flag: the point sits on the outline rather than on a control point
ON_CURVE = 0x01
# One hexadecimal operand of a CMap operator, `<...>` in the `/ToUnicode` stream
HEX_TOKEN = re.compile(r"<([0-9A-Fa-f]+)>")

# Every distinct outline, hashed once: a part keeps tens of thousands of empty
# placeholder glyphs, and without this the same digest would be a new object per code
_IDENTITIES: dict[bytes, bytes] = {}


@functools.lru_cache(maxsize=1)
def available() -> str | None:
    """fontTools' version, or None when this host has none (see `pdf_size.available`).

    The probe runs once per process and says so here: a host without the module collects
    nothing from any of its hundred-odd parts, and the same sentence once per part reads
    as a defect of the parts rather than of the host.
    """
    try:
        spec = importlib.util.find_spec(MODULE)
    except (ImportError, ValueError):
        spec = None
    if spec is None:
        _log.get_logger("render.pdf_font_map").info(
            "未安装 %s，跳过字体映射采集（交付文件不变）", MODULE
        )
        return None
    import fontTools  # noqa: PLC0415 - only needed once a part is collected

    return str(fontTools.version)


def collect_part(part: str, reader: PdfReader | None = None) -> dict:
    """One part's face tables, keyed by the digest of the face's font program.

    `reader` is the parse the caller already opened for the part's page texts; without
    one this reads the file itself. The result is empty when the host cannot collect
    (no fontTools): the part then has no tables, which `unaccounted` reports, and the
    build is unaffected either way.
    """
    tables: dict[str, dict] = {}
    if available() is None:
        return tables
    for font in _faces(reader if reader is not None else PdfReader(part)):
        program = _program(_descendant(font))
        if program is None:
            continue  # nothing embedded to map; `unaccounted` names these faces
        digest = hashlib.sha256(program).hexdigest()
        tables[digest] = _table(font, program, digest)
    return tables


def unaccounted(tables: list[dict], parts: list[str]) -> list[str]:
    """The gaps the tables leave, one line each; empty means every face is described.

    Two gaps matter, both silent if nobody looks: a face whose program is embedded in a
    part but absent from that part's table (its codes would have to be guessed), and a
    face the collector could describe only by the reason it could not. A face that embeds
    no TrueType program at all is not a gap — there is nothing to carry across the merge.
    """
    problems: list[str] = []
    for index, part in enumerate(parts):
        table = tables[index] if index < len(tables) else {}
        name = os.path.basename(part)
        for digest, face in _part_programs(part):
            record = table.get(digest)
            if record is None:
                problems.append(f"{name}: 面 {face} 没有映射表")
            elif record.get("skip"):
                problems.append(f"{name}: 面 {face} 未采集（{record['skip']}）")
    return problems


def _faces(reader: PdfReader) -> list[Any]:
    """Every distinct font dictionary the part's pages draw with."""
    found: dict[int, Any] = {}
    for page in reader.pages:
        resources = page.get("/Resources") or {}
        fonts = resources.get("/Font") or {}
        for key in fonts:
            font = fonts[key].get_object()
            found[id(font)] = font
    return list(found.values())


def _descendant(font: Any) -> Any | None:
    """The CIDFont of a Type0 font; None for anything whose codes this cannot read.

    A simple font's one-byte codes with `/Widths` are a different mapping problem; the
    merge cannot rewrite those, so they are reported as faces without a table.
    """
    if str(font.get("/Subtype", "")) != "/Type0":
        return None
    kids = font.get("/DescendantFonts") or []
    return kids[0].get_object() if kids else None


def _program(cid_font: Any | None) -> bytes | None:
    """The embedded TrueType program's bytes, or None when there is none to read."""
    if cid_font is None:
        return None
    descriptor = cid_font.get("/FontDescriptor")
    stream = descriptor.get_object().get("/FontFile2") if descriptor is not None else None
    if stream is None:
        return None
    try:
        return stream.get_object().get_data()
    except Exception:  # a program that cannot be decoded cannot be mapped either
        return None


def _part_programs(part: str) -> list[tuple[str, str]]:
    """(program digest, face name) for every face in one part that embeds a program."""
    out: list[tuple[str, str]] = []
    for font in _faces(PdfReader(part)):
        program = _program(_descendant(font))
        if program is not None:
            out.append((hashlib.sha256(program).hexdigest(), str(font.get("/BaseFont") or "")))
    return out


def _table(font: Any, program: bytes, digest: str) -> dict:
    """The mapping one part's face contributes: identity, width and Unicode per code.

    A face whose codes cannot stand for its glyph ids is described by `skip` instead:
    the codes in a content stream address the program through those two dictionaries, so
    a table read past them would be a guess.
    """
    record: dict[str, Any] = {
        "face": str(font.get("/BaseFont") or "").split("+", 1)[-1],
        "base_font": str(font.get("/BaseFont") or ""),
        "program": digest,
        "glyphs": (),
        "widths": array("d"),
        "unicode": {},
        "skip": "",
    }
    cid_font = _descendant(font)
    if cid_font is None or str(font.get("/Encoding", "")) != "/Identity-H":
        record["skip"] = f"编码 {font.get('/Encoding')} 不是 /Identity-H"
        return record
    if str(cid_font.get("/CIDToGIDMap", "")) != "/Identity":
        record["skip"] = f"/CIDToGIDMap {cid_font.get('/CIDToGIDMap')} 不是 /Identity"
        return record
    glyphs, reason = _glyph_identities(program)
    if glyphs is None:
        record["skip"] = reason
        return record
    record["glyphs"] = glyphs
    record["widths"] = _widths(cid_font, len(glyphs))
    record["unicode"] = _unicode(font)
    return record


def _glyph_identities(program: bytes) -> tuple[tuple[bytes, ...] | None, str]:
    """(one outline digest per glyph id, reason it could not be read)."""
    from fontTools.ttLib import TTFont  # noqa: PLC0415 - optional dependency

    try:
        font = TTFont(io.BytesIO(program), lazy=True)
        glyf = font["glyf"]
        return tuple(_identity(glyf, name) for name in font.getGlyphOrder()), ""
    except Exception as exc:  # a CFF program has no `glyf`, a broken one no order
        return None, f"读不出 TrueType 字形（{exc}）"


def _identity(glyf: Any, name: str) -> bytes:
    """A digest of one glyph's outline: its coordinates, contour ends and curve flags.

    `getCoordinates` draws a composite through its components first, so the digest
    describes the outline a reader sees rather than the component ids this subset
    happened to assign. Points that differ in place, contours that differ in where they
    end, and points that differ in being on or off the curve all change the digest; the
    codes the part uses do not.
    """
    glyph = glyf[name]
    if glyph.numberOfContours == 0:
        # a placeholder draws nothing, and so does the space: the digest of no points is
        # the one identity this face reuses most, tens of thousands of codes at a time
        return _interned(b"")
    coordinates, endpoints, flags = glyph.getCoordinates(glyf)
    payload = bytearray(struct.pack(f">{len(endpoints)}H", *endpoints))
    points = [value for point in coordinates for value in point]
    payload += struct.pack(f">{len(points)}d", *points)
    payload += bytes(1 if flag & ON_CURVE else 0 for flag in flags)
    return _interned(bytes(payload))


def _interned(payload: bytes) -> bytes:
    """The digest of one outline, shared by every code that draws it."""
    digest = _IDENTITIES.get(payload)
    if digest is None:
        digest = hashlib.blake2b(payload, digest_size=IDENTITY_BYTES).digest()
        _IDENTITIES[payload] = digest
    return digest


def _number(value: Any, default: float = 0.0) -> float:
    """One numeric operand, read through an indirect reference if it is one."""
    try:
        return float(value.get_object())
    except (AttributeError, TypeError, ValueError):
        return default


def _widths(cid_font: Any, count: int) -> array:
    """Every code's advance width, in the numbers `/W` and `/DW` are written in.

    `/W` lists exceptions only, so the array starts at `/DW`: the merge writes back the
    same two dictionaries, and a code whose width the part states explicitly is the one
    the merged `/W` has to state again.
    """
    default = _number(cid_font.get("/DW"))
    widths = array("d", [default]) * count
    operands = [
        item.get_object() if hasattr(item, "get_object") else item
        for item in (cid_font.get("/W") or [])
    ]
    index = 0
    while index < len(operands):
        first = int(_number(operands[index]))
        index += 1
        if index >= len(operands):
            break
        entry = operands[index]
        index += 1
        if isinstance(entry, list):  # `c [w1 w2 …]`: consecutive codes, one width each
            for offset, width in enumerate(entry):
                if first + offset < count:
                    widths[first + offset] = _number(width)
            continue
        last = int(_number(entry))
        if index >= len(operands):  # `cfirst clast w` needs its width
            break
        width = _number(operands[index])  # one width for the whole run of codes
        index += 1
        for code in range(first, min(last, count - 1) + 1):
            widths[code] = width
    return widths


def _unicode(font: Any) -> dict[int, str]:
    """Every `code → text` entry the face's `/ToUnicode` states, ranges expanded."""
    stream = font.get("/ToUnicode")
    if stream is None:
        return {}
    return cmap_text(stream.get_object().get_data())


def cmap_text(data: bytes) -> dict[int, str]:
    """A `/ToUnicode` stream's `code → text` entries, ranges expanded.

    Reading the stream is the part two callers share: this module collects each face's
    table, and `render/pdf_marker_text.py` needs the same answer for the face a content
    stream is drawing with. The bytes are the whole input, so a reader that holds its
    fonts in another library's objects can still ask this one parser.
    """
    text = data.decode("latin-1")
    mapping: dict[int, str] = {}
    block = ""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.endswith("beginbfchar"):
            block = "char"
            continue
        if stripped.endswith("beginbfrange"):
            block = "range"
            continue
        if stripped.startswith(("endbfchar", "endbfrange")):
            block = ""
            continue
        tokens = HEX_TOKEN.findall(stripped)
        if block == "char" and len(tokens) >= 2:
            character = _character(tokens[1])
            if character is not None:
                mapping[int(tokens[0], 16)] = character
        elif block == "range" and len(tokens) >= 3 and "[" not in stripped:
            # `<low> <high> <start>`: the run is counted in the destination space, which
            # is what the spec's "increment the operand" means. The `<low> <high> [<…>]`
            # form states one destination per code; it is left unrecorded rather than
            # guessed at, so a later stage reads a gap instead of a wrong character
            low, high, start = int(tokens[0], 16), int(tokens[1], 16), int(tokens[2], 16)
            width = len(tokens[2])
            for code in range(low, high + 1):
                character = _character(format(start + code - low, f"0{width}x"))
                if character is not None:
                    mapping[code] = character
    return mapping


def _character(token: str) -> str | None:
    """The text one CMap destination operand stands for: UTF-16BE, per the spec."""
    try:
        raw = bytes.fromhex(token)
    except ValueError:
        return None
    if len(raw) % 2:
        raw = b"\x00" + raw
    try:
        return raw.decode("utf-16-be")
    except UnicodeDecodeError:
        return None
