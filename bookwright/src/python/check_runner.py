#!/usr/bin/env python3
"""One entry point that runs the delivery tiers (P0 / P1 / P2).

Modelled on investor-review's test-runner: the runner owns the orchestration,
the shell wrappers only forward, and every run leaves a report behind.

The tiers are the toolchain's own: which tests run, which gates run, and what a tier is
called never depend on the book being built. A tier reads the active book's config the
way every other module does, and nothing here names one.

  python check_runner.py --mode docs        # documentation/ manuscript only
  python check_runner.py --mode code        # toolchain source only
  python check_runner.py --mode tests       # test sources only
  python check_runner.py --mode quick       # local edit: only what the diff can break
  python check_runner.py --mode p0          # commit gate  (ruff, fast gates, unit suite)
  python check_runner.py --mode p1          # merge gate   (every gate, unit suite)
  python check_runner.py --mode p2          # release gate (p1 + slow suite + deliver)
  python check_runner.py --mode p0 --json   # machine readable summary

Reports land in bookwright/logs/, one pair per mode per day:
check-<mode>-<YYYYMMDD>.log is the day's journal (every run appended, each with a
header) and check-<mode>-<YYYYMMDD>.jsonl holds one summary line per run. A second
granularity per-run file turned a working day into a pile of fragments, and the run
someone wants to look at is never the newest one. Writing and reading that record —
the journal, the timing history, the re-run guard — is `check_record`'s job; this
file decides what to run.

Exit codes: 0 pass, 1 a step failed, 2 usage/environment error.
"""

from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_lanes as _lanes
import check_record as _record
from check_phases import COVERAGE_STEP, PHASES, phases_for  # noqa: F401 - re-exported for callers
from lib import _churn, _config, _coverage, _errors, _fsutil, _log, _parallel, status
from lib._changes import changed_files, pushed_files, repo_root, staged_files, toolchain_only

PY = sys.executable
PY_ROOT = os.path.dirname(os.path.abspath(__file__))


def book_root() -> str:
    """Active book root, resolved per call (see make.book_root)."""
    return _config.current().root


def repo_relative(path: str) -> str:
    """`path` relative to the checkout, or itself when the two share no drive.

    Windows raises `ValueError` across drives; every caller only wants a readable name.
    """
    try:
        return os.path.relpath(path, repo_root()).replace(os.sep, "/")
    except ValueError:
        return path.replace(os.sep, "/")


def src_rel() -> str:
    return repo_relative(PY_ROOT)


def test_rel() -> str:
    # The suite belongs to the toolchain tree, not to the book it happens to serve.
    return repo_relative(os.path.join(_config.TOOLCHAIN_ROOT, "src", "test"))


# This script only ever runs verification, so its log directory is decided before the
# logger is first built: otherwise the handler opens the production run log at import
# and creates it (empty) even though every line goes to the gate directory afterwards.
LOG = _log.get_logger("check")

# One step's allowance in this runner. It is the outermost of three layers and sits
# above the toolchain's own budgets (`[toolchain] step_timeout_s` for a gate and
# `test_timeout_s` for the suite, read by `make.py`): this number bounds a verification
# step, that one bounds the work inside a step. `--timeout` moves it for one run.
DEFAULT_STEP_TIMEOUT_S = 1800.0

# Fast tier: the structural gates that never depend on prose or artifacts.
FAST_GATES = (
    "architecture,script_contract,style_schema,llm_policy,versions,file_length,traces,portability"
)

MODES = {
    # Domain modes: a docs-only edit never pays for the code suite, a tests-only
    # edit never pays for the manuscript gates. The tier still decides what counts
    # as correct; these only decide what is worth running now.
    "docs": ("documentation edit", ("lint-changed", "gates-changed")),
    # A manuscript edit can lose a drawing, a caption or a term definition; it cannot
    # break the toolchain. The content gates are what it can invalidate, so those are
    # what it runs — the unit suite says nothing about a paragraph.
    "manuscript": ("book content edit", ("lint-changed", "gates-changed")),
    # A config edit moves thresholds and paths, so the standing gates judge it too:
    # every threshold is a cross-cutting fact.
    "config": ("config edit", ("lint-changed", "fast-gates", "gates-changed")),
    "code": ("code edit", ("lint-changed", "gates-changed", "tests-changed")),
    "tests": ("test edit", ("lint-changed", "tests-changed")),
    "quick": ("local edit", ("lint-changed", "fast-gates", "gates-changed", "tests-changed")),
    "p0": ("commit gate", ("lint", "fast-gates", "tests")),
    # `build` first: the gates that read the merged manuscript and the delivered
    # artifacts were judging the previous build, and a fresh checkout has none.
    # `fast-gates` is not repeated here — its eight gates are inside `gates`, and
    # `test_fast_gates_are_inside_check` keeps that true.
    "p1": ("merge gate", ("build", "lint", "gates", "artifact-gates", "tests")),
    "p2": (
        "release gate",
        ("build", "lint", "gates", "tests", "slow", "cover", "order", "deliver", "artifact-gates"),
    ),
}
# Tests that spawn a runner process: correct at commit time, too slow to scope.
SPAWNING_TESTS = ("test_check_runner_flow",)

