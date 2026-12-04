#!/usr/bin/env python3
"""The runner's stage and switch plumbing: timings, skip notes, per-run switches.

Split out of `test_make.py`, which sits near its length budget: these cases are about
what `run_step`/`_run_steps` do with a step's output, not about the step table.
"""

from __future__ import annotations

import argparse
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:infra", "tier:fast")


def completed(code: int = 0, out: str = "", err: str = ""):
    """A finished subprocess, as `_step_process` returns one."""
    return mock.Mock(returncode=code, stdout=out, stderr=err)


class StageSinkTest(unittest.TestCase):
    """`run_step` reads the stage lines a renderer printed and can hand them on."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.make = _fixture.load_module(self.root, "make")

    def fake(self):
        return completed(0, out="  stage browser 1.25s\n  stage weld 2.50s\n")

    def test_the_stages_are_collected_when_a_sink_is_given(self):
        sink: list[tuple[str, float]] = []
        with mock.patch.object(self.make, "_step_process", return_value=self.fake()):
            self.make.run_step(("to_pdf", "x.py", (), "deliver"), sink)
        self.assertEqual(sink, [("to_pdf.browser", 1.25), ("to_pdf.weld", 2.5)])

    def test_without_a_sink_the_step_still_reports(self):
        with mock.patch.object(self.make, "_step_process", return_value=self.fake()):
            name, code, _elapsed = self.make.run_step(("to_pdf", "x.py", (), "deliver"))
        self.assertEqual((name, code), ("to_pdf", 0))

    def test_every_stage_line_reaches_the_log_once(self):
        """The child's stdout is captured and gone; the log is what a later reader has."""
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make, "_step_process", return_value=self.fake()),
            mock.patch.object(self.make, "LOG") as log,
            redirect_stdout(buffer),
        ):
            self.make.run_step(("to_pdf", "x.py", (), "deliver"))
        self.assertEqual(
            log.info.call_args_list,
            [
                mock.call("stage %s %.2fs", "to_pdf.browser", 1.25),
                mock.call("stage %s %.2fs", "to_pdf.weld", 2.5),
            ],
        )
        # and the person watching the terminal sees the same numbers
        self.assertIn("stage to_pdf.weld 2.50s", buffer.getvalue())


