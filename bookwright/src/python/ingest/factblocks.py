#!/usr/bin/env python3
"""Marked fact blocks: the parts of a chapter that are re-derived from source.

Package tables, type tables, source coordinates and dependency directions change
with the source tree, but they are not prose. Marking them lets
``chapters.py --refresh-facts`` swap the facts inside a chapter that already
carries written prose, without touching a single word outside the markers.

Format, one block per name:

  <!-- generated:packages -->
  | 包 | 文件数 | 行数 | 职责 |
  <!-- /generated -->

A file without markers has nothing to refresh; the caller reports the skip.
"""

from __future__ import annotations

import difflib
import os
import sys
import time as _time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import re
from typing import TypedDict

from lib import _config, _errors, _facts, _fsutil

GENERATED_OPEN = "<!-- generated:{} -->"
GENERATED_CLOSE = _facts.CONTENTS_END
GENERATED_OPEN_RE = re.compile(r"^<!--\s*generated:([\w.:-]+)\s*-->$")
GENERATED_CLOSE_RE = re.compile(r"^<!--\s*/generated\s*-->$")
BACKUP_SUBDIR = "generated-backup"


class Insertion(TypedDict):
    """One planned insertion: which block, where, and the anchor it matched."""

    name: str
    line: int
    anchor: str


class MarkerPlan(TypedDict):
    """What a chapter carries and what it would gain."""

    present: list[str]
    missing: list[str]
    unclosed: list[str]
    duplicated: list[str]
    plan: list[Insertion]


def blocks_from_skeleton(text: str) -> dict[str, list[str]]:
    """name -> body lines, read back from a rendered skeleton.

    The skeleton is the only authority on where a block belongs and what it holds,
    so the plan is derived from it rather than from labels written down here.
    """
    blocks: dict[str, list[str]] = {}
    current = None
    body: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        opened = GENERATED_OPEN_RE.match(stripped)
        if opened:
            current, body = opened.group(1), []
            continue
        if GENERATED_CLOSE_RE.match(stripped):
            if current is not None:
                blocks[current] = body
            current, body = None, []
            continue
        if current is not None:
            body.append(line)
    return blocks


def marker_names(text: str) -> dict[str, list[str]]:
    """What the text already carries: names, unclosed markers and duplicates."""
    names: list[str] = []
    unclosed: list[str] = []
    current = None
    for line in text.splitlines():
        stripped = line.strip()
        opened = GENERATED_OPEN_RE.match(stripped)
        if opened:
            if current is not None:
                unclosed.append(current)
            current = opened.group(1)
            names.append(current)
            continue
        if GENERATED_CLOSE_RE.match(stripped):
            current = None
    if current is not None:
        unclosed.append(current)
    counted: dict[str, int] = {}
    for name in names:
        counted[name] = counted.get(name, 0) + 1
    return {
        "present": sorted(counted),
        "unclosed": sorted(set(unclosed)),
        "duplicated": sorted(name for name, n in counted.items() if n > 1),
    }


HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")


def block_headings(skeleton: str) -> dict[str, str]:
    """The heading each block sits under in the skeleton.

    The generator already decides this placement; reading it back keeps the
    insertion rule language- and book-neutral — no label list to translate.
    """
    out: dict[str, str] = {}
    heading = ""
    current = None
    for line in skeleton.splitlines():
        if HEADING_RE.match(line):
            heading = line.strip()
            continue
        opened = GENERATED_OPEN_RE.match(line.strip())
        if opened:
            current = opened.group(1)
            out[current] = heading
    return out


def _section_number(heading: str) -> str:
    match = re.search(r"(\d+(?:\.\d+)*)", heading)
    return match.group(1) if match else ""


def _title(line: str) -> str:
    return re.sub(r"^#{1,6}\s+", "", line).strip()


