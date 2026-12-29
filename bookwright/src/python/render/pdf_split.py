#!/usr/bin/env python3
"""Render the PDF one H1 chapter at a time, then merge.

Why this exists: printing the whole document in one `page.pdf()` call is subject
to a whole-page fit-to-scale step that normalises density — page margins, column
width and font size all landed inside 725–754 pages whatever the value, and a
*larger* body font produced *fewer* pages (impossible without a hidden scale).
Rendering each chapter into its own page box keeps every chapter at 1:1, so the
typography decides pagination again, and the outline is computed from chapter
page offsets instead of searching layout-dependent markers.
"""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
import tempfile
from typing import Any

from lib import _browser, _config, _log, _stages
from lib import layout as _layout
from pypdf import PdfReader, PdfWriter
from render import pdf_font_map, pdf_font_merge, pdf_size
from render.pdf_markers import INJECT_JS, MARKER_RE

PDF_TOOL_TIMEOUT = 600

SPLIT_JS = """() => {
    const content = document.getElementById('content');
    if (!content) return [];
    const html = content.innerHTML;
    // split at H1 boundaries; the first chunk may be empty
    const chunks = html.split(/(?=<h1\\b)/i).map(s => s.trim()).filter(Boolean);
    return chunks.map(chunk => {
        const holder = document.createElement('div');
        holder.innerHTML = chunk;
        const heads = [...holder.querySelectorAll('h1, h2, h3, h4')].map(h => ({
            level: parseInt(h.tagName.substring(1)),
            text: h.textContent.trim(),
        }));
        return {html: chunk, headings: heads};
    });
}"""

# The width a part's content asks the sheet for. Laid out in a hidden box of exactly the
# printable width (the same `@page` box the stylesheet builds), so a table whose columns
# cannot shrink below the column overflows the probe the way it overflows the paper.
#
# What this returns is a prediction, not a reading: the browser answers an over-wide part
# by scaling the whole part down, but its answer is not the box division, and the two have
# disagreed by a third (a part predicted at 0.46 printed at 0.67). The scale a page
# actually has is read off the produced file (`page_scales`), so a probe answer is only
# ever logged as a prediction.
#
# Only tables are probed: a listing sits in a horizontal scroller by design
# (`.code-content { overflow-x: auto }`) and the sheet never widens for it, while a table
# has no scroller and `table-layout: auto` lets its minimum content width walk past the
# column. Probing "everything that overflows the box" named half the book.
PART_WIDTH_JS = """(box) => {
    const content = document.getElementById('content');
    if (!content) return null;
    const probe = document.createElement('div');
    probe.style.cssText = 'position:absolute;left:-200000px;top:0;visibility:hidden;'
        + 'margin:0;padding:0;max-width:none;width:' + box + 'px;';
    probe.innerHTML = content.innerHTML;
    document.body.appendChild(probe);
    let widest = box;
    for (const table of probe.querySelectorAll('table')) {
        widest = Math.max(widest, table.getBoundingClientRect().width);
    }
    probe.remove();
    return widest;
}"""


def printable_box() -> float:
    """The sheet's printable width in CSS pixels — the budget a part is laid out in.

    Read from the same `Layout` the stylesheet's `@page` box is built from
    (`render/html_shell.py`), so the number a part is measured against cannot drift from
    the margins it is printed with.
    """
    layout, _problems = _layout.Layout.from_mapping(_config.THRESHOLDS)
    return float(layout.printable_width_px())


PT_PER_CSS_PX = 72.0 / 96.0
"""PDF points in one CSS pixel: the sheet is laid out at 96 px per inch and a PDF unit
is 1/72 inch, so a page printed at 1:1 maps one pixel to 0.75 pt."""

PAGE_TRANSFORM_RE = re.compile(rb"(?m)^(-?[\d.]+) 0 0 (-?[\d.]+) [-\d.]+ [-\d.]+ cm")
CONTENT_TRANSFORM_RE = re.compile(rb"q\s+([\d.]+) 0 0 [\d.]+ ")

SHRINK_TOLERANCE = 0.001
"""How far below 1:1 a part has to read before it counts as shrunk: the transform is
written with eight significant digits, so a page whose content fits comes back within
this of 1.0 and must not be reported as a part the printer shrank."""

