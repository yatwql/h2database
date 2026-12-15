#!/usr/bin/env python3
"""The make.py driver: step selection, `run_step`, doctor, the coverage gate, dispatch.

The failure paths live next door in `test_make_failure_paths.py`, the sub-commands in
`test_make_commands.py`.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture
from _make_cases import _coverage, _proc, completed

TAGS = ("layer:infra", "tier:fast")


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

    def test_a_category_and_only_both_narrow_the_selection(self):
        steps = self.make._select(self.args(command="check", category="build", only="to_html"))
        self.assertEqual([name for name, *_ in steps], ["to_html"])

    def test_unknown_step_is_rejected(self):
        with self.assertRaises(SystemExit):
            self.make._select(self.args(only="nopy"))

    def test_a_check_tier_step_gets_pointed_at_its_own_runner(self):
        # `make check --only lint` reads as a typo, but lint is a step of the check tiers:
        # the message has to say where it does live, or the reader goes looking for a typo
        with self.assertRaises(SystemExit) as caught:
            self.make._select(self.args(only="lint"))
        message = str(caught.exception)
        self.assertIn("lint", message)
        self.assertIn("check 档", message)
        self.assertIn("scripts/check", message)

    def test_a_name_that_is_nowhere_is_still_unknown(self):
        with self.assertRaises(SystemExit) as caught:
            self.make._select(self.args(only="nopy"))
        self.assertIn("既不是", str(caught.exception))

    def test_the_snapshot_command_pairs_the_manuscript_with_its_artifacts(self):
        # one command, because the two halves are only worth keeping together: import each,
        # link them (that is where the batch block is written), then verify both
        calls: list[list[str]] = []
        with mock.patch.object(
            self.make,
            "_run_tool",
            lambda script, extra=None: calls.append([script, *(extra or [])]) or 0,
        ):
            code = self.make.snapshot_pair("2026-12-05", "2026-12-05")
        self.assertEqual(code, 0)
        self.assertEqual(
            [argv[1] for argv in calls], ["import", "import-artifacts", "link", "verify", "verify"]
        )
        self.assertTrue(all(argv[0] == "manuscript/snapshot.py" for argv in calls))
        self.assertEqual(calls[0][3], "2026-12-05-manuscript")
        self.assertEqual(calls[1][3], "2026-12-05")
        self.assertEqual(calls[2][1:], ["link", "2026-12-05-manuscript", "2026-12-05"])
        self.assertEqual([argv[2] for argv in calls[3:]], ["2026-12-05-manuscript", "2026-12-05"])

    def test_a_failing_snapshot_step_stops_the_pair(self):
        with mock.patch.object(self.make, "_run_tool", lambda script, extra=None: 2):
            self.assertEqual(self.make.snapshot_pair("x", "2026-12-05"), 2)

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

    def test_the_coverage_gate_make_exposes_is_the_module_own_function(self):
        """Moving the gate out of make.py may not fork it: the names are the module's."""
        for name in (
            "coverage",
            "coverage_baseline_path",
            "coverage_ratchet",
            "recorded_files",
            "thin_files",
        ):
            with self.subTest(name=name):
                self.assertIs(getattr(self.make, name), getattr(_coverage, name))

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
            mock.patch.object(_proc, "run_in_own_group", return_value=completed(0)),
            mock.patch.object(
                self.make.subprocess,
                "run",
                side_effect=[
                    completed(0),  # coverage erase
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
            mock.patch.object(_proc, "run_in_own_group", return_value=completed(0)),
            mock.patch.object(
                self.make.subprocess,
                "run",
                side_effect=[
                    completed(0),
                    completed(0, out="{}"),
                    completed(0, out="{}"),
                ],
            ),
            mock.patch.object(
                _coverage, "thin_files", return_value=[("bookwright/src/python/x.py", 12)]
            ),
            mock.patch.object(_coverage, "recorded_files", return_value=set()),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(), 1)
        self.assertIn("per-file floor", buffer.getvalue())

    def _cover(self, *, slow_env: str = "", **kwargs):
        """Drive coverage() with recording seams and return the measured command."""
        calls = []

        def run(command, **inner):
            calls.append(command)
            return completed(0, out="{}")

        with (
            mock.patch.object(self.make.importlib.util, "find_spec", return_value=True),
            mock.patch.object(_proc, "run_in_own_group", side_effect=run),
            mock.patch.object(self.make.subprocess, "run", side_effect=run),
            mock.patch.dict(os.environ, {"BOOK_SLOW": slow_env}),
            redirect_stdout(io.StringIO()),
        ):
            self.make.coverage(**kwargs)
        # the first call erases stale data; the measured run is the one that names the
        # suite (serial `coverage run` or the pytest-cov sharded command)
        return next(command for command in calls if command[-1].endswith("test"))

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
            mock.patch.object(_proc, "run_in_own_group", return_value=completed(0)),
            mock.patch.object(self.make.subprocess, "run", return_value=completed(0, out="{}")),
            mock.patch.object(_coverage, "coverage_ratchet", return_value=([], "coverage.json")),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.make.coverage(update_baseline=True), 0)
        self.assertIn("coverage baseline written", buffer.getvalue())

    def test_the_measured_suite_logs_into_a_session_directory(self):
        seen = {}

        def run(argv, **kwargs):
            seen.update(kwargs)
            return completed(0)

        with mock.patch.object(_proc, "run_in_own_group", side_effect=run):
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
        with mock.patch.object(_proc.subprocess, "Popen", return_value=proc) as popen:
            result = self.make._step_process(["demo"], 5)
        self.assertEqual((result.returncode, result.stdout), (0, "out"))
        # the group is started here, so a timeout can take the grandchildren
        self.assertTrue(popen.call_args.kwargs["start_new_session"])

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
