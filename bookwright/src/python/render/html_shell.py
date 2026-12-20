#!/usr/bin/env python3
"""HTML shell pieces for the single-file renderer: the stylesheet first.

The renderer is a flat script; its long literal blocks live here so the logic
stays readable. Moving text out must not change a byte of the output — the
build hash is the acceptance check.
"""

import functools
import os as _os
import sys as _sys

# importable from the renderer whether it runs as a script or as a module
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

from lib import fonts
from lib import layout as _layout_lib

try:
    from lib import _config
except ImportError:  # the stylesheet is importable on its own, without the book
    _config = None

# The printed column: the sheet decides its width, and a code line wider than the
# book's width budget decides the code size. Wrapping is the alternative to
# shrinking, and it is measured in pages -- so it is only used when the type would
# otherwise fall below the readable minimum, or when the book asks for it (see
# `Layout.print_wraps`).
#
# It goes inside the print media block: on screen a wide block scrolls in its own box,
# and a paper that cannot scroll has to wrap instead. All three rules below exist for the
# same reason — Chromium scales a whole rendered part, not one block, when anything inside
# it is wider than the page box, so one unbreakable block sets the type size of its chapter.
# A wrap breaks inside words, which is why the book that measured it chose `PRINT_FIT_CSS`
# instead; this block stays as the escape hatch for a book whose blocks are too wide to
# shrink.
PRINT_WRAP_CSS = (
    "  /* any unbreakable run in the printed column breaks rather than pushing the\n"
    "     part past the page box — `overflow-wrap` is inherited, so a rule of `=`\n"
    "     drawn in prose is covered as surely as a table cell or an inline name. */\n"
    "  #content { overflow-wrap: anywhere; }\n"
    "  /* a code line wider than the printed column wraps: overflow-x would clip it,\n"
    "     and paper cannot scroll. The wrap width is the column, so the two agree. */\n"
    "  pre, pre code, .code-content { white-space: pre-wrap; "
    "overflow-wrap: anywhere; overflow: visible; }\n"
    "  .line-nums { display: none; }\n"
    "  /* an auto-layout table is sized by its widest unbreakable run, and only\n"
    "     `anywhere` lowers that floor — `break-word` leaves the table as wide as\n"
    "     its text and the part is scaled instead. */\n"
    "  table { max-width: 100%; }\n"
)

# The alternative the book uses: a block that is wider than the column prints itself
# smaller, and the prose around it — and so the rest of the chapter — keeps the size the
# layout gave it. The size is measured per block by the renderer (`Layout.print_block_fit`)
# and arrives as an inline custom property, so the screen edition keeps the size and the
# scrollbar it was designed with and only paper reads it. Nothing here wraps: a listing
# that does not fit is set in smaller type, never cut in the middle of a word. A table is
# not fitted at all — it breaks inside a cell instead (see the print block below).
PRINT_FIT_CSS = (
    "  /* a listing wider than the printed column prints smaller by itself: Chromium\n"
    "     scales a whole rendered part when anything inside it overflows, and a part is a\n"
    "     chapter, so the one block that does not fit is the one that gives. */\n"
    "  pre[data-print-fit] { font-size: var(--print-fit); }\n"
    "  /* a prose call chain (`a→b→c…`) or a coordinate with no spaces has no break\n"
    "     opportunity and would widen the whole part; break only when nothing else fits. */\n"
    "  #content p, #content li { overflow-wrap: anywhere; }\n"
)

# One printed table cell's fixed horizontal box would sit inside its column's share, but
# the cells take no fit: they break inside a run instead, so only the padding and the
# border are left to keep in one place, beside the rule that sets them.
TABLE_CELL_PAD_X_PX = 12
TABLE_CELL_BORDER_X_PX = 1

