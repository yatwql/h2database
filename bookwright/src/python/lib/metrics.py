#!/usr/bin/env python3
"""Measure a manuscript and its artifacts the same way twice, so two of them can be compared.

Every number a quality comparison quotes comes from here: the manuscript side is counted
from the Markdown itself (structure, references, density), the artifact side from the
files a build produced (pages, bytes, characters, fonts, tables). Nothing in this module
knows which book it measures — figures, coordinates and headings are read through the
shared shapes in `lib/_mdutil`, the suffixes come from `[sources]`, so another book (or
another language) measures its own metrics with the same code.

`audit/compare.py` turns two measurements into a report; this module only measures.
"""

from __future__ import annotations

import collections
import json
import os
import re
import zipfile

from lib import _fsutil, _mdfigures, _mdutil, _sentences, pdf_fonts, pdf_layout
from lib._lazy import config as _config

FENCE_RE = re.compile(r"^\s*`{3}(\w*)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(\S.*)$")
LIST_RE = _mdutil.LIST_ITEM_PREFIX_RE
SECTION_REF_RE = _mdutil.SECTION_REF_RE
CHAPTER_REF_RE = re.compile(r"第\s*\d+\s*章")
BOX_RE = re.compile(r"[┌┐└┘├┤┬┴┼]")
# the character class itself, for the pair rules that measure the text layer
CJK_CLASS = _mdutil.CJK_RE.pattern


def manuscript_files(root: str) -> list[str]:
    """Every Markdown file under a manuscript root, in a stable order."""
    out: list[str] = []
    for base, _dirs, names in os.walk(root):
        out.extend(os.path.join(base, name) for name in names if name.endswith(".md"))
    return sorted(out)


def _blocks(lines: list[str]) -> tuple[list[bool], list[bool]]:
    """(inside a fence, opens a fence) for each line — the shared fence rule."""
    mask = _mdutil.fence_mask(lines)
    opening = [False] * len(lines)
    for index, raw in enumerate(lines):
        if FENCE_RE.match(raw) and (index == 0 or not mask[index - 1]):
            opening[index] = True
    return mask, opening


def _caption_shape(text: str, lines: list[str], mask: list[bool], figures: dict) -> dict:
    """Caption length band, verb statistics and figure-form counts for one file."""
    caption_re = figures["caption"]
    caption_titles: list[str] = []
    figure_refs = 0
    for index, raw in enumerate(lines):
        if mask[index]:
            continue
        match = caption_re.match(raw.strip())
        stripped = raw.strip()
        if match:
            caption_titles.append(match.group(2).strip())
        elif stripped and not stripped.startswith(("|", "#", "---")):
            # a caption names its own figure; tables and headings are not prose
            figure_refs += len(figures["reference"].findall(raw))
    lengths = [len(title) for title in caption_titles]
    preset = (_config.CAPTIONS.get("presets") or {}).get("normal") or {
        "min_chars": 6,
        "max_chars": 35,
    }
    verbs = tuple(_config.CAPTIONS.get("leading_verbs") or ())
    vague = tuple(_config.CAPTIONS.get("vague_trailing") or ())
    no_verb = 0
    out_of_band = 0
    for title in caption_titles:
        length = len(title)
        if not preset["min_chars"] <= length <= preset["max_chars"]:
            out_of_band += 1
            continue
        if any(title.endswith(tail) and length - len(tail) <= 4 for tail in vague):
            continue
        if verbs and title[:2] not in verbs:
            no_verb += 1
    return {
        "caption_min": min(lengths, default=0),
        "caption_max": max(lengths, default=0),
        "caption_count": len(lengths),
        "caption_avg": round(sum(lengths) / len(lengths), 1) if lengths else 0,
        "caption_out_of_band": out_of_band,
        "caption_no_verb": no_verb,
        "figure_refs": figure_refs,
        "image_figures": sum(1 for line in lines if _mdutil.IMAGE_FIGURE_RE.match(line)),
        "ascii_markers": text.count(_mdfigures.ASCII_MARK),
    }


