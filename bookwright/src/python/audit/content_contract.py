#!/usr/bin/env python3
"""The manuscript's own contract: figure numbers, sources, citations, and one spelling.

A chapter's figures are numbered in reading order, a figure's source says what its
caption says, and every figure is cited somewhere. None of that was checked, and the
result was found by reading a rendered chapter: one caption kept the drawing of another
figure, and four chapters ran two interleaved number series (the plain ones and a
second series the edits left behind).

The series is the file's, not the caption's: a caption's chapter number has to be one
its own file carries (`book.toml [chapters]`), or `图 9-40` inside chapter ten's file
joins chapter nine's series and both checks read it as ordered.

A reference in prose has one accepted form, `如图 X-M 所示`. Every other spelling is a
finding, and the count is a ratchet over `baselines/figure-refs.json`: reviewing a
chapter lowers its number, prose that adds a variant raises it and fails the run.

A figure counts as cited when a prose sentence names it, not when the file does: its
caption and the picture line under it both read `图 N-M`, so counting the file made every
pictured figure look cited and only an ASCII-only one could ever be reported. The count
is a ratchet over `baselines/figure-citations.json` too — a chapter's number may fall,
never rise.

Advisory by default — the manuscript is the author's, and a mass renumber is a review
decision. Two kinds fail without it: the numbering (a chapter that does not read 1…N, a
caption numbered into another chapter's series) and the reference-form ratchet, because
a rise is new prose and not a backlog being worked through. `--strict` turns the rest
into a failure for whoever is doing that review.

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

from lib import (
    _baseline,
    _config,
    _errors,
    _fsutil,
    _mdfigures,
    _mdutil,
    figurenumbers,
    write_checks,
)

# What this gate reads, for `audit/judgement_map.py`: 图号、图注与引用按段落读，比例按章记.
READS = {
    "unit": 'paragraph',
    "marks": '图 X-Y',
    "baseline": 'figure-refs / figure-citations',
    "writer": '（无写入器）',
}

FENCE_RE = _mdutil.FENCE_LINE_RE
Figure = tuple[str, int, int, str]  # path, chapter, number, title


def reference_re() -> re.Pattern[str]:
    """The figure-reference shape of the book in force now (`_mdutil.figure_shapes`)."""
    return _mdutil.figure_shapes()["reference"]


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
    """Every caption of a chapter's 1…N series, outside a fence, in reading order.

    The two classes left out are `figurenumbers.caption_kind`'s other readings: an
    appendix figure (`图 A-N`) runs a letter series of its own, and a lettered variant
    (`图 N-Mb`) sits between two numbers of a run already complete. Neither joins a
    1…N sequence, so neither is numbered or cited here. `figures.py` reports the
    book's whole caption total with those two counted apart — that breakdown is what
    keeps this count and that total from reading as two answers to one question.
    """
    found: list[Figure] = []
    for path in chapters_in_order():
        in_fence = False
        for line in _fsutil.read_lines(path):
            if FENCE_RE.match(line):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            match = _mdutil.figure_shapes()["caption"].match(line.strip())
            if match:
                chapter, number = figurenumbers.split_id(match.group(1))
                if chapter < 0:  # appendix letter series, or a lettered variant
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
            match = _mdutil.figure_shapes()["caption"].match(line.strip())
            if not match:
                continue
            chapter, number = figurenumbers.split_id(match.group(1))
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


def chapter_mismatch_problems(found: list[Figure]) -> list[dict]:
    """A caption's chapter number has to be one its own file carries.

    `order_problems()` groups by the chapter a caption *reports*, so `图 9-40` written
    inside chapter ten's file joined chapter nine's series: that chapter then read
    1…40, in order, and both sides passed while the first figure of chapter ten was
    numbered into another chapter. Which chapters a file carries is the book's own
    table (`book.toml [chapters]`: `numbering`, or `coverage` for a file that continues
    a chapter another file opened), read through the same `chapters_by_file` the
    renumbering pass groups by — one answer to "whose series is this caption in".
    """
    allowed = figurenumbers.chapters_by_file(chapters_in_order())
    out: list[dict] = []
    for path, chapter, number, _title in found:
        chapters = allowed.get(path) or []
        if not chapters or chapter in chapters:
            continue
        out.append(
            {
                "kind": "CHAPTER",
                "path": path,
                "chapter": chapter,
                "number": number,
                "detail": (
                    f"{os.path.basename(path)} 里的图 {chapter}-{number} 不属于本文件"
                    f"（第 {'/'.join(str(item) for item in chapters)} 章）"
                ),
            }
        )
    return out


def source_problems(found: list[Figure], bodies: dict) -> list[dict]:
    """A figure's own source must not cite a different figure.

    The fence's first line is often a lead-in written by the section above it
    (「如图 X-Y 所示，」 immediately followed by that figure's art); a citation there
    belongs to the prose before the figure, so the source starts on the second line.
    """
    problems: list[dict] = []
    for path, chapter, number, _title in found:
        body = bodies.get((path, chapter, number), "")
        lines = body.split("\n")
        if lines and reference_re().search(lines[0]):
            lines = lines[1:]
        body = "\n".join(lines)
        for match in reference_re().finditer(body):
            other = figurenumbers.split_id(match.group(1))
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
    Which drawing that is comes from `_mdfigures.owned_fence`, the one answer to "which
    fence does this caption own" that the state machine and the asset writer read too.

    Two captions are not asked, because the block under them is the figure rather than a
    drawing that could sit too far: a table figure (`table-figure`), and a caption over a
    listing (`code-fence`), which owns a quotation the book prints in either form.
    """
    problems: list[dict] = []
    for path, chapter, number, title in found:
        lines = _fsutil.read_lines(path)
        caption_at = None
        for index, line in enumerate(lines):
            match = _mdutil.figure_shapes()["caption"].match(line.strip())
            if match and figurenumbers.split_id(match.group(1)) == (chapter, number):
                caption_at = index
                break
        if caption_at is None:
            continue
        _fence, reason = _mdfigures.owned_fence(lines, caption_at)
        if reason in ("table-figure", "code-fence"):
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
    """Lines from the caption to its drawing, below or above; None if there is none.

    The drawing is the fence the caption's block owns (`_run_fence`) or the picture line
    it carries — a picture with no ASCII fallback owns no fence and is still the figure,
    which `switch_problems` reports separately. Whichever is nearer is the answer: the
    picture row is the first thing a reader meets, and counting only the fence behind it
    measured blank lines as distance.

    Which picture line is the caption's own is a question the file answers: one whose alt
    names a *different* figure belongs to its neighbour.
    """
    gaps = [_picture_gap(lines, caption_at)]
    fence = _run_fence(lines, caption_at)
    if fence is not None:
        gaps.append(abs(fence[0] - caption_at))
    near = [gap for gap in gaps if gap is not None]
    return min(near) if near else None


def _run_fence(lines: list[str], caption_at: int) -> tuple[int, int, list[str]] | None:
    """The drawing the caption's block owns: its own, or the one a run of captions shares.

    A normal number and a descriptive one over a single drawing is a shape a book may
    have (`图 X-Y`/`图 X-Z`), and the drawing is the last caption's — the predicate's
    answer, not a second pairing rule. A run is what the file shows: captions stacked
    with nothing between them but blank lines and picture lines, so a block that ends at
    a caption continues into it.
    """
    fence, _reason = _mdfigures.owned_fence(lines, caption_at)
    last = caption_at
    while fence is None:
        end = _mdfigures.caption_block_end(lines, last)
        if end >= len(lines) or not _mdutil.figure_shapes()["caption"].match(lines[end].strip()):
            return None
        last = end
        fence, _reason = _mdfigures.owned_fence(lines, last)
    return fence


def _picture_gap(lines: list[str], caption_at: int) -> int | None:
    """Lines from the caption to the picture line it carries, or None if it carries none."""
    end = _mdfigures.caption_block_end(lines, caption_at)
    for offset in range(caption_at + 1, end):
        stripped = lines[offset].strip()
        if not stripped.startswith("![") or _names_another_figure(stripped, lines[caption_at]):
            continue
        return offset - caption_at
    return None


def _names_another_figure(image_line: str, caption_line: str) -> bool:
    """Whether a picture line's alt names a figure other than `caption_line` does."""
    here = _mdutil.figure_shapes()["caption"].match(caption_line.strip())
    there = _mdutil.figure_shapes()["reference"].search(image_line)
    if not here or not there:
        return False
    return here.group(1) != there.group(1)


LEAD_DUP_RE = re.compile(r"如图\s*([0-9A-Z]+-\d+)\s*所示[，,]\s*如图\s*([0-9A-Z]+-\d+)\s*所示")


def lead_dup_problems() -> list[dict]:
    """A sentence that introduces two figures twice — 「如图 X-Y 所示，如图 X-Z 所示，…」.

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


# ── 图引用只剩一种写法 ──────────────────────────────────────────────────────
# A reference in prose is one form — `如图 X-M 所示` — because a reader should not have to
# tell 「图 X-Y 是…」 from 「如图 X-Y 所示」 to know a sentence points at a drawing. This book
# carried hundreds of the other spellings, so the count is a ratchet over
# `baselines/figure-refs.json` (the shape `figure-ranges.json` uses for `figure_facts`):
# a count may fall, never rise. An enumeration is a finding too — a list joined by `、`
# whose last element carries `所示` names several figures in one reference, and the
# accepted form names one; `如图 X-Y 与 X-Z 所示` is the same problem one 与 later, so the
# rewrite splits the sentence rather than joining the numbers.
REFERENCE_BASELINE = "figure-refs"
# The accepted form itself — `如` in front of the reference, `所示` behind it — is
# `lib.write_checks.accepted_citation`, because a sentence *written* from a figure's own
# statement row (`manuscript/figures.py --derive`) has to satisfy the same two ends before it
# is proposed, not only after it lands.


def prose_paragraphs(path: str) -> list[tuple[int, str]]:
    """One file's prose as paragraphs, wrapped lines joined, with the first line's number.

    The reading is `_mdutil.prose_paragraphs` — the one every reader of a reference form
    shares, including the rewrite that puts references back into it, so a reference the
    wrap split is one phrase to both of them.
    """
    return _mdutil.prose_paragraphs(_fsutil.read_lines(path))


def reference_form_problems() -> list[dict]:
    """Every prose reference not written `如图 X-M 所示`, one finding each.

    The reference itself is `reference_re()` — the same pattern the citation and dangling
    checks read — so this rule cannot disagree with them about what a reference is; what
    it adds is the two ends of it: `如` in front, `所示` behind. `图 X-Y 是…`, `见图 X-Y`,
    `图 X-Y 中`, `（图 X-Y）` and `图 X-Y、图 X-Z 所示` all fail the same test.
    """
    problems: list[dict] = []
    for path in chapters_in_order():
        for first, text in prose_paragraphs(path):
            for match in reference_re().finditer(text):
                if write_checks.accepted_citation(text, match):
                    continue
                line = first + text.count("\n", 0, match.start())
                problems.append(
                    {
                        "kind": "REFERENCE_FORM",
                        "path": path,
                        "line": line,
                        "detail": (
                            f"{os.path.basename(path)}:{line} 「{_clause(text, match.start())}」"
                        ),
                    }
                )
    return problems


def _clause(text: str, at: int) -> str:
    """The sentence around one reference, as one line and no longer than a report row."""
    start = max(text.rfind(mark, 0, at) + 1 for mark in ("。", "\n"))
    end = text.find("。", at)
    sentence = text[start : end + 1 if end >= 0 else len(text)]
    return " ".join(sentence.split())[:60]


def _per_file(rows: list[dict]) -> dict[str, int]:
    """Findings per manuscript file, keyed by the name a baseline records."""
    counts: dict[str, int] = {}
    for row in rows:
        name = os.path.basename(row["path"])
        counts[name] = counts.get(name, 0) + 1
    return counts


def reference_counts(rows: list[dict]) -> dict[str, int]:
    """Variant references per manuscript file: the key the baseline records."""
    return _per_file(rows)


def citation_counts(rows: list[dict]) -> dict[str, int]:
    """Uncited figures per manuscript file: the key the citation baseline records."""
    return _per_file(rows)


def accepted_references() -> dict[str, int]:
    """The variant references this book has accepted, per manuscript file."""
    files = _baseline.load_raw(REFERENCE_BASELINE).get("files") or {}
    return {str(name): int(count) for name, count in files.items()}


def reference_rises(counts: dict[str, int], accepted: dict[str, int]) -> list[str]:
    """Files whose variant references exceed what was accepted: a rise fails, a fall passes."""
    return [
        f"{name} {count} 处 > 已接受 {accepted.get(name, 0)} 处"
        for name, count in sorted(counts.items())
        if count > accepted.get(name, 0)
    ]


# ── 每张图都要有一句正文引导 ─────────────────────────────────────────────
# A figure nobody mentions in prose is a drawing the reader arrives at without being told
# what to look for. The count is a ratchet over `baselines/figure-citations.json`, the
# same shape the reference form uses: a chapter's number may fall, never rise.
CITATION_BASELINE = "figure-citations"


def accepted_citations() -> dict[str, int]:
    """The uncited figures this book has accepted, per manuscript file."""
    files = _baseline.load_raw(CITATION_BASELINE).get("files") or {}
    return {str(name): int(count) for name, count in files.items()}


def citation_rises(counts: dict[str, int], accepted: dict[str, int]) -> list[str]:
    """Files whose uncited figures exceed what was accepted: a rise fails, a fall passes."""
    return [
        f"{name} {count} 张 > 已接受 {accepted.get(name, 0)} 张"
        for name, count in sorted(counts.items())
        if count > accepted.get(name, 0)
    ]


def citation_problems(found: list[Figure]) -> list[dict]:
    """Every figure whose prose never names it, one finding each.

    The prose view, not the file: a caption and the picture line under it each read
    `图 N-M`, so counting the raw text made every pictured figure look cited — 572 of 573
    were exempt by construction, and only an ASCII-only figure could be reported at all.
    What this asks is the reader's question: is there a sentence that introduces it. The
    reference is `reference_re()`, the same pattern the form and dangling checks read, so
    the three cannot disagree about what naming a figure is.
    """
    prose = "\n".join(
        text for path in chapters_in_order() for _first, text in prose_paragraphs(path)
    )
    named = {figurenumbers.split_id(match.group(1)) for match in reference_re().finditer(prose)}
    uncited: list[dict] = []
    for path, chapter, number, title in found:
        if (chapter, number) in named:
            continue
        uncited.append(
            {
                "kind": "UNCITED",
                "path": path,
                "chapter": chapter,
                "number": number,
                "detail": title[:40],
            }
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
        for match in reference_re().finditer(_fsutil.read_text(path)):
            key = figurenumbers.split_id(match.group(1))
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
    references = reference_form_problems()
    counts = reference_counts(references)
    accepted = accepted_references()
    uncited = citation_problems(found)
    citation_rows = citation_counts(uncited)
    accepted_citations_rows = accepted_citations()
    return {
        "figures": len(found),
        "order": order_problems(found),
        "chapter": chapter_mismatch_problems(found),
        "sources": source_problems(found, bodies),
        "detached": detached_problems(found, figure_gap()),
        "lead_dup": lead_dup_problems(),
        "uncited": uncited,
        "citation_counts": citation_rows,
        "accepted_citations": accepted_citations_rows,
        "citation_rises": citation_rises(citation_rows, accepted_citations_rows),
        "dangling": dangling_problems(found),
        "references": references,
        "reference_counts": counts,
        "accepted_references": accepted,
        "reference_rises": reference_rises(counts, accepted),
    }


def render(report: dict) -> None:
    """Print the reading: the finding kinds, the reference-form count and any rise."""
    total = (
        len(report["order"])
        + len(report["chapter"])
        + len(report["sources"])
        + len(report["detached"])
        + len(report["lead_dup"])
    )
    accepted = report["accepted_references"]
    print("=" * 72)
    print(
        f"手稿契约审计  图 {report['figures']} 条"
        f"（只数章内 1…N 序列：附录的字母序列与带字母后缀的变体不在内，"
        f"全书图注数与这两类的分解见 figures.py）："
        f"图号顺序 {len(report['order'])} 章 · 图注章号 {len(report['chapter'])} 处 · "
        f"图源错配 {len(report['sources'])} 处 · "
        f"图源过远 {len(report['detached'])} 处 · "
        f"未被引用 {len(report['uncited'])} 处 · 悬空引用 {len(report['dangling'])} 处"
    )
    print(
        f"图引用形式  变体 {len(report['references'])} 处"
        f"（已接受 {sum(accepted.values())} 处，分章见 baselines/{REFERENCE_BASELINE}.json）"
    )
    print(
        f"正文引导    无引导句的图 {len(report['uncited'])} 张"
        f"（已接受 {sum(report['accepted_citations'].values())} 张，"
        f"分章见 baselines/{CITATION_BASELINE}.json）"
    )
    print("=" * 72)
    for item in report["order"]:
        print(f"  [ORDER] 第 {item['chapter']} 章：{item['detail']}（{item['count']} 处错位）")
    for item in report["chapter"]:
        print(f"  [CHAPTER] {item['detail']}")
    for item in report["sources"]:
        print(f"  [SOURCE] {item['detail']}")
    for item in report["references"][:10]:
        print(f"  [REFERENCE_FORM] {item['detail']}")
    for name in report["reference_rises"]:
        print(f"  图引用变体超出已接受：{name}")
    for name in report["citation_rises"]:
        print(f"  无引导句的图超出已接受：{name}")
    for item in report["lead_dup"][:10]:
        print(f"  [LEAD_DUP] {item['detail']}")
    for item in report["detached"][:10]:
        print(f"  [SOURCE_FAR] {item['detail']}")
    for item in report["dangling"][:10]:
        print(f"  [DANGLING] {item['detail']}")
    for item in report["uncited"][:10]:
        print(f"  [UNCITED] 图 {item['chapter']}-{item['number']} {item['detail']}")
    if total == 0:
        print("✅ 图号顺序、图注章号、图注与图源、引用都一致")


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
    # A rise is new prose that broke the one form, or a figure nobody introduced, so it
    # fails the run on its own. So does the numbering: a chapter that does not read 1…N,
    # or a caption numbered into a chapter its file does not carry, is broken now.
    # `scripts/check-book.sh` and this book's CI job run this gate with no flag, so a
    # finding that waits for `--strict` reads green there — which is how a mis-numbered
    # chapter sat behind a green line. No flag at any entry point also keeps the
    # strictness in one place: the shell wrapper, the workflow and `check_runner`'s
    # manuscript tier all go through the step table above in `make.py`.
    if report["reference_rises"] or report["citation_rises"]:
        return 1
    numbering = len(report["order"]) + len(report["chapter"])
    advisory = len(report["sources"]) + len(report["detached"]) + len(report["dangling"])
    return 1 if (numbering or (args.strict and advisory)) else 0


if __name__ == "__main__":
    sys.exit(_errors.run(main))
