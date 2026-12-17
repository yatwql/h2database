#!/usr/bin/env python3
"""Artifact stability: the bands, the readings and the paths a healthy book never takes.

The gate is P1 and only runs on a built artifact, so its error branches — a missing
baseline, an unreadable one, an artifact kind nobody recorded, a metric that leaves its
band — are exactly what a green build never exercises. They are driven here against a
fixture book instead.
"""

from __future__ import annotations

import json
import os
import tempfile
import types
import unittest
from unittest import mock

import _fixture

BOOK_ROOT = _fixture.BOOK_ROOT

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


class StabilityCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        # bound to this case's fixture book: dist and baselines must be its own
        self.stability = _fixture.load_module(self.root, "stability")
        # A stub config, not the process-wide one: this gate's paths (dist, baselines)
        # come from `_config`, and a parallel worker switching books mid-test would
        # otherwise point the write at another book's baseline (measured: it replaced
        # this checkout's stability baseline with the fixture's numbers).
        stub = types.SimpleNamespace(
            DIST_DIR=os.path.join(self.root, "dist"),
            THRESHOLDS={},
            TOOLCHAIN_ROOT=self.root,
            current=lambda: types.SimpleNamespace(
                baseline_dir=lambda: os.path.join(self.root, "data", "baselines")
            ),
        )
        for patcher in (mock.patch.object(self.stability, "_config", stub),):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.dist = os.path.join(self.root, "dist")
        os.makedirs(self.dist, exist_ok=True)
        # the fixture ships built artifacts and a baseline; each case here starts from an
        # empty output directory so the reading is the one the case wrote
        for name in os.listdir(self.dist):
            path = os.path.join(self.dist, name)
            if os.path.isfile(path):
                os.remove(path)
        recorded = self.stability.baseline_path()
        if os.path.isfile(recorded):
            os.remove(recorded)

    def artifact(self, name: str, text: str = "# 一\n\n正文。\n") -> str:
        path = os.path.join(self.dist, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def baseline(self, payload) -> None:
        path = self.stability.baseline_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)

    @staticmethod
    def output(printed) -> str:
        """Everything the run printed, in order (one line per problem)."""
        return "".join(str(call) for call in printed.call_args_list)


class RatioTest(StabilityCase):
    def test_an_unreadable_tolerance_falls_back_to_the_default(self):
        with mock.patch.object(
            self.stability._config, "THRESHOLDS", {"stability_pages_ratio": "abc"}
        ):
            self.assertEqual(self.stability._ratio("pages"), 0.03)

    def test_a_configured_tolerance_is_used(self):
        with mock.patch.object(
            self.stability._config, "THRESHOLDS", {"stability_pages_ratio": "0.5"}
        ):
            self.assertEqual(self.stability._ratio("pages"), 0.5)


class MeasureTest(StabilityCase):
    def test_no_dist_directory_measures_nothing(self):
        os.rmdir(self.dist)
        self.assertEqual(self.stability.measure(), {})

    def test_non_artifact_files_are_ignored(self):
        self.artifact("notes.txt")
        os.makedirs(os.path.join(self.dist, "chapters"), exist_ok=True)
        self.assertEqual(self.stability.measure(), {})

    def test_a_print_pdf_is_recorded_under_its_own_kind(self):
        row = {"pages": 3, "bytes": 10, "chars": 30, "cjk": 0}
        self.artifact("book.pdf")
        self.artifact("book-print.pdf")
        with mock.patch.object(self.stability, "_pdf_row", return_value=row):
            found = self.stability.measure()
        self.assertEqual(sorted(found), ["pdf", "pdf-print"])
        self.assertEqual(found["pdf-print"], row)

    def test_a_markdown_artifact_is_measured_through_the_shared_measurer(self):
        self.artifact("book.md")
        with mock.patch.object(
            self.stability.metrics,
            "artifact",
            return_value={"lines": 4, "bytes": 12, "chars": 6, "cjk": 1},
        ):
            found = self.stability.measure()
        self.assertEqual(
            found["md"],
            {
                "pages": 0.0,
                "bytes": 12.0,
                "chars": 6.0,
                "cjk": 1.0,
                "lines": 4.0,
                "pitch": 0.0,
                "prose_pt": 0.0,
            },
        )


class BaselineReadTest(StabilityCase):
    def test_a_missing_baseline_reads_as_empty(self):
        self.assertEqual(self.stability.read_baseline(), {})

    def test_unreadable_json_reads_as_empty(self):
        path = self.stability.baseline_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        self.assertEqual(self.stability.read_baseline(), {})

    def test_a_non_object_payload_reads_as_empty(self):
        self.baseline([1, 2, 3])
        self.assertEqual(self.stability.read_baseline(), {})

    def test_the_old_flat_shape_is_still_read(self):
        self.baseline({"pdf": {"pages": 800}})
        self.assertEqual(self.stability.read_baseline(), {"pdf": {"pages": 800}})

    def test_the_envelope_shape_is_unwrapped(self):
        self.baseline({"schema": 1, "artifacts": {"pdf": {"pages": 800}}})
        self.assertEqual(self.stability.read_baseline(), {"pdf": {"pages": 800}})