def manuscript(path: str) -> dict:
    """One manuscript file, measured: size, structure, references, prose shape."""
    text = _fsutil.read_text(path)
    lines = text.split("\n")
    mask, opening = _blocks(lines)
    out: dict = {"bytes": len(text.encode("utf-8")), "lines": len(lines)}

    langs: list[str] = []
    for raw, opens in zip(lines, opening, strict=False):
        match = FENCE_RE.match(raw) if opens else None
        if match:
            langs.append(match.group(1) or "bare")
    out["fences"] = len(langs)
    out["fence_langs"] = dict(sorted(collections.Counter(langs).items()))
    out["code_lines"] = sum(1 for i, raw in enumerate(lines) if mask[i] and not FENCE_RE.match(raw))

    prose = [
        i
        for i, raw in enumerate(lines)
        if not mask[i] and raw.strip() and not raw.lstrip().startswith(("#", "|", "---"))
    ]
    out["prose_lines"] = len(prose)
    out["table_rows"] = sum(
        1 for i, raw in enumerate(lines) if not mask[i] and raw.strip().startswith("|")
    )
    out["list_items"] = sum(1 for i, raw in enumerate(lines) if not mask[i] and LIST_RE.match(raw))

    ref_re = _mdutil.source_ref_re(tuple(_config.source_suffixes()))
    figures = _mdutil.figure_shapes()
    out["figures"] = len(figures["line"].findall(text))
    out["figures"] += len(figures["line_unbold"].findall(text))
    out["coords"] = len(ref_re.findall(text))
    out["symbols"] = len(_mdutil.SYMBOL_RE.findall(text))
    out["classes"] = len(_mdutil.CLASS_RE.findall(text))
    out["refs_section"] = len(SECTION_REF_RE.findall(text))
    out["refs_chapter"] = len(CHAPTER_REF_RE.findall(text))
    out["cjk"] = len(_mdutil.CJK_RE.findall(text))

    prose_text = "\n".join(lines[i] for i in prose)
    out["prose_chars"] = len(prose_text.replace(" ", ""))
    sentences = [part for part in _mdutil.sentence_re().split(prose_text) if len(part.strip()) > 1]
    out["sentences"] = len(sentences)

    paragraphs = _paragraph_units(lines, mask)
    out["paragraphs"] = len(paragraphs)
    out["long_paragraphs"] = sum(1 for p in paragraphs if len(p) > 400)

    out["excerpts"] = 0
    for index, _raw in enumerate(lines):
        if not opening[index]:
            continue
        for back in range(index - 1, max(-1, index - 5), -1):
            if ref_re.search(lines[back]):
                out["excerpts"] += 1
                break

    out["diagram_blocks"] = 0
    index = 0
    while index < len(lines):
        if opening[index]:
            end = index + 1
            body: list[str] = []
            while end < len(lines) and not FENCE_RE.match(lines[end]):
                body.append(lines[end])
                end += 1
            if any(BOX_RE.search(row) for row in body):
                out["diagram_blocks"] += 1
            index = end + 1
        else:
            index += 1

    out["headings"] = {f"h{level}": 0 for level in range(1, 7)}
    titles: list[tuple[int, str]] = []
    for index, raw in enumerate(lines):
        if mask[index]:
            continue
        match = HEADING_RE.match(raw)
        if match:
            out["headings"][f"h{len(match.group(1))}"] += 1
            titles.append((len(match.group(1)), match.group(2).strip()))
    out["duplicate_headings"] = len(titles) - len({title for _level, title in titles})
    out["heading_titles"] = [title for _level, title in titles]
    out["thin_sections"] = _thin_sections(lines, mask, titles)
    # the shapes a reader notices but the structural counts miss: how wide a drawn
    # block is against the printed column, and how much markup the prose carries
    out["duplicate_sentences"] = _prose_shape(lines, mask, prose)["duplicate_sentences"]
    out.update(_table_shape(lines, mask))
    out.update(_fence_shape(lines, mask))
    out.update(_inline_shape(text))
    out.update(_caption_shape(text, lines, mask, figures))
    out["chapters"] = _chapter_rows(lines, mask, ref_re)
    return out


