#!/usr/bin/env python3
"""Measure the cover's numbers and leave them for the render.
Run BEFORE merge.py. Counts the lines, the figures and the source references of the
manuscript and writes them to `dist/cover-facts.json`; `cover.md` keeps the tokens
(`{{book_lines}}`, `{{book_figures}}`, `{{book_refs}}`) and the merge fills them. A
build step that wrote the numbers into the manuscript made the source of truth a
build product, and every edit dirtied it."""

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import glob as _glob
import json as _json
import os
import re
import time as _time

from lib import _config, _facts, _fsutil, _mdutil, _source_state

_fsutil.pin_stdout_utf8()

docs_dir = _config.BOOK_ROOT
src_dir = _config.MANUSCRIPT_DIR
dist_dir = _config.DIST_DIR

# Front matter (preface, copyright, reading guide)
front_dir = os.path.join(src_dir, "front")
front_files = (
    sorted(_glob.glob(os.path.join(front_dir, "*.md"))) if os.path.isdir(front_dir) else []
)

# Back matter (glossary, references, index)
back_dir = os.path.join(src_dir, "back")
back_files = sorted(_glob.glob(os.path.join(back_dir, "*.md"))) if os.path.isdir(back_dir) else []

# Reading order comes from book.toml (front matter + chapters + back matter).
source_files = [os.path.relpath(f, src_dir) for f in _config.all_manuscript_files()]

total_lines = 0
total_figs = 0
total_refs = 0

for fname in source_files:
    path = os.path.join(src_dir, fname)
    if not os.path.exists(path):
        continue
    text = _fsutil.read_text(path)
    lines = len(text.splitlines())
    # Figure captions are counted from the shared shape: `**图 7-3:**` and `图 A-1:`
    # differ only by the bold marker, so four local patterns are three too many.
    figs = len(_mdutil.FIGURE_LINE_RE.findall(text))
    figs += len(_mdutil.FIGURE_LINE_UNBOLD_RE.findall(text))
    refs = len(_mdutil.source_ref_re(tuple(_config.source_suffixes())).findall(text))
    total_lines += lines
    total_figs += figs
    total_refs += refs

# Read current cover.md
cover_path = _config.manuscript("cover.md")
cover = _fsutil.read_text(cover_path)

# Update the title lines: book.toml owns the book name, the cover only repeats it
_title_en = _config.project("display_title_en", _config.TITLE)
_title_zh = _config.project("display_title_zh", _config.TITLE)
if _title_en:
    cover = re.sub(r"^# .*$", f"# {_title_en}", cover, count=1, flags=re.MULTILINE)
if _title_zh:
    cover = re.sub(r"^## .*$", f"## {_title_zh}", cover, count=1, flags=re.MULTILINE)

# The version, the date and the three counts are not written here: the manuscript
# carries `{{book_version}}`, `{{book_date}}`, `{{book_lines}}`, `{{book_figures}}`,
# `{{book_refs}}` and the merge resolves them (lib/_facts.py). The counts go to the
# derived file below; the version and the date come from the configuration.
facts = {
    "book_lines": f"{total_lines:,}",
    "book_figures": str(total_figs),
    "book_refs": str(total_refs),
}


# ---- 源代码信息表 ----------------------------------------------------------
# The rows are display text the book names (`book.toml [cover]`); the numbers come
# from what the digest recorded and from the trees themselves. Regenerating the
# table is what keeps a re-digested source tree from leaving last month's version
# on the first page of every artifact.
def _inventory() -> dict:
    path = _config.state_path("source-inventory.json")
    if not os.path.isfile(path):
        return {}
    try:
        return _json.loads(_fsutil.read_text(path)) or {}
    except (OSError, ValueError):
        return {}


