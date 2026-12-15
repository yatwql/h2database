#!/usr/bin/env python3
"""The coverage gate: measure the fast suite, then ratchet every file's number.

`make.py cover` dispatches here; the measuring and the judging live together so the
entry point stays a dispatcher. Nothing here imports `make`: the interpreter is
`sys.executable`, the toolchain directory is this file's parent's parent, and the book
root is the one the configuration in force names.

Two mechanisms with two jobs: a file the baseline already recorded may not fall below
its own number, and a file nobody recorded yet must clear the fixed per-file floor.

Both mechanisms can be narrowed to the files a change set touched (`--only`, `--changed`):
the measured run stays the whole fast suite, because a per-file number measured from a
slice of the suite is not a number — the selection decides what gets *judged*, not what
gets *measured*.

The measured run is split across xdist workers by the same rule `tests` uses, and each
worker writes a parallel data file; the gate combines them before it reads a number, so
splitting the suite changes the wall clock and not the measurement.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Any

from lib import _baseline, _changes, _errors, _fsutil, _num, _parallel, _proc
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

# The source tree the measured run counts: one value for the serial command and for the
# collector each xdist worker starts.
COVERAGE_SOURCE = "src/python"
# The module a pytest worker loads as a plugin (`PYTEST_PLUGINS`), and the variable that
# marks a measured run's workers: the worker starts a collector only with both and
# clears the mark so the tests it runs do not start one in the processes they spawn.
COVERAGE_PLUGIN = "lib._coverage"
COVER_AUTOSTART_ENV = "BOOK_COVER_AUTOSTART"

PY = sys.executable

# The directory the steps are launched from (`src/python`), one level above this file's
# own layer: the test suite sits beside it, not inside it.
TOOLS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Coverage data names paths relative to the tree the measured run starts in; keep that
# spelling independent of whichever book a caller happens to have active.
_TOOLCHAIN_ROOT = os.path.dirname(os.path.dirname(TOOLS_DIR))


def coverage_baseline_path() -> str:
    """Where the per-file coverage floor lives, per `base.json [baselines]`."""
    return _baseline.path_for("coverage")


def coverage_data_file() -> str:
    """The base data file the gate's reports read (`COVERAGE_FILE` or `.coverage`).

    Absolute, so it does not follow a test that changes the working directory, and the
    same variable the coverage commands of the measured run honour.
    """
    configured = os.environ.get("COVERAGE_FILE") or ".coverage"
    if not os.path.isabs(configured):
        configured = os.path.join(_TOOLCHAIN_ROOT, configured)
    return os.path.normpath(configured)


def coverage_workers() -> int:
    """Processes the measured suite may be split across; 1 means the serial run.

    The same decision `check_runner.tests_command` applies to the `tests` step: the
    `test_workers` knob (or `BOOK_TEST_WORKERS` for one run) through
    `lib/_parallel.test_workers`, and only when pytest and xdist are installed.
    """
    if importlib.util.find_spec("pytest") is None:
        return 1
    if importlib.util.find_spec("xdist") is None:
        return 1
    setting = os.environ.get("BOOK_TEST_WORKERS") or _config.THRESHOLDS.get("test_workers", 0)
    return _parallel.test_workers(setting)


def parallel_data_env(env: dict[str, str]) -> dict[str, str]:
    """Mark `env` so xdist workers load this module as a plugin and collect coverage.

    The worker imports the plugin by name (`PYTEST_PLUGINS`) from the measured run's
    child, so the toolchain's `src/python` is made importable there too; both entries
    are added to whatever the caller's environment already carries for that variable.
    """
    plugins = [name.strip() for name in env.get("PYTEST_PLUGINS", "").split(",") if name.strip()]
    if COVERAGE_PLUGIN not in plugins:
        plugins.append(COVERAGE_PLUGIN)
    env["PYTEST_PLUGINS"] = ",".join(plugins)
    paths = [part for part in env.get("PYTHONPATH", "").split(os.pathsep) if part]
    if TOOLS_DIR not in paths:
        paths.insert(0, TOOLS_DIR)
    env["PYTHONPATH"] = os.pathsep.join(paths)
    env[COVER_AUTOSTART_ENV] = "1"
    return env


def combine_parallel_data(data_file: str) -> None:
    """Fold the parallel data files beside `data_file` into it."""
    from coverage import Coverage

    Coverage(data_file=data_file).combine()


# The collector a pytest worker started in `pytest_configure`, saved at session end.
_WORKER_COVERAGE: Any = None


def pytest_configure(config) -> None:
    """Start coverage inside an xdist worker when this is a measured run.

    `coverage run` measures the process it starts, and xdist runs every test in a
    worker process of its own: without a collector there the measured run would see only
    the controller. The worker writes a parallel data file the gate combines before it
    reads a number; unmarked sessions and the controller process do nothing.
    """
    global _WORKER_COVERAGE
    if os.environ.get("PYTEST_XDIST_WORKER") is None:
        return
    if os.environ.get(COVER_AUTOSTART_ENV) != "1":
        return
    import coverage

    collector = coverage.Coverage(
        branch=True,
        source=[COVERAGE_SOURCE],
        data_file=coverage_data_file(),
        data_suffix=True,
    )
    collector.start()
    _WORKER_COVERAGE = collector
    os.environ.pop(COVER_AUTOSTART_ENV, None)


def pytest_sessionfinish(session, exitstatus) -> None:
    """Stop the worker's collector and write its parallel data file."""
    global _WORKER_COVERAGE
    if _WORKER_COVERAGE is None:
        return
    _WORKER_COVERAGE.stop()
    _WORKER_COVERAGE.save()
    _WORKER_COVERAGE = None