def _chapter_rows(lines: list[str], mask: list[bool], ref_re) -> list[dict]:
    """Per chapter (H1 `第N章 …`): lines, prose lines, coords, symbols, figures, CJK."""
    rows: list[dict] = []
    current: dict | None = None
    figure_line = _mdutil.figure_shapes()["line"]
    for index, raw in enumerate(lines):
        if not mask[index]:
            heading = HEADING_RE.match(raw)
            if heading and len(heading.group(1)) == 1:
                number = re.match(r"^第\s*(\d+)\s*章", heading.group(2).strip())
                current = None
                if number:
                    current = {
                        "number": int(number.group(1)),
                        "lines": 0,
                        "prose": 0,
                        "coords": 0,
                        "symbols": 0,
                        "figures": 0,
                        "cjk": 0,
                    }
                    rows.append(current)
                continue
        if current is None:
            continue
        current["lines"] += 1
        current["coords"] += len(ref_re.findall(raw))
        current["symbols"] += len(_mdutil.SYMBOL_RE.findall(raw))
        current["figures"] += len(figure_line.findall(raw))
        current["cjk"] += len(_mdutil.CJK_RE.findall(raw))
        if raw.strip() and not raw.lstrip().startswith(("#", "|")):
            current["prose"] += 1
    return rows


# How short a section's own prose must be to count as thin when `[toolchain]` says
# nothing: the reading is a judgement about this book, so the number is a knob.
THIN_SECTION_CHARS = 200


def thin_section_chars() -> int:
    """`[toolchain] thin_section_chars`, or the fallback above when it is unset."""
    return _int_threshold("thin_section_chars", THIN_SECTION_CHARS)


def _thin_sections(lines: list[str], mask: list[bool], titles: list[tuple[int, str]]) -> int:
    """Count of h2/h3 sections whose own prose is under the configured length."""
    budget = thin_section_chars()
    positions = [i for i, raw in enumerate(lines) if not mask[i] and HEADING_RE.match(raw)]
    thin = 0
    for order, (index, level) in enumerate(zip(positions, (t[0] for t in titles), strict=False)):
        if level not in (2, 3):
            continue
        end = len(lines)
        for later, later_title in zip(positions[order + 1 :], titles[order + 1 :], strict=False):
            if later_title[0] <= level:
                end = later
                break
        chars = sum(
            len(lines[i].strip())
            for i in range(index + 1, end)
            if not mask[i] and lines[i].strip() and not lines[i].lstrip().startswith(("#", "|"))
        )
        if chars < budget:
            thin += 1
    return thin


def manuscript_tree(root: str) -> dict:
    """Every file under `root`, plus the totals and per-file rows a report needs."""
    rows = {
        os.path.relpath(path, root).replace(os.sep, "/"): manuscript(path)
        for path in manuscript_files(root)
    }
    totals: dict = collections.defaultdict(int)
    for row in rows.values():
        for key, value in row.items():
            if isinstance(value, int):
                totals[key] += value
    for level in range(1, 7):
        totals[f"h{level}"] = sum(row["headings"][f"h{level}"] for row in rows.values())
    tabs = collections.Counter()
    for row in rows.values():
        tabs.update(row["fence_langs"])
    totals["fence_langs"] = dict(sorted(tabs.items()))
    merged: dict[int, dict] = {}
    for row in rows.values():
        for chapter in row.pop("chapters", []):
            slot = merged.setdefault(
                chapter["number"],
                {"lines": 0, "prose": 0, "coords": 0, "symbols": 0, "figures": 0, "cjk": 0},
            )
            for key in ("lines", "prose", "coords", "symbols", "figures", "cjk"):
                slot[key] += chapter[key]
    return {"root": root, "files": rows, "totals": dict(totals), "chapters": merged}