STYLE = r"""
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { min-height: 100vh; }
body {
    font-size: 16px;
    font-family: var(--font-sans);
    font-synthesis: none;   /* fake bold cannot be embedded: Chromium writes Type3 glyphs */
    line-height: 1.8; color: #333; background: #fafafa;
    display: flex; flex-direction: column;
}
html { overflow-y: scroll; }

/* ===== Cover Info Table ===== */
/* A figure that is a picture rather than a text block: the bytes are inlined, so it
   is the only thing that has to fit the column. Keeping the aspect ratio means the
   printed page does not stretch a diagram the screen drew correctly. */
figure.diagram { margin: 1em 0; text-align: center; }
figure.diagram img { max-width: 100%; height: auto; }
figure.diagram .missing-asset {
    border: 1px dashed rgba(255,120,120,0.6); color: rgba(255,120,120,0.9);
    padding: 0.6em 0.8em; font-family: monospace; font-size: 0.9em;
}
@media print { figure.diagram { page-break-inside: avoid; } }

.cover-info { background: rgba(79,195,247,0.08); border: 1px solid rgba(79,195,247,0.2); border-radius: 8px; margin: 1.5em auto; width: auto; min-width: 280px; max-width: 520px; }
.cover-info th { background: transparent; color: #90caf9; font-weight: 600; text-align: center; border: none; padding: 6px 8px; font-size: 0.82em; letter-spacing: 1px; }
.cover-info td { color: rgba(255,255,255,0.75); border: none; padding: 5px 12px; font-size: 0.88em; }
.cover-info tr:nth-child(even) { background: rgba(255,255,255,0.03); }
.cover-info tr:hover { background: rgba(79,195,247,0.1); }

/* ===== Cover Page ===== */
#cover {
    min-height: 100vh; display: flex; flex-direction: column;
    justify-content: center; align-items: center; text-align: center;
    background-color: #0d1b2a;
    background: linear-gradient(135deg, #0d1b2a 0%, #1b2838 40%, #1a3a5c 100%);
    color: #fff; padding: 40px 20px; position: relative; overflow: hidden;
    isolation: isolate; flex-shrink: 0;
}
#cover::before {
    content: ''; position: absolute; top: -50%; left: -50%;
    width: 200%; height: 200%; z-index: -1;
    background: radial-gradient(ellipse at 30% 40%, rgba(79,195,247,0.08) 0%, transparent 60%),
                radial-gradient(ellipse at 70% 60%, rgba(255,152,0,0.05) 0%, transparent 50%);
    pointer-events: none;
}
#cover h1 {
    color: #fff; font-size: 2.6em; font-weight: 700; border: none;
    letter-spacing: 2px; margin: 0 0 0.3em; text-shadow: 0 2px 20px rgba(0,0,0,0.3);
    position: relative; z-index: 1; flex-shrink: 0;
}
#cover h2 {
    color: #90caf9; font-size: 1.3em; font-weight: 400; border: none;
    letter-spacing: 4px; margin: 0 0 2em; position: relative; z-index: 1; flex-shrink: 0;
}
#cover .divider {
    width: 80px; height: 3px; background: linear-gradient(90deg, #4fc3f7, #1565C0);
    margin: 0 auto 2em; border-radius: 2px; position: relative;
}
#cover .meta {
    color: rgba(255,255,255,0.6); font-size: 0.95em;
    letter-spacing: 2px; margin-bottom: 1.5em; position: relative;
}
#cover .author {
    color: rgba(255,255,255,0.85); font-size: 0.95em;
    line-height: 1.8; margin-bottom: 2em; position: relative;
}
#cover .author p { margin: 0.2em 0; }
#cover .author a { color: #90caf9; text-decoration: none; border-bottom: 1px dotted rgba(144,202,249,0.5); }
#cover .author a:hover { color: #fff; border-bottom-color: #fff; }
#cover .desc {
    max-width: 600px; color: rgba(255,255,255,0.75);
    font-size: 1em; line-height: 2; margin-bottom: 1.5em; position: relative;
}
#cover .tags {
    display: flex; flex-wrap: wrap; gap: 10px; justify-content: center;
    margin-bottom: 3em; position: relative;
}
#cover .tags span {
    background: rgba(79,195,247,0.15); border: 1px solid rgba(79,195,247,0.25);
    padding: 4px 14px; border-radius: 20px; font-size: 0.82em; color: #90caf9;
}
#cover .scroll-hint {
    position: absolute; bottom: 30px; color: rgba(255,255,255,0.3);
    font-size: 0.8em; letter-spacing: 2px; cursor: pointer;
    animation: bounce 2s infinite;
}
@keyframes bounce {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(8px); }
}

/* ===== Layout ===== */
.page-wrap { display: flex; flex: 1; }

#sidebar {
    position: fixed; left: 0; top: 0; bottom: 0; width: 280px;
    background: #1a1a2e; color: #ccc; overflow-y: auto;
    padding: 20px 0; z-index: 100;
    transition: opacity 0.25s ease, visibility 0.25s ease,
                transform 0.3s ease;
}
/* Hide the sidebar while reader is on cover or TOC page so it doesn't
   overlay the centered cover title and full-width table of contents.
   The sidebar reappears once the main content (#page-wrap) scrolls into
   view — handled by IntersectionObserver in the script below. */
body.intro-mode #sidebar { opacity: 0; visibility: hidden; pointer-events: none; }
body.intro-mode #toggle-sidebar { display: none; }
body.intro-mode #toc-page > div { margin-left: 0 !important; }
body.intro-mode #sidebar-expand { display: none; }

/* Desktop collapse: the TOC header row (#sidebar-toggle) acts as the
   collapse trigger. When collapsed, #sidebar slides off-screen to the
   left and #content drops its left margin to widen the reading area;
   the floating chevron #sidebar-expand at the top-left lets the reader
   bring the sidebar back. State persists in localStorage. */
#sidebar-expand {
    position: fixed; top: 12px; left: 12px; z-index: 150;
    width: 32px; height: 32px; padding: 0;
    background: #1a1a2e; color: #ccc;
    border: 1px solid rgba(255,255,255,0.15); border-radius: 4px;
    cursor: pointer; font-size: 16px; line-height: 30px;
    display: none; align-items: center; justify-content: center;
    box-shadow: 0 2px 8px rgba(0,0,0,0.15);
    transition: background 0.15s, color 0.15s;
}
#sidebar-expand:hover { background: #4fc3f7; color: #fff; border-color: #4fc3f7; }
body.sidebar-collapsed #sidebar { transform: translateX(-280px); }
body.sidebar-collapsed #content { margin-left: 0; max-width: 1100px; }
body.sidebar-collapsed #sidebar-expand { display: flex; }
#sidebar::-webkit-scrollbar { width: 5px; }
#sidebar::-webkit-scrollbar-thumb { background: #555; border-radius: 3px; }
/* TOC header row doubles as the collapse toggle — much clearer
   affordance than a tiny corner button. The chevron rotates 180° when
   the sidebar is collapsed (it's now reachable only via #sidebar-expand,
   but rotating in advance keeps the icon consistent across states). */
#sidebar-toggle {
    display: flex; align-items: center; gap: 8px;
    width: calc(100% - 24px); margin: 0 12px 8px; padding: 6px 12px 12px;
    background: transparent; border: none; border-bottom: 1px solid #333;
    color: #eee; font-size: 14px; letter-spacing: 1px; text-transform: uppercase;
    text-align: left; cursor: pointer; font-family: inherit;
    transition: color 0.15s, background 0.15s;
}
#sidebar-toggle:hover { color: #4fc3f7; background: rgba(79,195,247,0.05); }
#sidebar-toggle .chev {
    display: inline-block; font-size: 18px; line-height: 1;
    transition: transform 0.3s ease;
}
#sidebar-toggle .lbl { flex: 1; }
body.sidebar-collapsed #sidebar-toggle .chev { transform: rotate(180deg); }
#sidebar a {
    display: block; color: #aaa; text-decoration: none;
    padding: 4px 16px 4px 12px; font-size: 13px;
    border-left: 3px solid transparent; transition: all 0.15s;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
#sidebar a:hover, #sidebar a.active {
    color: #fff; background: rgba(255,255,255,0.05);
    border-left-color: #4fc3f7;
}
#sidebar .toc-h2 { padding-left: 24px; font-size: 12.5px; }
#sidebar .toc-h3 { padding-left: 38px; font-size: 12px; color: #888; }
#sidebar .toc-h4 { padding-left: 52px; font-size: 11.5px; color: #777; }
#content {
    margin-left: 280px; flex: 1; max-width: 960px;
    padding: 40px 48px; background: #fff; min-height: 100vh;
    scroll-padding-left: 290px; scroll-padding-top: 20px;
    transition: margin-left 0.3s ease, max-width 0.3s ease;
}
#toggle-sidebar {
    display: none; position: fixed; top: 12px; left: 12px; z-index: 200;
    background: #1a1a2e; color: #fff; border: none; border-radius: 4px;
    padding: 8px 12px; cursor: pointer; font-size: 18px;
}
@media (max-width: 768px) {
    #sidebar { left: -280px; transition: left 0.3s; }
    #sidebar.open { left: 0; }
    #content { margin-left: 0; padding: 48px 20px 20px; }
    #toggle-sidebar { display: block; }
    /* On mobile the hamburger toggle handles show/hide; suppress the
       desktop expand chevron to avoid two competing affordances. The
       sidebar header (#sidebar-toggle) stays visible since it's the
       TOC title; we just neutralise its collapse behaviour on mobile. */
    #sidebar-expand { display: none !important; }
    #sidebar-toggle { cursor: default; }
    #sidebar-toggle:hover { color: #eee; background: transparent; }
    #sidebar-toggle .chev { display: none; }
}
h1, h2, h3, h4 { color: #1565C0; margin-top: 1.5em; margin-bottom: 0.5em; font-family: var(--font-sans); scroll-margin-left: 290px; scroll-margin-top: 20px; }
#content h1 { font-size: 1.8em; border-bottom: 2px solid #1565C0; padding-bottom: 8px; position: relative; padding-top: 0.3em; page-break-before: always; }
#content h1::before {
    content: ''; display: block; width: 60px; height: 4px;
    background: linear-gradient(90deg, #1565C0, #4fc3f7);
    border-radius: 3px; margin-bottom: 10px;
}
h2 { font-size: 1.4em; border-bottom: 1px solid #e0e0e0; padding-bottom: 5px; }
h3 { font-size: 1.15em; }
h4 { font-size: 1.05em; color: #333; }
p { margin: 0.8em 0; text-align: justify; }
code {
    background: #f0f4f8; padding: 2px 6px; border-radius: 3px;
    font-family: var(--font-mono); font-size: 0.9em;
    color: #2d3748;
}
pre {
    background: #f4f5f7; padding: 12px; border-radius: 6px;
    overflow-x: auto; font-size: 12px; line-height: 1.0;
    font-family: var(--font-mono);
    border: 1px solid #d0d5dd; border-left: 4px solid #1565C0;
    margin: 1em 0; color: #1a1a2e;
}
pre code { background: none; padding: 0; color: inherit; display: block; }

/* Code block: line numbers & copy button */
.pre-wrap { display: flex; position: relative; }
.line-nums {
    text-align: right; user-select: none; color: #999;
    border-right: 1px solid #ddd; margin-right: 8px;
    min-width: 28px; font-size: 11px; line-height: 1.0;
    background: #edeff2; padding: 12px 6px 12px 12px;
    flex-shrink: 0; border-radius: 3px 0 0 3px; overflow: hidden;
}
.code-content { flex: 1; overflow-x: auto; padding: 12px 0; }
.code-content code { padding: 0; }
.copy-btn {
    position: absolute; top: 4px; right: 4px; z-index: 10;
    background: rgba(255,255,255,0.85); border: 1px solid #d0d5dd;
    border-radius: 4px; padding: 2px 8px; font-size: 11px;
    cursor: pointer; color: #555; opacity: 0; transition: opacity 0.2s;
}
.pre-wrap:hover .copy-btn { opacity: 1; }
.copy-btn:hover { background: #e3f2fd; border-color: #1565C0; color: #1565C0; }

/* Breadcrumb navigation */
#breadcrumb {
    font-size: 13px; color: #888; margin-bottom: 1em; padding: 6px 0;
    border-bottom: 1px solid #eee; display: flex; flex-wrap: wrap; gap: 4px;
}
#breadcrumb .sep { color: #ccc; margin: 0 4px; }
#breadcrumb a { color: #1565C0; text-decoration: none; }
#breadcrumb a:hover { text-decoration: underline; }
#breadcrumb .current { color: #555; font-weight: 500; }

/* Chapter navigation */
#chapter-nav {
    margin-top: 3em; padding-top: 1.5em; border-top: 2px solid #e0e0e0;
    display: flex; justify-content: space-between; gap: 20px;
}
#chapter-nav a {
    display: inline-block; padding: 8px 16px; border: 1px solid #d0d5dd;
    border-radius: 6px; color: #1565C0; text-decoration: none;
    font-size: 14px; transition: all 0.2s; max-width: 45%;
}
#chapter-nav a:hover { background: #e3f2fd; border-color: #1565C0; }
#chapter-nav .nav-label { font-size: 11px; color: #999; display: block; }
#chapter-nav .nav-title { font-weight: 500; }

table { border-collapse: collapse; width: 100%; margin: 1em 0; }
th, td { border: @TABLE_CELL_BORDER@; padding: 8px @TABLE_CELL_PAD_X@; text-align: left; }
table[style*="table-layout:fixed"] th, table[style*="table-layout:fixed"] td { overflow-wrap: anywhere; }  /* fixed columns only */
th { background: #1565C0; color: white; font-weight: 600; position: sticky; top: 0; }
tr:nth-child(even) { background: #f9f9f9; }
tr:hover { background: #eef4fb; }

/* ===== Figure Captions ===== */
strong.fig-caption {
    display: block; margin: 0.5em 0 1em; padding: 6px 12px;
    background: #f0f6ff; border-left: 3px solid #1565C0;
    border-radius: 0 4px 4px 0; font-size: 0.92em; color: #1a3a5c;
    line-height: 1.6;
}

blockquote {
    border-left: 4px solid #1565C0; margin: 1em 0;
    padding: 0.5em 1em; background: #f5f5f5; color: #555;
}
a { color: #1565C0; text-decoration: none; }
a:hover { text-decoration: underline; }
hr { border: none; border-top: 1px solid #ddd; margin: 2em 0; }
ul, ol { margin: 0.5em 0; padding-left: 2em; }
li { margin: 0.3em 0; }

/* ===== TOC Page ===== */
#toc-page { background: #fff; padding: 20px 0; }
.toc-wrap { max-width: 720px; margin: 0 auto; padding: 40px 20px; }
.toc-title { text-align: center; border: none; color: #1565C0; margin-bottom: 30px; }
.toc-rule { width: 60px; margin: 0 auto 30px; border-color: #1565C0; }
#toc-page-nav .toc-entry { margin-bottom: 10px; font-weight: bold; }
#toc-page-nav .toc-level-1 { margin-left: 0; font-size: 16px; color: #1565C0; }
#toc-page-nav .toc-level-2 { margin-left: 20px; font-size: 15px; color: #333; }
#toc-page-nav .toc-level-3 { margin-left: 40px; margin-bottom: 6px; font-size: 14px;
  font-weight: normal; color: #555; }
#toc-page-nav .toc-level-4 { margin-left: 60px; margin-bottom: 6px; font-size: 13px;
  font-weight: normal; color: #777; }
#toc-page-nav .toc-link { color: inherit; text-decoration: none; display: block;
  padding: 2px 8px; border-radius: 3px; }
.toc-page-num { font-size: 11px; color: #999; font-weight: normal; }
#toc-page a:hover { background: #f0f4f8 !important; text-decoration: none; }
@media (min-width: 769px) {
  #toc-page > div { margin-left: 280px !important; }
}
@media print {
  /* the printed TOC does not end the page itself: the first chapter's h1 already
     starts one, and two adjacent forced breaks leave a sheet with nothing on it */
  #toc-page { break-after: auto; }
  /* screen-only chrome: the breadcrumb trail belongs to a scrolling window, and a
     printed sheet that carries nothing but it reads as a blank page */
  #breadcrumb, #sidebar-toggle, #chapter-nav { display: none !important; }
  /* a caption belongs to the figure it names: a sheet that carries the caption
     alone tells the reader nothing */
  .fig-caption { break-before: avoid; page-break-before: avoid; }
  /* no single stranded line at the top or bottom of a sheet */
  p, li, ul, ol { orphans: 2; widows: 2; }
  /* the cover is one sheet: `min-height: 100vh` plus its padding overflows the page
     box, and the stats block lands alone on sheet 2. Let the content size it, keep
     the sheet break, and drop the on-screen scroll hint. */
  #cover {
    page-break-after: always; break-after: page; break-inside: avoid;
    min-height: 0; padding: 10mm 6mm; justify-content: center;
  }
  #cover h1 { font-size: 2.15em; margin-bottom: 0.25em; }
  #cover h2 { font-size: 1.15em; margin-bottom: 1.1em; }
  #cover .divider { margin-bottom: 1.1em; }
  #cover .desc { line-height: 1.65; margin-bottom: 1em; }
  #cover .cover-info { margin: 0.9em auto; }
  #cover .tags { margin-bottom: 1.2em; }
  #cover .scroll-hint { display: none; }
  #sidebar { display: none; }
  #content { margin-left: 0; max-width: 760px; width: auto; padding: 0; }
  /* the printed TOC obeys the same column as the body: a 280px sidebar offset
     would push its dot leaders past the sheet edge */
  #toc-page { max-width: 760px; }
  #toc-page > div { margin-left: 0 !important; }
  /* the PDF embeds fonts, and Chromium embeds only TrueType: the print role names
     the embeddable subset of the same list (lib/fonts.py print_stack) */
  body { font-family: var(--font-print-sans); }
  pre, code { font-family: var(--font-print-mono); }
  /* a listing stays on one sheet when it fits; a table that is taller than the
     remaining space must be allowed to continue on the next one, or it is pushed
     whole and leaves a sheet that carries nothing but its heading and one line.
     A split table repeats its header and never splits a row. */
  pre { page-break-inside: avoid; }
  /* a table does not widen the sheet: its cells break inside a run, so a path or an
     identifier that cannot be set on one line takes two lines inside its column share
     instead of pushing the chapter past the page box. `anywhere` rather than
     `break-word`: only `anywhere` lowers an auto-layout table's minimum width. */
  table th, table td { overflow-wrap: anywhere; }
  table { break-inside: auto; page-break-inside: auto; }
  thead { display: table-header-group; }
  tr { break-inside: avoid; page-break-inside: avoid; }
  h1, h2, h3, h4 { page-break-after: avoid; }
  #content p { text-align: left; }
  pre { font-size: 10px; }
  @page { size: A4; margin: 24mm 20mm; }
}
""".replace("@TABLE_CELL_BORDER@", f"{TABLE_CELL_BORDER_X_PX}px solid #ddd").replace(
    "@TABLE_CELL_PAD_X@", f"{TABLE_CELL_PAD_X_PX}px"
)


