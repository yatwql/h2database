#!/usr/bin/env python3
"""Parallel coverage measurement: xdist workers collect, the gate combines.

The measured run is one `coverage run --parallel-mode` whose xdist workers each load
`lib._coverage` as a plugin and start a collector of their own. These cases pin the
command, the worker's environment, the plugin's two states, the merge into the data
file the per-file gates read, and the serial run left unchanged.
"""

from __future__ import annotations

import importlib.util
import io
import os
import runpy
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from _make_cases import _coverage, _proc, completed

TAGS = ("layer:lib", "tier:fast")


class DataFileTest(unittest.TestCase):
    """Where the gate reads and writes its data file."""

    def test_the_default_data_file_sits_in_the_toolchain_root(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("COVERAGE_FILE", None)
            expected = os.path.join(_coverage._TOOLCHAIN_ROOT, ".coverage")
            self.assertEqual(_coverage.coverage_data_file(), os.path.normpath(expected))

    def test_an_absolute_coverage_file_is_taken_as_given(self):
        path = os.path.join(tempfile.gettempdir(), "elsewhere", ".coverage")
        with mock.patch.dict(os.environ, {"COVERAGE_FILE": path}):
            self.assertEqual(_coverage.coverage_data_file(), os.path.normpath(path))

    def test_a_relative_coverage_file_is_read_against_the_toolchain_root(self):
        relative = os.path.join("tmp", ".coverage")
        with mock.patch.dict(os.environ, {"COVERAGE_FILE": relative}):
            self.assertEqual(
                _coverage.coverage_data_file(),
                os.path.normpath(os.path.join(_coverage._TOOLCHAIN_ROOT, relative)),
            )


class WorkersTest(unittest.TestCase):
    """The same worker rule `check_runner.tests_command` applies to `tests`."""

    def workers(
        self,
        *,
        pytest: bool = True,
        xdist: bool = True,
        setting: object = 0,
        cpus: int = 16,
        windows: bool = False,
        env: str = "",
    ) -> int:
        specs = {"pytest": object() if pytest else None, "xdist": object() if xdist else None}
        with (
            mock.patch.dict(os.environ, {}, clear=False),
            mock.patch.object(
                _coverage.importlib.util,
                "find_spec",
                side_effect=lambda name: specs.get(name),
            ),
            mock.patch.dict(_coverage._config.THRESHOLDS, {"test_workers": setting}),
            mock.patch.object(_coverage._parallel, "usable_cpus", return_value=cpus),
            mock.patch.object(_coverage._parallel, "windows", return_value=windows),
        ):
            os.environ.pop("BOOK_TEST_WORKERS", None)
            if env:
                os.environ["BOOK_TEST_WORKERS"] = env
            return _coverage.coverage_workers()

    def test_a_large_machine_uses_the_shared_worker_bound(self):
        self.assertEqual(self.workers(), 4)

    def test_windows_keeps_the_serial_run(self):
        self.assertEqual(self.workers(windows=True), 1)

    def test_without_xdist_there_are_no_workers(self):
        self.assertEqual(self.workers(xdist=False), 1)

    def test_without_pytest_there_are_no_workers(self):
        self.assertEqual(self.workers(pytest=False), 1)

    def test_the_environment_override_wins_for_one_run(self):
        self.assertEqual(self.workers(setting=4, env="2"), 2)

    def test_an_override_of_one_keeps_the_serial_run(self):
        self.assertEqual(self.workers(env="1"), 1)

    def test_the_configured_knob_can_ask_for_one_worker_or_cap_the_count(self):
        self.assertEqual(self.workers(setting=1), 1)
        self.assertEqual(self.workers(setting=9), _coverage._parallel.TEST_MAX_WORKERS)


class EnvTest(unittest.TestCase):
    """The worker environment that makes pytest load the collector plugin."""

    def test_the_marker_and_import_path_are_added_to_an_empty_environment(self):
        env: dict[str, str] = {}
        returned = _coverage.parallel_data_env(env)
        self.assertIs(returned, env)
        self.assertEqual(env["PYTEST_PLUGINS"], _coverage.COVERAGE_PLUGIN)
        self.assertEqual(env["PYTHONPATH"], _coverage.TOOLS_DIR)
        self.assertEqual(env[_coverage.COVER_AUTOSTART_ENV], "1")

    def test_existing_plugin_and_path_entries_are_kept_without_duplicates(self):
        env = {
            "PYTEST_PLUGINS": "other.plugin",
            "PYTHONPATH": os.pathsep.join(["/one", "/two"]),
        }
        _coverage.parallel_data_env(env)
        self.assertEqual(env["PYTEST_PLUGINS"], f"other.plugin,{_coverage.COVERAGE_PLUGIN}")
        expected = os.pathsep.join([_coverage.TOOLS_DIR, "/one", "/two"])
        self.assertEqual(env["PYTHONPATH"], expected)
        again = _coverage.parallel_data_env(env)
        self.assertEqual(again["PYTEST_PLUGINS"], f"other.plugin,{_coverage.COVERAGE_PLUGIN}")
        self.assertEqual(again["PYTHONPATH"], expected)


class CombineTest(unittest.TestCase):
    """Merging the parallel data files a run's workers wrote."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = os.path.join(self.tmp.name, ".coverage")

    def test_the_worker_files_are_folded_into_the_base_file(self):
        if importlib.util.find_spec("coverage") is None:
            self.skipTest("coverage not installed")
        from coverage.sqldata import CoverageData

        source = os.path.join(self.tmp.name, "module.py")
        with open(source, "w", encoding="utf-8") as handle:
            handle.write("a = 1\nb = 2\nc = 3\n")
        for suffix, lines in (("alpha", {1, 2}), ("beta", {2, 3})):
            data = CoverageData(basename=self.base, suffix=suffix)
            data.add_lines({source: lines})
            data.write()
        _coverage.combine_parallel_data(self.base)
        merged = CoverageData(basename=self.base)
        merged.read()
        self.assertEqual(merged.lines(source), [1, 2, 3])
        self.assertFalse(os.path.exists(f"{self.base}.alpha"))
        self.assertFalse(os.path.exists(f"{self.base}.beta"))


class WorkerPluginTest(unittest.TestCase):
    """The plugin hooks: the controller is untouched, a marked worker collects."""

    def test_the_controller_process_starts_nothing(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PYTEST_XDIST_WORKER", None)
            os.environ[_coverage.COVER_AUTOSTART_ENV] = "1"
            _coverage.pytest_configure(object())
        self.assertIsNone(vars(_coverage)["_WORKER_COVERAGE"])

    def test_an_unmarked_worker_starts_nothing(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ["PYTEST_XDIST_WORKER"] = "gw0"
            os.environ.pop(_coverage.COVER_AUTOSTART_ENV, None)
            _coverage.pytest_configure(object())
        self.assertIsNone(vars(_coverage)["_WORKER_COVERAGE"])

    def test_a_marked_worker_collects_and_saves_with_parallel_data(self):
        if importlib.util.find_spec("coverage") is None:
            self.skipTest("coverage not installed")
        from coverage.sqldata import CoverageData

        with tempfile.TemporaryDirectory() as folder:
            previous = os.getcwd()
            os.chdir(folder)
            try:
                source = os.path.join(folder, "src", "python", "mod.py")
                os.makedirs(os.path.dirname(source))
                with open(source, "w", encoding="utf-8") as handle:
                    handle.write("a = 1\nb = 2\n")
                base = os.path.join(folder, ".coverage")
                with mock.patch.dict(
                    os.environ,
                    {
                        "PYTEST_XDIST_WORKER": "gw0",
                        _coverage.COVER_AUTOSTART_ENV: "1",
                        "COVERAGE_FILE": base,
                    },
                    clear=False,
                ):
                    _coverage.pytest_configure(object())
                    try:
                        self.assertNotIn(_coverage.COVER_AUTOSTART_ENV, os.environ)
                        self.assertIsNotNone(vars(_coverage)["_WORKER_COVERAGE"])
                        runpy.run_path(source)
                    finally:
                        _coverage.pytest_sessionfinish(object(), 0)
                    self.assertIsNone(vars(_coverage)["_WORKER_COVERAGE"])
                    # a second finish has nothing left to stop
                    _coverage.pytest_sessionfinish(object(), 0)
                    self.assertTrue(
                        any(name.startswith(".coverage.") for name in os.listdir(folder))
                    )
                _coverage.combine_parallel_data(base)
                merged = CoverageData(basename=base)
                merged.read()
                self.assertEqual(merged.lines(source), [1, 2])
            finally:
                os.chdir(previous)


class ParallelRunTest(unittest.TestCase):
    """`coverage()` with and without workers: argv, environment and merge."""

    def drive(
        self,
        workers: int,
        *,
        run_result=None,
        combine_side_effect=None,
    ) -> tuple[int, list[tuple[list[str], dict]], list[str], str]:
        calls: list[tuple[list[str], dict]] = []
        combined: list[str] = []

        def run(argv, **kwargs):
            calls.append((argv, kwargs))
            return run_result or completed(0)

        def combine(data_file):
            combined.append(data_file)
            if combine_side_effect is not None:
                combine_side_effect(data_file)

        buffer = io.StringIO()
        with (
            mock.patch.object(_coverage, "coverage_workers", return_value=workers),
            mock.patch.object(_proc, "run_in_own_group", side_effect=run),
            mock.patch.object(_coverage, "combine_parallel_data", side_effect=combine),
            mock.patch.object(_coverage, "thin_files", return_value=[]),
            mock.patch.object(_coverage, "coverage_ratchet", return_value=([], "baseline.json")),
            mock.patch.object(_coverage.subprocess, "run", return_value=completed(0, out="{}")),
            redirect_stdout(buffer),
        ):
            code = _coverage.coverage(judge="src/python/lib/_num.py")
        return code, calls, combined, buffer.getvalue()

    def test_a_measured_run_splits_across_workers_and_combines_their_data(self):
        code, calls, combined, out = self.drive(4)
        self.assertEqual(code, 0)
        argv, kwargs = calls[0]
        self.assertIn("--parallel-mode", argv)
        position = argv.index("-n")
        self.assertEqual(argv[position : position + 4], ["-n", "4", "--dist", "loadfile"])
        self.assertIn("tier_fast", argv)
        env = kwargs["env"]
        self.assertEqual(env[_coverage.COVER_AUTOSTART_ENV], "1")
        self.assertIn(_coverage.COVERAGE_PLUGIN, env["PYTEST_PLUGINS"].split(","))
        self.assertIn(_coverage.TOOLS_DIR, env["PYTHONPATH"].split(os.pathsep))
        self.assertEqual(combined, [env["COVERAGE_FILE"]])
        self.assertIn("measured across 4 workers", out)

    def test_the_combined_data_is_left_where_the_report_reads_it(self):
        with tempfile.TemporaryDirectory() as folder:
            final = os.path.join(folder, ".coverage")

            def write_data(data_file):
                with open(data_file, "w", encoding="utf-8") as handle:
                    handle.write("merged")

            with mock.patch.object(_coverage, "coverage_data_file", return_value=final):
                code, _calls, _combined, _out = self.drive(2, combine_side_effect=write_data)
            self.assertEqual(code, 0)
            with open(final, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "merged")

    def test_one_worker_keeps_the_serial_command_and_does_not_combine(self):
        code, calls, combined, out = self.drive(1)
        self.assertEqual(code, 0)
        argv, kwargs = calls[0]
        self.assertNotIn("--parallel-mode", argv)
        self.assertNotIn("-n", argv)
        self.assertNotIn(_coverage.COVER_AUTOSTART_ENV, kwargs["env"])
        self.assertEqual(combined, [])
        self.assertNotIn("measured across", out)

    def test_a_failed_measured_run_is_reported_without_combining(self):
        code, _calls, combined, out = self.drive(4, run_result=completed(1, out="boom\n"))
        self.assertEqual(code, 1)
        self.assertEqual(combined, [])
        self.assertIn("boom", out)


if __name__ == "__main__":
    unittest.main()
