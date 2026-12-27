#!/usr/bin/env python3
"""Content-layer chapter detectors split out of `lib.chapter_defects`."""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence

from lib import _mdutil, _sentences

TABLE_SEP_RE = re.compile(r"^\s*\|(?:\s*:?-+:?\s*\|)+\s*$")


def _lines_outside_fences(text: str) -> list[tuple[int, str]]:
    rows: list[tuple[int, str]] = []
    in_fence = False
    for index, raw in enumerate(text.splitlines()):
        stripped = raw.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            rows.append((index, raw))
    return rows


SECTION_HEADING_NUM_RE = re.compile(r"^(#{1,6})\s+(\d+(?:\.\d+)+)(?:\.\s*|\s+|$)")
CHAPTER_HEADING_RE = re.compile(r"(?m)^#\s+第\s*(\d+)\s*章")
SECTION_POINTER_RE = re.compile(
    r"§(\d+(?:\.\d+){1,3})\s*(?:(?:中的?|的)\s*([^\s，。；、：:（）()§]{0,16}?)\s*)?(列|表)"
    r"(?![出在明入于举示达现])"
)
POINTER_NAME_QUOTES = "`'\"“”‘’「」『』"
API_ENTRY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")
DIAGRAM_FENCE_INFO = frozenset({"", "text", "txt", "ascii", "diagram", "md", "markdown"})
DIAGRAM_CARD_SEG_RE = re.compile(r"^`?([A-Za-z_][A-Za-z0-9_.]*)`?(?:\s|$|[（(·—])")
DIAGRAM_ARROW_RE = re.compile(
    r"([A-Za-z_][A-Za-z0-9_./-]*)\s*(?:──[^▶\n]*──▶|─+▶|->)\s*([A-Za-z_][A-Za-z0-9_./-]*)"
)
SOURCE_COORD_TOKEN_RE = re.compile(r"[A-Za-z_][\w./-]*:\d+")


def repeated_fact_sentences(text: str, *, min_chars: int = 12) -> int:
    """Excess copies of the same running-prose sentence inside one chapter.

    Fences, tables, headings and captions are layout, not written prose: the shared
    `_sentences.prose_sentences` reduction removes them (and rejoins wrapped lines), so
    a sentence repeated in two sections is counted once per copy after the first.
    """
    floor = max(1, int(min_chars))
    sentences = _sentences.prose_sentences(text, min_chars=floor - 1)
    counts: dict[str, int] = {}
    for sentence in sentences:
        key = re.sub(r"\s+", " ", sentence.strip()).rstrip("。；;.！!？?")
        if len(key) < floor:
            continue
        counts[key] = counts.get(key, 0) + 1
    return sum(count - 1 for count in counts.values() if count > 1)


def _api_entry_label(cell: str) -> str:
    match = API_ENTRY_RE.search(cell.replace("`", " "))
    return match.group(0) if match else ""


def _api_entries(text: str) -> list[str]:
    """Entry labels from every API coordinate table in one chapter."""
    lines = text.splitlines()
    entries: list[str] = []
    seen: set[str] = set()
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if (
            index + 1 < len(lines)
            and stripped.startswith("|")
            and TABLE_SEP_RE.match(lines[index + 1].strip())
        ):
            cells = [cell.strip() for cell in _mdutil.table_cells(stripped)]
            first = cells[0].lower() if cells else ""
            coordinate_header = cells[1].lower() if len(cells) > 1 else ""
            is_api = any(hint in first for hint in ("入口", "api")) and (
                "坐标" in coordinate_header or coordinate_header.strip() in ("源码位置", "位置")
            )
            if is_api:
                row = index + 2
                while row < len(lines) and lines[row].strip().startswith("|"):
                    if not TABLE_SEP_RE.match(lines[row].strip()):
                        values = _mdutil.table_cells(lines[row])
                        if values:
                            label = _api_entry_label(values[0])
                            if label and label not in seen:
                                seen.add(label)
                                entries.append(label)
                    row += 1
                index = row
                continue
        index += 1
    return entries


