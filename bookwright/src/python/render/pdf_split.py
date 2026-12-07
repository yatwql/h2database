#!/usr/bin/env python3
"""Render the PDF one H1 chapter at a time, then merge.

Why this exists: printing the whole document in one `page.pdf()` call is subject
to a whole-page fit-to-scale step that normalises density — page margins, column
width and font size all landed inside 725–754 pages whatever the value, and a
*larger* body font produced *fewer* pages (impossible without a hidden scale).
Rendering each chapter into its own page box keeps every chapter at 1:1, so the
typography decides pagination again, and the outline is computed from chapter
page offsets instead of searching layout-dependent markers (see rf-44).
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
) -> tuple[list[tuple[str, list[int], list[str]]], list[dict], list[dict]]:
    """Render front matter and every chapter; returns (parts, outline entries, tables).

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

    Headings are located by the `__hdr_<index>__` markers the caller injects into
    each heading (3px white text, so they survive as real text in the layer). The
    index is global, so the marker maps straight back to `headings` — no title
    search, which used to lose entries to line wrapping and repeated short titles.
    """
    # lay the content out at the paper width (A4 at 96dpi) before printing, or
    # Chromium paginates against the 800x600 default viewport and doubles the count
    page.set_viewport_size({"width": 794, "height": 1123})
    parts = page.evaluate(SPLIT_JS)
    if not parts:
        raise RuntimeError("no chapters found in #content")

    by_index = {h["index"]: h for h in headings if "index" in h}
    seen: set[int] = set()
    rendered: list[tuple[str, list[int], list[str]]] = []
    entries: list[dict] = []
    tables: list[dict] = []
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
    offset += len(front_keep)
    rendered.append((front, front_keep, front_texts))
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
        page.pdf(path=target, **pdf_kwargs)
        reader = PdfReader(target)
        texts = _page_texts(target, reader)
        keep = _kept(texts)
        rendered.append((target, keep, texts))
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
    return rendered, entries, tables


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
    if bool(_config.THRESHOLDS.get("pdf_optimize", True)):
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
    # this is the last writer, so it is also the place the weld's verdict stops describing
    # the file it was reached on and starts describing the artifact that ships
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
    """
    work = tempfile.mkdtemp(prefix="pdf-split-")
    timer = _stages.Timer()
    try:
        parts, entries, tables = render_parts(page, work, pdf_kwargs, headings)
        timer.step("render-parts")
        count = merge(parts, pdf_path, entries, tables)
        print(f"  Rendered {len(parts) - 1} chapter part(s) + front matter: {count} pages")
        print(f"  Outline entries: {len(entries)}")
        return count
    finally:
        for name in sorted(os.listdir(work)):
            with contextlib.suppress(OSError):
                os.remove(os.path.join(work, name))
        with contextlib.suppress(OSError):
            os.rmdir(work)
