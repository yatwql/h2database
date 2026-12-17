#!/usr/bin/env python3
"""Judge a manuscript edit before it is committed.

`scripts/check-content-edit.sh` / `.ps1` are thin wrappers over this module; the two
children run through `core.actions` (`_run`) so the environment and working directory
are the same ones every other action uses. Two questions, cheapest first:

  compare_prose          did the edit drop an identifier, number, coordinate, figure
                         reference, hedge or strength word, or take sentences out of a
                         paragraph?
  make.py check --only   comprehension（术语首现是否还带着定义）、content_contract
                         （图号/图注/图源/引用）、claims（有没有新增无据断言）

Usage:
  python core/check_content_edit.py [<revision>]   # default HEAD

Exit codes: 0 both pass; 1 a step failed; 2 usage error.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _errors

from core import actions


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args in (["-h"], ["--help"]):
        print((__doc__ or "").splitlines()[0])
        return 0
    revision = args[0] if args else "HEAD"
    checks = (
        (
            "compare_prose（改动没丢事实）",
            ("manuscript/compare_prose.py", "--since", revision),
        ),
        (
            "读者侧、图注与引用、论断",
            ("make.py", "check", "--only", "comprehension,content_contract,claims"),
        ),
    )
    failed = 0
    for label, command in checks:
        code, output = actions._run(*command)
        if code == 0:
            print(f"  ok   {label}")
        else:
            print(f"  FAIL {label}")
            if output.strip():
                print(output.rstrip())
            failed = 1
    return failed


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
