#!/usr/bin/env python3
"""Command-line entry point for the books toolchain.

python app/cli.py status
python app/cli.py analyze          # source -> manuscript
python app/cli.py build            # manuscript -> markdown + html
python app/cli.py check            # every quality gate
python app/cli.py llm-ask "问题" --scenario summary
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import actions, settings
from core import llm_session as _llm
from lib import _config, _errors, _fsutil

_fsutil.pin_stdout_utf8()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "action",
        choices=sorted(actions.ACTIONS),
        help="; ".join(f"{k}: {v}" for k, v in sorted(actions.ACTIONS.items())),
    )
    parser.add_argument("prompt", nargs="*", help="prompt for llm-ask")
    parser.add_argument("--scenario", default="summary", help="LLM scenario for llm-ask")
    parser.add_argument(
        "--force",
        action="store_true",
        help="analyze: overwrite chapters that already carry prose (each previous file "
        "is backed up); snapshot-*: replace a label already in use (the old snapshot "
        "moves to the snapshot trash); sync-templates: overwrite default-managed "
        "template/language keys with the packaged defaults; rebuild-book: confirm "
        "rebuilding the current book from packaged defaults",
    )
    parser.add_argument(
        "--refresh-facts", action="store_true", help="analyze: replace only the marked fact blocks"
    )
    parser.add_argument(
        "--chapter",
        default="",
        help="analyze: rebuild only this chapter file from the shared state (inventory/outline unchanged)",
    )
    parser.add_argument(
        "--snapshot-label",
        default="",
        help="snapshot-*: the edition label to write (default: today's date); the manuscript "
        "half is stored as <label>-manuscript, the artifacts half as <label>; "
        "compare-snapshot: the snapshot to compare with (its own side is measured)",
    )
    parser.add_argument(
        "--suffix",
        action="store_true",
        help="snapshot-*: a label already in use is not replaced; take <label>-2 instead",
    )
    parser.add_argument(
        "--archive-date",
        default="",
        help="archive-delete: which dated archive to move into the trash (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="content-report: print the structured JSON report instead of Markdown",
    )
    parser.add_argument(
        "--book",
        default="",
        help="book root to work on (default: BOOK_ROOT, then the "
        "nearest ancestor holding data/book/book.toml)",
    )
    parser.add_argument("--edition", default="", help="manuscript edition to work on")
    parser.add_argument(
        "--books-dir",
        default="",
        help="directory holding several books; with no --book, a single "
        "book inside it is used, several are listed",
    )
    return parser


def _flag_errors(args) -> str:
    """The message for a flag used with the wrong action ('' when fine)."""
    writing = actions.ANALYZE_ACTIONS | actions.SNAPSHOT_FORCE_ACTIONS
    if (
        (args.force or args.refresh_facts)
        and args.action not in writing
        and args.action not in ("sync-templates", "rebuild-book")
    ):
        return (
            "error: --force / --refresh-facts 只能用于 analyze 类、建快照、同步模板与重建书籍动作"
        )
    if args.chapter and args.action not in actions.ANALYZE_ACTIONS:
        return "error: --chapter 只能用于 analyze 类动作"
    if args.force and args.refresh_facts:
        return "error: --force 与 --refresh-facts 不能同时使用"
    if args.suffix and args.action not in actions.SNAPSHOT_CREATE_ACTIONS:
        return "error: --suffix 只能用于建快照的动作"
    if args.snapshot_label and args.action not in actions.SNAPSHOT_ACTIONS:
        return "error: --snapshot-label 只能用于快照动作"
    if args.archive_date and args.action not in actions.ARCHIVE_ACTIONS:
        return "error: --archive-date 只能用于归档动作"
    if args.json and args.action != "content-report":
        return "error: --json 只能用于 content-report 动作"
    if (
        args.action == "settings"
        and args.prompt
        and args.prompt[0] == "set"
        and len(args.prompt) < 3
    ):
        return "usage: cli.py settings set <key> <value>"
    return ""


def _book_from_dir(books_dir: str) -> tuple[str, int]:
    """(book root, 0) for a --books-dir with one book, else ('', 2) with the list."""
    found = _config.books_in(books_dir)
    if len(found) == 1:
        return found[0], 0
    if not found:
        sys.stderr.write(f"error: {books_dir} 下没有带 book.toml 的书\n")
        return "", 2
    sys.stderr.write(f"{books_dir} 下有 {len(found)} 本书，用 --book 指定其一：\n")
    for root in found:
        try:
            title = _config.Config(root).title
        except _config.ConfigError:
            title = "（配置读不出）"
        sys.stderr.write(f"  {title}  [{os.path.basename(root)}]  {root}\n")
    return "", 2


def _settings(book: str, args) -> int:
    """`settings`, plus the `settings set <key> <value>` write path."""
    tail = list(args.prompt)
    if tail and tail[0] == "set":
        if len(tail) < 3:
            sys.stderr.write("usage: cli.py settings set <key> <value>\n")
            return 2
        try:
            with _config.use(_config.Config(book, args.edition or None)):
                stored = settings.set_value(tail[1], " ".join(tail[2:]))
        except (KeyError, ValueError) as exc:
            sys.stderr.write(f"error: {exc}\n")
            return 2
        sys.stdout.write(f"{tail[1]} = {stored}\n")
        return 0
    code, text = actions.run("settings", book=book, edition=args.edition)
    sys.stdout.write(text)
    return code


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    invalid = _flag_errors(args)
    if invalid:
        sys.stderr.write(invalid + "\n")
        return 2
    if args.books_dir:
        os.environ["BOOKS_DIR"] = os.path.abspath(args.books_dir)
    from core import book_choice

    book_choice.cleanup_stale(out=sys.stderr)
    try:
        book = _config.resolve_book_root(args.book or None)
    except _config.ConfigError as exc:
        choices = book_choice.entries()
        sys.stderr.write(f"error: {exc}\n")
        for entry in choices:
            sys.stderr.write(f"  - {entry['title']}  ({entry['name']})\n")
        sys.stderr.write("用 --book <目录名或路径> 选择书籍\n")
        return 2
    if args.books_dir and not args.book:
        book, code = _book_from_dir(args.books_dir)
        if code:
            return code
    if not _config.config_file_of(book):
        sys.stderr.write(f"error: 没找到 book.toml，试过 {book}\n")
        return 2
    # The session ledger and every child process follow the selected book, not
    # whichever book happened to be active when the process imported `_config`.
    os.environ["BOOK_ROOT"] = book
    for key in ("BOOK_BUDGET_FILE", "BOOK_RUN_LEDGER"):
        value = os.environ.get(key)
        if value and not os.path.isabs(value):
            os.environ[key] = os.path.abspath(value)
    selection = {"book": book, "edition": args.edition}
    try:
        selected = _config.Config(book, args.edition or None)
    except _config.ConfigError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2
    with _config.use(selected):
        _llm.session_start()
        try:
            if args.action == "settings":
                return _settings(book, args)
            kwargs = {}
            if args.action == "llm-ask":
                kwargs = {"prompt": " ".join(args.prompt), "scenario": args.scenario}
            elif args.action in actions.ANALYZE_ACTIONS:
                kwargs = {"force": args.force, "refresh": args.refresh_facts}
                if args.chapter:
                    kwargs["chapter"] = args.chapter
            elif args.action in actions.ARCHIVE_ACTIONS:
                kwargs = {"date": args.archive_date}
            elif args.action == "content-report":
                kwargs = {"json": args.json}
            elif args.action in actions.SNAPSHOT_ACTIONS:
                kwargs = {"label": args.snapshot_label, "force": args.force, "suffix": args.suffix}
            elif args.action in ("sync-templates", "rebuild-book"):
                kwargs = {"force": args.force}
            code, text = actions.run(args.action, **kwargs, **selection)
            sys.stdout.write(text)
            return code
        finally:
            _llm.log_session_usage()


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
