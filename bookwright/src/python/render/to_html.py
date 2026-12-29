#!/usr/bin/env python3
"""Robust markdown to HTML converter - handles paired fences correctly."""

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import json
import re
from typing import cast

import html_anchors
import html_cache
import html_shell
import inline_md
from inline_md import assets_digest, md_to_html
from lib import _config, _fsutil, _mdtable, _mdutil
from lib import frontmatter as _frontmatter
from lib import layout as _layout
from render import toc_pages

_fsutil.pin_stdout_utf8()

docs_dir = _config.TOOLCHAIN_ROOT
src_dir = _config.MANUSCRIPT_DIR
dist_dir = _config.DIST_DIR


_fsutil.ensure_dir(_config.merged_html())

lines = _fsutil.read_lines(_config.merged_md())

# Where the body starts: the first level-one heading. It used to be the first
# `# 第N章`, which silently swallowed everything the front matter holds besides the
# title — the reading guide and the preface never reached the document, and no gate
# noticed because the outline simply had fewer entries than the manuscript.
cover_text, content_lines = _frontmatter.split(
    lines,
    [
        _config.TITLE,
        _config.project("display_title_en", _config.TITLE),
        _config.project("display_title_zh", _config.TITLE),
    ],
)

# Build TOC from main content only, tracking fence state
toc_entries = []
in_pre_toc = False
pre_toc_lang = ""
for i in range(len(content_lines)):
    raw_line = content_lines[i]
    stripped = raw_line.strip()
    if stripped.startswith("```"):
        if stripped.startswith("```mermaid"):
            continue
        lang = stripped[3:].strip()
        if not in_pre_toc:
            in_pre_toc = True
            pre_toc_lang = lang
        else:
            in_pre_toc = False
            pre_toc_lang = ""
        continue
    m = re.match(r"^(#{1,4})\s+(.+)$", raw_line.rstrip("\n"))
    if m:
        level = len(m.group(1))
        title = m.group(2).strip()
        anchor = title.lower()
        anchor = re.sub(r"[^\w一-鿿㐀-䶿\s-]", "", anchor)
        anchor = anchor.replace(" ", "-")
        # Never modify in_pre_toc when encountering a heading — doing so
        # corrupts fence state tracking for subsequent content. Only skip
        # if inside a non-text code block.
        if not (in_pre_toc and pre_toc_lang not in ("", "text")):
            toc_entries.append((level, title, anchor, i))
        continue


# Build TOC HTML (sidebar)
# The TOC header is the click target for collapsing the sidebar — making
# the whole row clickable instead of a tiny chevron at the corner is far
# easier to discover. Chevron rotates 180° when collapsed (handled in CSS
# via `body.sidebar-collapsed #sidebar-toggle .chev`).
toc_html = (
    '<button id="sidebar-toggle" type="button" '
    'aria-label="收起或展开目录侧栏" title="点击收起/展开目录（快捷键 [）">'
    '<span class="chev">‹</span><span class="lbl">TOC · 目录</span>'
    "</button>\n"
)
for level, title, anchor, _ in toc_entries:
    indent = f"toc-h{level}"
    toc_html += f'<a class="{indent}" href="#{anchor}">{md_to_html(title)}</a>\n'

# Build TOC page entries (h1-h4 full structure, matching sidebar TOC)
toc_page_entries = [e for e in toc_entries if e[0] <= 4]

# Build TOC page HTML (full-width, placed between cover and content)
toc_page_html = '<section id="toc-page">\n'
toc_page_html += '  <div class="toc-wrap">\n'
toc_page_html += '    <h1 class="toc-title">目录</h1>\n'
toc_page_html += '    <hr class="toc-rule">\n'
toc_page_html += '    <nav id="toc-page-nav">\n'
for level, title, anchor, _ in toc_page_entries:
    # the printed TOC carries one class per level: its styles are in the stylesheet, so
    # the HTML holds structure only (a page of 657 entries with inline styles weighed
    # more than the content it lists)
    depth = min(level, 4)
    toc_page_html += f'      <div class="toc-entry toc-level-{depth}">\n'
    toc_page_html += f'        <a class="toc-link" href="#{anchor}">{md_to_html(title)}</a>\n'
    toc_page_html += "      </div>\n"
toc_page_html += "    </nav>\n"
toc_page_html += "  </div>\n"
toc_page_html += "</section>\n"

HEADING_LINE_RE = re.compile(r"^(#{1,4})\s+(.+)$")


def _heading_html(stripped: str) -> str | None:
    """HTML for a markdown heading line, or None when the line is not one."""
    match = HEADING_LINE_RE.match(stripped)
    if not match:
        return None
    level = len(match.group(1))
    title = match.group(2).strip()
    anchor = _mdutil.slugify(title)
    return f'<h{level} id="{anchor}">{md_to_html(title)}</h{level}>\n'


