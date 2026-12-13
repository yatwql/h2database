#!/usr/bin/env python3
"""The make.py sub-commands: the stale build before delivery, compare, forwarded tools."""

from __future__ import annotations

import io
import json
import os
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture
from _make_cases import completed

TAGS = ("layer:infra", "tier:fast")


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

    def test_a_side_flag_measures_only_that_side(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.compare(["--manuscript", "2026-01-01", "--side", "manuscript"])
        text = buffer.getvalue()
        self.assertEqual(code, 0, text[-300:])
        self.assertNotIn("## 5. 产物", text)

    def test_a_side_with_nothing_on_either_end_is_refused(self):
        stderr = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(stderr):
            code = self.mod.compare(["--artifacts", "2026-01-01", "--side", "artifacts"])
        self.assertEqual(code, 2)
        self.assertIn("没有可比的读数", stderr.getvalue())

    def test_a_given_report_path_is_written_and_a_re_run_replaces_it(self):
        target = os.path.join(self.root, "out", "compare-june.md")
        for _ in range(2):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = self.mod.compare(
                    ["--manuscript", "2026-01-01", "--side", "manuscript", "--report", target]
                )
            self.assertEqual(code, 0, buffer.getvalue()[-300:])
        self.assertEqual(
            sorted(os.listdir(os.path.dirname(target))), ["compare-june.json", "compare-june.md"]
        )

    def test_the_default_report_name_carries_the_label_so_a_re_run_replaces_it(self):
        for _ in range(2):
            with redirect_stdout(io.StringIO()):
                self.mod.compare(["--manuscript", "2026-01-01", "--side", "manuscript"])
        self.assertEqual([name for name in self.reports() if name.endswith(".md")], ["compare-2026-01-01.md"])

    def test_between_json_prints_the_structure_the_table_renders(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.compare(["--between", "2026-01-01", "2026-01-01", "--json"])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        batch = json.loads(buffer.getvalue())["batch"]
        self.assertEqual(batch["labels"], {"before": "2026-01-01", "after": "2026-01-01"})
        # this snapshot carries no artifacts, so every reading is named as missing
        self.assertEqual(len(batch["missing"]), 4)
        self.assertEqual(batch["rows"], [])

    def test_json_without_a_pair_of_snapshots_is_a_usage_error(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            self.mod.compare(["--json"])
        self.assertEqual(raised.exception.code, 2)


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
            # the reports directory is the book's own policy value, so the seam is
            # the live Config rather than the module-level proxy
            mock.patch.object(
                self.mod._config.current(), "base_policy", {"reports": {"dir": "blocker/sub"}}
            ),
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

if __name__ == "__main__":
    unittest.main()