# One string, defined where the reader filters on it: two copies that must stay
# byte-equal fail silently — the filter drops every real row. Re-exported here for the
# renderer's callers.
MEASURED_FROM = _stages.MEASURED_FROM
"""What a scale row says about itself: it was read off the produced PDF's own content
stream, so nobody has to trust a number the renderer computed about itself."""

PREDICTION_PREFIX = "预判（DOM 探针，非实测）"
"""How a probe answer introduces itself. It is never printed in the artifact block, and
the word for it is not the word for a reading."""

FRONT_PART = "前置"
"""The name the front part carries in the report: cover and printed TOC."""

UNREAD_NO_SHEETS = "该分部不含正文页，无可读变换"
"""Why a part has no reading: the part printed no body sheet of its own, so there is
no content to measure — a narrowed part of the book, not a page the build lost.

Worded apart from `UNREAD_NO_TRANSFORM` because the two ask different things of the
reader: a part with no body sheets prints nothing (nothing to look at), while a part
whose sheets came back without a page transform is a reading that failed (something to
fix). Neither is a page count: what a part holds is `pages`, and the book's own count is
the sum of the parts (`page_count_gap`).
"""

UNREAD_NO_TRANSFORM = "页面变换全部读不出"
"""Why a part has no reading: every sheet it holds came back without a page transform."""


def _page_scale(stream: bytes) -> float | None:
    """One page's content scale, 1.0 for a page whose content fits the printed column.

    Chromium scales a page's content down — never up — when what it holds is wider than
    the box, and the scale lands in the content transform it writes after the first `q`.
    The transform written before it maps the sheet, and the two compose to points per
    pixel; dividing that product by its 1:1 value (`PT_PER_CSS_PX`) leaves the printer's
    own shrink factor alone. The 1:1 value is derived from the page transform rather than
    written down, because a page that fits its box is exactly what 1.0 has to mean.
    """
    page = PAGE_TRANSFORM_RE.search(stream)
    content = CONTENT_TRANSFORM_RE.search(stream)
    if page is None or content is None:
        return None
    try:
        reference = PT_PER_CSS_PX / float(page.group(1))
        return float(content.group(1)) / reference
    except (ValueError, ZeroDivisionError):
        return None


def page_scales(pdf_path: str, reader: PdfReader | None = None) -> list[float | None]:
    """Each page's scale as the produced file records it; None where it cannot be read.

    Read off the content stream the page ships with, so the number is the printer's own:
    a shrink this returns is one a reader of the deliverable can see in the type. `reader`
    is a parse of the same file, handed in when the caller already has one.
    """
    pages = reader.pages if reader is not None else PdfReader(pdf_path).pages
    scales: list[float | None] = []
    for page in pages:
        try:
            contents = page.get_contents()
            stream = contents.get_data() if contents is not None else b""
        except Exception:  # a stream that will not decode is a page without a reading
            stream = b""
        scales.append(_page_scale(stream))
    return scales


def part_scales(spans: list[dict], scales: list[float | None]) -> list[dict]:
    """The parts the produced file prints below 1:1, each with the pages that read so.

    `spans` is `render_parts`' own part boundaries — `name`, `start` and `pages` as the
    merge wrote them — and `scales` is `page_scales` on the merged file, so the grouping
    is the renderer's and the number is the file's. A part is reported at its smallest
    page, and its count is the pages that read at that scale (within `SHRINK_TOLERANCE`),
    not the part's whole extent: one over-wide sheet already prints that chapter's type
    smaller than its neighbours', while the pages beside it still read 1:1.

    A page whose transform cannot be read has no scale, and a part left without a single
    reading cannot be judged at all. Both stay out of the rows, and one line at the end
    says how much of the file went unread and names the parts it could not speak for
    (`unread_spans`): silence there would read as "nothing shrank", and a bare count of
    the parts would leave the reader without the chapter to look at.
    """
    rows: list[dict] = []
    unread_pages = 0
    for span in spans:
        start = int(span.get("start") or 0)
        count = int(span.get("pages") or 0)
        measured = [scale for scale in scales[start : start + count] if scale is not None]
        unread_pages += count - len(measured)
        if not measured:
            continue
        scale = min(measured)
        if scale >= 1.0 - SHRINK_TOLERANCE:
            continue
        pages = sum(1 for value in measured if value <= scale + SHRINK_TOLERANCE)
        rows.append(
            {
                "name": span.get("name") or "未命名",
                "scale": round(scale, 4),
                "percent": round(scale * 100, 1),
                "pages": pages,
                "measured_from": MEASURED_FROM,
            }
        )
    unread = unread_spans(spans, scales)
    reportable = [part for part in unread if int(part.get("pages") or 0) > 0]
    if unread_pages or reportable:
        named = "；".join(unread_line(part) for part in reportable)
        _log.get_logger("render.pdf_split").warning(
            "缩放读数：%d 页无可读变换，%d 个分部没有读数：%s",
            unread_pages,
            len(reportable),
            named or "每个分部仍有读数，只是个别页不可读",
        )
    return rows