def _escaped_code_line(stripped: str) -> str:
    """One line inside a code block, escaped for HTML.

    A figure's statement rows (`源：…`, `省略：…`) never reach this: they are dropped from
    the fence before the delivery copy is written (`_mdfigures.strip_statement_rows`), so
    a row met here is ordinary drawing text and is escaped like any other.
    """
    return stripped.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") + "\n"


# A line the generator owns: an HTML comment and nothing else.
_COMMENT_ONLY_RE = re.compile(r"^\s*<!--.*-->\s*$")
TABLE_ROW_RE = _mdutil.TABLE_ROW_RE


def _caption_line(stripped: str) -> bool:
    """A figure caption: one labelled line of its own, never the middle of a paragraph."""
    return stripped.startswith("**图 ") and stripped.endswith("**")


def _paragraph_line(stripped: str) -> bool:
    """Whether this line is prose a soft break split, or opens a block of its own.

    The manuscript is hard-wrapped: a blank line, a rule, a caption, a picture, a
    heading, a fence, a generated comment and the start of a table, a list or a quote
    all end a paragraph — the same boundary `_mdutil.prose_paragraphs()` draws for the
    audits, so the reader and the page agree on what one paragraph is.
    """
    return (
        bool(stripped)
        and stripped != "---"
        and not stripped.startswith("```")
        and not _caption_line(stripped)
        and not _mdutil.IMAGE_ONLY_RE.match(stripped)
        and not HEADING_LINE_RE.match(stripped)
        and not _COMMENT_ONLY_RE.match(stripped)
    )


# A wide glyph that already closes a phrase: a line may not end here and need a space after
# it when it wraps. `、` separates the items of a list, `，` the clauses of a sentence.
WIDE_ENDINGS = "、，。：；！？）)」』】”’"


def _wide(char: str) -> bool:
    """Whether the glyph takes a full cell: CJK writes without spaces between them."""
    return bool(char) and not char.isascii()


def join_wrapped(lines: list[str]) -> str:
    """One paragraph from the lines a hard wrap split it into.

    A soft break is layout, not text. Where the writer put a space, the space is already
    the last character of the line it follows; where two wide glyphs meet, and where a
    wide mark already closes the phrase (`、Parser`, `故事，让读者`), no space belongs;
    everywhere else the break stands for one space (`共 403 条`, `示例引擎`). Joining with
    a space everywhere prints a gap inside every Chinese phrase; joining with nothing
    melts the tokens of every English one.
    """
    text = ""
    for line in lines:
        if not line.strip():
            continue
        body = line.lstrip() if text.endswith((" ", "　")) else line
        if text and not text[-1].isspace() and not body[0].isspace():
            if text[-1] not in WIDE_ENDINGS and not (_wide(text[-1]) and _wide(body[0])):
                text += " "
        text += body
    return text


def _inline_html(stripped: str) -> str:
    """A prose line: blank, rule, figure caption, or a paragraph."""
    if stripped == "":
        return "\n"
    if stripped == "---":
        return "<hr>\n"
    if _caption_line(stripped):
        inner = stripped[2:-2]
        return f'<strong class="fig-caption">{md_to_html(inner)}</strong>\n'
    return f"<p>{md_to_html(stripped)}</p>\n"


def _opens_block(lines: list[str], index: int) -> bool:
    """Whether the line at `index` starts a table, a list or a quote: a block, not prose."""
    return _block_html(lines, index) is not None


def _wrapped_paragraph(lines: list[str], index: int) -> list[str]:
    """The paragraph starting at `index`: every wrapped line of it, stripped.

    A blank line, a rule, a caption, a picture, a heading, a fence and the start of a
    table, a list or a quote all end it. Those are the boundaries
    `_mdutil.prose_paragraphs()` draws for the audits, so the page and the reader count
    the same paragraphs.
    """
    if not _paragraph_line(lines[index].strip()):
        return []
    wrapped = [lines[index].rstrip("\n")]
    cursor = index + 1
    while cursor < len(lines):
        if not _paragraph_line(lines[cursor].strip()) or _opens_block(lines, cursor):
            break
        wrapped.append(lines[cursor].rstrip("\n"))
        cursor += 1
    return wrapped


# The print edition fits a block that is wider than the column by setting that block
# smaller, so the prose around it keeps the size the layout gave it (see
# `Layout.print_block_fit`). A listing is set at the code size the width budget allows;
# a table does not take a fit at all: its cells break inside a run and its columns are
# the shares `_mdtable` measured, so the table narrows itself instead of printing small.
LAYOUT, _layout_problems = _layout.Layout.from_mapping(_config.THRESHOLDS)
FIT_BLOCKS = bool(_layout.print_knob(_config.THRESHOLDS, "layout_print_fit_blocks"))
PRINT_LISTING_PX = LAYOUT.print_code_px(int(_config.THRESHOLDS.get("ascii_max_cols", 100)))