def _tree_size(root: str) -> tuple[int, int]:
    """(files, lines) for every configured suffix under one tree."""
    files = lines = 0
    for suffix in _config.source_suffixes():
        for path in _glob.glob(os.path.join(root, "**", f"*{suffix}"), recursive=True):
            files += 1
            lines += len(_fsutil.read_text(path).splitlines())
    return files, lines


def _language_label() -> str:
    languages = _config.source_languages()
    return languages[0].capitalize() if len(languages) == 1 else ""


def _set_row(text: str, label: str, value: str) -> str:
    """Rewrite one table row's value cell; a missing label or value leaves it alone."""
    if not label or not value:
        return text
    pattern = rf"^\|\s*{re.escape(label)}\s*\|.*$"
    if not re.search(pattern, text, flags=re.MULTILINE):
        return text
    return re.sub(pattern, lambda _m: f"| {label} | {value} |", text, count=1, flags=re.MULTILINE)


def update_source_info(text: str) -> tuple[str, int]:
    """Write the source version and sizes into the cover's table; returns the count."""
    rows = _config.book_section("cover")
    inventory = _inventory()
    version = _source_state.source_version()
    totals = inventory.get("totals") or {}
    if totals.get("files"):
        main_files, main_lines = int(totals["files"]), int(totals.get("lines") or 0)
    else:
        try:
            main_files, main_lines = _tree_size(_config.source_tree("src_main"))
        except _config.ConfigError:
            # a brand-new book has no source configured yet: the template keeps its
            # placeholder rows, which is honest where zeros would read as measured
            main_files = main_lines = 0
    test_files = test_lines = 0
    test_root = str(_config.SOURCES.get("test_root") or "")
    if test_root:
        tree = _config.source_tree("test_root")
        if os.path.isdir(tree):
            test_files, test_lines = _tree_size(tree)
    language = _language_label()
    stamp = ""
    inventory_path = _config.state_path("source-inventory.json")
    if inventory and os.path.isfile(inventory_path):
        stamp = _time.strftime("%Y-%m-%d", _time.localtime(os.path.getmtime(inventory_path)))
    changed = str(rows.get("changed_note") or "") or (f"{stamp}（源清单刷新）" if stamp else "")

    def files_text(count: int, noun: str) -> str:
        if not count:
            return ""
        descriptor = f"{language} " if language else ""
        return f"{count:,} 个 {descriptor}{noun}"

    values = {
        "version_row": version,
        "files_row": files_text(main_files, "文件"),
        "lines_row": f"{main_lines:,} 行" if main_lines else "",
        "test_files_row": files_text(test_files, "测试文件"),
        "test_lines_row": f"{test_lines:,} 行" if test_files else "",
        "total_row": (
            f"{main_files + test_files:,} 个文件 · {main_lines + test_lines:,} 行"
            if main_files
            else ""
        ),
        "changed_row": changed,
    }
    written = 0
    for key, value in values.items():
        label = str(rows.get(key) or "")
        updated = _set_row(text, label, value)
        if updated != text:
            written += 1
        text = updated
    return text, written


cover, source_rows = update_source_info(cover)

_fsutil.write_text(cover_path, cover)

facts_path = _config.dist(_facts.MEASUREMENTS_FILE)
_fsutil.ensure_dir(facts_path)
_fsutil.write_text(
    facts_path, _json.dumps(facts, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
)

# The preface's contents table is generated too: labels and titles come from the
# manuscript's H1s, the description column from `book.toml [chapters.blurbs]`.
contents = 0
for page in front_files:
    text = _fsutil.read_text(page)
    filled = _facts.replace_contents(text)
    if filled != text:
        _fsutil.write_text(page, filled)
        contents += 1

print(
    f"✅ cover.md 统计完成: {total_lines:,} 行, {total_figs} 图, {total_refs} 引用"
    f"，写入 dist/{_facts.MEASUREMENTS_FILE}（手稿只留占位符）"
    f"，源代码信息 {source_rows} 行重写，内容概要 {contents} 页重写"
)
