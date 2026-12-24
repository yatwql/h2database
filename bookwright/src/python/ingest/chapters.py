#!/usr/bin/env python3
"""Generate chapter drafts from the source inventory (stage 1 -> manuscript).

Every chapter keeps its H1 title (so index, glossary and cross-references stay
valid) and is rebuilt from facts: package sizes, class roles taken from
javadoc, public API surface, and verified source coordinates.

The state this module reads for a chapter's content is `state/outline.json` in the book's state. The one
exception is the one-line report `main()` prints about what moved in the source tree:
that reads the two inventories (`_source_change_line`), because the outline is projected
from them and does not carry the previous state. The outline is
the one projection of the inventory that a chapter renders from, so the rows behind the
capped blocks travel in it; `outline.py` says how it is built and why the inventory has a
single reader.

The chapter body itself -- every section, the exercise and glossary blocks, and the one
function that turns a chapter dict into text -- lives in `ingest/chapter_body.py`; this
module decides what to build, rewrites what is already there, and reports.

Usage:
  python chapters.py                 # regenerate every mapped chapter
  python chapters.py --only ch1-topic.md
  python chapters.py --dry-run       # print, do not write
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import back_glossary
import back_index
import chapter_body
from appendix import APPENDIX_SPEC, render_appendix
from chapter_body import _space
from chapter_body import _spec_table as _chapter_spec_table
from factblocks import backup_existing, line_delta, refresh_blocks
from ingest import factblocks
from lib import (
    _config,
    _errors,
    _facts,
    _fsutil,
    _log,
    _prereq,
    _runscope,
    _source_state,
    chapter_defects,
)

CHAPTER_SPEC: dict[str, list[tuple[int, str]]] = _chapter_spec_table()


def render_chapter(ch: dict, overview: dict | None = None, seen: set[str] | None = None) -> str:
    """Render one chapter against this book's table, so a caller can swap it."""
    text = chapter_body.render_chapter(ch, CHAPTER_SPEC, overview=overview, seen=seen)
    numbers = _config.chapter_numbering().get(ch.get("file", "")) or [0]
    return _prereq.signpost_text(text, int(numbers[0]))


def _outline_path() -> str:
    """Where this book keeps its outline, resolved when used."""
    return _config.state_path("outline.json")


LOG = _log.get_logger("ingest")


def _append_appendix(ch: dict, dry_run: bool) -> str:
    """Append the coordinate block to one appendix; returns its status."""
    num = APPENDIX_SPEC[ch["file"]][0]
    path = _config.manuscript(ch["file"])
    existing = _fsutil.read_text(path) if os.path.isfile(path) else ""
    if f"## {num}.1 " in existing:
        return "skip"
    block = render_appendix(ch)
    if dry_run:
        print(f"--- appendix {ch['file']} (+{len(block.splitlines())} lines)")
        return "written"
    _fsutil.write_text(path, existing.rstrip("\n") + "\n\n" + _space(block))
    print(f"  appended {ch['file']} (+{len(block.splitlines())} lines)")
    return "written"


def _refresh_chapter(ch: dict, text: str, dry_run: bool) -> str:
    """Swap only the marked blocks; returns 'refresh' | 'unchanged' | 'skip'."""
    path = _config.manuscript(ch["file"])
    existing = _fsutil.read_text(path) if os.path.isfile(path) else ""
    result = refresh_blocks(existing, text) if existing else None
    if result is None:
        reason = "文件不存在" if not existing else "无标记块"
        print(f"  skipped {ch['file']}（{reason}，先上 --force 生成带标记的骨架）")
        return "skip"
    new_text, removed, added = result
    if dry_run:
        print(f"--- {ch['file']}（事实块 -{removed}/+{added} 行）")
        return "refresh"
    if new_text == existing:
        print(f"  unchanged {ch['file']}（事实块已是最新）")
        return "unchanged"
    _fsutil.write_text(path, new_text)
    print(f"  refreshed {ch['file']}（事实块 -{removed}/+{added} 行）")
    return "refresh"


