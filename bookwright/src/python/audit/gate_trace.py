#!/usr/bin/env python3
"""Traceability between the gate table in testplan.md and make.py.

Every step that `make.py` runs *to judge* must be described in the testplan, and every
script named there must exist and be wired into `make.py`. The group is what decides
that: a `verify` step answers a quality question and belongs in the testplan, while a
build, delivery or report step is a place in the pipeline — its order is
`technical.md`'s business, so the quality manual does not become a step registry by
the back door.

The other half of the same question is which tier runs which steps. `MODES` in
`check_runner.py` is the only place that says so, so every step it names must be one
something can actually run, and every tier→step set the testplan states must be the one
`MODES` gives that tier.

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

CHECK_RUNNER = os.path.join(PY_ROOT, "check_runner.py")
# `check_runner` cannot be imported to read its tables: importing it builds the run
# logger and opens today's production log, which a gate must not write. So `MODES` is
# read from the source, the way `STEP_RE` reads `make.py` — and quote-agnostically for
# the same reason (a formatter once emptied a table and the gate passed silently).
MODES_BLOCK_RE = re.compile(r"^MODES\s*=\s*\{.*?^\}", re.S | re.M)
MODES_RE = re.compile(
    r"""['"]([a-z0-9-]+)['"]\s*:\s*\(\s*['"][^'"]*['"]\s*,\s*\(([^)]*)\)""", re.S
)
ALIASES_BLOCK_RE = re.compile(r"^ALIASES\s*=\s*\{.*?^\}", re.S | re.M)
ALIAS_RE = re.compile(r"""['"]([a-z]+)['"]\s*:\s*['"]([a-z0-9-]+)['"]""")
STEP_NAME_RE = re.compile(r"""['"]([a-z][a-z-]*)['"]""")
# Every step `_command` builds a command for. A tier may only name one of these or a
# `make.py` step: those two are the whole vocabulary a run can execute.
COMMAND_STEP_RE = re.compile(r"""if step ==\s*['"]([a-z-]+)['"]""")
# `resolve_mode` takes this in place of a tier and picks one from the change set, so a
# document may print it without `MODES` having a row for it.
MODE_REQUEST = "auto"
MODE_CALL_RE = re.compile(r"--mode\s+`?([a-z][a-z0-9-]*)`?")
# A tier as a document can name it: after `--mode`, as a whole code span, or as a bare
# `p0`/`p1`/`p2` (the only tier names no other word can be mistaken for).
TIER_REF_RE = re.compile(
    r"--mode\s+`?([a-z][a-z0-9-]*)`?|`([a-z][a-z0-9-]*)`|(?<![\w./-])(p[0-2])(?![\w-])"
)
STEP_LIST_RE = re.compile(r"--(?:only|skip)\s+[\"']?([a-z0-9,-]+)")


def steps() -> dict[str, tuple[str, str]]:
    """make.py: step name -> (script path, group)."""
    text = _fsutil.read_text(MAKE_PY)
    return {name: (script, group) for name, script, group in STEP_RE.findall(text)}


def testplan_scripts() -> set[str]:
    text = _fsutil.read_text(TESTPLAN)
    return set(SCRIPT_RE.findall(text))


def _table(path: str, block: re.Pattern[str]) -> str:
    """The text of one `NAME = { … }` table in `path`, or "" when it is not there."""
    found = block.search(_fsutil.read_text(path))
    return found.group(0) if found else ""


def tiers() -> dict[str, tuple[str, ...]]:
    """check_runner.py: tier -> the steps `MODES` says that tier runs."""
    return {
        name: tuple(STEP_NAME_RE.findall(steps))
        for name, steps in MODES_RE.findall(_table(CHECK_RUNNER, MODES_BLOCK_RE))
    }


def aliases() -> dict[str, str]:
    """check_runner.py: alias -> the tier it resolves to."""
    return dict(ALIAS_RE.findall(_table(CHECK_RUNNER, ALIASES_BLOCK_RE)))


def runnable() -> set[str]:
    """Every step name something can run: `make.py`'s steps and `_command`'s branches."""
    return set(steps()) | set(COMMAND_STEP_RE.findall(_fsutil.read_text(CHECK_RUNNER)))


def delivery_chapter() -> tuple[int, str]:
    """testplan.md §1 — the chapter that says when a tier runs — and its first line."""
    text = _fsutil.read_text(TESTPLAN)
    found = re.search(r"^## 1\. .*?(?=^## 2\. )", text, re.S | re.M)
    if not found:
        return 0, ""
    return text.count("\n", 0, found.start()) + 1, found.group(0)