# The blocks that did not fit even at the readable floor: a fit cannot be honoured
# without dropping below `layout_print_code_min_px`, so each is printed at the floor and
# listed here. Clamping is the best a block can do on its own — refusing the fit would
# scale the whole chapter instead — but it is not silent.
FIT_AT_FLOOR: list[str] = []


def _print_fit_text(text: str, size_px: float) -> float | None:
    """The size a listing has to print at to stay inside the column, or `None`.

    A listing is measured by its own widest line (`Layout.print_fit_for_text`), not by a
    cell count: the fallback face draws a diagram's box-drawing glyphs and a CJK
    character at about one em, and counting them as `0.6em` cells is what left the wide
    diagrams untenured while they went on scaling their chapter.
    """
    return LAYOUT.print_fit_for_text(text, size_px) if FIT_BLOCKS else None


def _note_fit_at_floor(label: str) -> None:
    """Record a block the fit had to clamp to the readable floor."""
    FIT_AT_FLOOR.append(label)


def _fit_declaration(size: float) -> str:
    """`--print-fit` for a block the renderer measured as too wide for the column.

    A custom property rather than a size: it is inert until `@media print` reads it, so
    the screen edition keeps the size it was designed at and its own horizontal scroll.
    """
    return f"--print-fit:{size:g}px"


def _fit_open_tag(parts: list[str], tag: int, text: str) -> None:
    """Rewrite a `<pre>` opening tag with its print size; say so when the floor clamped it.

    The list is passed in: `render_body` builds one per chunk while the module keeps one
    for the assembled page, and writing a chunk's index into the page list raised
    IndexError the first time a chunk opened more listings than the page held.
    A block that fits, and every block of a book that did not ask for fitting, keeps the
    tag it was opened with.
    """
    if not FIT_BLOCKS:
        return
    fit = _print_fit_text(text, PRINT_LISTING_PX)
    if fit is None:
        return
    parts[tag] = f'<pre data-print-fit style="{_fit_declaration(fit)}"><code>\n'
    if LAYOUT.print_text_fit_overflows(text, PRINT_LISTING_PX):
        _note_fit_at_floor(f"清单「{text.strip()[:32]}」")


def _table_cells(row: str) -> list[str]:
    """The cells of one row; `\\|` inside a cell is a literal pipe, not a divider."""
    return _mdutil.table_cells(row)


def _table_html(rows: list[str]) -> str:
    """A markdown table: header from the first row, alignment from the separator.

    Body tables used to reach the page as literal `| a | b |` text — only the cover
    table had a renderer — so every comparison table in the book read as pipes.
    """
    header = _table_cells(rows[0])
    aligns: list[str] = []
    for cell in _table_cells(rows[1]):
        left, right = cell.startswith(":"), cell.endswith(":")
        aligns.append("center" if left and right else "right" if right else "left" if left else "")

    def render_cell(tag: str, text: str, index: int) -> str:
        style = (
            f' style="text-align:{aligns[index]}"' if index < len(aligns) and aligns[index] else ""
        )
        return f"<{tag}{style}>{md_to_html(text)}</{tag}>"

    # the width strategy comes from the content itself: a table of 2 columns is a
    # key/value pair and needs none, a table with more columns is where the squeezing
    # happens. The shares go into the colgroup, and `table-layout:fixed` is what makes
    # the browser use them as the column widths; a cell that still does not fit breaks
    # inside its run (`render/html_shell.py`) rather than widening the sheet.
    body = [_table_cells(row) for row in rows[2:]]
    columns = [
        [header[index]] + [row[index] for row in body if index < len(row)]
        for index in range(len(header))
    ]
    colgroup = _mdtable.colgroup(columns)
    attributes = ' style="table-layout:fixed"' if colgroup else ""
    out = [f"<table{attributes}>\n{colgroup}\n<thead><tr>"]
    out += [render_cell("th", text, index) for index, text in enumerate(header)]
    out.append("</tr></thead>\n<tbody>\n")
    for row in rows[2:]:
        cells = _table_cells(row)
        cells += [""] * (len(header) - len(cells))
        out.append(
            "<tr>"
            + "".join(render_cell("td", text, index) for index, text in enumerate(cells))
            + "</tr>\n"
        )
    out.append("</tbody>\n</table>\n")
    return "".join(out)


def _table_start(lines: list[str], index: int) -> bool:
    """A header row followed by its separator: a table, not a paragraph of pipes."""
    return _mdutil.table_start(lines, index)


