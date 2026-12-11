#!/usr/bin/env python3
"""How far below 1:1 the printer had to set a chapter to fit it on the page.

Chromium does not split a table that is wider than the print column: it scales the whole
part down, and every page of that chapter then prints its body smaller than its
neighbours'. `render/pdf_split.py` measures each part's scale off the produced PDF and
records it in `books/<book>/state/pdf-part-scale.json`, which the artifact block prints. A reading is
not a bound — a chapter could lose another tenth of its type and every gate stayed green.

This gate is the bound. A part at or above `base.json [toolchain] pdf_part_scale_min`
passes. A part below it fails unless this book has accepted that depth for its manuscript
file in `baselines/pdf-part-scale.json`: one row per manuscript file, `{"scales": [...],
"worst": 0.667}`, where `worst` is the deepest shrink accepted for it.

The ratchet only tightens. A part that reads above the row it is judged against is not a
failure — the backlog fell — but the row is now looser than the book, so the reading says
so and `--update-baseline` records the shallower depth. `--update-baseline` refuses a
depth deeper than the one already accepted: rewriting the file to the wider number would
be the mute button a baseline is not.

A part is named after the first H1 it holds (`pdf_split._part_name`), so it is matched to
its manuscript file by that heading. A part that names no chapter — the front matter,
which carries the cover and the printed TOC — is reported with its scale and not judged:
there is no chapter body whose type shrank.

A part below the floor is read block by block as well: the manuscript file is walked for
the blocks the renderer sizes as one unit — a table, a listing, a drawing — and every
block still wider than the column at the readable floor is named with its first line and
how many columns wide it stays there. That is the name of the thing to change, which a
scale alone never gives. A part whose blocks all fit at the floor reads 「块级适配已到顶」:
the block gave what it can, and the remaining shrink is the browser's own table layout.

Usage:
  python pdf_part_scale.py
  python pdf_part_scale.py --json
  python pdf_part_scale.py --update-baseline
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import TypeGuard

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _fsutil, _mdutil, _stages
from lib import layout as _layout
from lib._lazy import config as _config

BASELINE = "pdf-part-scale"
"""The book's accepted depths, in `baselines/pdf-part-scale.json`."""

KEYED_BY = "manuscript-path"
"""What a row's key is: a chapter file, so both editions of one chapter share a row."""

FLOOR_KEY = "pdf_part_scale_min"
"""`base.json [toolchain]`: the scale every part has to print at."""

SCALE_EPSILON = 0.0001
"""The recorded scales are rounded to four decimals, so "equal" is decided within that."""

WIDEST_CLASS = "表格"
"""The element class that widens a part past the column, and the one to look at.

The renderer's probe measures tables only (`render/pdf_split.py` `PART_WIDTH_JS`): a
listing sits in a horizontal scroller by design and never widens the sheet, while a table
has no scroller and lets its minimum content width walk past the column — and Chromium
answers that by shrinking the chapter. A failure line names it because "this chapter is
too small" does not tell a reader what to change.
"""

LISTING_KIND = "清单"
FIGURE_KIND = "框图"
"""What else a block is called in the reading.

A table gets its columns rebalanced, a listing can be wrapped, and a drawing cannot be
wrapped at all — the three answers differ (docs/plan/print-density/design.md), so the
reading says which one the block is.
"""

CEILING = "块级适配已到顶"
"""What a part with no block left over the column reads.

Said instead of silence: a shrunk part with nothing to name is still a part a reader has
to know about, and the absence of a block is the finding — the fit did all it could.
"""

LABEL_CHARS = 32
"""How much of a block's first line identifies it; the same cut the renderer names one by."""

NOTE = (
    "Accepted PDF part scales: the shallowest depth a chapter may be printed at, per "
    "manuscript file. The ratchet only tightens — --update-baseline records a shallower "
    "depth and refuses a deeper one, and a file whose parts no longer shrink drops out."
)


def compact(title: str) -> str:
    """A heading as it is compared: whitespace is not part of a chapter's identity."""
    return re.sub(r"\s+", "", title or "")


def chapters() -> tuple[dict[str, str], dict[str, list[str]]]:
    """Chapter title -> manuscript file, and the titles more than one file claims.

    A part is named after the first H1 it holds, so the manuscript's own heading is the
    key that ties a reading to a file. Read from the chapter files rather than from a
    table: a renamed chapter then reports its part as unplaced instead of matching the
    old name. A heading two files both declare belongs to neither — picking one of them
    would attribute a shrink to a chapter the reading may not describe — and it is
    returned rather than dropped, because a reading nobody can place is a question for a
    reader, not a row to forget.
    """
    found: dict[str, list[str]] = {}
    for name in _config.chapter_names():
        path = _config.manuscript(name)
        if not os.path.isfile(path):
            continue
        for level, title, _slug in _mdutil.iter_headings(_fsutil.read_text(path).split("\n")):
            if level == 1:
                found.setdefault(compact(title), []).append(name)
    titles = {key: names[0] for key, names in found.items() if len(names) == 1}
    ambiguous = {key: sorted(names) for key, names in found.items() if len(names) > 1}
    return titles, ambiguous


