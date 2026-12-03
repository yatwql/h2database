#!/usr/bin/env python3
"""Single entry point for the book toolchain.

Replaces the "remember the order of 20 scripts" workflow:

  python make.py check      # quality gates only (no artifacts written)
  python make.py build      # cover stats + merged markdown + HTML
  python make.py verify     # every audit against the current manuscript
  python make.py test       # unit tests (bookwright/tests)
  python make.py deliver    # build + PDF + EPUB (needs playwright/pandoc)
  python make.py doctor     # report optional tool availability

Options:
  --only NAME[,NAME]   run only the named steps
  --skip NAME[,NAME]   skip the named steps
  --timings            print the total wall time (per-step lines always print)
  --keep-going         run all steps, report failures at the end
"""

from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import _baseline, _config, _errors, _fsutil, _log, _num, _stages, fonts, metrics

STEP_TIMEOUT_SECONDS = 1800


TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))


def coverage_baseline_path() -> str:
    """Where the per-file coverage floor lives, per `base.json [baselines]`."""
    return _baseline.path_for("coverage")


def book_root() -> str:
    """The active book's root, resolved when asked.

    Not a module constant: an installed toolchain has no checkout to derive a book
    from, and --book is parsed after import.
    """
    return _config.current().root


PY = sys.executable
LOG = _log.get_logger("make")


def venv_python() -> str | None:
    """Path to the project interpreter (bookwright/.venv), None when absent."""
    for rel in ((".venv", "bin", "python"), (".venv", "Scripts", "python.exe")):
        candidate = os.path.normpath(os.path.join(book_root(), *rel))
        if os.path.exists(candidate):
            return candidate
    return None


def interpreter_problem(expected: str | None, executable: str) -> str | None:
    """Why `executable` may not run the toolchain, or None when it may.

    Pure: the caller supplies both paths, so the rule is testable without
    patching module globals that other suites import.
    """
    if expected is None or os.environ.get("BOOK_ALLOW_SYSTEM_PYTHON") == "1":
        return None
    if os.path.realpath(executable) == os.path.realpath(expected):
        return None
    return f"interpreter {executable} is not the project virtualenv ({expected})"


def enforce_venv(expected: str | None = None, executable: str | None = None) -> None:
    """Refuse to run the toolchain outside bookwright/.venv.

    The pins in requirements.txt decide which browser build, pypdf behaviour and
    lint rules apply. Running under a system interpreter silently swaps all three
    (a browser revision mismatch surfaces only at render time), so the entry
    point checks before it does any work.
    """
    expected = venv_python() if expected is None else expected
    executable = sys.executable if executable is None else executable
    if interpreter_problem(expected, executable) is None:
        return
    print("error: the book toolchain runs on the project virtualenv only", file=sys.stderr)
    print(f"       expected: {expected}", file=sys.stderr)
    print(f"       current : {executable}", file=sys.stderr)
    print(f"       run     : {expected} {os.path.join(TOOLS_DIR, 'make.py')} ...", file=sys.stderr)
    print("       override: BOOK_ALLOW_SYSTEM_PYTHON=1 (not for delivery)", file=sys.stderr)
    raise SystemExit(3)


def pinned_versions() -> dict[str, str]:
    """name -> version from requirements.txt (the dependency single source)."""
    pins: dict[str, str] = {}
    path = os.path.join(book_root(), "requirements.txt")
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return pins
    for line in lines:
        line = line.split("#", 1)[0].strip()
        if "==" in line:
            name, version = line.split("==", 1)
            pins[name.strip().lower().replace("_", "-")] = version.strip()
    return pins


def pin_drift() -> list[str]:
    """Installed distributions that disagree with requirements.txt."""
    from importlib import metadata

    drift: list[str] = []
    for name, want in pinned_versions().items():
        try:
            have = metadata.version(name)
        except metadata.PackageNotFoundError:
            drift.append(f"{name} missing (want {want})")
            continue
        if have != want:
            drift.append(f"{name} {have} (want {want})")
    return drift