def _list_html(lines: list[str], index: int) -> tuple[str, int] | None:
    """A run of bullets or numbered items as a real list, or None.

    A `- ` line used to reach the page as a paragraph that begins with a hyphen: the
    reader got the marker as text, no hanging indent, and no list styling at all. Only
    the bullet and the number are explained here; the item text is inline markdown.
    """
    first = _mdutil.LIST_ITEM_PREFIX_RE.match(lines[index].rstrip("\n"))
    if not first:
        return None
    ordered = first.group(0).strip()[0].isdigit()
    items: list[str] = []
    cursor = index
    while cursor < len(lines):
        raw = lines[cursor].rstrip("\n")
        if raw.startswith("```") or raw.strip().startswith("|"):
            break
        match = _mdutil.LIST_ITEM_PREFIX_RE.match(raw)
        if not match or match.group(0).strip()[0].isdigit() != ordered:
            break
        items.append(md_to_html(raw[match.end() :].strip()))
        cursor += 1
    tag = "ol" if ordered else "ul"
    body = "".join(f"<li>{item}</li>" for item in items)
    return f"<{tag}>{body}</{tag}>\n", cursor - index


def _quote_paragraphs(bodies: list[str]) -> str:
    """A quote's lines as paragraphs, with bullets inside the quote kept a list."""
    out: list[str] = []
    items: list[str] = []

    def flush() -> None:
        if items:
            out.append("<ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>")
            items.clear()

    for body in bodies:
        bullet = _mdutil.LIST_ITEM_PREFIX_RE.match(body)
        if bullet and not bullet.group(0).strip()[0].isdigit():
            items.append(md_to_html(body[bullet.end() :].strip()))
            continue
        flush()
        out.append(f"<p>{md_to_html(body)}</p>")
    flush()
    return "".join(out)


def _quote_html(lines: list[str], index: int) -> tuple[str, int] | None:
    """A run of `> ` lines as one blockquote, or None.

    Callouts are written as quotes in the manuscript; without this they were printed
    with the `>` still in front of the sentence, and a `> - item` callout kept its
    bullet as text.
    """
    if not lines[index].lstrip().startswith(">"):
        return None
    bodies: list[str] = []
    cursor = index
    while cursor < len(lines):
        raw = lines[cursor].rstrip("\n").lstrip()
        if not raw.startswith(">"):
            break
        body = raw[1:].strip()
        if body:
            bodies.append(body)
        cursor += 1
    return f"<blockquote>{_quote_paragraphs(bodies)}</blockquote>\n", cursor - index


def _block_html(lines: list[str], index: int) -> tuple[str, int] | None:
    """The multi-line block starting at `index` — table, list or quote — or None."""
    rows = [row.rstrip("\n") for row in lines]
    if _table_start(rows, index):
        end = index
        while end < len(lines) and TABLE_ROW_RE.match(rows[end]):
            end += 1
        return _table_html(rows[index:end]), end - index
    return _list_html(lines, index) or _quote_html(lines, index)


def render_body(body_lines):
    """Render body markdown to HTML; returns (html, fence count, unclosed-pre).

    The fence state machine stays here because it is the one thing the output
    depends on; heading, escaped line and inline markup are helpers.
    """
    content_parts: list[str] = []
    in_pre = False
    pre_lang = ""
    auto_exited = False
    fence_lines_found = 0
    # the index of the `<pre>` tag in `content_parts`, and the widest line inside it:
    # whether the block needs fitting is known only when it closes, and the attribute
    # belongs on the opening tag, so the tag is rewritten in place rather than the
    # whole listing being buffered
    pre_open: int | None = None
    pre_widest = ""
    pre_em = 0.0
    lines = list(body_lines)
    index = 0

    def closed_pre() -> str:
        """The closing tag, with the opening one fitted to the printed column.

        A listing wider than the column prints at the size that fits it, so one wide
        listing cannot make Chromium scale the chapter it sits in; a block that fits,
        or a book that did not ask for fitting, keeps the tag it was opened with.
        """
        nonlocal pre_open, pre_widest, pre_em
        tag, pre_open = cast(int, pre_open), None
        widest, pre_widest, pre_em = pre_widest, "", 0.0
        _fit_open_tag(content_parts, tag, widest)
        return "</code></pre>\n"

    while index < len(lines):
        line = lines[index]
        stripped = line.rstrip("\n")

        if _COMMENT_ONLY_RE.match(stripped) and not in_pre:
            # `<!-- generated:… -->` marks a block for the generator, not for the reader:
            # as prose it renders an empty paragraph above every generated table
            index += 1
            continue

        block = _block_html(lines, index)
        if block is not None:
            content_parts.append(block[0])
            index += block[1]
            continue

        index += 1

        if stripped.startswith("```"):
            fence_lines_found += 1
            lang = stripped[3:].strip()
            if not in_pre:
                if auto_exited and not lang:
                    # Bare ``` after auto-exit: consume it (closes original fence)
                    auto_exited = False
                    continue
                auto_exited = False  # ```text/```java starts fresh
                in_pre = True
                pre_lang = lang
                pre_open = len(content_parts)
                pre_widest = ""
                pre_em = 0.0
                content_parts.append("<pre><code>\n")
            else:
                in_pre = False
                pre_lang = ""
                content_parts.append(closed_pre())
            continue

        if in_pre:
            heading = HEADING_LINE_RE.match(stripped)
            if heading and pre_lang in ("", "text"):
                in_pre = False
                auto_exited = True
                content_parts.append(closed_pre())
            else:
                # the widest line decides the fit, so only it is kept; charged as it
                # prints — one em per wide glyph — because that is what paper shows
                line_em = LAYOUT.print_text_em(stripped)
                if line_em > pre_em:
                    pre_widest, pre_em = stripped, line_em
                content_parts.append(_escaped_code_line(stripped))
                continue

        heading_html = _heading_html(stripped)
        if heading_html is not None:
            # `index` already points past this line: advancing it again dropped the line
            # after every heading, which is where a chapter's first paragraph opens
            content_parts.append(heading_html)
            continue
        wrapped = _wrapped_paragraph(lines, index - 1)
        if wrapped:
            # every line the wrap split this paragraph into, as one `<p>`: a wrapped
            # paragraph that printed one paragraph per line was the renderer disagreeing
            # with the manuscript's own line convention, and printed a paragraph gap in
            # the middle of every sentence that crossed a line
            content_parts.append(f"<p>{md_to_html(join_wrapped(wrapped))}</p>\n")
            index += len(wrapped) - 1
            continue
        content_parts.append(_inline_html(stripped))

    if in_pre:
        content_parts.append(closed_pre())
    return "".join(content_parts), fence_lines_found, in_pre


