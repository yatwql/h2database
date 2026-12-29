#!/usr/bin/env python3
"""Print, check and repair source excerpts.

A book about a source tree explains code by quoting it. Quoting by hand is where the two
failure modes live: the pasted lines drift from the tree, and the cited span stops
containing what is shown. This command makes both mechanical:

    excerpt.py --file <树内路径> --lines 42-60
        print a ready-to-paste block: the citation head, the source lines, the fence

    excerpt.py --check <manuscript.md>
        report the excerpts that no longer match the span they cite

    excerpt.py --repair <manuscript.md>
        retarget a drifted excerpt to the span that actually holds its lines, and mark the
        gaps with `// ...`; the code itself is never rewritten

The verification rules are the ones `audit/content_depth.py` enforces, so a repaired block
cannot disagree with the gate that judges it.

Exit codes: 0 ok, and every drifted excerpt was retargeted (`--repair`); 1 `--check`
found a problem, or `--repair` met an excerpt it could not retarget and left its citation
as it was; 2 bad usage.
"""

from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _excerpt, _fsutil, _mdutil

HEAD_RE = _mdutil.excerpt_head_re(tuple(_config.source_suffixes()))
FENCE_RE = _mdutil.FENCE_OPEN_RE
ELISION = "// ..."

# How far from the cited start a retarget looks before it searches the whole file. Drift is
# a tree that gained or lost lines around the excerpt, so the lines are still near the span
# that cites them; a copy found further off is another copy of the same statement, and
# citing that one is what moves a span hundreds of lines away from the prose.
NEAR_WINDOW = 40


def locate(name: str) -> str:
    """The source file for a citation; a miss exits with the tree that was searched.

    The search itself lives in `lib/_excerpt.py`, because a generated chapter starts from the
    same resolution; only the failure mode differs, and it is the caller's.
    """
    root = _config.source_tree("src_main")
    try:
        return _excerpt.locate(name, root)
    except FileNotFoundError:
        raise SystemExit(f"error: {name} not found under {root}") from None


def code_of(line: str) -> str:
    """The code part of an excerpt or source line, without a trailing comment."""
    return _mdutil.excerpt_code(line).strip()


def is_elision(line: str) -> bool:
    return _mdutil.excerpt_is_elision(line)


def block(name: str, start: int, end: int | None = None) -> str:
    """A ready-to-paste excerpt block for one span.

    The block itself is built by `lib/_excerpt.py`, because a generated chapter writes the
    same shape; this wrapper only turns "no such file or span" into the exit code a person
    running the command expects.
    """
    path = locate(name)  # reports the miss itself, with the tree it searched
    total = len(_fsutil.read_lines(path))
    last = end or start
    if last < start or last > total:
        raise SystemExit(f"error: {name} has {total} lines; cannot quote {start}-{last}")
    return _excerpt.build(path, start, last)


def bodies(lines: list[str], index: int) -> tuple[list[str], int]:
    """(body, last index) of the fence that follows a citation head."""
    body: list[str] = []
    cursor = index + 1
    while cursor < len(lines):
        if FENCE_RE.match(lines[cursor]):
            if body:
                break
            cursor += 1
            continue
        body.append(lines[cursor].rstrip())
        cursor += 1
    while body and not body[-1].strip():
        body.pop()
    return body, cursor


def _span_head(line: str) -> re.Match | None:
    """The span citation this line heads, or None when it heads something else.

    A method head (`// <path><suffix>:method`) names no line span: `content_depth`
    resolves
    the extent against the tree, so this module has nothing to check or to retarget.
    """
    head = HEAD_RE.match(line)
    return None if head is None or head.group("method") else head


def _same_line(shown: str, source: str) -> bool:
    """Whether the line shown is the source line (see `_mdutil.excerpt_line_matches`)."""
    return _mdutil.excerpt_line_matches(shown, source)


def drift_of(name: str, start: int, end: int | None, body: list[str]) -> str:
    """Empty when the excerpt matches its span, else the reason it does not."""
    source = [line.strip() for line in _fsutil.read_lines(locate(name))]
    shown = [code_of(row) for row in body if code_of(row)]
    elided = any(is_elision(row) for row in body)
    if end is None:
        if shown and (start - 1 >= len(source) or shown[0] != code_of(source[start - 1])):
            return "head line does not match the cited start"
        return ""
    span = source[start - 1 : end]
    if not span or len(span) != end - start + 1:
        return "the cited span is outside the file"
    if not elided:
        # blanks inside the block are part of the span, so compare the body as it stands
        whole = [row.strip() for row in body]
        if len(whole) != len(span) or any(
            not _same_line(a, b) for a, b in zip(whole, span, strict=False)
        ):
            return "the body is not the cited span"
        return ""
    cursor = 0
    for code in shown:
        while cursor < len(span) and code_of(span[cursor]) != code:
            cursor += 1
        if cursor == len(span):
            return "a shown line is not inside the cited span"
        cursor += 1
    return ""


def check(path: str) -> list[str]:
    """Reasons the excerpts in one manuscript file no longer match their spans."""
    lines = _fsutil.read_lines(path)
    problems: list[str] = []
    for index, line in enumerate(lines):
        head = _span_head(line)
        if not head:
            continue
        name, start = head.group("path"), int(head.group("start"))
        end = int(head.group("end")) if head.group("end") else None
        body, _last = bodies(lines, index)
        reason = drift_of(name, start, end, body)
        if reason:
            problems.append(
                f"{os.path.basename(path)}:{index + 1} {name}:{start}"
                f"{'-' + str(end) if end else ''} — {reason}"
            )
    return problems