# ---- artifacts -------------------------------------------------------------


def _pdf_faces(reader) -> dict[str, dict]:
    """Base font name → subtype and whether the face travels inside the file."""
    faces: dict[str, dict] = {}
    for page in reader.pages:
        resources = page.get("/Resources") or {}
        for key in resources.get("/Font") or {}:
            face = resources["/Font"][key].get_object()
            subtype = str(face.get("/Subtype", "?"))
            embedded = bool(pdf_fonts.font_is_embedded(face))
            faces[str(face.get("/BaseFont", "?"))] = {"subtype": subtype, "embedded": embedded}
    return faces


def _pdf_outline_depth(reader) -> dict[str, int]:
    """Outline entries per nesting level, so a flattened TOC shows up as a change."""
    depth: collections.Counter = collections.Counter()

    def walk(items, level: int) -> None:
        for item in items:
            if isinstance(item, list):
                walk(item, level + 1)
            else:
                depth[level] += 1

    try:
        walk(reader.outline or [], 1)
    except (AttributeError, TypeError, RecursionError):
        depth.clear()  # a malformed outline is reported by verify_pdf, not measured here
    return {f"h{level}": depth[level] for level in sorted(depth)}


def cjk_spacing(text: list[str]) -> float:
    """Share of Chinese character pairs the extraction reports with a space between.

    This is a reading of the extractor, not of the file. `pypdf` appends a space
    whenever the next fragment starts further right than the text just drawn plus the
    font's space width, and a justified CJK line advances past that on every glyph
    where its font declares no space at all — so a justified line arrives with a space
    between each character although no space code exists in the content stream, and the
    same text selected in a reader is continuous. The ratio therefore tracks how much
    justification a document carries; `render/verify_pdf` reports it with a ceiling so
    a change in that shape is visible instead of silent.
    """
    joined = "\n".join(text)
    spaced_pairs = len(re.findall(rf"{CJK_CLASS} {CJK_CLASS}", joined))
    tight_pairs = len(re.findall(rf"{CJK_CLASS}{CJK_CLASS}", joined.replace(" ", "")))
    return round(spaced_pairs / tight_pairs, 3) if tight_pairs else 0.0


def _complete_rows(text: str) -> int:
    """Lines the extractor returns as a whole table row: a pipe at both ends.

    Counting every line with three pipes counted the *fragments* a wrapped ASCII table is
    cut into, so one table read as eight rows on one page and as twelve on another — the
    reading moved with pagination instead of with content. A row the extractor kept whole
    starts and ends with a pipe; a fragment does not.
    """
    return sum(
        1
        for line in text.splitlines()
        if line.strip().startswith("|") and line.strip().endswith("|") and line.count("|") >= 3
    )


def _pdf_text_layer(text: list[str]) -> dict:
    """Everything that can be read off the extracted text of every page."""
    joined = "\n".join(text)
    return {
        "chars": len(joined.replace(" ", "")),
        "cjk": len(_mdutil.CJK_RE.findall(joined)),
        "pipe_rows": _complete_rows(joined),
        "blank_pages": sum(1 for page_text in text if len(re.sub(r"\s", "", page_text)) < 30),
        "cjk_spacing": cjk_spacing(text),
    }


def _pdf_links(reader) -> int:
    """Link annotations: what a reader can click, as opposed to what is only printed."""
    total = 0
    for page in reader.pages:
        try:
            total += sum(
                1
                for annot in page.get("/Annots") or []
                if annot.get_object().get("/Subtype") == "/Link"
            )
        except Exception:  # a broken annotation array is not a measurement failure
            continue
    return total


