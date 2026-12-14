#!/usr/bin/env python3
"""The web console's routes and the contract document name the same set.

`app/web.py` is the only place a route is decided, and `DESIGN-WEB.md` is the only place
it is described. Two lists of the same fact drift the moment one of them is edited —
and nothing else noticed: the route table said three routes while the module served
sixteen.

  DOC      every path the table lists exists in the handler
  CODE     every path the handler answers appears in the table

Exit 1 on any finding.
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
WEB_REL = "src/python/app/web.py"
DOC_REL = "docs/managements/DESIGN-WEB.md"
# `self.path == "/api/x"` and the one tuple that serves the two index paths
CODE_RE = re.compile(r'"(/api/[a-z0-9/-]+)"')
INDEX_PATHS = ("/", "/index.html")
# a route row: | GET | `/path` | … |
DOC_RE = re.compile(r"^\|\s*(?:GET|POST)\s*\|\s*([^|]+)\|", re.M)


def code_paths() -> set[str]:
    """Every path the handler answers, index paths included."""
    source = _fsutil.read_text(os.path.join(_config.TOOLCHAIN_ROOT, WEB_REL))
    found = set(CODE_RE.findall(source))
    if '"/"' in source or '"/index.html"' in source:
        found |= set(INDEX_PATHS)
    return found


def doc_paths() -> set[str]:
    """Every path the contract's route table lists."""
    text = _fsutil.read_text(os.path.join(_config.TOOLCHAIN_ROOT, DOC_REL))
    found: set[str] = set()
    for cell in DOC_RE.findall(text):
        # one cell may name several paths: `/`、`/index.html`
        found |= {part.strip() for part in re.findall(r"`([^`]+)`", cell) if part.strip()}
    return found


def findings() -> list[dict]:
    code, doc = code_paths(), doc_paths()
    out: list[dict] = []
    for path in sorted(doc - code):
        out.append(
            {
                "kind": "DOC",
                "file": DOC_REL,
                "line": 1,
                "detail": f"契约列了 {path}，但 {WEB_REL} 没有这条路由",
            }
        )
    for path in sorted(code - doc):
        out.append(
            {
                "kind": "CODE",
                "file": WEB_REL,
                "line": 1,
                "detail": f"{path} 已有实现，但 {DOC_REL} 的路由表没有它",
            }
        )
    return out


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
        print("✅ Web 路由与契约文档一致")
        return 0
    print(f"Web 路由漂移 {len(found)} 处：")
    for item in found:
        print(f"  [{item['kind']}] {item['detail']}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
