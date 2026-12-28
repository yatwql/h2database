#!/usr/bin/env python3
"""Tier runner: step selection, timeouts, machine info and report files."""

from __future__ import annotations

import datetime
import inspect
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:infra", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT


class RunnerUnitsTest(unittest.TestCase):
    def setUp(self):
        self.record = _fixture.load_module(BOOK_ROOT, "check_record")
        self.runner = _fixture.load_module(BOOK_ROOT, "check_runner")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_only_restricts_and_preserves_order(self):
        steps = self.runner.select_steps(("lint", "fast-gates", "tests"), only="tests,lint")
        self.assertEqual(steps, ("lint", "tests"))

    def test_skip_removes_steps(self):
        steps = self.runner.select_steps(("lint", "fast-gates", "tests"), skip="fast-gates")
        self.assertEqual(steps, ("lint", "tests"))

    def test_unknown_step_in_a_tier_is_rejected(self):
        with self.assertRaises(SystemExit):
            self.runner.select_steps(("lint",), only="deliver")

    def test_machine_info_carries_the_essentials(self):
        info = self.runner.machine_info()
        for key in ("python", "platform", "cpus", "locale", "book_root"):
            self.assertIn(key, info)

    def test_report_paths_are_the_days_journal(self):
        log, summary = self.record.report_paths("p0", datetime.datetime(2026, 1, 1, 9, 52, 12))
        self.assertTrue(log.endswith("check-p0-2026-01-01.log"))
        self.assertTrue(summary.endswith("check-p0-2026-01-01.jsonl"))

    def test_lint_step_is_skipped_when_no_linter_exists(self):
        with (
            mock.patch.object(self.runner.shutil, "which", return_value=None),
            mock.patch.object(self.runner.importlib.util, "find_spec", return_value=None),
        ):
            self.assertIsNone(self.runner._command("lint"))

    def test_lint_step_prefers_the_pinned_ruff(self):
        """A ruff from PATH may be another version; the venv module wins."""
        with mock.patch.object(self.runner.importlib.util, "find_spec", return_value=object()):
            command = self.runner._command("lint")
        self.assertEqual(command[:3], [self.runner.PY, "-m", "ruff"])

    def test_a_step_timeout_is_reported_as_code_124(self):
        log = os.path.join(self.tmp.name, "timeout.log")
        with mock.patch.object(
            self.runner.subprocess, "run", side_effect=self.runner.subprocess.TimeoutExpired("x", 1)
        ):
            result = self.runner.run_step("tests", log, timeout=1)
        self.assertEqual(result["code"], 124)

    def test_the_runner_allowance_is_one_declared_constant(self):
        """The runner's per-step allowance is stated once; `--timeout` moves it for a run."""
        allowance = self.runner.DEFAULT_STEP_TIMEOUT_S
        for function in (self.runner.run_step, self.runner.run):
            with self.subTest(function=function.__name__):
                default = inspect.signature(function).parameters["timeout"].default
                self.assertEqual(default, allowance)

    def test_a_run_records_the_tree_it_judged_and_where_it_sits(self):
        log_path = os.path.join(self.tmp.name, "check-p0-2026-11-24.log")
        jsonl_path = os.path.join(self.tmp.name, "check-p0-2026-11-24.jsonl")
        with (
            mock.patch.object(
                self.runner,
                "run_step",
                return_value={"step": "lint", "code": 0, "seconds": 0.1, "argv": ["ruff", "check"]},
            ),
            mock.patch.object(self.record, "report_paths", return_value=(log_path, jsonl_path)),
            mock.patch.object(self.runner, "book_root", return_value=self.tmp.name),
            # the run's own log directory belongs to the tree
            mock.patch.object(self.runner._config, "TOOLCHAIN_ROOT", self.tmp.name),
            mock.patch("builtins.print"),
        ):
            summary = self.runner.run("p0", only="lint")
        self.assertTrue(summary["ok"])
        self.assertIn("commit", summary["git"])
        self.assertIn("dirty", summary["git"])
        self.assertTrue(summary["started_at"])
        self.assertEqual(summary["log_offset"], 0)
        self.assertGreater(summary["log_len"], 0)
        with open(jsonl_path, encoding="utf-8") as handle:
            record = json.loads(handle.read().strip().splitlines()[-1])
        self.assertEqual(record["steps"][0]["argv"], ["ruff", "check"])
        self.assertIn("git", record)
        # one writer per fact: the journal and the summary, nothing else
        # a gate run also keeps its own log directory: its lines must not land in the
        # shared run log, which is what a reader opens to see the last real build
        self.assertEqual(
            sorted(os.listdir(self.tmp.name)),
            ["check-p0-2026-11-24.jsonl", "check-p0-2026-11-24.log", "logs"],
        )
        self.assertTrue(os.path.isdir(os.path.join(self.tmp.name, "logs", "gate")))

    def test_two_runs_of_a_day_share_one_journal(self):
        """A day is the unit: the second run appends, it does not start a file."""
        log_path = os.path.join(self.tmp.name, "check-p0-2026-11-24.log")
        jsonl_path = os.path.join(self.tmp.name, "check-p0-2026-11-24.jsonl")
        with (
            mock.patch.object(
                self.runner, "run_step", return_value={"step": "lint", "code": 0, "seconds": 0.0}
            ),
            mock.patch.object(self.record, "report_paths", return_value=(log_path, jsonl_path)),
            mock.patch("builtins.print"),
        ):
            self.runner.run("p0", only="lint")
            # the re-run guard would reuse the first result on a clean tree; this case
            # is about the journal, so the second run is forced
            self.runner.run("p0", only="lint", force=True)
        for path in (log_path, jsonl_path):
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            self.assertEqual(
                text.count("mode=p0") if path.endswith(".log") else len(text.strip().splitlines()),
                2,
            )
        self.assertEqual(
            sorted(os.listdir(self.tmp.name)),
            ["check-p0-2026-11-24.jsonl", "check-p0-2026-11-24.log"],
        )


