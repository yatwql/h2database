#!/usr/bin/env python3
"""Write, verify and move by the stable id every `text` fence carries.

A fence's line offset is not its identity: moving four blocks around makes every offset
below the move wrong, which is why the scripts that reshaped one chapter failed on their
anchors three times in a row. `lib/fenceids.py` derives an id instead — a captioned
drawing by its figure number, an uncaptioned one by what it draws — and this command
writes those ids, checks that each names exactly one fence, and moves a block by id.

Moves touch nothing but position: the block's rows are the same rows, the id set and the
caption each fence answers to are checked before it is written, and a move that changes
either is refused. That is what makes a four-block refactor four replayable moves.

Usage:
  python manuscript/fence_ids.py --check            # every id is present, current, once
  python manuscript/fence_ids.py --write            # write the ids the fences should carry
  python manuscript/fence_ids.py --write --chapter ch7-sql-execution.md
  python manuscript/fence_ids.py --move <ID> --after <ID> --chapter ch7-sql-execution.md
  python manuscript/fence_ids.py --move <ID> --before <ID> --chapter ch7-sql-execution.md

An ID is `chapter:id` (`ch7:7-36`, `ch4-2:Widget-a1b2c3d4`) or the bare id when
`--chapter` names the file.

Exit codes: 0 clean / written / moved, 1 findings or refused move, 2 bad usage.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, fenceids


def manuscript_files(chapter: str | None) -> list[str]:
    """The chapters this run reads: one named file, or every manuscript."""
    if chapter:
        return [_config.manuscript(chapter)]
    return [path for path in _config.all_manuscript_files() if path.endswith(".md")]


def check(chapter: str | None = None) -> tuple[int, dict]:
    """Verify every fence carries one id, and that the id is the one it should carry."""
    paths = manuscript_files(chapter)
    found = fenceids.problems(paths)
    return (1 if found else 0), {"files": len(paths), "problems": found}


def write(chapter: str | None = None) -> tuple[int, dict]:
    """Write the id each fence should carry; returns what changed."""
    paths = manuscript_files(chapter)
    written = 0
    changed = 0
    for path in paths:
        text = _fsutil.read_text(path)
        stamped, count = fenceids.stamp(text, _mdutil_chapter(path))
        if count:
            _fsutil.write_text(path, stamped)
            written += 1
            changed += count
    return 0, {"files": len(paths), "written": written, "rows": changed}


def _mdutil_chapter(path: str) -> str:
    """The namespace one manuscript file's ids live in."""
    from lib import _mdutil  # noqa: PLC0415 - one name, resolved where it is used

    return _mdutil.chapter_key(path)


def move(chapter: str | None, source: str, target: str, before: bool) -> tuple[int, dict]:
    """Move one fence next to another by id, refusing anything the check would report."""
    if not chapter:
        print("error: --move 需要 --chapter：搬动只在一个手稿文件内进行", file=sys.stderr)
        return 2, {}
    path = _config.manuscript(chapter)
    namespace = _mdutil_chapter(path)
    text = _fsutil.read_text(path)
    moved, problem = fenceids.move(text, namespace, source, target, before=before)
    if problem:
        print(f"error: 未搬动：{problem}", file=sys.stderr)
        return 1, {"moved": False, "problem": problem}
    if moved == text:
        return 0, {"moved": False, "problem": "位置没变"}
    _fsutil.write_text(path, moved)
    found = fenceids.problems([path])
    return (1 if found else 0), {"moved": True, "problems": found}


def main(argv: list[str] | None = None) -> int:
    _fsutil.pin_stdout_utf8()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--check", action="store_true", help="verify ids; default action")
    parser.add_argument("--write", action="store_true", help="write the ids fences should carry")
    parser.add_argument("--move", metavar="ID", help="the fence to move, by id")
    parser.add_argument("--after", metavar="ID", help="put it after this fence")
    parser.add_argument("--before", metavar="ID", help="put it before this fence")
    parser.add_argument("--chapter", help="one manuscript file (required for --move)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    actions = [name for name in ("check", "write", "move") if getattr(args, name)]
    if len(actions) > 1:
        print(f"error: 一次只做一件事，收到 {', '.join(actions)}", file=sys.stderr)
        return 2
    if args.after and args.before:
        print("error: --after 与 --before 只可选一个", file=sys.stderr)
        return 2
    if args.move and not (args.after or args.before):
        print("error: --move 需要 --after 或 --before", file=sys.stderr)
        return 2
    if (args.after or args.before) and not args.move:
        print("error: --after/--before 只与 --move 一起用", file=sys.stderr)
        return 2

    if args.move:
        code, report = move(args.chapter, args.move, args.after or args.before, bool(args.before))
    elif args.write:
        code, report = write(args.chapter)
    else:
        code, report = check(args.chapter)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return code
    if args.write:
        print(
            f"围栏 id：写回 {report['written']}/{report['files']} 个文件，"
            f"改 {report['rows']} 块围栏"
        )
        return code
    if args.move:
        print("已搬动，id 集合与图注归属不变" if report.get("moved") else "未搬动")
        for item in report.get("problems") or []:
            print(f"  {item['kind']} {item['file']}:{item['line']} {item['detail']}")
        return code
    problems = report["problems"]
    print(
        f"围栏 id：{report['files']} 个文件，{len(problems)} 处问题"
        if problems
        else f"围栏 id：{report['files']} 个文件，每块围栏的 id 恰好出现一次"
    )
    for item in problems:
        print(f"  {item['kind']} {item['file']}:{item['line']} {item['detail']}")
    return code


if __name__ == "__main__":
    sys.exit(_errors.run(main))