ALIASES = {
    "fast": "p0",
    "full": "p1",
    "release": "p2",
    "q": "quick",
    "d": "docs",
    "m": "manuscript",
    "cfg": "config",
    "c": "code",
    "t": "tests",
}

# Which files belong to which domain: one row per mode. `docs`, `manuscript` and
# `config` are separate because prose, a drawing and a threshold break different things.
MODE_DOMAINS = {
    "docs": ("docs",),
    "manuscript": ("manuscript",),
    "config": ("config",),
    "code": ("code",),
    "tests": ("tests",),
}
# Mixed-domain order, derived from the same table; `code` pays p0, the rest their own mode.
DOMAIN_ORDER = tuple(domain for domains in MODE_DOMAINS.values() for domain in domains)
MIXED_MODE = "mixed"


# A changed path selects the gates and tests that can actually be wrong. The
# mapping is deliberately coarse: it narrows a run, it never narrows what counts
# as correct (p0/p1 always run everything). Path prefixes come from the config so
# a renamed directory cannot turn the mapping into a silent no-op.
def path_scopes() -> tuple[tuple[str, str, str], ...]:
    """(path fragment, domain, gates) for every book area a change can touch.

    One table with two readers: the classifier asks which domain a path is in,
    the scoped runner asks which gates that area can invalidate. Two tables would
    drift the moment a directory moves.
    """

    def rel(path: str) -> str:
        return repo_relative(path) + "/"

    return (
        # the toolchain's own tree first: in a container layout the book carries no
        # `src/`, and without these rows every toolchain edit fell through to `infra`.
        # the defaults a new book starts from are configuration, not program code
        (
            rel(os.path.join(_config.TOOLCHAIN_ROOT, "src", "python", "lib", "_defaults")),
            "config",
            "config_schema,style_schema",
        ),
        (rel(os.path.join(_config.TOOLCHAIN_ROOT, "src", "test")), "tests", ""),
        (
            rel(os.path.join(_config.TOOLCHAIN_ROOT, "src", "python")),
            "code",
            "architecture,script_contract",
        ),
        (rel(os.path.join(_config.TOOLCHAIN_ROOT, "scripts")), "code", ""),
        (rel(os.path.join(repo_root(), ".githooks")), "code", ""),
        (rel(os.path.join(book_root(), "src", "test")), "tests", ""),
        (rel(os.path.join(book_root(), "src", "python")), "code", "architecture,script_contract"),
        (
            rel(_config.MANUSCRIPT_DIR),
            "manuscript",
            # editing prose is where a figure loses its drawing and where a lead-in turns
            # into a template: both have a gate, so an edit to the manuscript runs them
            "structure,content_contract,captions,editorial,content_volume,"
            "audit_exercises,content_depth,style_rules",
        ),
        (rel(_config.CONFIG_DIR), "config", "style_schema,style_rules,content_volume"),
        *(
            (
                rel(os.path.join(os.path.dirname(_config.CONFIG_DIR), n)),
                "config",
                "config_schema,style_schema",
            )
            for n in ("language", "templates")
        ),
        (rel(os.path.join(book_root(), "data")), "docs", "structure,versions"),
        (
            rel(_config.DOCS_DIR),
            "docs",
            "doc_drift,doc_archive,plan_coverage,requirement_trace,traces,audit_links",
        ),
        (rel(os.path.join(os.path.dirname(_config.CONFIG_DIR), "snapshots")), "manuscript", ""),
        # a book's recorded floors and levels belong to the book, not to its toolchain
        (rel(os.path.join(book_root(), "baselines")), "manuscript", ""),
        (rel(os.path.join(book_root(), "meta")), "manuscript", ""),
        (rel(os.path.join(book_root(), "state")), "manuscript", ""),
        (rel(os.path.join(book_root(), "data", "baselines")), "docs", "content_volume"),
        # the toolchain's own front door: a change to these is documentation, and paying
        # the merge gate for a paragraph is what this table exists to prevent
        (
            rel(_config.TOOLCHAIN_ROOT) + "CLAUDE.md",
            "docs",
            "doc_drift,traces,versions,plan_coverage",
        ),
        (rel(_config.TOOLCHAIN_ROOT) + "README.md", "docs", "doc_drift,traces,versions"),
        (rel(os.path.join(repo_root(), ".github")), "infra", ""),
        (rel(os.path.join(book_root(), "scripts")), "infra", ""),
    )


def domain_rows() -> tuple[tuple[str, str], ...]:
    """(path fragment, domain) for the change classifier."""
    return tuple((fragment, domain) for fragment, domain, _gates in path_scopes())


def domain_of(path: str) -> str:
    for fragment, domain in domain_rows():
        if path.startswith(fragment) or fragment.strip("/") in path:
            return domain
    if _inside_another_book(path):
        return "other-book"
    return "infra"