def _narrative_text(text: str) -> str:
    """Running prose only: fences, tables, headings and reference-only rows excluded."""
    rows: list[str] = []
    in_fence = False
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not stripped:
            continue
        piece = _mdutil.prose_line(raw)
        if not piece or piece.lstrip().startswith("#"):
            continue
        if _mdutil.reference_only(piece):
            continue
        rows.append(piece)
    return "\n".join(rows)


def _contains_identifier(text: str, token: str) -> bool:
    return bool(re.search(rf"(?<![A-Za-z0-9_]){re.escape(token)}(?![A-Za-z0-9_])", text))


def public_entry_coverage(text: str) -> tuple[int, int]:
    """(covered, listed) public entries named in running prose outside the API table."""
    entries = _api_entries(text)
    if not entries:
        return 0, 0
    prose = _narrative_text(text)
    short_counts: dict[str, int] = {}
    for entry in entries:
        short = entry.rsplit(".", 1)[-1]
        short_counts[short] = short_counts.get(short, 0) + 1
    covered = 0
    for entry in entries:
        variants = [entry]
        short = entry.rsplit(".", 1)[-1]
        if "." in entry and short_counts[short] == 1:
            variants.append(short)
        if any(_contains_identifier(prose, variant) for variant in variants):
            covered += 1
    return covered, len(entries)


def uncovered_public_entries(text: str) -> int:
    """Public API entries listed in the coordinate table with no narrative mention."""
    covered, total = public_entry_coverage(text)
    return total - covered


def _section_ancestors(number: str) -> list[str]:
    parts = number.split(".")
    return [".".join(parts[:index]) for index in range(len(parts), 0, -1)]


def section_numbers(text: str) -> set[str]:
    """Numbered section headings (`x.y`, `x.y.z`) outside code fences."""
    lines = text.splitlines()
    mask = _mdutil.fence_mask(lines)
    numbers: set[str] = set()
    for index, raw in enumerate(lines):
        if mask[index]:
            continue
        match = SECTION_HEADING_NUM_RE.match(raw.strip())
        if match:
            numbers.add(match.group(2))
    return numbers


def chapter_number(text: str) -> int | None:
    """The chapter number a chapter file declares (`# 第N章` or its first `x.y`)."""
    match = CHAPTER_HEADING_RE.search(text)
    if match:
        return int(match.group(1))
    for number in sorted(section_numbers(text)):
        prefix = number.split(".", 1)[0]
        if prefix.isdigit():
            return int(prefix)
    return None


def _section_index(text: str) -> dict[str, dict[str, list[str]]]:
    lines = text.splitlines()
    mask = _mdutil.fence_mask(lines)
    headings: list[tuple[int, str, str]] = []
    for index, raw in enumerate(lines):
        if mask[index]:
            continue
        match = SECTION_HEADING_NUM_RE.match(raw.strip())
        if match:
            headings.append((index, match.group(2), raw.strip()[match.end() :].strip()))
    sections: dict[str, dict[str, list[str]]] = {}

    def bucket(number: str) -> dict[str, list[str]]:
        return sections.setdefault(number, {"titles": [], "headers": []})

    for _index, number, title in headings:
        for ancestor in _section_ancestors(number):
            bucket(ancestor)["titles"].append(title)
    for index, raw in enumerate(lines):
        if mask[index] or index + 1 >= len(lines) or mask[index + 1]:
            continue
        if not _mdutil.table_row(raw) or not TABLE_SEP_RE.match(lines[index + 1].strip()):
            continue
        owner = next((num for line, num, _title in reversed(headings) if line < index), "")
        if not owner:
            continue
        cells = [cell.strip() for cell in _mdutil.table_cells(raw) if cell.strip()]
        for ancestor in _section_ancestors(owner):
            bucket(ancestor)["headers"].extend(cells)
    return sections


