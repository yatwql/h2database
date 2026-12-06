#!/usr/bin/env python3
"""Give each face one font program, by welding the parts' subsets into one code space.

Why this exists: the split renderer cuts every face once per part and each cut renumbers
its glyphs, so the merged file carries one program per part — 152 programs of six faces on
this book, and 71% of that is the fallback face which Chromium barely subsets at all. The
parts' codes mean different glyphs, so sharing a program is not a dictionary edit: every
page's content stream has to be re-spelled in the merged code space first. That is what
this module does, and it is the one thing pypdf's merge path never did.

Where the numbers come from: `render/pdf_font_map.py` recorded, per part and per face,
what each code draws (the outline's identity), its width and its character. Those tables
travel from `render_parts` to `merge`, which hands them here. Identity is the outline, so
two parts' codes for the same shape land on one new code whatever they were numbered; the
width and the character are compared too, and a shape that two parts describe differently
abandons the pass rather than picking a winner (`design.md` §R5).

How the program is built, and why welding instead of subsetting: the glyph bytes are
copied out of the parts' own programs — the outlines Chromium drew — into a new program
whose header tables come from one part (that face's first). Composite glyphs have their
component ids rewritten; `hmtx` is rebuilt from the widths the parts stated; `loca` and
`maxp` are recomputed by the writer. No source font file is needed, and no glyph is
re-chosen: re-subsetting from the font file would have to guess which variant Chromium
picked, which no gate could see.

What is said about a pass: the switch is `pdf_font_merge` (off by default, so no book gets
this unless it asks). With it on, a rewrite replaces the merged file only when the page
count survives, every page's text is character-for-character the same, and the file got
smaller — the same shape of rule as `render/pdf_size.py` and `render/pdf_shared_forms.py`.
Anything else (a face without a table, a code the tables cannot explain, a glyph table the
writer cannot read) leaves the file as the merge wrote it and says why in one line, because
a silent no-op reads exactly like a pass that bought nothing. One pass closes with one line
per artifact (`summary_line`), and says nothing else unless it has something to warn about
(codes it had to skip): the cache is consulted inside the pass, so a hit is a parenthesis on
that line rather than a line of its own.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import os
from collections.abc import Callable
from typing import Any

from lib import _config, _log, _stages
from lib import pdf_pages as _pdf_pages
from pypdf import PdfReader
from render import pdf_font_map, pdf_size

SWITCH = "pdf_font_merge"
# CID 0 is `.notdef`: Identity-H codes and TrueType glyph ids are both 16 bits wide, so
# one past this cannot be spelled in a content stream at all
MAX_CODES = 0xFFFF
# a CMap block states at most 100 entries; the spec's limit, not ours
CMAP_BLOCK = 100
# The one code a reader is entitled to read as a word gap. A face whose `/ToUnicode` has
# no space leaves the reader's space code at `" "`, and every glyph spelled 0x20 then
# takes that reader's own space width instead of the `/W` entry — pypdf's gap test counts
# the glyph as 1/5 em wide and inserts a space after it wherever the run moves further.
# So the code is only ever given to the character it names; otherwise it stays unassigned.
SPACE_CODE = 0x20
SPACE = " "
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


def enabled() -> bool:
    """Whether this book asked for one program per face (`pdf_font_merge`).

    `BOOK_PDF_FONT_MERGE=0/1` overrides the book for one run: the weld costs about half
    a minute per artifact and buys 31% of its size, which is a release decision rather
    than something every preview should pay for.
    """
    override = os.environ.get("BOOK_PDF_FONT_MERGE", "").strip().lower()
    if override in ("0", "false", "no", "off"):
        return False
    if override in ("1", "true", "yes", "on"):
        return True
    return bool(_config.THRESHOLDS.get(SWITCH, False))


CACHE_DIR = "weld"
PROGRAM_MAGIC = (b"\x00\x01\x00\x00", b"true", b"OTTO", b"ttcf")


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
    id) it draws; the widths and the characters are the rest of what `_weld` reads, and the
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


def _face_program(plan: dict, program: Callable[[str], bytes]) -> tuple[bytes, str, bool]:
    """One face's welded program: from the cache when the inputs are unchanged.

    `_weld` is a pure function of the plan and the parts' programs, and it is nearly the
    whole cost of the pass (61s of `to_pdf`'s 152s on this book). A hit skips it and hands
    back the very bytes a weld would have produced, so the pass writes what it wrote last
    time rather than something merely equivalent.
    """
    key = weld_key(plan)
    if cache_enabled():
        cached = cached_program(key)
        if cached is not None:
            return cached, "", True
    program_bytes, problem = _weld(plan, program)
    if not problem and cache_enabled():
        store_program(key, program_bytes)
    return program_bytes, problem, False


def _weld_all(plans: dict, program, log, name: str, result: dict) -> dict | None:
    """Every face's program, or None when one of them cannot be welded.

    Says nothing here: the cache is consulted per face *inside* one pass, so a hit count
    said at this point reads as a pass of its own and the artifact then looks welded
    twice. The count travels in `result` and is said once, in `summary_line`.
    """
    welded: dict[str, bytes] = {}
    reused = 0
    for face, plan in plans.items():
        program_bytes, face_problem, hit = _face_program(plan, program)
        if face_problem:
            result["reason"] = f"面 {face} 焊接失败（{face_problem}）"
            log.info("字体合并放弃：%s（%s）", name, result["reason"])
            return None
        reused += int(hit)
        welded[face] = program_bytes
    result["reused"] = reused
    result["reused_of"] = len(plans)
    return welded


def summary_line(name: str, result: dict) -> str:
    """The one line one pass says about itself, whichever way its programs arrived.

    A pass that welded and a pass that reused must not read the same, or the saving is
    invisible; and they must not read as two passes either, which is what a reuse note
    printed mid-pass did. So the hit count is a parenthesis on this line.
    """
    line = (
        f"字体合并 {name}：{result['faces']} 面 {result['programs_before']} → "
        f"{result['programs_after']} 份程序，程序存储 {result['stored_before']} → "
        f"{result['stored_after']} B，整档 {result['before']} → {result['after']} B，"
        "逐页文本相同"
    )
    if result.get("reused"):
        line += (
            f"（{result['reused']}/{result['reused_of']} 面直接取自 "
            f"{os.path.relpath(os.path.join(_config.tmp_dir(), CACHE_DIR), _config.TOOLCHAIN_ROOT)}）"
        )
    return line


def disabled_result() -> dict:
    """What a build that never ran the pass reports: the switch, not a failure."""
    return {"applied": False, "reason": f"{SWITCH} 关闭"}


def signature(pdf_path: str) -> dict:
    """Size and modification time: what makes a verdict belong to one file.

    A verdict is written while the build is still rewriting the artifact (the outline,
    the TOC links, the text-layer repair and the compression pass all write after the
    weld), so the file it describes has to be named by numbers and not by its name
    alone: the next build that touches the file changes both.
    """
    try:
        info = os.stat(pdf_path)
    except OSError:
        return {}
    return {"size": info.st_size, "mtime_ns": info.st_mtime_ns}


def _summary_path(pdf_path: str) -> str:
    return os.path.join(os.path.dirname(pdf_path), _stages.WELD_SUMMARY)


def _read_editions(path: str) -> dict:
    """The entries on disk; a missing or unreadable summary holds none."""
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return {}
    editions = payload.get("editions") if isinstance(payload, dict) else None
    return editions if isinstance(editions, dict) else {}


def _write_editions(path: str, editions: dict) -> bool:
    """Store the entries; a summary that cannot be written is not a failed build."""
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"editions": editions}, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except OSError:
        return False
    return True


def record(pdf_path: str, result: dict) -> str:
    """Write what one pass decided, beside the PDF it welded; returns that path.

    A delivery closes with its artifact block (`lib/_stages.artifact_lines`), and the
    reason the weld gave up is a log line: the block could show a PDF that grew and no
    cause. The block sits in `lib`, which may not import a renderer, so the decision
    travels as a file. Every build of the artifact rewrites its own entry — and the
    entry carries the file's size and modification time, so a verdict cannot be shown
    for a PDF it was not written about.
    """
    path = _summary_path(pdf_path)
    editions = _read_editions(path)
    editions[os.path.basename(pdf_path)] = {
        "applied": bool(result.get("applied")),
        "reason": str(result.get("reason") or ""),
        "type3": [str(char) for char in result.get("type3") or []],
        **signature(pdf_path),
    }
    return path if _write_editions(path, editions) else ""


def restamp(pdf_path: str) -> None:
    """Re-date the verdict after the passes that rewrite the file in place.

    The last writer calls this (`render/pdf_split.compress_artifact`): the verdict was
    reached mid-pipeline, and what changes afterwards is the file, not the decision —
    the fonts it welded are the fonts it still ships. Without this, the fingerprint
    written at weld time would never match the artifact the block reads.
    """
    path = _summary_path(pdf_path)
    editions = _read_editions(path)
    entry = editions.get(os.path.basename(pdf_path))
    if not isinstance(entry, dict):
        return  # nothing was recorded for this file: there is nothing to re-date
    entry.update(signature(pdf_path))
    _write_editions(path, editions)


def _type3_characters(pdf_path: str) -> list[str]:
    """The characters the file had to draw with a Type3 font, best effort.

    One scan serves both readers: `render/verify_pdf.type3_glyphs` already walks every
    Type3 font's `/ToUnicode` for the FONTS reading, so a second walk here would be a
    copy that can disagree with it. Only a refused pass pays for it, and a file this
    cannot open costs the line its characters rather than the pass its report.
    """
    try:
        from render import verify_pdf  # noqa: PLC0415 - only a refused pass reads this

        return verify_pdf.type3_glyphs(PdfReader(pdf_path))
    except Exception:  # a damaged file is `verify_pdf`'s finding, not this report's
        return []


def merge_fonts(pdf_path: str, tables: list[dict], before_texts: list[str]) -> dict:
    """Weld the merged file's per-part programs into one per face, in place.

    `tables` is what `render_parts` collected (`render/pdf_font_map.py`). `before_texts` is
    every kept page's text, read while its part was rendered (`render/pdf_split.py`): the
    merge copies a page object as it stands, so the merged file reads back the same string
    and the before-side of the text check needs no second pass over the document. Only the
    rewritten file is extracted here, because that reading is the evidence that the remap
    changed no character.

    The rewrite is written beside the file and swapped in only when it keeps the page
    count, keeps every page's text and is smaller (`adoption_problem`); otherwise the
    merged bytes stay and the result says why. Never raises: a failed pass must not fail a
    build.

    The decision is recorded beside the artifact (`record`) either way, so the block a
    delivery closes with can state it without reading the log.
    """
    result = _weld_document(pdf_path, tables, before_texts)
    if not result.get("applied"):
        result["type3"] = _type3_characters(pdf_path)
    record(pdf_path, result)
    return result


def _weld_document(pdf_path: str, tables: list[dict], before_texts: list[str]) -> dict:
    """The pass itself; `merge_fonts` records what it decided and for what reason."""
    result: dict[str, Any] = {
        "applied": False,
        "reason": "",
        "faces": 0,
        "programs_before": 0,
        "programs_after": 0,
        "stored_before": 0,
        "stored_after": 0,
        "before": 0,
        "after": 0,
        "pages": 0,
        "reused": 0,
        "reused_of": 0,
    }
    log = _log.get_logger("render.pdf_font_merge")
    name = os.path.basename(pdf_path)
    if pdf_size.available() is None or pdf_font_map.available() is None:
        result["reason"] = "缺 pikepdf 或 fontTools"
        log.info("字体合并跳过：%s 需要 pikepdf 与 fontTools（%s）", name, result["reason"])
        return result
    plans, problem = _plan(tables)
    unmapped = sum(plan.get("unmapped", 0) for plan in plans.values())
    if unmapped:
        log.info("字体合并：跳过 %d 个码，其字符不在该部分的字形程序里（%s）", unmapped, name)
    if problem:
        result["reason"] = problem
        log.info("字体合并放弃：%s（%s）", name, problem)
        return result
    pdf = _backend()
    tmp = pdf_path + ".merged-fonts.tmp"
    try:
        result["before"] = os.path.getsize(pdf_path)
        result["pages"] = len(before_texts)
        with pdf.open(pdf_path) as document:
            timer = _stages.Timer()
            found, program = _fonts(document, result)
            if not found:
                result["reason"] = found_problem(result, plans)
                log.info("字体合并放弃：%s（%s）", name, result["reason"])
                return result
            welded = _weld_all(plans, program, log, name, result)
            if welded is None:
                return result
            merged = _write(document, plans, welded, found, result)
            # The two halves of the weld are reported apart: the cache only saves the
            # program construction, so "weld" alone never said whether the page rewrite
            # or the whole-document write was the cost.
            timer.step("weld.rewrite")
            if merged:
                result["reason"] = merged
                log.info("字体合并放弃：%s（%s）", name, merged)
                return result
            document.save(
                tmp,
                object_stream_mode=pdf.ObjectStreamMode.generate,
                compress_streams=True,
            )
            timer.step("weld.save")
        result["after"] = os.path.getsize(tmp)
        result["reason"] = adoption_problem(
            before_texts, _texts(tmp), result["before"], result["after"]
        )
        if result["reason"]:
            log.info("字体合并未采用：%s（%s）", name, result["reason"])
            return result
        os.replace(tmp, pdf_path)
        result["applied"] = True
        log.info("%s", summary_line(name, result))
    except Exception as error:  # reported, not raised: the merge path never fails a build
        result["reason"] = f"改写失败（{error}）"
        log.warning("字体合并失败，保留合并结果 %s：%s", name, error)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return result


def _backend():
    """The PDF library, imported where it is used so a host without it still imports us."""
    import pikepdf  # noqa: PLC0415 - the dependency is optional until a pass runs

    return pikepdf


def found_problem(result: dict, plans: dict) -> str:
    """Why the document could not be read as one program per face (or `""`)."""
    return result.get("reason") or "没有可焊接的字体程序"


# ---- the plan: which old code becomes which new code -----------------------


def _plan(tables: list[dict]) -> tuple[dict, str]:
    """One plan per face: its template, its code translation and its new code table."""
    faces: dict[str, list[tuple[str, dict]]] = {}
    for table in tables:
        for digest, record in table.items():
            if record.get("skip"):
                return {}, f"面 {record['face']} 未采集（{record['skip']}）"
            faces.setdefault(record["face"], []).append((digest, record))
    plans: dict[str, dict] = {}
    for face, entries in faces.items():
        plan = _face_plan(face, entries)
        if isinstance(plan, str):
            return {}, plan
        plans[face] = plan
    return plans, ""


def _face_plan(face: str, entries: list[tuple[str, dict]]) -> dict | str:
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
                cid = _allocate(plan, key, digest, code)
                if cid is None:
                    return f"面 {face} 的字形超过 {MAX_CODES}"
            mapping[code] = cid
    return plan


def _allocate(plan: dict, key: tuple, digest: str, gid: int) -> int | None:
    """Give one (outline, width, character) its new code; None past the two-byte limit."""
    if len(plan["sources"]) > MAX_CODES:
        return None
    if len(plan["sources"]) == SPACE_CODE and key[2] != SPACE:
        _unassigned(plan)
    cid = len(plan["sources"])
    plan["cid_of"][key] = cid
    plan["sources"].append((digest, gid))
    plan["widths"].append(key[1])
    plan["text"].append(key[2])
    return cid


def _unassigned(plan: dict) -> None:
    """Leave one code drawing nothing but its `.notdef` placeholder (see `SPACE_CODE`).

    The code keeps the face's default width, which `/W` therefore does not state, and no
    `/ToUnicode` entry — so a reader that asks what the code says finds a gap, never a
    glyph it would measure as one.
    """
    plan["sources"].append(None)
    plan["widths"].append(plan["widths"][0])
    plan["text"].append(None)


# ---- the weld: one program per face ---------------------------------------


def _weld(plan: dict, program: Callable[[str], bytes]) -> tuple[bytes, str]:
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
        cid = _allocate(plan, key, digest, gid)
        if cid is None:
            raise ValueError(f"面 {plan['face']} 的字形超过 {MAX_CODES}")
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


# ---- the rewrite: one dictionary per face, every page re-spelled ----------


def _fonts(document: Any, result: dict) -> tuple[dict, Callable[[str], bytes]]:
    """Every program the document draws with, by digest; plus the digest → bytes reader.

    Keying by the program's bytes is what lets a page be rewritten without knowing which
    part it came from: the font object in front of the page carries the answer.
    """
    found: dict[str, Any] = {}
    stored = 0
    for page in document.pages:
        for font in _page_fonts(page).values():
            program = _program_of(font)
            if program is None:
                result["reason"] = "有字体没有嵌入 TrueType 程序"
                return {}, lambda digest: b""
            digest = hashlib.sha256(program).hexdigest()
            if digest not in found:
                stored += len(program)
                found[digest] = font
    result["programs_before"] = len(found)
    result["stored_before"] = stored
    return found, lambda digest: _program_of(found[digest]) or b""


def _page_fonts(page: Any) -> dict[str, Any]:
    """The page's `/Resources/Font`, through the page tree if the page inherits it."""
    node = page.obj
    while node is not None:
        resources = node.get("/Resources")
        if resources is not None:
            fonts = resources.get("/Font")
            return {str(key): fonts[key] for key in fonts} if fonts is not None else {}
        node = node.get("/Parent")
    return {}


def _program_of(font: Any) -> bytes | None:
    """The embedded TrueType bytes of one Type0 font, or None for anything else."""
    if str(font.get("/Subtype", "")) != "/Type0":
        return None
    kids = font.get("/DescendantFonts") or []
    if not kids:
        return None
    descriptor = kids[0].get("/FontDescriptor")
    stream = descriptor.get("/FontFile2") if descriptor is not None else None
    if stream is None:
        return None
    try:
        return bytes(stream.read_bytes())
    except Exception:  # a stream that cannot be decoded cannot be welded either
        return None


def _write(document: Any, plans: dict, welded: dict, found: dict, result: dict) -> str:
    """Point every page at its face's one dictionary and re-spell its streams.

    Returns the reason the rewrite was abandoned, or `""` when it was written.
    """
    merged: dict[str, Any] = {}
    translations: dict[str, dict[int, int]] = {}
    for face, plan in plans.items():
        digests = [digest for digest in plan["codes"] if digest in found]
        if not digests:
            return f"面 {face} 的程序不在文件里"
        font = _face_dictionary(document, plan, welded[face], found[digests[0]])
        result["programs_after"] = result.get("programs_after", 0) + 1
        result["stored_after"] = result.get("stored_after", 0) + len(welded[face])
        for digest, mapping in plan["codes"].items():
            translations[digest] = mapping
            merged[digest] = font
    result["faces"] = len(plans)
    for page in document.pages:
        if not _rewrite_page(document, page, merged, translations):
            return "内容流里出现了映射表解释不了的码位"
    return ""


def _face_dictionary(document: Any, plan: dict, program: bytes, template_font: Any) -> Any:
    """The Type0 font for one face: one program, one width table, one CMap."""
    pdf = _backend()
    stream = pdf.Stream(document, program)
    stream["/Length1"] = len(program)
    descriptor = pdf.Dictionary(template_font["/DescendantFonts"][0]["/FontDescriptor"])
    descriptor["/FontFile2"] = stream
    cid_font = pdf.Dictionary(template_font["/DescendantFonts"][0])
    cid_font["/FontDescriptor"] = descriptor
    cid_font["/CIDToGIDMap"] = pdf.Stream(document, _cid_to_gid(plan))
    cid_font["/W"] = pdf.Array(_widths(plan, float(cid_font.get("/DW", 1000))))
    font = pdf.Dictionary(template_font)
    font["/Encoding"] = pdf.Name("/Identity-H")
    font["/DescendantFonts"] = pdf.Array([cid_font])
    font["/ToUnicode"] = pdf.Stream(document, _cmap(plan))
    return document.make_indirect(font)


def _cid_to_gid(plan: dict) -> bytes:
    """One glyph id per new code, written as a stream rather than `/Identity`.

    The codes are allocated in program order today, so this is the identity mapping — but
    a CMap that states it keeps the dictionary honest if the order ever changes.
    """
    import struct

    pairs = [0] + list(range(1, len(plan["sources"])))
    return struct.pack(f">{len(pairs)}H", *pairs)


def _widths(plan: dict, default: float) -> list:
    """`/W` for the new codes: runs of codes whose width is not the default, or none.

    The array is flat — `cfirst clast w` repeated — because that is the form pypdf reads
    back into per-code widths; a list per run would be an array of arrays and be ignored.
    """
    out: list[Any] = []
    total = len(plan["widths"])
    cid = 0
    while cid < total:
        width = plan["widths"][cid]
        if width == default:
            cid += 1
            continue
        last = cid
        while last + 1 < total and plan["widths"][last + 1] == width:
            last += 1
        out += [_number(cid), _number(last), _number(width)]
        cid = last + 1
    return out


def _number(value: float) -> int | float:
    return int(value) if float(value).is_integer() else float(value)


def _cmap(plan: dict) -> bytes:
    """`/ToUnicode` with one single-code entry per leaf, exactly as the parts stated it.

    No multi-code ranges: the text-layer repair only splits a range that holds a single
    code (`render/pdf_text_layer.py`), so a range would turn a character it cannot fix
    into a `blocked` line for the whole face (`design.md` §R6).
    """
    entries = [
        (cid, text)
        for cid, text in enumerate(plan["text"])
        if text is not None and len(text.encode("utf-16-be")) <= 4
    ]
    lines = [
        "/CIDInit /ProcSet findresource begin",
        "12 dict begin",
        "begincmap",
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
        "/CMapName /Adobe-Identity-UCS def",
        "/CMapType 2 def",
        "1 begincodespacerange",
        "<0000> <FFFF>",
        "endcodespacerange",
    ]
    for start in range(0, len(entries), CMAP_BLOCK):
        block = entries[start : start + CMAP_BLOCK]
        lines.append(f"{len(block)} beginbfchar")
        for cid, text in block:
            lines.append(f"<{cid:04X}><{text.encode('utf-16-be').hex().upper()}>")
        lines.append("endbfchar")
    lines += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
    return "\n".join(lines).encode("latin-1")


def _rewrite_page(document: Any, page: Any, merged: dict, translations: dict) -> bool:
    """Re-spell one page (and the forms it draws) in the merged code spaces."""
    fonts = _page_fonts(page)
    resources = _page_resources(page)
    if resources is None:
        return True
    codes: dict[str, dict[int, int] | None] = {}
    for key, font in fonts.items():
        digest = _digest_of(font)
        codes[key] = translations.get(digest)
        if digest in merged:
            resources["/Font"][key] = merged[digest]
    instructions = pikepdf_parse(document, page.obj.get("/Contents"))
    if instructions is None:
        return False
    rewritten = _recode_stream(instructions, codes, document)
    if rewritten is None:
        return False
    page.obj["/Contents"] = document.make_stream(rewritten)
    return _rewrite_forms(document, resources, translations)


def _page_resources(page: Any) -> Any:
    """The page's own `/Resources`, looked up through the page tree if inherited."""
    node = page.obj
    while node is not None:
        resources = node.get("/Resources")
        if resources is not None:
            return resources
        node = node.get("/Parent")
    return None


def _digest_of(font: Any) -> str:
    program = _program_of(font)
    return hashlib.sha256(program).hexdigest() if program is not None else ""


def pikepdf_parse(document: Any, contents: Any) -> list | None:
    """The instruction list of a page's content stream (None when it cannot be parsed)."""
    pdf = _backend()
    try:
        return list(pdf.parse_content_stream(contents if contents is not None else pdf.Array()))
    except Exception:
        return None


def _recode_stream(instructions: list, codes: dict, document: Any) -> bytes | None:
    """The same instructions with every text string re-spelled; None when a code is lost.

    `codes` is per resource name — that page's font named `/F21` translated into its
    face's new code space — because one page may draw with several faces and the codes
    of one say nothing about the other's.
    """
    pdf = _backend()
    current = ""
    out = []
    for instruction in instructions:
        operands = list(instruction.operands)
        operator = str(instruction.operator)
        if operator == "Tf":
            current = str(operands[0])
            out.append(instruction)
            continue
        indices = {"Tj": [0], "TJ": [0], "'": [0], '"': [2]}.get(operator)
        if indices is None:
            out.append(instruction)
            continue
        mapping = codes.get(current)
        if mapping is None:
            return None  # a text string drawn with a font the tables do not explain
        for index in indices:
            moved = _recode_operand(operands[index], mapping)
            if moved is None:
                return None
            operands[index] = moved
        out.append(pdf.ContentStreamInstruction(operands, pdf.Operator(operator)))
    return pdf.unparse_content_stream(out)


def _recode_operand(operand: Any, mapping: dict[int, int]) -> Any:
    """One text operand in the merged code space; None when a code is not in the table."""
    pdf = _backend()
    if isinstance(operand, pdf.Array):
        moved = [_recode_operand(item, mapping) for item in operand]
        return None if any(item is None for item in moved) else pdf.Array(moved)
    if isinstance(operand, pdf.String):
        data = _recode_string(bytes(operand), mapping)
        return None if data is None else pdf.String(data)
    return operand


def _recode_string(data: bytes, mapping: dict[int, int]) -> bytes | None:
    """One string's two-byte codes, re-spelled; None for an odd length or an unknown code."""
    if len(data) % 2:
        return None
    out = bytearray()
    for index in range(0, len(data), 2):
        code = (data[index] << 8) | data[index + 1]
        cid = mapping.get(code)
        if cid is None:
            return None
        out += bytes((cid >> 8, cid & 0xFF))
    return bytes(out)


def _rewrite_forms(document: Any, resources: Any, translations: dict) -> bool:
    """Forms draw text too, and they carry their own `/Resources` (`design.md` §3.4)."""
    xobjects = resources.get("/XObject") if resources is not None else None
    if xobjects is None:
        return True
    for key in xobjects:
        form = xobjects[key]
        if str(form.get("/Subtype", "")) != "/Form":
            continue
        form_resources = form.get("/Resources")
        if form_resources is None:
            continue
        fonts = {
            str(name): form_resources["/Font"][name] for name in (form_resources.get("/Font") or {})
        }
        instructions = pikepdf_parse(document, form)
        if instructions is None:
            return False
        if not fonts:
            continue
        codes = {key: translations.get(_digest_of(font)) for key, font in fonts.items()}
        rewritten = _recode_stream(instructions, codes, document)
        if rewritten is None:
            return False
        form.write(rewritten)
    return True


# ---- what a reader copies ------------------------------------------------------


def _texts(pdf_path: str) -> list[str]:
    """Every page's text of the rewritten file, whitespace kept.

    One pass, in this process, over the file the rewrite just wrote: this is the reading
    the adoption rule books as its evidence, so it is taken from the artifact itself and
    not from anything the rewrite could have talked itself into.
    """
    try:
        # The shared page-text cache, not a private pass: the outline and both
        # verifiers read the same file version next, and this book's 848 pages cost
        # ~8 s per extraction. The key is the file's identity, so a rewritten file
        # is still a different reading — the evidence stays the artifact's own text.
        return _pdf_pages.cached_page_texts(pdf_path)
    except Exception:
        try:
            return [page.extract_text() or "" for page in PdfReader(pdf_path).pages]
        except Exception:
            return []


def adoption_problem(
    before: list[str], after: list[str], before_bytes: int, after_bytes: int
) -> str:
    """Why the rewritten file may not replace the merged one, or `""` when it may.

    Three conditions, all needed: the page count survives (a truncated file is also a
    smaller file), every page's text is character-for-character the same (a code pointed
    at the wrong glyph is a different character, whatever the file's size says), and the
    file got smaller (otherwise the pass bought nothing and only risked the merge). A
    reading that failed comes back empty and is therefore a page-count mismatch: no
    reading is not the same reading.
    """
    if len(after) != len(before):
        return f"页数变了（{len(before)} → {len(after)}）"
    if after != before:
        return _text_gap(before, after)
    if after_bytes >= before_bytes:
        return "没有更小"
    return ""


def _text_gap(before: list[str], after: list[str]) -> str:
    """The first page whose text differs, with the size of the difference."""
    for index, (old, new) in enumerate(zip(before, after, strict=True)):
        if old != new:
            return f"第 {index + 1} 页文本不同（{len(old)} → {len(new)} 字符）"
    return "逐页文本不同"
