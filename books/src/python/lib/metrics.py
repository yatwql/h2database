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

from lib import _fsutil, _mdutil
from lib._lazy import config as _config

FENCE_RE = re.compile(r"^\s*`{3}(\w*)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(\S.*)$")
LIST_RE = _mdutil.LIST_ITEM_PREFIX_RE
SECTION_REF_RE = _mdutil.SECTION_REF_RE
CHAPTER_REF_RE = re.compile(r"第\s*\d+\s*章")
BOX_RE = re.compile(r"[┌┐└┘├┤┬┴┼]")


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
    out["figures"] = len(_mdutil.FIGURE_LINE_RE.findall(text))
    out["figures"] += len(_mdutil.FIGURE_LINE_UNBOLD_RE.findall(text))
    out["coords"] = len(ref_re.findall(text))
    out["symbols"] = len(_mdutil.SYMBOL_RE.findall(text))
    out["classes"] = len(_mdutil.CLASS_RE.findall(text))
    out["refs_section"] = len(SECTION_REF_RE.findall(text))
    out["refs_chapter"] = len(CHAPTER_REF_RE.findall(text))
    out["cjk"] = len(_mdutil.CJK_RE.findall(text))

    prose_text = "\n".join(lines[i] for i in prose)
    out["prose_chars"] = len(prose_text.replace(" ", ""))
    sentences = [part for part in _mdutil.SENTENCE_RE.split(prose_text) if len(part.strip()) > 1]
    out["sentences"] = len(sentences)

    paragraphs: list[str] = []
    buffer: list[str] = []
    for index, raw in enumerate(lines):
        stripped = raw.strip()
        if mask[index] or not stripped or stripped.startswith(("#", "|", "---")):
            if buffer:
                paragraphs.append("".join(buffer))
                buffer = []
            continue
        buffer.append(stripped)
    if buffer:
        paragraphs.append("".join(buffer))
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
    out["chapters"] = _chapter_rows(lines, mask, ref_re)
    return out


def _chapter_rows(lines: list[str], mask: list[bool], ref_re) -> list[dict]:
    """Per chapter (H1 `第N章 …`): lines, prose lines, coords, symbols, figures, CJK."""
    rows: list[dict] = []
    current: dict | None = None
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
        current["figures"] += len(_mdutil.FIGURE_LINE_RE.findall(raw))
        current["cjk"] += len(_mdutil.CJK_RE.findall(raw))
        if raw.strip() and not raw.lstrip().startswith(("#", "|")):
            current["prose"] += 1
    return rows


def _thin_sections(lines: list[str], mask: list[bool], titles: list[tuple[int, str]]) -> int:
    """Count of h2/h3 sections whose own prose is under 200 characters."""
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
        if chars < 200:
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


def pdf(path: str) -> dict:
    from pypdf import PdfReader  # noqa: PLC0415 - optional dependency

    reader = PdfReader(path)
    pages = len(reader.pages)
    box = reader.pages[0].mediabox
    try:
        width, height = float(box.width), float(box.height)
    except (TypeError, ValueError):      # a page without a readable box still has text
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
    text = []
    for page in reader.pages:
        try:
            text.append(page.extract_text() or "")
        except Exception:
            text.append("")
    joined = "\n".join(text)
    chars = len(joined.replace(" ", ""))

    def outline_count(items) -> int:
        total = 0
        for item in items:
            total += outline_count(item) if isinstance(item, list) else 1
        return total

    area_cm2 = (width / 72 * 2.54) * (height / 72 * 2.54)
    cjk = len(_mdutil.CJK_RE.findall(joined))
    return {
        "pages": pages,
        "bytes": os.path.getsize(path),
        "bytes_per_page": round(os.path.getsize(path) / pages) if pages else 0,
        "page_mm": (round(width / 72 * 25.4, 1), round(height / 72 * 25.4, 1)),
        "chars": chars,
        "cjk": cjk,
        "chars_per_page": round(chars / pages) if pages else 0,
        "cjk_per_page": round(cjk / pages) if pages else 0,
        "chars_per_cm2": round(chars / area_cm2, 1) if area_cm2 else 0,
        "outline": outline_count(reader.outline) if reader.outline else 0,
        "images": images,
        "fonts": sorted(fonts),
        "type3": sum(1 for name in fonts if name in ("None", "")),
        "pipe_rows": sum(1 for line in joined.splitlines() if line.count("|") >= 3),
    }


def epub(path: str) -> dict:
    archive = zipfile.ZipFile(path)
    names = archive.namelist()
    text = "".join(
        archive.read(name).decode("utf-8", "replace")
        for name in names
        if name.endswith((".xhtml", ".html"))
    )
    plain = re.sub(r"<[^>]+>", "", text)
    spine = 0
    for name in names:
        if name.endswith(".opf"):
            spine = len(re.findall(r"<itemref\b", archive.read(name).decode("utf-8", "replace")))
    return {
        "bytes": os.path.getsize(path),
        "entries": len(names),
        "xhtml": sum(1 for name in names if name.endswith((".xhtml", ".html"))),
        "spine": spine,
        "css_bytes": sum(len(archive.read(name)) for name in names if name.endswith(".css")),
        "images": sum(1 for name in names if name.lower().endswith((".png", ".jpg", ".svg"))),
        "tables": len(re.findall(r"<table\b", text)),
        "chars": len(plain.replace(" ", "").replace("\n", "")),
        "cjk": len(_mdutil.CJK_RE.findall(plain)),
    }


def html(path: str) -> dict:
    raw = _fsutil.read_text(path)
    body = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", "", raw, flags=re.S)
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))
    return {
        "bytes": os.path.getsize(path),
        "headings": {f"h{level}": len(re.findall(rf"<h{level}\b", raw)) for level in (1, 2, 3, 4)},
        "anchors": len(re.findall(r"<h[1-4] id=", raw)),
        "toc_links": len(re.findall(r'<a href="#', raw)),
        "tables": len(re.findall(r"<table\b", raw)),
        "pre": len(re.findall(r"<pre\b", raw)),
        "code": len(re.findall(r"<code\b", raw)),
        "css_bytes": sum(
            len(block) for block in re.findall(r"<style\b.*?</style>", raw, flags=re.S)
        ),
        "inline_styles": len(re.findall(r'style="', raw)),
        "chars": len(plain.replace(" ", "")),
        "cjk": len(_mdutil.CJK_RE.findall(plain)),
    }


def markdown(path: str) -> dict:
    text = _fsutil.read_text(path)
    lines = text.split("\n")
    mask, _opening = _blocks(lines)
    code = sum(1 for i, raw in enumerate(lines) if mask[i] and not FENCE_RE.match(raw))
    prose = sum(
        1
        for i, raw in enumerate(lines)
        if not mask[i] and raw.strip() and not raw.lstrip().startswith(("#", "|", "---"))
    )
    ref_re = _mdutil.source_ref_re(tuple(_config.source_suffixes()))
    return {
        "bytes": os.path.getsize(path),
        "lines": len(lines),
        "headings": {
            f"h{level}": len(re.findall(rf"^{'#' * level} ", text, re.M)) for level in (1, 2, 3)
        },
        "table_rows": sum(
            1 for i, raw in enumerate(lines) if not mask[i] and raw.strip().startswith("|")
        ),
        "figures": len(_mdutil.FIGURE_LINE_RE.findall(text)),
        "coords": len(ref_re.findall(text)),
        "symbols": len(_mdutil.SYMBOL_RE.findall(text)),
        "code_lines": code,
        "prose_lines": prose,
        "cjk": len(_mdutil.CJK_RE.findall(text)),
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
