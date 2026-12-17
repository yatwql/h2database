#!/usr/bin/env python3
"""Branch coverage for the check runner: step selection, scoping and reporting."""

from __future__ import annotations

import datetime
import glob
import io
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:infra", "tier:fast")

_fixture.ensure_tools_path()


class OtherBookChangeTest(unittest.TestCase):
    """A neighbour book's change is not this book's infrastructure."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(os.path.join(self.tmp.name, "book-a"))
        self.other = _fixture.build_book(os.path.join(self.tmp.name, "book-b"))
        self.runner = _fixture.load_module(self.root, "check_runner")

    def relative(self, root: str, *parts: str) -> str:
        return os.path.relpath(os.path.join(root, *parts), self.runner.repo_root()).replace(
            os.sep, "/"
        )

    def test_a_change_in_the_other_book_is_its_own_domain(self):
        changed = self.relative(self.other, "data", "manuscript", "ch1-test.md")
        self.assertEqual(self.runner.domain_of(changed), "other-book")

    def test_it_does_not_pull_this_books_gates_in(self):
        changed = self.relative(self.other, "data", "manuscript", "ch1-test.md")
        self.assertEqual(self.runner.gates_for_change([changed]), "")

    def test_an_absolute_path_is_classified_the_same_way(self):
        changed = os.path.join(self.other, "docs", "managements", "plan.md")
        self.assertEqual(self.runner.domain_of(changed), "other-book")
        own = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        self.assertNotEqual(self.runner.domain_of(own), "other-book")

    def test_a_path_outside_every_book_stays_infrastructure(self):
        self.assertEqual(self.runner.domain_of("README.md"), "infra")

    def test_a_change_in_this_book_still_maps_to_its_own_domain(self):
        changed = self.relative(self.root, "data", "manuscript", "ch1-test.md")
        self.assertNotEqual(self.runner.domain_of(changed), "other-book")


class CommandTableTest(unittest.TestCase):
    """One command per step, and a clear refusal for anything else."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.runner = _fixture.load_module(self.root, "check_runner")

    def joined(self, step: str, **kwargs) -> str:
        command = self.runner._command(step, **kwargs)
        return " ".join(command or [])

    def test_the_fixed_steps_name_their_tool(self):
        self.assertIn("make.py", self.joined("fast-gates"))
        self.assertIn("--keep-going", self.joined("gates"))
        self.assertIn("tier_slow", self.joined("slow"))  # the slow half, not a full rerun
        self.assertIn("order_dependence.py", self.joined("order"))
        self.assertIn("deliver", self.joined("deliver"))

    def test_lint_prefers_the_pinned_module_then_the_paths(self):
        with mock.patch.object(self.runner.importlib.util, "find_spec", return_value=object()):
            self.assertIn("ruff", self.joined("lint"))
        with (
            mock.patch.object(self.runner.importlib.util, "find_spec", return_value=None),
            mock.patch.object(
                self.runner.shutil, "which", side_effect=lambda name: "/usr/bin/" + name
            ),
        ):
            self.assertTrue(self.joined("lint").startswith("ruff"))

    def test_lint_is_skipped_when_no_ruff_is_installed(self):
        with (
            mock.patch.object(self.runner.importlib.util, "find_spec", return_value=None),
            mock.patch.object(self.runner.shutil, "which", return_value=None),
        ):
            self.assertIsNone(self.runner._command("lint"))

    def test_lint_changed_only_lists_python_files(self):
        code = os.path.join(self.root, "src", "python", "make.py")
        docs = os.path.join(self.root, "docs", "x.md")
        with mock.patch.object(self.runner, "scoped_changes", return_value=[code, docs]):
            self.assertIn("make.py", self.joined("lint-changed"))
        with mock.patch.object(self.runner, "scoped_changes", return_value=[docs]):
            self.assertIsNone(self.runner._command("lint-changed"))

    def test_changed_steps_are_skipped_when_nothing_is_affected(self):
        with mock.patch.object(self.runner, "scoped_changes", return_value=[]):
            self.assertIsNone(self.runner._command("gates-changed"))
            self.assertIsNone(self.runner._command("tests-changed"))

    def test_changed_steps_scope_the_run(self):
        """A changed path decides which gates and tests run.

        The scope table is pinned here: this case is about what the runner does with a
        match, not about how the table resolves against whichever book is active.
        """
        changed = [os.path.join(self.root, "src", "python", "audit", "structure.py")]
        scopes = ((os.path.join(self.root, "src", "python") + "/", "code", "architecture"),)
        with (
            mock.patch.object(self.runner, "path_scopes", return_value=scopes),
            mock.patch.object(self.runner, "scoped_changes", return_value=changed),
        ):
            self.assertIn("--only", self.joined("gates-changed"))
            with mock.patch.object(
                self.runner, "tests_for_change", return_value=["test_audit_structure_mutations"]
            ):
                self.assertIn("test_audit_structure_mutations", self.joined("tests-changed"))


class ScopingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.runner = _fixture.load_module(self.root, "check_runner")
        tests_dir = os.path.join(self.root, "src", "test")
        os.makedirs(tests_dir, exist_ok=True)
        for name in ("test_source_refs.py", "test_make.py", "test_check_runner_flow.py"):
            with open(os.path.join(tests_dir, name), "w", encoding="utf-8") as fh:
                fh.write("")

    def fragment(self, domain: str) -> str:
        """A path the classifier recognises as ``domain`` for this fixture root."""
        for prefix, name in self.runner.domain_rows():
            if name == domain:
                return prefix + "x.py"
        raise AssertionError(f"no prefix for {domain}")

    def test_a_path_is_classified_by_its_prefix(self):
        self.assertEqual(self.runner.domain_of(self.fragment("docs")), "docs")
        self.assertEqual(self.runner.domain_of(self.fragment("code")), "code")
        self.assertEqual(self.runner.domain_of(".github/workflows/bookwright.yml"), "infra")

    def test_scoping_filters_the_changed_set(self):
        changed = [self.fragment("docs"), self.fragment("code")]
        with mock.patch.object(self.runner, "changed_files", return_value=changed):
            self.assertEqual(self.runner.scoped_changes(), changed)
            self.assertEqual(self.runner.scoped_changes(("docs",)), [self.fragment("docs")])

    def test_gates_for_a_change_are_collected_without_duplicates(self):
        gates = self.runner.gates_for_change([self.fragment("code"), self.fragment("code")])
        names = gates.split(",")
        self.assertEqual(len(names), len(set(names)))
        self.assertIn("architecture", names)

    def test_a_source_change_maps_to_its_own_test_modules(self):
        module = os.path.join(self.root, "src", "python", "audit", "source_refs.py")
        modules = self.runner.tests_for_change([module])
        self.assertIn("test_source_refs", modules)

    def test_a_changed_test_module_selects_itself(self):
        module = os.path.join(self.root, "src", "test", "test_make.py")
        modules = self.runner.tests_for_change([module])
        self.assertEqual(modules, ["test_make"])

    def test_modules_that_spawn_the_runner_are_excluded(self):
        module = os.path.join(self.root, "src", "test", "test_check_runner_flow.py")
        modules = self.runner.tests_for_change([module])
        self.assertEqual(modules, [])

    def test_changed_files_merges_tracked_and_untracked(self):
        def fake_run(command, **_kwargs):
            if "--name-only" in command:
                return subprocess.CompletedProcess(command, 0, "a.py\n\n", "")
            return subprocess.CompletedProcess(command, 0, "b.py\n", "")

        with mock.patch.object(self.runner.subprocess, "run", side_effect=fake_run):
            self.assertEqual(self.runner.changed_files(), ["a.py", "b.py"])

    def test_git_being_absent_yields_no_changes(self):
        with mock.patch.object(self.runner.subprocess, "run", side_effect=OSError("no git")):
            self.assertEqual(self.runner.changed_files(), [])


class RunStepTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.runner = _fixture.load_module(self.root, "check_runner")
        self.log = os.path.join(self.root, "logs", "run.log")

    def test_a_failure_prints_the_tail_of_the_output(self):
        failed = subprocess.CompletedProcess(["x"], 1, "line1\nline2\n", "")
        buffer = io.StringIO()
        with (
            mock.patch.object(self.runner.subprocess, "run", return_value=failed),
            redirect_stdout(buffer),
        ):
            result = self.runner.run_step("gates", self.log)
        self.assertEqual(result["code"], 1)
        self.assertIn("line2", buffer.getvalue())

    def test_a_timeout_is_reported_as_124(self):
        error = subprocess.TimeoutExpired(["x"], 1)
        buffer = io.StringIO()
        with (
            mock.patch.object(self.runner.subprocess, "run", side_effect=error),
            redirect_stdout(buffer),
        ):
            result = self.runner.run_step("gates", self.log, timeout=1)
        self.assertEqual(result["code"], 124)
        self.assertEqual(result["timeout"], 1)
        self.assertIn("timeout", buffer.getvalue())

    def test_the_slow_step_sets_the_environment_flag(self):
        ok = subprocess.CompletedProcess(["x"], 0, "", "")
        with (
            mock.patch.object(self.runner.subprocess, "run", return_value=ok) as run,
            redirect_stdout(io.StringIO()),
        ):
            self.runner.run_step("slow", self.log)
        self.assertEqual(run.call_args.kwargs["env"].get("BOOK_SLOW"), "1")

    def test_the_log_holds_the_command_and_its_output(self):
        ok = subprocess.CompletedProcess(["x"], 0, "hello\n", "")
        with (
            mock.patch.object(self.runner.subprocess, "run", return_value=ok),
            redirect_stdout(io.StringIO()),
        ):
            self.runner.run_step("gates", self.log)
        with open(self.log, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("hello", text)
        self.assertIn("rc=0", text)

    def test_an_unwritable_log_is_not_fatal(self):
        ok = subprocess.CompletedProcess(["x"], 0, "", "")
        with (
            mock.patch.object(self.runner.subprocess, "run", return_value=ok),
            mock.patch.object(self.runner._fsutil, "ensure_dir", side_effect=OSError("read-only")),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.runner.run_step("gates", self.log)["code"], 0)


class ArtifactGuardTest(unittest.TestCase):
    """A cached run answers for the delivery it produced, or it does not answer.

    `dist/` is gitignored, so a passing `p2` whose `deliver` never ran, one that
    shipped another manuscript, and one that shipped this one are the same revision on
    the same clean tree. The run's own record of what it produced is the difference.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.record = _fixture.load_module(self.root, "check_record")
        self.runner = _fixture.load_module(self.root, "check_runner")
        self.when = datetime.datetime(2026, 11, 30, 12, 0)

    def previous(self, **overrides) -> dict:
        base = {
            "ok": True,
            "seconds": 95.0,
            "started_at": "2026-11-30T11:55:00",
            "git": {"commit": "abc", "dirty": False},
            "steps": [{"step": "build", "code": 0}, {"step": "deliver", "code": 0}],
            "artifacts": {"merged.md": 10},
        }
        base.update(overrides)
        return base

    def stale(self) -> dict:
        return {"commit": "abc", "dirty": False}

    def write_artifact(self, name: str, mtime: float = 0.0) -> str:
        path = os.path.join(self.record._config.DIST_DIR, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("payload")
        if mtime:
            os.utime(path, (mtime, mtime))
        return path

    def reuse(self, previous: dict) -> dict:
        with (
            mock.patch.object(self.record, "last_run", return_value=previous),
            mock.patch.object(self.record, "git_state", return_value=self.stale()),
        ):
            return self.record.redundant_run("p2", self.when)

    def test_a_cached_run_whose_artifact_is_gone_is_worth_running(self):
        self.assertEqual(self.reuse(self.previous()), {})

    def test_an_artifact_record_with_an_unreadable_start_time_is_not_intact(self):
        self.assertFalse(self.record.artifacts_intact(self.previous(started_at="not-a-date")))

    def test_a_cached_run_whose_artifact_is_older_than_it_is_worth_running(self):
        started = datetime.datetime.fromisoformat("2026-11-30T11:55:00").timestamp()
        self.write_artifact("merged.md", started - 60)
        self.assertEqual(self.reuse(self.previous()), {})

    def test_a_cached_run_answers_while_its_artifact_is_still_there(self):
        started = datetime.datetime.fromisoformat("2026-11-30T11:55:00").timestamp()
        self.write_artifact("merged.md", started + 3)
        self.assertEqual(self.reuse(self.previous()), self.previous())

    def test_a_run_states_the_artifacts_it_left_behind(self):
        for path in self.runner.artifact_paths("build"):
            self.write_artifact(os.path.basename(path), 1.0)
        ok = {"step": "build", "code": 0, "seconds": 0.1}
        with (
            mock.patch.object(self.runner, "run_step", return_value=ok),
            redirect_stdout(io.StringIO()),
        ):
            summary = self.runner.run("p1", only="build", archive=False)
        self.assertEqual(
            sorted(summary["artifacts"]),
            sorted(os.path.basename(path) for path in self.runner.artifact_paths("build")),
        )


class LanesTest(unittest.TestCase):
    """The lanes of a tier: what runs together, and what each lane keeps in order."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.lanes = _fixture.load_module(self.root, "check_lanes")
        self.runner = _fixture.load_module(self.root, "check_runner")
        # the push-only coverage step would run the real suite from inside a case:
        # the git state of the checkout is not the subject here
        no_coverage = mock.patch.object(self.runner, "covers_source", return_value=False)
        no_coverage.start()
        self.addCleanup(no_coverage.stop)

    def ok(self, step: str) -> dict:
        return {"step": step, "code": 0, "seconds": 0.0}

    def test_the_lanes_run_at_the_same_time(self):
        together = threading.Barrier(2, timeout=5)

        def execute(step: str) -> dict:
            if step in ("build", "slow"):
                together.wait()
            return self.ok(step)

        results = self.lanes.run_lanes(((("build",), ("slow",)),), ("build", "slow"), execute)
        self.assertEqual([row["step"] for row in results], ["build", "slow"])

    def test_order_inside_a_lane_is_kept_and_the_results_keep_the_tiers_order(self):
        def execute(step: str) -> dict:
            return self.ok(step)

        results = self.lanes.run_lanes(
            ((("tests", "order"), ("slow",)),), ("tests", "slow", "order"), execute
        )
        # `order` waits for the report `tests` writes; the record still reads in the
        # tier's order, not in whatever order the lanes happened to finish
        self.assertEqual([row["step"] for row in results], ["tests", "slow", "order"])

    def test_a_failure_stops_the_lanes_from_starting_anything_new(self):
        seen = []

        def execute(step: str) -> dict:
            seen.append(step)
            return {"step": step, "code": 1 if step == "slow" else 0, "seconds": 0.0}

        results = self.lanes.run_lanes(
            ((("build",), ("slow",)), (("deliver",),)),
            ("build", "slow", "deliver"),
            execute,
        )
        self.assertNotIn("deliver", seen)
        self.assertEqual([row["step"] for row in results if row["code"]], ["slow"])

    def test_the_next_phase_starts_only_after_this_one_has_finished(self):
        seen = []
        lanes_done = threading.Barrier(2, timeout=5)

        def execute(step: str) -> dict:
            if step in ("build", "slow"):
                lanes_done.wait()
            seen.append(step)
            return self.ok(step)

        results = self.lanes.run_lanes(
            ((("build",), ("slow",)), (("deliver",),)),
            ("build", "slow", "deliver"),
            execute,
        )
        # the barrier proves both lanes were in flight at once; `deliver` then writes
        # the artifacts nothing else may be building
        self.assertEqual(seen[-1], "deliver")
        self.assertEqual([row["step"] for row in results], ["build", "slow", "deliver"])

    def test_an_exception_from_a_step_is_raised_in_the_caller(self):
        def execute(step: str) -> dict:
            raise RuntimeError(f"{step} exploded")

        with self.assertRaises(RuntimeError):
            self.lanes.run_lanes(((("build",),),), ("build",), execute)

    def test_only_the_release_tier_is_split_into_phases(self):
        self.assertNotIn("p0", self.runner.PHASES)
        self.assertIn(("lint", "gates"), self.runner.PHASES["p1"][1])
        self.assertIn(("tests", "cover-changed"), self.runner.PHASES["mixed"][0])
        steps = self.runner.MODES["p2"][1]
        # `deliver` writes the pdf/epub `artifact-gates` reads, and it may not run beside
        # a pytest session (those snapshot `dist/` and fail on a neighbour's write).
        # `order` runs both of its passes itself, so it is nobody's second step
        self.assertEqual(
            self.runner.phases_for("p2", steps),
            (
                (("build",),),
                (("deliver",), ("lint", "gates")),
                (("tests",), ("order",), ("slow",), ("artifact-gates",)),
                (("cover",),),
            ),
        )

    def test_a_narrowed_release_keeps_only_the_steps_it_names(self):
        self.assertEqual(
            self.runner.phases_for("p2", ("tests", "order")),
            ((("tests",), ("order",)),),
        )
        self.assertEqual(self.runner.phases_for("p2", ()), ())
        self.assertEqual(self.runner.phases_for("p0", ("lint", "tests")), ((("lint", "tests"),),))
        # a step the table does not place still runs, in its own phase at the end
        self.assertEqual(
            self.runner.phases_for("p2", ("deliver", "lint")),
            ((("deliver",), ("lint",)),),
        )
        self.assertEqual(
            self.runner.phases_for("p2", ("deliver", "stray")),
            ((("deliver",),), (("stray",),)),
        )


class CrossTierReuseTest(unittest.TestCase):
    """A passing `p1` answers three of `p2`'s steps, and never the other three."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.lanes = _fixture.load_module(self.root, "check_lanes")
        self.record = _fixture.load_module(self.root, "check_record")
        self.runner = _fixture.load_module(self.root, "check_runner")
        # the push-only coverage step would run the real suite from inside a case:
        # the git state of the checkout is not the subject here
        no_coverage = mock.patch.object(self.runner, "covers_source", return_value=False)
        no_coverage.start()
        self.addCleanup(no_coverage.stop)

    def p1(self, *steps: str) -> dict:
        return {
            "ok": True,
            "seconds": 95.0,
            "started_at": "2026-11-30T11:55:00",
            "marker": "not tier_slow",
            "git": {"commit": "abc", "dirty": False},
            "steps": [{"step": step, "code": 0} for step in steps],
        }

    def release_steps(self, previous: dict, **kwargs) -> list[str]:
        seen = []

        def fake_step(step, log_path, timeout=0, marker="", domains=None, junit="", measured=False):
            seen.append(step)
            return {"step": step, "code": 0, "seconds": 0.0}

        def fake_redundant(mode, _when, _selection=None, *_args):
            return previous if mode == "p1" else {}

        with (
            mock.patch.object(self.record, "redundant_run", side_effect=fake_redundant),
            # the coverage step a push adds is not what this test asks about
            mock.patch.object(self.runner, "covers_source", return_value=False),
            mock.patch.object(self.runner, "run_step", side_effect=fake_step),
            redirect_stdout(io.StringIO()),
        ):
            summary = self.runner.run("p2", archive=False, **kwargs)
        # the lanes finish in whatever order they can; the record keeps the tier's order
        executed = [row["step"] for row in summary["steps"]]
        self.assertEqual(sorted(seen), sorted(executed))
        return executed

    def test_a_passing_p1_answers_lint_gates_and_tests_for_the_release(self):
        previous = self.p1("build", "lint", "gates", "tests")
        # and only those: the slow suite, the order probe and the artifacts are this
        # tier's own work
        self.assertEqual(
            self.release_steps(previous),
            ["build", "slow", "cover", "order", "deliver", "artifact-gates"],
        )

    def test_a_p1_that_only_linted_answers_only_that(self):
        previous = self.p1("lint")
        self.assertEqual(
            self.release_steps(previous),
            ["build", "gates", "tests", "slow", "cover", "order", "deliver", "artifact-gates"],
        )

    def test_a_p1_with_another_marker_is_not_the_same_selection(self):
        previous = dict(self.p1("build", "lint", "gates", "tests"), marker="tier_fast")
        self.assertEqual(
            self.release_steps(previous),
            [
                "build",
                "lint",
                "gates",
                "tests",
                "slow",
                "cover",
                "order",
                "deliver",
                "artifact-gates",
            ],
        )

    def test_a_narrowed_release_borrows_nothing(self):
        previous = self.p1("build", "lint", "gates", "tests")
        self.assertEqual(self.release_steps(previous, only="tests"), ["tests"])

    def test_deliver_shares_its_phase_with_the_build_reading_gates_only(self):
        """`deliver` writes the artifacts: no pytest lane and no artifact gate beside it."""
        with (
            mock.patch.object(self.record, "redundant_run", return_value={}),
            mock.patch.object(self.lanes, "run_lanes", return_value=[]) as run_lanes,
            redirect_stdout(io.StringIO()),
        ):
            self.runner.run("p2", archive=False)
        phases = run_lanes.call_args.args[0]
        self.assertEqual(
            sorted(step for lane in phases[1] for step in lane),
            ["deliver", "gates", "lint"],
        )
        # the gate that reads the delivery judges it after the step that wrote it
        self.assertEqual(phases[2][-1], ("artifact-gates",))

    def test_the_probe_reads_a_borrowed_report_and_runs_its_own_otherwise(self):
        """`order` is its own lane: only a `tests` this run did not run can hand it one."""
        handed: dict[str, str] = {}

        def fake_step(step, log_path, timeout=0, marker="", domains=None, junit="", measured=False):
            handed[step] = junit
            return {"step": step, "code": 0, "seconds": 0.0}

        def borrowed_tests(mode, _when, _selection=None, *_args):
            return self.p1("build", "lint", "gates", "tests") if mode == "p1" else {}

        with (
            mock.patch.object(self.record, "redundant_run", side_effect=borrowed_tests),
            mock.patch.object(self.runner, "run_step", side_effect=fake_step),
            redirect_stdout(io.StringIO()),
        ):
            self.runner.run("p2", archive=False)
            self.assertEqual(handed["order"], self.runner.tests_junit_path())
            self.runner.run("p2", archive=False, force=True)
        # this run's own `tests` writes the report while the probe is already running
        self.assertEqual(handed["order"], "")


class ModesAndSummaryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.record = _fixture.load_module(self.root, "check_record")
        self.runner = _fixture.load_module(self.root, "check_runner")
        # the push-only coverage step would run the real suite from inside a case:
        # the git state of the checkout is not the subject here
        no_coverage = mock.patch.object(self.runner, "covers_source", return_value=False)
        no_coverage.start()
        self.addCleanup(no_coverage.stop)

    def test_historical_names_resolve_to_their_mode(self):
        for alias in ("fast", "full", "release"):
            with self.subTest(alias=alias):
                self.assertIn(self.runner.resolve_mode(alias), self.runner.MODES)

    def test_an_unknown_mode_is_refused(self):
        with self.assertRaises(SystemExit):
            self.runner.resolve_mode("nope")

    def test_quick_mode_caps_the_timeout(self):
        result = self.runner.run("quick", archive=False, marker="", timeout=1800)
        self.assertEqual(result["mode"], "quick")
        self.assertIn("machine", result)

    def test_a_failed_step_stops_the_run_and_is_named(self):
        failure = {"step": "gates", "code": 1, "seconds": 0.1}
        with (
            mock.patch.object(self.runner, "run_step", return_value=failure),
            redirect_stdout(io.StringIO()),
        ):
            summary = self.runner.run("p0", archive=False)
        self.assertFalse(summary["ok"])
        self.assertEqual(summary["failed_step"], "gates")

    def test_a_passing_run_leaves_a_line_in_the_days_journal(self):
        ok = {"step": "lint", "code": 0, "seconds": 0.1}
        with (
            mock.patch.object(self.runner, "run_step", return_value=ok),
            mock.patch.object(self.record, "_record_perf") as record,
            redirect_stdout(io.StringIO()),
        ):
            summary = self.runner.run("p0", archive=True, only="lint")
        logs = os.path.join(self.runner.book_root(), "logs")
        self.assertTrue(os.path.isfile(summary["json"]))
        self.assertTrue(os.path.isfile(summary["log"]))
        self.assertRegex(summary["json"], r"check-p0-\d{4}-\d{2}-\d{2}\.jsonl$")
        self.assertRegex(summary["log"], r"check-p0-\d{4}-\d{2}-\d{2}\.log$")
        self.assertTrue(glob.glob(os.path.join(logs, "check-*.jsonl")))
        record.assert_called_once()

    def test_a_failing_run_stays_in_the_same_journal(self):
        bad = {"step": "lint", "code": 1, "seconds": 0.1}
        with (
            mock.patch.object(self.runner, "run_step", return_value=bad),
            mock.patch.object(self.record, "_record_perf"),
            redirect_stdout(io.StringIO()),
        ):
            summary = self.runner.run("p0", archive=True, only="lint")
        self.assertTrue(os.path.isfile(summary["json"]))
        self.assertTrue(os.path.isfile(summary["log"]))
        self.assertEqual(summary["failed_step"], "lint")
        with open(summary["json"], encoding="utf-8") as handle:
            self.assertIn('"ok": false', handle.read())

    def test_the_json_flag_prints_the_summary(self):
        ok = {"step": "lint", "code": 0, "seconds": 0.1}
        buffer = io.StringIO()
        with mock.patch.object(self.runner, "run_step", return_value=ok), redirect_stdout(buffer):
            self.runner.run("p0", archive=False, only="lint", as_json=True)
        self.assertIn('"ok": true', buffer.getvalue())

    def test_report_paths_live_under_logs(self):
        log, payload = self.record.report_paths("p0", datetime.datetime(2026, 11, 24, 11, 13, 22))
        self.assertTrue(log.endswith("check-p0-2026-11-24.log"))
        self.assertTrue(payload.endswith("check-p0-2026-11-24.jsonl"))

    def test_perf_recording_survives_a_missing_module(self):
        with mock.patch.object(
            self.record.importlib, "import_module", side_effect=ImportError("no perf")
        ):
            self.record._record_perf({"mode": "p0", "seconds": 1.0, "steps": []})
        with mock.patch.object(self.record.importlib, "import_module") as load:
            self.record._record_perf({"mode": "p1", "seconds": 2.0, "steps": []})
        load.assert_called_once_with("audit.perf_baseline")

    def test_machine_info_names_the_python_and_the_book(self):
        info = self.runner.machine_info()
        self.assertIn("python", info)
        self.assertTrue(info["book_root"])


class RunnerEdgeBranchesTest(unittest.TestCase):
    """The lint fallbacks, pytest counts, log pruning and the script entry point."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.record = _fixture.load_module(self.root, "check_record")
        self.mod = _fixture.load_module(self.root, "check_runner")

    def test_a_missing_test_directory_yields_no_scoped_suites(self):
        with mock.patch.object(
            self.mod, "book_root", lambda: os.path.join(self.tmp.name, "nowhere")
        ):
            self.assertEqual(self.mod.tests_for_change(["src/python/audit/x.py"]), [])

    def test_lint_falls_back_through_ruff_then_uvx_then_nothing(self):
        with mock.patch.object(self.mod.importlib.util, "find_spec", return_value=None):
            with mock.patch.object(self.mod.shutil, "which", return_value=None):
                self.assertIsNone(self.mod._command("lint"))
            with mock.patch.object(
                self.mod.shutil, "which", side_effect=lambda name: "uvx" if name == "uvx" else None
            ):
                command = self.mod._command("lint")
        self.assertEqual(command[:2], ["uvx", "ruff"])

    def test_lint_changed_without_ruff_has_no_command(self):
        with (
            mock.patch.object(self.mod, "scoped_changes", return_value=["src/python/x.py"]),
            mock.patch.object(self.mod.importlib.util, "find_spec", return_value=None),
        ):
            self.assertIsNone(self.mod._command("lint-changed"))
        with mock.patch.object(self.mod, "scoped_changes", return_value=[]):
            self.assertIsNone(self.mod._command("lint-changed"))

    def test_the_pytest_counts_are_read_out_of_the_summary_line(self):
        counts = self.record.pytest_counts("1 failed, 2147 passed, 4 skipped, 2 deselected")
        self.assertEqual(counts, {"failed": 1, "passed": 2147, "skipped": 4, "deselected": 2})
        self.assertEqual(self.record.pytest_counts("no summary here"), {})

    def test_an_unparsable_date_among_the_logs_is_skipped(self):
        import datetime

        logs = os.path.join(self.tmp.name, "logs")
        os.makedirs(logs, exist_ok=True)
        for name in ("check-p0-2026-13-45.log", "check-p0-20200101.log", "notes.txt"):
            with open(os.path.join(logs, name), "w", encoding="utf-8") as handle:
                handle.write("x\n")
        self.record._prune_logs(logs, datetime.datetime(2026, 11, 25))
        remaining = sorted(os.listdir(logs))
        # the impossible date is skipped, the old one is removed, the stray stays
        self.assertNotIn("check-p0-20200101.log", remaining)
        self.assertIn("check-p0-2026-13-45.log", remaining)
        self.assertIn("notes.txt", remaining)

    def test_only_python_paths_inside_the_toolchain_scope_a_run(self):
        suite = os.path.join(self.root, "src", "test")
        os.makedirs(suite, exist_ok=True)
        with open(os.path.join(suite, "test_source_refs.py"), "w", encoding="utf-8") as handle:
            handle.write("import unittest\n")
        touched = [
            os.path.join(self.root, "src", "docs", "notes.md"),
            os.path.join(self.root, "tools", "build.py"),
            os.path.join(self.root, "src", "python", "audit", "source_refs.py"),
        ]
        modules = self.mod.tests_for_change(touched)
        self.assertNotIn("notes", modules)
        self.assertNotIn("build", modules)
        self.assertIn("test_source_refs", modules)

    def test_a_step_that_prints_pytest_counts_carries_them_into_the_result(self):
        log_path = os.path.join(self.tmp.name, "check.log")
        with mock.patch.object(
            self.mod,
            "_command",
            return_value=[sys.executable, "-c", "print('2 failed, 40 passed')"],
        ):
            with mock.patch.object(self.mod, "repo_root", lambda: self.root):
                result = self.mod.run_step("test", log_path, timeout=60)
        self.assertEqual(result["code"], 0)
        self.assertEqual(result["counts"], {"failed": 2, "passed": 40})

    def test_the_script_entry_point_reports_through_the_error_helper(self):
        done = _fixture.run(self.root, "check_runner.py", "--help")
        self.assertEqual(done.returncode, 0, done.stderr[-400:])
        self.assertIn("--mode", done.stdout)


class AutoModeTest(unittest.TestCase):
    """What a push costs: the widest tier its change set justifies, and no wider."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.runner = _fixture.load_module(self.root, "check_runner")

    def fragment(self, domain: str) -> str:
        for prefix, name in self.runner.domain_rows():
            if name == domain:
                return prefix + "x.md"
        raise AssertionError(f"no prefix for {domain}")

    def pick(self, *paths: str) -> str:
        with (
            mock.patch.object(self.runner, "pushed_files", return_value=list(paths)),
            mock.patch.object(self.runner, "changed_files", return_value=[]),
        ):
            return self.runner.auto_mode()

    def test_one_domain_picks_its_own_tier(self):
        expected = {
            "docs": "docs",
            "manuscript": "manuscript",
            "config": "config",
            "tests": "tests",
            "code": "p0",
        }
        for domain, mode in expected.items():
            self.assertEqual(self.pick(self.fragment(domain)), mode, domain)

    def test_a_manuscript_edit_does_not_pull_the_toolchain_suite(self):
        # the case that made this table necessary: prose is judged by the content gates,
        # and the unit suite says nothing about a paragraph
        mode = self.pick(self.fragment("manuscript"))
        self.assertNotIn("tests", self.runner.MODES[mode][1])

    def test_the_toolchains_own_front_door_is_documentation(self):
        """A paragraph in CLAUDE.md cannot break the suite; it used to pay for it."""
        root = os.path.relpath(self.runner._config.TOOLCHAIN_ROOT, self.runner.repo_root()).replace(
            os.sep, "/"
        )
        for name in ("CLAUDE.md", "README.md"):
            self.assertEqual(self.pick(root + "/" + name), "docs", name)

    def test_a_mixed_change_set_selects_the_mixed_mode(self):
        self.assertEqual(
            self.pick(self.fragment("docs"), self.fragment("code")), self.runner.MIXED_MODE
        )

    def test_mixed_steps_are_the_union_of_each_domain_tier(self):
        self.assertEqual(
            self.runner.mixed_steps(("docs", "code")),
            ("lint-changed", "gates-changed", "lint", "fast-gates", "tests"),
        )
        self.assertEqual(
            self.runner.mixed_steps(("docs", "tests")),
            ("lint-changed", "gates-changed", "tests-changed"),
        )

    def test_shared_steps_across_domains_are_deduplicated(self):
        self.assertEqual(
            self.runner.mixed_steps(("docs", "manuscript", "config")),
            ("lint-changed", "gates-changed", "fast-gates"),
        )

    def test_a_staged_mixed_change_still_falls_back_to_the_merge_gate(self):
        with mock.patch.object(
            self.runner,
            "staged_files",
            return_value=[self.fragment("docs"), self.fragment("code")],
        ):
            self.assertEqual(self.runner.auto_mode(True), "p1")

    def test_a_mixed_push_runs_the_union_through_run(self):
        seen = []

        def fake_step(step, log_path, timeout=0, marker="", domains=None, junit="", measured=False):
            seen.append((step, marker, domains))
            return {"step": step, "code": 0, "seconds": 0.0}

        with (
            mock.patch.object(
                self.runner,
                "pushed_files",
                return_value=[self.fragment("docs"), self.fragment("code")],
            ),
            mock.patch.object(self.runner, "changed_files", return_value=[]),
            mock.patch.object(self.runner, "covers_source", return_value=False),
            mock.patch.object(self.runner, "_repeated_run", return_value={}),
            mock.patch.object(self.runner._record, "tracked_files", return_value=[]),
            mock.patch.object(self.runner._record, "borrowed_from_tier", return_value=()),
            mock.patch.object(self.runner._record, "same_input_steps", return_value={}),
            mock.patch.object(self.runner, "run_step", side_effect=fake_step),
            redirect_stdout(io.StringIO()),
        ):
            summary = self.runner.run("auto", archive=False)
        self.assertEqual(summary["mode"], self.runner.MIXED_MODE)
        by_step = {step: (marker, domains) for step, marker, domains in seen}
        self.assertEqual(
            set(by_step),
            {"lint-changed", "gates-changed", "lint", "fast-gates", "tests"},
        )
        self.assertEqual(by_step["tests"], ("tier_fast", ("docs", "code")))

    def run_auto_code(self, env=None):
        seen = []

        def fake_step(step, log_path, timeout=0, marker="", domains=None, junit="", measured=False):
            seen.append((step, marker, domains, measured))
            return {"step": step, "code": 0, "seconds": 0.0}

        extra = {"COVERAGE_RUN": "", "BOOK_TEST_MODE": "", **dict(env or {})}
        with (
            mock.patch.object(
                self.runner, "pushed_files", return_value=[self.fragment("code")]
            ),
            mock.patch.object(self.runner, "changed_files", return_value=[]),
            mock.patch.object(self.runner, "covers_source", return_value=True),
            mock.patch.object(self.runner, "_repeated_run", return_value={}),
            mock.patch.object(self.runner._record, "tracked_files", return_value=[]),
            mock.patch.object(self.runner._record, "borrowed_from_tier", return_value=()),
            mock.patch.object(self.runner._record, "same_input_steps", return_value={}),
            mock.patch.object(self.runner, "run_step", side_effect=fake_step),
            mock.patch.dict(self.runner.os.environ, extra, clear=False),
            redirect_stdout(io.StringIO()),
        ):
            self.runner.run("auto", archive=False)
        return seen

    def test_push_coverage_is_off_by_default_and_on_when_asked(self):
        seen = self.run_auto_code()
        self.assertNotIn(self.runner.COVERAGE_STEP, [step for step, *_ in seen])
        seen = self.run_auto_code({"BOOK_COVERAGE_PUSH": "1"})
        self.assertIn(self.runner.COVERAGE_STEP, [step for step, *_ in seen])
        tests = [row for row in seen if row[0] == "tests"][0]
        self.assertTrue(tests[3])

    def test_measured_tests_and_judge_only_cover_share_one_run(self):
        command = ["python", "-m", "pytest", "--cov=src/python"]
        with mock.patch.object(
            self.runner._coverage, "measured_tests_command", return_value=command
        ):
            self.assertEqual(
                self.runner._command("tests", "tier_fast", measured=True), command
            )
        cover = self.runner._command(self.runner.COVERAGE_STEP, measured=True)
        self.assertIn("--judge-only", cover)
        self.assertNotIn("--judge-only", self.runner._command(self.runner.COVERAGE_STEP))
        with (
            mock.patch.object(
                self.runner._coverage, "measured_tests_command", return_value=None
            ),
            mock.patch.object(self.runner, "tests_command", return_value=["plain"]),
        ):
            self.assertEqual(self.runner._command("tests", "tier_fast", measured=True), ["plain"])

    def test_a_measured_tests_step_runs_from_the_toolchain_root(self):
        captured = {}

        class Done:
            returncode = 0
            stdout = ""
            stderr = ""

        def fake_run(command, **kwargs):
            captured["cwd"] = kwargs.get("cwd")
            captured["env"] = kwargs.get("env")
            return Done()

        log = os.path.join(tempfile.mkdtemp(), "step.log")
        with (
            mock.patch.object(self.runner, "_command", return_value=["fake"]),
            mock.patch.object(self.runner.subprocess, "run", side_effect=fake_run),
            mock.patch.object(self.runner._lanes, "say", lambda _text: None),
            mock.patch.object(self.runner, "_fingerprint", return_value="fp"),
        ):
            result = self.runner.run_step(
                "tests", log, timeout=10, marker="tier_fast", measured=True
            )
        self.assertEqual(result["code"], 0)
        self.assertEqual(captured["cwd"], self.runner._config.TOOLCHAIN_ROOT)
        self.assertEqual(captured["env"].get("COVERAGE_RUN"), "1")

    def test_cached_steps_print_and_a_cached_tests_step_drops_measurement(self):
        seen = []

        def fake_step(step, log_path, timeout=0, marker="", domains=None, junit="", measured=False):
            seen.append((step, measured))
            return {"step": step, "code": 0, "seconds": 0.0}

        cached = {"tests": {"step": "tests", "code": 0, "seconds": 0.0}}
        with (
            mock.patch.object(
                self.runner, "pushed_files", return_value=[self.fragment("code")]
            ),
            mock.patch.object(self.runner, "changed_files", return_value=[]),
            mock.patch.object(self.runner, "covers_source", return_value=True),
            mock.patch.object(self.runner, "_repeated_run", return_value={}),
            mock.patch.object(self.runner._record, "tracked_files", return_value=[]),
            mock.patch.object(self.runner._record, "borrowed_from_tier", return_value=()),
            mock.patch.object(self.runner._record, "same_input_steps", return_value=cached),
            mock.patch.object(self.runner, "run_step", side_effect=fake_step),
            mock.patch.object(
                self.runner._coverage, "measured_tests_command", return_value=["cov"]
            ),
            mock.patch.dict(
                self.runner.os.environ,
                {"BOOK_COVERAGE_PUSH": "1", "COVERAGE_RUN": "", "BOOK_TEST_MODE": ""},
                clear=False,
            ),
            redirect_stdout(io.StringIO()),
        ):
            self.runner.run("auto", archive=False)
        self.assertNotIn("tests", [step for step, _ in seen])

    def test_infrastructure_and_the_unknown_fall_back_to_the_merge_gate(self):
        self.assertEqual(self.pick(".github/workflows/bookwright.yml"), "p1")
        self.assertEqual(self.pick(), "p1")
        self.assertEqual(self.pick(self.fragment("docs"), ".github/workflows/bookwright.yml"), "p1")

    def test_auto_resolves_to_a_real_mode(self):
        with (
            mock.patch.object(self.runner, "pushed_files", return_value=[]),
            mock.patch.object(self.runner, "changed_files", return_value=[]),
        ):
            self.assertEqual(self.runner.resolve_mode("auto"), "p1")

    def test_an_unknown_mode_names_the_ones_that_exist(self):
        with self.assertRaises(SystemExit) as caught:
            self.runner.resolve_mode("nope")
        self.assertIn("manuscript", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