class StagePlumbingTest(unittest.TestCase):
    """`_run_steps` hands a delivery step's phases to the perf writer."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.make = _fixture.load_module(self.root, "make")

    def args(self):
        return argparse.Namespace(
            command="deliver",
            only="to_pdf",
            skip="",
            full=False,
            timings=False,
            keep_going=False,
            no_font_merge=False,
            preview=False,
        )

    def test_a_delivery_run_records_the_stages_it_collected(self):
        recorded: dict = {}

        def step(_step, stages=None, _notes=None):
            if stages is not None:
                stages.append(("to_pdf.weld", 61.5))
            return ("to_pdf", 0, 152.9)

        with (
            mock.patch.object(self.make, "run_step", side_effect=step),
            mock.patch(
                "lib._perfhistory.record",
                side_effect=lambda *a, **k: recorded.update(args=a, kwargs=k),
            ),
        ):
            self.assertEqual(self.make._run_steps(self.args()), 0)
        steps = recorded["args"][2]
        self.assertIn({"step": "deliver.to_pdf.weld", "seconds": 61.5}, steps)
        self.assertIn({"step": "deliver.to_pdf", "seconds": 152.9}, steps)

    def test_the_run_ends_with_one_line_per_step_of_stages(self):
        def step(_step, stages=None, _notes=None):
            if stages is not None:
                stages.extend([("to_pdf.browser", 18.98), ("to_pdf.weld", 52.95)])
            return ("to_pdf", 0, 133.56)

        buffer = io.StringIO()
        with (
            mock.patch.object(self.make, "run_step", side_effect=step),
            mock.patch.object(self.make, "LOG") as log,
            mock.patch("lib._perfhistory.record"),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make._run_steps(self.args()), 0)
        line = "to_pdf: browser 18.98s weld 52.95s（阶段合计 71.93s）"
        self.assertIn(line, buffer.getvalue())
        self.assertIn(mock.call("%s", line), log.info.call_args_list)


class RunSwitchTest(unittest.TestCase):
    """Per-run switches reach the child steps as environment (rf-138)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.make = _fixture.load_module(self.root, "make")

    def args(self, **kwargs):
        base = {"full": False, "no_font_merge": False, "preview": False, "no_weld_cache": False}
        base.update(kwargs)
        return argparse.Namespace(**base)

    def test_no_font_merge_turns_the_weld_off_for_the_run(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BOOK_PDF_FONT_MERGE", None)
            self.make._apply_run_switches(self.args(no_font_merge=True))
            self.assertEqual(os.environ.get("BOOK_PDF_FONT_MERGE"), "0")

    def test_no_weld_cache_turns_the_cache_off_for_the_run(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BOOK_WELD_CACHE", None)
            self.make._apply_run_switches(self.args(no_weld_cache=True))
            self.assertEqual(os.environ.get("BOOK_WELD_CACHE"), "0")

    def test_a_step_s_skip_lines_are_collected(self):
        notes: list[str] = []
        with mock.patch.object(
            self.make,
            "_step_process",
            return_value=completed(0, out="[skip] epubcheck 未安装\n"),
        ):
            self.make.run_step(("epub_check", "x.py", (), "deliver"), None, notes)
        self.assertTrue(any("epubcheck" in note for note in notes), notes)

    def test_preview_writes_one_level_down(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BOOK_DIST_SUBDIR", None)
            self.make._apply_run_switches(self.args(preview=True))
            self.assertEqual(os.environ.get("BOOK_DIST_SUBDIR"), "preview")

    def test_clearing_a_directory_that_does_not_exist_is_not_an_error(self):
        # the first preview run: nothing to clear, and nothing gets created either
        self.make._clear_preview()
        self.assertFalse(os.path.exists(os.path.join(self.root, "dist", "preview")))

    def test_a_preview_that_cannot_be_deleted_does_not_fail_the_build(self):
        folder = os.path.join(self.root, "dist", "preview")
        os.makedirs(folder, exist_ok=True)
        with mock.patch.object(self.make.shutil, "rmtree", side_effect=OSError("busy")):
            self.make._clear_preview()  # reported by the filesystem, not by the build
        self.assertTrue(os.path.isdir(folder))

    def test_a_new_preview_replaces_the_previous_one(self):
        folder = os.path.join(self.root, "dist", "preview")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "old.pdf"), "w", encoding="utf-8") as handle:
            handle.write("stale")
        self.make._clear_preview()
        self.assertFalse(os.path.exists(folder))

    def test_nothing_is_set_when_both_are_off(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            for name in ("BOOK_PDF_FONT_MERGE", "BOOK_DIST_SUBDIR"):
                os.environ.pop(name, None)
            self.make._apply_run_switches(self.args())
            self.assertNotIn("BOOK_PDF_FONT_MERGE", os.environ)
            self.assertNotIn("BOOK_DIST_SUBDIR", os.environ)


class DeliveryTimingTest(unittest.TestCase):
    """A delivery run's steps reach the perf window (`rf-140`)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.make = _fixture.load_module(self.root, "make")
        self.stages = _fixture.load_module(self.root, "_stages")

    def test_a_delivery_run_records_its_steps_with_the_command_in_the_name(self):
        recorded = {}
        # the module imports the writer inside the function, so the patch goes on the
        # lib module that import resolves, not on an attribute of `make`
        with mock.patch(
            "lib._perfhistory.record", side_effect=lambda *a, **k: recorded.update(args=a)
        ):
            self.stages.record("deliver", [("to_pdf", 161.4), ("verify_pdf", 18.1)], 183.1)
        args = recorded["args"]
        self.assertEqual(args[0], "deliver")
        self.assertEqual(args[1], 183.1)
        self.assertEqual(
            args[2],
            [
                {"step": "deliver.to_pdf", "seconds": 161.4},
                {"step": "deliver.verify_pdf", "seconds": 18.1},
            ],
        )

    def test_a_gate_run_is_not_recorded_twice(self):
        with mock.patch("lib._perfhistory.record") as record:
            self.stages.record("check", [("structure", 1.0)], 1.0)
        record.assert_not_called()

    def test_an_empty_run_writes_nothing(self):
        with mock.patch("lib._perfhistory.record") as record:
            self.stages.record("deliver", [], 0.0)
        record.assert_not_called()

    def test_a_steps_phases_are_recorded_beside_its_total(self):
        recorded = {}
        with mock.patch(
            "lib._perfhistory.record", side_effect=lambda *a, **k: recorded.update(args=a)
        ):
            self.stages.record(
                "deliver",
                [("to_pdf", 161.4)],
                161.4,
                [("to_pdf.weld", 40.0), ("to_pdf.compress", 2.5)],
            )
        self.assertEqual(
            recorded["args"][2],
            [
                {"step": "deliver.to_pdf", "seconds": 161.4},
                {"step": "deliver.to_pdf.weld", "seconds": 40.0},
                {"step": "deliver.to_pdf.compress", "seconds": 2.5},
            ],
        )

    def test_a_failed_step_offers_no_phases(self):
        step = ("to_pdf", "render/to_pdf.py", (), "deliver")
        stdout = "  stage render-parts 80.00s\n  stage merge 4.00s\n"
        stages: list = []
        with mock.patch.object(self.make, "_step_process", return_value=completed(1, out=stdout)):
            with redirect_stdout(io.StringIO()):
                self.make.run_step(step, stages)
        self.assertEqual(stages, [])

    def test_a_successful_step_hands_its_phases_over_and_prints_them(self):
        step = ("to_pdf", "render/to_pdf.py", (), "deliver")
        stdout = "  stage render-parts 80.00s\n  stage merge 4.00s\n"
        stages: list = []
        with mock.patch.object(self.make, "_step_process", return_value=completed(0, out=stdout)):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                self.make.run_step(step, stages)
        self.assertEqual(stages, [("to_pdf.render-parts", 80.0), ("to_pdf.merge", 4.0)])
        # the child's stdout is captured, so the lines are re-printed here for a reader
        self.assertIn("  stage to_pdf.render-parts 80.00s", buffer.getvalue())