class CommitTierTest(unittest.TestCase):
    """At commit time the tier is chosen from the index, not from the working tree."""

    def setUp(self):
        self.runner = _fixture.load_module(BOOK_ROOT, "check_runner")

    def test_the_five_domains_each_answer_their_own_tier(self):
        """代码／测试／配置／文档／书籍 各归各位；基础设施落 p1。"""
        cases = {
            "bookwright/src/python/make.py": "code",
            "bookwright/src/test/test_make.py": "tests",
            "bookwright/src/python/lib/_defaults/style.json": "config",
            "bookwright/docs/managements/plan.md": "docs",
            "bookwright/books/h2-source-code-analysis/baselines/claims.json": "manuscript",
            "bookwright/books/h2-source-code-analysis/manuscript/ch1.md": "manuscript",
            "bookwright/data/snapshots/h2-source-code-analysis/2026-12-28/manifest.json": "manuscript",
            ".github/workflows/bookwright.yml": "infra",
        }
        for path, domain in cases.items():
            with self.subTest(path=path):
                self.assertEqual(self.runner.domain_of(path), domain)

    def test_the_toolchain_tree_is_code_and_its_suite_is_tests(self):
        self.assertEqual(self.runner.domain_of("bookwright/src/python/make.py"), "code")
        self.assertEqual(self.runner.domain_of("bookwright/src/test/test_make.py"), "tests")
        self.assertEqual(self.runner.domain_of(".githooks/pre-commit"), "code")

    def test_a_code_edit_selects_the_commit_gate(self):
        with mock.patch.object(
            self.runner, "staged_files", return_value=["bookwright/src/python/make.py"]
        ):
            self.assertEqual(self.runner.auto_mode(True), "p0")

    def test_a_docs_edit_selects_the_documentation_tier(self):
        with mock.patch.object(
            self.runner, "staged_files", return_value=["bookwright/docs/managements/plan.md"]
        ):
            self.assertEqual(self.runner.auto_mode(True), "docs")

    def test_a_docs_edit_runs_the_requirement_trace(self):
        """A documentation edit is what can leave a requirement's carrier dangling.

        `testplan.md` is where `requirement_trace` reads the carriers a requirement
        names, so a run narrowed to the documentation domain has to include it — the
        prose gates alone walked past a carrier that pointed at nothing.
        """
        gates = self.runner.gates_for_change(["bookwright/docs/managements/testplan.md"]).split(",")
        self.assertIn("requirement_trace", gates)
        # and the narrowing still means what it says: prose is not a requirement carrier
        manuscript = self.runner.gates_for_change(
            ["bookwright/books/h2-source-code-analysis/manuscript/ch1-java-basics.md"]
        ).split(",")
        self.assertNotIn("requirement_trace", manuscript)

    def test_the_index_is_what_a_commit_is_classified_from(self):
        """An unstaged edit elsewhere must not drag the commit into a wider tier."""
        with (
            mock.patch.object(self.runner, "staged_files", return_value=["bookwright/docs/x.md"]),
            mock.patch.object(
                self.runner, "changed_files", return_value=["bookwright/src/python/make.py"]
            ),
            mock.patch.object(self.runner, "pushed_files", return_value=[]),
        ):
            self.assertEqual(self.runner.auto_mode(True), "docs")


