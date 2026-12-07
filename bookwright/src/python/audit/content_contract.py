#!/usr/bin/env python3
"""The manuscript's own contract: figure numbers, sources, and citations.

A chapter's figures are numbered in reading order, a figure's source says what its
caption says, and every figure is cited somewhere. None of that was checked, and the
result was found by reading a rendered chapter: 图 7-7 carried 图 7-66's drawing, and
four chapters ran two interleaved number series (7-1…7-5, 7-65, 7-6, 7-66, 7-8…).

Advisory by default — the manuscript is the author's, and a mass renumber is a review
decision. `--strict` turns the same findings into a failure for whoever is doing that
review.

Usage:
  python audit/content_contract.py            # report
  python audit/content_contract.py --json
  python audit/content_contract.py --strict   # exit 1 when anything is found
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdutil

CAPTION_RE = _mdutil.FIGURE_CAPTION_RE
REFERENCE_RE = _mdutil.FIGURE_REF_RE
FENCE_RE = _mdutil.FENCE_LINE_RE
Figure = tuple[str, int, int, str]  # path, chapter, number, title


def _split_id(figure_id: str) -> tuple[int, int]:
    """`7-9` -> (7, 9); an appendix id is not this book's numbering and is skipped."""
    chapter, _, number = figure_id.partition("-")
    if not chapter.isdigit() or not number.isdigit():
        return -1, -1
    return int(chapter), int(number)


def _markdown_in(folder: str) -> list[str]:
    """The markdown files in one folder, sorted; an unreadable folder contributes none."""
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    return [os.path.join(folder, name) for name in names if name.endswith(".md")]


def chapters_in_order() -> list[str]:
    """The manuscript files in reading order (front, chapters, back)."""
    ordered = _markdown_in(os.path.join(_config.MANUSCRIPT_DIR, "front"))
    ordered += [path for path in _config.chapter_files() if os.path.isfile(path)]
    ordered += _markdown_in(os.path.join(_config.MANUSCRIPT_DIR, "back"))
    return ordered


def figures() -> list[Figure]:
    """Every caption outside a fence, in reading order."""
    found: list[Figure] = []
    for path in chapters_in_order():
        in_fence = False
        for line in _fsutil.read_lines(path):
            if FENCE_RE.match(line):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            match = CAPTION_RE.match(line.strip())
            if match:
                chapter, number = _split_id(match.group(1))
                if chapter < 0:  # an appendix figure has its own sequence
                    continue
                found.append((path, chapter, number, match.group(2).strip()))
    return found


def sources() -> dict[tuple[str, int, int], str]:
    """The fenced block a caption *owns*: the next non-blank line has to be a fence.

    A caption followed by prose does not own the fence further down — that fence
    belongs to whatever comes next, and pairing across a paragraph is how a figure
    ended up being judged against another figure's drawing.
    """
    out: dict[tuple[str, int, int], str] = {}
    for path in chapters_in_order():
        lines = _fsutil.read_lines(path)
        for index, line in enumerate(lines):
            match = CAPTION_RE.match(line.strip())
            if not match:
                continue
            chapter, number = _split_id(match.group(1))
            if chapter < 0:
                continue
            key = (path, chapter, number)
            start = index + 1
            # the pair form: picture, marker, then the fence
            while start < len(lines) and not lines[start].strip():
                start += 1
            if start < len(lines) and lines[start].startswith("!["):
                start += 1
                while start < len(lines) and not lines[start].strip():
                    start += 1
                if start < len(lines) and lines[start].strip().startswith("<!--"):
                    start += 1
            while start < len(lines) and not lines[start].strip():
                start += 1
            if start >= len(lines) or not FENCE_RE.match(lines[start]):
                out[key] = ""
                continue
            body: list[str] = []
            for follow in lines[start + 1 :]:
                if FENCE_RE.match(follow):
                    break
                body.append(follow)
            out[key] = "\n".join(body)
    return out


def order_problems(found: list[Figure]) -> list[dict]:
    """A chapter's figures must read 1…N across all of its files."""
    by_chapter: dict[int, list[int]] = {}
    for _path, chapter, number, _title in found:
        by_chapter.setdefault(chapter, []).append(number)
    problems: list[dict] = []
    for chapter, numbers in sorted(by_chapter.items()):
        expected = list(range(1, len(numbers) + 1))
        if numbers != expected:
            problems.append(
                {
                    "kind": "ORDER",
                    "chapter": chapter,
                    "detail": f"图号不是 1…{len(numbers)} 的阅读顺序：{numbers[:12]}…",
                    "count": sum(1 for a, b in zip(numbers, expected, strict=False) if a != b),
                }
            )
    return problems


