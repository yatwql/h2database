#!/usr/bin/env python3
"""The coverage gate's narrowed judging: `cover --only` / `cover --changed`.

The measurement never narrows — a per-file number measured from a slice of the suite is
not a number. What narrows is the set of files the two per-file mechanisms look at, so a
push pays for one whole fast-suite measurement and judges only what it touched.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from _make_cases import _coverage, _proc, completed

TAGS = ("layer:lib", "tier:fast")


class ScopeTest(unittest.TestCase):
    """Which files a run judges: one key spelling, and `None` for "the whole tree"."""

    def setUp(self):
        # read the roots the module itself will read: a neighbouring case that switches
        # books moves the active config, and this case is not about that
        root = _coverage._changes.repo_root()
        tools = os.path.relpath(_coverage.TOOLS_DIR, root).replace(os.sep, "/")
        self.source = tools + "/"
        self.checkout = os.path.dirname(os.path.dirname(tools))
        self.path = os.path.join(_coverage.TOOLS_DIR, "lib", "_num.py")
        self.key = _coverage.source_key(self.path)
        # the spelling itself, checked without repeating the expression under test
        self.assertTrue(self.key.endswith("src/python/lib/_num.py"))

    def changed(self, *paths):
        """The change set as git would report it: pushed range first, then the tree."""
        return mock.patch.multiple(
            _coverage._changes,
            pushed_files=mock.Mock(return_value=list(paths)),
            changed_files=mock.Mock(return_value=[]),
        )

    def test_a_source_key_is_spelled_the_way_the_coverage_data_spells_it(self):
        self.assertEqual(_coverage.source_key(self.path), self.key)

    def test_a_checkout_relative_path_resolves_against_the_checkout(self):
        relative = self.source + "lib/_num.py"
        self.assertEqual(_coverage.source_key(relative), self.key)

    def test_no_selection_means_the_whole_tree(self):
        self.assertIsNone(_coverage.judged_keys())

    def test_the_change_set_keeps_the_toolchain_sources_and_nothing_else(self):
        with self.changed(
            self.source + "lib/_num.py",
            f"{self.checkout}/src/test/test_x.py",
            f"{self.checkout}/docs/managements/plan.md",
            f"{self.checkout}/src/python/lib/data.json",
        ):
            self.assertEqual(_coverage.changed_sources(), {self.key})

    def test_named_paths_and_the_change_set_are_one_selection(self):
        other = os.path.join(_coverage.TOOLS_DIR, "audit", "style.py")
        with self.changed(self.source + "lib/_num.py"):
            judged = _coverage.judged_keys(other, changed=True)
        expected = {self.key, _coverage.source_key(other)}
        self.assertEqual(judged, expected)


class MeasuredCommandTest(unittest.TestCase):
    """How the measured run is split: the suite, once, into one `.coverage` file."""

    def modules(self, *available):
        return mock.patch.object(
            _coverage.importlib.util,
            "find_spec",
            side_effect=lambda name: object() if name in available else None,
        )

    def test_pytest_cov_shards_the_suite_the_way_tests_does(self):
        with (
            self.modules("pytest", "pytest_cov", "xdist"),
            mock.patch.object(_coverage._parallel, "test_workers", return_value=4),
        ):
            command = _coverage.measured_command(["-m", "tier_fast"], "src/test")
        self.assertEqual(command[0], _coverage.PY)
        self.assertIn("--cov=src/python", command)
        self.assertIn("--cov-branch", command)
        self.assertEqual(command[command.index("-n") + 1], "4")
        self.assertEqual(command[command.index("--dist") + 1], "loadfile")
        self.assertEqual(command[-1], "src/test")

    def test_a_single_worker_keeps_the_run_in_one_process(self):
        with (
            self.modules("pytest", "pytest_cov", "xdist"),
            mock.patch.object(_coverage._parallel, "test_workers", return_value=1),
        ):
            command = _coverage.measured_command([], "src/test")
        self.assertNotIn("-n", command)
        self.assertIn("--cov=src/python", command)

    def test_without_pytest_cov_the_run_is_a_serial_coverage_run(self):
        with self.modules("pytest"):
            command = _coverage.measured_command([], "src/test")
        self.assertEqual(command[:3], [_coverage.PY, "-m", "coverage"])
        self.assertNotIn("--cov=src/python", command)

    def test_without_pytest_the_suite_is_discovered_under_coverage(self):
        with self.modules():
            command = _coverage.measured_command([], "src/test")
        self.assertIn("unittest", command)
        self.assertIn("discover", command)


class NarrowedJudgingTest(unittest.TestCase):
    """The two per-file mechanisms, and the run that feeds them."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.baseline = os.path.join(self.tmp.name, "coverage.json")

    def payload(self):
        return {
            "files": {
                "src/python/a.py": {"summary": {"num_statements": 30, "percent_covered": 40.0}},
                "src/python/b.py": {"summary": {"num_statements": 30, "percent_covered": 40.0}},
                "src/python/c.py": {"summary": {"num_statements": 30, "percent_covered": 95.0}},
            }
        }

    def snapshot(self, percent: float = 40.0, *names: str) -> dict:
        """The JSON `coverage json` prints, in the shape `_percentages` reads."""
        return {
            "files": {
                name: {"summary": {"num_statements": 30, "percent_covered": percent}}
                for name in names
            }
        }

    def test_the_floor_judges_only_the_files_the_selection_names(self):
        with mock.patch.object(
            _coverage.subprocess, "run", return_value=completed(0, out=json.dumps(self.payload()))
        ):
            self.assertEqual(
                _coverage.thin_files(90, set(), {"src/python/b.py"}), [("src/python/b.py", 40)]
            )

    def test_the_ratchet_ignores_a_drop_outside_the_selection(self):
        with open(self.baseline, "w", encoding="utf-8") as handle:
            json.dump({"files": {"src/python/a.py": 80.0, "src/python/b.py": 80.0}}, handle)
        current = self.snapshot(40.0, "src/python/a.py", "src/python/b.py")
        with (
            mock.patch.object(_coverage, "coverage_baseline_path", return_value=self.baseline),
            mock.patch.object(_coverage, "_coverage_json", return_value=current),
            mock.patch.dict(_coverage._config.THRESHOLDS, {"coverage_file_tolerance": 0}),
        ):
            drops, _reported = _coverage.coverage_ratchet(judged={"src/python/a.py"})
        self.assertEqual(drops, [("src/python/a.py", 80.0, 40.0)])

    def test_a_selection_with_no_source_file_stops_before_measuring(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(_coverage, "changed_sources", return_value=set()),
            mock.patch.object(
                _proc, "run_in_own_group", side_effect=AssertionError("must not measure")
            ),
            redirect_stdout(buffer),
        ):
            self.assertEqual(_coverage.coverage(changed=True), 0)
        self.assertIn("不跑覆盖率", buffer.getvalue())

    def test_a_narrowed_run_gives_the_same_set_to_the_floor_and_the_ratchet(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(_coverage, "thin_files", return_value=[]) as floor,
            mock.patch.object(
                _coverage, "coverage_ratchet", return_value=([], self.baseline)
            ) as ratchet,
            mock.patch.object(_proc, "run_in_own_group", return_value=completed(0)),
            mock.patch.object(_coverage.subprocess, "run", return_value=completed(0)),
            redirect_stdout(buffer),
        ):
            self.assertEqual(_coverage.coverage(judge="src/python/lib/_num.py"), 0)
        self.assertEqual(floor.call_args.args[-1], {"src/python/lib/_num.py"})
        self.assertEqual(ratchet.call_args.kwargs["judged"], {"src/python/lib/_num.py"})
        self.assertIn("judging 1 file(s)", buffer.getvalue())

    def test_a_baseline_is_written_for_the_whole_tree_whatever_was_selected(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(_coverage, "thin_files", return_value=[]) as floor,
            mock.patch.object(
                _coverage, "coverage_ratchet", return_value=([], self.baseline)
            ) as ratchet,
            mock.patch.object(_proc, "run_in_own_group", return_value=completed(0)),
            mock.patch.object(_coverage.subprocess, "run", return_value=completed(0)),
            redirect_stdout(buffer),
        ):
            self.assertEqual(
                _coverage.coverage(update_baseline=True, judge="src/python/lib/_num.py"), 0
            )
        self.assertIsNone(ratchet.call_args.kwargs["judged"])
        floor.assert_not_called()
        self.assertIn("重记基线写全树", buffer.getvalue())

    def test_measured_tests_command_is_none_without_the_cov_flag(self):
        with mock.patch.object(
            _coverage, "measured_command", return_value=["python", "-m", "pytest"]
        ):
            self.assertIsNone(_coverage.measured_tests_command("tier_fast", "j.xml"))

    def test_judge_only_reads_the_existing_data_and_skips_the_suite(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(_coverage, "thin_files", return_value=[]),
            mock.patch.object(
                _coverage, "coverage_ratchet", return_value=([], self.baseline)
            ),
            mock.patch.object(
                _proc, "run_in_own_group", side_effect=AssertionError("must not measure")
            ),
            mock.patch.object(_coverage.subprocess, "run", return_value=completed(0)),
            redirect_stdout(buffer),
        ):
            self.assertEqual(_coverage.coverage(judge_only=True), 0)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(_coverage.coverage(judge_only=True, update_baseline=True), 2)

    def test_the_note_names_the_tier_that_was_measured(self):
        with (
            mock.patch.object(_coverage, "coverage_baseline_path", return_value=self.baseline),
            mock.patch.object(
                _coverage,
                "_coverage_json",
                return_value=self.snapshot(91.5, "src/python/a.py"),
            ),
        ):
            _coverage.coverage_ratchet(update=True, tier="fast + slow")
        with open(self.baseline, encoding="utf-8") as handle:
            note = json.load(handle)["note"]
        self.assertIn("of the fast + slow tier", note)

    def test_measuring_the_slow_tier_is_what_the_note_records(self):
        """A `--full` run records the tier it measured, not the fast one it did not."""
        buffer = io.StringIO()
        with (
            mock.patch.object(_coverage, "thin_files", return_value=[]),
            mock.patch.object(
                _coverage, "coverage_ratchet", return_value=([], self.baseline)
            ) as ratchet,
            mock.patch.object(_proc, "run_in_own_group", return_value=completed(0)),
            mock.patch.object(_coverage.subprocess, "run", return_value=completed(0)),
            redirect_stdout(buffer),
        ):
            self.assertEqual(_coverage.coverage(full=True, update_baseline=True), 0)
        self.assertEqual(ratchet.call_args.kwargs["tier"], "fast + slow")


if __name__ == "__main__":
    unittest.main()