# (name, script or None for builtin, extra args, group)
Step = tuple[str, str | None, tuple[str, ...], str]

# A step that hangs must fail fast enough for the operator to keep reading the
# report: gates are seconds, the suite is tens of seconds, so a bound with a
# wide margin still trips long before anyone gives up waiting. Both values are
# overridable in base.json [toolchain].
STEP_TIMEOUT_S = 900
TEST_TIMEOUT_S = 300
SLOW_STEPS = frozenset({"unittest", "coverage"})


def step_timeout(name: str) -> float:
    """Wall-clock bound for one step, in seconds (config first, default second)."""
    toolchain = _config.POLICY.get("toolchain") or {}
    key = "test_timeout_s" if name in SLOW_STEPS else "step_timeout_s"
    fallback = TEST_TIMEOUT_S if name in SLOW_STEPS else STEP_TIMEOUT_S
    try:
        return float(toolchain.get(key) or fallback)
    except (TypeError, ValueError):
        return float(fallback)


def _step_process(cmd: list[str], limit: float) -> subprocess.CompletedProcess:
    """Run one step in its own process group; raise TimeoutExpired when over.

    The group matters: a timed-out pytest leaves chromium and pandoc behind, and
    an orphan keeps burning CPU while the next run is judged slow for a reason
    nobody can see. Killing the group takes the grandchildren with it.
    """
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=book_root(),
        start_new_session=True,
    )
    try:
        stdout, stderr = proc.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError:
            proc.kill()
        proc.communicate()
        raise
    return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)


STEPS: list[Step] = [
    # ---- build ----
    ("cover_stats", "manuscript/cover.py", (), "build"),
    ("rebuild_merged", "render/merge.py", (), "build"),
    ("to_html", "render/to_html.py", (), "build"),
    ("archive", "manuscript/archive.py", ("--kind", "all"), "build"),
    # ---- verify ----
    ("architecture", "audit/check_architecture.py", (), "verify"),
    ("llm_policy", "audit/llm_policy.py", (), "verify"),
    ("gate_trace", "audit/gate_trace.py", (), "verify"),
    ("requirement_trace", "audit/requirement_trace.py", (), "verify"),
    ("versions", "audit/version_consistency.py", (), "verify"),
    ("typecheck", "audit/typecheck.py", (), "verify"),
    ("portability", "audit/portability.py", (), "verify"),
    ("test_redundancy", "audit/test_redundancy.py", (), "verify"),
    ("perf_baseline", "audit/perf_baseline.py", (), "verify"),
    ("config_schema", "audit/config_schema.py", (), "verify"),
    ("style_schema", "audit/style_schema.py", (), "verify"),
    ("file_length", "audit/file_length.py", (), "verify"),
    ("script_contract", "audit/script_contract.py", (), "verify"),
    ("traces", "audit/traces.py", (), "verify"),
    ("doc_drift", "audit/doc_drift.py", (), "verify"),
    ("doc_archive", "audit/doc_archive.py", (), "verify"),
    ("plan_coverage", "audit/plan_coverage.py", (), "verify"),
    ("stability", "audit/stability.py", (), "verify"),
    ("audit_links", "audit/links.py", (), "verify"),
    ("audit_ascii", "audit/diagrams.py", (), "verify"),
    ("audit_smart", "audit/smart.py", (), "verify"),
    ("captions", "audit/captions.py", (), "verify"),
    ("audit_figures", "audit/figures.py", (), "verify"),
    ("crossrefs", "audit/crossrefs.py", (), "verify"),
    ("audit_exercises", "audit/exercises.py", (), "verify"),
    ("figure_clusters", "audit/figure_clusters.py", (), "verify"),
    ("audit_index_xrefs", "audit/index_xrefs.py", (), "verify"),
    ("balance_check", "audit/balance.py", (), "verify"),
    ("claims", "audit/claims.py", (), "verify"),
    ("evidence", "audit/evidence.py", (), "verify"),
    ("comprehension", "audit/comprehension.py", ("--check",), "verify"),
    ("baselines", "manuscript/baselines.py", (), "report"),
    ("editorial", "audit/editorial.py", (), "verify"),
    ("source_refs", "audit/source_refs.py", (), "verify"),
    ("readability", "audit/readability.py", (), "verify"),
    ("style", "audit/style.py", (), "verify"),
    ("style_rules", "audit/style_rules.py", (), "verify"),
    ("content_depth", "audit/content_depth.py", (), "verify"),
    ("structure", "audit/structure.py", (), "verify"),
    ("content_volume", "audit/content_volume.py", (), "verify"),
    # ---- deliver ----
    ("to_pdf", "render/to_pdf.py", (), "deliver"),
    ("verify_pdf", "render/verify_pdf.py", ("--require-toc-links",), "deliver"),
    ("to_epub", "render/to_epub.py", (), "deliver"),
    ("verify_epub", "render/verify_epub.py", (), "deliver"),
    # reading-side check: it reads the summary `to_epub` writes, so it belongs in the
    # delivery after the artifact exists — in `check` it would judge last build's EPUB
    # or nothing at all. Absent tool or summary is a skip; only reported errors fail
    ("epub_check", "render/epubcheck.py", (), "deliver"),
    ("archive_release", "manuscript/archive.py", ("--kind", "all"), "deliver"),
    ("print_pdf", "render/print_pdf.py", ("--skip-html",), "print"),
    ("verify_print", "render/verify_pdf.py", ("--print", "--require-toc-links"), "print"),
]

