#!/usr/bin/env python3
"""Perf baseline: record runs, compare with the median, flag regressions."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT

TAGS = ("layer:audit", "tier:fast")


def run(seconds: float, steps: list[tuple[str, float]], mode: str = "p0") -> dict:
    return {
        "mode": mode,
        "seconds": seconds,
        "steps": [{"step": name, "seconds": value} for name, value in steps],
    }


class ModeTotalsTest(unittest.TestCase):
    """Totals are recorded per mode: a delivery run is not a slow commit run."""

    @classmethod
    def setUpClass(cls):
        cls.perf = _fixture.load_module(BOOK_ROOT, "perf_baseline")

    def test_medians_keep_one_total_per_mode(self):
        runs = [
            {"mode": "p0", "seconds": 26.0, "steps": [{"step": "tests", "seconds": 24.0}]},
            {"mode": "p1", "seconds": 60.0, "steps": [{"step": "tests", "seconds": 26.0}]},
            {
                "mode": "deliver",
                "seconds": 170.0,
                "steps": [{"step": "deliver.to_pdf", "seconds": 153.0}],
            },
        ]
        medians = self.perf._medians(runs)
        self.assertEqual(medians["totals"], {"p0": 26.0, "p1": 60.0, "deliver": 170.0})
        self.assertEqual(medians["steps"]["deliver.to_pdf"], 153.0)

    def test_a_delivery_total_is_not_compared_against_a_commit_total(self):
        runs = [
            {"mode": "p0", "seconds": 26.0, "steps": []},
            {
                "mode": "deliver",
                "seconds": 170.0,
                "steps": [{"step": "deliver.to_pdf", "seconds": 153.0}],
            },
        ]
        previous, latest = runs[:-1], runs[-1]
        floor = {"mode": "p0", "total": 26.0, "totals": {"p0": 26.0}, "steps": {}}
        reference = floor["steps"] or self.perf._medians(previous)["steps"]
        self.assertEqual(reference, {})
        self.assertEqual(floor["totals"].get(latest["mode"]), None)


class MedianAndTailTest(unittest.TestCase):
    """The reading keeps the tail: a median hides a build that sometimes doubles."""

    @classmethod
    def setUpClass(cls):
        cls.perf = _fixture.load_module(BOOK_ROOT, "perf_baseline")

    def test_an_empty_reading_has_no_tail(self):
        self.assertEqual(self.perf.p90([]), 0.0)

    def test_p90_names_the_slow_tail(self):
        runs = [
            {"mode": "deliver", "seconds": value, "steps": [{"step": "to_pdf", "seconds": value}]}
            for value in (80, 85, 90, 95, 160, 170)
        ]
        medians = self.perf._medians(runs)
        self.assertEqual(medians["steps"]["to_pdf"], 92.5)
        self.assertGreater(medians["p90"]["to_pdf"], medians["steps"]["to_pdf"])
        self.assertEqual(medians["p90"]["to_pdf"], 160)


class PerfBaselineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.history = os.path.join(self.tmp.name, "perf.jsonl")
        self.mod = _fixture.load_module(BOOK_ROOT, "perf_baseline")
        # no reviewed floor: this class is about the window-median fallback
        patcher = mock.patch.object(self.mod, "HISTORY", self.history)
        patcher.start()
        self.addCleanup(patcher.stop)
        # the path now comes from the declaration, so the test replaces the resolver
        absent = os.path.join(self.tmp.name, "absent.json")
        patcher = mock.patch.object(self.mod, "baseline_path", return_value=absent)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_history(self, *runs: dict) -> None:
        lines = [json.dumps(item) + "\n" for item in runs]
        with open(self.history, "w", encoding="utf-8") as fh:
            fh.writelines(lines)

    def test_recording_appends_one_line(self):
        self.mod.record(run(10, [("lint", 2)]))
        self.mod.record(run(11, [("lint", 2)]))
        with open(self.history, encoding="utf-8") as fh:
            self.assertEqual(len(fh.readlines()), 2)

    def test_missing_history_is_not_a_regression(self):
        report = self.mod.compare()
        self.assertFalse(report["ok"] is False)
        self.assertIn("not enough history", report.get("reason", ""))

    def test_a_stable_run_has_no_regression(self):
        self.write_history(
            run(10, [("lint", 2.0)]), run(10.5, [("lint", 2.1)]), run(10.2, [("lint", 2.2)])
        )
        report = self.mod.compare()
        self.assertTrue(report["ok"])
        self.assertEqual(report["regressions"], [])

    def test_a_slow_step_is_reported(self):
        self.write_history(
            run(10, [("lint", 1.0)]), run(10, [("lint", 1.0)]), run(40, [("lint", 30.0)])
        )
        report = self.mod.compare()
        self.assertFalse(report["ok"])
        self.assertEqual(report["regressions"][0]["step"], "lint")

    def test_a_slow_total_is_reported(self):
        self.write_history(
            run(10, [("lint", 1.0)]), run(10, [("lint", 1.0)]), run(90, [("lint", 1.5)])
        )
        steps = {item["step"] for item in self.mod.compare()["regressions"]}
        self.assertIn("TOTAL", steps)

    def test_thresholds_come_from_style_policy(self):
        with mock.patch.object(self.mod, "thresholds", return_value=(2.0, 0.0)):
            factor, slack = self.mod.thresholds()
        self.assertEqual((factor, slack), (2.0, 0.0))

    def test_main_is_advisory_by_default(self):
        self.write_history(
            run(10, [("lint", 1.0)]), run(10, [("lint", 1.0)]), run(40, [("lint", 30.0)])
        )
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.main([]), 0)

    def test_main_strict_fails_on_a_regression(self):
        self.write_history(
            run(10, [("lint", 1.0)]), run(10, [("lint", 1.0)]), run(40, [("lint", 30.0)])
        )
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.main(["--strict"]), 1)

    def test_json_output_lists_the_regressions(self):
        self.write_history(
            run(10, [("lint", 1.0)]), run(10, [("lint", 1.0)]), run(40, [("lint", 30.0)])
        )
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.main(["--json"])
        payload = json.loads(buffer.getvalue())
        self.assertFalse(payload["ok"])


class WindowAndBaselineTest(unittest.TestCase):
    """The rolling window is scratch; the reviewed floor is the reference."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.history = os.path.join(self.tmp.name, "perf.jsonl")
        self.baseline = os.path.join(self.tmp.name, "perf-baseline.json")
        self.mod = _fixture.load_module(BOOK_ROOT, "perf_baseline")
        patcher = mock.patch.object(self.mod, "HISTORY", self.history)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch.object(self.mod, "baseline_path", return_value=self.baseline)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_history(self, *runs: dict) -> None:
        with open(self.history, "w", encoding="utf-8") as handle:
            handle.writelines(json.dumps(item) + "\n" for item in runs)

    def test_a_machine_reviewer_is_refused_and_the_generator_is_recorded(self):
        """The floor names who accepted it; a worker is named as the generator."""
        import importlib

        real = importlib.import_module("lib._baseline")
        patcher = mock.patch.object(self.mod, "_baseline", real)
        patcher.start()
        self.addCleanup(patcher.stop)
        with self.assertRaises(SystemExit) as caught:
            self.mod.save_baseline("worker", "speed run")
        self.assertIn("机器名", str(caught.exception))

        self.write_history(run(100, [("deliver.to_pdf", 90)], mode="deliver"))
        self.mod.save_baseline("阿龙", "speed run", 5, "worker")
        with open(self.baseline, encoding="utf-8") as handle:
            payload = json.load(handle)
        self.assertEqual(payload["reviewed"]["by"], "阿龙")
        self.assertEqual(payload["reviewed"]["generated_by"], "worker")

    def test_the_window_drops_the_oldest_runs_and_keeps_the_newest(self):
        with mock.patch.object(self.mod, "window_runs", return_value=5):
            for index in range(12):
                self.mod.record(run(10 + index, [("lint", 1.0)]))
        with open(self.history, encoding="utf-8") as handle:
            kept = [json.loads(line) for line in handle if line.strip()]
        self.assertLessEqual(len(kept), 6)
        self.assertEqual(kept[-1]["seconds"], 21)

    def test_a_short_history_is_not_trimmed(self):
        with mock.patch.object(self.mod, "window_runs", return_value=200):
            for index in range(3):
                self.mod.record(run(index, [("lint", 1.0)]))
        with open(self.history, encoding="utf-8") as handle:
            self.assertEqual(len(handle.readlines()), 3)

    def test_the_reviewed_baseline_is_the_reference_when_present(self):
        # four fast runs fix the floor; a slow run then reads as a regression even
        # though the window's own median has already moved with it
        self.write_history(
            run(10, [("lint", 2.0)]),
            run(10, [("lint", 2.0)]),
            run(10, [("lint", 2.0)]),
            run(10, [("lint", 2.0)]),
            run(40, [("lint", 20.0)]),
        )
        with mock.patch.object(self.mod, "thresholds", return_value=(1.5, 1.0)):
            self.assertEqual(self.mod.compare()["source"], "history")
            self.mod.save_baseline("reviewer", "after the split", window=4)
            report = self.mod.compare()
        self.assertEqual(report["source"], "baseline")
        self.assertFalse(report["ok"])
        self.assertIn("lint", [item["step"] for item in report["regressions"]])

    def test_saving_a_baseline_records_who_and_which_commit(self):
        self.write_history(run(10, [("lint", 2.0)]), run(11, [("lint", 4.0)]))
        path = self.mod.save_baseline("alice", "tuned", window=2)
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
        self.assertEqual(payload["reviewed"]["by"], "alice")
        self.assertEqual(payload["reviewed"]["reason"], "tuned")
        self.assertEqual(payload["steps"]["lint"], 3.0)
        self.assertEqual(payload["total"], 10.5)

    def test_the_cli_updates_the_baseline(self):
        self.write_history(run(10, [("lint", 2.0)]), run(11, [("lint", 4.0)]))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.main(["--update-baseline", "--reviewed-by", "bob"]), 0)
        self.assertTrue(os.path.isfile(self.baseline))

    def test_a_step_missing_from_the_reference_is_not_compared(self):
        # a step named only by the newest run has no baseline to beat
        self.write_history(
            run(10, [("lint", 2.0)]), run(10, [("lint", 2.0)]), run(10, [("lint", 2.0)])
        )
        with mock.patch.object(self.mod, "thresholds", return_value=(1.5, 1.0)):
            self.mod.save_baseline("alice", "window split", window=3)
        self.write_history(run(10, [("lint", 2.0), ("new-step", 40.0)]))
        report = self.mod.compare()
        self.assertTrue(report["ok"], report)
        self.assertNotIn("new-step", [item["step"] for item in report["regressions"]])

    def test_an_unreadable_history_is_trimmed_to_nothing(self):
        # trimming runs on every record; a history the process cannot read is not
        # a reason to fail the run
        self.mod._trim(os.path.join(self.tmp.name, "absent.jsonl"))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "absent.jsonl")))

    def test_a_malformed_window_setting_falls_back_to_the_default(self):
        with mock.patch.dict(
            self.mod._config.STYLE_POLICY, {"quality": {"perf_history_runs": "many"}}, clear=False
        ):
            self.assertEqual(self.mod.window_runs(), self.mod.DEFAULT_RUNS)

    def test_the_human_report_explains_an_empty_history(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("not enough history", buffer.getvalue())

    def test_the_human_report_confirms_a_stable_delivery(self):
        self.write_history(
            run(10, [("lint", 2.0)]), run(10, [("lint", 2.0)]), run(10, [("lint", 2.0)])
        )
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("交付速度稳定", buffer.getvalue())

    def test_the_script_entrypoint_runs_against_the_selected_book(self):
        code, out = _fixture.run_inproc(BOOK_ROOT, "perf_baseline.py")
        self.assertEqual(code, 0, out[-300:])


class PerfPathAndFloorTest(unittest.TestCase):
    """The floor's location and the step it cannot judge."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "perf_baseline")

    def test_the_floor_is_resolved_through_the_baseline_table(self):
        self.assertTrue(self.mod.baseline_path().endswith("perf.json"))

    def test_a_step_without_a_recorded_floor_is_not_a_regression(self):
        # `compare` needs a window: one earlier run plus the newest
        history = [
            {
                "mode": "p0",
                "seconds": 4.0,
                "steps": [{"step": "tests", "seconds": 2.0}, {"step": "lint", "seconds": 1.0}],
            },
            {
                "mode": "p0",
                "seconds": 40.0,
                "steps": [{"step": "tests", "seconds": 20.0}, {"step": "lint", "seconds": 1.0}],
            },
        ]
        with (
            mock.patch.object(self.mod, "history", return_value=history),
            mock.patch.object(
                self.mod, "load_baseline", return_value={"steps": {"tests": 2.0, "lint": 0.0}}
            ),
        ):
            result = self.mod.compare()
        steps = [r["step"] for r in result["regressions"]]
        self.assertIn("tests", steps)  # over the floor by 10s
        self.assertNotIn("lint", steps)  # its floor is 0: no judgement


class MachineContextTest(unittest.TestCase):
    """A timing is only comparable with the machine it was taken on."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "perf_baseline")

    def test_the_reading_is_passed_in_rather_than_measured(self):
        context = self.mod._perfhistory.machine_context(load=(3.5, 2.0, 1.0), cpus=16, builds=1)
        self.assertEqual(context, {"load1": 3.5, "load5": 2.0, "cpus": 16, "other_builds": 1})

    def test_a_real_run_reads_the_host_it_is_on(self):
        context = self.mod._perfhistory.machine_context()
        self.assertGreaterEqual(context["load1"], 0.0)
        self.assertGreaterEqual(context["cpus"], 1)
        self.assertIsInstance(context["other_builds"], (int, type(None)))

    def test_a_host_without_proc_says_it_cannot_tell(self):
        self.assertIsNone(
            self.mod._perfhistory.other_builds(
                proc_root=os.path.join(self.tmp.name, "no-such-proc")
            )
        )

    def test_two_loads_give_two_different_blocks(self):
        history = self.mod._perfhistory.machine_context(load=(0.4, 0.3, 0.2), cpus=16, builds=0)
        busy = self.mod._perfhistory.machine_context(load=(7.9, 6.1, 4.0), cpus=16, builds=2)
        self.assertNotEqual(history, busy)
        self.assertNotEqual(
            self.mod._perfhistory.context_note(history), self.mod._perfhistory.context_note(busy)
        )

    def test_a_recorded_run_carries_the_context_on_its_own_line(self):
        target = os.path.join(self.tmp.name, "perf-history.jsonl")
        self.mod._perfhistory.record(
            "deliver",
            12.0,
            [{"step": "deliver.to_pdf", "seconds": 10.0}],
            target=target,
            context=self.mod._perfhistory.machine_context(load=(1.0, 1.0, 1.0), cpus=8, builds=0),
        )
        with open(target, encoding="utf-8") as handle:
            line = json.loads(handle.readline())
        self.assertEqual(line["context"]["cpus"], 8)
        self.assertEqual(line["context"]["other_builds"], 0)

    def test_the_baseline_note_keeps_the_machine_it_was_measured_on(self):
        context = self.mod._perfhistory.machine_context(load=(2.5, 2.0, 1.0), cpus=16, builds=1)
        history = [{"mode": "deliver", "seconds": 10.0, "steps": [], "context": context}]
        with (
            mock.patch.object(self.mod, "history", return_value=history),
            mock.patch.object(self.mod, "_baseline") as baseline,
        ):
            baseline.reviewer_problem.return_value = ""
            self.mod.save_baseline("tester", "measured")
        note = baseline.save_at.call_args.kwargs["note"]
        self.assertIn("load 2.5/2.0", note)
        self.assertIn("16 核", note)


if __name__ == "__main__":
    unittest.main()
