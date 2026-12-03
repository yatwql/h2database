#!/usr/bin/env python3
"""Tests for the make.py driver (steps, doctor, coverage gate, CLI)."""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:infra", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


def completed(code: int = 0, out: str = "", err: str = ""):
    result = mock.Mock()
    result.returncode = code
    result.stdout = out
    result.stderr = err
    return result


class MakeDriverTest(unittest.TestCase):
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

    def test_group_steps_are_selected(self):
        steps = self.make._select(self.args(command="build"))
        self.assertEqual([name for name, *_ in steps], list(self.make.GROUPS["build"]))

    def test_only_and_skip_narrow_the_selection(self):
        steps = self.make._select(self.args(command="build", only="to_html,to_pdf", skip="to_pdf"))
        self.assertEqual([name for name, *_ in steps], ["to_html"])

    def test_unknown_step_is_rejected(self):
        with self.assertRaises(SystemExit):
            self.make._select(self.args(only="nopy"))

    def test_test_command_runs_the_suite(self):
        steps = self.make._select(self.args(command="test"))
        self.assertEqual(steps[0][0], "unittest")

    def test_run_step_reports_failures(self):
        step = ("demo", "render/to_html.py", (), "build")
        failure = completed(1, out="boom\n", err="err\n")
        with mock.patch.object(self.make, "_step_process", return_value=failure):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                name, code, elapsed = self.make.run_step(step)
        self.assertEqual((name, code), ("demo", 1))
        self.assertGreaterEqual(elapsed, 0.0)
        self.assertIn("FAIL demo", buffer.getvalue())

    def test_a_started_step_announces_the_phase_and_nothing_else_on_success(self):
        # the start line is the only output a successful step produces: it tells the
        # operator which phase is running while the child may still be silent
        step = ("demo", "render/to_html.py", (), "build")
        with mock.patch.object(self.make, "_step_process", return_value=completed(0)):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                _name, code, _elapsed = self.make.run_step(step)
        self.assertEqual(code, 0)
        self.assertEqual(buffer.getvalue().strip(), ".. demo")

    def test_doctor_reports_missing_tools(self):
        # doctor probes optional tools through find_spec and shutil.which, so both
        # must be stubbed or the test result depends on the machine
        with (
            mock.patch.object(self.make.importlib.util, "find_spec", return_value=None),
            mock.patch.object(self.make.shutil, "which", return_value=None),
            mock.patch.object(self.make, "_step_process", return_value=completed(0)),
        ):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = self.make.doctor()
        self.assertEqual(code, 1)
        self.assertIn("MISSING", buffer.getvalue())

    def test_doctor_names_the_font_roles_it_will_use(self):
        """A font is configured in the book's base.json; doctor must show what won."""
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.make.doctor()
        out = buffer.getvalue()
        for role in ("font/screen", "font/print", "font/code"):
            self.assertIn(role, out)
        # the print stack never names a collection-only family: Chromium would emit Type3
        print_line = next(line for line in out.splitlines() if "font/print" in line)
        if self.make.fonts.index().get("Noto Sans CJK SC"):
            self.assertNotIn("Noto Sans CJK SC", print_line)

    def test_doctor_passes_when_everything_is_present(self):
        with (
            mock.patch.object(self.make.importlib.util, "find_spec", return_value=True),
            mock.patch.object(self.make.shutil, "which", return_value="/usr/bin/pandoc"),
            mock.patch.object(self.make._config, "missing_files", return_value=[], create=True),
            redirect_stdout(io.StringIO()),
        ):
            code = self.make.doctor()
        self.assertEqual(code, 0)

    def keep_the_active_book(self) -> None:
        """--book rebinds the process; put the previous binding back afterwards."""
        previous = self.make._config.current()
        previous_env = os.environ.get("BOOK_ROOT")
        self.addCleanup(self.make._config.reset, previous)
        self.addCleanup(self.restore_env, previous_env)

    def restore_env(self, value: str | None) -> None:
        if value is None:
            os.environ.pop("BOOK_ROOT", None)
        else:
            os.environ["BOOK_ROOT"] = value

    def test_an_explicit_book_without_book_toml_exits_two_before_any_step(self):
        empty = os.path.join(self.tmp.name, "not-a-book")
        os.makedirs(empty, exist_ok=True)
        self.keep_the_active_book()
        err = io.StringIO()
        with mock.patch.object(self.make, "run_step") as step, redirect_stderr(err):
            code = self.make.main(["check", "--book", empty])
        self.assertEqual(code, 2)
        self.assertIn("book.toml", err.getvalue())
        step.assert_not_called()

    def test_an_explicit_book_rebinds_the_active_one(self):
        other = _fixture.build_book(os.path.join(self.tmp.name, "second"))
        self.keep_the_active_book()
        with (
            mock.patch.object(self.make, "run_step", return_value=("x", 0, 0.0)),
            redirect_stdout(io.StringIO()),
        ):
            code = self.make.main(["check", "--book", other])
        self.assertEqual(code, 0)
        self.assertEqual(self.make.book_root(), os.path.abspath(other))

    def test_coverage_without_the_module(self):
        with (
            mock.patch.object(self.make.importlib.util, "find_spec", return_value=None),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.make.coverage(), 2)

    def test_coverage_enforces_the_threshold(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make.importlib.util, "find_spec", return_value=True),
            mock.patch.object(
                self.make.subprocess,
                "run",
                side_effect=[
                    completed(0),  # coverage erase
                    completed(0),
                    completed(1),
                    completed(0, out="{}"),
                    completed(0, out="{}"),
                ],
            ),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(), 1)
        self.assertIn("FAIL", buffer.getvalue())

    def test_a_thin_file_fails_the_coverage_gate(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make.importlib.util, "find_spec", return_value=True),
            mock.patch.object(
                self.make.subprocess,
                "run",
                side_effect=[
                    completed(0),
                    completed(0),
                    completed(0, out="{}"),
                    completed(0, out="{}"),
                ],
            ),
            mock.patch.object(
                self.make, "thin_files", return_value=[("bookwright/src/python/x.py", 12)]
            ),
            mock.patch.object(self.make, "recorded_files", return_value=set()),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(), 1)
        self.assertIn("per-file floor", buffer.getvalue())

    def _cover(self, *, slow_env: str = "", **kwargs):
        """Drive coverage() with a recording subprocess.run and return the commands."""
        calls = []

        def run(command, **inner):
            calls.append(command)
            return completed(0, out="{}")

        with (
            mock.patch.object(self.make.importlib.util, "find_spec", return_value=True),
            mock.patch.object(self.make.subprocess, "run", side_effect=run),
            mock.patch.dict(os.environ, {"BOOK_SLOW": slow_env}),
            redirect_stdout(io.StringIO()),
        ):
            self.make.coverage(**kwargs)
        # the first call erases stale data; the one that names the tier is `run`
        return next(command for command in calls if "run" in command)

    def test_coverage_default_measures_the_fast_tier_only(self):
        self.assertIn("tier_fast", self._cover())

    def test_coverage_full_measures_the_slow_tier_too(self):
        self.assertNotIn("tier_fast", self._cover(full=True))

    def test_coverage_follows_book_slow_from_the_environment(self):
        self.assertNotIn("tier_fast", self._cover(slow_env="1"))

    def test_thin_files_reads_the_coverage_json(self):
        payload = json.dumps(
            {
                "files": {
                    "bookwright/src/python/thin.py": {
                        "summary": {"num_statements": 20, "percent_covered": 10.0}
                    },
                    "bookwright/src/python/ok.py": {
                        "summary": {"num_statements": 20, "percent_covered": 95.0}
                    },
                    "bookwright/src/python/tiny.py": {
                        "summary": {"num_statements": 2, "percent_covered": 0.0}
                    },
                }
            }
        )
        with mock.patch.object(self.make.subprocess, "run", return_value=completed(0, out=payload)):
            self.assertEqual(self.make.thin_files(60), [("bookwright/src/python/thin.py", 10)])

    def test_a_recorded_file_is_judged_by_its_own_number_not_the_floor(self):
        """Two mechanisms, two jobs: the floor is for modules nobody recorded yet.

        Applying it to recorded files asks 90% of paths only a browser run reaches,
        which is a gate no one can keep green.
        """
        payload = self._ratchet_payload({"bookwright/src/python/thin.py": 40.0})
        with mock.patch.object(self.make.subprocess, "run", return_value=completed(0, out=payload)):
            self.assertEqual(self.make.thin_files(90, {"bookwright/src/python/thin.py"}), [])
            self.assertEqual(
                self.make.thin_files(90),
                [("bookwright/src/python/thin.py", 40)],
            )

    def test_recording_the_baseline_is_not_blocked_by_its_own_floor(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make.subprocess, "run", return_value=completed(0, out="{}")),
            mock.patch.object(self.make, "coverage_ratchet", return_value=([], "coverage.json")),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(update_baseline=True), 0)
        self.assertIn("coverage baseline written", buffer.getvalue())

    def test_the_measured_suite_logs_into_a_session_directory(self):
        seen = {}

        def run(argv, **kwargs):
            seen.update(kwargs)
            return completed(0)

        with mock.patch.object(self.make.subprocess, "run", side_effect=run):
            self.make.coverage()
        self.assertIn("BOOK_LOG_DIR", seen.get("env") or {})

    def _ratchet_payload(self, values: dict) -> str:
        return json.dumps(
            {
                "files": {
                    name: {"summary": {"num_statements": 20, "percent_covered": pct}}
                    for name, pct in values.items()
                }
            }
        )

    def test_coverage_baseline_records_every_file(self):
        payload = self._ratchet_payload({"bookwright/src/python/a.py": 90.0})
        with mock.patch.object(self.make.subprocess, "run", return_value=completed(0, out=payload)):
            drops, path = self.make.coverage_ratchet(update=True)
        self.assertEqual(drops, [])
        self.assertTrue(os.path.isfile(path))
        with open(path, encoding="utf-8") as fh:
            self.assertIn("bookwright/src/python/a.py", json.load(fh)["files"])

    def test_a_file_below_its_baseline_is_reported(self):
        self._ratchet_payload({"bookwright/src/python/a.py": 90.0})
        with mock.patch.object(
            self.make.subprocess,
            "run",
            return_value=completed(
                0, out=self._ratchet_payload({"bookwright/src/python/a.py": 90.0})
            ),
        ):
            self.make.coverage_ratchet(update=True)
        with mock.patch.object(
            self.make.subprocess,
            "run",
            return_value=completed(
                0, out=self._ratchet_payload({"bookwright/src/python/a.py": 77.5})
            ),
        ):
            drops, _ = self.make.coverage_ratchet()
        self.assertEqual(drops, [("bookwright/src/python/a.py", 90.0, 77.5)])

    def test_a_rising_file_does_not_lower_the_baseline(self):
        with mock.patch.object(
            self.make.subprocess,
            "run",
            return_value=completed(
                0, out=self._ratchet_payload({"bookwright/src/python/a.py": 50.0})
            ),
        ):
            self.make.coverage_ratchet(update=True)
        with mock.patch.object(
            self.make.subprocess,
            "run",
            return_value=completed(
                0, out=self._ratchet_payload({"bookwright/src/python/a.py": 60.0})
            ),
        ):
            drops, _ = self.make.coverage_ratchet()
        self.assertEqual(drops, [])

    def test_main_report_forwards_its_own_arguments(self):
        with mock.patch.object(self.make.subprocess, "run", return_value=completed(0)) as run:
            self.assertEqual(self.make.main(["report", "--json"]), 0)
        self.assertIn("--json", run.call_args[0][0])

    def test_report_delegates_to_the_scorecard(self):
        with mock.patch.object(self.make.subprocess, "run", return_value=completed(0)) as run:
            self.assertEqual(self.make.report(["--json"]), 0)
        self.assertIn("scorecard.py", " ".join(run.call_args[0][0]))

    def test_main_runs_steps_and_stops_on_failure(self):
        with (
            mock.patch.object(self.make, "_step_process", return_value=completed(1)),
            redirect_stdout(io.StringIO()),
        ):
            code = self.make.main(["build", "--only", "to_html"])
        self.assertEqual(code, 1)

    def test_main_keep_going_counts_every_failure(self):
        with (
            mock.patch.object(self.make, "_step_process", return_value=completed(1)),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            code = self.make.main(
                ["build", "--only", "to_html,to_pdf", "--keep-going", "--timings"]
            )
        self.assertEqual(code, 1)

    def test_main_full_flips_the_slow_flag(self):
        with (
            mock.patch.object(self.make, "_step_process", return_value=completed(0)),
            mock.patch.dict(os.environ, {}, clear=False),
        ):
            with redirect_stdout(io.StringIO()):
                self.make.main(["test", "--full"])
            self.assertEqual(os.environ.get("BOOK_SLOW"), "1")
        os.environ.pop("BOOK_SLOW", None)

    def test_main_with_nothing_selected(self):
        with redirect_stdout(io.StringIO()) as buffer:
            code = self.make.main(["build", "--only", "to_html", "--skip", "to_html"])
        self.assertEqual(code, 0)
        self.assertIn("nothing to do", buffer.getvalue())

    def test_a_missing_optional_tool_is_reported_not_fatal(self):
        with mock.patch.object(self.make.importlib.util, "find_spec", return_value=None):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = self.make.doctor()
        self.assertIn("pandoc", buffer.getvalue())
        self.assertIn(code, (0, 1))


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

    def test_a_timed_out_step_kills_the_group_and_reraises(self):
        proc = mock.Mock(pid=4321, returncode=0)
        proc.communicate.side_effect = [self.make.subprocess.TimeoutExpired("cmd", 1), ("", "")]
        with (
            mock.patch.object(self.make.subprocess, "Popen", return_value=proc),
            mock.patch.object(self.make.os, "killpg", side_effect=OSError("gone")),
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
            mock.patch.object(
                self.make.subprocess,
                "run",
                side_effect=[completed(0), self.make.subprocess.TimeoutExpired("c", 1)],
            ),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(), 2)
        with (
            mock.patch.object(
                self.make.subprocess,
                "run",
                side_effect=[completed(0), completed(1, out="boom", err="err"), completed(0)],
            ),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(), 1)

    def test_coverage_records_and_enforces_the_baseline(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make, "thin_files", return_value=[]),
            mock.patch.object(self.make, "coverage_ratchet", return_value=([], "coverage.json")),
            mock.patch.object(self.make.subprocess, "run", return_value=completed(0)),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(update_baseline=True), 0)
        self.assertIn("coverage baseline written", buffer.getvalue())
        with (
            mock.patch.object(self.make, "thin_files", return_value=[]),
            mock.patch.object(
                self.make,
                "coverage_ratchet",
                return_value=([("src/a.py", 90.0, 80.0)], "coverage.json"),
            ),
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
            self.assertEqual(self.make._coverage_json(), {})

    def test_percentages_skip_a_module_too_small_to_judge(self):
        payload = {
            "files": {
                "a.py": {"summary": {"num_statements": 3, "percent_covered": 0.0}},
                "b.py": {"summary": {"num_statements": 30, "percent_covered": 91.27}},
            }
        }
        self.assertEqual(self.make._percentages(payload), {"b.py": 91.3})

    def test_a_missing_baseline_file_is_not_a_drop(self):
        """Nothing recorded yet: the first run records, it does not fail."""
        absent = os.path.join(self.tmp.name, "no-such-baseline.json")
        with mock.patch.object(self.make, "coverage_baseline_path", return_value=absent):
            self.assertEqual(self.make.coverage_ratchet(), ([], absent))

    def test_an_unreadable_baseline_file_is_not_a_drop(self):
        path = self.make.coverage_baseline_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"files": {}}')
        with (
            mock.patch.object(self.make, "_coverage_json", return_value={}),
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
            mock.patch.object(self.make, "coverage", return_value=0) as covered,
            mock.patch.object(self.make, "mutation", return_value=0) as mutated,
        ):
            self.assertEqual(self.make.main(["cover"]), 0)
            self.assertEqual(self.make.main(["mutation"]), 0)
        covered.assert_called_once()
        mutated.assert_called_once()