def pdf(path: str) -> dict:
    from pypdf import PdfReader  # noqa: PLC0415 - optional dependency

    reader = PdfReader(path)
    pages = len(reader.pages)
    box = reader.pages[0].mediabox
    try:
        width, height = float(box.width), float(box.height)
    except (TypeError, ValueError):  # a page without a readable box still has text
        width = height = 0.0
    fonts: collections.Counter = collections.Counter()
    images = 0
    for page in reader.pages:
        resources = page.get("/Resources") or {}
        for key in resources.get("/Font") or {}:
            face = resources["/Font"][key].get_object()
            name = re.sub(r"^/\w{6}\+", "", str(face.get("/BaseFont"))).lstrip("/")
            fonts[name] += 1
        for key in resources.get("/XObject") or {}:
            if resources["/XObject"][key].get_object().get("/Subtype") == "/Image":
                images += 1
    # the same extraction the text-layer repair and `verify_pdf` need: one read per
    # file version, cached by mtime+size (lib/pdf_pages.py)
    from lib import pdf_pages  # noqa: PLC0415 - only a PDF reading pays for it

    text = pdf_pages.cached_page_texts(path)
    layer = _pdf_text_layer(text)

    def outline_count(items) -> int:
        total = 0
        for item in items:
            total += outline_count(item) if isinstance(item, list) else 1
        return total

    area_cm2 = (width / 72 * 2.54) * (height / 72 * 2.54)
    faces = _pdf_faces(reader)
    links = _pdf_links(reader)
    # typography measured where it is decided (lib/pdf_layout): body size, leading and
    # column are what a reader feels, and they are not derivable from the page count
    layout = pdf_layout.measure(path)
    return {
        "pages": pages,
        "bytes": os.path.getsize(path),
        "bytes_per_page": round(os.path.getsize(path) / pages) if pages else 0,
        "page_mm": (round(width / 72 * 25.4, 1), round(height / 72 * 25.4, 1)),
        "chars": layer["chars"],
        "cjk": layer["cjk"],
        "chars_per_page": round(layer["chars"] / pages) if pages else 0,
        "cjk_per_page": round(layer["cjk"] / pages) if pages else 0,
        "chars_per_cm2": round(layer["chars"] / area_cm2, 1) if area_cm2 else 0,
        "outline": outline_count(reader.outline) if reader.outline else 0,
        "outline_depth": _pdf_outline_depth(reader),
        "images": images,
        "fonts": sorted(fonts),
        "font_objects": len(faces),
        "body_pt": layout.get("body_pt", 0.0),
        "body_share": layout.get("body_share", 0),
        "heading_pt": layout.get("heading_pt", 0.0),
        "prose_body_pt": layout.get("prose_body_pt", 0.0),
        "lines_per_page": layout.get("lines_per_page", 0),
        "chars_per_line": layout.get("chars_per_line", 0),
        "pitch_pt": layout.get("pitch_pt", 0.0),
        "pitch_ratio": layout.get("pitch_ratio", 0.0),
        "prose_pitch_ratio": layout.get("prose_pitch_ratio", 0.0),
        "prose_lines": layout.get("prose_lines", 0),
        "code_lines": layout.get("code_lines", 0),
        "sampled_pages": layout.get("sampled_pages", 0),
        "text_width_pt": layout.get("text_width_pt", 0.0),
        "not_embedded": sum(1 for face in faces.values() if not face["embedded"]),
        "type3": sum(1 for face in faces.values() if face["subtype"] == "/Type3"),
        "pipe_rows": layer["pipe_rows"],
        "blank_pages": layer["blank_pages"],
        "cjk_spacing": layer["cjk_spacing"],
        "link_annots": links,
        "links_per_page": round(links / pages, 2) if pages else 0,
    }