def suggest_anchor(lines: list[str], heading: str) -> tuple[int, str]:
    """The 1-based line a block should be inserted before, and the reason.

    The rule reads only the skeleton and the chapter — no label list, so it works for
    any book or language. Title similarity decides; the section number is a tie-break
    only among titles that already look related, because numbers get reused for
    different sections (a `1.5` in the skeleton need not be the `1.5` in the prose).
    """
    if not heading:
        return 0, "（章末）"
    title = _title(heading)
    headings = [(i, line) for i, line in enumerate(lines, start=1) if HEADING_RE.match(line)]
    for index, line in headings:
        if _title(line) == title:
            return index, line.strip()
    number = _section_number(heading)

    def score(entry: tuple[int, str]) -> float:
        """How well a heading in the prose matches the skeleton's.

        Title similarity carries the decision; a shared section number adds a fixed
        bonus, so a renamed `1.2` still lands in the right place while a number
        reused for a different section cannot outrank a clearly better title.
        """
        _index, line = entry
        ratio = difflib.SequenceMatcher(None, title, _title(line)).ratio()
        if number and _section_number(line) == number:
            ratio += 0.25
        return ratio

    ranked = sorted(((score(entry), entry) for entry in headings), key=lambda item: -item[0])
    if not ranked or ranked[0][0] < 0.5:
        return 0, "（章末）"
    index, line = ranked[0][1]
    return index, line.strip()


def section_head(lines: list[str], want: str) -> tuple[int, str] | None:
    """Where a block opens the named section, and the heading it found there.

    A skeleton heading is written by the generator and a chapter's own headings are
    written by hand, so the automatic rules above can only guess when the two are
    named differently. `--at` lets the caller name the section instead: the block
    then opens it — right below the heading, above the section's own first line —
    because a table standing between two sections belongs to neither. Matching is
    by prefix, so `7.1` and `7.1 JDBC 层入口` both find `## 7.1 JDBC 层入口`.
    """
    needle = want.strip().lstrip("#").strip()
    if not needle:
        return None
    for index, line in enumerate(lines, start=1):
        if not HEADING_RE.match(line):
            continue
        title = _title(line)
        if title == needle or title.startswith(f"{needle} "):
            return index + 1, line.strip()
    return None


def plan_insertions(
    text: str,
    blocks: dict[str, list[str]],
    headings: dict[str, str] | None = None,
    head: tuple[int, str] | None = None,
) -> MarkerPlan:
    """What a chapter is missing, and where each missing block would go.

    `blocks` and `headings` come from the rendered skeleton (`blocks_from_skeleton`,
    `block_headings`); nothing is modified here — the caller prints the plan. A
    resolved `head` (`section_head`) overrules the per-block search for every block
    in this run: the caller named that section, and a plan that quietly ignored it
    would write the block somewhere the caller did not look.
    """
    state = marker_names(text)
    lines = text.splitlines()
    headings = headings or {}
    missing = [name for name in blocks if name not in state["present"]]
    plan: list[Insertion] = []
    for name in missing:
        lineno, why = head or suggest_anchor(lines, headings.get(name, ""))
        plan.append({"name": name, "line": lineno, "anchor": why})
    return {
        "present": state["present"],
        "missing": missing,
        "unclosed": state["unclosed"],
        "duplicated": state["duplicated"],
        "plan": plan,
    }


def insert_block(text: str, lineno: int, name: str, lines: list[str]) -> str:
    """Insert one marked block before 1-based `lineno` (0 or past the end = append).

    The block keeps exactly one blank line against the prose on either side, and the
    file keeps a single trailing newline: an insertion changes the block and nothing else.
    """
    body = text.split("\n")
    block = mark_block(name, lines)
    if block and not block[-1].strip():
        block = block[:-1]  # the separator below is added once, not twice
    if lineno > 0:
        index = max(0, min(len(body), lineno - 1))
    else:
        # past the end: the phantom last entry is the file's own newline, not a line
        index = len(body) - 1 if body and not body[-1] else len(body)
    head, tail = body[:index], body[index:]
    if head and head[-1].strip():
        block = ["", *block]
    if tail and tail[0].strip():
        block = [*block, ""]
    merged = "\n".join([*head, *block, *tail])
    return merged if merged.endswith("\n") else merged + "\n"


def mark_block(name: str, lines: list[str]) -> list[str]:
    """One marked block: open marker, body, close marker, blank separator.

    The body starts on its own line. A table written directly under the marker is
    glued to it, and the manuscript gate asks every table to start after a blank line.
    """
    body = ["", *lines] if lines and lines[0].strip() else list(lines)
    return [GENERATED_OPEN.format(name), *body, GENERATED_CLOSE, ""]