GROUPS = {
    "build": ("cover_stats", "rebuild_merged", "to_html", "archive"),
    "verify": tuple(n for n, _s, _a, g in STEPS if g == "verify"),
    "deliver": ("to_pdf", "verify_pdf", "to_epub", "verify_epub", "archive_release"),
    # the print edition has its own PDF and its own typography: build it, then judge
    # it with the same rules (density, TOC links) the delivery edition is judged by
    "print": ("print_pdf", "verify_print"),
}
GROUPS["check"] = GROUPS["verify"]
GROUPS["test"] = ("unittest",)
GROUPS["cover"] = ("coverage",)
GROUPS["report"] = ("scorecard",)

OPTIONAL_TOOLS = {
    "pandoc": "render/to_epub.py",
    "playwright": "render/to_pdf.py",
    "pypdf": "to_pdf.py, pdf_toc_links.py, verify_pdf.py",
    "defusedxml": "verify_epub.py (XML parsing; required)",
    "pikepdf": "pdf_size.py (structure-only compression; optional)",
}


def _select(args: argparse.Namespace) -> list[Step]:
    if args.only:
        wanted = {n.strip() for n in args.only.split(",") if n.strip()}
    else:
        wanted = set(GROUPS[args.command])
    skip = {n.strip() for n in (args.skip or "").split(",") if n.strip()}
    if args.command == "test":
        return [("unittest", None, (), "test")]
    steps = [s for s in STEPS if s[0] in wanted and s[0] not in skip]
    unknown = wanted - {s[0] for s in STEPS}
    if unknown:
        raise SystemExit(f"error: unknown step(s): {sorted(unknown)}")
    return steps