def _inside_another_book(path: str) -> bool:
    """Whether a path belongs to a neighbour book rather than to this one.

    Books sit side by side. A commit that touches only the other book says
    nothing about this book's toolchain, so it must not be classified as
    infrastructure — that classification is what pulls every gate into a run.
    """
    target = os.path.realpath(path if os.path.isabs(path) else os.path.join(repo_root(), path))
    for real in _record.other_book_roots(book_root()):
        if target == real or target.startswith(real + os.sep):
            return True
    return False


def scoped_changes(domains: tuple[str, ...] | None = None) -> list[str]:
    changed = changed_files()
    if domains is None:
        return changed
    return [path for path in changed if domain_of(path) in domains]


def gates_for_table() -> tuple[tuple[str, str], ...]:
    """(path fragment, gates) for the scoped runner, from the same table."""
    return tuple((fragment, gates) for fragment, _domain, gates in path_scopes() if gates)


# Marker expression per tier, the same idea as investor-review's runner modes:
# the tier decides *which* tests run, not which assertions count.
# `p2` splits the suite instead of running it twice: `tests` takes everything that is
# not marked slow, `slow` takes only what is. The union is the whole suite, once each —
# before this, p2 ran the same 3,300 tests in three shapes (pytest all, unittest all for
# the slow objects, and twice more inside the order probe) and spent nine minutes of a
# twelve-minute gate repeating itself.
MODE_MARKERS = {
    "p0": "tier_fast",
    "p1": "not tier_slow",
    "p2": "not tier_slow",
}

# Which delivered file each step leaves in `dist/`. The record names the ones a run
# produced, because the directory itself is gitignored: from `HEAD` and the tree, a
# delivery that happened and one that never ran look the same.
STEP_ARTIFACTS = {
    "build": ("merged_md", "merged_html"),
    "deliver": ("merged_pdf", "merged_epub"),
}


def artifact_paths(step: str) -> tuple[str, ...]:
    """The `dist/` files a step writes, resolved from the active book's config."""
    return tuple(getattr(_config, name)() for name in STEP_ARTIFACTS.get(step, ()))


# The gates that judge the delivery: `stability` compares every artifact in `dist/` with
# the recorded baseline, `versions` reads the HTML, the EPUB and the PDF, and
# `content_volume` counts the PDF's pages. They are a step of their own so they can run
# after `deliver` — a gate that reads an artifact judged before the step that writes it
# is judging the previous delivery, and on a fresh checkout both files are missing and it
# silently skips. Everything else in `check` reads the merged manuscript, the HTML or the
# source tree, all of which `build` has already written.
DELIVERY_GATES = "versions,stability,content_volume"


# What a reused `p1` proves, and what it does not. A passing `p1` on the same clean
# `HEAD` inside the re-run window ran `build`, read the same `gates` table and ran the
# same `tests` selection this tier would run — so those three are already answered by
# its record, and its `tests` step left the junit report a tier that borrows it hands to
# `order`. It does not prove the slow suite (p1 leaves it out), order independence (p1
# never asks), or any artifact (`p1` builds the merged manuscript but delivers nothing,
# which is why `deliver` still runs — and with it the gates that read what it wrote — so
# no release may rest on the p1 record).
SUBSUMES = {"p2": ("lint", "gates", "tests")}


# The phases of a tier: each phase is a group of lanes run at the same time, and the
# phases run in order. A lane is a group of steps that keep their order (`tests` writes
# the report a tier that borrows it hands to `order`).
#
# `build` needs a phase of its own: it is the first thing that writes `dist/`, and every
# gate reads what it wrote. `deliver` writes the PDF and the EPUB, so it may not share a
# phase with the gates that read them (`artifact-gates`), and it may not share one with
# `tests`, `order` or `slow` at all: those are pytest sessions that snapshot `dist/` and
# `logs/` when they start and fail the run when anything in there changed by the end
# (`src/test/conftest.py`, `src/test/_isolation.py`) — a delivery running beside them is
# reported as the suite having written production artifacts. Everything else shares
# nothing: `{lint,gates}` read what the build wrote, `order` runs both of its passes
# itself, `slow` touches neither.
def machine_info() -> dict:
    """What the run happened on — the first thing to check when a tier differs."""
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpus": os.cpu_count(),
        "locale": os.environ.get("LC_ALL") or os.environ.get("LANG") or "",
        "book_root": book_root(),
    }


def select_steps(steps: tuple[str, ...], only: str = "", skip: str = "") -> tuple[str, ...]:
    """Restrict a tier's steps (`--only a,b` / `--skip c`); order is preserved."""
    wanted = [name.strip() for name in only.split(",") if name.strip()]
    dropped = {name.strip() for name in skip.split(",") if name.strip()}
    chosen = tuple(step for step in steps if (not wanted or step in wanted) and step not in dropped)
    unknown = ({*wanted} | dropped) - set(steps)
    if unknown:
        raise SystemExit(f"error: unknown step(s) for this tier: {sorted(unknown)}")
    return chosen