def generated_blocks(text: str) -> dict[str, list[str]]:
    """Block name -> body lines, for every marked block in ``text``."""
    blocks: dict[str, list[str]] = {}
    name = None
    body: list[str] = []
    for line in (text or "").split("\n"):
        stripped = line.strip()
        opening = GENERATED_OPEN_RE.match(stripped)
        if opening and name is None:
            name, body = opening.group(1), []
            continue
        if GENERATED_CLOSE_RE.match(stripped) and name is not None:
            blocks[name] = body
            name = None
            continue
        if name is not None:
            body.append(line)
    return blocks


def line_delta(old: str, new: str) -> tuple[int, int]:
    """(removed, added) line counts between two texts, for the cost preview."""
    matcher = difflib.SequenceMatcher(
        None, (old or "").split("\n"), (new or "").split("\n"), autojunk=False
    )
    removed = added = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        removed += i2 - i1
        added += j2 - j1
    return removed, added


def refresh_blocks(existing: str, fresh: str) -> tuple[str, int, int] | None:
    """Swap fresh facts into the existing chapter, leaving the rest untouched.

    Returns ``(new_text, removed_lines, added_lines)``, or None when the file on
    disk carries no marked block: there is nothing to refresh in place, and the
    caller reports the skip instead of guessing where the facts belong.
    """
    current = generated_blocks(existing)
    if not current:
        return None
    wanted = generated_blocks(fresh)
    out: list[str] = []
    name = None
    for line in existing.split("\n"):
        opening = GENERATED_OPEN_RE.match(line.strip())
        if opening and name is None:
            name = opening.group(1)
            out.append(line)
            if name in wanted:
                out.extend(wanted[name])
            continue
        if GENERATED_CLOSE_RE.match(line.strip()) and name is not None:
            out.append(line)
            name = None
            continue
        if name is not None and name in wanted:
            continue
        out.append(line)
    removed = added = 0
    for name, body in current.items():
        if name in wanted:
            gone, grown = line_delta("\n".join(body), "\n".join(wanted[name]))
            removed += gone
            added += grown
    return "\n".join(out), removed, added


def backup_existing(path: str, stamp: str) -> str | None:
    """Copy a chapter aside before --force overwrites it; None when it is new."""
    if not os.path.isfile(path):
        return None
    folder = os.path.join(_config.tmp_dir(), BACKUP_SUBDIR, stamp)
    try:
        os.makedirs(folder, exist_ok=True)
        target = os.path.join(folder, os.path.basename(path))
        _fsutil.write_text(target, _fsutil.read_text(path))
    except OSError as exc:
        print(f"  [warn] 备份失败（{exc}）；继续覆盖", file=sys.stderr)
        return None
    return target


def insert_planned(text: str, plan: MarkerPlan, blocks: dict[str, list[str]]) -> str:
    """Insert every planned block; bottom-up, so earlier line numbers stay valid."""
    updated = text
    for item in sorted(plan["plan"], key=lambda entry: -int(entry["line"])):
        updated = insert_block(
            updated, int(item["line"]), str(item["name"]), blocks[str(item["name"])]
        )
    return updated


def selected_names(selector: str | None) -> list[str]:
    """The block names a `--block` selector names; empty means "every missing block"."""
    return [name.strip() for name in (selector or "").split(",") if name.strip()]


def restrict_plan(plan: MarkerPlan, blocks: dict[str, list[str]], wanted: list[str]) -> list[str]:
    """Keep only the named blocks, and report the names the skeleton does not offer.

    The missing list stays whole: the caller still reports every block the chapter
    lacks, so a partial insertion cannot look like a complete one.
    """
    unknown = [block for block in wanted if block not in blocks]
    if wanted:
        plan["plan"] = [item for item in plan["plan"] if item["name"] in wanted]
    return unknown


def scope_plan(
    plan: MarkerPlan, blocks: dict[str, list[str]], declared: list[str] | None
) -> list[str]:
    """Narrow the plan to the blocks the chapter declares; return the names it lacks.

    ``None`` means the chapter declared nothing, so the skeleton's whole set stands —
    the behaviour every chapter had before it could pick. A declared list is the whole
    allowance, and an empty one allows nothing: that chapter inserts no generated
    block. A declared name the skeleton does not offer is returned rather than dropped,
    because a typo in the table must not read as "this chapter does not need it".
    """
    if declared is None:
        return []
    allowed = set(declared)
    plan["plan"] = [item for item in plan["plan"] if item["name"] in allowed]
    return [name for name in declared if name not in blocks]