# The font stack is resolved from what this host actually has (see render/fonts):
# naming a family that is missing, or one that only exists as a .ttc collection,
# makes Chromium export the text as Type3 glyph procedures instead of embedding a
# font program. Candidates come from configuration, so another book can differ.
def _configured_families(key: str) -> list[str] | None:
    raw = _config.THRESHOLDS.get(key) if _config else None
    if isinstance(raw, str):
        return [name.strip() for name in raw.split(",") if name.strip()]
    if isinstance(raw, list):
        return [str(name).strip() for name in raw if str(name).strip()]
    return None


@functools.lru_cache(maxsize=1)
def sans_stack() -> str:
    """The sans stack for this host, resolved once per process."""
    return fonts.sans_stack(_configured_families("font_stack_sans"))


@functools.lru_cache(maxsize=1)
def mono_stack() -> str:
    """The mono stack for this host, resolved once per process."""
    return fonts.mono_stack(_configured_families("font_stack_mono"))


@functools.lru_cache(maxsize=1)
def print_sans_stack() -> str:
    """The sans stack the PDF may name: only faces Chromium can embed."""
    return fonts.print_stack(
        tuple(_configured_families("font_stack_sans") or fonts.DEFAULT_SANS), "sans-serif"
    )


@functools.lru_cache(maxsize=1)
def print_mono_stack() -> str:
    """The mono stack the PDF may name: only faces Chromium can embed."""
    return fonts.print_stack(
        tuple(_configured_families("font_stack_mono") or fonts.DEFAULT_MONO), "monospace"
    )