class PushCoverageTest(unittest.TestCase):
    """A push that carries the source tree also judges per-file coverage.

    The measurement is a whole fast-suite run under coverage, so it belongs to the push
    and not to the commit; the step only narrows what is judged (`cover --changed`).
    """

    def setUp(self):
        self.runner = _fixture.load_module(BOOK_ROOT, "check_runner")

    def changed(self, *paths):
        return (
            mock.patch.object(self.runner, "changed_files", return_value=list(paths)),
            mock.patch.object(self.runner, "pushed_files", return_value=[]),
        )

    def test_the_step_judges_the_change_set(self):
        self.assertEqual(
            self.runner._command(self.runner.COVERAGE_STEP)[-2:], ["cover", "--changed"]
        )

    def test_a_source_change_puts_the_step_in_scope(self):
        tree, index = self.changed("bookwright/src/python/make.py")
        with tree, index:
            self.assertTrue(self.runner.covers_source())

    def test_a_docs_only_change_has_nothing_to_judge(self):
        tree, index = self.changed("bookwright/docs/managements/plan.md")
        with tree, index:
            self.assertFalse(self.runner.covers_source())

    def test_the_pushed_range_counts_after_the_commit_is_made(self):
        """At push time the tree is clean: the range the upstream has not seen is the set."""
        with (
            mock.patch.object(self.runner, "changed_files", return_value=[]),
            mock.patch.object(
                self.runner, "pushed_files", return_value=["bookwright/src/python/make.py"]
            ),
        ):
            self.assertTrue(self.runner.covers_source())

    def test_a_staged_run_leaves_the_coverage_step_to_the_push(self):
        """The tier a commit pays is priced in seconds; the suite re-measure is a push cost."""
        steps = []

        def fake(step, *_args, **_kwargs):
            steps.append(step)
            return {"step": step, "code": 0}

        with (
            mock.patch.object(self.runner, "covers_source", return_value=True),
            mock.patch.object(self.runner, "run_step", side_effect=fake),
            mock.patch.object(self.runner._record, "borrowed_from_tier", return_value=()),
            mock.patch.object(self.runner, "_repeated_run", return_value={}),
            redirect_stdout(io.StringIO()),
        ):
            self.runner.run("quick", staged=True, archive=False)
        self.assertNotIn(self.runner.COVERAGE_STEP, steps)

    def test_coverage_marks_the_process_it_starts(self):
        """The guard reads `COVERAGE_RUN`; this is the contract it leans on."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        script = os.path.join(folder.name, "probe.py")
        with open(script, "w", encoding="utf-8") as handle:
            handle.write('import os\nprint(os.environ.get("COVERAGE_RUN"))\n')
        run = subprocess.run(
            [sys.executable, "-m", "coverage", "run", script],
            capture_output=True,
            text=True,
            env=dict(os.environ, COVERAGE_FILE=os.path.join(folder.name, ".coverage")),
            check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip(), "true")

    def test_a_run_already_under_coverage_starts_no_second_suite(self):
        """`coverage` marks its child; a gate started from there would start another."""
        steps = []

        def fake(step, *_args, **_kwargs):
            steps.append(step)
            return {"step": step, "code": 0}

        with (
            mock.patch.object(self.runner, "covers_source", return_value=True),
            mock.patch.dict(self.runner.os.environ, {"COVERAGE_RUN": "true"}),
            mock.patch.object(self.runner, "run_step", side_effect=fake),
            mock.patch.object(self.runner._record, "borrowed_from_tier", return_value=()),
            mock.patch.object(self.runner, "_repeated_run", return_value={}),
            redirect_stdout(io.StringIO()),
        ):
            self.runner.run("quick", archive=False)
        self.assertNotIn(self.runner.COVERAGE_STEP, steps)

    def test_a_gate_started_inside_a_test_adds_no_coverage_step(self):
        """`run_step` sets `BOOK_TEST_MODE` for the suite; a nested runner must not measure."""
        steps = []

        def fake(step, *_args, **_kwargs):
            steps.append(step)
            return {"step": step, "code": 0}

        with (
            mock.patch.object(self.runner, "covers_source", return_value=True),
            mock.patch.dict(self.runner.os.environ, {"BOOK_TEST_MODE": "1"}),
            mock.patch.object(self.runner, "run_step", side_effect=fake),
            mock.patch.object(self.runner._record, "borrowed_from_tier", return_value=()),
            mock.patch.object(self.runner, "_repeated_run", return_value={}),
            redirect_stdout(io.StringIO()),
        ):
            self.runner.run("quick", archive=False)
        self.assertNotIn(self.runner.COVERAGE_STEP, steps)

    def test_the_step_comes_after_the_tier_own_steps(self):
        self.assertEqual(
            self.runner.scoped_steps(("lint", "tests"), True),
            ("lint", "tests", self.runner.COVERAGE_STEP),
        )

    def test_a_change_set_without_source_adds_nothing(self):
        self.assertEqual(self.runner.scoped_steps(("lint", "tests"), False), ("lint", "tests"))

    def test_a_run_that_answered_less_is_not_a_repeat(self):
        """A p0 from before this step existed cannot stand in for one that owes it."""
        required = (self.runner.COVERAGE_STEP,)
        with mock.patch.object(
            self.runner._record, "redundant_run", return_value={"ok": True, "steps": []}
        ):
            self.assertEqual(self.runner._repeated_run("p1", False, {}, required), {})
        answered = {"ok": True, "steps": [{"step": self.runner.COVERAGE_STEP}]}
        with (
            mock.patch.object(self.runner._record, "redundant_run", return_value=answered),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.runner._repeated_run("p1", False, {}, required), answered)


class RepoRelativeTest(unittest.TestCase):
    """A path on another drive is printed as itself, not raised as a ValueError."""

    def setUp(self):
        self.runner = _fixture.load_module(BOOK_ROOT, "check_runner")

    def test_a_path_on_another_drive_falls_back_to_itself(self):
        with mock.patch.object(self.runner.os.path, "relpath", side_effect=ValueError("drives")):
            self.assertEqual(self.runner.repo_relative("D:/tmp/x"), "D:/tmp/x")

    def test_a_normal_path_is_relative(self):
        self.assertFalse(os.path.isabs(self.runner.repo_relative(os.path.join(BOOK_ROOT, "src"))))


class AdaptiveTestsStepTest(unittest.TestCase):
    """`tests` spreads across workers only when the machine, the knob and xdist allow.

    The serial command is the compatibility story: no xdist, few CPUs, or a knob asking
    for one worker all leave the argv exactly what ran before.
    """

    def setUp(self):
        self.runner = _fixture.load_module(BOOK_ROOT, "check_runner")

    def command(self, workers: object, xdist: bool = True, cpus: int = 16) -> list[str]:
        """The argv `tests_command` builds, with the environment CI sets removed.

        The Windows job exports `BOOK_TEST_WORKERS=1` for the whole run, and the ambient
        value would override the knob these cases are about; the platform is pinned POSIX
        here because the Windows answer has its own case.
        """
        available = {"pytest": object(), "xdist": object() if xdist else None}
        with (
            mock.patch.object(
                self.runner.importlib.util,
                "find_spec",
                side_effect=lambda name: available.get(name),
            ),
            mock.patch.dict(self.runner._config.THRESHOLDS, {"test_workers": workers}),
            mock.patch.dict(os.environ, {}, clear=False),
            mock.patch.object(self.runner._parallel, "usable_cpus", return_value=cpus),
            mock.patch.object(self.runner._parallel, "windows", return_value=False),
        ):
            os.environ.pop("BOOK_TEST_WORKERS", None)
            return self.runner.tests_command("tier_fast")

    def test_a_large_machine_runs_the_suite_in_one_process_per_file(self):
        command = self.command(0)
        self.assertEqual(command[5:9], ["-n", "4", "--dist", "loadfile"])
        self.assertEqual(command[-2:], ["-m", "tier_fast"])

    def test_windows_runs_the_suite_serially(self):
        """A sharded run on the Windows runner hangs before its first output line."""
        available = {"pytest": object(), "xdist": object()}
        with (
            mock.patch.object(
                self.runner.importlib.util,
                "find_spec",
                side_effect=lambda name: available.get(name),
            ),
            mock.patch.dict(self.runner._config.THRESHOLDS, {"test_workers": 0}),
            mock.patch.object(self.runner._parallel, "used_cpus", return_value=16, create=True),
            mock.patch.object(self.runner._parallel, "usable_cpus", return_value=16),
            mock.patch.object(self.runner._parallel, "windows", return_value=True),
        ):
            command = self.runner.tests_command("tier_fast")
        self.assertNotIn("-n", command)

    def test_a_knob_asking_for_one_worker_keeps_the_serial_command(self):
        self.assertEqual(
            self.command(1),
            [self.runner.PY, "-m", "pytest", self.runner.test_rel(), "-q", "-m", "tier_fast"],
        )

    def test_without_xdist_the_command_is_the_one_that_ran_before(self):
        self.assertNotIn("-n", self.command(0, xdist=False))

    def test_a_small_machine_does_not_start_workers(self):
        self.assertNotIn("-n", self.command(0, cpus=2))

    def test_the_worker_count_is_bounded_by_the_cap_and_never_below_one(self):
        parallel = self.runner._parallel
        # the arithmetic below is POSIX; Windows answers 1 by design and has its own case
        with (
            mock.patch.object(parallel, "usable_cpus", return_value=16),
            mock.patch.object(parallel, "windows", return_value=False),
        ):
            self.assertEqual(parallel.test_workers(None), 4)
            self.assertEqual(parallel.test_workers(2), 2)
            self.assertEqual(parallel.test_workers(9), parallel.TEST_MAX_WORKERS)
            self.assertEqual(parallel.test_workers(-3), 1)


class PruneAndPrintTests(unittest.TestCase):
    """Two exits with nothing to do: no log directory, and `--print-tests`."""

    def setUp(self):
        self.record = _fixture.load_module(BOOK_ROOT, "check_record")
        self.runner = _fixture.load_module(BOOK_ROOT, "check_runner")

    def test_a_missing_log_directory_has_nothing_to_prune(self):
        missing = os.path.join(tempfile.mkdtemp(), "absent")
        with mock.patch.object(self.record._log, "retention_days", return_value=14):
            self.assertIsNone(self.record._prune_logs(missing, datetime.datetime(2026, 1, 1)))

    def test_print_tests_names_one_file_per_module(self):
        out = io.StringIO()
        with (
            mock.patch.object(self.runner, "changed_files", return_value=["a.py"]),
            mock.patch.object(self.runner, "tests_for_change", return_value=["test_a"]),
            redirect_stdout(out),
        ):
            self.assertEqual(self.runner.main(["--print-tests"]), 0)
        self.assertTrue(out.getvalue().strip().endswith(os.path.join("test", "test_a.py")))

    def test_the_last_duration_per_mode_comes_from_the_history(self):
        rows = [
            {"mode": "p0", "seconds": 90.0},
            {"mode": "p0", "seconds": 80.0},
            {"mode": "p1", "seconds": 120.0},
        ]
        with mock.patch.object(self.record.importlib, "import_module") as imp:
            imp.return_value.history.return_value = rows
            self.assertEqual(self.record.last_durations(), {"p0": 90.0, "p1": 120.0})

    def test_estimate_prints_the_history_and_runs_nothing(self):
        out = io.StringIO()
        with (
            mock.patch.object(self.record, "last_durations", return_value={"p0": 98.0}),
            mock.patch.object(self.runner, "run") as run,
            redirect_stdout(out),
        ):
            self.assertEqual(self.runner.main(["--estimate"]), 0)
        run.assert_not_called()
        self.assertIn("p0: 98s", out.getvalue())

    def test_estimate_without_history_says_so(self):
        out = io.StringIO()
        with (
            mock.patch.object(self.record, "last_durations", return_value={}),
            redirect_stdout(out),
        ):
            self.assertEqual(self.runner.main(["--estimate"]), 0)
        self.assertIn("no run history yet", out.getvalue())

    def test_a_repeat_of_a_passing_run_on_the_same_tree_is_reused(self):
        now = datetime.datetime(2026, 11, 30, 12, 0)
        previous = {
            "ok": True,
            "seconds": 95.0,
            "started_at": "2026-11-30T11:55:00",
            "git": {"commit": "abc", "dirty": False},
        }
        with (
            mock.patch.object(self.record, "last_run", return_value=previous),
            mock.patch.object(
                self.record, "git_state", return_value={"commit": "abc", "dirty": False}
            ),
        ):
            self.assertEqual(self.record.redundant_run("p1", now), previous)

    def test_a_failed_run_dirty_tree_or_other_commit_is_worth_running(self):
        now = datetime.datetime(2026, 11, 30, 12, 0)
        previous = {
            "ok": True,
            "seconds": 95.0,
            "started_at": "2026-11-30T11:55:00",
            "git": {"commit": "abc", "dirty": False},
        }
        clean = {"commit": "abc", "dirty": False}
        for last, now_state in (
            (dict(previous, ok=False), clean),
            (previous, {"commit": "abc", "dirty": True}),
            (previous, {"commit": "def", "dirty": False}),
        ):
            with (
                mock.patch.object(self.record, "last_run", return_value=last),
                mock.patch.object(self.record, "git_state", return_value=now_state),
            ):
                self.assertEqual(self.record.redundant_run("p1", now), {})

    def test_the_window_expires(self):
        now = datetime.datetime(2026, 11, 30, 12, 0)
        previous = {
            "ok": True,
            "seconds": 95.0,
            "started_at": "2026-11-30T11:00:00",
            "git": {"commit": "abc", "dirty": False},
        }
        with (
            mock.patch.object(self.record, "last_run", return_value=previous),
            mock.patch.object(
                self.record, "git_state", return_value={"commit": "abc", "dirty": False}
            ),
        ):
            self.assertEqual(self.record.redundant_run("p1", now), {})

    def test_a_journal_line_that_is_not_json_is_skipped(self):
        when = datetime.datetime(2026, 11, 30, 12, 0)
        journal = self.record.report_paths("p0", when)[1]
        with open(journal, "w", encoding="utf-8") as fh:
            fh.write('{"ok": true, "seconds": 70.0}\n{not json\n')
        self.assertEqual(self.record.last_run("p0", when), {"ok": True, "seconds": 70.0})

    def test_a_journal_of_something_else_reads_as_no_run(self):
        when = datetime.datetime(2026, 11, 30, 12, 0)
        journal = self.record.report_paths("p0", when)[1]
        with open(journal, "w", encoding="utf-8") as fh:
            fh.write("[1, 2]\n")
        self.assertEqual(self.record.last_run("p0", when), {})

    def test_a_journal_that_cannot_be_read_reads_as_no_run(self):
        when = datetime.datetime(2026, 11, 30, 12, 0)
        with mock.patch.object(self.record._fsutil, "read_text", side_effect=OSError("denied")):
            self.assertEqual(self.record.last_run("p0", when), {})

    def test_a_journal_that_is_not_there_reads_as_no_run(self):
        self.assertEqual(
            self.record.last_run("no-such-mode", datetime.datetime(2026, 11, 30, 12, 0)), {}
        )

    def test_an_unreadable_timestamp_is_worth_running(self):
        now = datetime.datetime(2026, 11, 30, 12, 0)
        previous = {
            "ok": True,
            "seconds": 95.0,
            "started_at": "not a date",
            "git": {"commit": "abc", "dirty": False},
        }
        with (
            mock.patch.object(self.record, "last_run", return_value=previous),
            mock.patch.object(
                self.record, "git_state", return_value={"commit": "abc", "dirty": False}
            ),
        ):
            self.assertEqual(self.record.redundant_run("p1", now), {})

    def test_a_run_without_a_recorded_commit_is_worth_running(self):
        now = datetime.datetime(2026, 11, 30, 12, 0)
        previous = {"ok": True, "seconds": 95.0, "started_at": "2026-11-30T11:55:00", "git": {}}
        with (
            mock.patch.object(self.record, "last_run", return_value=previous),
            mock.patch.object(
                self.record, "git_state", return_value={"commit": "abc", "dirty": False}
            ),
        ):
            self.assertEqual(self.record.redundant_run("p1", now), {})

    def test_force_skips_the_guard(self):
        with mock.patch.object(self.record, "redundant_run") as redundant:
            self.assertEqual(self.runner._repeated_run("p1", True, {}), {})
        redundant.assert_not_called()

    def test_a_skipped_run_returns_the_previous_summary(self):
        previous = {"ok": True, "seconds": 95.0}
        with (
            mock.patch.object(self.record, "redundant_run", return_value=previous),
            mock.patch.object(self.runner, "covers_source", return_value=False),
            mock.patch.object(self.runner, "run_step") as step,
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.runner.run("p1"), previous)
        step.assert_not_called()

    def test_a_format_only_change_is_the_churn(self):
        def fake(cmd, **_kwargs):
            return mock.Mock(stdout="a.py\nb.py\n" if "-w" not in cmd else "b.py\n")

        with mock.patch.object(self.runner.subprocess, "run", side_effect=fake):
            self.assertEqual(self.runner.churn_files(), ["a.py"])

    def test_churn_mode_prints_the_revert_line(self):
        out = io.StringIO()
        with (
            mock.patch.object(self.runner, "churn_files", return_value=["a.py"]),
            redirect_stdout(out),
        ):
            self.assertEqual(self.runner.main(["--churn"]), 1)
        self.assertIn("git checkout -- a.py", out.getvalue())

    def test_churn_mode_is_quiet_when_the_tree_is_clean(self):
        out = io.StringIO()
        with mock.patch.object(self.runner, "churn_files", return_value=[]), redirect_stdout(out):
            self.assertEqual(self.runner.main(["--churn"]), 0)
        self.assertEqual(out.getvalue().strip(), "")


class FingerprintReuseTest(unittest.TestCase):
    """Content fingerprints and same-input step reuse replace the HEAD guard."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.record = _fixture.load_module(self.root, "check_record")
        self.runner = _fixture.load_module(self.root, "check_runner")

    def write(self, name: str, text: str) -> str:
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_content_fingerprint_moves_with_bytes_and_missing_files(self):
        first = self.write("a.txt", "one")
        second = self.write("b.txt", "two")
        paths = [os.path.basename(first), os.path.basename(second)]
        base = self.record.content_fingerprint(self.tmp.name, paths)
        self.assertEqual(
            base, self.record.content_fingerprint(self.tmp.name, list(reversed(paths)))
        )
        self.assertNotEqual(base, self.record.content_fingerprint(self.tmp.name, paths, "extra"))
        self.assertNotEqual(
            base,
            self.record.content_fingerprint(self.tmp.name, [paths[0], "gone.txt"]),
        )
        self.assertNotEqual(base, self.record.content_fingerprint(self.tmp.name, [paths[0]]))
        self.assertEqual(self.record.content_fingerprint(self.tmp.name, []), "")

    def test_tracked_files_handles_git_output_and_failure(self):
        ok = mock.Mock(returncode=0, stdout="a.py\n\nb.py\n")
        with mock.patch.object(self.record.subprocess, "run", return_value=ok):
            self.assertEqual(self.record.tracked_files(self.root), ["a.py", "b.py"])
        bad = mock.Mock(returncode=1, stdout="a.py\\n")
        with mock.patch.object(self.record.subprocess, "run", return_value=bad):
            self.assertEqual(self.record.tracked_files(self.root), [])

    def test_scope_fingerprint_narrows_and_keeps_infra(self):
        self.write("a.py", "a")
        self.write("docs.md", "d")
        self.write("pyproject.toml", "p")
        tracked = ["a.py", "docs.md", "pyproject.toml"]

        def classify(path: str) -> str:
            return {"a.py": "code", "docs.md": "docs"}.get(path, "infra")

        self.assertEqual(
            self.record.scope_fingerprint(self.tmp.name, tracked, None, classify),
            self.record.content_fingerprint(self.tmp.name, tracked),
        )
        narrowed = self.record.scope_fingerprint(self.tmp.name, tracked, ("docs",), classify)
        self.assertEqual(
            narrowed,
            self.record.content_fingerprint(self.tmp.name, ["docs.md", "pyproject.toml"]),
        )

    def journal(self, payloads: list[dict]) -> str:
        directory = os.path.join(self.tmp.name, "logs")
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, "check-p1-2026-12-15.jsonl")
        with open(path, "w", encoding="utf-8") as handle:
            for payload in payloads:
                handle.write(json.dumps(payload) + "\n")
            handle.write("not-json\n")
        return directory

    def test_passed_step_finds_the_newest_matching_step(self):
        when = datetime.datetime(2026, 12, 15, 12, 0)
        old = {
            "started_at": "2026-12-15T11:50:00",
            "step_fingerprints": {"tests": "fp"},
            "steps": [{"step": "tests", "code": 1, "seconds": 1.0}],
        }
        new = {
            "started_at": "2026-12-15T11:58:00",
            "step_fingerprints": {"tests": "fp"},
            "steps": [{"step": "lint", "code": 0}, {"step": "tests", "code": 0, "seconds": 2.0}],
        }
        older = {
            "started_at": "2026-12-15T11:57:00",
            "step_fingerprints": {"tests": "fp"},
            "steps": [{"step": "tests", "code": 0, "seconds": 1.5}],
        }
        other = {
            "started_at": "2026-12-15T11:59:00",
            "step_fingerprints": {"tests": "other"},
            "steps": [{"step": "tests", "code": 0}],
        }
        directory = self.journal([old, {}, new, older, other])
        with mock.patch.object(
            self.record,
            "report_paths",
            return_value=(os.path.join(directory, "x.log"), os.path.join(directory, "y.jsonl")),
        ):
            row = self.record.passed_step("tests", "fp", when)
        self.assertEqual(row["seconds"], 2.0)
        self.assertEqual(
            self.record.passed_step("tests", "fp", when + datetime.timedelta(hours=1)), {}
        )
        self.assertEqual(self.record.passed_step("tests", "", when), {})

    def test_same_input_steps_honours_force_skip_and_tests_report(self):
        with mock.patch.object(self.record, "passed_step", return_value={"step": "lint"}):
            self.assertEqual(
                self.record.same_input_steps(
                    ("lint",), {"lint": "fp"}, True, {}, datetime.datetime.now()
                ),
                {},
            )
            self.assertEqual(
                self.record.same_input_steps(
                    ("lint",), {"lint": "fp"}, False, {"only": "x"}, datetime.datetime.now()
                ),
                {},
            )
            self.assertEqual(
                self.record.same_input_steps(
                    ("build", "lint", "none"),
                    {"build": "fp", "lint": "fp"},
                    False,
                    {},
                    datetime.datetime.now(),
                ),
                {"lint": {"step": "lint"}},
            )
            self.assertEqual(
                self.record.same_input_steps(
                    ("tests",), {"tests": "fp"}, False, {}, datetime.datetime.now(), False
                ),
                {},
            )

    def test_redundant_run_uses_the_fingerprint_when_both_carry_one(self):
        now = datetime.datetime(2026, 12, 15, 12, 0)
        previous = {
            "ok": True,
            "seconds": 10.0,
            "started_at": "2026-12-15T11:58:00",
            "fingerprint": "fp",
            "git": {"commit": "abc", "dirty": True},
        }
        with mock.patch.object(self.record, "last_run", return_value=previous):
            self.assertEqual(self.record.redundant_run("p1", now, fingerprint="fp"), previous)
            self.assertEqual(self.record.redundant_run("p1", now, fingerprint="other"), {})
            self.assertEqual(self.record.redundant_run("p1", now), {})

    def test_runner_fingerprint_reads_the_step_domain_scope(self):
        with mock.patch.object(self.runner._record, "tracked_files", return_value=["a.py"]):
            with mock.patch.object(
                self.runner._record, "scope_fingerprint", return_value="fp"
            ) as scope:
                self.assertEqual(self.runner._fingerprint("p1", "lint", ["cmd"]), "fp")
            self.assertEqual(
                scope.call_args.args[2], self.runner._record.STEP_FINGERPRINT_DOMAINS["lint"]
            )


if __name__ == "__main__":
    unittest.main()