def unread_line(part: dict) -> str:
    """One unread part said where the reader can find it: place in the book, then why.

    A warning about a chapter is worth what its name and place are worth: the name is
    what to open, the place is where it sits in the file. A part with no body sheets has
    nothing else to say — it occupies no page, it sits between two — so its place is
    worded as the sheet it follows rather than as a page range it does not have.
    """
    start = int(part.get("start") or 0)
    count = int(part.get("pages") or 0)
    if count == 0:
        place = f"整册第 {start} 页之后" if start else "整册开头"
    else:
        place = f"整册第 {start + 1}–{start + count} 页"
    return f"{part['name']}（{place}，{part['reason']}）"


def page_count_gap(spans: list[dict], total_pages: int) -> int:
    """Sheets the parts do not account for: 0 when the book is the sum of its parts.

    `spans` is what the merge says it wrote and `total_pages` is what the produced file
    holds. The two agree unless a sheet was written with no part or dropped from one,
    which is the one arithmetic that tells 「这一部没有印出正文页」 from 「这次构建丢了页」：the
    two look the same in a log that only says a reading is missing. Nothing is judged on
    it — a mismatch is reported, because a reading the parts cannot be summed into is a
    defect worth a line, not a reason to fail a build.
    """
    return total_pages - sum(int(span.get("pages") or 0) for span in spans)


def unread_spans(spans: list[dict], scales: list[float | None]) -> list[dict]:
    """The parts this reading cannot speak for: one record each, with why it is missing.

    A part is either measured (`part_scales`) or named here — never both, and the whole
    of `spans` is covered by the two of them. Naming matters because a bare count reports
    that a gap exists without the chapter it is about, and the chapter is what a reader
    has to open. So the record carries the part's place as well as its name
    (`unread_line`). `reason` is one of `UNREAD_NO_SHEETS` and `UNREAD_NO_TRANSFORM`, and
    it is not decoration: one of the two says the transform could not be read, and the
    other says the part carries no body sheet to read in the first place.
    """
    out: list[dict] = []
    for span in spans:
        start = int(span.get("start") or 0)
        count = int(span.get("pages") or 0)
        if any(scale is not None for scale in scales[start : start + count]):
            continue
        out.append(
            {
                "name": str(span.get("name") or "未命名"),
                "start": start,
                "pages": count,
                "reason": UNREAD_NO_SHEETS if count == 0 else UNREAD_NO_TRANSFORM,
            }
        )
    return out


def prediction_line(name: str, scale: float) -> str:
    """A probe answer worded so it cannot be read as what the page does.

    The probe asks the browser how wide the part's tables want to be; the browser's
    answer on paper is its own scale, which is what `page_scales` reads afterwards. The
    two are logged apart for that reason, and only the reading reaches the artifact block.
    """
    return f"{PREDICTION_PREFIX}：{name} ≈{scale:.3f}"


def _part_name(part: dict, index: int) -> str:
    """A part's chapter title, the name a reader of the warning line knows it by."""
    for head in part.get("headings") or []:
        text = str(head.get("text") or "")
        if head.get("level") == 1 and text:
            # the outline markers are drawn inside the heading, so the title reads with them
            return MARKER_RE.sub("", text).strip() or f"part-{index:03d}"
    return f"part-{index:03d}"