def apply_font_stacks(css: str) -> str:
    """Bind the two font roles to the stacks resolved for this machine.

    The stylesheet names roles (`var(--font-sans)`, `var(--font-mono)`) instead of
    families. Substituting by literal text meant a font-family added later kept its
    Windows-only list and silently lost the cross-platform fallback; a role can only
    be bound in one place.
    """
    # A screen stack may name anything the reader's device has; the printed page can
    # only carry TrueType outlines, so it gets its own pair of names (lib/fonts.py).
    roles = (
        f"--font-sans: {sans_stack()}; --font-mono: {mono_stack()}; "
        f"--font-print-sans: {print_sans_stack()}; --font-print-mono: {print_mono_stack()};"
    )
    root = f":root {{ {roles} }}"
    return (
        root + "\n" + css if ":root" not in css else css.replace(":root {", f":root {{ {roles}", 1)
    )


# ── Layout knobs ────────────────────────────────────────────────────────────
# Every dimension that decides density lives here, read from `[toolchain]`, so a
# different book (or a different reference edition) changes numbers, not code.
# one source of truth: a key added to the layout belongs to both sides
LAYOUT_DEFAULTS = dict(_layout_lib.DEFAULTS)


# numeric defaults, so a malformed config value still yields a usable number
DEFAULT_NUMBERS = {
    k: float(v) if isinstance(v, (int, float)) else 0.0 for k, v in LAYOUT_DEFAULTS.items()
}