class MakeEnvironmentTest(unittest.TestCase):
    """The interpreter guard, the pins and the CLI's remaining edges."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.make = _fixture.load_module(self.root, "make")

    def test_venv_python_is_found_under_the_book(self):
        candidate = os.path.join(self.root, ".venv", "bin", "python")
        os.makedirs(os.path.dirname(candidate), exist_ok=True)
        open(candidate, "w").close()
        with mock.patch.object(self.make, "book_root", lambda: self.root):
            self.assertEqual(self.make.venv_python(), os.path.normpath(candidate))

    def test_the_interpreter_guard_speaks_only_when_it_must(self):
        make = self.make
        self.assertIsNone(make.interpreter_problem(None, "/usr/bin/python3"))
        with mock.patch.dict(os.environ, {"BOOK_ALLOW_SYSTEM_PYTHON": "1"}):
            self.assertIsNone(make.interpreter_problem("/project/.venv", "/usr/bin/python3"))
        self.assertIsNone(make.interpreter_problem("/x/python", "/x/python"))
        self.assertIn(
            "not the project virtualenv",
            make.interpreter_problem("/x/python", "/usr/bin/python3") or "",
        )

    def test_the_guard_refuses_a_system_interpreter(self):
        stderr = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=False) as env:
            env.pop("BOOK_ALLOW_SYSTEM_PYTHON", None)
            with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                self.make.enforce_venv("/x/python", "/usr/bin/python3")
        self.assertEqual(raised.exception.code, 3)
        self.assertIn("override", stderr.getvalue())

    def test_pins_are_read_from_requirements(self):
        with open(os.path.join(self.root, "requirements.txt"), "w", encoding="utf-8") as handle:
            handle.write("# pinned\nruff==0.5.1  # lint\nno-pin\npytest_extras==2.0\n")
        pins = self.make.pinned_versions()
        self.assertEqual(pins["ruff"], "0.5.1")
        self.assertEqual(pins["pytest-extras"], "2.0")
        self.assertNotIn("no-pin", pins)

    def test_a_step_that_finishes_returns_its_streams(self):
        proc = mock.Mock(pid=1, returncode=0)
        proc.communicate.return_value = ("out", "err")
        with mock.patch.object(self.make.subprocess, "Popen", return_value=proc):
            result = self.make._step_process(["demo"], 5)
        self.assertEqual((result.returncode, result.stdout), (0, "out"))

    def test_doctor_confirms_a_matching_venv(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.make, "venv_python", return_value=sys.executable),
            mock.patch.object(self.make, "pin_drift", return_value=[]),
            mock.patch.dict(self.make.OPTIONAL_TOOLS, {}, clear=True),
            mock.patch.object(self.make._config, "missing_files", return_value=[], create=True),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.doctor(), 0)
        self.assertIn("venv        : ok", buffer.getvalue())

    def test_an_unknown_edition_is_a_usage_error(self):
        stderr = io.StringIO()
        with mock.patch.dict(os.environ, {"BOOK_EDITION": "nope"}):
            with redirect_stderr(stderr):
                self.assertEqual(self.make.main(["check"]), 2)
        self.assertIn("error:", stderr.getvalue())

    def test_an_explicit_edition_reaches_the_environment(self):
        args = self.make._parser().parse_args(["check", "--edition", "v2"])
        previous = os.environ.pop("BOOK_EDITION", None)
        self.addCleanup(self.restore_edition, previous)
        self.make._apply_selection(args)
        self.assertEqual(os.environ.get("BOOK_EDITION"), "v2")

    def restore_edition(self, previous: str | None) -> None:
        if previous is None:
            os.environ.pop("BOOK_EDITION", None)
        else:
            os.environ["BOOK_EDITION"] = previous

    def test_main_dispatches_doctor(self):
        with mock.patch.object(self.make, "doctor", return_value=0) as doctor:
            self.assertEqual(self.make.main(["doctor"]), 0)
        doctor.assert_called_once()

    def test_the_entry_point_runs_the_driver(self):
        with mock.patch.dict(os.environ, {"BOOK_ALLOW_SYSTEM_PYTHON": "1"}):
            code, out = _fixture.run_inproc(self.root, "make.py", "--help")
        self.assertEqual(code, 0, out[-300:])


class StaleBuildBeforeDeliveryTest(unittest.TestCase):
    """`deliver` renders from `dist/`: a manuscript edit must not be delivered stale."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "make")

    def dist(self, name: str) -> str:
        path = os.path.join(self.root, "dist", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path

    def stamp_dist(self, stamp: float) -> None:
        for name in ("test-book.md", "test-book.html"):
            path = self.dist(name)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("x")
            os.utime(path, (stamp, stamp))

    def stamp_cover(self, stamp: float) -> None:
        cover = os.path.join(self.root, "data", "manuscript", "cover.md")
        os.utime(cover, (stamp, stamp))

    def test_a_newer_manuscript_asks_for_the_build_steps(self):
        now = time.time()
        self.stamp_dist(now - 60)
        self.stamp_cover(now)
        self.assertEqual(self.mod.stale_build_steps(), ("cover_stats", "rebuild_merged", "to_html"))

    def test_a_built_manuscript_needs_no_build(self):
        # every manuscript file carries the fixture's own mtime, so the build has to
        # sit after them; a fixed past timestamp would be stale by construction
        now = time.time()
        self.stamp_cover(now - 60)
        self.stamp_dist(now)
        self.assertEqual(self.mod.stale_build_steps(), ())

    def test_missing_artifacts_always_ask_for_the_build(self):
        self.assertEqual(self.mod.stale_build_steps(), ("cover_stats", "rebuild_merged", "to_html"))

    def test_an_explicit_only_list_is_left_alone(self):
        steps = [("to_pdf", "render/to_pdf.py", (), "deliver")]
        self.assertEqual(self.mod._with_stale_build(steps, "deliver", True), steps)

    def test_a_delivery_run_gains_the_build_it_depends_on(self):
        steps = [("to_pdf", "render/to_pdf.py", (), "deliver")]
        out = self.mod._with_stale_build(steps, "deliver", False)
        self.assertEqual(
            [step[0] for step in out][:3], ["cover_stats", "rebuild_merged", "to_html"]
        )
        self.assertEqual(out[-1][0], "to_pdf")

    def test_a_check_run_is_not_prepended(self):
        steps = [("structure", "audit/structure.py", (), "verify")]
        self.assertEqual(self.mod._with_stale_build(steps, "check", False), steps)


class CompareCommandTest(unittest.TestCase):
    """`make.py compare` measures a snapshot and saves the report; the audit script only prints."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        snapshot = os.path.join(self.root, "data", "snapshots", "test-book", "2026-01-01")
        os.makedirs(os.path.join(snapshot, "manuscript"), exist_ok=True)
        os.makedirs(os.path.join(snapshot, "artifacts"), exist_ok=True)
        with open(os.path.join(snapshot, "manuscript", "ch1-test.md"), "w", encoding="utf-8") as fh:
            fh.write("# 第1章 样例\n\n正文一段，见 `A.java:1`。\n")
        self.mod = _fixture.load_module(self.root, "make")

    def reports(self) -> list[str]:
        folder = os.path.join(self.root, "test-reports")
        if not os.path.isdir(folder):
            return []
        return sorted(os.listdir(folder))

    def test_it_saves_markdown_and_json(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.compare([])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        names = self.reports()
        self.assertTrue(any(name.endswith(".md") for name in names), names)
        self.assertTrue(any(name.endswith(".json") for name in names), names)


class ForwardedCommandTest(unittest.TestCase):
    """The commands that hand their flags to another entry point."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "make")

    def test_a_tool_runs_in_a_child_process_and_its_code_is_the_answer(self):
        with mock.patch.object(self.mod.subprocess, "run", return_value=completed(3)) as run:
            self.assertEqual(self.mod._run_tool("core/ledger.py", ["--x"]), 3)
        self.assertEqual(run.call_args.args[0][-1], "--x")

    def test_the_draft_and_ledger_commands_run_their_tool(self):
        for command, script in (("draft", "core/draft_paragraph.py"), ("ledger", "core/ledger.py")):
            with mock.patch.object(self.mod, "_run_tool", return_value=0) as run:
                self.assertEqual(self.mod.main([command, "--x"]), 0)
            self.assertEqual(run.call_args.args[0], script)

    def test_the_compare_command_forwards_its_flags(self):
        with mock.patch.object(self.mod, "compare", return_value=0) as compare:
            self.assertEqual(self.mod.main(["compare", "--manuscript", "old"]), 0)
        self.assertEqual(compare.call_args.args[0], ["--manuscript", "old"])

    def test_a_delivery_with_nothing_stale_keeps_its_steps(self):
        steps = [("to_pdf",)]
        with mock.patch.object(self.mod, "stale_build_steps", return_value=()):
            self.assertIs(self.mod._with_stale_build(steps, "deliver", False), steps)

    def test_a_report_folder_that_cannot_be_created_stops_the_run(self):
        blocker = os.path.join(self.tmp.name, "blocker")
        with open(blocker, "w", encoding="utf-8") as fh:
            fh.write("not a directory\n")
        spec = mock.Mock()
        stub = mock.Mock()
        stub.snapshot_root.return_value = "/nowhere/manuscript"
        stub.measure_side.return_value = {}
        stub.report.return_value = "报告"
        stderr = io.StringIO()
        with (
            mock.patch.object(
                self.mod.importlib.util, "spec_from_file_location", return_value=spec
            ),
            mock.patch.object(self.mod.importlib.util, "module_from_spec", return_value=stub),
            mock.patch.object(self.mod._config, "BASE_POLICY", {"reports": {"dir": "blocker/sub"}}),
            redirect_stdout(io.StringIO()),
            redirect_stderr(stderr),
        ):
            code = self.mod.compare(["--manuscript", "old"])
        self.assertEqual(code, 1)
        self.assertIn("报告未保存", stderr.getvalue())


class StaleBuildPrefixTest(unittest.TestCase):
    """The prefix is the stale steps the selected run does not already carry."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "make")

    def test_stale_steps_already_selected_add_no_prefix(self):
        steps = [("cover_stats",), ("to_html",)]
        with mock.patch.object(
            self.mod, "stale_build_steps", return_value=("cover_stats", "to_html")
        ):
            self.assertEqual(self.mod._with_stale_build(steps, "deliver", False), steps)


class StepSkipNotesTest(unittest.TestCase):
    """A step's `[skip]` line has no other way to be heard: its stdout is captured."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.make = _fixture.load_module(_fixture.build_book(self.tmp.name), "make")

    def test_a_skipped_step_hands_its_reason_to_the_run(self):
        step = ("epub_check", "render/epubcheck.py", (), "deliver")
        echoed = completed(0, out="  stage a 1.00s\n[skip] epubcheck 未安装\nnoise\n")
        notes: list[str] = []
        with mock.patch.object(self.make, "_step_process", return_value=echoed):
            _name, code, _elapsed = self.make.run_step(step, [], notes)
        self.assertEqual(code, 0)
        self.assertEqual(notes, ["[skip] epubcheck 未安装"])

    def test_a_step_that_says_nothing_about_skipping_leaves_the_sink_empty(self):
        step = ("to_epub", "render/to_epub.py", (), "deliver")
        notes: list[str] = []
        with mock.patch.object(self.make, "_step_process", return_value=completed(0, out="ok\n")):
            self.make.run_step(step, [], notes)
        self.assertEqual(notes, [])


if __name__ == "__main__":
    unittest.main()