def tests_junit_path() -> str:
    """Where the `tests` step leaves its report, for a later tier to hand to `order`.

    One path per run: `run()` clears it before the first step, so a probe can only ever
    read a report some run produced, never half of one this run is still writing.
    """
    return os.path.join(_gate_log_dir(), "tests-junit.xml")


def tests_command(marker: str = "") -> list[str]:
    """Pytest command for a marker expression; unittest when pytest is absent.

    The suite is split across worker processes when the machine and the installed
    plugins allow it (`lib/_parallel.test_workers`, knob `test_workers`), one file per
    worker so a module that binds the book at import keeps one process. Anything else
    — few CPUs, no xdist, a knob asking for one worker — emits the serial command.
    """
    if importlib.util.find_spec("pytest") is not None:
        command = [PY, "-m", "pytest", test_rel(), "-q"]
        # `BOOK_TEST_WORKERS` overrides the configured count for one run: Windows CI
        # deadlocked with xdist workers (the job produced no output for 30 minutes and
        # was cancelled by the ceiling), while the same suite is fine serially.
        setting = os.environ.get("BOOK_TEST_WORKERS") or _config.THRESHOLDS.get("test_workers", 0)
        workers = _parallel.test_workers(setting)
        if workers > 1 and importlib.util.find_spec("xdist") is not None:
            command += ["-n", str(workers), "--dist", "loadfile"]
        if marker:
            command += ["-m", marker]
        return command
    return [PY, os.path.join(PY_ROOT, "make.py"), "test"]


def gates_for_change(changed: list[str]) -> str:
    """The gates a set of changed paths can influence (comma separated)."""
    wanted: list[str] = []
    table = gates_for_table()
    for path in changed:
        for fragment, gates in table:
            if fragment in path:
                wanted += [gate for gate in gates.split(",") if gate not in wanted]
    return ",".join(wanted)


def tests_for_change(changed: list[str]) -> list[str]:
    """Test modules that exercise the touched source modules (empty = none).

    Modules that spawn the runner itself are excluded: they re-run whole tiers as
    subprocesses, which turns a scoped run into a full one. p0/p1 still run them.
    """
    test_dir = os.path.join(book_root(), "src", "test")
    try:
        available = {
            name[:-3]
            for name in os.listdir(test_dir)
            if name.startswith("test_") and name.endswith(".py")
        }
    except OSError:
        return []
    picked: set[str] = set()
    for path in changed:
        if not path.endswith(".py"):
            continue
        if "/src/test/" in path:
            picked.add(os.path.basename(path)[:-3])
            continue
        if "/src/python/" not in path:
            continue
        rel = path.split("/src/python/", 1)[1][:-3]
        parts = rel.split("/")
        stem = parts[-1]
        prefixes = [f"test_{stem}", f"test_{parts[0]}_{stem}" if len(parts) > 1 else ""]
        for name in available:
            if any(
                name == prefix or name.startswith(prefix + "_") for prefix in prefixes if prefix
            ):
                picked.add(name)
    return sorted(picked - set(SPAWNING_TESTS))


def coverage_push_enabled() -> bool:
    """Push-time coverage runs only when the operator asks for it (env or `--coverage`)."""
    return os.environ.get("BOOK_COVERAGE_PUSH", "").strip().lower() in ("1", "true", "yes", "on")