def _strip_ws(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _page_texts(pdf_path: str, reader: PdfReader | None = None) -> list[str]:
    """Each page's text as the extractor spells it; `reader` is a parse of the same file.

    Whitespace is kept, because this text travels to the merge as the weld's before-side
    and is compared character for character with the text of the rewritten file. The
    callers that only ask whether a sheet says anything strip it where they look.
    """
    pages = reader.pages if reader is not None else PdfReader(pdf_path).pages
    return [page.extract_text() or "" for page in pages]


def render_parts(
    page, work_dir: str, pdf_kwargs: dict, headings: list[dict]
) -> tuple[list[tuple[str, list[int], list[str]]], list[dict], list[dict], list[dict]]:
    """Render front matter and every chapter; returns (parts, outline entries, tables, spans).

    Each part is `(path, pages to keep, and every page's text)`. The text is read here
    anyway — it is what decides which sheets a reader would turn past — and it travels to
    the merge, which hands it to the weld as the before-side of its text check.
    The sheets a reader would turn past are not removed here: rewriting every part costs a
    full pypdf read and write each (the fonts get re-serialised), ~20–30s for sixteen
    parts, and `merge` has to read them anyway. The keep lists travel to the merge, which
    writes the file once.

    The tables are `render/pdf_font_map.py`: one per part, keyed by the digest of the
    face's font program, recording what that part's codes meant. They come off the same
    parse as the page texts, and they describe the parts without changing them — the
    bytes on disk are the ones `page.pdf` wrote.

    `spans` is where each part lands in the merged file — `name`, `start` and `pages` —
    so a scale read off the produced PDF can be attributed to the chapter it describes
    (`part_scales`). The merge writes the kept sheets consecutively in this order, so
    these are the same boundaries the outline is built from.

    Headings are located by the `__hdr_<index>__` markers the caller injects into
    each heading (3px white text, so they survive as real text in the layer). The
    index is global, so the marker maps straight back to `headings` — no title
    search, which used to lose entries to line wrapping and repeated short titles.
    """
    log = _log.get_logger("render.pdf_split")
    box = printable_box()
    # lay the content out at the paper width (A4 at 96dpi) before printing, or
    # Chromium paginates against the 800x600 default viewport and doubles the count
    page.set_viewport_size({"width": 794, "height": 1123})
    # the probe has to see the type the sheet prints: the print rule swaps the font stack,
    # and a part probed in the screen stack is probed in another face
    page.emulate_media(media="print")
    parts = page.evaluate(SPLIT_JS)
    if not parts:
        raise RuntimeError("no chapters found in #content")

    by_index = {h["index"]: h for h in headings if "index" in h}
    seen: set[int] = set()
    rendered: list[tuple[str, list[int], list[str]]] = []
    entries: list[dict] = []
    tables: list[dict] = []
    spans: list[dict] = []
    offset = 0

    front = os.path.join(work_dir, "part-000.pdf")
    page.evaluate(
        "() => { const c = document.getElementById('content'); if (c) c.style.display = 'none'; }"
    )
    page.pdf(path=front, **pdf_kwargs)
    # the front part carries cover + printed TOC and is laid out by the same forced
    # breaks as a chapter, so the same rule applies to it
    front_reader = PdfReader(front)
    front_texts = _page_texts(front, front_reader)
    front_keep = _kept(front_texts)
    rendered.append((front, front_keep, front_texts))
    spans.append({"name": FRONT_PART, "start": offset, "pages": len(front_keep)})
    offset += len(front_keep)
    tables.append(pdf_font_map.collect_part(front, front_reader))

    # the cover and the printed TOC belong to the front part only
    page.evaluate("""() => {
        for (const id of ['cover', 'toc-page']) {
            const el = document.getElementById(id);
            if (el) el.style.display = 'none';
        }
    }""")
    for chapter, part in enumerate(parts, start=1):
        target = os.path.join(work_dir, f"part-{chapter:03d}.pdf")
        page.evaluate(
            '(payload) => { const c = document.getElementById("content");'
            ' c.style.display = "block"; c.innerHTML = payload.html; }',
            part,
        )
        widest = page.evaluate(PART_WIDTH_JS, box)
        if isinstance(widest, (int, float)) and widest > 0:
            log.info("%s", prediction_line(_part_name(part, chapter), min(1.0, box / widest)))
        page.pdf(path=target, **pdf_kwargs)
        reader = PdfReader(target)
        texts = _page_texts(target, reader)
        keep = _kept(texts)
        rendered.append((target, keep, texts))
        spans.append({"name": _part_name(part, chapter), "start": offset, "pages": len(keep)})
        tables.append(pdf_font_map.collect_part(target, reader))

        # the position in `keep`, not the page number in the part: the merge writes the
        # kept sheets consecutively, so a sheet dropped before this one moves it up in
        # the file the outline points into
        for position, local in enumerate(keep):
            # markers are matched without whitespace: a heading's marker is one span, but
            # the extractor may break a line inside it
            for raw in MARKER_RE.findall(_strip_ws(texts[local])):
                marker = int(raw)  # MARKER_RE only matches digits
                head = by_index.get(marker)
                if head is not None and head["index"] not in seen:
                    seen.add(head["index"])
                    entries.append(
                        {
                            "index": head["index"],
                            "level": head["level"],
                            "text": head["text"],
                            "page": offset + position,
                        }
                    )
        offset += len(keep)
    # the page order is not the heading order: a marker drawn inside its heading can be
    # written to the content stream after a later heading on the same page, and an
    # outline built in that order nests a section above its own chapter
    entries.sort(key=lambda entry: entry["index"])
    return rendered, entries, tables, spans


def _kept(texts: list[str]) -> list[int]:
    """Indexes of the sheets a reader would not turn past.

    A part renders one chapter, and a forced page break can emit a sheet with nothing
    on it. Which sheet that is depends on the book's own content, so the rule is not
    "the first page" or "the last page" but "a page a reader would turn past": no text
    at all after removing the invisible markers. A sheet holding any content stays.
    """
    return [
        index
        for index, text in enumerate(texts)
        if re.sub(r"__CONTENT__|__hdr_\d+__", "", text).strip()
    ]


def kept_pages(pdf_path: str) -> list[int]:
    """The same rule, read off one part file; the merge is handed these instead."""
    return _kept(_page_texts(pdf_path))


def merge(
    parts: list[tuple[str, list[int], list[str]]],
    pdf_path: str,
    entries: list[dict],
    tables: list[dict],
) -> int:
    """Concatenate the kept sheets of every part and write the outline once.

    `tables` is what `render_parts` collected alongside the parts (`render/pdf_font_map.py`);
    `render/pdf_font_merge.py` welds the parts' font programs into one per face from it, and
    only when this book asked for that (`pdf_font_merge`, off by default). With the switch
    off the tables are read by nobody and the file is the one the parts already held.

    The kept sheets' text is collected as they are written and travels with them: the merge
    copies a page object as it stands, so a sheet reads the same in its part and in the
    merged file, and the weld can compare the rewritten file against the text the render
    had already taken instead of extracting the merged file a second time.
    """
    writer = PdfWriter()
    before_texts: list[str] = []
    for part, keep, texts in parts:
        wanted = set(keep)
        for index, page_obj in enumerate(PdfReader(part).pages):
            if index in wanted:
                writer.add_page(page_obj)
                before_texts.append(texts[index])

    stack: dict[int, Any] = {}
    for entry in entries:
        parent: Any = None
        for level in sorted(stack):
            if level < entry["level"]:
                parent = stack[level]
        stack[entry["level"]] = writer.add_outline_item(
            title=entry["text"], page_number=entry["page"], parent=parent
        )
        for level in [lvl for lvl in stack if lvl > entry["level"]]:
            del stack[level]
    timer = _stages.Timer()
    # write beside the target and rename when it is whole: a reader — a gate, a
    # snapshot, an operator with ls — must never meet a half-written artifact
    staging = pdf_path + ".tmp"
    writer.write(staging)
    timer.step("merge")
    if pdf_font_merge.enabled():
        pdf_font_merge.merge_fonts(staging, tables, before_texts)
        timer.step("weld")
    else:
        # the artifact block reads the weld's summary, so a run that did not weld says
        # so instead of leaving the previous build's answer beside this one
        pdf_font_merge.record(staging, pdf_font_merge.disabled_result())
    os.replace(staging, pdf_path)
    return len(writer.pages)


def accept_optimised(
    before_pages: int, before_bytes: int, after_pages: int, after_bytes: int
) -> bool:
    """Whether the gs rewrite may replace the merged file.

    Two conditions, both needed: the page count must survive (a truncated file is
    also a smaller file) and the file must actually be smaller (otherwise the pass
    bought nothing and only risked the merge).
    """
    return after_pages == before_pages and after_bytes < before_bytes


def _optimize(pdf_path: str) -> None:
    """Recompress with ghostscript when it is available and the result is sound.

    pypdf's merge cannot share font programs between the parts, so the merged file
    is larger than the sum of its inputs. gs rewrites the whole file and dedupes
    what it can. The rewrite is accepted only when it is smaller *and* still a
    complete PDF with the same page count: an interrupted gs run leaves a
    truncated file that is smaller than the original, and swapping that in
    corrupts the deliverable.

    Every run is logged (command, both sizes, the decision): whether the pass
    actually fires cannot be told from the output file alone, and a silent skip
    reads exactly like a pass that bought nothing.
    """
    log = _log.get_logger("render.pdf_split")
    before_bytes = os.path.getsize(pdf_path)
    before_pages = len(PdfReader(pdf_path).pages)
    gs = shutil.which("gs")
    if not gs:
        log.info(
            "gs 未安装，跳过交付链末端的压缩：%s %d 页 %.2f MB",
            os.path.basename(pdf_path),
            before_pages,
            before_bytes / 1048576,
        )
        return
    tmp = _scratch_path(pdf_path)
    cmd = [
        gs,
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.6",
        "-dPDFSETTINGS=/printer",
        "-dSubsetFonts=true",
        "-dCompressFonts=true",
        "-dDetectDuplicateImages=true",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        f"-sOutputFile={tmp}",
        pdf_path,
    ]
    log.debug("gs 压缩：%s", " ".join(cmd))
    try:
        subprocess.run(cmd, check=True, timeout=PDF_TOOL_TIMEOUT)
        after_bytes = os.path.getsize(tmp)
        after_pages = len(PdfReader(tmp).pages)
        accepted = accept_optimised(before_pages, before_bytes, after_pages, after_bytes)
        log.info(
            "gs 压缩 %s：%d 页 %.2f MB → %d 页 %.2f MB，%s",
            os.path.basename(pdf_path),
            before_pages,
            before_bytes / 1048576,
            after_pages,
            after_bytes / 1048576,
            "已采用" if accepted else "不采用（须同页数且更小）",
        )
        if accepted:
            os.replace(tmp, pdf_path)
    except Exception as exc:
        log.warning("gs 压缩失败，保留合并结果 %s：%s", os.path.basename(pdf_path), exc)
    finally:
        try:
            os.remove(tmp)
        # 临时文件已经不在，正是收尾要的结果
        except OSError:
            pass


def inject_markers(page) -> list[dict]:
    """Add the content and heading markers; returns the heading records."""
    return page.evaluate(INJECT_JS) or []


def _scratch_path(pdf_path: str) -> str:
    """A hidden sibling for the gs rewrite, on the same filesystem.

    It used to be `<pdf>.gs.pdf`, which reads as a deliverable: a build killed between
    the gs run and the replace left a truncated PDF in `dist/`. The name is now hidden
    and dot-prefixed, so `dist/*` and the archive step cannot pick it up, and it stays
    beside the target because `os.replace` is only atomic within one filesystem.
    """
    return os.path.join(
        os.path.dirname(pdf_path) or ".", "." + os.path.basename(pdf_path) + ".gs.tmp"
    )


def compress_artifact(pdf_path: str, patched: bool) -> None:
    """The one compression pass: after every writer, unless the text layer was patched.

    Every step after the merge (the outline, the printed-TOC links, the text-layer
    repair) rewrites the whole file, and each rewrite undoes the previous compression,
    so the pass belongs at the end of the pipeline and nowhere else. `patched` is the
    one exception: ghostscript rebuilds each font's `/ToUnicode` from the glyph it
    knows, so a repaired CMap does not survive it — measured on this book's deliverable,
    the pass after the repair put back all 30 wrong mappings the repair had fixed
    (`煈→版`, `戁→持`, `扢→换`, …) and `TEXT_LAYER` went red (缺 `片`×169, 多 `煈`×521).
    A disabled pass says so: a silent skip reads exactly like a pass that bought nothing,
    and this book leaves the knob off because the pass damages what it is meant to ship.

    Two passes, two questions: `pdf_optimize` asks whether ghostscript may rewrite the
    page (this book says no), `pdf_shrink` asks whether the file's *structure* may be
    compacted, which rewrites no font program and no content stream (`render/pdf_size.py`).
    """
    log = _log.get_logger("render.pdf_split")
    if bool(_config.THRESHOLDS.get("pdf_optimize", False)):
        if patched:
            log.info(
                "文本层已修复，跳过 gs 压缩：%s（gs 按字形重建 ToUnicode，修复会被还原）",
                os.path.basename(pdf_path),
            )
        else:
            _optimize(pdf_path)
    else:
        log.info(
            "pdf_optimize 关闭，不做压缩：%s（gs 会重建 CJK 的 ToUnicode）",
            os.path.basename(pdf_path),
        )
    if bool(_config.THRESHOLDS.get("pdf_shrink", True)):
        pdf_size.shrink(pdf_path)
    # for the delivery edition this is the last writer, so it is also the place the weld's
    # verdict stops describing the file it was reached on and starts describing the
    # artifact that ships; a pipeline that writes afterwards re-dates what it inherited,
    # at its own last writer (`render/print_pdf.py`)
    pdf_font_merge.restamp(pdf_path)


def render_html(
    html_path: str,
    pdf_path: str,
    engine: Any = None,
    pdf_kwargs: dict | None = None,
) -> int:
    """Split-render an HTML file with the layout's own page box; returns pages.

    Every edition goes through here so a printed page is laid out and paginated by
    the same rules whatever the entry point: the viewport is the sheet at 96dpi and
    the page box comes from the stylesheet (`prefer_css_page_size`), which is what
    makes the column and the margins agree.
    """
    if engine is None:
        from playwright.sync_api import sync_playwright as engine
    kwargs = pdf_kwargs or {
        "format": "A4",
        "print_background": True,
        "display_header_footer": False,
        "prefer_css_page_size": True,
    }
    timer = _stages.Timer()
    with engine() as playwright:
        browser = _browser.launch(playwright)
        try:
            page = browser.new_page()
            page.goto(
                "file:///" + str(html_path).replace("\\", "/"),
                wait_until="networkidle",
                timeout=60000,
            )
            page.wait_for_timeout(2000)
            headings = inject_markers(page)
            timer.step("browser")
            return render(page, pdf_path, kwargs, headings)
        finally:
            browser.close()


def render(page, pdf_path: str, pdf_kwargs: dict, headings: list[dict]) -> int:
    """Split-render into a temporary directory, merge, and report the page count.

    The merge is not compressed: three later steps rewrite the file (outline, printed-TOC
    links, text layer), so compressing here would be paid for and then thrown away. The
    single pass is `compress_artifact`, at the end of the pipeline.

    A part the produced file prints below 1:1 is written beside the artifact
    (`lib/_stages.record_part_scales`) and named in the log: the artifact block prints it
    where a person reads the result, and the log keeps the line with the step that caused
    it. The scale is read off the merged file (`part_scales`), not predicted from the
    content: what a reader sees is what gets reported. A file whose page count is not
    the sum of its parts is reported too (`page_count_gap`), so an unread part reads as
    a part with nothing in it and not as pages the build lost. Nothing here fails a
    build over either — a shrunk part is a typographic defect, and the readings around
    it (page count, body size) are what judge it.
    """
    work = tempfile.mkdtemp(prefix="pdf-split-")
    timer = _stages.Timer()
    try:
        parts, entries, tables, spans = render_parts(page, work, pdf_kwargs, headings)
        timer.step("render-parts")
        count = merge(parts, pdf_path, entries, tables)
        shrunk = part_scales(spans, page_scales(pdf_path))
        _stages.record_part_scales(pdf_path, shrunk)
        logger = _log.get_logger("render.pdf_split")
        for row in shrunk:
            # The front matter carries no chapter body: the scale gate explicitly does
            # not judge it, so report its layout adaptation at INFO, not as a warning
            # that the content report would count as an open finding.
            level = logger.info if row.get("name") == FRONT_PART else logger.warning
            level("%s", _stages.scale_line(row))
        gap = page_count_gap(spans, count)
        if gap:
            _log.get_logger("render.pdf_split").warning(
                "分卷页数：各分部页数之和 %d，整册 %d 页，相差 %d 页",
                count - gap,
                count,
                gap,
            )
        print(f"  Rendered {len(parts) - 1} chapter part(s) + front matter: {count} pages")
        print(f"  Outline entries: {len(entries)}")
        return count
    finally:
        for name in sorted(os.listdir(work)):
            with contextlib.suppress(OSError):
                os.remove(os.path.join(work, name))
        with contextlib.suppress(OSError):
            os.rmdir(work)
