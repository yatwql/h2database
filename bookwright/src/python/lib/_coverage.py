#!/usr/bin/env python3
"""The coverage gate: measure the fast suite, then ratchet every file's number.

`make.py cover` dispatches here; the measuring and the judging live together so the
entry point stays a dispatcher. Nothing here imports `make`: the interpreter is
`sys.executable`, the toolchain directory is this file's parent's parent, and the book
root is the one the configuration in force names.

Two mechanisms with two jobs: a file the baseline already recorded may not fall below
its own number, and a file nobody recorded yet must clear the fixed per-file floor.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

from lib import _baseline, _errors, _fsutil, _num, _proc
from lib._lazy import config as _config

# The packaged default for `[toolchain] coverage_fail_under` (`lib/_defaults/base.json`):
# the floor of a book that does not opt into the packaged defaults. Declared here, beside
# the gate and the health view that both read it, so the number has one home in code.
COVERAGE_FLOOR_DEFAULT = 88
# The same for `[toolchain] coverage_min_per_file`: the per-file floor a file nobody
# recorded yet still has to clear.
COVERAGE_MIN_FILE_DEFAULT = 72
# How far a file may sit under its record before it counts as a regression: the same
# selection in two environments covers a slightly different set of lines (browser and
# pandoc versions differ), and a point or two of that is measurement noise.
COVERAGE_FILE_TOLERANCE_DEFAULT = 2.5

PY = sys.executable

# The directory the steps are launched from (`src/python`), one level above this file's
# own layer: the test suite sits beside it, not inside it.
TOOLS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def coverage_baseline_path() -> str:
    """Where the per-file coverage floor lives, per `base.json [baselines]`."""
    return _baseline.path_for("coverage")


def slow_tier(full: bool = False) -> bool:
    """Whether this run measures the slow tier too: `--full`, or `BOOK_SLOW=1`.

    One answer for one flag: the measured run's marker and the bound it is given are
    both larger for the slow tier, and two readers of the same variable drift apart.
    """
    return full or os.environ.get("BOOK_SLOW") == "1"


def coverage(
    *, full: bool = False, update_baseline: bool = False, timeout: float | None = None
) -> int:
    """Run the test suite under coverage and enforce the ratchet.

    The default measures the **fast** tier: that is the per-commit gate and the
    number the ratchet compares. ``full`` (``make cover --full``, or
    ``BOOK_SLOW=1``) also runs the slow tier, so the paths that need chromium or
    pandoc are measured for real instead of being reported as nobody's.

    ``timeout`` is the caller's wall-clock bound for the measured run, and the caller is
    the only place the bound is chosen: the fast half is the suite's own step and takes
    `[toolchain] test_timeout_s`, while a run that also measures the slow tier is one
    verification step and takes that layer's allowance (`make.py cover` passes either).
    Without a caller bound the run is unbounded; `make.py cover` always passes one.
    """
    if importlib.util.find_spec("coverage") is None:
        print("coverage is not installed: pip install coverage")
        return 2
    threshold = _config.THRESHOLDS.get("coverage_fail_under", COVERAGE_FLOOR_DEFAULT)
    slow = slow_tier(full)
    marker = [] if slow else ["-m", "tier_fast"]
    tests = os.path.normpath(os.path.join(TOOLS_DIR, "..", "test"))
    # pytest runs the same suite the gates run (it finishes); unittest discover
    # under coverage deadlocks on the threaded fixtures, which is how this gate
    # sat silent instead of reporting a number.
    inner = (
        ["-m", "pytest", "-q", *marker, tests]
        if importlib.util.find_spec("pytest")
        else ["-m", "unittest", "discover", "-s", tests, "-t", tests]
    )
    # The suite runs inside this process tree rather than under check_runner, so the
    # log directory it would otherwise share with a real build has to be handed over
    # explicitly: the slow tier renders PDFs, and its log lines and perf history are
    # writes into the book that the guard rightly refuses.
    # Start from an empty data file: `.coverage` accumulates across runs, and an entry
    # whose source no longer exists (the tree was renamed once) makes `coverage json`
    # refuse the whole file, so the per-file floor judges numbers it cannot read.
    subprocess.run(
        [PY, "-m", "coverage", "erase"],
        cwd=_config.TOOLCHAIN_ROOT,
        capture_output=True,
        check=False,
    )
    session_logs = tempfile.mkdtemp(prefix=f"{_config.app_name()}-cover-")
    env = dict(os.environ, BOOK_LOG_DIR=session_logs)
    try:
        run = _proc.run_in_own_group(
            # --branch: a line can run while its false path never does; the
            # ratchet is only meaningful when both are counted.
            [PY, "-m", "coverage", "run", "--branch", "--source=src/python", *inner],
            timeout=timeout,
            cwd=_config.TOOLCHAIN_ROOT,
            env=env,
        )
    except subprocess.TimeoutExpired:
        print(f"coverage run timed out after {timeout}s")
        return 2
    finally:
        shutil.rmtree(session_logs, ignore_errors=True)
    if run.returncode != 0:
        print(run.stdout[-2000:])
        print(run.stderr[-1000:])
        return run.returncode
    report = subprocess.run(
        [PY, "-m", "coverage", "report", "--skip-covered", f"--fail-under={threshold}"],
        cwd=_config.TOOLCHAIN_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    print(report.stdout)
    print(report.stderr.strip())
    print(
        f"coverage gate: {'fast + slow' if slow else 'fast'} tier, "
        f"threshold {threshold}% -> "
        f"{'PASS' if report.returncode == 0 else 'FAIL'}"
    )
    # Recording the baseline is a review action: the numbers it writes replace the
    # ones the floor would judge, so judging first would make recording impossible.
    thin = (
        []
        if update_baseline
        else thin_files(
            _config.THRESHOLDS.get("coverage_min_per_file", COVERAGE_MIN_FILE_DEFAULT),
            recorded_files(),
        )
    )
    if thin:
        for path, percent in thin:
            print(f"  FAIL {path} ({percent}% < per-file floor)")
        return 1
    drops, baseline = coverage_ratchet(update=update_baseline)
    if update_baseline:
        print(f"coverage baseline written: {baseline}")
    for path, before, now in drops:
        print(f"  FAIL {path} ({now}% < baseline {before}%)")
    if drops:
        print(
            "  per-file coverage dropped: restore the paths, or re-record with "
            "`make.py cover --update-baseline` after review"
        )
        return 1
    return report.returncode


def recorded_files() -> set[str]:
    """Paths the ratchet baseline already knows, so the fixed floor is not asked of them.

    Two mechanisms with two jobs: a recorded file may not drop below its own number,
    and a file nobody recorded yet (a new module) must clear the floor on its own.
    Applying the floor to both would demand 90% from modules whose remaining lines
    only a real browser or PDF run reaches -- a debt that cannot be paid by writing
    a unit test, and a gate that fails whatever anyone does.
    """
    path = coverage_baseline_path()
    if not os.path.exists(path):
        return set()  # a book that never recorded one has no ratchet yet
    try:
        payload = _fsutil.load_json(path) or {}
    except (OSError, ValueError, _errors.ToolError):
        return set()
    return set(payload.get("files") or {})


def thin_files(floor: float, recorded: set[str] | None = None) -> list[tuple[str, int]]:
    """Files below the per-file floor: a new module cannot be born untested.

    The whole-repo threshold can hide a 0%-covered file behind a large, well
    covered neighbour; this floor is what catches a module added without tests.
    A file the ratchet already recorded is judged there instead, by its own number.
    """
    known = recorded or set()
    try:
        raw = subprocess.run(
            [PY, "-m", "coverage", "json", "-o", "-"],
            cwd=_config.TOOLCHAIN_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        payload = json.loads(raw.stdout or "{}")
    except (OSError, ValueError):
        return []
    out: list[tuple[str, int]] = []
    for path, data in (payload.get("files") or {}).items():
        summary = data.get("summary") or {}
        statements = _num.as_int(summary.get("num_statements") or 0)
        if statements < 5:
            continue
        percent = _num.as_int(summary.get("percent_covered") or 0)
        if path not in known and percent < _num.as_float(floor):
            out.append((path, percent))
    return sorted(out, key=lambda item: item[1])


def _coverage_json() -> dict:
    """The coverage data of the last run, as the same JSON the gates read."""
    raw = subprocess.run(
        [PY, "-m", "coverage", "json", "-o", "-"],
        cwd=_config.TOOLCHAIN_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return json.loads(raw.stdout or "{}")
    except ValueError:
        return {}


def _percentages(payload: dict) -> dict[str, float]:
    """Per-file branch coverage, rounded the way the report prints it."""
    out: dict[str, float] = {}
    for path, data in (payload.get("files") or {}).items():
        summary = data.get("summary") or {}
        if _num.as_int(summary.get("num_statements") or 0) < 5:
            continue
        out[path] = round(_num.as_float(summary.get("percent_covered") or 0.0), 1)
    return out


def coverage_ratchet(*, update: bool = False) -> tuple[list[tuple[str, float, float]], str]:
    """Per-file coverage may not drop, whatever the global total says.

    A single global threshold lets a 200-statement module sit at 73% forever: the
    gap it leaves is invisible next to a well-covered neighbour. Recording every
    file's number makes each one ratchet on its own. Files below five statements
    are left out (a two-line module swings the percentage by tens of points).
    """
    path = coverage_baseline_path()
    current = _percentages(_coverage_json())
    if update:
        # the shared writer owns the envelope: an inventory that cannot say which gate
        # owns a file or when it was recorded is a file nobody can audit
        _baseline.save_at(
            path,
            {"files": dict(sorted(current.items()))},
            note="Per-file branch coverage of the fast tier. Only review raises these "
            "numbers; a drop fails `make.py cover`.",
            gate="coverage",
            kind="counts",
            keyed_by="source-path",
        )
        return [], path
    if not os.path.exists(path):
        return [], path
    try:
        recorded = (_fsutil.load_json(path) or {}).get("files") or {}
    except (OSError, ValueError):
        return [], path
    # the same selection in two environments covers a slightly different set of
    # lines (browser and pandoc versions differ), so a point or two is measurement
    # noise rather than a regression: `coverage_file_tolerance` is that band, and a
    # file may sit inside it without failing the gate
    tolerance = _num.as_float(
        _config.THRESHOLDS.get("coverage_file_tolerance"),
        COVERAGE_FILE_TOLERANCE_DEFAULT,
    )
    drops = [
        (name, _num.as_float(before), current[name])
        for name, before in sorted(recorded.items())
        if name in current and current[name] < float(before) - tolerance
    ]
    return drops, path