def _command(
    step: str,
    marker: str = "",
    domains: tuple[str, ...] | None = None,
    junit: str = "",
    measured: bool = False,
) -> list[str] | None:
    """Shell command for one step (None means the step is skipped with a note)."""
    if step == "lint":
        # The pinned ruff in bookwright/.venv and its config are the authority: a ruff
        # from PATH or from the repo root judges with other rules.
        config = ["--config", os.path.join(_config.TOOLCHAIN_ROOT, "pyproject.toml")]
        if importlib.util.find_spec("ruff") is not None:
            return [PY, "-m", "ruff", "check", *config, src_rel(), test_rel()]
        if shutil.which("ruff"):
            return ["ruff", "check", *config, src_rel(), test_rel()]
        if shutil.which("uvx"):
            return ["uvx", "ruff", "check", *config, src_rel(), test_rel()]
        return None
    if step == "lint-changed":
        files = [path for path in scoped_changes(domains) if path.endswith(".py")]
        if not files or importlib.util.find_spec("ruff") is None:
            return None
        config = ["--config", os.path.join(_config.TOOLCHAIN_ROOT, "pyproject.toml")]
        return [PY, "-m", "ruff", "check", *config, *files]
    if step == "gates-changed":
        gates = gates_for_change(scoped_changes(domains))
        if not gates:
            return None
        return [PY, os.path.join(PY_ROOT, "make.py"), "check", "--only", gates]
    if step == "tests-changed":
        modules = tests_for_change(scoped_changes(domains))
        if not modules:
            return None
        tests_dir = repo_relative(os.path.join(book_root(), "src", "test"))
        # Same tier filter as p0: a scoped run must stay in the fast tier.
        files = [os.path.join(tests_dir, f"{name}.py") for name in modules]
        return [PY, "-m", "pytest", "-q", "-m", "tier_fast", *files]
    if step == "build":
        return [PY, os.path.join(PY_ROOT, "make.py"), "build"]
    if step == "fast-gates":
        return [PY, os.path.join(PY_ROOT, "make.py"), "check", "--only", FAST_GATES]
    if step == "gates":
        check = [PY, os.path.join(PY_ROOT, "make.py"), "check", "--keep-going"]
        if toolchain_only():
            return [*check, "--category", "toolchain"]
        return [*check, "--skip", DELIVERY_GATES]
    if step == "artifact-gates":
        check = [PY, os.path.join(PY_ROOT, "make.py"), "check", "--keep-going"]
        return [*check, "--only", DELIVERY_GATES]
    if step == "tests":
        if measured:
            measured_command_ = _coverage.measured_tests_command(marker, tests_junit_path())
            if measured_command_ is not None:
                return measured_command_
        command = tests_command(marker)
        if command and command[1:3] == ["-m", "pytest"]:
            # the report a later tier reuses as the normal-order pass when it borrows
            # this run's `tests`; `order` itself never waits for it
            command = [*command, f"--junitxml={tests_junit_path()}"]
        return command
    if step == "cover":
        # one measured run at release: `make.py cover` runs the suite under coverage
        # and then renders `docs/managements/test-coverage.md` from the same data
        return [PY, os.path.join(PY_ROOT, "make.py"), "cover"]
    if step == "slow":
        # only the slow objects: they are what `tests` left out at this tier, so the
        # pair covers the suite without either pass re-running the other's work
        # `--durations` costs nothing and is the only per-test visibility these two
        # expensive steps have; the next round is ranked from it
        return [PY, "-m", "pytest", test_rel(), "-q", "-m", "tier_slow", "--durations=10"]
    if step == "order":
        # test-order dependence: both passes are the probe's own, and no `-n` — it asks
        # what earlier modules leave behind in one process. A finished report (`junit`,
        # from an earlier `tests`) is still the normal-order pass: nothing re-run.
        probe = os.path.join(PY_ROOT, "audit", "order_dependence.py")
        command = [PY, probe, "--marker", MODE_MARKERS["p2"]]
        return [*command, "--normal-junit", junit] if junit else command
    if step == "deliver":
        return [PY, os.path.join(PY_ROOT, "make.py"), "deliver"]
    if step == COVERAGE_STEP:
        command = [PY, os.path.join(PY_ROOT, "make.py"), "cover", "--changed"]
        return [*command, "--judge-only"] if measured else command
    raise KeyError(step)


def resolve_mode(mode: str, staged: bool = False) -> str:
    """Accept p0/p1/p2 and their historical names (fast/full/release).

    `auto` resolves to one of the others from what the change set touches, so a caller
    (the pre-push hook) does not have to know the mapping.
    """
    key = ALIASES.get(mode, mode).lower()
    if key == "auto":
        key = auto_mode(staged)
    if key not in MODES and key != MIXED_MODE:
        raise SystemExit(
            f"error: unknown mode {mode!r}; expected auto|docs|manuscript|config|"
            "tests|code|quick|p0|p1|p2"
        )
    return key


def domain_mode(domain: str) -> str:
    """The mode one domain pays: `code` pays p0, the rest their own scoped tier."""
    return "p0" if domain == "code" else domain


def change_domains(staged: bool = False) -> set[str]:
    """The domains the current change set touches (empty when nothing changed)."""
    changed = staged_files() if staged else [*pushed_files(), *changed_files()]
    return {domain_of(path) for path in changed}


def mixed_steps(domains: tuple[str, ...]) -> tuple[str, ...]:
    """Each domain's tier steps as one deduplicated union, in `MODE_DOMAINS` order."""
    steps: list[str] = []
    for domain in DOMAIN_ORDER:
        if domain in domains:
            for step in MODES[domain_mode(domain)][1]:
                if step not in steps:
                    steps.append(step)
    return tuple(steps)


def mode_plan(
    key: str, staged: bool = False
) -> tuple[str, tuple[str, ...], tuple[str, ...] | None, str]:
    """Label, steps, domain scope and default marker for a resolved mode key."""
    if key != MIXED_MODE:
        label, steps = MODES[key]
        return label, steps, MODE_DOMAINS.get(key), MODE_MARKERS.get(key, "")
    domains = tuple(domain for domain in DOMAIN_ORDER if domain in change_domains(staged))
    marker = MODE_MARKERS["p0"] if "code" in domains else ""
    return "mixed-domain edit", mixed_steps(domains), domains, marker