def mode_names() -> list[tuple[int, str]]:
    """(line, name) for every `--mode` the delivery chapter prints."""
    first, chapter = delivery_chapter()
    return [
        (first + chapter.count("\n", 0, match.start()), match.group(1))
        for match in MODE_CALL_RE.finditer(chapter)
    ]


def tier_step_claims(known: set[str]) -> list[tuple[int, str, tuple[str, ...]]]:
    """(line, tier as written, steps) for every tier→step set the delivery chapter states.

    A claim is a line that names a tier and, on the same line, an `--only`/`--skip` list.
    Only the pair is read: `--only architecture,script_contract` on a line that names no
    tier is a `make.py check` call, and prose that names a step without naming a tier says
    nothing about which tier runs it. A line naming two different tiers is a contrast, not
    a list, so it makes no claim either.
    """
    first, chapter = delivery_chapter()
    claims = []
    for offset, line in enumerate(chapter.splitlines()):
        named = {
            written
            for match in TIER_REF_RE.finditer(line)
            if (written := next((part for part in match.groups() if part), "")) in known
        }
        listed = STEP_LIST_RE.search(line)
        if not listed or len(named) != 1:
            continue
        steps = tuple(step for step in listed.group(1).split(",") if step)
        claims.append((first + offset, named.pop(), steps))
    return claims


def available() -> set[str]:
    root = os.path.join(_config.TOOLCHAIN_ROOT, "src", "python")
    return {
        os.path.relpath(p, root).replace(os.sep, "/")
        for p in glob.glob(os.path.join(root, "**", "*.py"), recursive=True)
    }


def tier_problems(tier_table: dict[str, tuple[str, ...]], alias: dict[str, str]) -> list[str]:
    """What the tier table and the testplan disagree about: every step a tier names must
    be executable, and a tier→step set the testplan states must be the one `MODES` gives
    that tier.

    No containment between tiers is asserted, because the code does not hold one: `p0` is
    deliberately not a subset of `p1` (`fast-gates` lives inside `gates` and `p1` does not
    repeat it), and `quick` is a union of the scoped steps rather than a domain tier.
    """
    problems: list[str] = []
    if not tier_table:
        return ["check_runner.py has no MODES table this gate can read"]
    executable = runnable()
    for tier, tier_run in sorted(tier_table.items()):
        for step in tier_run:
            if step not in executable:
                problems.append(
                    f'check_runner.py tier "{tier}" runs "{step}", which nothing runs: '
                    "make.py has no such step and _command answers no such step"
                )
    known = set(tier_table) | set(alias)
    for line, written in mode_names():
        if written != MODE_REQUEST and written not in known:
            problems.append(
                f"testplan.md:{line} prints `--mode {written}`, which is neither a tier in "
                "MODES nor an alias of one"
            )
    for line, written, claimed in tier_step_claims(known):
        tier = alias.get(written, written)
        missing = tuple(step for step in claimed if step not in tier_table.get(tier, ()))
        if missing:
            claimed_text = ", ".join(missing)
            runs = ", ".join(tier_table[tier])
            problems.append(
                f'testplan.md:{line} gives tier "{written}" the steps {claimed_text}; '
                f"MODES runs {runs}"
            )
    return problems


def wiring() -> tuple[list[str], dict[str, tuple[str, str]], set[str]]:
    """Every disagreement between `make.py`'s step table and the testplan's rows:
    (problems, wired steps, scripts the testplan names)."""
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
    return problems, wired, documented


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    problems, wired, documented = wiring()
    tier_table = tiers()
    problems.extend(tier_problems(tier_table, aliases()))

    judging = sum(1 for _script, group in wired.values() if group == JUDGING_GROUP)
    if args.json:
        print(
            json.dumps(
                {
                    "gates": judging,
                    "wired": len(wired),
                    "documented": len(documented),
                    "tiers": len(tier_table),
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
            f"✅ 门禁可追溯（{judging} 个判定步骤全部在 testplan 中登记，{len(wired)} 个步骤接线齐全，"
            f"{len(tier_table)} 个档位的步骤集合可执行且与文档所述一致）"
        )
        return 0
    print(f"门禁可追溯性问题 {len(problems)} 处：")
    for problem in problems:
        print(f"  - {problem}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