def _column_named(name: str, headers: Sequence[str]) -> bool:
    """Whether every part of a claimed column name matches a table header."""
    parts = [part for part in re.split(r"[与和及、/]", name) if part]
    return bool(parts) and all(
        any(part in cell or cell in part for cell in headers) for part in parts
    )


def dangling_pointers(
    text: str,
    *,
    chapter_numbers: Collection[int] | None = None,
    known_sections: Collection[str] | None = None,
) -> int:
    """Reader-visible `§x.y`/`第x章` pointers whose target is missing or misnamed."""
    sections = _section_index(text)
    local = set(sections)
    current = chapter_number(text)
    known_chapters = (
        {int(number) for number in chapter_numbers} if chapter_numbers is not None else None
    )
    known = set(known_sections) if known_sections is not None else None
    outside = "\n".join(line for _index, line in _lines_outside_fences(text))
    dangling = 0
    for match in _mdutil.SECTION_REF_RE.finditer(outside):
        ref = match.group(0)[1:]
        if ref in local:
            continue
        if known is not None:
            if ref in known:
                continue
            dangling += 1
            continue
        prefix = ref.split(".", 1)[0]
        if current is not None and prefix == str(current):
            dangling += 1
        elif known_chapters is not None and (
            not prefix.isdigit() or int(prefix) not in known_chapters
        ):
            dangling += 1
    for match in _mdutil.CHAPTER_REF_RE.finditer(outside):
        if known_chapters is not None and int(match.group(1)) not in known_chapters:
            dangling += 1
    for match in SECTION_POINTER_RE.finditer(outside):
        ref = match.group(1)
        name = (match.group(2) or "").strip().strip(POINTER_NAME_QUOTES)
        kind = match.group(3)
        if ref not in local:
            continue
        info = sections[ref]
        headers = [cell for cell in info["headers"] if cell]
        titles = info["titles"]
        if kind == "表":
            if not headers:
                dangling += 1
                continue
            values = (*titles, *headers)
            if name and not any(name in value or value in name for value in values):
                dangling += 1
        elif kind == "列":
            if name and (not headers or not _column_named(name, headers)):
                dangling += 1
    return dangling


def _diagram_nodes(body: str) -> set[str]:
    cards: set[str] = set()
    for line in body.splitlines():
        if "│" not in line:
            continue
        for segment in line.split("│"):
            value = segment.strip()
            if not value or SOURCE_COORD_TOKEN_RE.search(value):
                continue
            match = DIAGRAM_CARD_SEG_RE.match(value)
            if match:
                cards.add(match.group(1))
    if cards:
        nodes = set(cards)
    else:
        nodes: set[str] = set()
    for left, right in DIAGRAM_ARROW_RE.findall(body):
        nodes.update((left.rsplit("/", 1)[-1], right.rsplit("/", 1)[-1]))
    return nodes


def _diagram_node_sets(text: str) -> list[set[str]]:
    lines = text.splitlines()
    blocks: list[set[str]] = []
    index = 0
    while index < len(lines):
        match = re.match(r"^\s*```([A-Za-z0-9_-]*)\s*$", lines[index])
        if not match:
            index += 1
            continue
        info = match.group(1).lower()
        index += 1
        body: list[str] = []
        while index < len(lines) and not lines[index].strip().startswith("```"):
            body.append(lines[index])
            index += 1
        index += 1
        if info in DIAGRAM_FENCE_INFO:
            nodes = _diagram_nodes("\n".join(body))
            if nodes:
                blocks.append(nodes)
    return blocks


def duplicate_diagrams(text: str) -> int:
    """Excess figures in one chapter whose node/type-card set repeats an earlier one."""
    counts: dict[frozenset[str], int] = {}
    for nodes in _diagram_node_sets(text):
        key = frozenset(nodes)
        counts[key] = counts.get(key, 0) + 1
    return sum(count - 1 for count in counts.values() if count > 1)


