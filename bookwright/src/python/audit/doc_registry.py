#!/usr/bin/env python3
"""The folder map, totalled and checked against the tree it describes.

`folder.md` is the file-level authority for `src/python/` and `src/test/`, and it also
states two things about itself: one row per module, and one sentence counting the suite.
Neither was compared with the tree — the map's rows were only checked for management
documents, so a new module could land with rows for its tests and none for itself, and
the stated suite total fell 50 behind without a finding.

Two questions, kept out of `doc_drift` so that module stays under its own size budget:

  MODULE   every module under `src/python/` is named in the folder map
  TOTAL    the suite count the map states is the count `src/test/` has

Exit 1 on any finding.

Usage:
  python doc_registry.py
  python doc_registry.py --json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil

REPO_ROOT = os.path.normpath(os.path.join(_config.TOOLCHAIN_ROOT, ".."))
# the one sentence that totals the suite; a document without it is not a finding
SUITE_COUNT_RE = r"共 (\d+) 个测试模块、(\d+) 个夹具/工具模块"
MAP_REL = ("docs", "managements", "folder.md")


def _map_path() -> str:
    return os.path.join(_config.DOCS_DIR, *MAP_REL[1:])


def check_module_map() -> list[dict]:
    """Every module the toolchain ships is named in the folder map.

    A row names a module either bare (`` `wrap_lines.py` ``) or with its directory
    (`` `manuscript/wrap_lines.py` ``); both register the same file, so the name is
    what is looked for.
    """
    path = _map_path()
    if not os.path.isfile(path):
        return []
    mapped = _fsutil.read_text(path)
    named = {os.path.basename(token) for token in re.findall(r"`([^`\s]+\.py)`", mapped)}
    out: list[dict] = []
    for source in _fsutil.python_files(os.path.join(_config.TOOLCHAIN_ROOT, "src", "python")):
        name = os.path.basename(source)
        if name == "__init__.py" or name in named:
            continue
        out.append(
            {
                "kind": "MODULE_MAP",
                "file": os.path.relpath(path, REPO_ROOT),
                "line": 1,
                "detail": f"{os.path.relpath(source, _config.TOOLCHAIN_ROOT)} 未在文件夹地图里登记",
            }
        )
    return out


def check_suite_counts(directory: str | None = None) -> list[dict]:
    """The suite count the folder map states is the count the suite has.

    A number in a summary line is the kind nobody re-reads: it was true when it was
    written and `src/test/` grows by a file per gate.
    """
    base = directory or os.path.join(_config.TOOLCHAIN_ROOT, "src", "test")
    path = _map_path()
    if not os.path.isdir(base) or not os.path.isfile(path):
        return []
    stated = None
    for lineno, line in enumerate(_fsutil.read_lines(path), start=1):
        match = re.search(SUITE_COUNT_RE, line)
        if match:
            stated = (int(match.group(1)), int(match.group(2)), lineno)
            break
    if stated is None:
        return []
    try:
        names = os.listdir(base)
    except OSError:  # a tree without a suite has no count to disagree with
        return []
    suites = [n for n in names if n.startswith("test_") and n.endswith(".py")]
    fixtures = [n for n in names if n.endswith(".py") and not n.startswith(("test_", "__"))]
    out: list[dict] = []
    for label, had, has in (
        ("测试模块", stated[0], len(suites)),
        ("夹具/工具模块", stated[1], len(fixtures)),
    ):
        if had != has:
            out.append(
                {
                    "kind": "SUITE_COUNT",
                    "file": os.path.relpath(path, REPO_ROOT),
                    "line": stated[2],
                    "detail": f"{label}写 {had} 个，实测 {has} 个",
                }
            )
    return out


def findings() -> list[dict]:
    """Both questions, in the order a reader would ask them."""
    return check_module_map() + check_suite_counts()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    found = findings()
    if args.json:
        print(json.dumps({"count": len(found), "findings": found}, ensure_ascii=False, indent=2))
        return 0 if not found else 1

    if not found:
        print("✅ 文件夹地图与源码树一致")
        return 0
    print(f"文件夹地图漂移 {len(found)} 处：")
    for item in found:
        print(f"  {item['file']}:{item['line']}  [{item['kind']}] {item['detail']}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