def _packaged_floor() -> float:
    """The floor the packaged `base.json` ships: the key's one default.

    Read from the file that declares it rather than repeated as a literal here, so a
    book that names no floor and the toolchain cannot drift apart.
    """
    try:
        with open(_config.default_path("base.json"), encoding="utf-8") as handle:
            payload = json.load(handle)
        return float((payload.get("toolchain") or {})[FLOOR_KEY])
    except (OSError, ValueError, KeyError, TypeError):
        return 1.0  # a floor of 1.0 fails every shrunk part: an unreadable default is loud


def floor() -> float:
    """The scale a part must print at, from `base.json [toolchain]`."""
    toolchain = _config.POLICY.get("toolchain") or {}
    raw = toolchain.get(FLOOR_KEY)
    if raw in (None, ""):
        return _packaged_floor()
    try:
        return float(raw)
    except (TypeError, ValueError):
        return _packaged_floor()


def readings(
    measured: dict[str, dict] | None = None,
) -> tuple[list[dict], list[dict], list[str]]:
    """The parts a delivered edition measured below 1:1, and what could not be judged.

    Both editions are read: the print sheet has its own margins, so the same chapter can
    be shrunk in one and not the other, and an accepted depth belongs to the manuscript
    file rather than to one artifact. Only rows read off the page transform count — a
    prediction is what the browser said it would do, and a gate that judged it would fail
    parts that print at 1:1.

    An entry describes a PDF or it does not: `_stages._describes` compares the size and
    mtime the renderer stamped with the file now in `dist/`, and an entry that does not
    match is a reading of another build. Its rows are not judged (they would pass or fail
    the wrong file) and the edition is returned with the reason, so the report can say
    what went unjudged instead of looking green. The ambiguous headings are returned so a
    part nobody can place is explained rather than silently dropped.
    """
    titles, ambiguous = chapters()
    entries = _stages.part_scale_entries() if measured is None else measured
    rows: list[dict] = []
    undescribed: list[dict] = []
    for edition, entry in sorted(entries.items()):
        path = os.path.join(_config.DIST_DIR, edition)
        if not _stages._describes(entry, path):
            undescribed.append({"edition": edition, "path": path})
            continue
        for part in entry.get("parts") or []:
            if not isinstance(part, dict):
                continue
            scale = part.get("scale")
            if part.get("measured_from") != _stages.MEASURED_FROM:
                continue
            if isinstance(scale, bool) or not isinstance(scale, (int, float)):
                continue
            name = str(part.get("name") or "")
            rows.append(
                {
                    "edition": edition,
                    "part": name,
                    "file": titles.get(compact(name)),
                    "scale": round(float(scale), 4),
                    "pages": part.get("pages") if _is_float(part.get("pages")) else 0,
                }
            )
    return (
        rows,
        undescribed,
        [f"{key}（{'、'.join(names)}）" for key, names in sorted(ambiguous.items())],
    )


def page_coverage(rows: list[dict]) -> list[dict]:
    """How many of each PDF's pages the readings account for.

    A row counts the pages that read at its part's scale, so the readings of one edition
    add up to part of the file: the rest print at 1:1, had no readable transform, or
    print nothing at all. The sum is compared with the artifact's own page count, which
    is the only number that says how much of the file the judgement covered — and a sum
    larger than the file has pages means the entry describes some other build.

    The state file holds the parts that shrank, so this layer cannot say which of the
    unattributed pages printed at 1:1 and which had no reading: the renderer is the one
    that knows, and it names those parts in its own line (`render/pdf_split.py`,
    "缩放读数"). What the number is for is the size of the whole file against it.
    """
    out: list[dict] = []
    for edition in sorted({row["edition"] for row in rows}):
        reported = sum(int(row["pages"] or 0) for row in rows if row["edition"] == edition)
        total = _stages._pdf_pages(os.path.join(_config.DIST_DIR, edition))
        out.append(
            {
                "edition": edition,
                "reported": reported,
                "total": total,
                "unattributed": max(0, total - reported),
            }
        )
    return out


