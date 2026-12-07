#!/usr/bin/env python3
"""Traceability between the gate table in testplan.md and make.py.

Every step that `make.py` runs *to judge* must be described in the testplan, and every
script named there must exist and be wired into `make.py`. The group is what decides
that: a `verify` step answers a quality question and belongs in the testplan, while a
build, delivery or report step is a place in the pipeline — its order is
`technical.md`'s business, so the quality manual does not become a step registry by
the back door.

Usage:
  python gate_trace.py
  python gate_trace.py --json
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _entries, _errors, _fsutil, _layers

TESTPLAN = os.path.join(_config.DOCS_DIR, "managements", "testplan.md")
PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAKE_PY = os.path.join(PY_ROOT, "make.py")
SCRIPT_RE = re.compile(r"`((?:" + _layers.alternation(_layers.SCRIPT_DIRS) + r"/)?[a-z_]+\.py)`")
# Quote-agnostic on purpose: a formatter that rewrites `'x'` to "x" once emptied this
# table and the gate passed silently for a week (the failure surfaced in the tests). The
# group is captured because it says whether the step judges (see `steps`).
STEP_RE = re.compile(
    r"[(\[]['\"]([a-z_]+)['\"],\s*['\"]("
    + _layers.alternation(_layers.SIBLINGS)
    + r"/[a-z_]+\.py)['\"],\s*\([^)]*\),\s*['\"]([a-z]+)['\"]"
)
# The one group whose steps the quality manual has to carry: the rest are pipeline.
JUDGING_GROUP = "verify"


def steps() -> dict[str, tuple[str, str]]:
    """make.py: step name -> (script path, group)."""
    text = _fsutil.read_text(MAKE_PY)
    return {name: (script, group) for name, script, group in STEP_RE.findall(text)}


def testplan_scripts() -> set[str]:
    text = _fsutil.read_text(TESTPLAN)
    return set(SCRIPT_RE.findall(text))


def available() -> set[str]:
    root = os.path.join(_config.TOOLCHAIN_ROOT, "src", "python")
    return {
        os.path.relpath(p, root).replace(os.sep, "/")
        for p in glob.glob(os.path.join(root, "**", "*.py"), recursive=True)
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    wired = steps()
    documented_paths = testplan_scripts()
    documented = {os.path.basename(p) for p in documented_paths}
    present_paths = available()
    present = {os.path.basename(p) for p in present_paths}
    wired_basenames = {os.path.basename(script) for script, _group in wired.values()}
    problems: list[str] = []

    for name, (script, group) in sorted(wired.items()):
        if group == JUDGING_GROUP and os.path.basename(script) not in documented:
            problems.append(f'make.py gate "{name}" ({script}) is not described in testplan.md')
        if script not in present_paths:
            problems.append(f'make.py gate "{name}" points at a missing script: {script}')
    for script in sorted(documented_paths):
        base = os.path.basename(script)
        if base == "make.py":
            continue  # the runner names itself; it is not a gate
        if base not in present:
            problems.append(f"testplan.md names a missing script: {script}")
        elif script in _entries.REPORT_TOOLS:
            continue  # a measurement tool: documented where it lives, no gate to trace
        elif base not in wired_basenames:
            problems.append(f"testplan.md names {script} but make.py does not run it")

    judging = sum(1 for _script, group in wired.values() if group == JUDGING_GROUP)
    if args.json:
        print(
            json.dumps(
                {
                    "gates": judging,
                    "wired": len(wired),
                    "documented": len(documented),
                    "count": len(problems),
                    "problems": problems,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not problems else 1

    if not problems:
        print(
            f"✅ 门禁可追溯（{judging} 个判定步骤全部在 testplan 中登记，{len(wired)} 个步骤接线齐全）"
        )
        return 0
    print(f"门禁可追溯性问题 {len(problems)} 处：")
    for problem in problems:
        print(f"  - {problem}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