def _layout_value(key):
    raw = _config.THRESHOLDS.get(key) if _config else None
    return LAYOUT_DEFAULTS[key] if raw in (None, "") else raw


def _style_rules(
    *,
    print_code,
    lead,
    print_column,
    wrap_css,
    fit_css,
    page_size,
    margin,
    column,
    body,
    para,
    head_before,
    head_after,
    list_gap,
    table_gap,
    prose_lead,
) -> dict[str, str]:
    """Stylesheet literal -> its configured value, in one table.

    Kept apart from `apply_layout` so the numbers are computed in one readable block
    and the substitutions stay a table: a new dimension is one row, not one more link
    in a method chain.
    """
    return {
        "  pre { font-size: 10px; }": f"  pre {{ font-size: {print_code:g}px; line-height: {lead}; }}",
        "  #content { margin-left: 0; max-width: 760px; width: auto; padding: 0; }": f"  #content {{ margin-left: 0; max-width: {print_column}px; "
        "width: auto; padding: 0; }",
        "  #toc-page { max-width: 760px; }": f"  #toc-page {{ max-width: {print_column}px; }}",
        "  @page { size: A4; margin: 24mm 20mm; }": fit_css
        + wrap_css
        + f"  @page {{ size: {page_size}; margin: {margin}; }}",
        "flex: 1; max-width: 960px;": f"flex: 1; max-width: {column}px;",
        "body {\n    font-size: 16px;": f"body {{\n    font-size: {body}px;",
        "    line-height: 1.8; color: #333;": f"    line-height: {prose_lead}; color: #333;",
        "p { margin: 0.8em 0; text-align: justify; }": f"p {{ margin: {para} 0; text-align: justify; }}",
        "margin-top: 1.5em; margin-bottom: 0.5em; font-family:": f"margin-top: {head_before}; margin-bottom: {head_after}; font-family:",
        "ul, ol { margin: 0.5em 0; padding-left: 2em; }": f"ul, ol {{ margin: {list_gap} 0; padding-left: 2em; }}",
        "table { border-collapse: collapse; width: 100%; margin: 1em 0; }": f"table {{ border-collapse: collapse; width: 100%; margin: {table_gap} 0; }}",
    }