def _glossary_terms() -> list[str]:
    path = _config.glossary_path()
    if not os.path.isfile(path):
        return []
    text = _fsutil.read_text(path)
    return [term.strip() for term in re.findall(r"^- \*\*([^*]+)\*\*", text, re.MULTILINE)]


def generated_defects(ch: dict, text: str) -> dict[str, int]:
    """Non-zero defect counts for one rendered chapter, before any file is written."""
    return chapter_defects.validate_generated_chapter(
        _facts.strip_type_index(text),
        ch.get("packages") or {},
        glossary_terms=_glossary_terms(),
    )


def _emit_chapter(
    ch: dict,
    args,
    stamp: str,
    overview: dict | None = None,
    seen: set[str] | None = None,
) -> str:
    """Write, refresh or skip one chapter; returns its status.

    Without ``--force`` an existing chapter is never thrown away: when it carries
    the generated markers only those blocks are swapped (``refresh``), and when it
    carries none the file is left alone and the skip is reported. ``--force`` is
    the explicit "rewrite the whole chapter" path, and it backs the old file up.
    """
    text = _space(render_chapter(ch, overview=overview, seen=seen))
    defects = generated_defects(ch, text)
    if defects:
        detail = "、".join(f"{key} {count} 处" for key, count in defects.items())
        print(f"  ! {ch['file']} 生成前检查发现缺陷：{detail}")
    path = _config.manuscript(ch["file"])
    if args.refresh_facts:
        return _refresh_chapter(ch, text, args.dry_run)
    existing = _fsutil.read_text(path) if os.path.isfile(path) else ""
    if existing and not args.force:
        result = refresh_blocks(existing, text)
        if result is None:
            print(f"  skipped {ch['file']}（正文无标记块，事实无从插入；--force 可整篇重生成）")
            return "skip"
        new_text, removed, added = result
        if new_text == existing:
            print(f"  unchanged {ch['file']}（事实块与源码一致）")
            return "unchanged"
        if args.dry_run:
            print(f"--- {ch['file']}（事实块 -{removed}/+{added} 行）")
            return "refresh"
        _fsutil.write_text(path, new_text)
        print(f"  refreshed {ch['file']}（事实块 -{removed}/+{added} 行）")
        return "refresh"
    if args.dry_run:
        print(f"--- {ch['file']} ({len(text.splitlines())} lines)")
        return "written"
    old = _fsutil.read_text(path) if os.path.isfile(path) else ""
    if args.force and old:
        removed, added = line_delta(old, text)
        backup = backup_existing(path, stamp)
        where = f" → {os.path.relpath(backup, _config.TOOLCHAIN_ROOT)}" if backup else ""
        print(f"  覆盖 {ch['file']}（-{removed}/+{added} 行，备份{where}）")
    _fsutil.write_text(path, text)
    print(f"  wrote {ch['file']} ({len(text.splitlines())} lines)")
    return "written"


def _source_change_line() -> str:
    """Whether, and how, the source inventory moved since the previous ingest."""
    return _source_state.change_line(
        _config.state_path("source-inventory.json"),
        _config.state_path("source-inventory.prev.json"),
    )[0]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--only", help="single chapter file name")
    parser.add_argument("--dry-run", action="store_true", help="print instead of writing")
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite chapter files that already carry written prose "
        "(the previous file is backed up first)",
    )
    parser.add_argument(
        "--refresh-facts",
        action="store_true",
        help="replace only the marked generated blocks; "
        "files without markers are skipped and reported",
    )
    parser.add_argument(
        "--check-markers",
        action="store_true",
        help="report, per chapter, which generated blocks are missing "
        "and where they would go (writes nothing)",
    )
    parser.add_argument(
        "--insert-markers",
        action="store_true",
        help="insert the missing blocks at the planned anchors; "
        "without --apply it only prints the plan",
    )
    parser.add_argument(
        "--apply", action="store_true", help="with --insert-markers: write the files (backup first)"
    )
    parser.add_argument(
        "--block",
        help="with --check-markers/--insert-markers: only these generated "
        "blocks (comma-separated); the rest stay reported as missing",
    )
    parser.add_argument(
        "--at",
        help="with --insert-markers: put every inserted block under this "
        "heading instead of the planned anchor (matched by prefix)",
    )
    parser.add_argument(
        "--plan", action="store_true", help="只报告 --llm 会写哪些章、大约花多少调用，不写文件"
    )
    parser.add_argument(
        "--llm",
        action="store_true",
        help="let the LLM draft the lead-in and summary prose "
        "(facts, tables and coordinates stay deterministic)",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="stay deterministic even when the book config enables [llm].ingest_prose",
    )
    return parser


