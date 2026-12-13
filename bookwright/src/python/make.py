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
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import _config, _errors, _fsutil, _log, _proc, _stages, fonts, metrics

# The coverage gate measures and ratchets in its own module; the names stay
# importable from here, so `make.coverage()` and the `cover` step keep working.
from lib._coverage import (  # noqa: F401 - re-exported entry points
    coverage,
    coverage_baseline_path,
    coverage_ratchet,
    recorded_files,
    slow_tier,
    thin_files,
)

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))


def book_root() -> str:
    """The active book's root, resolved when asked.

    Not a module constant: an installed toolchain has no checkout to derive a book
    from, and --book is parsed after import.
    """
    return _config.current().root


PY = sys.executable
LOG = _log.get_logger("make")


def venv_python() -> str | None:
    """Path to the project interpreter (bookwright/.venv), None when absent.

    The virtualenv belongs to the toolchain, not to a book: `book_root()` is the book
    being built, so resolving `.venv` against it looked under `books/<id>/` and never
    found the interpreter that is actually running.
    """
    for rel in ((".venv", "bin", "python"), (".venv", "Scripts", "python.exe")):
        candidate = os.path.normpath(os.path.join(_config.TOOLCHAIN_ROOT, *rel))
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
    # The requirements belong to the toolchain tree, not to the book it serves.
    path = os.path.join(_config.TOOLCHAIN_ROOT, "requirements.txt")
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
# overridable in base.json [toolchain], and each equals the packaged default a book
# that does not opt into `[book] defaults` would otherwise get — one meaning, one key,
# one declared fallback. The verification runner above (`check_runner.py`) has its own,
# wider allowance per step; that is a different boundary and lives there.
STEP_TIMEOUT_S = 900
TEST_TIMEOUT_S = 300
# The steps that run the whole suite: they get the suite's bound, not a gate's.
SLOW_STEPS = frozenset({"unittest", "coverage"})


def step_timeout(name: str) -> float:
    """Wall-clock bound for one step, in seconds (config first, declared fallback second)."""
    toolchain = _config.POLICY.get("toolchain") or {}
    key = "test_timeout_s" if name in SLOW_STEPS else "step_timeout_s"
    fallback = TEST_TIMEOUT_S if name in SLOW_STEPS else STEP_TIMEOUT_S
    try:
        return float(toolchain.get(key) or fallback)
    except (TypeError, ValueError):
        return float(fallback)


def coverage_timeout(full: bool) -> float:
    """Wall-clock bound for one measured coverage run.

    The fast half is the suite's own step, so it takes the suite's key. A `--full` run
    also measures the slow tier — measured on this book, ~98 s fast under coverage plus
    ~137 s slow — which that key never covered: the whole run is then one verification
    step, and `check_runner.py` already declares the allowance for a step. Taking that
    number keeps one meaning to one value instead of a second literal here.
    """
    if not slow_tier(full):
        return step_timeout("coverage")
    from check_runner import DEFAULT_STEP_TIMEOUT_S  # noqa: PLC0415 - only a full run needs it

    return DEFAULT_STEP_TIMEOUT_S