class CompareTest(StabilityCase):
    def test_an_artifact_the_baseline_never_recorded_is_named(self):
        problems = self.stability.compare({"pdf": {"pages": 800}}, {})
        self.assertEqual(len(problems), 1)
        self.assertIn("先 --update-baseline", problems[0])

    def test_a_metric_inside_its_band_is_silent(self):
        problems = self.stability.compare(
            {"pdf": {"pages": 801, "bytes": 1000, "chars": 1000}},
            {"pdf": {"pages": 800, "bytes": 1000, "chars": 1000}},
        )
        self.assertEqual(problems, [])

    def test_a_metric_outside_its_band_is_reported_with_the_band(self):
        problems = self.stability.compare(
            {"pdf": {"pages": 900, "bytes": 1000, "chars": 1000}},
            {"pdf": {"pages": 800, "bytes": 1000, "chars": 1000}},
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("pages 800→900", problems[0])
        self.assertIn("容差 3%", problems[0])

    def test_a_zero_on_either_side_is_not_a_change(self):
        problems = self.stability.compare(
            {"pdf": {"pages": 800, "chars": 0}}, {"pdf": {"pages": 800, "chars": 1200}}
        )
        self.assertEqual(problems, [])


class MainTest(StabilityCase):
    def test_the_first_run_records_a_baseline(self):
        self.artifact("book.md")
        with mock.patch.object(
            self.stability, "measure", return_value={"md": {"pages": 0, "bytes": 1}}
        ):
            self.assertEqual(self.stability.main([]), 0)
        self.assertTrue(os.path.isfile(self.stability.baseline_path()))

    def test_a_recorded_baseline_is_reported_as_an_update(self):
        self.baseline({"artifacts": {"md": {"pages": 0, "bytes": 1}}})
        with mock.patch.object(
            self.stability, "measure", return_value={"md": {"pages": 0, "bytes": 2}}
        ):
            with mock.patch("builtins.print") as printed:
                self.assertEqual(
                    self.stability.main(["--update-baseline", "--reason", "改了图"]), 0
                )
        self.assertIn("更新", self.output(printed))

    def test_within_band_says_so_and_exits_zero(self):
        self.baseline({"artifacts": {"md": {"pages": 0, "bytes": 100}}})
        with mock.patch.object(
            self.stability, "measure", return_value={"md": {"pages": 0, "bytes": 100}}
        ):
            with mock.patch("builtins.print") as printed:
                self.assertEqual(self.stability.main([]), 0)
        self.assertIn("都在容差内", self.output(printed))

    def test_a_drift_is_printed_and_exits_one(self):
        self.baseline({"artifacts": {"md": {"pages": 0, "bytes": 100}}})
        with mock.patch.object(
            self.stability, "measure", return_value={"md": {"pages": 0, "bytes": 400}}
        ):
            with mock.patch("builtins.print") as printed:
                self.assertEqual(self.stability.main([]), 1)
        self.assertIn("产物漂移", self.output(printed))

    def test_json_output_carries_the_readings_and_the_verdict(self):
        self.baseline({"artifacts": {"md": {"pages": 0, "bytes": 100}}})
        with mock.patch.object(
            self.stability, "measure", return_value={"md": {"pages": 0, "bytes": 400}}
        ):
            with mock.patch("builtins.print") as printed:
                self.assertEqual(self.stability.main(["--json"]), 1)
        payload = json.loads(printed.call_args[0][0])
        self.assertEqual(payload["artifacts"]["md"]["bytes"], 400)
        self.assertEqual(len(payload["problems"]), 1)


class UpdateBaselineReasonTest(StabilityCase):
    """Re-recording a band is a review: it asks why, and the answer goes into the file."""

    def recorded(self) -> dict:
        with open(self.stability.baseline_path(), encoding="utf-8") as handle:
            return json.load(handle)

    def test_a_missing_reason_exits_two_and_leaves_the_baseline_alone(self):
        self.baseline({"artifacts": {"md": {"pages": 0, "bytes": 1}}})
        before = self.recorded()
        with mock.patch.object(self.stability, "measure") as measured:
            with mock.patch("builtins.print") as printed:
                self.assertEqual(self.stability.main(["--update-baseline"]), 2)
        measured.assert_not_called()
        self.assertIn("--reason", self.output(printed))
        self.assertEqual(self.recorded(), before)

    def test_the_reason_is_recorded_with_who_and_which_commit(self):
        self.baseline({"artifacts": {"md": {"pages": 0, "bytes": 1}}})

        def fake_git(*args: str) -> str:
            return {"config": "Ada", "rev-parse": "abc1234"}.get(args[0], "")

        reason = "一批插图让字节涨了 3.5%"
        with mock.patch.object(
            self.stability, "measure", return_value={"md": {"pages": 0, "bytes": 2}}
        ):
            with mock.patch.object(self.stability, "_git", side_effect=fake_git):
                with mock.patch("builtins.print") as printed:
                    code = self.stability.main(["--update-baseline", "--reason", reason])
        self.assertEqual(code, 0)
        payload = self.recorded()
        self.assertEqual(payload["reviewed"]["reason"], reason)
        self.assertEqual(payload["reviewed"]["by"], "Ada")
        self.assertEqual(payload["reviewed"]["commit"], "abc1234")
        self.assertRegex(payload["reviewed"]["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(payload["artifacts"]["md"]["bytes"], 2)
        self.assertIn(reason, self.output(printed))

    def test_a_recording_without_git_still_succeeds(self):
        with mock.patch.object(
            self.stability, "measure", return_value={"md": {"pages": 0, "bytes": 2}}
        ):
            with mock.patch.object(self.stability, "_git", return_value=""):
                self.assertEqual(
                    self.stability.main(["--update-baseline", "--reason", "新书首次记录"]), 0
                )
        payload = self.recorded()
        self.assertEqual(payload["reviewed"]["reason"], "新书首次记录")
        self.assertEqual(payload["reviewed"]["by"], "")

    def test_the_guidance_for_a_drift_names_the_reason_it_asks_for(self):
        self.baseline({"artifacts": {"md": {"pages": 0, "bytes": 100}}})
        with mock.patch.object(
            self.stability, "measure", return_value={"md": {"pages": 0, "bytes": 400}}
        ):
            with mock.patch("builtins.print") as printed:
                self.assertEqual(self.stability.main([]), 1)
        self.assertIn("--update-baseline --reason", self.output(printed))

    def test_a_reason_without_the_update_flag_exits_two(self):
        """Alone the flag has nowhere to go, so it is refused instead of dropped."""
        self.baseline({"artifacts": {"md": {"pages": 0, "bytes": 1}}})
        before = self.recorded()
        with mock.patch.object(self.stability, "measure") as measured:
            with mock.patch("builtins.print") as printed:
                self.assertEqual(self.stability.main(["--reason", "改了图"]), 2)
        measured.assert_not_called()
        self.assertIn("--update-baseline", self.output(printed))
        self.assertEqual(self.recorded(), before)

    def test_a_reason_alone_on_a_book_with_no_baseline_is_refused_too(self):
        """The first run records without a reason, but it does not take one quietly."""
        with mock.patch.object(
            self.stability, "measure", return_value={"md": {"pages": 0, "bytes": 2}}
        ):
            with mock.patch("builtins.print"):
                self.assertEqual(self.stability.main(["--reason", "新书"]), 2)
        self.assertFalse(os.path.isfile(self.stability.baseline_path()))


class MovingArtifactTest(StabilityCase):
    """An artifact being written while it is measured is skipped, not reported as drift."""

    def test_a_file_that_changes_during_the_measurement_is_named_and_left_out(self):
        path = self.artifact("book.md")
        calls = {"n": 0}

        def growing(_path):
            calls["n"] += 1
            with open(path, "a", encoding="utf-8") as handle:
                handle.write("x" * 10)
            return {"lines": 4, "bytes": 12, "chars": 6, "cjk": 0}

        moving: list[str] = []
        with mock.patch.object(self.stability.metrics, "artifact", side_effect=growing):
            found = self.stability.measure(moving)
        self.assertTrue(calls["n"])
        self.assertEqual(found, {})
        self.assertEqual(moving, ["md"])

    def test_a_settled_file_is_measured_normally(self):
        self.artifact("book.md")
        moving: list[str] = []
        with mock.patch.object(
            self.stability.metrics,
            "artifact",
            return_value={"lines": 4, "bytes": 12, "chars": 6, "cjk": 0},
        ):
            found = self.stability.measure(moving)
        self.assertIn("md", found)
        self.assertEqual(moving, [])

    def test_a_file_that_vanishes_mid_measurement_is_not_a_drift(self):
        path = self.artifact("book.md")

        def vanishing(_path):
            os.remove(path)
            return {"lines": 4, "bytes": 12, "chars": 6, "cjk": 0}

        moving: list[str] = []
        with mock.patch.object(self.stability.metrics, "artifact", side_effect=vanishing):
            found = self.stability.measure(moving)
        self.assertEqual(found, {})


if __name__ == "__main__":
    unittest.main()
