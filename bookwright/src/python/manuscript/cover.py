#!/usr/bin/env python3
"""Measure the cover's numbers and leave them for the render.
Run BEFORE merge.py. Counts the lines, the figures and the source references of the
manuscript and writes them to `tmp/build/cover-facts.json`; `cover.md` keeps the tokens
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
import subprocess
import time as _time

from lib import _config, _facts, _fsutil, _mdutil, _source_state

_fsutil.pin_stdout_utf8()

# How long `git log` may take before the cover falls back to the inventory stamp.
GIT_TIMEOUT = 20

docs_dir = _config.TOOLCHAIN_ROOT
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
    # Figure captions are counted from the shared shape: `**图 X-Y:**` and `图 X-Y:`
    # differ only by the bold marker, so four local patterns are three too many.
    figures = _mdutil.figure_shapes()
    figs = len(figures["line"].findall(text))
    figs += len(figures["line_unbold"].findall(text))
    refs = len(_mdutil.source_ref_re(tuple(_config.source_suffixes())).findall(text))
    total_lines += lines
    total_figs += figs
    total_refs += refs

# The manuscript carries tokens, not numbers: the counts below, the source-info table
# and the cover's own titles are all resolved when the merged document is rendered
# (`lib/_facts.py`). A build step that wrote them here made the source of truth a build
# product: every rebuild dirtied `cover.md`, and the date row dirtied it every day.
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


def _source_changed_date() -> str:
    """The date the analysed tree last changed, read from its own history.

    The cover's row is called 源码变更, so it has to answer a question about the source:
    the last commit that touched that tree. The inventory's file timestamp answers a
    different question (when this toolchain last re-read the tree) and used to be printed
    here instead — it moves on every re-ingest, whether or not a line of the source did.
    """
    try:
        tree = _config.source_tree("src_main")
    except _config.ConfigError:
        return ""
    # The tree may be its own checkout or a directory inside a larger one; the date has to
    # be the last change *to this subtree*, so walk up to the repository and keep the path.
    root = tree
    while os.path.dirname(root) != root and not os.path.isdir(os.path.join(root, ".git")):
        root = os.path.dirname(root)
    pathspec = os.path.relpath(tree, root) or "."
    try:
        result = subprocess.run(
            ["git", "-C", root, "log", "-1", "--format=%cs", "--", pathspec],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return (result.stdout or "").strip()


def source_facts() -> dict[str, str]:
    """The source-info table's values, as the tokens the render resolves.

    Same measurements as before — digest inventory first, then the trees — and the
    rows are still the ones the book names in `book.toml [cover]`; only the
    destination changed: the values go to the build's measurement file, never into
    the manuscript. A value nobody could measure is left out, so an unknown source tree
    shows the token (and `version_consistency` says why) instead of a filled-in zero.
    """
    inventory = _inventory()
    version = _source_state.source_version()
    totals = inventory.get("totals") or {}
    if totals.get("files"):
        main_files, main_lines = int(totals["files"]), int(totals.get("lines") or 0)
    else:
        try:
            main_files, main_lines = _tree_size(_config.source_tree("src_main"))
        except _config.ConfigError:
            # a brand-new book has no source configured yet: nothing to state is not
            # the same as stating zero, so the tokens stay unresolved and say so
            main_files = main_lines = 0
    test_files = test_lines = 0
    test_root = str(_config.SOURCES.get("test_root") or "").strip()
    # No configured separate test tree is measured as zero; a configured tree that
    # is missing stays unresolved so the token says the measurement could not happen.
    # When the digest split test files out of production (`test_totals`), quote that
    # measurement instead of reporting zero.
    test_known = not test_root
    test_totals = inventory.get("test_totals") if isinstance(inventory, dict) else None
    if not test_root and isinstance(test_totals, dict) and test_totals:
        test_files = int(test_totals.get("files") or 0)
        test_lines = int(test_totals.get("lines") or 0)
    if test_root:
        tree = _config.source_tree("test_root")
        if os.path.isdir(tree):
            test_files, test_lines = _tree_size(tree)
            test_known = True
    language = _language_label()
    stamp = ""
    inventory_path = _config.state_path("source-inventory.json")
    if inventory and os.path.isfile(inventory_path):
        stamp = _time.strftime("%Y-%m-%d", _time.localtime(os.path.getmtime(inventory_path)))
    rows = _config.book_section("cover")
    changed = (
        str(rows.get("changed_note") or "")
        or _source_changed_date()
        or (f"{stamp}（源清单刷新）" if stamp else "")
    )
    suffix = f" {language}" if language else ""
    values = {
        "source_version": version if version != "unknown" else "",
        "source_files": f"{main_files:,} 个{suffix} 文件" if main_files else "",
        "source_lines": f"{main_lines:,} 行" if main_lines else "",
        "test_files": f"{test_files:,} 个{suffix} 测试文件" if test_known else "",
        "test_lines": f"{test_lines:,} 行" if test_known else "",
        "source_total": (
            f"{main_files + test_files:,} 个文件 · {main_lines + test_lines:,} 行"
            if main_files
            else ""
        ),
        "source_changed": changed,
    }
    return {name: value for name, value in values.items() if value}


source_rows = source_facts()
facts.update(source_rows)
facts_path = _facts.measurements_path()
_fsutil.ensure_dir(facts_path)
_fsutil.write_text(
    facts_path, _json.dumps(facts, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
)

print(
    f"✅ 封面统计完成: {total_lines:,} 行, {total_figs} 图, {total_refs} 引用"
    f"，写入 {os.path.relpath(facts_path, _config.current().root)}（手稿只留占位符，构建不改手稿）"
    f"，源代码信息 {len(source_rows)} 项"
)
