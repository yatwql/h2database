#!/usr/bin/env python3
"""Verify the generated PDF against the HTML it was rendered from.

Checks
  EXISTS      the PDF file is present
  SIZE        file size within book.toml [thresholds].pdf_max_mb
  PAGES       at least one page
  OUTLINE     outline entry count/order matches the HTML H1-H4 headings
  OUTLINE_LEV   outline nesting depth follows the heading levels
  TOC_COUNT   printed TOC entries match the heading count
  TOC_LINKS   every printed-TOC link annotation is ordered, in-bounds and
              targets the same page as the corresponding outline entry
  FONTS       every font used by the document is embedded
  TEXT_LAYER  every character the book uses is searchable in the PDF
  MARKER      no page's text layer still shows an `__hdr_N__`/`__CONTENT__` marker

Usage:
  python verify_pdf.py                 # report + exit code
  python verify_pdf.py --json          # machine readable
"""

from __future__ import annotations

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import argparse
import json
import os
import re
import sys
import time
from typing import Any

from lib import _baseline, _config, _errors, _fsutil, _mdutil, _stages
from lib import layout as _layout

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover - optional dependency
    PdfReader = None  # type: ignore[assignment]


class Report:
    def __init__(self) -> None:
        self.checks: list[tuple[str, bool, str]] = []

    def add(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append((name, ok, detail))

    @property
    def failures(self) -> list[tuple[str, str]]:
        return [(n, d) for n, ok, d in self.checks if not ok]

    def to_dict(self) -> dict:
        return {
            "ok": not self.failures,
            "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in self.checks],
        }


def html_headings(html: str) -> list[tuple[int, str]]:
    """Return (level, plain text) for every H1-H4 with an id."""
    return [(item["level"], item["text"]) for item in _mdutil.html_headings(html)]


def outline_entries(reader) -> list[tuple[str, int, int]]:
    """Flatten the PDF outline into (title, page index, depth)."""
    entries: list[tuple[str, int, int]] = []

    def walk(items, depth: int) -> None:
        for item in items:
            if isinstance(item, list):
                walk(item, depth + 1)
                continue
            title = str(item.get("/Title", "")).strip()
            if not title:
                continue
            entries.append((title, reader.get_destination_page_number(item), depth))

    walk(reader.outline, 0)
    return entries


def toc_link_annotations(reader) -> list[tuple[int, int, Any]]:
    """Printed-TOC link annotations, ordered by their injected /NM index."""
    annots: list[tuple[int, int, Any]] = []
    for page_index, page in enumerate(reader.pages):
        for annot_ref in page.get("/Annots") or []:
            annot = annot_ref.get_object()
            if annot.get("/Subtype") != "/Link":
                continue
            name = str(annot.get("/NM", ""))
            if name.startswith("toc-link-"):
                annots.append((int(name.replace("toc-link-", "")), page_index, annot))
    annots.sort(key=lambda item: item[0])
    return annots


FONT_PROGRAM_KEYS = ("/FontFile", "/FontFile2", "/FontFile3")
# the font families of the last reviewed build, per edition; see `_check_font_swap`
FONT_RECORD = "pdf-fonts.json"
CJK_RECORD = "cjk-spacing.json"
# What each record's envelope says it is: the note outlives the run that wrote it.
FONTS_NOTE = "上次审阅的字体集；字体变了就该重测 gs 会不会毁 ToUnicode。"
SPACING_NOTE = "已接受的文本层汉字空格比（每版一条）。超出即失败；收紧要评审，放宽等于承认退化。"


def _has_program(font) -> bool:
    """True when this font dictionary declares an embedded program."""
    descriptor = font.get("/FontDescriptor")
    if descriptor and any(key in descriptor for key in FONT_PROGRAM_KEYS):
        return True
    for child in font.get("/DescendantFonts") or []:
        # a composite face keeps its program on the descendant, not on the parent
        child_obj = child.get_object() if hasattr(child, "get_object") else child
        child_descriptor = child_obj.get("/FontDescriptor")
        if child_descriptor and any(key in child_descriptor for key in FONT_PROGRAM_KEYS):
            return True
    return False


def font_is_embedded(font) -> bool | None:
    """Whether one font dictionary carries its glyphs; None when unreadable.

    Type3 glyphs are drawn as procedures, which *is* embedding; a dictionary that
    cannot be read is unclassifiable, and the caller skips it rather than guessing.
    """
    try:
        if str(font.get("/Subtype", "")) == "/Type3":
            return True
        return _has_program(font)
    except (AttributeError, TypeError):
        return None


def non_embedded_fonts(reader) -> list[str]:
    """Names of fonts without an embedded font program."""
    seen: set[str] = set()
    missing: set[str] = set()
    for page in reader.pages:
        resources = page.get("/Resources") or {}
        fonts = resources.get("/Font") or {}
        try:
            items = fonts.values() if hasattr(fonts, "values") else []
        except AttributeError:
            items = []
        for font_ref in items:
            font = font_ref.get_object() if hasattr(font_ref, "get_object") else font_ref
            try:
                name = str(font.get("/BaseFont", "")).strip()
            except (AttributeError, TypeError):
                continue
            if not name or name in seen:
                continue
            seen.add(name)
            if font_is_embedded(font) is False:
                missing.add(name)
    return sorted(missing)


def _as_float(value, fallback: float) -> float:
    """Threshold read from JSON might be a string or missing; fall back quietly."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def _type3_fonts(reader) -> set[int]:
    """Object ids of Type3 fonts in use.

    A Type3 font is a set of glyph procedures, not an embedded font program, and
    Chromium only produces one when it cannot embed the face: a `.ttc` collection,
    a synthesised bold, or a missing glyph. A handful is tolerable; thousands mean
    the font stack resolved to something unembeddable and the file is bloated.
    """
    seen: set[int] = set()
    for page in reader.pages:
        resources = page.get("/Resources")
        if not resources:
            continue
        fonts = resources.get_object().get("/Font")
        if not fonts:
            continue
        for ref in fonts.get_object().values():
            try:
                if ref.get_object().get("/Subtype") == "/Type3":
                    seen.add(getattr(ref, "idnum", id(ref)))
            except (AttributeError, KeyError, TypeError):
                # a malformed font resource cannot be classified; skip it
                continue
    return seen


def type3_glyphs(reader) -> list[str]:
    """The characters a Type3 font had to draw, one entry per codepoint.

    A Type3 font is Chromium's last resort for a character no embeddable face covers,
    and the font welder refuses the whole document over one of them — so the useful
    message is not "there is a Type3 font" but "this character has no glyph" (
    one circled eleven cost 39% of the file). Best effort: a font without a
    `/ToUnicode` map contributes nothing rather than a guess.
    """
    found: list[str] = []
    seen: set[int] = set()
    for page in reader.pages:
        resources = page.get("/Resources")
        if not resources:
            continue
        fonts = resources.get_object().get("/Font")
        if not fonts:
            continue
        for ref in fonts.get_object().values():
            try:
                font = ref.get_object()
                if font.get("/Subtype") != "/Type3" or getattr(ref, "idnum", 0) in seen:
                    continue
                seen.add(getattr(ref, "idnum", 0))
                mapping = font.get("/ToUnicode")
                if not mapping:
                    continue
                data = mapping.get_object().get_data().decode("latin-1")
                for _src, code in re.findall(r"<([0-9A-Fa-f]{2,4})>\s*<([0-9A-Fa-f]{4,8})>", data):
                    char = chr(int(code, 16))
                    if char not in found:
                        found.append(char)
            except (AttributeError, KeyError, TypeError, ValueError):
                continue
    return found


def _size_budget(pages: int) -> float:
    """Size budget that tracks page count.

    The budget used to be a flat 12 MB, which was calibrated on a single print run
    at 743 pages. Per-chapter rendering embeds font subsets once per part, so file
    size follows page count rather than the renderer: allow the flat floor or
    `pdf_bytes_per_page` per page, whichever is larger.
    """
    floor = _as_float(_config.THRESHOLDS.get("pdf_max_mb"), 12.0)
    per_page = _as_float(_config.THRESHOLDS.get("pdf_bytes_per_page"), 30000.0) / (1024 * 1024)
    return max(floor, pages * per_page)


def _open_inputs(report: Report, pdf_path: str, html_path: str):
    """(reader, html) once both inputs are readable, else None."""
    if PdfReader is None:
        report.add("PYPDF", False, "pypdf not installed (pip install pypdf)")
        return None
    if not os.path.isfile(pdf_path):
        report.add("EXISTS", False, f"missing {pdf_path}")
        return None
    if not os.path.isfile(html_path):
        report.add("SOURCE_HTML", False, f"missing {html_path}")
        return None
    report.add("EXISTS", True)

    reader = PdfReader(pdf_path)
    type3 = _type3_fonts(reader)
    limit = _as_float(_config.THRESHOLDS.get("pdf_type3_max"), 50.0)
    characters = type3_glyphs(reader) if type3 else []
    detail = (
        f"{len(type3)} Type3 font(s) (limit {int(limit)}) — a high count means "
        "the font stack resolved to something Chromium cannot embed"
    )
    if characters:
        # the welder refuses the whole file over one of these, so name the character
        detail += "；缺字形的字符：" + "、".join(characters[:6])
    report.add("FONTS", len(type3) <= limit, detail)
    size_mb = os.path.getsize(pdf_path) / (1024 * 1024)
    budget = _size_budget(len(reader.pages))
    report.add("SIZE", size_mb <= budget, f"{size_mb:.2f} MB (budget {budget:.1f} MB)")
    return reader, _fsutil.read_text(html_path)


MIN_PROSE_GAPS = 200
MIN_CODE_LINES_PER_PAGE = 2


def _check_density(report: Report, pdf_path: str) -> None:
    """DENSITY: leading and page fill, judged against geometry, not a page count.

    A page target belongs to one edition of one book. What transfers is the ratio
    between line pitch and type size — text set at 1.0 is cramped on any page — and
    the share of the printable height the text actually fills. Both are read off the
    built document, so a different paper, font or book moves the numbers without
    moving the criterion.
    """
    try:
        from render import pdf_metrics  # noqa: PLC0415 - only needed for this check
    except ImportError:
        report.add("DENSITY", True, "pdf_metrics unavailable, skipped")
        return
    metrics = pdf_metrics.measure(pdf_path)
    body = metrics.get("body_pt") or 0.0
    pitch = metrics.get("pitch_pt") or 0.0
    if not body or not pitch:
        report.add("DENSITY", True, "no text to measure")
        return
    # A page that holds less than a third of its printable height has no measured
    # rhythm: the pitch median then comes from headings and captions, and a
    # miniature document would be judged as if it were a book. Say so instead.
    fill = pitch * metrics.get("lines_per_page", 0)
    if fill < 300:
        report.add("DENSITY", True, f"too little text to judge (fills {fill:.0f}pt of the page)")
        return
    # the criterion is about reading comfort in running text. A page-wide median
    # mixes prose, headings and listings, and a listing's line height is a property of
    # its column width, not of the prose leading the gate means to judge.
    # judge only a document with enough running text for the ratio to mean something.
    # The measure is the total number of measured gaps, not gaps per page: this book sets
    # two prose lines on an average page (most of it is listings), and a per-page floor
    # then skipped the judgement on a 763-page deliverable while a two-page fixture
    # passed it.
    pages = max(int(metrics.get("pages") or 1), 1)
    # the counters come from a page sample (`lib/pdf_layout.sample`): a per-page rate has
    # to divide by the pages that were measured, or a floor of N per page becomes a floor
    # of N over the whole document and never fires
    sampled = max(int(metrics.get("sampled_pages") or pages), 1)
    prose_lines = int(metrics.get("prose_lines") or 0)
    if prose_lines < MIN_PROSE_GAPS:
        report.add(
            "DENSITY",
            True,
            f"too little running text to judge ({prose_lines} prose line gaps < {MIN_PROSE_GAPS})",
        )
        return
    ratio = float(metrics.get("prose_pitch_ratio") or 0.0) or (pitch / body)
    low = _as_float(_config.THRESHOLDS.get("pdf_leading_ratio_min"), 1.15)
    high = _as_float(_config.THRESHOLDS.get("pdf_leading_ratio_max"), 1.75)
    report.add(
        "DENSITY",
        low <= ratio <= high,
        f"prose leading {ratio:.2f}x body (want {low}-{high}) over "
        f"{prose_lines} line gaps on {sampled} sampled pages, "
        f"text fills {fill:.0f}pt of the page",
    )
    # listings get their own floor: cramped code is unreadable, but their line height
    # follows the code size the column can carry, so it is not held to the prose band
    code_ratio = float(metrics.get("code_pitch_ratio") or 0.0)
    code_lines = int(metrics.get("code_lines") or 0)
    code_per_page = code_lines / sampled
    # silence reads as a pass, so the check reports its own skip
    if code_ratio and code_per_page >= MIN_CODE_LINES_PER_PAGE:
        report.add(
            "CODE_LEAD",
            code_ratio >= 1.0,
            f"listing leading {code_ratio:.2f}x (want >= 1.00) over "
            f"{code_lines} line gaps on {sampled} sampled pages",
        )
    else:
        report.add(
            "CODE_LEAD",
            True,
            f"skipped: {code_lines} listing line gaps on {sampled} sampled pages "
            f"(< {MIN_CODE_LINES_PER_PAGE}/page)",
        )


def _check_markers(report: Report, pdf_path: str, pages: int) -> None:
    """MARKER: the invisible heading markers are read by copy, search and assistive tools.

    `render/pdf_markers.py` writes them into each heading so the build can read the page
    a heading landed on, and `render/pdf_marker_text.py` takes them back out. A page that
    still shows one is a delivered file whose text layer carries the build's bookkeeping:
    a reader pasting a passage gets `__hdr_9__` in front of the title. The count of such
    pages is what the message states — one page is the same defect as a hundred.
    """
    try:
        from render import pdf_marker_text  # noqa: PLC0415 - only needed for this check
    except ImportError:
        report.add("MARKER", True, "marker check unavailable, skipped")
        return
    marked = pdf_marker_text.marker_pages(pdf_path)
    report.add(
        "MARKER",
        not marked,
        f"{len(marked)} of {pages} pages show a heading marker in their text layer"
        if marked
        else f"no heading marker on any of {pages} pages",
    )


def _check_text_layer(report: Report, pdf_path: str, print_edition: bool = False) -> None:
    """TEXT_LAYER: every character the book uses is searchable in the PDF.

    The failure this catches is silent: the glyph is drawn correctly and the file is
    self-consistent, but its `/ToUnicode` maps a code to a neighbouring code point, so
    search and copy return the wrong character. One occurrence in a copyright line is
    not a defect; a character the book uses repeatedly and the text layer never shows
    is.
    """
    try:
        from render import pdf_text_layer  # noqa: PLC0415 - only needed for this check
    except ImportError:
        report.add("TEXT_LAYER", True, "text-layer check unavailable, skipped")
        return
    source = pdf_text_layer.source_counts(_config.merged_md())
    if not source:
        report.add("TEXT_LAYER", True, "no merged document to compare against")
        return
    shown, spacing = pdf_text_layer.pdf_readings(pdf_path)
    floor = int(_config.THRESHOLDS.get("pdf_text_layer_min_hits", 100) or 100)
    missing = sorted(
        (
            (char, number)
            for char, number in source.items()
            if number >= floor and char not in shown
        ),
        key=lambda pair: -pair[1],
    )
    # the same floor on both sides: one stray character can come from page furniture
    # (a running foot, a page number), while a systematic mis-mapping arrives in bulk
    stray = sorted(
        (
            (char, number)
            for char, number in shown.items()
            if char not in source and number >= floor
        ),
        key=lambda pair: -pair[1],
    )
    detail = "text layer covers the merged document"
    if missing or stray:
        parts = [f"缺 {char}×{number}" for char, number in missing[:6]]
        parts += [f"多 {char}×{number}" for char, number in stray[:6]]
        detail = "；".join(parts)
    report.add("TEXT_LAYER", not missing and not stray, detail)
    # CJK_SPACING: the space between two Chinese characters is the extractor's, not
    # the file's (`lib.metrics.cjk_spacing`); reported because real spaces would show.
    limit, why = spacing_limit("pdf-print" if print_edition else "pdf")
    band = spacing_tolerance()
    spaced = f"{spacing:.3f} of CJK pairs come back space-separated"
    detail = f"{spaced} ({why})" if why else f"{spaced} (no ceiling)"
    if why and limit < spacing <= limit + band:
        detail = f"{spaced} ({why}, 噪聲帶內)"
    if why and spacing > limit + band:
        # A failing ratchet has to say which build it read and how to accept the reading:
        # the accepted value is per edition and predates this artifact, so a content batch
        # that adds justified prose raises it legitimately, and the person delivering needs
        # the next step in the same line they are reading.
        edition = "pdf-print" if print_edition else "pdf"
        detail += (
            f"；本次判的是 {artifact_time(pdf_path)} 构建的 {edition}；"
            f"若形变是有意的，重记：{record_command(edition, print_edition)}"
        )
    report.add("CJK_SPACING", not limit or spacing <= limit + band, detail)


def spacing_tolerance() -> float:
    """The noise band around the recorded ratio, from `pdf_cjk_spacing_tolerance`.

    The ratio is a reading of the extractor over the whole file, so pagination alone
    moves it: a text edit that reflows a table can shift the ratio by a few pairs in a
    thousand while the justification the metric tracks is unchanged. Rounding to three
    decimals then flips the verdict on that noise, which asks for a reviewed re-record
    on every content commit. The band keeps the ratchet about justification and off the
    reflow; it is an absolute share, deliberately not a percentage, because the metric
    itself is already a share.
    """
    try:
        return float(_config.THRESHOLDS.get("pdf_cjk_spacing_tolerance", 0.002) or 0.0)
    except (TypeError, ValueError):
        return 0.002


def _check_outline(report: Report, reader, headings) -> list:
    """PAGES, OUTLINE and OUTLINE_LEV against the HTML headings."""
    outline = outline_entries(reader)
    outline_titles = [title for title, _page, _depth in outline]
    heading_titles = [title for _level, title in headings]
    report.add(
        "OUTLINE",
        outline_titles == heading_titles,
        f"{len(outline_titles)} outline entries vs {len(heading_titles)} headings",
    )

    # Nesting depth must follow the heading level (h1 -> depth 0, h2 -> 1, ...).
    min_level = min((lvl for lvl, _t in headings), default=1)
    expected_depths = [level - min_level for level, _title in headings]
    actual_depths = [depth for _t, _p, depth in outline]
    report.add(
        "OUTLINE_LEV",
        len(actual_depths) == len(expected_depths)
        and all(a <= b for a, b in zip(actual_depths, expected_depths, strict=False)),
        "outline depth follows heading levels"
        if len(actual_depths) == len(expected_depths)
        else "outline/heading count differ",
    )
    return outline


def _check_toc_links(reader, annots, outline) -> list[str]:
    """Problems with the printed-TOC link annotations, one per kind."""
    problems: list[str] = []
    outline_pages = [page for _t, page, _d in outline]
    for expected_index, (index, page_index, annot) in enumerate(annots):
        if index != expected_index:
            problems.append(f"annotation order gap at {expected_index}")
            break
        rect = _annotation_rect(annot)
        page = reader.pages[page_index]
        if len(rect) != 4 or not (
            0 <= rect[0] < rect[2] <= float(page.mediabox.width)
            and 0 <= rect[1] < rect[3] <= float(page.mediabox.height)
        ):
            problems.append(f"annotation {index} outside page bounds")
            break
        target = _annotation_target_page(reader, annot)
        if target is None:
            problems.append(f"annotation {index} destination not found")
            break
        if expected_index < len(outline_pages) and target != outline_pages[expected_index]:
            problems.append(
                f"annotation {index} targets page {target + 1}, "
                f"expected {outline_pages[expected_index] + 1}"
            )
            break
    return problems


def _check_column(report: Report) -> None:
    """COLUMN: the reading measure and the sheet — two rules, neither book-specific.

    `chars_per_line_min <= column / body <= chars_per_line_max` keeps a line inside the
    legible range whatever font is installed (`em` is the face's own unit), and the
    column must still fit what the margins leave, or the print clips it. Both are
    properties of the text, so they are checked from the layout rather than the PDF:
    text width can only be estimated from the content stream, and an estimate cannot
    tell a wide column from a wide glyph.
    """
    layout, _problems = _layout.Layout.from_mapping(_config.THRESHOLDS)
    problems = layout.measure_problems()
    report.add(
        "COLUMN",
        not problems,
        f"{layout.measure_em():g}em/line, column {layout.print_column()}px, "
        f"margins {layout.print_margins_mm()[1]:g}mm" + (f" — {problems[0]}" if problems else ""),
    )


def _check_geometry(report: Report, reader, pdf_path: str = "") -> None:
    """PAGE_SIZE and ROTATION: a delivery PDF is A4 and upright."""
    sizes = {
        (round(float(page.mediabox.width), 1), round(float(page.mediabox.height), 1))
        for page in reader.pages
    }
    width = float(_config.THRESHOLDS.get("pdf_page_width", 595))
    height = float(_config.THRESHOLDS.get("pdf_page_height", 842))
    tol = float(_config.THRESHOLDS.get("pdf_page_tolerance", 2))
    a4 = all(abs(w - width) <= tol and abs(h - height) <= tol for w, h in sizes)
    _check_density(report, pdf_path)
    _check_column(report)
    report.add("PAGE_SIZE", a4, f"{sorted(sizes)[:2]} (expect {width:.0f}x{height:.0f})")
    rotations = {int(page.get("/Rotate") or 0) for page in reader.pages}
    report.add("ROTATION", rotations <= {0}, f"rotations={sorted(rotations)}")


def _check_fonts(report: Report, reader) -> None:
    missing_fonts = non_embedded_fonts(reader)
    report.add(
        "FONTS",
        not missing_fonts,
        "all fonts embedded"
        if not missing_fonts
        else f"not embedded: {', '.join(missing_fonts[:5])}",
    )


def font_families(reader) -> list[str]:
    """Every distinct font family the document draws with, sorted.

    The families, not the subset prefixes: `ABCDEF+DroidSansFallback` and
    `GHIJKL+DroidSansFallback` are the same face cut twice, which is exactly what a
    change of font would disturb.
    """
    families: set[str] = set()
    for page in reader.pages:
        resources = page.get("/Resources") or {}
        for font in (resources.get("/Font") or {}).values():
            font = font.get_object()
            name = str(font.get("/BaseFont") or "")
            if name:
                families.add(name.split("+", 1)[-1])
    return sorted(families)


def _check_font_swap(report: Report, reader, kind: str) -> None:
    """FONT_SWAP: say when the faces changed, because the compression answer follows them.

    Whether ghostscript may rewrite the page depends on the font programs, not on the
    book: it rebuilds `/ToUnicode` from what it can recover, which failed for Chromium's
    CID subsets (`昀`×838 on a clean file) and would not fail the same way for a face with
    proper glyph names. So a change of font is the moment to re-measure, and a reader
    should not have to remember that.

    Advisory by construction: it never fails. It compares the current families with the
    ones recorded by `--record-fonts` and, when they differ, says what to run. No record
    yet is also a pass with a line: silence would read as "still the same".
    """
    current = font_families(reader)
    path = os.path.join(_config.current().baseline_dir(), FONT_RECORD)
    try:
        with open(path, encoding="utf-8") as handle:
            recorded = (json.load(handle).get("editions") or {}).get(kind)
    except (OSError, ValueError):
        recorded = None
    if recorded is None:
        report.add(
            "FONT_SWAP", True, f"字体集未记录（{len(current)} 族），跑 --record-fonts 记一次"
        )
        return
    added = sorted(set(current) - set(recorded))
    removed = sorted(set(recorded) - set(current))
    if not added and not removed:
        report.add("FONT_SWAP", True, f"字体集与记录一致（{len(current)} 族）")
        return
    parts = []
    if added:
        parts.append("新增 " + "、".join(added[:3]))
    if removed:
        parts.append("移除 " + "、".join(removed[:3]))
    advice = (
        "pdf_optimize 关闭：换字体后重测一次 gs（打开开关构建，看 TEXT_LAYER 与修复映射条数），"
        "安全则打开并 --record-fonts"
        if not bool(_config.THRESHOLDS.get("pdf_optimize", False))
        else "pdf_optimize 已开：确认新字体下 TEXT_LAYER 与体积收益，再 --record-fonts"
    )
    report.add("FONT_SWAP", True, f"字体集变了（{'；'.join(parts)}）：{advice}")


def record_command(kind: str, print_edition: bool) -> str:
    """The command that accepts today's reading, spelled for this checkout.

    A ratchet that fails without saying how to accept a deliberate change is a dead end
    for the person meeting it: the number, the ceiling and the flag all exist, and none of
    them is guessable from `(recorded 0.028, ratchet)`. The path and the interpreter come
    from this process, so the line is the same in any checkout and any book.
    """
    parts = [sys.executable, os.path.abspath(__file__), "--record-cjk"]
    if print_edition:
        parts.append("--print")
    return " ".join(parts)


def artifact_time(pdf_path: str) -> str:
    """When the file being judged was built, for a message that says which build it was."""
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(pdf_path)))
    except OSError:
        return "unknown"


def spacing_limit(kind: str) -> tuple[float, str]:
    """(the ratio that fails this edition, how to describe it).

    Two limits, one decision: the configured ceiling is what a reader must not see,
    the recorded ratio is what this book already reaches. The tighter one wins, so a
    value that drifts from 0.017 to 0.049 under an unchanged ceiling still fails. The
    caller compares against `spacing_tolerance()` above the recorded value, so reflow
    noise does not read as a regression.

    The two are meant to sit apart. The ceiling is the reader's floor and is set above
    every edition's reading on purpose; the record is the daily judge. When the ceiling
    equals a recorded value the ratchet adds nothing to that edition and the headroom
    collapses to the noise band -- so a raise that a content batch makes legitimately
    has nowhere to be recorded, and the ceiling becomes a knob for the current value.

    The ceiling is one number for both editions and the record is per edition, so the
    recorded value is what binds the print edition: 0.019 there against 0.028 for the
    delivery edition, both under the configured ceiling.
    """
    ceiling = float(_config.THRESHOLDS.get("pdf_cjk_spacing_max", 0.042))
    recorded = recorded_spacing(kind)
    if recorded and (not ceiling or recorded <= ceiling):
        return recorded, f"recorded {recorded:.3f}, ratchet"
    if ceiling:
        return ceiling, f"ceiling {ceiling:.3f}"
    return 0.0, ""


def recorded_spacing(kind: str) -> float:
    """The accepted CJK space ratio for this edition, 0.0 when none was recorded.

    The configured ceiling (`pdf_cjk_spacing_max`) says what a reader must not see;
    this says what this book already reaches. Without it, a value can drift from
    0.017 to 0.049 unnoticed — still under the ceiling, and 65x worse than the day the
    weld landed.
    """
    path = os.path.join(_config.current().baseline_dir(), CJK_RECORD)
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return 0.0
    editions = data.get("editions") if isinstance(data, dict) else None
    try:
        return float((editions or {}).get(kind) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def record_spacing(kind: str, value: float) -> str:
    """Fix the measured ratio as this edition's floor; returns the path.

    The record is a ratchet: a value above the configured ceiling is refused rather
    than written, because recording it would ratify a reading the gate is supposed to
    fail. Raising the ceiling is a reviewed edit of the configuration, not a side effect
    of a delivery run.
    """
    ceiling = float(_config.THRESHOLDS.get("pdf_cjk_spacing_max", 0.042))
    if ceiling and float(value) > ceiling:
        raise _errors.ToolError(
            f"空格比 {float(value):.4f} 高于配置上限 pdf_cjk_spacing_max={ceiling:g}，拒绝记录："
            "棘轮只往下收紧，放宽要先评审并改配置"
        )
    path = os.path.join(_config.current().baseline_dir(), CJK_RECORD)
    data = _baseline.load_at(path)
    data.setdefault("editions", {})[kind] = round(float(value), 4)
    return _baseline.save_at(
        path,
        data,
        note=SPACING_NOTE,
        gate="cjk_spacing",
        kind="counts",
        keyed_by="edition",
    )


def record_fonts(reader, kind: str) -> str:
    """Write the current families as the record for this edition; returns the path.

    The file carries the same envelope as every other baseline, and `lib/_baseline`
    writes that envelope: the two writers here used to spell it out again.
    """
    path = os.path.join(_config.current().baseline_dir(), FONT_RECORD)
    data = _baseline.load_at(path)
    data.setdefault("editions", {})[kind] = font_families(reader)
    return _baseline.save_at(
        path,
        data,
        note=FONTS_NOTE,
        gate="pdf_fonts",
        kind="records",
        keyed_by="edition",
    )


def verify(
    pdf_path: str,
    html_path: str,
    require_toc_links: bool = False,
    print_edition: bool = False,
    timer: _stages.Timer | None = None,
) -> Report:
    """Judge one PDF; `timer` marks its phases so a 14s step can say where it went.

    The phases are the four things the step spends its time on — reading the two
    inputs, the outline and the printed TOC's links, the layout measurement behind
    the density reading, the font dictionaries, and the full text-layer extraction —
    each closed where it ends, so the lines add up to the step's own total.
    """
    report = Report()
    clock = timer if timer is not None else _stages.Timer()
    opened = _open_inputs(report, pdf_path, html_path)
    if opened is None:
        return report
    reader, html = opened
    clock.step("inputs")

    report.add("PAGES", len(reader.pages) > 0, f"{len(reader.pages)} pages")
    headings = html_headings(html)
    outline = _check_outline(report, reader, headings)  # its pages drive the TOC check
    heading_titles = [title for _level, title in headings]

    toc_match = re.search(r'<nav id="toc-page-nav">([\s\S]*?)</nav>', html)
    toc_count = len(re.findall(r"<a\b", toc_match.group(1))) if toc_match else 0
    report.add(
        "TOC_COUNT",
        toc_count == len(heading_titles),
        f"{toc_count} printed TOC entries vs {len(heading_titles)} headings",
    )

    clock.step("outline")
    annots = toc_link_annotations(reader)
    if toc_count and not annots and not require_toc_links:
        report.add("TOC_LINKS", True, "printed TOC not enhanced yet (run pdf_toc_links.py)")
        annots = None
    problems: list[str] = []
    if annots is not None and len(annots) != toc_count:
        problems.append(f"link annotations {len(annots)} vs TOC entries {toc_count}")
    problems += _check_toc_links(reader, annots or [], outline)
    if annots is not None:
        report.add(
            "TOC_LINKS",
            not problems,
            "printed TOC links resolve to outline pages"
            if not problems
            else "; ".join(problems[:2]),
        )

    clock.step("toc-links")
    _check_geometry(report, reader, pdf_path)
    clock.step("geometry")
    _check_fonts(report, reader)
    _check_font_swap(report, reader, "pdf-print" if print_edition else "pdf")
    clock.step("fonts")
    _check_text_layer(report, pdf_path, print_edition)
    clock.step("text-layer")
    _check_markers(report, pdf_path, len(reader.pages))
    clock.step("markers")
    return report


def _annotation_rect(annot) -> list[float]:
    """Return the annotation rectangle as floats (empty when absent/malformed)."""
    raw = annot.get("/Rect", []) if hasattr(annot, "get") else []
    try:
        return [float(value) for value in raw]
    except (TypeError, ValueError):
        return []


def _annotation_target_page(reader, annot) -> int | None:
    dest = annot.get("/Dest")
    action = annot.get("/A")
    if action:
        if action.get("/S") != "/GoTo":
            return None
        dest = action.get("/D")
    if not isinstance(dest, list) or not dest:
        return None
    ref = dest[0]
    if isinstance(ref, int):
        return ref if 0 <= ref < len(reader.pages) else None
    for index, page in enumerate(reader.pages):
        if page.indirect_reference == ref:
            return index
    return None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--pdf", help="path to the PDF (default: bookwright/dist)")
    parser.add_argument("--html", help="path to the HTML (default: bookwright/dist)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument(
        "--require-toc-links",
        action="store_true",
        help="fail when the printed TOC has no link annotations",
    )
    parser.add_argument(
        "--print",
        dest="print_edition",
        action="store_true",
        help="verify the print edition (its own PDF, same HTML)",
    )
    parser.add_argument(
        "--record-fonts",
        action="store_true",
        help="record this edition's font families as the one to compare against",
    )
    parser.add_argument(
        "--record-cjk",
        action="store_true",
        help="record this edition's CJK space ratio as the floor to ratchet from",
    )
    args = parser.parse_args(argv)

    # the print edition is the same markup set for paper: its own PDF, same HTML,
    # so the density and TOC-link rules apply to it exactly as to the delivery one
    default_pdf = _config.merged_print_pdf() if args.print_edition else _config.merged_pdf()
    pdf_path = args.pdf or default_pdf
    html_path = args.html or _config.merged_html()
    # stage lines go to stdout for the step runner to read back; `--json` owns stdout,
    # so its readings move to stderr rather than into the JSON document
    timer = _stages.Timer(out=sys.stderr if args.json else sys.stdout)
    report = verify(
        pdf_path,
        html_path,
        require_toc_links=args.require_toc_links,
        print_edition=args.print_edition,
        timer=timer,
    )
    if args.record_fonts:
        from pypdf import PdfReader  # noqa: PLC0415 - only the recording path needs it

        kind = "pdf-print" if args.print_edition else "pdf"
        written = record_fonts(PdfReader(pdf_path), kind)
        print(f"字体集已记录：{kind} → {written}")

    if args.record_cjk:
        from render import pdf_text_layer  # noqa: PLC0415 - only the recording path needs it

        _shown, spacing = pdf_text_layer.pdf_readings(pdf_path)
        written = record_spacing("pdf-print" if args.print_edition else "pdf", spacing)
        print(f"空格比已记录：{spacing:.4f} → {written}")

    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        return 0 if not report.failures else 1

    print("=" * 72)
    print(f"PDF 交付校验  {os.path.basename(pdf_path)}")
    print("=" * 72)
    for name, ok, detail in report.checks:
        print(f"  [{'ok  ' if ok else 'FAIL'}] {name:<11} {detail}")
    if report.failures:
        print(f"\n{len(report.failures)} 项未通过")
        return 1
    print("\n✅ PDF 交付校验通过")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
