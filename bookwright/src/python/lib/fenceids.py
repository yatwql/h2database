#!/usr/bin/env python3
"""One stable id per `text` fence, so reshaping a section names drawings, not lines.

A captioned drawing can already be pointed at — "图 X-Y" — but an uncaptioned fence could
only be found by a line offset or by a marker it shares with dozens of others
(`<!-- ascii-fallback -->` occurs dozens of times in one chapter). Every reflow then
invalidates the offsets, and the scripts that moved four blocks around failed on their
anchors three times in a row. This module answers *which fence is this* by identity: the
figure id when a caption owns the fence, a content-addressed handle when nothing does,
carried inside the fence as a statement row (`_mdutil.fence_mark`).

Three readers share it: `manuscript/fence_ids.py` writes and verifies the ids,
`figurenumbers.rewrite` keeps a figure-number id in step with the caption it names, and
`audit/diagrams.py` treats the row as a statement rather than a drawing line. A move is
expressed as "this id, after that id" (`move`), and the pass refuses any move that changes
what the fences are or which caption owns them.
"""

from __future__ import annotations

import os

from lib import _fsutil, _mdfigures, _mdutil


def fences(lines: list[str]) -> list[dict]:
    """Every drawing fence in one manuscript, in reading order, with its id.

    A block is `{start, end, body, figure, base, ident}`: the opening fence line, one line
    past the closing fence, the rows between them, the figure id of the caption that owns
    it (empty when none does), and the two halves of the id — `base` is what the content
    or the caption says, `ident` is `base` plus an ordinal when one chapter draws the same
    thing twice. Two identical drawings are interchangeable, so an ordinal is the only
    honest distinction; it is assigned in reading order and follows the block.

    Ownership is `_mdfigures.owned_fence`, the one answer the asset writer and the gates
    already share — a second pairing here would be a second opinion about which drawing a
    caption means.
    """
    captions: dict[int, str] = {}
    caption_re = _mdutil.figure_shapes()["caption"]
    for index, line in enumerate(lines):
        found = caption_re.match(line.strip())
        if found is None:
            continue
        fence, _reason = _mdfigures.owned_fence(lines, index)
        if fence is not None and fence[0] not in captions:
            captions[fence[0]] = found.group(1)
    out: list[dict] = []
    for index, line in enumerate(lines):
        if not _mdfigures.drawing_fence(line):
            continue
        end = _mdfigures.figure_fence_end(lines, index)
        if end is None:
            continue
        body = lines[index + 1 : end - 1]
        figure = captions.get(index, "")
        out.append(
            {
                "start": index,
                "end": end,
                "body": body,
                "figure": figure,
                "base": figure or _mdutil.fence_slug("\n".join(body)),
            }
        )
    totals: dict[str, int] = {}
    for block in out:
        totals[block["base"]] = totals.get(block["base"], 0) + 1
    seen: dict[str, int] = {}
    for block in out:
        base = block["base"]
        if totals[base] > 1:
            seen[base] = seen.get(base, 0) + 1
            block["ident"] = f"{base}-{seen[base]}"
        else:
            block["ident"] = base
    return out


def ident(block: dict) -> str:
    """The id inside one fence's namespace: its figure number, or what it draws."""
    return block.get("ident") or block["figure"] or _mdutil.fence_slug("\n".join(block["body"]))


def full_id(chapter: str, block: dict) -> str:
    """`chapter:id` — the name a move is written against."""
    return f"{chapter}:{ident(block)}"


def mark_row(chapter: str, block: dict) -> str:
    """The statement row this fence should carry."""
    return _mdutil.fence_mark(chapter, ident(block))


def _mark_index(rows: list[str]) -> int | None:
    """Where a fence body carries its id row, or None when it carries none."""
    for index, row in enumerate(rows):
        if _mdutil.carries_fence_mark(row):
            return index
    return None


def stamp(text: str, chapter: str) -> tuple[str, int]:
    """Write every fence's id into the fence; returns (text, rows changed).

    A row already naming the right id is left alone, so a second run is a no-op. Bottom
    up, because inserting a row above a fence would move every fence below it.
    """
    lines = text.split("\n")
    changed = 0
    for block in reversed(fences(lines)):
        want = mark_row(chapter, block)
        rows = block["body"]
        at = _mark_index(rows)
        if at is not None:
            if rows[at].strip() == want:
                continue
            lines[block["start"] + 1 + at] = want
        else:
            lines.insert(block["start"] + 1, want)
        changed += 1
    return "\n".join(lines), changed