# Fragments are cached per H1 chapter: the TOC, the anchors and the numbering are
# already final here, so a fragment depends only on its own markdown and on the inputs
# its HTML is built from. Two of those inputs live outside this file: `_mdtable` decides
# the table columns and `_mdutil` decides the heading ids, the slugs and the table cells
# every fragment carries, so the key carries both modules' bytes plus the numbers below.
# The print fit is one of those inputs: a fitted tag carries a size measured against the
# printed column, so a layout change has to re-render rather than serve the old size.
# `--full` ignores the cache and re-renders every chapter.
FULL_REBUILD = "--full" in _sys.argv[1:]


def _render_settings() -> dict:
    """The knobs this render is built with, as the modules that read them resolve them.

    Read through `table_knobs` and `Layout` rather than off the raw config, so a key this
    file spelled differently cannot make the cache key describe a layout the renderer
    never used.
    """
    low, high, fixed_from = _mdtable.table_knobs()
    return {
        "table_col_min_pct": low,
        "table_col_max_pct": high,
        "table_fixed_from_cols": fixed_from,
        "print_fit_blocks": int(FIT_BLOCKS),
        "print_fit_column_px": LAYOUT.print_column(),
        "print_fit_listing_px": PRINT_LISTING_PX,
        "print_fit_body_px": LAYOUT.body_size_px(),
        "print_fit_advance": LAYOUT.print_mono_advance,
        "print_fit_floor_px": LAYOUT.print_code_min_px,
    }


renderer_fingerprint = html_cache.input_fingerprint(
    [__file__, inline_md.__file__, _mdtable.__file__, _mdutil.__file__, _layout.__file__],
    _render_settings(),
)
content_parts: list[str] = []
fence_lines_found = 0
in_pre = False
reused = rendered = 0
chunk_keys: set[str] = set()
for chunk in html_cache.chunk_lines(content_lines):
    key = html_cache.key_for(chunk, renderer_fingerprint, assets_digest("".join(chunk)))
    chunk_keys.add(key)
    entry = None if FULL_REBUILD else html_cache.load(key)
    if entry is None:
        html, fences, unclosed = render_body(chunk)
        entry = {"html": html, "fences": fences, "unclosed": unclosed}
        html_cache.store(key, entry)
        rendered += 1
    else:
        reused += 1
    content_parts.append(entry["html"])
    fence_lines_found += int(entry.get("fences") or 0)
    in_pre = bool(entry.get("unclosed"))
html_cache.prune(chunk_keys)

content_html = "".join(content_parts)

# Build cover HTML
cover_title = _config.project("display_title_en", _config.TITLE)
cover_subtitle = _config.project("display_title_zh", _config.TITLE)
cover_lines = cover_text.strip().split("\n")
for cl in cover_lines:
    cl = cl.strip()
    if cl.startswith("# ") and not cl.startswith("# 第"):
        cover_title = cl[2:].strip()
    elif cl.startswith("## ") and "源代码" not in cl:
        cover_subtitle = cl[3:].strip()