def auto_mode(staged: bool = False) -> str:
    """The cheapest tier that still judges what this change set can break.

    Four kinds of change have four kinds of quality control, because they fail in
    different places: a document edit can break `doc_drift` and nothing else, a manuscript
    edit can break the content gates but never the toolchain suite, and a toolchain change
    can break everything. The rule is to run the widest tier the diff justifies and no
    wider — a push that carried only prose should not pay for the unit suite.

    A push across several known domains gets the union of their steps (`MIXED_MODE`);
    unclassified or infrastructure still falls back to `p1`, and a staged commit keeps
    the single-domain rule — cross-domain commits are refused by the hook before this.
    """
    domains = change_domains(staged)
    if not domains:
        return "p1"
    if len(domains) > 1:
        if staged or not domains.issubset(DOMAIN_ORDER):
            return "p1"
        return MIXED_MODE
    (domain,) = domains
    return domain_mode(domain) if domain in DOMAIN_ORDER else "p1"


def covers_source() -> bool:
    """Whether this change set touches the toolchain's own source tree (see `auto_mode`)."""
    prefix = src_rel().rstrip("/") + "/"
    return any(path.startswith(prefix) for path in [*pushed_files(), *changed_files()])


def scoped_steps(steps: tuple[str, ...], covered: bool) -> tuple[str, ...]:
    """The tier's steps plus the coverage step: it re-measures the suite `tests` ran."""
    return (*steps, COVERAGE_STEP) if covered and COVERAGE_STEP not in steps else steps


def run_step(
    step: str,
    log_path: str,
    timeout: float = DEFAULT_STEP_TIMEOUT_S,
    marker: str = "",
    domains: tuple[str, ...] | None = None,
    junit: str = "",
    measured: bool = False,
) -> dict:
    """Run one step, tee its output into the report, and summarise the result."""
    command = _command(step, marker, domains, junit, measured)
    started = time.perf_counter()
    if command is None:
        return {
            "step": step,
            "code": 0,
            "seconds": 0.0,
            "argv": [],
            "skipped": "tool not available",
        }
    env = dict(os.environ)
    env["BOOK_LOG_DIR"] = _gate_log_dir()
    if step == "tests":
        # a test that shells out (a gate, a renderer, an entry point) starts a process
        # that carries none of pytest's markers: without this, the child writes into the
        # book's own log and the suite's isolation guard fails the run for it
        env["BOOK_TEST_MODE"] = "1"
    if step == "slow":
        env["BOOK_SLOW"] = "1"
    cwd = repo_root()
    if step == "tests" and measured:
        cwd = _config.TOOLCHAIN_ROOT
        env["COVERAGE_FILE"] = os.path.join(cwd, ".coverage")
        env["COVERAGE_RUN"] = "1"
        subprocess.run([PY, "-m", "coverage", "erase"], cwd=cwd, capture_output=True, check=False)
    try:
        proc = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        elapsed = round(time.perf_counter() - started, 2)
        _append_log(log_path, f"\n=== {step}: timed out after {timeout}s ===\n")
        _lanes.say(f"  FAIL {step} (timeout after {timeout}s)")
        return {"step": step, "code": 124, "seconds": elapsed, "timeout": timeout}
    elapsed = round(time.perf_counter() - started, 2)
    _append_log(
        log_path,
        f"\n=== {step}: {' '.join(command)} "
        f"(rc={proc.returncode}, {elapsed}s) ===\n"
        f"{proc.stdout or ''}{proc.stderr or ''}",
    )
    if proc.returncode != 0:
        tail = (proc.stdout or proc.stderr or "").strip().splitlines()[-5:]
        _lanes.say(
            f"  FAIL {step} (rc={proc.returncode}, {elapsed}s)\n"
            + "\n".join(f"    {line}" for line in tail)
        )
    else:
        _lanes.say(f"  ok   {step} ({elapsed}s)")
    result = {"step": step, "code": proc.returncode, "seconds": elapsed, "argv": command}
    counts = _record.pytest_counts(f"{proc.stdout or ''}{proc.stderr or ''}")
    if counts:
        result["counts"] = counts
    return result


def churn_files() -> list[str]:
    """Files whose whole diff is a formatter's: whitespace, or Python syntax unchanged."""
    return _churn.churn_files(repo_root())


def _append_log(path: str, text: str) -> None:
    """Append to the run log; a missing directory is recreated, not fatal.

    The report is diagnostic, so this never raises; the lanes lock keeps one step's
    section from interleaving with another's.
    """
    try:
        _fsutil.ensure_dir(path)
        with _lanes.APPEND_LOCK:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(text)
    except OSError as exc:  # pragma: no cover - disk full / permissions
        print(f"  [warn] cannot write the run log {path}: {exc}", file=sys.stderr)


def _fingerprint(
    key: str,
    step: str = "",
    command: list[str] | None = None,
    tracked: list[str] | None = None,
    scope: tuple[str, ...] | None = None,
) -> str:
    files = tracked if tracked is not None else _record.tracked_files(repo_root())
    if step:
        domains = _record.STEP_FINGERPRINT_DOMAINS.get(step)
    else:
        domains = scope if scope is not None else MODE_DOMAINS.get(key)
    return _record.scope_fingerprint(
        repo_root(), files, domains, domain_of, " ".join(command or ())
    )


