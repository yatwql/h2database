#!/usr/bin/env python3
"""The make.py driver's failure paths: timeouts, the bound a run gets, drift, ratchet drops."""

from __future__ import annotations

import argparse
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture
from _make_cases import _coverage, _proc, _runner, completed

TAGS = ("layer:infra", "tier:fast")


class MakeEdgePathsTest(unittest.TestCase):
    """The driver's failure paths: timeouts, drift, ratchet drops, dispatch."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.make = _fixture.load_module(self.root, "make")

    def args(self, **kwargs) -> argparse.Namespace:
        base = {
            "command": "check",
            "only": None,
            "skip": None,
            "timings": False,
            "keep_going": False,
            "full": False,
            "update_baseline": False,
        }
        base.update(kwargs)
        return argparse.Namespace(**base)

    def test_pin_drift_names_every_disagreement(self):
        import importlib.metadata

        def version(name):
            if name == "ruff":
                raise importlib.metadata.PackageNotFoundError(name)
            return "9.9"

        with (
            mock.patch.object(
                self.make, "pinned_versions", return_value={"ruff": "1.0", "pytest": "2.0"}
            ),
            mock.patch("importlib.metadata.version", side_effect=version),
        ):
            drift = self.make.pin_drift()
        self.assertTrue(any("missing" in item for item in drift), drift)
        self.assertTrue(any("pytest 9.9" in item for item in drift), drift)

    def test_a_bad_timeout_setting_falls_back_to_the_default(self):
        with mock.patch.dict(self.make._config.POLICY, {"toolchain": {"step_timeout_s": "soon"}}):
            self.assertEqual(self.make.step_timeout("to_html"), float(self.make.STEP_TIMEOUT_S))

    def test_the_suite_steps_take_the_suite_key_and_a_gate_takes_the_gate_key(self):
        """Two meanings, two keys: the coverage gate measures the suite, so it is suite-shaped."""
        with mock.patch.dict(
            self.make._config.POLICY,
            {"toolchain": {"test_timeout_s": 120, "step_timeout_s": 900}},
        ):
            self.assertEqual(self.make.step_timeout("coverage"), 120.0)
            self.assertEqual(self.make.step_timeout("unittest"), 120.0)
            self.assertEqual(self.make.step_timeout("to_html"), 900.0)

    def test_a_full_cover_takes_the_runner_allowance_and_the_fast_one_the_suite_key(self):
        """`--full` measures the slow tier too, and `test_timeout_s` never bounded that."""
        with mock.patch.dict(self.make._config.POLICY, {"toolchain": {"test_timeout_s": 120}}):
            fast = self.make.coverage_timeout(False)
            full = self.make.coverage_timeout(True)
        self.assertEqual(fast, 120.0)
        self.assertEqual(full, _runner.DEFAULT_STEP_TIMEOUT_S)
        self.assertGreater(full, fast)

    def test_the_slow_flag_alone_moves_the_bound_too(self):
        """`BOOK_SLOW=1` measures the same slow tier as `--full`, so it gets the same bound."""
        with (
            mock.patch.dict(self.make._config.POLICY, {"toolchain": {"test_timeout_s": 120}}),
            mock.patch.dict(os.environ, {"BOOK_SLOW": "1"}),
        ):
            self.assertEqual(self.make.coverage_timeout(False), _runner.DEFAULT_STEP_TIMEOUT_S)

    def test_the_measured_run_carries_the_bound_the_caller_gave(self):
        """The gate owns no bound: the runner's budget is the one the measured run sees."""
        proc = mock.Mock(pid=1, returncode=0)
        proc.communicate.return_value = ("", "")
        with (
            mock.patch.object(self.make.importlib.util, "find_spec", return_value=True),
            mock.patch.object(_proc.subprocess, "Popen", return_value=proc),
            mock.patch.object(self.make.subprocess, "run", return_value=completed(0, out="{}")),
            redirect_stdout(io.StringIO()),
        ):
            self.make.coverage(timeout=180)
        self.assertEqual(proc.communicate.call_args.kwargs["timeout"], 180)

    def test_the_coverage_floor_fallbacks_are_the_packaged_defaults(self):
        """A book that declares no floor gets the packaged default, not a third number."""
        with open(self.make._config.default_path("base.json"), encoding="utf-8") as fh:
            packaged = json.load(fh)["toolchain"]
        self.assertEqual(_coverage.COVERAGE_FLOOR_DEFAULT, packaged["coverage_fail_under"])
        self.assertEqual(_coverage.COVERAGE_MIN_FILE_DEFAULT, packaged["coverage_min_per_file"])

    def test_a_timed_out_step_kills_the_group_and_reraises(self):
        proc = mock.Mock(pid=4321, returncode=0)
        proc.communicate.side_effect = [self.make.subprocess.TimeoutExpired("cmd", 1), ("", "")]
        with (
            mock.patch.object(_proc.subprocess, "Popen", return_value=proc),
            mock.patch.object(_proc.os, "killpg", side_effect=OSError("gone")),
            self.assertRaises(self.make.subprocess.TimeoutExpired),
        ):
            self.make._step_process(["demo"], 1)
        proc.kill.assert_called_once()

    def test_the_suite_step_falls_back_to_unittest_discovery(self):
        with (
            mock.patch.object(self.make.importlib.util, "find_spec", return_value=None),
            mock.patch.object(self.make, "_step_process", return_value=completed(0)) as step,
        ):
            name, code, _elapsed = self.make.run_step(("unittest", None, (), "test"))
        self.assertEqual((name, code), ("unittest", 0))
        self.assertIn("unittest", step.call_args[0][0])

    def test_a_step_that_times_out_fails_with_124(self):
        step = ("demo", "render/to_html.py", (), "build")
        buffer = io.StringIO()
        with (
            mock.patch.object(
                self.make,
                "_step_process",
                side_effect=self.make.subprocess.TimeoutExpired("cmd", 1),
            ),
            redirect_stdout(buffer),
        ):
            name, code, _elapsed = self.make.run_step(step)
        self.assertEqual((name, code), ("demo", 124))
        self.assertIn("timeout", buffer.getvalue())

    def test_mutation_is_advisory_unless_strict(self):
        with mock.patch.object(self.make.subprocess, "run", return_value=completed(1)):
            self.assertEqual(self.make.mutation(2, strict=False), 0)
            self.assertEqual(self.make.mutation(2, strict=True), 1)

    def test_a_mutation_run_that_killed_every_mutant_is_quiet_about_survivors(self):
        stderr = io.StringIO()
        with (
            mock.patch.object(self.make.subprocess, "run", return_value=completed(0)),
            redirect_stdout(io.StringIO()),
            redirect_stderr(stderr),
        ):
            self.assertEqual(self.make.mutation(2, strict=True), 0)
        self.assertNotIn("advisory", stderr.getvalue())

    def test_doctor_flags_a_missing_chapter(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make, "pin_drift", return_value=[]),
            mock.patch.dict(self.make.OPTIONAL_TOOLS, {}, clear=True),
            mock.patch.object(self.make._config, "missing_files", return_value=["ch9.md"]),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.doctor(), 1)
        self.assertIn("chapter gap", buffer.getvalue())

    def test_report_health_runs_the_debt_reader(self):
        with mock.patch.object(self.make.subprocess, "run", return_value=completed(0)) as run:
            self.assertEqual(self.make.report(["health"]), 0)
        self.assertIn("health.py", run.call_args[0][0][-1])

    def test_coverage_reports_a_timeout_and_a_failed_run(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make.subprocess, "run", return_value=completed(0)),
            mock.patch.object(
                _proc,
                "run_in_own_group",
                side_effect=self.make.subprocess.TimeoutExpired("c", 1),
            ),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(), 2)
        with (
            mock.patch.object(_proc, "run_in_own_group", return_value=completed(1, out="boom")),
            mock.patch.object(self.make.subprocess, "run", return_value=completed(0)),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(), 1)

    def test_coverage_records_and_enforces_the_baseline(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(_coverage, "thin_files", return_value=[]),
            mock.patch.object(_coverage, "coverage_ratchet", return_value=([], "coverage.json")),
            mock.patch.object(_proc, "run_in_own_group", return_value=completed(0)),
            mock.patch.object(self.make.subprocess, "run", return_value=completed(0)),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(update_baseline=True), 0)
        self.assertIn("coverage baseline written", buffer.getvalue())
        with (
            mock.patch.object(_coverage, "thin_files", return_value=[]),
            mock.patch.object(
                _coverage,
                "coverage_ratchet",
                return_value=([("src/a.py", 90.0, 80.0)], "coverage.json"),
            ),
            mock.patch.object(_proc, "run_in_own_group", return_value=completed(0)),
            mock.patch.object(self.make.subprocess, "run", return_value=completed(0)),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(), 1)
        self.assertIn("per-file coverage dropped", buffer.getvalue())

    def test_thin_files_survives_a_broken_coverage_json(self):
        with mock.patch.object(self.make.subprocess, "run", side_effect=OSError("nope")):
            self.assertEqual(self.make.thin_files(50), [])

    def test_the_coverage_payload_defaults_to_empty(self):
        with mock.patch.object(
            self.make.subprocess, "run", return_value=completed(0, out="not json")
        ):
            self.assertEqual(_coverage._coverage_json(), {})

    def test_percentages_skip_a_module_too_small_to_judge(self):
        payload = {
            "files": {
                "a.py": {"summary": {"num_statements": 3, "percent_covered": 0.0}},
                "b.py": {"summary": {"num_statements": 30, "percent_covered": 91.27}},
            }
        }
        self.assertEqual(_coverage._percentages(payload), {"b.py": 91.3})

    def test_a_missing_baseline_file_is_not_a_drop(self):
        """Nothing recorded yet: the first run records, it does not fail."""
        absent = os.path.join(self.tmp.name, "no-such-baseline.json")
        with mock.patch.object(_coverage, "coverage_baseline_path", return_value=absent):
            self.assertEqual(self.make.coverage_ratchet(), ([], absent))

    def test_an_unreadable_baseline_file_is_not_a_drop(self):
        path = self.make.coverage_baseline_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"files": {}}')
        with (
            mock.patch.object(_coverage, "_coverage_json", return_value={}),
            mock.patch.object(self.make._fsutil, "load_json", side_effect=ValueError("rot")),
        ):
            drops, reported = self.make.coverage_ratchet()
        self.assertEqual(drops, [])
        self.assertEqual(reported, path)

    def test_a_finished_step_is_reported_without_asking_for_timings(self):
        # a step that starts and never reports finishing reads as a hang to whoever is
        # watching, so the completion line is not a --timings extra
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make, "_select", return_value=[("demo", "x", (), "build")]),
            mock.patch.object(self.make, "run_step", return_value=("demo", 0, 1.5)),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make._run_steps(self.args(timings=False)), 0)
        self.assertIn("ok   demo (1.50s)", buffer.getvalue())

    def test_a_passing_run_prints_the_artifacts_and_renderer_decisions(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make, "_select", return_value=[("demo", "x", (), "build")]),
            mock.patch.object(self.make, "run_step", return_value=("demo", 0, 1.5)),
            mock.patch.object(self.make._stages, "artifact_lines", return_value=["dist/a.pdf"]),
            mock.patch.object(self.make._stages, "weld_lines", return_value=["weld 1"]),
            mock.patch.object(self.make._stages, "scale_lines", return_value=["scale 1"]),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make._run_steps(self.args()), 0)
        output = buffer.getvalue()
        self.assertIn("=== 产物（1） ===", output)
        self.assertIn("  dist/a.pdf", output)
        self.assertIn("  weld 1", output)
        self.assertIn("  scale 1", output)

    def test_timings_adds_the_total(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make, "_select", return_value=[("demo", "x", (), "build")]),
            mock.patch.object(self.make, "run_step", return_value=("demo", 0, 1.5)),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make._run_steps(self.args(timings=True)), 0)
        self.assertIn("total 1.50s", buffer.getvalue())

    def test_main_dispatches_cover_and_mutation(self):
        with (
            mock.patch.dict(self.make._config.POLICY, {"toolchain": {"test_timeout_s": 120}}),
            mock.patch.dict(os.environ),
            mock.patch.object(self.make, "coverage", return_value=0) as covered,
            mock.patch.object(self.make, "_run_tool", return_value=0) as reported,
            mock.patch.object(self.make, "mutation", return_value=0) as mutated,
        ):
            self.assertEqual(self.make.main(["cover"]), 0)
            self.assertEqual(self.make.main(["cover", "--full"]), 0)
            self.assertEqual(self.make.main(["mutation"]), 0)
        # the bound goes with the call: the coverage gate declares none itself, and the
        # full half is the one step, not the suite's key
        self.assertEqual(
            [call.kwargs["timeout"] for call in covered.call_args_list],
            [120.0, _runner.DEFAULT_STEP_TIMEOUT_S],
        )
        self.assertEqual([call.kwargs["full"] for call in covered.call_args_list], [False, True])
        self.assertEqual(reported.call_count, 2)
        self.assertEqual(reported.call_args.args[0], "audit/coverage_report.py")
        mutated.assert_called_once()

    def test_a_failed_cover_does_not_rewrite_the_report(self):
        with (
            mock.patch.dict(self.make._config.POLICY, {"toolchain": {"test_timeout_s": 120}}),
            mock.patch.dict(os.environ),
            mock.patch.object(self.make, "coverage", return_value=2),
            mock.patch.object(self.make, "_run_tool") as reported,
        ):
            self.assertEqual(self.make.main(["cover"]), 2)
        reported.assert_not_called()

if __name__ == "__main__":
    unittest.main()