def epub(path: str) -> dict:
    archive = zipfile.ZipFile(path)
    names = archive.namelist()
    parts = {
        name: archive.read(name).decode("utf-8", "replace")
        for name in names
        if name.endswith((".xhtml", ".html"))
    }
    text = "".join(parts.values())
    plain = re.sub(r"<[^>]+>", "", text)
    spine = 0
    for name in names:
        if name.endswith(".opf"):
            spine = len(re.findall(r"<itemref\b", archive.read(name).decode("utf-8", "replace")))
    styles = "".join(
        archive.read(name).decode("utf-8", "replace") for name in names if name.endswith(".css")
    )
    sizes = {name: archive.getinfo(name).file_size for name in parts}
    metadata: set[str] = set()
    language = ""
    for name in names:
        if name.endswith(".opf"):
            opf = archive.read(name).decode("utf-8", "replace")
            metadata = {m.lower() for m in re.findall(r"<dc:([a-z]+)", opf)}
            found = re.search(r"<dc:language[^>]*>([^<]+)</dc:language>", opf)
            language = found.group(1).strip() if found else ""
    stacks = {
        " ".join(match.split())
        for match in re.findall(r"font-family\s*:\s*([^;\}]+)", text + styles)
    }
    return {
        "bytes": os.path.getsize(path),
        "uncompressed": sum(archive.getinfo(name).file_size for name in names),
        "entries": len(names),
        "xhtml": len(parts),
        "spine": spine,
        "chapters_one_h1": sum(1 for part in parts.values() if part.count("<h1") == 1),
        "files_without_h1": sum(1 for part in parts.values() if part.count("<h1") == 0),
        "css_bytes": len(styles),
        "css_rules": styles.count("{"),
        "font_stacks": len(stacks),
        "fonts": len([n for n in names if n.endswith((".ttf", ".otf", ".woff", ".woff2"))]),
        "images": sum(1 for name in names if name.lower().endswith((".png", ".jpg", ".svg"))),
        "tables": len(re.findall(r"<table\b", text)),
        "table_rows": len(re.findall(r"<tr\b", text)),
        "pre": len(re.findall(r"<pre\b", text)),
        "code": len(re.findall(r"<code\b", text)),
        "nav_links": len(re.findall(r"<a\s", text)),
        "metadata_fields": len(metadata),
        "language": language,
        "headings": {f"h{level}": len(re.findall(rf"<h{level}\b", text)) for level in (1, 2, 3)},
        "avg_part_bytes": round(sum(sizes.values()) / len(sizes)) if sizes else 0,
        "chars": len(plain.replace(" ", "").replace("\n", "")),
        "cjk": len(_mdutil.CJK_RE.findall(plain)),
    }


def html(path: str) -> dict:
    raw = _fsutil.read_text(path)
    body = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", "", raw, flags=re.S)
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))
    ids = re.findall(r'\sid="([^"]+)"', body)
    targets = set(re.findall(r'href="#([^"]+)"', body))
    styles = re.findall(r"<style\b.*?</style>", raw, flags=re.S)
    return {
        "bytes": os.path.getsize(path),
        "headings": {f"h{level}": len(re.findall(rf"<h{level}\b", body)) for level in (1, 2, 3, 4)},
        "anchors": len(re.findall(r"<h[1-4] id=", body)),
        "ids": len(ids),
        "duplicate_ids": len(ids) - len(set(ids)),
        "broken_anchors": len([target for target in targets if f'id="{target}"' not in body]),
        "toc_links": len(re.findall(r'href="#', body)),
        "sidebar_entries": len(re.findall(r'class="toc-h\d"', body)),
        "toc_page_numbers": len(re.findall(r"toc-page-num", body)),
        "tables": len(re.findall(r"<table\b", body)),
        "table_rows": len(re.findall(r"<tr\b", body)),
        "table_cells": len(re.findall(r"<t[hd]\b", body)),
        "pre": len(re.findall(r"<pre\b", body)),
        "code": len(re.findall(r"<code\b", body)),
        "blockquotes": len(re.findall(r"<blockquote\b", body)),
        "images": len(re.findall(r"<img\b", body)),
        "images_with_alt": len(re.findall(r"<img\b[^>]*alt=", body)),
        "css_bytes": sum(len(block) for block in styles),
        "css_rules": sum(block.count("{") for block in styles),
        "js_bytes": sum(len(m) for m in re.findall(r"<script\b.*?</script>", raw, flags=re.S)),
        "inline_styles": len(re.findall(r'style="', raw)),
        "inline_events": len(re.findall(r'\son[a-z]+="', raw)),
        "lang_declared": bool(re.search(r'<html[^>]*lang="', raw)),
        "viewport_declared": 'name="viewport"' in raw,
        "print_css": "@media print" in raw,
        "chars": len(plain.replace(" ", "")),
        "cjk": len(_mdutil.CJK_RE.findall(plain)),
    }