def _repeated_run(
    key: str,
    force: bool,
    selection: dict,
    required: tuple[str, ...] = (),
    fingerprint: str = "",
) -> dict:
    """The earlier run this one would repeat, with the line explaining the skip.

    `required` names steps a recorded run must have answered to count as a repeat.
    """
    if force:
        return {}
    previous = _record.redundant_run(key, datetime.datetime.now(), selection, fingerprint)
    if not previous:
        return {}
    answered = {row.get("step") for row in previous.get("steps") or ()}
    if any(step not in answered for step in required):
        return {}
    print(
        f"=== check {key}: skipped, the same tree passed "
        f"{previous.get('seconds', 0):.0f}s ago "
        f"({_record.RERUN_WINDOW_MINUTES} min window; --force to run again) ==="
    )
    return previous


def run(
    mode: str,
    *,
    archive: bool = True,
    as_json: bool = False,
    only: str = "",
    skip: str = "",
    timeout: float = DEFAULT_STEP_TIMEOUT_S,
    marker: str = "",
    force: bool = False,
    staged: bool = False,
    coverage: bool = False,
) -> dict:
    """Run the steps of ``mode`` and return the summary (machine info included).

    A repeat of a run that already passed on the same clean `HEAD` inside the re-run
    window returns that run instead of starting another.
    """
    key = resolve_mode(mode, staged)
    label, all_steps, domains, plan_marker = mode_plan(key, staged)
    # seconds, not minutes; and never from inside a coverage run, or the suite nests
    asked = (coverage or coverage_push_enabled()) and not staged
    covered = (
        asked
        and not (os.environ.get("COVERAGE_RUN") or os.environ.get("BOOK_TEST_MODE"))
        and not (only or skip)
        and covers_source()
    )
    selection = {"only": only, "skip": skip, "marker": marker}
    tracked = _record.tracked_files(repo_root())
    previous = _repeated_run(
        key,
        force,
        selection,
        (COVERAGE_STEP,) if covered else (),
        _fingerprint(key, "", [], tracked, domains),
    )
    if previous:
        return previous
    if key == "quick":
        timeout = min(timeout, 300.0)
    steps = select_steps(all_steps, only, skip)
    covered = covered and "cover" not in steps
    steps = scoped_steps(steps, covered)
    measured = (
        covered
        and "tests" in steps
        and _coverage.measured_tests_command(marker or plan_marker, tests_junit_path()) is not None
    )
    active_marker = marker or plan_marker
    fingerprints = {
        step: _fingerprint(
            key, step, _command(step, active_marker, domains, measured=measured) or [], tracked
        )
        for step in steps
    }
    wanted = steps
    borrowed = _record.borrowed_from_tier(
        key, steps, force, selection, plan_marker, SUBSUMES.get(key, ())
    )
    steps = tuple(step for step in steps if step not in borrowed)
    cached = _record.same_input_steps(
        steps,
        fingerprints,
        force,
        selection,
        datetime.datetime.now(),
        os.path.isfile(tests_junit_path()),
    )
    if cached:
        print(f"=== check: borrowed {', '.join(sorted(cached))} (same inputs, window) ===")
    steps = tuple(step for step in steps if step not in cached)
    if measured and "tests" not in steps:
        measured = False
    # a verification run keeps its own log: the shared run log under `bookwright/logs/` is
    # what the next reader opens to see what the last real build did, and gate noise
    # buries it. The variable is restored below, so a case that drives the runner
    # in-process does not inherit the redirect.
    _log.redirect(_gate_log_dir())
    if "tests" not in borrowed and "tests" not in cached:
        # this run's report only: a probe that read another run's report would compare
        # two trees. A borrowed `tests` is the exception — its report is the normal pass.
        try:
            os.remove(tests_junit_path())
        except OSError:
            pass
    now = datetime.datetime.now()
    log_path, jsonl_path = _record.report_paths(key, now)
    log_offset = _record._log_size(log_path) if archive else 0
    if archive:
        _append_log(
            log_path,
            f"\n# ===== {now:%Y-%m-%d %H:%M:%S} mode={key} ({label}) {len(steps)} step(s) =====\n",
        )
    print(f"=== check {key} ({label}): {len(steps)} step(s) ===")
    started = time.perf_counter()
    # a `tests` this run borrowed already left a finished report; the probe reads it as
    # the normal-order pass. A `tests` this run runs writes it while the probe runs, so
    # there is nothing to hand over and the probe runs both orders itself
    borrowed_junit = tests_junit_path() if "tests" in borrowed or "tests" in cached else ""
    # the phases of the tier: lanes that share nothing run at once, a delivery never
    # shares a phase with a pytest session, and the record keeps the tier's order
    results = _lanes.run_lanes(
        phases_for(key, steps),
        steps,
        lambda step: run_step(
            step, log_path, timeout, active_marker, domains, borrowed_junit, measured
        ),
    )
    by_step = {**dict(zip(steps, results, strict=False)), **cached}
    results = [by_step[step] for step in wanted if step in by_step]
    elapsed = round(time.perf_counter() - started, 2)
    failed = [r for r in results if r["code"] != 0]
    summary = {
        "mode": key,
        "label": label,
        "ok": not failed,
        "started_at": now.isoformat(timespec="seconds"),
        "seconds": elapsed,
        "steps": results,
        "artifacts": _record.produced_artifacts(
            path for result in results for path in artifact_paths(result["step"])
        ),
        "marker": active_marker,
        "machine": machine_info(),
        "fingerprint": _fingerprint(key, "", [], tracked, domains),
        "step_fingerprints": fingerprints,
        "git": _record.git_state(repo_root()),
        "log": log_path if archive else "",
        "json": jsonl_path if archive else "",
    }
    report = ""
    if failed:
        summary["failed_step"] = failed[0]["step"]
    if archive:
        summary["log_offset"] = log_offset
        summary["log_len"] = max(0, _record._log_size(log_path) - log_offset)
        _record._record_perf(summary)
        _append_log(jsonl_path, json.dumps(summary, ensure_ascii=False) + "\n")
        _record._prune_logs(os.path.join(_config.TOOLCHAIN_ROOT, "logs"), now)
        report = log_path
    else:
        report = ""
    LOG.info(
        "check %s -> %s (%.2fs, %d steps)",
        key,
        "pass" if not failed else "fail",
        elapsed,
        len(results),
    )
    for line in status.render(
        not failed, f"check {key}（{label}）", elapsed, results[-1]["code"] if results else 0
    ).splitlines():
        LOG.info("  %s", line)
    if as_json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        verdict = "✅ pass" if not failed else f"❌ fail at {failed[0]['step']}"
        print(f"{verdict}  ({elapsed}s)", end="")
        if archive and report:
            print(f"  → {repo_relative(report)}")
        else:
            print()
    return summary