def _marker_mode(outline: dict, args) -> int:
    """Report or perform marker insertion; the policy lives in `factblocks`."""
    overview = outline.get("overview")
    return factblocks.marker_mode(
        outline["chapters"],
        args,
        spec=CHAPTER_SPEC,
        skeleton_for=lambda chapter: render_chapter(chapter, overview=overview),
        path_of=lambda name: os.path.join(_config.MANUSCRIPT_DIR, name),
        declared_blocks=_config.chapter_generated_blocks(),
    )


def _load_state() -> dict | None:
    """The outline from the derived state, or None when it is unreadable.

    The outline alone for content: `outline.py` is the inventory's only reader downstream of the
    digest, and everything a chapter renders — including the failure and invariant rows
    the capped blocks count — is already in this file. Parsing the 1.5 MB inventory here
    as well bought nothing and doubled the wait.
    """
    try:
        return json.loads(_fsutil.read_text(_outline_path()))
    except json.JSONDecodeError as exc:
        print(f"error: outline is not valid JSON: {exc}", file=sys.stderr)
        return None


def _emit_all(outline: dict, args, stamp: str) -> dict[str, int]:
    """Render or refresh every chapter the outline lists; returns the counters."""
    counters = {"written": 0, "skipped": 0, "refreshed": 0, "unchanged": 0, "unmarked": 0}
    seen: set[str] = set()
    for chapter in outline["chapters"]:
        if args.only and chapter["file"] != args.only:
            continue
        if chapter["file"] in APPENDIX_SPEC:
            counters["written"] += _append_appendix(chapter, args.dry_run) == "written"
            continue
        if chapter["file"] not in CHAPTER_SPEC:
            continue
        status = _emit_chapter(chapter, args, stamp, overview=outline.get("overview"), seen=seen)
        counters["written"] += status == "written"
        counters["refreshed"] += status == "refresh"
        counters["unchanged"] += status == "unchanged"
        counters["skipped"] += status == "skip"
        counters["unmarked"] += status == "skip" and args.refresh_facts
    return counters


def _report(counters: dict[str, int], args) -> None:
    if args.refresh_facts:
        print(f"刷新 {counters['refreshed']} 章 / 跳过 {counters['unmarked']} 章（无标记块）")
        return
    print(f"chapters written: {counters['written']}")
    if counters["refreshed"]:
        print(f"事实块已刷新: {counters['refreshed']} 章（正文未动）")
    if counters["unchanged"]:
        print(f"事实块无变化: {counters['unchanged']} 章")
    if counters["skipped"]:
        print(
            f"chapters skipped: {counters['skipped']}（正文无标记块或需整篇重生成；--force 可重写）"
        )
    if chapter_body.request_llm() and not counters["written"]:
        print(
            "LLM 未介入：本轮没有生成或重写的章节，导读/小结没有可润色的对象；"
            "要对已有正文润色请加 --force（旧文件先备份）或按章用 --only。"
        )


# Two calls per chapter (lead-in, summary). The estimate is deliberately crude: it
# exists so an operator can decide before spending, not to bill anyone.
CALLS_PER_CHAPTER = 2
CHARS_PER_CALL = 1200