# Extract meta content (the paragraph lines in the cover)
cover_desc = ""
cover_meta = ""
cover_tags = []
# v5.6: capture author block lines (one or two `**Name:** value` lines under
# the version meta). They live above the description paragraph and must
# render visibly on the title page so HTML readers see authorship just like
# the printed cover. Both `cover.md` and `front/copyright.md` carry author
# lines (intentional — copyright stays formal, cover stays the public face)
# so deduplicate by stripping markdown emphasis + colon variants when
# comparing.
cover_author_lines: list[str] = []
seen_author_keys: set[str] = set()
for cl in cover_lines:
    cl = cl.strip()
    if cl.startswith("版本 "):
        cover_meta = cl
    elif cl.startswith("深入剖析"):
        cover_desc = cl
    elif cl.startswith("共 "):
        cover_tags = [t.strip() for t in cl.split("·")]
    elif cl.startswith(("**作者", "**联系邮箱")):
        # Build a normalised dedup key. Two on-disk forms exist:
        #   `**作者**: 其·龙` (colon outside bold, copyright style)
        #   `**作者：其·龙**` (colon inside bold, cover style)
        # Normalise both to "作者:其·龙" so they compare equal.
        key = re.sub(r"\*+", "", cl)
        key = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", key)  # [text](url) → text
        key = key.replace("：", ":")
        key = re.sub(r"\s*:\s*", ":", key)  # squeeze whitespace around colon
        key = re.sub(r"\s+", " ", key).strip().lower()
        if key not in seen_author_keys:
            seen_author_keys.add(key)
            cover_author_lines.append(cl)

cover_author_html = ""
if cover_author_lines:
    cover_author_html = '<div class="author">\n'
    for line in cover_author_lines:
        cover_author_html += f"    <p>{md_to_html(line)}</p>\n"
    cover_author_html += "  </div>\n"

cover_tag_html = ""
if cover_tags:
    cover_tag_html = '<div class="tags">\n'
    for t in cover_tags:
        cover_tag_html += f"    <span>{md_to_html(t)}</span>\n"
    cover_tag_html += "  </div>\n"

# Extract 源代码信息 table from cover
cover_info_table = ""
in_info_section = False
for raw_line in cover_text.strip().split("\n"):
    stripped = raw_line.strip()
    if stripped == "## 源代码信息":
        in_info_section = True
        continue
    if in_info_section:
        if stripped.startswith("#") or stripped == "---":
            break
        if stripped.startswith("|") and stripped.endswith("|") and "---" not in stripped:
            cells = _mdutil.table_cells(stripped)
            if not cover_info_table:
                cover_info_table = '<table class="cover-info">\n<thead><tr>'
                for c in cells:
                    cover_info_table += f"<th>{md_to_html(c)}</th>"
                cover_info_table += "</tr></thead>\n<tbody>\n"
            else:
                cover_info_table += "<tr>"
                for c in cells:
                    cover_info_table += f"<td>{md_to_html(c)}</td>"
                cover_info_table += "</tr>\n"
if cover_info_table:
    cover_info_table += "</tbody>\n</table>\n"

# The chapter nav follows the manuscript's own H1 headings: the renderer must not know
# which chapters a book has, and an `id` that disagrees with the heading's anchor sends the
# prev/next links nowhere.
chapter_nav = [
    {"id": _mdutil.slugify(title), "title": title}
    for level, title, _anchor, _line in toc_entries
    if level == 1
]
chapter_nav_json = json.dumps(chapter_nav, ensure_ascii=False)
# One key per book, so two books open in the same browser do not share a sidebar state.
sidebar_key = _mdutil.slugify(_config.project("running_head", _config.TITLE)) + "-sidebar-collapsed"

HTML = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{_config.project("display_title_en", _config.TITLE)}</title>
<style>{html_shell.style()}</style>
</head>
<body>
<section id="cover">
  <h1>{cover_title}</h1>
  <h2>{cover_subtitle}</h2>
  <div class="divider"></div>
  <div class="meta">{md_to_html(cover_meta)}</div>
  {cover_author_html}
  <div class="desc">{md_to_html(cover_desc)}</div>
  {cover_info_table}
  {cover_tag_html}
  <div class="scroll-hint" role="button" tabindex="0">▼ 向下浏览</div>
</section>
{toc_page_html}
<div style="position:absolute;left:0;top:0;width:1px;height:1px;overflow:hidden;" aria-hidden="true">__CONTENT_START__</div>
<div id="page-wrap" class="page-wrap">
  <button id="toggle-sidebar" type="button">TOC</button>
  <button id="sidebar-expand" type="button" aria-label="展开目录侧栏" title="展开目录侧栏（快捷键 [）">›</button>
  <nav id="sidebar">
  {toc_html}
  </nav>
  <main id="content">
  {content_html}
  </main>