def accepted_scales() -> dict[str, dict]:
    """The depths this book has accepted, per manuscript file: the ratchet's floor.

    `worst` is what a part is judged against; `scales` are the readings the row was taken
    from, which is what a reviewer reads to decide whether a fall is real.
    """
    rows = _baseline.load_raw(BASELINE).get("files") or {}
    if not isinstance(rows, dict):
        return {}
    out: dict[str, dict] = {}
    for name, row in rows.items():
        if not isinstance(row, dict):
            continue
        raw = row.get("worst")
        if not _is_float(raw):
            continue
        worst = raw
        scales = [float(value) for value in row.get("scales") or [] if _is_float(value)]
        out[str(name)] = {"scales": scales, "worst": worst}
    return out


def _is_float(value: object) -> TypeGuard[float]:
    """Whether `value` is a number a scale can be read from (a bool is not)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def scale_falls(rows: list[dict], accepted: dict[str, dict], at_least: float) -> list[str]:
    """The parts below the floor that this book has not accepted: one line each.

    A recorded file passes at or above its own `worst` even when that is below the floor:
    the backlog is accepted, and the gate's job is to stop it growing. A part that reads
    deeper than its file's `worst` fails whatever else the file records: the recorded
    number is a floor, not a key to the file.
    """
    falls: list[str] = []
    for row in rows:
        if row["file"] is None or row["scale"] >= at_least - SCALE_EPSILON:
            continue
        worst = (accepted.get(row["file"]) or {}).get("worst")
        if worst is not None and row["scale"] >= worst - SCALE_EPSILON:
            continue
        falls.append(
            f"{row['part']} {row['scale']:.4f} 低于下限 {at_least:.2f}"
            f"（{row['file']}，{row['edition']}）——找这一章里最宽的{WIDEST_CLASS}"
        )
    return falls


def _print_layout() -> _layout.Layout:
    """The sheet this book is printed on, read now: a process that switches books reads the
    one in force, like every other configuration read in this module."""
    return _layout.Layout.from_mapping(_config.THRESHOLDS)[0]


def chapter_blocks(text: str) -> list[tuple[str, list[str]]]:
    """One chapter's blocks that print at one size: `(kind, lines)`.

    A fenced block is one block — a listing or a drawing — because the fit sizes it by its
    widest line (`render/to_html.py`, `_print_fit_text`), and a table is one block because
    its rows are laid out together and the widest row is what walks past the column. A
    paragraph is not: it wraps, whatever its length.
    """
    lines = text.split("\n")
    mask = _mdutil.fence_mask(lines)
    blocks: list[tuple[str, list[str]]] = []
    index = 0
    while index < len(lines):
        opens_here = mask[index] and (index == 0 or not mask[index - 1])
        if opens_here:
            body: list[str] = []
            index += 1
            while index < len(lines) and mask[index]:
                body.append(lines[index])
                index += 1
            kind = FIGURE_KIND if _mdutil.draws_figure(body) else LISTING_KIND
            blocks.append((kind, body))
            continue
        if not mask[index] and _mdutil.table_start(lines, index):
            rows = [lines[index]]
            index += 2
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append(lines[index])
                index += 1
            blocks.append((WIDEST_CLASS, rows))
            continue
        index += 1
    return blocks


def _block_size(sheet: _layout.Layout, kind: str) -> float:
    """The type size a block prints at when it fits: body for a table, code size for a fence."""
    if kind == WIDEST_CLASS:
        return float(sheet.body_size_px())
    return sheet.print_code_px(int(_config.THRESHOLDS.get("ascii_max_cols", 100)))


def wide_blocks(name: str) -> list[dict]:
    """The blocks of one manuscript file still wider than the column at the readable floor.

    `Layout.print_text_fit_overflows` is the judge — the same rule the renderer decides a
    block's print size by — and the ratio says how far past the column the block still is
    at that floor: the block has to be redrawn or rewrapped about that much narrower, or
    the browser scales the whole chapter instead. A block that fits is not named; neither
    is anything the fit cannot move (prose wraps on its own).
    """
    path = _config.manuscript(name)
    if not os.path.isfile(path):
        return []
    sheet = _print_layout()
    column = float(sheet.print_column())
    floor = float(sheet.print_code_min_px)
    found: list[dict] = []
    for kind, lines in chapter_blocks(_fsutil.read_text(path)):
        printed = [line.strip() for line in lines if line.strip()]
        if not printed:
            continue
        widest = max(printed, key=sheet.print_text_em)
        if not sheet.print_text_fit_overflows(widest, _block_size(sheet, kind)):
            continue
        first = next((line for line in printed if not _mdutil.carries_fence_mark(line)), printed[0])
        found.append(
            {
                "kind": kind,
                "line": first[:LABEL_CHARS],
                "ratio": round(sheet.print_text_em(widest) * floor / column, 2),
            }
        )
    return sorted(found, key=lambda block: block["ratio"], reverse=True)


def part_blocks(rows: list[dict], at_least: float) -> list[dict]:
    """Every part below the floor, with the blocks its chapter still cannot fit.

    A part whose blocks all fit at the floor is returned with `CEILING` and no block: the
    block-level fit has done what it can, so the depth comes from the browser laying the
    chapter out its own way, and saying so is the reading. The chapters are read once per
    file, because both editions shrink the same manuscript.
    """
    cache: dict[str, list[dict]] = {}
    out: list[dict] = []
    for row in rows:
        if row["file"] is None or row["scale"] >= at_least - SCALE_EPSILON:
            continue
        if row["file"] not in cache:
            cache[row["file"]] = wide_blocks(row["file"])
        blocks = cache[row["file"]]
        out.append(
            {
                "edition": row["edition"],
                "part": row["part"],
                "scale": row["scale"],
                "file": row["file"],
                "overflows": blocks,
                "note": "" if blocks else CEILING,
            }
        )
    return out


def tightenings(rows: list[dict], accepted: dict[str, dict]) -> list[str]:
    """Recorded files whose parts now print above what was accepted: the rows can tighten.

    Printed rather than failed on: the backlog fell, which is the direction this file
    exists to reward. Left unsaid, the recorded depth would stay looser than the book and
    the next regression to it would pass.
    """
    out: list[str] = []
    for name, row in sorted(accepted.items()):
        measured = [item["scale"] for item in rows if item["file"] == name]
        if not measured:
            continue
        now = min(measured)
        if now > row["worst"] + SCALE_EPSILON:
            out.append(
                f"{name} 现在 {now:.4f} > 已接受 {row['worst']:.4f}（--update-baseline 收紧）"
            )
    return out


def stale_rows(rows: list[dict], accepted: dict[str, dict]) -> list[str]:
    """Recorded files no part of which was measured: the row has nothing left to accept.

    A chapter that fits the column prints at 1:1 and is therefore absent from the state
    file, so a row left behind would keep accepting a depth the book no longer has.
    """
    seen = {row["file"] for row in rows}
    return [
        f"{name}（--update-baseline 删掉这条）" for name in sorted(accepted) if name not in seen
    ]


def baseline_rows(rows: list[dict]) -> dict[str, dict]:
    """The rows to record: one per manuscript file, and the depths measured for it."""
    grouped: dict[str, list[float]] = {}
    for row in rows:
        if row["file"] is None:
            continue
        grouped.setdefault(row["file"], []).append(row["scale"])
    return {
        name: {"scales": sorted(set(scales)), "worst": min(scales)}
        for name, scales in sorted(grouped.items())
    }


def update_baseline(rows: list[dict], accepted: dict[str, dict]) -> tuple[str, list[str]]:
    """Record the measured depths; returns (path written, refusals).

    A depth deeper than the accepted one is refused, and the whole write is: the gate
    would fail that part anyway, and a baseline that quietly followed it would accept the
    regression the run just found. A reviewed decision to accept a deeper print is an
    edit to the file, where it shows in the diff.

    A run that measured nothing is refused: that reading says "this run has no
    reading", not "this book has no backlog". A run that measured parts and found none
    of them shrinking is a different answer, and it is written: an empty ratchet is the
    honest record of a backlog that is gone, and refusing it would leave the rows that
    are no longer shrinking in the file forever.
    """
    payload = baseline_rows(rows)
    if not rows:
        return "", ["本次没有量到任何 part（读数不描述当前 PDF）：不写入空棘轮"]
    refusals = [
        f"{name} {row['worst']:.4f} < 已接受 {accepted[name]['worst']:.4f}：缺陷变重，不写入"
        for name, row in payload.items()
        if name in accepted and row["worst"] < accepted[name]["worst"] - SCALE_EPSILON
    ]
    if refusals:
        return "", refusals
    path = _baseline.save_at(
        _baseline.path_for(BASELINE),
        {"files": payload},
        note=NOTE,
        gate="pdf_part_scale",
        kind="counts",
        keyed_by=KEYED_BY,
    )
    return path, []


def report_lines(report: dict, written: str = "") -> list[str]:
    """The reading a person gets: what was measured, what fell, what can tighten."""
    if not report["editions"]:
        return _unjudged_lines(report)
    out = [
        f"PDF 分片缩放：{len(report['parts'])} 个 part（{len(report['editions'])} 个版本）"
        f" · 下限 {report['floor']:.2f}"
        f" · 已接受 {len(report['accepted'])} 个文件"
    ]
    for line in report["falls"]:
        out.append(f"  低于下限未被接受：{line}")
    for row in report["blocks"]:
        if row["note"]:
            out.append(
                f"  低于下限的块级成因：{row['part']} {row['scale']:.4f} · {row['note']}"
                f"（{row['edition']}）"
            )
            continue
        for block in row["overflows"]:
            out.append(
                f"  低于下限的块级成因：{row['part']} {row['scale']:.4f} · {block['kind']}"
                f"「{block['line']}」{block['ratio']:.2f}×栏宽（{row['edition']}）"
            )
    for line in report["tighten"]:
        out.append(f"  可收紧：{line}")
    for row in report["undescribed"]:
        out.append(f"  未判：{row['edition']} 的读数不描述 dist/ 里当前的 PDF（size/mtime 不符）")
    for line in report["stale"]:
        out.append(f"  存量已不再缩：{line}")
    for row in report["unplaced"]:
        out.append(
            f"  未落到手稿文件：{row['part']} {row['scale']:.4f}（{row['edition']}）"
            "——不是章节正文，本门禁不判"
        )
    for line in report["ambiguous"]:
        out.append(f"  首行标题重名，无法归属：{line}")
    for row in report["pages"]:
        out.append(
            f"  阅读覆盖：{row['edition']} 记了 {row['reported']} 页 / 全 {row['total']} 页"
            f" · 未归属 {row['unattributed']} 页不进读数（按 1:1 印的分部本就不记，"
            "哪几个分部没读到由渲染日志的「缩放读数」行点名，本门禁不判）"
        )
    for line in report["refusals"]:
        out.append(f"  未写入基线：{line}")
    if written:
        out.append(f"  已写入基线：{_relative(written)}（{len(report['files'])} 个文件）")
    return out


def _unjudged_lines(report: dict) -> list[str]:
    """Why nothing was judged — said without claiming the book is healthy.

    A missing state file and an entry about another build both leave the gate with
    nothing to judge, and neither is evidence that the parts print at 1:1.
    """
    if not report["undescribed"]:
        return [
            "[skip] PDF 分片缩放：没有交付读数（state/pdf-part-scale.json 不存在）"
            "——本门禁没判，不等于每章都不缩"
        ]
    names = "、".join(row["edition"] for row in report["undescribed"])
    return [
        f"[skip] PDF 分片缩放：{len(report['undescribed'])} 条读数不描述 dist/ 里当前的 PDF"
        f"（size/mtime 不符：{names}）——本门禁没判，不等于每章都不缩"
    ]


def _relative(path: str) -> str:
    """A baseline path as the repository reads it: relative to the book root."""
    try:
        return os.path.relpath(path, _config.current().root)
    except (OSError, ValueError):  # a path outside the book is shown as it is
        return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="PDF 每个 chapter part 的缩放是否仍在已接受的深度内"
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="把当前读数记为已接受：只许收紧，比已接受的更深的读数拒绝写入",
    )
    args = parser.parse_args(argv)

    measured, undescribed, ambiguous = readings()
    at_least = floor()
    accepted = accepted_scales()
    files = baseline_rows(measured)
    report = {
        "floor": at_least,
        "editions": sorted({row["edition"] for row in measured}),
        "undescribed": undescribed,
        "ambiguous": ambiguous,
        "parts": measured,
        "blocks": part_blocks(measured, at_least),
        "unplaced": [row for row in measured if row["file"] is None],
        "pages": page_coverage(measured),
        "accepted": accepted,
        "files": files,
        "falls": scale_falls(measured, accepted, at_least),
        "tighten": tightenings(measured, accepted),
        "stale": stale_rows(measured, accepted),
        "refusals": [],
    }
    written = ""
    if args.update_baseline:
        written, report["refusals"] = update_baseline(measured, accepted)
        if written:
            # the run just recorded this backlog: judging it against the row it replaced
            # would fail every first recording, which is how a ratchet never gets closed
            accepted = {name: dict(row) for name, row in report["files"].items()}
            report["accepted"] = accepted
            report["falls"] = scale_falls(measured, accepted, at_least)
            report["tighten"] = tightenings(measured, accepted)
            report["stale"] = stale_rows(measured, accepted)
    failed = bool(report["falls"] or report["refusals"])
    if args.json:
        print(
            json.dumps(
                {**report, "baseline_path": written, "ok": not failed},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print("\n".join(report_lines(report, written)))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