def _print_llm_plan(args) -> int:
    """What `--llm` would write, and roughly what it costs, without writing anything."""
    targets = list(CHAPTER_SPEC) + list(APPENDIX_SPEC)
    if args.only:
        targets = [name for name in targets if name == args.only]
    missing = [name for name in targets if not os.path.isfile(_config.manuscript(name))]
    planned = missing if not (args.force or args.only) else targets
    calls = len(planned) * CALLS_PER_CHAPTER
    print(f"计划：{'整篇重写' if args.force or args.only else '补缺'} {len(planned)} 章")
    print(
        f"  LLM 作用范围：每章的导读与小结点各一次调用（共 {calls} 次，"
        f"约 {calls * CHARS_PER_CALL // 1000}k 字符输入量级）；"
        "事实块、结构、代码摘录不走 LLM。"
    )
    print(f"  本轮跳过：{len(targets) - len(planned)} 章（正文已在且未要求重写）")
    if not planned:
        print("  结论：没有需要 LLM 起草的内容，可以不加 --llm 直接构建。")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    scope = _runscope.scope_chapter()
    if scope and args.only != scope:
        print(
            f"error: controlled run is scoped to {scope!r}; pass --only {scope}",
            file=sys.stderr,
        )
        return 2
    if args.refresh_facts and args.force:
        print("error: --refresh-facts 与 --force 是两条路径，不能同时使用", file=sys.stderr)
        return 2
    if args.llm and args.no_llm:
        print("error: --llm 与 --no-llm 不能同时使用", file=sys.stderr)
        return 2

    if args.no_llm:
        chapter_body.disable_llm_prose()
    else:
        chapter_body.set_request_llm(
            bool(args.llm or os.environ.get("BOOK_LLM_INGEST") == "1" or _config.llm_ingest_prose())
        )

    # Nothing to polish is knowable before the source scan, which is what makes the
    # wait long. Saying it up front costs milliseconds; saying it after two minutes
    # of scanning is how a run feels like it did nothing.
    llm = chapter_body.request_llm()
    if llm and args.plan:
        return _print_llm_plan(args)
    if llm and not (args.force or args.refresh_facts or args.only):
        targets = list(CHAPTER_SPEC) + list(APPENDIX_SPEC)
        missing = [name for name in targets if not os.path.isfile(_config.manuscript(name))]
        if not missing:
            print("本轮不会生成或重写任何章节：正文文件都在，没有需要润色的新正文。")
            print("LLM 不介入：导读/小结只在新生成或整篇重写的章节上润色。")
            print(
                "要润色已有正文：加 --force（整篇重写，旧文件先备份），"
                "或用 --only <章文件名> 只重写一章。"
            )
            return 0
        # a first build is what the LLM is actually for: every chapter is new, so
        # every lead-in and summary is drafted, while facts and structure stay
        # deterministic -- say so before the scan, not after it
        print(
            f"本轮将生成 {len(missing)} 章；LLM 只为这些章的导读/小结起草文字，"
            "事实、结构、代码摘录仍由确定性流程生成。"
        )

    state = _load_state()
    if state is None:
        return 2
    outline = state

    if args.check_markers or args.insert_markers:
        return _marker_mode(outline, args)  # report or insert, never rewrite prose

    print(_source_change_line())
    counters = _emit_all(outline, args, time.strftime("%Y-%m-%d_%H%M%S"))
    _report(counters, args)
    if args.only:
        return 0
    glossary = back_glossary.write_glossary(outline, dry_run=args.dry_run)
    if glossary["entries"]:
        verb = "glossary generated" if glossary["written"] else "glossary unchanged"
        if args.dry_run:
            verb = "glossary dry-run"
        print(f"{verb}: {glossary['entries']} entries")
    index = back_index.write_index(outline, dry_run=args.dry_run)
    if index["entries"]:
        verb = "index generated" if index["written"] else "index unchanged"
        if args.dry_run:
            verb = "index dry-run"
        print(f"{verb}: {index['entries']} entries")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