def _step_process(cmd: list[str], limit: float) -> subprocess.CompletedProcess:
    """Run one step in its own process group; raise TimeoutExpired when over.

    The group matters: a timed-out pytest leaves chromium and pandoc behind, and an
    orphan keeps burning CPU while the next run is judged slow for a reason nobody can
    see. `lib/_proc.run_in_own_group` is where the group is started and killed.
    """
    return _proc.run_in_own_group(cmd, timeout=limit, cwd=book_root())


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
    ("book_layout", "audit/book_layout.py", (), "verify"),
    ("requirement_trace", "audit/requirement_trace.py", (), "verify"),
    ("content_contract", "audit/content_contract.py", (), "verify"),
    ("figure_assets", "manuscript/diagram_assets.py", ("--gate",), "verify"),
    ("asset_orphans", "audit/asset_orphans.py", (), "verify"),
    ("align_boxes", "manuscript/align_boxes.py", ("--check",), "verify"),
    ("fence_ids", "manuscript/fence_ids.py", ("--check",), "verify"),
    ("figure_facts", "audit/figure_facts.py", ("--require-provenance",), "verify"),
    ("figure_wide", "audit/figure_members.py", ("--wide", "--gate"), "verify"),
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
    ("judgement_map", "audit/judgement_map.py", ("--check",), "verify"),
    ("doc_drift", "audit/doc_drift.py", (), "verify"),
    ("doc_archive", "audit/doc_archive.py", (), "verify"),
    ("plan_coverage", "audit/plan_coverage.py", (), "verify"),
    ("stability", "audit/stability.py", (), "verify"),
    ("audit_links", "audit/links.py", (), "verify"),
    ("audit_ascii", "audit/diagrams.py", (), "verify"),
    ("audit_smart", "audit/smart.py", (), "verify"),
    ("captions", "audit/captions.py", (), "verify"),
    ("placeholders", "audit/placeholders.py", (), "verify"),
    ("audit_figures", "audit/figures.py", (), "verify"),
    ("crossrefs", "audit/crossrefs.py", (), "verify"),
    ("audit_exercises", "audit/exercises.py", (), "verify"),
    ("figure_clusters", "audit/figure_clusters.py", ("--needs-bridge", "--gate"), "verify"),
    ("audit_index_xrefs", "audit/index_xrefs.py", (), "verify"),
    ("balance_check", "audit/balance.py", (), "verify"),
    ("claims", "audit/claims.py", (), "verify"),
    ("code_density", "audit/code_density.py", (), "verify"),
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
    ("unfenced_samples", "audit/unfenced_samples.py", (), "verify"),
    ("content_volume", "audit/content_volume.py", (), "verify"),
    ("pdf_part_scale", "audit/pdf_part_scale.py", (), "verify"),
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
    # The record and its freshness check come last in both groups: the step order here is
    # what a run follows, so a record written before the print PDF, or a freshness check
    # that runs before the record, silently judges a state nobody ships.
    ("artifact_manifest", "render/artifact_manifest.py", ("--write",), "deliver"),
    ("artifact_freshness", "render/artifact_manifest.py", ("--check",), "deliver"),
]

# What a step is responsible for: the toolchain's own health, the book's content, or the
# artifacts a delivery produces. One table, because two lists drift: the toolchain's CI
# runs `toolchain`, a book's CI runs `content`, and a delivery runs `artifact` — and the
# architecture gate refuses a step that is in no category or in two.
CATEGORIES: dict[str, str] = {
    "toolchain": (
        "architecture,book_layout,llm_policy,gate_trace,requirement_trace,versions,typecheck,portability,"
        "test_redundancy,perf_baseline,config_schema,style_schema,file_length,script_contract,"
        "traces,doc_drift,doc_archive,plan_coverage,judgement_map"
    ),
    "content": (
        "content_contract,figure_assets,asset_orphans,align_boxes,fence_ids,figure_facts,figure_wide,stability,audit_links,audit_ascii,audit_smart,captions,placeholders,audit_figures,"
        "crossrefs,audit_exercises,figure_clusters,audit_index_xrefs,balance_check,claims,"
        "evidence,code_density,comprehension,editorial,source_refs,readability,style,style_rules,"
        "content_depth,structure,unfenced_samples,content_volume,pdf_part_scale"
    ),
    # artifact judges what a delivery produced; deliver builds it. A content check in the
    # menu wants the first without paying for the second.
    "artifact": "verify_pdf,verify_epub,epub_check,verify_print,artifact_freshness",
    "deliver": "to_pdf,to_epub,print_pdf,archive_release,artifact_manifest",
    "build": "cover_stats,rebuild_merged,to_html,archive,baselines",
}
CATEGORY_NAMES = tuple(CATEGORIES)