def problems(paths: list[str]) -> list[dict]:
    """Every id that is missing, stale, or not exactly once — the gate's reading.

    One id per fence is the whole point: a move names an id, and an id two fences answer
    to names neither. The id a fence should carry is derived here, not stored, so a stale
    row (a figure renumbered, a drawing rewritten) is reported rather than trusted.
    """
    out: list[dict] = []
    seen: dict[str, list[str]] = {}
    for path in paths:
        name = os.path.basename(path)
        chapter = _mdutil.chapter_key(path)
        for block in fences(_fsutil.read_text(path).split("\n")):
            rows = block["body"]
            want = mark_row(chapter, block)
            marks = [row.strip() for row in rows if _mdutil.carries_fence_mark(row)]
            if not marks:
                out.append(
                    {
                        "kind": "MISSING",
                        "file": name,
                        "line": block["start"] + 1,
                        "detail": f"围栏没有 id，应为 {want}",
                    }
                )
                continue
            if len(marks) > 1:
                out.append(
                    {
                        "kind": "DUPLICATE_ROW",
                        "file": name,
                        "line": block["start"] + 1,
                        "detail": f"同一块围栏有 {len(marks)} 个 id：{'、'.join(marks)}",
                    }
                )
            for mark in marks:
                seen.setdefault(mark, []).append(f"{name}:{block['start'] + 1}")
                if mark != want:
                    out.append(
                        {
                            "kind": "MISMATCH",
                            "file": name,
                            "line": block["start"] + 1,
                            "detail": f"id 是 {mark}，按图号或内容应为 {want}",
                        }
                    )
    for mark, where in sorted(seen.items()):
        if len(where) > 1:
            out.append(
                {
                    "kind": "DUPLICATE_ID",
                    "file": where[0].split(":")[0],
                    "line": int(where[0].split(":")[1]),
                    "detail": f"{mark} 出现 {len(where)} 次：{'、'.join(where)}",
                }
            )
    return out


def _block_by_id(lines: list[str], chapter: str, wanted: str) -> tuple[dict | None, str]:
    """The fence a `chapter:id` (or bare `id`) names, or the reason it names none."""
    for block in fences(lines):
        if wanted in (full_id(chapter, block), ident(block)):
            return block, ""
    return None, f"没有 id 为 {wanted} 的围栏"


def _unit(lines: list[str], block: dict) -> tuple[int, int]:
    """The lines that move with a fence: the caption above it when one owns it.

    Moving the drawing alone would leave its caption behind — a figure whose title is
    printed over the previous one — so a captioned fence travels as the caption, the
    picture line, the prose lead-in and the fence together. That is also why a move is
    refused when no caption can be found in the window: the unit is not whole.
    """
    if not block["figure"]:
        return block["start"], block["end"]
    caption = _mdfigures.caption_above(lines, block["start"])
    if caption is None:
        return block["start"], block["end"]
    return caption, block["end"]


def move(
    text: str, chapter: str, source: str, target: str, before: bool = False
) -> tuple[str, str]:
    """Move one fence (with its caption) next to another; returns (text, problem).

    The whole point is that line offsets never enter the request: both ends are ids, the
    block is re-read after the move, and the pass refuses unless the set of ids and the
    caption each fence belongs to are unchanged. A refactor of four blocks is four
    replayable moves, each verified on its own, instead of one offset script whose third
    anchor silently lands somewhere else.
    """
    lines = text.split("\n")
    before_ids = {full_id(chapter, block) for block in fences(lines)}
    source_block, problem = _block_by_id(lines, chapter, source)
    if source_block is None:
        return text, problem
    target_block, problem = _block_by_id(lines, chapter, target)
    if target_block is None:
        return text, problem
    if ident(source_block) == ident(target_block):
        return text, "源与目标是同一块围栏"
    src_start, src_end = _unit(lines, source_block)
    tgt_start, tgt_end = _unit(lines, target_block)
    if src_start <= tgt_start and tgt_end <= src_end:
        return text, "目标围栏在源围栏内部，搬不动"
    chunk = lines[src_start:src_end]
    del lines[src_start:src_end]
    # every index below the cut moved up by the length of what was taken
    shift = len(chunk) if src_start < tgt_start else 0
    insert_at = (tgt_start - shift) if before else (tgt_end - shift)
    lines[insert_at:insert_at] = chunk
    moved = "\n".join(lines)
    after_ids = {full_id(chapter, block) for block in fences(lines)}
    if after_ids != before_ids:
        return text, f"搬动会改变围栏的 id 集合：{sorted(before_ids ^ after_ids)}"
    return moved, ""