def _match_forward(codes: list[str], source: list[str], anchor: int) -> list[int]:
    """Positions of the shown lines from `anchor` on; empty when one of them is missing."""
    positions: list[int] = []
    cursor = anchor
    for code in codes:
        while cursor < len(source) and source[cursor] != code:
            cursor += 1
        if cursor == len(source):
            return []
        positions.append(cursor)
        cursor += 1
    return positions


def _retarget(
    codes: list[str], source: list[str], start: int, end: int | None
) -> tuple[list[int], str]:
    """(positions, reason) for a drifted body: the copy nearest the cited start, else the file.

    Reading from the first line of the file finds the first copy of the first shown line, and
    a line that recurs — a closing brace, an import, a comment opener — then drags the
    citation far from the code the prose is about. So the copies within `NEAR_WINDOW` lines
    of the cited start are tried first, nearest first, and the rest of the file only when the
    window holds no usable copy.

    A body that cites a span also has to land on a span of the same length: the head promises
    `end - start + 1` lines, and a longer span cites lines the block does not show. A body
    with no declared span (`end` is None) has no length to keep.

    Source lines are compared by their code part, so a trailing comment on a source line does
    not hide a match for a body that strips annotations the same way.
    """
    if not codes:
        return [], "shown lines are not in the file"
    source = [code_of(row) for row in source]
    length = None if end is None else end - start + 1
    anchors = [index for index, line in enumerate(source) if line == codes[0]]
    if not anchors:
        return [], "shown lines are not in the file"
    origin = start - 1
    window = set(range(max(0, origin - NEAR_WINDOW), origin + NEAR_WINDOW + 1))
    near = sorted((index for index in anchors if index in window), key=lambda i: abs(i - origin))
    matched = False
    for anchor in near + [index for index in anchors if index not in window]:
        positions = _match_forward(codes, source, anchor)
        if not positions:
            continue
        matched = True
        if length is None or positions[-1] - positions[0] + 1 == length:
            return positions, ""
    if not matched:
        return [], "shown lines are not in the file"
    return [], "the span cannot move without changing its length"


def repair(path: str) -> tuple[int, int]:
    """Retarget drifted excerpts to the span that holds their lines, marking gaps.

    Returns ``(retargeted, unretargeted)``. The prose and the annotations stay; only the
    citation and the elisions change. A line that cannot be found anywhere in the source is
    left alone and counted — that is a content problem, not a citation problem. So is a
    body whose lines exist but not inside a span of the cited length: rewriting the head
    there would widen the promise the block makes, and a reader cannot tell which of the
    new lines the excerpt shows. A run that leaves one of those behind cannot report itself
    as done, so the count reaches the caller and the exit code.
    """
    lines = [line.rstrip("\r\n") for line in _fsutil.read_lines(path)]
    changed = 0
    stuck = 0
    for index, line in enumerate(lines):
        head = _span_head(line)
        if not head:
            continue
        name, start = head.group("path"), int(head.group("start"))
        end = int(head.group("end")) if head.group("end") else None
        body, last = bodies(lines, index)
        if not drift_of(name, start, end, body):
            continue
        source = [row.strip() for row in _fsutil.read_lines(locate(name))]
        codes = [code_of(row) for row in body if code_of(row)]
        positions, reason = _retarget(codes, source, start, end)
        if reason:
            print(f"  cannot retarget {name}: {reason}")
            stuck += 1
            continue
        rebuilt: list[str] = []
        previous = None
        seen = 0
        for row in body:
            code = code_of(row)
            if code:
                position = positions[seen]
                seen += 1
                if previous is not None and position != previous + 1:
                    rebuilt.append(ELISION)
                previous = position
            rebuilt.append(row)
        indent = head.group("indent")
        new_head = f"{indent}// {name}:{positions[0] + 1}-{positions[-1] + 1}"
        lines[index:last] = [new_head, *rebuilt]
        changed += 1
    if changed:
        _fsutil.write_text(path, "\n".join(lines) + "\n")
    return changed, stuck


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--file", help="source file, relative to the analysed tree")
    parser.add_argument("--lines", help="line or span, e.g. 382 or 382-401")
    parser.add_argument("--check", metavar="MANUSCRIPT", help="verify a manuscript file")
    parser.add_argument(
        "--repair",
        metavar="MANUSCRIPT",
        help="retarget drifted excerpts (exit 1 when one cannot be moved)",
    )
    args = parser.parse_args(argv)

    if args.repair:
        changed, stuck = repair(args.repair)
        print(f"repaired {changed} excerpt(s)")
        if stuck:
            print(f"could not retarget {stuck} excerpt(s); their citations are unchanged")
            return 1
        return 0
    if args.check:
        problems = check(args.check)
        for problem in problems:
            print(f"  {problem}")
        return 1 if problems else 0
    if not args.file or not args.lines:
        parser.error("give --file and --lines, or --check/--repair")
    start_text, _, end_text = args.lines.partition("-")
    print(block(args.file, int(start_text), int(end_text) if end_text else None))
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