def steps_in(category: str) -> tuple[str, ...]:
    """The steps of one category, in the order they run. Raises for an unknown name."""
    if category not in CATEGORIES:
        raise SystemExit(
            f"error: unknown category {category!r}; expected {'|'.join(CATEGORY_NAMES)}"
        )
    return tuple(name for name in CATEGORIES[category].split(",") if name)


def category_of(step: str) -> list[str]:
    """Every category naming this step: the gate refuses anything but exactly one."""
    return [name for name in CATEGORY_NAMES if step in steps_in(name)]


# Literals: `declared_steps()` parses them. The label-vs-group direction is pinned by
# `test_toolchain_contract`, which is how a relabelled step falling out of both lanes
# was caught.
GROUPS = {
    "build": ("cover_stats", "rebuild_merged", "to_html", "archive"),
    "verify": tuple(n for n, _s, _a, g in STEPS if g == "verify"),
    "deliver": (
        "to_pdf",
        "verify_pdf",
        "to_epub",
        "verify_epub",
        "epub_check",
        "archive_release",
        "artifact_manifest",
        # 判「产物是不是这一版正文生成的」，必须排在写出交付记录之后
        "artifact_freshness",
    ),
    # the print edition has its own PDF and its own typography: build it, then judge
    # it with the same rules (density, TOC links) the delivery edition is judged by
    "print": (
        "print_pdf",
        "verify_print",
        "artifact_manifest",
        # 印刷版也是一份产物：记录写完、并且判过「记录与磁盘一致」，这一轮才算收口
        "artifact_freshness",
    ),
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
    if getattr(args, "category", None):
        wanted = set(steps_in(args.category))
        if args.only:  # both narrow: the category says where to look, --only says what
            wanted &= {n.strip() for n in args.only.split(",") if n.strip()}
    elif args.only:
        wanted = {n.strip() for n in args.only.split(",") if n.strip()}
    else:
        wanted = set(GROUPS[args.command])
    skip = {n.strip() for n in (args.skip or "").split(",") if n.strip()}
    if args.command == "test":
        return [("unittest", None, (), "test")]
    steps = [s for s in STEPS if s[0] in wanted and s[0] not in skip]
    unknown = wanted - {s[0] for s in STEPS}
    if unknown:
        raise SystemExit(_unknown_steps(unknown))
    return steps


def _unknown_steps(unknown: set[str]) -> str:
    """The message for a name this table does not carry.

    `make check --only lint` reads as if lint were a step of this table, and it is not:
    lint lives in a check tier (`check_runner.TIERS`), which the tier scripts run. Saying
    "unknown step" for a name the project does use sends the reader looking for a typo,
    so the message names the tier and the script that runs it.
    """
    try:
        from check_runner import MODES  # noqa: PLC0415 - only needed on the error path
    except ImportError:  # pragma: no cover - the module sits next to this one
        return f"error: unknown step(s): {sorted(unknown)}"
    hints = []
    for name in sorted(unknown):
        modes = [mode for mode, (_label, members) in MODES.items() if name in members]
        if modes:
            hints.append(
                f"{name} 属于 check 档步骤（{', '.join(modes)}），用 scripts/check-<档>.sh 跑"
            )
        else:
            hints.append(f"{name} 既不是 make 步骤也不是 check 档步骤")
    return "error: " + "；".join(hints)


def run_step(
    step: Step,
    stages: list[tuple[str, float]] | None = None,
    notes: list[str] | None = None,
) -> tuple[str, int, float]:
    """Execute one step; return (name, returncode, seconds).

    `stages` is an optional sink for the phase timings the step printed (`lib._stages`):
    they are named `<step>.<stage>`, printed here because the child's own stdout is
    captured, and handed to the caller so the run can record them beside its total.
    A failed step's phases are not offered: a half-run phase would judge as a slow one.

    `notes` is the sink for the step's `[skip]` lines — what a step says about work it
    did not do, and what a green step otherwise swallows.
    """
    name, script, extra, _group = step
    started = time.perf_counter()
    if script is None:
        tests_dir = os.path.normpath(os.path.join(TOOLS_DIR, "..", "test"))
        # pytest finishes; `unittest discover` deadlocks on the threaded fixtures,
        # which is how the slow tier burned 1800s in CI before failing.
        if importlib.util.find_spec("pytest"):
            marker = [] if slow_tier() else ["-m", "tier_fast"]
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
    _stages.announce(proc.stdout or "", name, LOG, stages)
    if notes is not None:
        notes.extend(_stages.skip_lines(proc.stdout or ""))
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
    nothing); saving the report is this layer's job, into `[reports].dir`. `--between
    <before> <after>` is the other question: the four readings two snapshots moved,
    which is a batch's acceptance and needs no report file; `--json` prints that same
    structure instead of the table rendered from it.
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
    parser.add_argument("--between", nargs=2, metavar=("BEFORE", "AFTER"))
    parser.add_argument(
        "--json", action="store_true", help="machine-readable batch readings (with --between)"
    )
    args = parser.parse_args(extra or [])

    if args.between:
        if args.json:
            print(
                json.dumps(
                    {"batch": module.batch_report(*args.between)}, ensure_ascii=False, indent=2
                )
            )
        else:
            print(module.batch_table(*args.between))
        return 0
    if args.json:
        parser.error("--json 只与 --between 一起用；报告本身另存 JSON 到 [reports].dir")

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

    folder = _config.current().reports_dir()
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
    print(f"\n报告已保存：{os.path.relpath(target, _config.TOOLCHAIN_ROOT)}")
    return 0


def _missing_book_toml() -> str:
    """The selected book root when it holds no ``data/book/book.toml``.

    An explicit book has to fail before a single step runs: the steps are child
    processes, and each would otherwise report the same missing file as its own
    traceback. One message and status 2 is the contract every entry follows.
    """
    if not os.environ.get("BOOK_ROOT"):
        return ""
    root = os.path.abspath(os.environ["BOOK_ROOT"])
    return "" if _config.config_file_of(root) else root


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


def snapshot_pair(label: str = "", date: str = "") -> int:
    """Freeze this book's manuscript and its artifacts as one linked pair.

    One command because the two halves are only worth keeping together: each manifest
    records the other (`companions`) and both carry one `batch` block — a digest of the
    manuscript's files and of the merged markdown the artifacts hold. A rebuild between
    the two imports shows up as a batch that does not verify, which a shared date in two
    directory names cannot say.

    Every step is the snapshot tool's own CLI: this module runs tools, it does not import
    the manuscript layer.
    """
    day = date or datetime.date.today().isoformat()
    prefix = label or day
    manuscript_label = f"{prefix}-manuscript"
    artifacts_label = prefix
    steps = (
        ("manuscript", ["import", _config.MANUSCRIPT_DIR, manuscript_label, "--date", day]),
        ("artifacts", ["import-artifacts", _config.DIST_DIR, artifacts_label, "--date", day]),
        ("link", ["link", manuscript_label, artifacts_label]),
        ("verify manuscript", ["verify", manuscript_label]),
        ("verify artifacts", ["verify", artifacts_label]),
    )
    for name, argv in steps:
        code = _run_tool("manuscript/snapshot.py", argv)
        if code:
            print(f"error: snapshot step '{name}' failed (rc={code})")
            return code
    print(f"snapshot pair ready: {manuscript_label} + {artifacts_label}")
    return 0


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
            "snapshot",
        ],
    )
    parser.add_argument("--only", help="comma-separated step names (for `cover`: source paths)")
    parser.add_argument(
        "--snapshot-label", default="", help="snapshot label prefix (default: today's date)"
    )
    parser.add_argument("--snapshot-date", default="", help="snapshot date (default: today)")
    parser.add_argument(
        "--category",
        choices=CATEGORY_NAMES,
        help="run one class of step: toolchain, content, artifact or build",
    )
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
    parser.add_argument("--changed", action="store_true", help="`cover`: judge the change set")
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
        "--no-weld-cache", action="store_true", help="weld from scratch, ignoring last run's output"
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

    All three are one-run decisions: the weld trades a minute for 31% of the file, its
    cache can be forced off, and a preview writes outside `dist/`.
    """
    if getattr(args, "no_font_merge", False):
        os.environ["BOOK_PDF_FONT_MERGE"] = "0"
        print("  font weld: off for this run")
    if getattr(args, "no_weld_cache", False):
        os.environ["BOOK_WELD_CACHE"] = "0"
        print("  weld cache: off for this run")
    if getattr(args, "preview", False):
        os.environ["BOOK_DIST_SUBDIR"] = "preview"
        _clear_preview()
        print("  writing to dist/preview/ (outside the artifact gates)")


def prune_scratch_for(steps: list[Step]) -> dict:
    """Age both scratch trees out when this run includes a build step.

    A run that only judges artifacts (`verify`, `check`) writes no scratch and pays
    nothing; `build` and anything that has to rebuild first does, and does it once. The
    line below is the whole of what a build says about it: the counts, at INFO only when
    something expired.
    """
    if not {step[0] for step in steps} & set(GROUPS["build"]):
        return {"files": 0, "dirs": 0, "bytes": 0}
    counts = _fsutil.expire_scratch()
    if counts["files"] or counts["dirs"]:
        LOG.info(
            "tmp retention %d days: removed %d file(s), %d empty dir(s), %d B",
            _fsutil.tmp_retention_days(),
            counts["files"],
            counts["dirs"],
            counts["bytes"],
        )
    else:
        LOG.debug("tmp retention %d days: nothing to remove", _fsutil.tmp_retention_days())
    return counts


def _run_steps(args) -> int:
    """Walk the selected steps, honouring --keep-going and --timings."""
    if args.full:
        os.environ["BOOK_SLOW"] = "1"
    _apply_run_switches(args)
    steps = _with_stale_build(_select(args), args.command, bool(args.only))
    if not steps:
        print("nothing to do")
        return 0
    prune_scratch_for(steps)

    failures: list[str] = []
    timed: list[tuple[str, float]] = []
    stages: list[tuple[str, float]] = []
    notes: list[str] = []
    total = 0.0
    LOG.info("make %s start (%d step(s), pid=%d)", args.command, len(steps), os.getpid())
    print(f"=== make {args.command}: {len(steps)} step(s) ===")
    for step in steps:
        step_stages: list[tuple[str, float]] = []
        name, code, elapsed = run_step(step, step_stages, notes)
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

    _stages.record(args.command, timed, total, stages)
    for line in _stages.stage_table(stages):
        LOG.info("%s", line)
        print(f"  {line}")
    for line in _stages.delivery_summary(args.command, notes):
        print(f"  {line}")
    # the last thing on the screen is what was produced, not how long each step took:
    # the timings above (and in the log) explain the run, the artifacts are its result
    artifacts = _stages.artifact_lines(args.command)
    if artifacts and not failures:
        print(f"=== 产物（{len(artifacts)}） ===")
        for line in artifacts:
            print(f"  {line}")
        # what the renderers decided about the file, in the block that says what it is:
        # the font weld, then every part the page had to shrink to fit the column
        decided = _stages.weld_lines(args.command) + _stages.scale_lines(args.command)
        for line in decided:
            print(f"  {line}")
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
        # The bound is the caller's (`coverage_timeout`); `--only` names source paths here.
        return coverage(
            full=args.full,
            update_baseline=args.update_baseline,
            judge=args.only or "",
            timeout=coverage_timeout(args.full),
            changed=args.changed,
        )
    if args.command == "snapshot":
        return snapshot_pair(args.snapshot_label, args.snapshot_date)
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