def _paragraph_units(lines: list[str], mask: list[bool]) -> list[str]:
    """Prose paragraphs: each list item and quote line is its own unit, not joined."""
    paragraphs: list[str] = []
    buffer: list[str] = []
    for index, raw in enumerate(lines):
        stripped = raw.strip()
        if mask[index] or not stripped or stripped.startswith(("#", "|", "---")):
            if buffer:
                paragraphs.append("".join(buffer))
                buffer = []
            continue
        if LIST_RE.match(raw) or stripped.startswith(">"):
            if buffer:
                paragraphs.append("".join(buffer))
                buffer = []
            paragraphs.append(stripped)
            continue
        buffer.append(stripped)
    if buffer:
        paragraphs.append("".join(buffer))
    return paragraphs


def _prose_shape(lines: list[str], mask: list[bool], prose_index: list[int]) -> dict:
    """Paragraphs and sentences, the two units a reader's eye measures."""
    prose_text = "\n".join(lines[i] for i in prose_index)
    sentences = [part for part in _sentences.sentence_split_re().split(prose_text) if part.strip()]
    paragraphs = _paragraph_units(lines, mask)
    keys = {
        _mdutil.TERM_KEY_RE.sub("", sentence)[:40]
        for sentence in sentences
        if len(_mdutil.TERM_KEY_RE.sub("", sentence)) > 20
    }
    repeated = sum(
        1 for sentence in sentences if len(_mdutil.TERM_KEY_RE.sub("", sentence)) > 20
    ) - len(keys)
    return {
        "paragraphs": len(paragraphs),
        "sentences": len(sentences),
        "long_paragraphs": sum(1 for p in paragraphs if len(p) > 400),
        "duplicate_sentences": repeated,
    }


def _table_shape(lines: list[str], mask: list[bool]) -> dict:
    """Row count, widest table, and rows that disagree with their own header."""
    blocks: list[list[str]] = []
    current: list[str] = []
    for index, raw in enumerate(lines):
        stripped = raw.strip()
        row = not mask[index] and stripped.startswith("|") and stripped.endswith("|")
        if row:
            current.append(stripped)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    ragged = 0
    widest = 0
    for block in blocks:
        body = [row for row in block if not _mdutil.TABLE_SEP_RE.match(row)]
        if not body:
            continue
        width = len(_mdutil.table_cells(body[0]))
        widest = max(widest, width)
        ragged += sum(1 for row in body[1:] if len(_mdutil.table_cells(row)) != width)
    return {
        "table_cols_max": widest,
        "ragged_table_rows": ragged,
        "markdown_tables": len(blocks),
    }


def _int_threshold(key: str, fallback: int) -> int:
    """A numeric threshold read from JSON may arrive as text or not at all."""
    try:
        return int(float(str(_config.THRESHOLDS.get(key, fallback))))
    except (TypeError, ValueError):
        return fallback


def _fence_shape(lines: list[str], mask: list[bool]) -> dict:
    """How much of the drawn or written block does not fit the printed column.

    The renderer sizes the code so that `ascii_max_cols` monospace cells fit the sheet;
    a Chinese character takes two cells, so a block drawn with Chinese labels runs out
    of room long before its line count says it does.
    """
    blocks: list[list[str]] = []
    current: list[str] = []
    for index, raw in enumerate(lines):
        if mask[index] and FENCE_RE.match(raw):
            if current:
                blocks.append(current)
            current = []
            continue
        if mask[index]:
            current.append(raw)
    if current:
        blocks.append(current)
    widest = max((_mdutil.display_width(row) for block in blocks for row in block), default=0)
    budget = _int_threshold("ascii_max_cols", 100)
    return {
        "wide_blocks": sum(
            1
            for block in blocks
            if block and max(_mdutil.display_width(row) for row in block) > budget
        ),
        "max_block_cols": widest,
    }