def slow_tier(full: bool = False) -> bool:
    """Whether this run measures the slow tier too: `--full`, or `BOOK_SLOW=1`.

    One answer for one flag: the measured run's marker and the bound it is given are
    both larger for the slow tier, and two readers of the same variable drift apart.
    """
    return full or os.environ.get("BOOK_SLOW") == "1"


def coverage(
    *,
    full: bool = False,
    update_baseline: bool = False,
    timeout: float | None = None,
    judge: str = "",
    changed: bool = False,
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

    ``judge`` and ``changed`` narrow what the two per-file mechanisms look at (an
    explicit list of paths, or the `src/python` files the change set touches); the
    measured run itself is unchanged. A change set with no source file in it is
    nothing to judge, so the run stops before measuring and says so.
    """
    if importlib.util.find_spec("coverage") is None:
        print("coverage is not installed: pip install coverage")
        return 2
    narrowed = judged_keys(judge, changed)
    if narrowed is not None and not narrowed:
        print("coverage: 改动集里没有 src/python 下的文件，不跑覆盖率（没有可判的文件）")
        return 0
    if update_baseline and narrowed is not None:
        # a baseline is a snapshot of the whole tree; a narrowed write would silently
        # drop every file the selection did not name
        print("  --only/--changed 只收窄判定；重记基线写全树，这次收窄被忽略")
        narrowed = None
    threshold = _config.THRESHOLDS.get("coverage_fail_under", COVERAGE_FLOOR_DEFAULT)
    slow = slow_tier(full)
    tier = "fast + slow" if slow else "fast"
    marker = [] if slow else ["-m", "tier_fast"]
    tests = os.path.normpath(os.path.join(TOOLS_DIR, "..", "test"))
    # pytest runs the same suite the gates run (it finishes); unittest discover
    # under coverage deadlocks on the threaded fixtures, which is how this gate
    # sat silent instead of reporting a number.
    workers = coverage_workers()
    split = workers > 1
    workers_argv = ["-n", str(workers), "--dist", "loadfile"] if split else []
    inner = (
        ["-m", "pytest", "-q", *workers_argv, *marker, tests]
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
        cwd=_TOOLCHAIN_ROOT,
        capture_output=True,
        check=False,
    )
    session_logs = tempfile.mkdtemp(prefix=f"{_config.app_name()}-cover-")
    env = dict(os.environ, BOOK_LOG_DIR=session_logs)
    command = [PY, "-m", "coverage", "run", "--branch", f"--source={COVERAGE_SOURCE}"]
    if split:
        # each worker writes its own data file into this run's own directory, so a
        # leftover file from another run cannot leak into the merged numbers
        command.append("--parallel-mode")
        env["COVERAGE_FILE"] = os.path.join(session_logs, ".coverage")
        parallel_data_env(env)
    try:
        try:
            run = _proc.run_in_own_group(
                # --branch: a line can run while its false path never does; the
                # ratchet is only meaningful when both are counted.
                [*command, *inner],
                timeout=timeout,
                cwd=_TOOLCHAIN_ROOT,
                env=env,
            )
        except subprocess.TimeoutExpired:
            print(f"coverage run timed out after {timeout}s")
            return 2
        if run.returncode != 0:
            print(run.stdout[-2000:])
            print(run.stderr[-1000:])
            return run.returncode
        if split:
            combine_parallel_data(env["COVERAGE_FILE"])
            if os.path.exists(env["COVERAGE_FILE"]):
                shutil.copyfile(env["COVERAGE_FILE"], coverage_data_file())
    finally:
        shutil.rmtree(session_logs, ignore_errors=True)
    report = subprocess.run(
        [PY, "-m", "coverage", "report", "--skip-covered", f"--fail-under={threshold}"],
        cwd=_TOOLCHAIN_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    print(report.stdout)
    print(report.stderr.strip())
    print(
        f"coverage gate: {tier} tier, "
        f"threshold {threshold}% -> "
        f"{'PASS' if report.returncode == 0 else 'FAIL'}"
    )
    if split:
        print(f"  measured across {workers} workers, parallel coverage data combined")
    if narrowed is not None:
        print(
            f"  judging {len(narrowed)} file(s) of this change set "
            "(per-file floor and ratchet only; the measurement is the whole fast suite)"
        )
    # Recording the baseline is a review action: the numbers it writes replace the
    # ones the floor would judge, so judging first would make recording impossible.
    thin = (
        []
        if update_baseline
        else thin_files(
            _config.THRESHOLDS.get("coverage_min_per_file", COVERAGE_MIN_FILE_DEFAULT),
            recorded_files(),
            narrowed,
        )
    )
    if thin:
        for path, percent in thin:
            print(f"  FAIL {path} ({percent}% < per-file floor)")
        return 1
    drops, baseline = coverage_ratchet(update=update_baseline, judged=narrowed, tier=tier)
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


def source_key(path: str) -> str:
    """One path as the coverage data names it: relative to the toolchain directory.

    Three spellings are in use and all three have to work: the absolute path a caller
    happens to hold, the report's own `src/python/...` (what the baseline file lists),
    and the checkout-relative path `git diff` prints. A relative name is read against
    the trees in that order, and a name none of them holds is read as a coverage key —
    a file that no longer exists keeps its spelling and matches nothing.
    """
    if os.path.isabs(path):
        return os.path.relpath(path, _TOOLCHAIN_ROOT).replace(os.sep, "/")
    for base in (_TOOLCHAIN_ROOT, _changes.repo_root(), os.getcwd()):
        candidate = os.path.join(base, path)
        if os.path.exists(candidate):
            return os.path.relpath(candidate, _TOOLCHAIN_ROOT).replace(os.sep, "/")
    return path.replace(os.sep, "/")


def changed_sources() -> set[str]:
    """The toolchain's `*.py` files this change set touches, as coverage keys.

    The same set `check_runner.auto_mode` classifies: the working tree plus the commits
    an upstream has not seen yet. At push time the tree is clean and the change set is
    only the pushed range, so the working tree alone would name nothing.
    """
    root = _changes.repo_root()
    tools = os.path.relpath(TOOLS_DIR, root).replace(os.sep, "/") + "/"
    return {
        os.path.relpath(os.path.join(root, path), _TOOLCHAIN_ROOT).replace(os.sep, "/")
        for path in [*_changes.pushed_files(), *_changes.changed_files()]
        if path.startswith(tools) and path.endswith(".py")
    }


def judged_keys(judge: str = "", changed: bool = False) -> set[str] | None:
    """The files a narrowed run judges, or `None` when it judges the whole tree.

    Two ways to name the same thing (`--only` text, comma separated, or the change set)
    resolve to one set here, so the floor and the ratchet cannot end up judging different
    selections of the same run.
    """
    names = [name.strip() for name in judge.split(",") if name.strip()]
    if not names and not changed:
        return None
    keys = {source_key(name) for name in names}
    if changed:
        keys |= changed_sources()
    return keys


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


def thin_files(
    floor: float, recorded: set[str] | None = None, judged: set[str] | None = None
) -> list[tuple[str, int]]:
    """Files below the per-file floor: a new module cannot be born untested.

    The whole-repo threshold can hide a 0%-covered file behind a large, well
    covered neighbour; this floor is what catches a module added without tests.
    A file the ratchet already recorded is judged there instead, by its own number.
    `judged` narrows the question to a change set: a file nobody named is not
    judged at all, which is what makes the gate affordable at push time.
    """
    known = recorded or set()
    try:
        raw = subprocess.run(
            [PY, "-m", "coverage", "json", "-o", "-"],
            cwd=_TOOLCHAIN_ROOT,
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
        if judged is not None and path not in judged:
            continue
        percent = _num.as_int(summary.get("percent_covered") or 0)
        if path not in known and percent < _num.as_float(floor):
            out.append((path, percent))
    return sorted(out, key=lambda item: item[1])


def _coverage_json() -> dict:
    """The coverage data of the last run, as the same JSON the gates read."""
    raw = subprocess.run(
        [PY, "-m", "coverage", "json", "-o", "-"],
        cwd=_TOOLCHAIN_ROOT,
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


def coverage_ratchet(
    *, update: bool = False, judged: set[str] | None = None, tier: str = "fast"
) -> tuple[list[tuple[str, float, float]], str]:
    """Per-file coverage may not drop, whatever the global total says.

    A single global threshold lets a 200-statement module sit at 73% forever: the
    gap it leaves is invisible next to a well-covered neighbour. Recording every
    file's number makes each one ratchet on its own. Files below five statements
    are left out (a two-line module swings the percentage by tens of points).

    `tier` is the tier this run measured, and it is written into the note: a baseline
    recorded from `--full` and compared against the fast tier fails every number the
    slow tier covered, so the record has to say which one it is.
    """
    path = coverage_baseline_path()
    current = _percentages(_coverage_json())
    if update:
        # the shared writer owns the envelope: an inventory that cannot say which gate
        # owns a file or when it was recorded is a file nobody can audit
        _baseline.save_at(
            path,
            {"files": dict(sorted(current.items()))},
            note=f"Per-file branch coverage of the {tier} tier. Only review raises these "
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
        if name in current
        and (judged is None or name in judged)
        and current[name] < float(before) - tolerance
    ]
    return drops, path