def run_step(step: Step, stages: list[tuple[str, float]] | None = None) -> tuple[str, int, float]:
    """Execute one step; return (name, returncode, seconds).

    `stages` is an optional sink for the phase timings the step printed (`lib._stages`):
    they are named `<step>.<stage>`, printed here because the child's own stdout is
    captured, and handed to the caller so the run can record them beside its total.
    A failed step's phases are not offered: a half-run phase would judge as a slow one.
    """
    name, script, extra, _group = step
    started = time.perf_counter()
    if script is None:
        tests_dir = os.path.normpath(os.path.join(TOOLS_DIR, "..", "test"))
        # pytest finishes; `unittest discover` deadlocks on the threaded fixtures,
        # which is how the slow tier burned 1800s in CI before failing.
        if importlib.util.find_spec("pytest"):
            marker = [] if os.environ.get("BOOK_SLOW") == "1" else ["-m", "tier_fast"]
            # --durations keeps the costliest tests in the report: the operator
            # sees which one is slow instead of waiting for a wall clock to tell.
            cmd = [PY, "-m", "pytest", "-q", "--durations=10", *marker, tests_dir]
        else:
            cmd = [PY, "-m", "unittest", "discover", "-s", tests_dir, "-t", tests_dir]
    else:
        cmd = [PY, os.path.join(TOOLS_DIR, script), *extra]
    LOG.debug("run step %s: %s", name, " ".join(cmd))
    # a streamed start line is the difference between "nothing is happening" and
    # "to_pdf is running": the step's own output may only come at the end
    print(f"  .. {name}", flush=True)
    # A gate that deadlocks must fail the run, not hang it: without a bound the
    # whole command waits forever and no step ever reports.
    limit = step_timeout(name)
    try:
        proc = _step_process(cmd, limit)
    except subprocess.TimeoutExpired:
        elapsed = time.perf_counter() - started
        LOG.warning("step %s timed out after %ss", name, limit)
        print(f"  FAIL {name} (timeout after {limit:g}s)")
        return name, 124, elapsed
    elapsed = time.perf_counter() - started
    if proc.returncode != 0:
        LOG.warning("step %s failed rc=%s (%.2fs)", name, proc.returncode, elapsed)
        # unittest writes its failure blocks to stderr: keep both streams
        combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        for line in combined.splitlines()[-30:]:
            print(f"    {line}")
        print(f"  FAIL {name} (rc={proc.returncode})")
        return name, proc.returncode, elapsed
    for stage, seconds in _stages.parse(proc.stdout or ""):
        print(_stages.format_line(f"{name}.{stage}", seconds))
        if stages is not None:
            stages.append((f"{name}.{stage}", seconds))
    return name, proc.returncode, elapsed


