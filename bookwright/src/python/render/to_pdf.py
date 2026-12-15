#!/usr/bin/env python3
"""
Generate the PDF delivery from the merged HTML using Playwright/Chromium.

This script:
1) Regenerates the HTML from markdown
2) Converts HTML to PDF via Playwright (Chromium)
3) Post-processes the PDF with pypdf to add clickable outlines/bookmarks
   for the table-of-contents sidebar in PDF readers

Outline detection uses heading match DENSITY to automatically skip
the printed TOC page(s), then searches for each heading's exact page.
This avoids false matches caused by the TOC listing ALL heading texts.

Requirements:
    pip install playwright pypdf
    python3 -m playwright install chromium

Usage:
    python bookwright/tools/to_pdf.py

Output: bookwright/<merged_name>.pdf
"""

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import os
import re
import subprocess
import sys
from typing import Any

from lib import _browser, _config, _errors, _fsutil, _stages
from render import pdf_marker_text, pdf_split, pdf_text_layer

_fsutil.pin_stdout_utf8()

script_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(_config.TOOLCHAIN_ROOT)
src_dir = _config.MANUSCRIPT_DIR

# Step 1: Ensure HTML is up to date
html_path = _config.merged_html()
pdf_path = _config.merged_pdf()
try:
    os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
except OSError as exc:
    raise _errors.ToolError(f"error: cannot create output directory for {pdf_path}: {exc}") from exc
generate_script = os.path.join(script_dir, "to_html.py")