def apply_layout(css: str) -> str:
    """Substitute the configured dimensions into the stylesheet.

    Density is set by the column and the type size, not by the renderer's scale: the
    printed column is the printable width, and the code size is whatever keeps a line
    at the book's width budget inside it. Two rules answer a block that is still wider:
    `layout_print_fit_blocks` prints that one block smaller (the renderer measured it),
    and `layout_print_wrap` wraps it. Wrapping keeps every block inside the column too,
    but it turns one diagram row into three text rows — measured at +164 pages on this
    book — and it breaks inside words, so it is the escape hatch: used when the fit would
    fall below the readable minimum, or when the book asks for it.
    """
    # one source for the derived numbers: the layout object owns the rules, so the
    # stylesheet cannot drift from what the PDF and EPUB renderers compute
    layout, _problems = _layout_lib.Layout.from_mapping(_config.THRESHOLDS if _config else {})
    lead = layout.code_line_height_value()
    prose_lead = layout.prose_line_height
    body = layout.body_size_px()
    column = layout.column()
    page_size = _layout_value("layout_page_size")
    margin = layout.print_page_margin()

    def number(key: str, fallback: float) -> float:
        """Threshold read from JSON may be a string or missing; never crash on it."""
        raw = _config.THRESHOLDS.get(key) if _config else None
        try:
            return float(str(raw))
        except (TypeError, ValueError):
            return fallback

    # print-only: the column cannot exceed the sheet, and the book's own width budget
    # decides the printed code size. The widest line the build produced is
    # not the right input: extraction joins table cells into one baseline, so a wide
    # table would shrink every code block in the book.
    columns = int(number("ascii_max_cols", 100))
    print_column = layout.print_column()
    print_code = layout.print_code_px(columns)
    wrap_css = PRINT_WRAP_CSS if layout.print_wraps(columns) else ""
    fit_css = (
        PRINT_FIT_CSS
        if bool(
            _layout_lib.print_knob(_config.THRESHOLDS if _config else {}, "layout_print_fit_blocks")
        )
        else ""
    )

    def gap(key: str) -> str:
        """One spacing value, scaled by the global multiplier and printed in em."""
        base = number(key, DEFAULT_NUMBERS[key])
        scale = number("layout_spacing_scale", DEFAULT_NUMBERS["layout_spacing_scale"])
        return f"{round(base * scale, 3)}em"

    para = gap("layout_para_gap_em")
    head_before = gap("layout_heading_gap_before_em")
    head_after = gap("layout_heading_gap_after_em")
    list_gap = gap("layout_list_gap_em")
    table_gap = gap("layout_table_gap_em")
    values = {
        "print_code": print_code,
        "lead": lead,
        "prose_lead": prose_lead,
        "print_column": print_column,
        "wrap_css": wrap_css,
        "fit_css": fit_css,
        "page_size": page_size,
        "margin": margin,
        "column": column,
        "body": body,
        "para": para,
        "head_before": head_before,
        "head_after": head_after,
        "list_gap": list_gap,
        "table_gap": table_gap,
    }
    for literal, replacement in _style_rules(**values).items():
        css = css.replace(literal, replacement)
    return css


@functools.lru_cache(maxsize=1)
def style() -> str:
    """The finished stylesheet, built on first use.

    Reading configuration and scanning font directories at import time made every
    importer pay for it, including the ones that never build a page, and it froze the
    settings of whichever process imported first.
    """
    return apply_layout(apply_font_stacks(STYLE))