def _gate_log_dir() -> str:
    """Where a verification run keeps its own log: `<tree>/logs/gate`.

    Logs belong to the tree, not to the book: a run that fails because the book will
    not load still has to write its log somewhere.
    """
    try:
        tree = _config.TOOLCHAIN_ROOT
    except _config.ConfigError:
        # `--churn`/`--estimate` and the selection error itself need no book;
        # the checkout still owns the gate log directory.
        tree = _config.checkout_root()
    return os.path.join(tree, "logs", "gate")


def main(argv: list[str] | None = None) -> int:
    # The gate's own log lines go to `logs/gate/` from the first one: the shared run
    # log is what a reader opens to see the last real build, and the isolation check
    # (correctly) calls a gate run that appends to it a leak.
    _log.redirect(_gate_log_dir())
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--mode",
        default="p0",
        help="p0 (commit) | p1 (merge) | p2 (release); aliases fast/full/release",
    )
    parser.add_argument(
        "--staged",
        action="store_true",
        help="with --mode auto: classify the index only, for a commit hook",
    )
    parser.add_argument(
        "--coverage",
        action="store_true",
        help="push-time coverage on: measure the suite once and judge changed files",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable summary")
    parser.add_argument("--no-archive", action="store_true", help="do not write a report")
    parser.add_argument("--only", default="", help="comma-separated steps to run")
    parser.add_argument("--skip", default="", help="comma-separated steps to skip")
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_STEP_TIMEOUT_S,
        help=f"per-step timeout in seconds (default {DEFAULT_STEP_TIMEOUT_S:g})",
    )
    parser.add_argument(
        "--marker", default="", help="pytest marker expression overriding the tier default"
    )
    parser.add_argument(
        "--print-tests",
        action="store_true",
        help="print the test modules the current diff can reach, then stop",
    )
    parser.add_argument(
        "--estimate",
        action="store_true",
        help="print the last measured duration of each mode, then stop",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="run even when the same tree passed inside the re-run window",
    )
    parser.add_argument(
        "--churn",
        action="store_true",
        help="list the format-only changes in the working tree, then stop",
    )
    args = parser.parse_args(argv)
    if args.churn:
        churn = churn_files()
        for name in churn:
            print(name)
        if churn:
            print("revert: git checkout -- " + " ".join(churn))
        return 1 if churn else 0
    if args.estimate:
        # the wall-clock budget of a turn is the caller's to pick, and the history is the
        # only honest number to pick it from: a run of `p1` is minutes, a module's tests are one.
        for key, seconds in sorted(_record.last_durations().items()):
            print(f"{key}: {seconds:.0f}s (last measured)")
        if not _record.last_durations():
            print("no run history yet")
        return 0
    if args.print_tests:
        # the fastest loop is one module's tests, not a tier: this answers "which"
        modules = tests_for_change(changed_files())
        test_dir = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "test"))
        print(" ".join(os.path.join(test_dir, name + ".py") for name in modules) or "(none)")
        return 0
    summary = run(
        args.mode,
        archive=not args.no_archive,
        as_json=args.json,
        only=args.only,
        skip=args.skip,
        timeout=args.timeout,
        marker=args.marker,
        force=args.force,
        staged=args.staged,
        coverage=args.coverage,
    )
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