print("=== Step 1: Generating HTML ===")
timer = _stages.Timer()
if os.path.exists(generate_script):
    result = subprocess.run(
        [sys.executable, generate_script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=repo_root,
        check=False,
    )
    print(result.stdout)
    if result.returncode != 0:
        raise _errors.ToolError(f"HTML generation FAILED: {result.stderr}")
else:
    print(f"Using existing HTML at {html_path}")

if not os.path.exists(html_path):
    raise _errors.ToolError(f"HTML file not found: {html_path}")

timer.step("html")

html_size = os.path.getsize(html_path)
print("\n=== Step 2: Converting HTML to PDF ===")
print(f"Input:  {html_path} ({html_size:,} bytes)")
print(f"Output: {pdf_path}")

# ── Parse headings from HTML first (used in both Step 2 and Step 3) ────────
try:
    with open(html_path, encoding="utf-8") as f:
        html_content = f.read()
except OSError as exc:
    raise _errors.ToolError(f"error: cannot read {html_path}: {exc}") from exc

headings = []  # (level, plain_text, anchor_id)
for m in re.finditer(r'<h([1-4])\s+id="([^"]*)"[^>]*>(.*?)</h\1>', html_content, re.DOTALL):
    try:
        level = int(m.group(1))
    except ValueError:  # pragma: no cover - regex only matches 1-4
        continue
    anchor_id = m.group(2)
    raw_html = m.group(3)
    # Strip any inner HTML tags to get plain text
    plain = re.sub(r"<[^>]+>", "", raw_html).strip()
    plain = plain.replace("\u200b", "")  # zero-width spaces
    headings.append((level, plain, anchor_id))

print(f"  Parsed {len(headings)} headings from HTML")
timer.step("setup")

# ══════════════════════════════════════════════════════════════════════════
# Step 2: Convert HTML to PDF via Playwright
# ══════════════════════════════════════════════════════════════════════════
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    raise _errors.ToolError(
        "Playwright not installed. Run: pip install playwright && "
        "python3 -m playwright install chromium"
    ) from None

print("Launching Chromium via Playwright...")
headings_json = []
generated_with_markers = False
try:
    with sync_playwright() as p:
        browser = _browser.launch(p)
        page = browser.new_page()

        # Load the HTML file
        file_url = "file:///" + html_path.replace("\\", "/")
        page.goto(file_url, wait_until="networkidle", timeout=60000)

        # Wait for fonts and rendering to settle
        page.wait_for_timeout(3000)

        # Wait for Mermaid diagrams to render
        try:
            page.wait_for_selector(".mermaid svg", timeout=15000)
            print("  Mermaid diagrams rendered successfully")
        except Exception as e:
            print(f"  Mermaid rendering note: {e}")

        # ── Inject invisible ASCII markers for PDF outline detection ───────────
        # Each heading gets a unique marker like __HDR_0__, __HDR_1__, ...
        # These are searchable in the PDF text layer (ASCII text is extracted
        # reliably by pypdf, unlike CJK text which can be garbled).
        # font-size:3px + white text keeps them invisible while still rendering into
        # the PDF text layer; the same injection serves every entry point.
        headings_json = pdf_split.inject_markers(page)
        print(f"  Injected {len(headings_json)} heading markers")
        timer.step("browser")

        # Print to PDF
        if bool(_config.THRESHOLDS.get("pdf_split_by_chapter", True)):
            # the split renderer marks its own phases (parts, merge, weld): this timer
            # stands aside so the two sets of lines add up instead of overlapping
            with timer.paused():
                pdf_split.render(
                    page,
                    pdf_path,
                    {
                        "format": "A4",
                        "print_background": True,
                        "display_header_footer": False,
                        "prefer_css_page_size": True,
                    },
                    headings_json,
                )
        else:
            page.pdf(
                path=pdf_path,
                format="A4",
                print_background=True,
                display_header_footer=True,
                header_template=(
                    '<div style="font-size:8px;color:#999;text-align:center;'
                    'width:100%;border-bottom:1px solid #ddd;padding:2px 15mm;">'
                    f"{_config.project('running_head')}</div>"
                ),
                footer_template='<div style="font-size:8px;color:#999;text-align:center;width:100%;border-top:1px solid #ddd;padding:4px 15mm;">第 <span class="pageNumber"></span> 页 / 共 <span class="totalPages"></span> 页</div>',
                prefer_css_page_size=True,
            )
            timer.step("render")

        browser.close()
    generated_with_markers = True
    print("  PDF rendered via Playwright successfully")
except Exception as e:
    raise _errors.ToolError(
        f"  Playwright rendering FAILED: {e}\n"
        "  Refusing to reuse an existing PDF because it may be stale."
    ) from e

# ══════════════════════════════════════════════════════════════════════════
# Step 3: Post-process with pypdf to add PDF outlines (bookmarks)
# ══════════════════════════════════════════════════════════════════════════
# Strategy: First try to find the reliable ASCII markers (__HDR_N__).
# If markers aren't found in the PDF text layer, fall back to heading text
# matching with smart TOC-page detection.
print("\n=== Step 3: Adding PDF outlines via pypdf ===")
try:
    from pypdf import PdfReader, PdfWriter

    reader = PdfReader(pdf_path)
    writer = PdfWriter()

    # Copy all pages into the writer
    for p in reader.pages:
        writer.add_page(p)

    def strip_ws(t: str) -> str:
        """Remove ALL whitespace for fuzzy comparison."""
        return re.sub(r"\s+", "", t)

    # Page text comes from the shared cache, not from a fresh pass here: the
    # text-layer repair and both `verify_pdf` editions read the same file version
    # afterwards, and this book's 848 pages cost ~6 s per extraction. The key is the
    # file's identity, so a rewritten file is still a different reading.
    from lib import pdf_pages  # noqa: PLC0415 - optional extractor, imported on use

    page_texts = [strip_ws(text) for text in pdf_pages.cached_page_texts(pdf_path)]

    # ── Try Strategy A: Find markers in PDF ────────────────────────────────
    marker_mode = False
    # Inject the marker data into page_texts as unique search keys
    search_keys = []
    for h in headings_json:
        marker_text = f"__hdr_{h['index']}__"
        search_keys.append((h["level"], h["text"], marker_text))
        marker_mode = True

    # Check if any marker was found in the PDF
    any_marker_found = False
    if marker_mode:
        test_marker = "__hdr_0__"
        for pt in page_texts:
            if test_marker in pt:
                any_marker_found = True
                break

    # ── Strategy B: Fall back to heading text matching ─────────────────────
    if not marker_mode or not any_marker_found:
        if marker_mode:
            print("  Markers not found in PDF text layer — falling back to heading text matching")
        marker_mode = False

        # Build normalized heading texts
        search_keys = []
        for level, plain, _anchor in headings:
            search_keys.append((level, plain, strip_ws(plain)))

    # ── Detect content start ────────────────────────────────────────────────
    # Use heading match density to find the transition from TOC page(s)
    # to actual content pages. TOC pages match MANY headings; content
    # pages match only 1-5.
    content_start = 0

    if not marker_mode:
        # Use a sample of 30 headings to measure per-page match density
        sample_keys = [sk[2] for sk in search_keys[:30]]
        match_counts = []
        for pt in page_texts:
            count = sum(1 for sk in sample_keys if sk in pt)
            match_counts.append(count)

        # Find the first page where density drops from high (>10) to low (<10)
        # This marks the transition from TOC page to content page.
        prev_count = match_counts[0] if match_counts else 0
        for i, count in enumerate(match_counts):
            if i > 0 and prev_count >= 10 and count < 10:
                content_start = i
                break
            prev_count = count

        # Fallback: default to page 2 if detection failed
        if content_start == 0:
            content_start = min(2, len(page_texts))

        # The reading, not the guess: on a two-page document `content_start` can sit
        # at the end of the list, and indexing it here crashed a whole render.
        before = match_counts[content_start - 1] if 0 < content_start <= len(match_counts) else 0
        after = match_counts[content_start] if content_start < len(match_counts) else 0
        print(
            f"  Content start detected at page {content_start} "
            f"(density: page {content_start - 1} had {before}/30, "
            f"page {content_start} has {after}/30)"
        )
    else:
        # With markers, look for the content marker
        for i, pt in enumerate(page_texts):
            if "__content__" in pt:
                content_start = i
                break
        if content_start == 0:
            # Fallback: find first heading marker
            for i, pt in enumerate(page_texts):  # pragma: no branch
                if "__hdr_0__" in pt:
                    content_start = i
                    break
        if content_start == 0:
            content_start = min(2, len(page_texts))
        print(f"  Content start detected at page {content_start} (marker mode)")

    # ── Build outlines with monotonic page search ───────────────────────────
    # Key insight: search for each heading STARTING from the page where the
    # PREVIOUS heading was found. This avoids false matches from cross-references
    # and summaries that appear on earlier pages. Headings in the PDF are in
    # document order (non-decreasing page numbers), so this constraint is valid.
    outline_stack: dict[int, Any] = {}
    found_count = 0
    not_found = []
    current_page = content_start

    for level, text, search_key in search_keys:
        page_num = None

        # Primary search: from current_page (monotonic)
        if len(search_key) >= 3:
            for i in range(current_page, len(page_texts)):
                if search_key in page_texts[i]:
                    page_num = i
                    break

        # Fallback: shorter match
        if page_num is None:
            for i in range(current_page, len(page_texts)):
                short_key = search_key[:20]
                if len(short_key) >= 5 and short_key in page_texts[i]:
                    page_num = i
                    break

        if page_num is not None:
            # Advance current_page but NOT past page_num, so subsequent
            # headings on the same page still find it.
            current_page = page_num
            parent: Any = None
            for lvl in range(level - 1, 0, -1):
                if lvl in outline_stack:
                    parent = outline_stack[lvl]
                    break
            item = writer.add_outline_item(title=text, page_number=page_num, parent=parent)
            outline_stack[level] = item
            found_count += 1
        else:
            not_found.append(text)

    print(f"  Created {found_count} / {len(search_keys)} PDF outline entries")
    if not_found:
        print(f"  {len(not_found)} headings not found in PDF (first 10):")
        for t in not_found[:10]:
            print(f"    - {t[:60]}")
        raise RuntimeError(
            f"Incomplete PDF outline: {found_count}/{len(search_keys)} headings resolved"
        )

    # ── Build heading-to-page mapping for TOC page number injection ──────
    heading_pages_found = []
    current_page = content_start
    for _level, _text, search_key in search_keys:
        pn = None
        if len(search_key) >= 3:  # pragma: no branch
            for i in range(current_page, len(page_texts)):
                if search_key in page_texts[i]:
                    pn = i
                    break
        if pn is None:  # pragma: no branch
            for i in range(current_page, len(page_texts)):  # pragma: no branch
                short_key = search_key[:20]
                if len(short_key) >= 5 and short_key in page_texts[i]:
                    pn = i
                    break
        if pn is not None:  # pragma: no branch
            current_page = pn
        heading_pages_found.append(pn)

    # ── Inject page numbers into the HTML TOC page ───────────────────────
    # Stamped for the next render and the screen edition; the module refuses the
    # rewrite when it cannot prove the markup survived (see render/toc_pages.py).
    from render import toc_pages  # noqa: PLC0415 - printed-TOC bookkeeping only

    stamps = toc_pages.apply(html_path, search_keys, heading_pages_found)
    if stamps:
        kept = toc_pages.save_map(search_keys, heading_pages_found)
        print(f"  Page numbers added to HTML TOC ({stamps} entries), kept in {os.path.basename(kept)}")

    # Overwrite the PDF with the outline-enhanced version
    writer.write(pdf_path)
    print("  Outlines written OK")

except ImportError:
    raise _errors.ToolError(
        "  pypdf not installed — outlines skipped (pip install pypdf)"
    ) from None
except Exception as e:
    # Name the failure, not just "FAILED": an IndexError here used to look like a
    # missing font. The cause is a heading list and a page list of different lengths.
    import traceback as _tb

    where = _tb.extract_tb(e.__traceback__)[-1]
    raise _errors.ToolError(
        f"  Outline generation FAILED ({type(e).__name__}): {e} "
        f"at {os.path.basename(where.filename)}:{where.lineno}"
    ) from e
# the outline and the printed-TOC page numbers both come off this read of the PDF
timer.step("outline")

# ── TOC links, in this process ───────────────────────────────────────
# Linking the outline to the headings was a separate step that re-opened the finished
# PDF and rewrote it: a second full parse, a second write, and (back when every write
# compressed) a second optimisation. It runs here instead, so one process
# produces one PDF and the link step's failure is reported as its own line, not mixed
# into a render error.
# Linking the outline to the headings happens here, in this process: Chromium's print
# leaves the TOC annotations without destinations (Subtype /Link, no /Dest or /A), so the
# links have to be written after the outline exists. Doing it here instead of in a second
# step saves the process boundary and a second optimisation pass.
try:
    from render import pdf_toc_links  # noqa: PLC0415 - optional PDF layer

    # told, not guessed: the helper reads `_config` at import time, and a process that
    # rendered another book first would hand it that book's paths
    pdf_toc_links.add_links(html_path=html_path, pdf_path=pdf_path)
except Exception as exc:
    raise _errors.ToolError(f"  TOC link step FAILED: {exc}") from exc
timer.step("toc-links")

# ── Step: repair the searchable text layer against the merged document ─────
# Chromium's CJK subsets occasionally map a code to a neighbouring code point: the
# glyph is right, but search and copy see the wrong character. The repair is driven by
# the text the build wrote, so it runs on the finished PDF and before delivery.
# read the pages *here*, not from the outline step: that snapshot was taken before
# `writer.write` and the TOC-link pass rewrote the file, and reusing it planned a repair
# that left 片×169 unreadable and scattered 521 stray characters — the layer check went
# red on a file the print edition of the same HTML renders clean.
_layer = pdf_text_layer.apply(pdf_path, _config.merged_md())
timer.step("text-layer")
if _layer["mapping"]:
    pairs = "、".join(f"{bad}→{good}" for bad, good in _layer["mapping"].items())
    print(f"  文本层修复：{pairs}（{_layer['entries']} 条 ToUnicode）")
for _note in _layer["notes"][:5]:
    print(f"  [note] {_note}")
if _layer["missing_after"]:
    print(f"  [WARN] 文本层缺少字符：{''.join(_layer['missing_after'][:12])}")

# ── Step: take the heading markers out of the text layer ────────────────────
# The outline and the printed TOC's links read their pages back from `__hdr_N__`, so the
# markers live until here; after this they are only copy/search litter (3px white text is
# still text). Decoding runs it cannot read stays counted (`render/pdf_marker_text.py`).
_markers = pdf_marker_text.strip(pdf_path)
pdf_marker_text.log_result(pdf_path, _markers)
timer.step("pdf-markers")
if _markers["markers"]:
    print(f"  标记剥离：{_markers['markers']} 个（{_markers['pages']} 页）")
if _markers["undecodable"]:
    print(f"  [WARN] 标记剥离：{_markers['undecodable']} 条文字串字体不可解码")

# ── Step: the one compression pass ──────────────────────────────────────────
# Nothing writes the file after this point, so this is the only pass the artifact
# gets; a patched text layer skips it, because ghostscript rebuilds `/ToUnicode` from
# the glyph and would put the wrong characters back (see `pdf_split.compress_artifact`).
pdf_split.compress_artifact(pdf_path, bool(_layer["entries"]))
timer.step("compress")

# the summaries beside the artifact carry its size and mtime, and every pass above
# rewrote the file after `pdf_split.render` recorded them: the stamps are taken again
# here, at the last writer, because nothing below writes the artifact and an entry dated
# to an earlier write describes bytes that no longer exist — which is how this edition's
# shrunk parts came to go unjudged (`audit/pdf_part_scale.py`, 未判)
_stages.restamp_part_scales(pdf_path)

file_size = os.path.getsize(pdf_path)
print("\n=== PDF Generated Successfully ===")
print(f"Path: {pdf_path}")
print(f"Size: {file_size:,} bytes ({file_size / 1024:.1f} KB)")