def source_problems(found: list[Figure], bodies: dict) -> list[dict]:
    """A figure's own source must not cite a different figure.

    The fence's first line is often a lead-in written by the section above it
    (「如图 5-12 所示，」 immediately followed by that figure's art); a citation there
    belongs to the prose before the figure, so the source starts on the second line.
    """
    problems: list[dict] = []
    for path, chapter, number, _title in found:
        body = bodies.get((path, chapter, number), "")
        lines = body.split("\n")
        if lines and REFERENCE_RE.search(lines[0]):
            lines = lines[1:]
        body = "\n".join(lines)
        for match in REFERENCE_RE.finditer(body):
            other = _split_id(match.group(1))
            if other != (chapter, number):
                problems.append(
                    {
                        "kind": "SOURCE_CITES_OTHER",
                        "chapter": chapter,
                        "number": number,
                        "detail": f"图 {chapter}-{number} 的图源里写着「图 {other[0]}-{other[1]}」",
                    }
                )
                break
    return problems


def figure_gap() -> int:
    """`style.json [figures] source_max_gap`: how far from its caption a drawing may sit.

    A book's setting, not the toolchain's: how tightly a figure is bound to its caption is
    a judgement about this manuscript's prose, and another book may want a looser one.
    """
    value = (_config.STYLE_POLICY.get("figures") or {}).get("source_max_gap", 6)
    try:
        return int(value or 0) or 6
    except (TypeError, ValueError):
        return 6


def detached_problems(found: list[Figure], max_gap: int) -> list[dict]:
    """Figures whose drawing sits too far from the caption that names it.

    `sources()` pairs a caption with a fence that follows it immediately, so a drawing
    pushed down by two paragraphs and a table is not paired at all — the figure reads as
    a caption and an explanation, and the audit sees nothing to complain about. This
    closes that hole from the other side: a figure's drawing may sit just below the
    caption or just above it (art first is a legitimate order), but it has to be near.
    The search stops at the next caption or heading, whose drawing a fence beyond it is.
    """
    problems: list[dict] = []
    for path, chapter, number, title in found:
        lines = _fsutil.read_lines(path)
        caption_at = None
        for index, line in enumerate(lines):
            match = CAPTION_RE.match(line.strip())
            if match and _split_id(match.group(1)) == (chapter, number):
                caption_at = index
                break
        if caption_at is None:
            continue
        gap = _attachment_gap(lines, caption_at)
        if gap is None or gap > max_gap:
            problems.append(
                {
                    "kind": "SOURCE_FAR",
                    "chapter": chapter,
                    "number": number,
                    "detail": (
                        f"图 {chapter}-{number} 的图源在 {gap} 行之外"
                        if gap is not None
                        else f"图 {chapter}-{number} 附近没有图源"
                    ),
                    "title": title,
                    "path": path,
                }
            )
    return problems


def _attachment_gap(lines: list[str], caption_at: int) -> int | None:
    """Lines from the caption to its nearest drawing, below or above; None if neither.

    "Drawing" is either form this book uses: a fenced block, or an `![](...)` picture
    line (which may be followed by its ASCII fallback). Prose in between does not stop
    the search — a lead-in sentence between a caption and its picture is normal — so the
    scan runs to the first drawing, the next caption or the next heading, whichever
    comes first. A picture whose alt names a *different* figure belongs to its neighbour
    and is skipped: adjacent captions share the drawing below them.
    """
    limit = caption_at + 40
    offset = caption_at + 1
    seen_content = False
    while offset < min(len(lines), limit):
        stripped = lines[offset].strip()
        if CAPTION_RE.match(stripped):
            # a run of adjacent captions shares the drawing below the last of them
            if seen_content:
                break
            offset += 1
            continue
        if stripped.startswith("#"):
            break
        if stripped:
            seen_content = True
        if stripped.startswith("!["):
            if _names_another_figure(stripped, lines[caption_at]):
                offset += 1
                continue
            return offset - caption_at
        if FENCE_RE.match(lines[offset]):
            return offset - caption_at
        offset += 1
    offset = caption_at - 1
    while offset >= max(0, caption_at - 40):
        stripped = lines[offset].strip()
        if CAPTION_RE.match(stripped) or stripped.startswith("#"):
            break
        if FENCE_RE.match(lines[offset]):
            return caption_at - offset
        offset -= 1
    return None


def _names_another_figure(image_line: str, caption_line: str) -> bool:
    """Whether a picture line's alt names a figure other than `caption_line` does."""
    here = CAPTION_RE.match(caption_line.strip())
    there = _mdutil.FIGURE_REF_RE.search(image_line)
    if not here or not there:
        return False
    return here.group(1) != there.group(1)