def mutation(limit: int = 6, strict: bool = False) -> int:
    """Assertion-strength check: mutate a few rules, expect the tests to notice.

    Advisory by default, like the perf gate: a survivor may be an equivalent mutant
    (a default argument, a boundary the fixtures cannot express), and a gate that is
    red for reasons nobody must fix stops being read. `--mutation-strict` makes any
    survivor beyond the per-target tolerance a failure.
    """
    script = os.path.join(TOOLS_DIR, "mutation_smoke.py")
    proc = subprocess.run(
        [PY, script, "--all", "--limit", str(limit)],
        cwd=os.path.dirname(TOOLS_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr, file=sys.stderr)
        if not strict:
            print("  (advisory: inspect the survivors, or pass --mutation-strict)")
            return 0
    return proc.returncode


def doctor() -> int:
    print("=== toolchain doctor ===")
    print(f"  python      : {sys.version.split()[0]}")
    problems = 0
    expected = venv_python()
    on_venv = expected is not None and os.path.realpath(sys.executable) == os.path.realpath(
        expected
    )
    print(f"  interpreter : {sys.executable}")
    if on_venv:
        print("  venv        : ok")
    else:
        # Advisory only: `doctor` reports the environment, `enforce_venv` is what
        # refuses to run. A diagnostic must not fail the fixture books in tests.
        print(
            f"  venv        : DRIFT (expected the project virtualenv: {expected}"
            " — run scripts/bootstrap.sh)"
        )
    drift = pin_drift()
    print(f"  pins        : {'ok' if not drift else '; '.join(drift)}")
    for module, users in OPTIONAL_TOOLS.items():
        found = importlib.util.find_spec(module) is not None
        if module == "pandoc":
            found = shutil.which("pandoc") is not None
        status = "ok" if found else "MISSING"
        if not found:
            problems += 1
        print(f"  {module:<11} : {status:<7} (needed by {users})")
    # The font roles are resolved from the host plus this book's configuration, so the
    # effective stacks are part of "what will the next build look like".
    print(f"  font/screen : {fonts.sans_stack()}")
    print(f"  font/print  : {fonts.print_stack()}")
    print(f"  font/code   : {fonts.print_stack(tuple(fonts.DEFAULT_MONO), 'monospace')}")
    print(f"  manuscript  : {_config.MANUSCRIPT_DIR}")
    print(f"  artifacts   : {_config.DIST_DIR}")
    missing = _config.missing_files()
    if missing:
        problems += 1
        print(f"  chapter gap : {', '.join(missing)}")
    return 0 if problems == 0 else 1


def report(extra: list[str] | None = None) -> int:
    """Six-dimension release scorecard; `report health` shows the debt readings."""
    extra = extra or []
    script = "health.py" if extra[:1] == ["health"] else "scorecard.py"
    if script == "health.py":
        extra = extra[1:]
    proc = subprocess.run(
        [PY, os.path.join(TOOLS_DIR, "audit", script), *extra],
        cwd=os.path.dirname(book_root()),
        check=False,
    )
    return proc.returncode


def _run_tool(script: str, extra: list[str] | None = None) -> int:
    """Run one tool with the caller's arguments; its exit code is the answer."""
    proc = subprocess.run(
        [PY, os.path.join(TOOLS_DIR, script), *(extra or [])],
        cwd=os.path.dirname(book_root()),
        check=False,
    )
    return proc.returncode


def compare(extra: list[str] | None = None) -> int:
    """Quality comparison against a snapshot: print it, then save markdown + JSON.

    The measurement lives in `audit/compare.py` (a reader: it prints and decides
    nothing); saving the report is this layer's job, into `[reports].dir`.
    """
    import importlib.util

    path = os.path.join(TOOLS_DIR, "audit", "compare.py")
    spec = importlib.util.spec_from_file_location("_compare", path)
    if spec is None or spec.loader is None:  # pragma: no cover - readable file
        print(f"cannot load {path}")
        return 1
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    parser = argparse.ArgumentParser()
    parser.add_argument("--manuscript", metavar="SNAPSHOT")
    parser.add_argument("--artifacts", metavar="SNAPSHOT")
    args = parser.parse_args(extra or [])

    old_manuscript = (
        module.snapshot_root(args.manuscript, "manuscript")
        if args.manuscript
        else module._newest("manuscript")
    )
    old_artifacts = (
        module.snapshot_root(args.artifacts, "artifacts")
        if args.artifacts
        else module._newest("artifacts")
    )
    old = module.measure_side(old_manuscript, old_artifacts)
    new = module.measure_side(_config.MANUSCRIPT_DIR, _config.DIST_DIR)
    label = args.manuscript or os.path.basename(os.path.dirname(old_manuscript))
    text = module.report(old, new, {"old": label})
    print(text)

    folder = os.path.join(
        _config.BOOK_ROOT, (_config.BASE_POLICY.get("reports") or {}).get("dir", "test-reports")
    )
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as exc:
        print(f"\n报告未保存：{exc}", file=sys.stderr)
        return 1
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    target = os.path.join(folder, f"compare-{label}-{stamp}.md")
    _fsutil.write_text(target, text)
    metrics.dump(
        {"labels": {"old": label}, "old": old, "new": new}, os.path.splitext(target)[0] + ".json"
    )
    print(f"\n报告已保存：{os.path.relpath(target, _config.BOOK_ROOT)}")
    return 0


def coverage(*, full: bool = False, update_baseline: bool = False) -> int:
    """Run the test suite under coverage and enforce the ratchet.

    The default measures the **fast** tier: that is the per-commit gate and the
    number the ratchet compares. ``full`` (``make cover --full``, or
    ``BOOK_SLOW=1``) also runs the slow tier, so the paths that need chromium or
    pandoc are measured for real instead of being reported as nobody's.
    """
    if importlib.util.find_spec("coverage") is None:
        print("coverage is not installed: pip install coverage")
        return 2
    threshold = _config.THRESHOLDS.get("coverage_fail_under", 0)
    slow = full or os.environ.get("BOOK_SLOW") == "1"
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
        cwd=os.path.dirname(book_root()),
        capture_output=True,
        check=False,
    )
    session_logs = tempfile.mkdtemp(prefix=f"{_config.app_name()}-cover-")
    env = dict(os.environ, BOOK_LOG_DIR=session_logs)
    try:
        run = subprocess.run(
            # --branch: a line can run while its false path never does; the
            # ratchet is only meaningful when both are counted.
            [PY, "-m", "coverage", "run", "--branch", "--source=bookwright/src/python", *inner],
            cwd=os.path.dirname(book_root()),
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=STEP_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        print("coverage run timed out after 1800s")
        return 2
    finally:
        shutil.rmtree(session_logs, ignore_errors=True)
    if run.returncode != 0:
        print(run.stdout[-2000:])
        print(run.stderr[-1000:])
        return run.returncode
    report = subprocess.run(
        [PY, "-m", "coverage", "report", "--skip-covered", f"--fail-under={threshold}"],
        cwd=os.path.dirname(book_root()),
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
        else thin_files(_config.THRESHOLDS.get("coverage_min_per_file", 60), recorded_files())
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
            cwd=os.path.dirname(book_root()),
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
        cwd=os.path.dirname(book_root()),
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
    drops = [
        (name, _num.as_float(before), current[name])
        for name, before in sorted(recorded.items())
        if name in current and current[name] < float(before)
    ]
    return drops, path


def _missing_book_toml() -> str:
    """The selected book root when it holds no ``data/book/book.toml``.

    An explicit book has to fail before a single step runs: the steps are child
    processes, and each would otherwise report the same missing file as its own
    traceback. One message and status 2 is the contract every entry follows.
    """
    if not os.environ.get("BOOK_ROOT"):
        return ""
    root = os.path.abspath(os.environ["BOOK_ROOT"])
    expected = os.path.join(root, "data", "book", "book.toml")
    return "" if os.path.isfile(expected) else root


def _edition_error() -> str:
    """The message when ``--edition`` names a version the book does not declare.

    Same contract as a missing book.toml: one message and status 2 before any step
    runs, rather than the same complaint repeated by every child process.
    """
    edition = os.environ.get("BOOK_EDITION")
    if not edition:
        return ""
    try:
        _config.Config(os.environ.get("BOOK_ROOT") or None, edition)
    except _config.ConfigError as exc:
        return str(exc)
    return ""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "command",
        choices=[
            "check",
            "build",
            "verify",
            "test",
            "cover",
            "report",
            "compare",
            "draft",
            "deliver",
            "print",
            "doctor",
            "mutation",
            "ledger",
        ],
    )
    parser.add_argument("--only", help="comma-separated step names")
    parser.add_argument("--skip", help="comma-separated step names to skip")
    parser.add_argument(
        "--timings",
        action="store_true",
        help="print the total wall time; per-step lines always print",
    )
    parser.add_argument(
        "--keep-going", action="store_true", help="run every step even after a failure"
    )
    parser.add_argument(
        "--full", action="store_true", help="also run the slow suite (chromium/pandoc)"
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="re-record the per-file coverage baseline (review first)",
    )
    parser.add_argument(
        "--book",
        default="",
        help="book root for every step (default: BOOK_ROOT, then the "
        "nearest ancestor holding data/book/book.toml)",
    )
    parser.add_argument("--edition", default="", help="manuscript edition for every step")
    parser.add_argument(
        "--no-font-merge",
        action="store_true",
        help="skip this run's font weld (about a minute per artifact, 31%% of its size)",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="write the delivery into dist/preview/, outside the artifact gates",
    )
    parser.add_argument(
        "--mutation-limit", type=int, default=6, help="mutations per module for `make.py mutation`"
    )
    parser.add_argument(
        "--mutation-strict",
        action="store_true",
        help="let `make.py mutation` fail on an unexpected survivor",
    )
    return parser


def _apply_selection(args) -> None:
    """Put the selection in the environment: the steps are separate processes."""
    if args.book:
        os.environ["BOOK_ROOT"] = os.path.abspath(args.book)
    if args.edition:
        os.environ["BOOK_EDITION"] = args.edition


def _selection_errors(args) -> int:
    """Validate an explicit selection; 0 when it is fine, else the exit status."""
    missing = _missing_book_toml()
    if missing:
        print(f"error: 没找到 book.toml，试过 {missing}", file=sys.stderr)
        return 2
    edition_error = _edition_error()
    if edition_error:
        print(f"error: {edition_error}", file=sys.stderr)
        return 2
    if args.book:
        # this module bound a book at import; an explicit --book rebinds it so the
        # parent reads the same book its child steps do
        _config.reset(
            _config.Config(os.environ["BOOK_ROOT"], os.environ.get("BOOK_EDITION") or None)
        )
    return 0


DELIVERY_GROUPS = ("deliver", "print")
STALE_BUILD = ("cover_stats", "rebuild_merged", "to_html")


def stale_build_steps() -> tuple[str, ...]:
    """The build a delivery run repeats because the manuscript moved since `dist/` was written.

    `deliver` renders from `dist/`, and the manuscript is what it renders — the cover is
    manuscript text. An edit made after the last build would otherwise be delivered as the
    previous text, so the build steps run first. The declared groups keep their names: the
    manuals quote them, and this only prepends what the delivery depends on.
    """
    merged, html = _config.merged_md(), _config.merged_html()
    if not os.path.exists(merged) or not os.path.exists(html):
        return STALE_BUILD
    built = min(os.path.getmtime(merged), os.path.getmtime(html))
    for path in _config.all_manuscript_files():
        if os.path.exists(path) and os.path.getmtime(path) > built:
            return STALE_BUILD
    return ()


def _with_stale_build(steps: list[Step], command: str, only: bool) -> list[Step]:
    """Prepend the stale build steps to a delivery run (never to an explicit --only)."""
    if command not in DELIVERY_GROUPS or only:
        return steps
    stale = set(stale_build_steps())
    if not stale:
        return steps
    chosen = {step[0] for step in steps}
    prefix = [step for step in STEPS if step[0] in stale and step[0] not in chosen]
    if prefix:
        print("前一步没跑：手稿比 dist/ 新，先重建合并稿与 HTML")
    return prefix + steps


def _record_delivery(
    command: str,
    timed: list[tuple[str, float]],
    total: float,
    stages: list[tuple[str, float]] | None = None,
) -> None:
    """Put a delivery run's step timings in the perf window.

    The gate steps have been measured since the perf gate existed; the delivery ones
    were not, so a change that doubled `to_pdf` (the font weld) was invisible to it.
    Names carry the command (`deliver.to_pdf`) because the same step runs in both
    `deliver` and `print` with different costs.

    `stages` are the phases inside those steps (`to_pdf.render-parts`), recorded in the
    same call: a step total says how slow the run was, the phases say which one moved.
    """
    if command not in DELIVERY_GROUPS or not (timed or stages):
        return
    from lib import _perfhistory  # noqa: PLC0415 - only a delivery run pays for it

    measured = list(timed) + list(stages or ())
    _perfhistory.record(
        command,
        total,
        [{"step": f"{command}.{name}", "seconds": round(seconds, 2)} for name, seconds in measured],
    )


def _clear_preview() -> None:
    """Drop the previous preview before writing a new one.

    A preview is regenerated whole every time, and nothing ages the directory out (the
    archive has a retention window, `dist/preview` had none): two days of previews left
    15 MB behind. Clearing it is what keeps "preview" meaning "the last one".
    """
    folder = os.path.join(book_root(), "dist", "preview")
    if not os.path.isdir(folder):
        return
    try:
        shutil.rmtree(folder)
    except OSError:  # a preview nobody can delete is not worth failing a build over
        pass


def _apply_run_switches(args) -> None:
    """Per-run switches that must reach the child steps as environment.

    Both are one-run decisions: the weld trades a minute for 31% of the file, and a
    preview writes outside `dist/` so the artifact gates never see it.
    """
    if getattr(args, "no_font_merge", False):
        os.environ["BOOK_PDF_FONT_MERGE"] = "0"
        print("  font weld: off for this run")
    if getattr(args, "preview", False):
        os.environ["BOOK_DIST_SUBDIR"] = "preview"
        _clear_preview()
        print("  writing to dist/preview/ (outside the artifact gates)")


def _run_steps(args) -> int:
    """Walk the selected steps, honouring --keep-going and --timings."""
    if args.full:
        os.environ["BOOK_SLOW"] = "1"
    _apply_run_switches(args)
    steps = _with_stale_build(_select(args), args.command, bool(args.only))
    if not steps:
        print("nothing to do")
        return 0

    failures: list[str] = []
    timed: list[tuple[str, float]] = []
    stages: list[tuple[str, float]] = []
    total = 0.0
    LOG.info("make %s start (%d step(s), pid=%d)", args.command, len(steps), os.getpid())
    print(f"=== make {args.command}: {len(steps)} step(s) ===")
    for step in steps:
        step_stages: list[tuple[str, float]] = []
        name, code, elapsed = run_step(step, step_stages)
        total += elapsed
        timed.append((name, elapsed))
        if code != 0:
            failures.append(name)
            if not args.keep_going:
                break
        else:
            stages.extend(step_stages)
            LOG.info("step %s ok (%.2fs)", name, elapsed)
            # Always: a step that starts and never reports finishing reads as a hang.
            # The caller (TUI, CI, a person) uses this line as the completion signal.
            print(f"  ok   {name} ({elapsed:.2f}s)")

    _record_delivery(args.command, timed, total, stages)
    if args.timings:
        print(f"  total {total:.2f}s")
    if failures:
        LOG.error("make %s failed: %s", args.command, ", ".join(failures))
        print(f"FAILED: {', '.join(failures)}")
        return 1
    LOG.info("make %s done in %.2fs", args.command, total)
    print("OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    # Line-buffered stdout even when piped: a caller (the TUI, CI) reads these lines as
    # progress, and a block-buffered pipe delivered every `ok` line at exit — which read
    # as "HTML never finished" while the HTML had finished in 0.14s.
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(line_buffering=True)
    parser = _parser()
    # `report` forwards its own flags, so it is parsed leniently
    forward: list[str] = []
    if argv and argv[0] in ("report", "compare", "draft", "ledger"):
        args, forward = parser.parse_known_args(argv)
    else:
        args = parser.parse_args(argv)

    _apply_selection(args)
    if args.command == "doctor":
        return doctor()
    invalid = _selection_errors(args)
    if invalid:
        return invalid

    if args.command == "cover":
        return coverage(full=args.full, update_baseline=args.update_baseline)
    if args.command == "mutation":
        return mutation(limit=args.mutation_limit, strict=args.mutation_strict)
    if args.command == "report":
        return report(forward)
    if args.command == "compare":
        return compare(forward)
    if args.command == "draft":
        return _run_tool("core/draft_paragraph.py", forward)
    if args.command == "ledger":
        # writing a management document is an edit, not a gate step: it stays out of
        # `check`, and it goes through core because audit may not write docs
        return _run_tool("core/ledger.py", forward)
    return _run_steps(args)


if __name__ == "__main__":
    enforce_venv()
    sys.exit(_errors.run(main, sys.argv[1:]))