</div>
<script>
// Desktop sidebar collapse/expand: clicking the TOC header bar at the
// top of the sidebar slides it off-screen to widen the reading area; a
// floating chevron at top-left brings it back. The choice persists in
// localStorage so the reader's preference survives page reloads.
//
// Implementation note: handlers are attached via document-level event
// delegation (using closest() to find the trigger). This is robust to
// late-injected DOM, IIFE ordering, and any framework that swaps button
// nodes — direct addEventListener bindings can silently fall off when
// the original button is replaced.
(function() {{
    const body = document.body;
    const KEY = '{sidebar_key}';
    if (localStorage.getItem(KEY) === '1') {{
        body.classList.add('sidebar-collapsed');
    }}
    function setCollapsed(collapsed) {{
        body.classList.toggle('sidebar-collapsed', collapsed);
        try {{ localStorage.setItem(KEY, collapsed ? '1' : '0'); }} catch (e) {{ /* private mode */ }}
    }}
    document.addEventListener('click', (e) => {{
        const t = e.target;
        if (!t || !t.closest) return;
        if (t.closest('.scroll-hint')) {{ e.preventDefault(); const wrap = document.getElementById('page-wrap'); if (wrap) wrap.scrollIntoView({{behavior:'smooth'}}); return; }}
        if (t.closest('#toggle-sidebar')) {{ e.preventDefault(); const sb = document.getElementById('sidebar'); if (sb) sb.classList.toggle('open'); return; }}
        if (t.closest('#sidebar-toggle')) {{ e.preventDefault(); setCollapsed(true); return; }}
        if (t.closest('#sidebar-expand')) {{ e.preventDefault(); setCollapsed(false); return; }}
    }});
    // Keyboard shortcut: '[' toggles the sidebar (ignored when typing in form fields).
    document.addEventListener('keydown', (e) => {{
        if (e.key !== '[' || e.ctrlKey || e.metaKey || e.altKey) return;
        const tag = (e.target && e.target.tagName) || '';
        if (tag === 'INPUT' || tag === 'TEXTAREA' || e.target.isContentEditable) return;
        setCollapsed(!body.classList.contains('sidebar-collapsed'));
    }});
}})();

// Intro mode: hide the sidebar while the reader is on cover/TOC pages so
// the fixed-left sidebar doesn't overlay centered cover content or the
// full-width TOC. Sidebar reappears once main content enters the viewport.
(function() {{
    const body = document.body;
    const pageWrap = document.getElementById('page-wrap');
    if (!pageWrap) return;
    body.classList.add('intro-mode');
    const introObserver = new IntersectionObserver((entries) => {{
        entries.forEach(entry => {{
            // Once #page-wrap (the main content container) enters the
            // viewport at all, leave intro mode and show the sidebar.
            if (entry.isIntersecting) {{
                body.classList.remove('intro-mode');
            }} else if (entry.boundingClientRect.top > 0) {{
                // #page-wrap has scrolled below the viewport again
                // (reader scrolled back up to cover/TOC) — re-hide sidebar.
                body.classList.add('intro-mode');
            }}
        }});
    }}, {{ rootMargin: '0px 0px -20% 0px' }});
    introObserver.observe(pageWrap);
}})();

// Scroll spy for sidebar
(function() {{
const observer = new IntersectionObserver((entries) => {{
    entries.forEach(entry => {{
        if (entry.isIntersecting) {{
            document.querySelectorAll('#sidebar a').forEach(a => a.classList.remove('active'));
            const id = entry.target.id;
            const link = document.querySelector(`#sidebar a[href="#${{id}}"]`);
            if (link) link.classList.add('active');
        }}
    }});
}}, {{ rootMargin: '-20% 0px -70% 0px' }});
document.querySelectorAll('h1[id],h2[id],h3[id],h4[id]').forEach(h => observer.observe(h));
}})();

// Code block: line numbers + copy button
(function() {{
document.querySelectorAll('pre').forEach(pre => {{
    const code = pre.querySelector('code');
    if (!code || !code.textContent.trim()) return;
    const lines = code.innerHTML.split('\\n');
    const count = lines.length;

    // Create line numbers
    const lineNum = document.createElement('div');
    lineNum.className = 'line-nums';
    let nums = '';
    for (let i = 1; i <= count; i++) {{
        nums += i + '\\n';
    }}
    lineNum.textContent = nums;

    // Wrap code in code-content div
    const codeContent = document.createElement('div');
    codeContent.className = 'code-content';
    code.parentNode.insertBefore(codeContent, code);
    codeContent.appendChild(code);

    // Wrap everything in pre-wrap
    const wrap = document.createElement('div');
    wrap.className = 'pre-wrap';
    pre.insertBefore(wrap, pre.firstChild);
    wrap.appendChild(lineNum);
    wrap.appendChild(codeContent);

    // Copy button
    const btn = document.createElement('button');
    btn.className = 'copy-btn';
    btn.textContent = '复制';
    btn.onclick = function() {{
        const text = code.textContent;
        if (navigator.clipboard) {{
            navigator.clipboard.writeText(text).then(() => {{
                btn.textContent = '已复制';
                setTimeout(() => {{ btn.textContent = '复制'; }}, 2000);
            }});
        }} else {{
            // Fallback for file:// protocol
            const ta = document.createElement('textarea');
            ta.value = text; ta.style.position = 'fixed'; ta.style.left = '-9999px';
            document.body.appendChild(ta); ta.select();
            document.execCommand('copy');
            document.body.removeChild(ta);
            btn.textContent = '已复制';
            setTimeout(() => {{ btn.textContent = '复制'; }}, 2000);
        }}
    }};
    wrap.appendChild(btn);
}});
}})();