LEAD_DUP_RE = re.compile(r"如图\s*([0-9A-Z]+-\d+)\s*所示[，,]\s*如图\s*([0-9A-Z]+-\d+)\s*所示")


def lead_dup_problems() -> list[dict]:
    """A sentence that introduces two figures twice — 「如图 3-11 所示，如图 3-10 所示，…」.

    Moving a lead-in paragraph above its caption can leave the paragraph's own opening
    reference in front of the one it now carries: the sentence then names two figures in
    two clauses and the reader cannot tell which one it is about. The two agree as
    「如图 A、图 B 所示」.
    """
    problems: list[dict] = []
    for path in chapters_in_order():
        for number, line in enumerate(_fsutil.read_lines(path), start=1):
            for match in LEAD_DUP_RE.finditer(line):
                problems.append(
                    {
                        "kind": "LEAD_DUP",
                        "detail": f"{os.path.basename(path)}:{number} 同时写了图 {match.group(1)} 与图 {match.group(2)}",
                        "path": path,
                    }
                )
    return problems


def citation_problems(found: list[Figure]) -> list[dict]:
    """Every figure should be cited at least once, outside fences."""
    text = "\n".join(_fsutil.read_text(path) for path in chapters_in_order())
    uncited: list[dict] = []
    for _path, chapter, number, title in found:
        pattern = re.compile(rf"图 {chapter}-{number}(?!\d)")
        if len(pattern.findall(text)) <= 1:  # the caption itself is one
            uncited.append(
                {"kind": "UNCITED", "chapter": chapter, "number": number, "detail": title[:40]}
            )
    return uncited


def dangling_problems(found: list[Figure]) -> list[dict]:
    """A reference to a figure that does not exist.

    Renumbering rewrites prose but deliberately leaves the numbers drawn *inside* an
    ASCII block alone — they are part of the picture. A citation there can therefore
    outlive the figure it named, which is exactly the case a renumber has to report.
    """
    known = {(chapter, number) for _path, chapter, number, _title in found}
    out: list[dict] = []
    seen: set[tuple[int, int]] = set()
    for path in chapters_in_order():
        for match in REFERENCE_RE.finditer(_fsutil.read_text(path)):
            key = _split_id(match.group(1))
            if key[0] < 0 or key in known or key in seen:
                continue
            seen.add(key)
            out.append(
                {
                    "kind": "DANGLING",
                    "chapter": key[0],
                    "number": key[1],
                    "detail": f"{os.path.basename(path)} 引用了不存在的图 {key[0]}-{key[1]}",
                }
            )
    return out


def check() -> dict:
    found = figures()
    bodies = sources()
    return {
        "figures": len(found),
        "order": order_problems(found),
        "sources": source_problems(found, bodies),
        "detached": detached_problems(found, figure_gap()),
        "lead_dup": lead_dup_problems(),
        "uncited": citation_problems(found),
        "dangling": dangling_problems(found),
    }


def render(report: dict) -> None:
    total = (
        len(report["order"])
        + len(report["sources"])
        + len(report["detached"])
        + len(report["lead_dup"])
    )
    print("=" * 72)
    print(
        f"手稿契约审计  图 {report['figures']} 条："
        f"图号顺序 {len(report['order'])} 章 · 图源错配 {len(report['sources'])} 处 · "
        f"图源过远 {len(report['detached'])} 处 · "
        f"未被引用 {len(report['uncited'])} 处 · 悬空引用 {len(report['dangling'])} 处"
    )
    print("=" * 72)
    for item in report["order"]:
        print(f"  [ORDER] 第 {item['chapter']} 章：{item['detail']}（{item['count']} 处错位）")
    for item in report["sources"]:
        print(f"  [SOURCE] {item['detail']}")
    for item in report["lead_dup"][:10]:
        print(f"  [LEAD_DUP] {item['detail']}")
    for item in report["detached"][:10]:
        print(f"  [SOURCE_FAR] {item['detail']}")
    for item in report["dangling"][:10]:
        print(f"  [DANGLING] {item['detail']}")
    for item in report["uncited"][:10]:
        print(f"  [UNCITED] 图 {item['chapter']}-{item['number']} {item['detail']}")
    if total == 0:
        print("✅ 图号顺序、图注与图源、引用都一致")


def main(argv: list[str] | None = None) -> int:
    _fsutil.pin_stdout_utf8()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--strict", action="store_true", help="exit 1 on any finding")
    args = parser.parse_args(argv)

    report = check()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        render(report)
    found = (
        len(report["order"])
        + len(report["sources"])
        + len(report["detached"])
        + len(report["dangling"])
    )
    return 1 if (args.strict and found) else 0


if __name__ == "__main__":
    sys.exit(_errors.run(main))