def _inline_shape(text: str) -> dict:
    """Markup a reader sees rendered: callouts, inline code, bold, lists, links."""
    return {
        "callouts": len(re.findall(r"^\s*>\s", text, re.M)),
        "inline_code": len(re.findall(r"`[^`\n]+`", text)),
        "bold": len(re.findall(r"\*\*[^*\n]+\*\*", text)),
        "lists_unordered": len(re.findall(r"^\s*[-*+] ", text, re.M)),
        "lists_ordered": len(re.findall(r"^\s*\d+\. ", text, re.M)),
        "links": len(_mdutil.LINK_RE.findall(text)),
    }


def markdown(path: str) -> dict:
    text = _fsutil.read_text(path)
    lines = text.split("\n")
    mask, _opening = _blocks(lines)
    code = sum(1 for i, raw in enumerate(lines) if mask[i] and not FENCE_RE.match(raw))
    prose_index = [
        i
        for i, raw in enumerate(lines)
        if not mask[i] and raw.strip() and not raw.lstrip().startswith(("#", "|", "---"))
    ]
    ref_re = _mdutil.source_ref_re(tuple(_config.source_suffixes()))
    return {
        "bytes": os.path.getsize(path),
        "lines": len(lines),
        "headings": {
            f"h{level}": len(re.findall(rf"^{'#' * level} ", text, re.M)) for level in (1, 2, 3, 4)
        },
        "fences": sum(1 for i, raw in enumerate(lines) if _opening[i]),
        "table_rows": sum(
            1 for i, raw in enumerate(lines) if not mask[i] and raw.strip().startswith("|")
        ),
        "figures": len(_mdutil.figure_shapes()["line"].findall(text)),
        "image_figures": sum(1 for line in lines if _mdutil.IMAGE_FIGURE_RE.match(line)),
        "coords": len(ref_re.findall(text)),
        "symbols": len(_mdutil.SYMBOL_RE.findall(text)),
        "classes": len(_mdutil.CLASS_RE.findall(text)),
        "refs_section": len(_mdutil.SECTION_REF_RE.findall(text)),
        "code_lines": code,
        "prose_lines": len(prose_index),
        "cjk": len(_mdutil.CJK_RE.findall(text)),
        **_prose_shape(lines, mask, prose_index),
        **_table_shape(lines, mask),
        **_fence_shape(lines, mask),
        **_inline_shape(text),
    }


MEASURERS = {".pdf": pdf, ".epub": epub, ".html": html, ".md": markdown}


def artifact(path: str) -> dict:
    """Measure one built artifact by its extension."""
    extension = os.path.splitext(path)[1].lower()
    measurer = MEASURERS.get(extension)
    if measurer is None:
        raise ValueError(f"no measurer for {extension}")
    result = measurer(path)
    result["kind"] = extension.lstrip(".")
    result["name"] = os.path.basename(path)
    return result


def artifact_tree(root: str) -> dict[str, dict]:
    """Every measurable artifact in a directory, by file name."""
    out: dict[str, dict] = {}
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return out
    for name in names:
        path = os.path.join(root, name)
        if os.path.isfile(path) and os.path.splitext(name)[1].lower() in MEASURERS:
            out[name] = artifact(path)
    return out


def dump(data: dict, path: str) -> bool:
    """Write a measurement as JSON next to a report, for later diffing.

    A measurement is evidence, not a deliverable: an unwritable path is reported to the
    caller instead of ending the run.
    """
    try:
        _fsutil.dump_json(path, json.loads(json.dumps(data, default=str)))
        return True
    except (OSError, SystemExit):
        return False