// Breadcrumb navigation
(function() {{
const content = document.getElementById('content');
if (!content) return;
const headings = content.querySelectorAll('h1[id],h2[id],h3[id]');
if (headings.length === 0) return;

const breadcrumb = document.createElement('div');
breadcrumb.id = 'breadcrumb';

function updateBreadcrumb() {{
    let trail = [];
    headings.forEach(h => {{
        const rect = h.getBoundingClientRect();
        if (rect.top <= 120) {{
            const level = parseInt(h.tagName.substring(1));
            trail = trail.filter(t => t.level < level);
            trail.push({{ level: level, id: h.id, text: h.textContent.trim() }});
        }}
    }});
    let html = '<a href="#content">首页</a>';
    trail.forEach((item, i) => {{
        html += '<span class="sep">›</span>';
        if (i === trail.length - 1) {{
            html += `<span class="current">${{item.text.replace(/^第\\d+章/, '')}}</span>`;
        }} else {{
            html += `<a href="#${{item.id}}">${{item.text.replace(/^第\\d+章/, '')}}</a>`;
        }}
    }});
    breadcrumb.innerHTML = html;
}}

updateBreadcrumb();
window.addEventListener('scroll', updateBreadcrumb);
content.insertBefore(breadcrumb, content.firstChild);
}})();

// Chapter navigation (prev/next)
(function() {{
const chapters = {chapter_nav_json};
const nav = document.createElement('div');
nav.id = 'chapter-nav';

function updateNav() {{
  let currentIdx = -1;
  chapters.forEach((ch, i) => {{
    const el = document.getElementById(ch.id);
    if (el) {{
      const rect = el.getBoundingClientRect();
      if (rect.top <= window.innerHeight / 2) currentIdx = i;
    }}
  }});
  let prevHtml = '', nextHtml = '';
  if (currentIdx > 0) {{
    prevHtml = `<a href="#${{chapters[currentIdx-1].id}}"><span class="nav-label">‹ 上一章</span><span class="nav-title">${{chapters[currentIdx-1].title}}</span></a>`;
  }} else {{
    prevHtml = `<span class="nav-disabled"><span class="nav-label">‹ 上一章</span></span>`;
  }}
  if (currentIdx >= 0 && currentIdx < chapters.length - 1) {{
    nextHtml = `<a href="#${{chapters[currentIdx+1].id}}"><span class="nav-label">下一章 ›</span><span class="nav-title">${{chapters[currentIdx+1].title}}</span></a>`;
  }} else {{
    nextHtml = `<span class="nav-disabled"><span class="nav-label">下一章 ›</span></span>`;
  }}
  nav.innerHTML = prevHtml + nextHtml;
}}

updateNav();
window.addEventListener('scroll', updateNav);
content.appendChild(nav);
}})();
</script>
</body>
</html>"""

# ids collide across chapters (an index and a glossary both run A–Z), and a fragment
# cache cannot see that: uniqueness is restored on the assembled document
_anchors, renamed_ids = html_anchors.unique_ids(HTML)
HTML = _anchors
_fsutil.write_text(_config.merged_html(), HTML)

# the printed page numbers belong to this text, not to the build that read them out of
# the PDF: a rebuild would otherwise ship an HTML whose TOC lost them
_stamped = toc_pages.reapply(_config.merged_html())

print(f"Generated: {_config.merged_html()}")
if _stamped:
    print(f"TOC page numbers restored: {_stamped}")
print(f"TOC entries: {len(toc_entries)}")
print(f"Fence lines: {fence_lines_found}")
print(f"Unclosed pre at EOF: {in_pre}")
print(f"Duplicate ids renamed: {renamed_ids}")
print(f"Chapter fragments: {reused} reused / {rendered} rendered")
# a block the fit had to clamp is a reading, not a failure: the sheet is asked to hold
# more than the floor allows, and paper shows it. Named so a redraw can find it.
for _block in FIT_AT_FLOOR:
    print(f"Print fit clamped to the readable floor, still over the column: {_block}")