def report_plan(
    name: str,
    plan: MarkerPlan,
    blocks: dict[str, list[str]],
    unknown: list[str],
    declared: list[str] | None = None,
) -> None:
    """One chapter's marker report: which blocks it may carry, what it is missing, where.

    `declared` is the chapter's whitelist. ``None`` (nothing declared) counts every
    block the skeleton offers; a list narrows the count and the missing list to what
    the chapter is supposed to carry, so an appendix that asks for no block does not
    read as an incomplete one.
    """
    allowed = None if declared is None else set(declared)
    expected = [block for block in blocks if allowed is None or block in allowed]
    carried = [block for block in expected if block in plan["present"]]
    missing = [block for block in expected if block not in plan["present"]]
    print(
        f"{name}: 标记 {len(carried)}/{len(expected)}"
        + (f"｜缺 {', '.join(missing)}" if missing else "｜齐备")
    )
    if declared is None:
        print(f"  · 白名单未声明，按全量（{len(blocks)} 块）")
    else:
        print("  · 白名单：" + (", ".join(declared) if declared else "（空，本章不插生成块）"))
    for warning in ("unclosed", "duplicated"):
        if plan[warning]:
            print(f"  ! {warning}: {', '.join(plan[warning])}")
    if unknown:
        print(f"  ! 未知块：{', '.join(unknown)}")
    for item in plan["plan"]:
        print(f"  + {item['name']} → 第 {item['line'] or '末尾'} 行（{item['anchor']}）")


def _insert_one(
    chapter: dict, args, *, spec, skeleton_for, path_of, declared_blocks, stamp: str
) -> int:
    """Plan and (with `--apply`) write one chapter's missing markers; 1 when written."""
    name = chapter["file"]
    if (args.only and name != args.only) or name not in spec:
        return 0
    skeleton = skeleton_for(chapter)
    blocks = blocks_from_skeleton(skeleton)
    headings = block_headings(skeleton)
    path = path_of(name)
    text = _fsutil.read_text(path) if os.path.isfile(path) else ""
    asked = getattr(args, "at", None)
    head = None
    if asked:
        head = section_head(text.splitlines(), asked)
        if head is None:
            raise _errors.ToolError(
                f"{name}: --at 找不到标题「{asked}」；先用 --check-markers 看规划", 2
            )
    plan = plan_insertions(text, blocks, headings, head)
    declared = declared_blocks.get(name)
    unknown = restrict_plan(plan, blocks, selected_names(getattr(args, "block", None)))
    unoffered = scope_plan(plan, blocks, declared)
    if unoffered:
        raise _errors.ToolError(
            f"{name}: [chapters.generated_blocks] 声明了骨架没有的块：{', '.join(unoffered)}", 2
        )
    report_plan(name, plan, blocks, unknown, declared)
    if not args.insert_markers or not plan["plan"] or not args.apply:
        return 0
    # the preview promises a backup, and a chapter is the reader's text: copy it aside
    backup_existing(path, stamp)
    _fsutil.ensure_dir(os.path.dirname(path))
    _fsutil.write_text(path, insert_planned(text, plan, blocks))
    return 1


def marker_mode(
    chapters: list[dict],
    args,
    *,
    spec,
    skeleton_for,
    path_of,
    declared_blocks: dict[str, list[str]],
) -> int:
    """Report (and with `--apply` perform) marker insertion for every chapter.

    Kept here rather than in the chapter generator: the markers, their anchors and
    the insertion are one subject, and the generator only supplies the skeleton.

    `declared_blocks` is the book's `[chapters.generated_blocks]` table. A chapter
    listed there carries only the blocks it names, and an empty list means none: the
    chapter's own declaration outranks the skeleton, so `--block` can narrow it but
    never widen it. A chapter missing from the table declares nothing and keeps the
    skeleton's whole set, the behaviour every chapter had before the table existed.
    """
    written = 0
    stamp = _time.strftime("%Y%m%d-%H%M%S")
    for chapter in chapters:
        written += _insert_one(
            chapter, args, spec=spec, skeleton_for=skeleton_for, path_of=path_of,
            declared_blocks=declared_blocks, stamp=stamp,
        )
    if args.insert_markers and not args.apply:
        print("（只读预览；加 --apply 写入，写入前先备份）")
    if written:
        print(f"markers inserted: {written} chapter(s)")
    return 0
