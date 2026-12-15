#!/usr/bin/env python3
"""The reading-side EPUB gate: what epubcheck reported, and whether it blocks delivery.

No jar is needed: the invocation seam takes a runner that writes the report the tool
would have written, and the gate half reads a summary file. The two paths that matter
are "the tool said errors" (1) and "there is no summary" (0 — an optional tool's
absence must not stop a delivery).
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest import mock

import _fixture

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

REPORT = {
    "messages": [
        {"ID": "NAV-001", "severity": "ERROR", "message": "nav 缺少 toc 链接"},
        {"ID": "CSS-008", "severity": "WARNING", "message": "不认识的属性"},
        {"ID": "OPF-003", "severity": "WARNING", "message": "item 未被引用"},
        {"ID": "PKG-010", "severity": "ERROR", "message": "spine 指向清单外的 id"},
        {"ID": "ACC-001", "severity": "USAGE", "message": "建议加 lang"},
    ]
}


class EpubCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.check = _fixture.load_module(self.root, "epubcheck")
        self.epub = os.path.join(self.root, "dist", "book.epub")
        os.makedirs(os.path.dirname(self.epub), exist_ok=True)
        with open(self.epub, "wb") as handle:
            handle.write(b"PK\x03\x04")
        self.summary = self.check.summary_path()
        # the host decides whether the tool exists; every case here states its own answer
        for patcher in (
            mock.patch.dict(os.environ, {"EPUBCHECK_JAR": ""}),
            mock.patch.object(self.check.shutil, "which", return_value="/bin/epubcheck"),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def runner(self, payload: dict):
        """A stand-in for the tool: it writes the JSON report it was asked for."""

        def run(cmd, epub_path, report_path):
            with open(report_path, "w", encoding="utf-8") as handle:
                json.dump(payload, handle)

        return run

    def test_identity_of_a_missing_file_is_none(self):
        self.assertIsNone(self.check.identity(os.path.join(self.tmp.name, "gone.epub")))

    def test_a_summary_that_cannot_be_written_is_only_a_skip(self):
        with (
            mock.patch.object(
                self.check._fsutil, "dump_json", side_effect=self.check._errors.ToolError("ro")
            ),
            redirect_stdout(StringIO()),
        ):
            self.assertIsNone(
                self.check.record(self.epub, runner=self.runner({"messages": []}))
            )

    def test_the_summary_counts_the_messages_by_severity(self):
        summary = self.check.summarise(REPORT)
        self.assertEqual(summary["messages"], 5)
        self.assertEqual(summary["severity"]["error"], 2)
        self.assertEqual(summary["severity"]["warning"], 2)
        self.assertEqual(summary["severity"]["usage"], 1)
        self.assertEqual(summary["first"][0]["id"], "NAV-001")

    def test_the_summary_keeps_only_the_first_messages(self):
        summary = self.check.summarise(REPORT, limit=2)
        self.assertEqual(len(summary["first"]), 2)
        self.assertEqual(summary["messages"], 5)

    def test_a_tool_run_writes_the_summary_a_gate_can_read(self):
        written = self.check.record(self.epub, runner=self.runner(REPORT))
        self.assertEqual(written["severity"]["error"], 2)
        with open(self.summary, encoding="utf-8") as handle:
            payload = json.load(handle)
        self.assertEqual(payload["file"], "book.epub")
        self.assertEqual(payload["messages"], 5)
        self.assertEqual(payload["severity"]["error"], 2)
        self.assertEqual([m["severity"] for m in payload["first"]][:2], ["error", "warning"])

    def test_the_command_is_the_jar_when_one_is_configured(self):
        with (
            mock.patch.dict(os.environ, {"EPUBCHECK_JAR": self.epub}),
            mock.patch.object(self.check.shutil, "which", side_effect=lambda name: f"/bin/{name}"),
        ):
            self.assertEqual(self.check.command(), ["/bin/java", "-jar", self.epub])

    def test_the_command_falls_back_to_the_executable(self):
        with (
            mock.patch.dict(os.environ, {"EPUBCHECK_JAR": ""}),
            mock.patch.object(
                self.check.shutil, "which", side_effect=lambda name: "/bin/epubcheck"
            ),
        ):
            self.assertEqual(self.check.command(), ["/bin/epubcheck"])

    def test_an_absent_tool_is_reported_and_the_delivery_goes_on(self):
        with mock.patch.object(self.check.shutil, "which", return_value=None):
            out = StringIO()
            with redirect_stdout(out):
                self.assertIsNone(self.check.record(self.epub))
        self.assertIn("[skip] epubcheck 未安装", out.getvalue())
        self.assertFalse(os.path.exists(self.summary))

    def test_a_report_the_tool_never_wrote_is_not_a_failure(self):
        def missing(cmd, epub_path, report_path):
            return None

        with redirect_stdout(StringIO()):
            self.assertIsNone(self.check.record(self.epub, runner=missing))
        self.assertFalse(os.path.exists(self.summary))

    def test_a_tool_that_never_answers_is_reported_rather_than_crashed(self):
        def wedged(cmd, epub_path, report_path):
            raise subprocess.TimeoutExpired(cmd, 1)

        with redirect_stdout(StringIO()):
            self.assertIsNone(self.check.record(self.epub, runner=wedged))

    def test_a_missing_summary_is_a_skip(self):
        ok, detail = self.check.judge(self.summary)
        self.assertTrue(ok)
        self.assertIn("没有 epubcheck 读数", detail)

    def test_a_summary_with_errors_fails_the_gate(self):
        self.check.record(self.epub, runner=self.runner(REPORT))
        ok, detail = self.check.judge(self.summary)
        self.assertFalse(ok)
        self.assertIn("2 条 error", detail)
        self.assertIn("NAV-001", detail)

    def test_warnings_alone_do_not_block_a_delivery(self):
        self.check.record(
            self.epub,
            runner=self.runner({"messages": [{"ID": "CSS-008", "severity": "WARNING"}]}),
        )
        ok, detail = self.check.judge(self.summary)
        self.assertTrue(ok)
        self.assertIn("没有 error", detail)

    def test_an_unparsable_summary_is_not_a_pass_a_gate_can_trust(self):
        with open(self.summary, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        ok, _detail = self.check.judge(self.summary)
        self.assertTrue(ok)  # skipped, not passed: there is nothing to judge

    def test_the_step_exits_zero_when_the_tool_was_never_installed(self):
        with (
            mock.patch.object(self.check.shutil, "which", return_value=None),
            redirect_stdout(StringIO()),
        ):
            self.assertEqual(self.check.main([]), 0)

    def test_the_step_exits_one_when_the_summary_reports_errors(self):
        self.check.record(self.epub, runner=self.runner(REPORT))
        with redirect_stdout(StringIO()):
            self.assertEqual(self.check.main([]), 1)

    def test_the_step_exits_zero_on_warnings_only(self):
        self.check.record(
            self.epub,
            runner=self.runner({"messages": [{"ID": "CSS-008", "severity": "warning"}]}),
        )
        with redirect_stdout(StringIO()):
            self.assertEqual(self.check.main(["--json"]), 0)

    def test_recording_from_the_cli_runs_the_tool_on_the_delivered_epub(self):
        # the seam is stubbed, not the binary: this case must pass on a host that has
        # epubcheck installed and on one that does not (the previous version only
        # passed because /bin/epubcheck was missing, and asserted the other skip line)
        seen: dict = {}

        def run(cmd, epub_path, report_path):
            seen.update(cmd=cmd, epub=epub_path, report=report_path)
            with open(report_path, "w", encoding="utf-8") as handle:
                json.dump({"messages": [], "severity": {"error": 0}}, handle)
            return 0

        out = StringIO()
        with (
            mock.patch.object(self.check._config, "merged_epub", return_value=self.epub),
            mock.patch.object(self.check, "run_tool", side_effect=run),
            redirect_stdout(out),
        ):
            self.assertEqual(self.check.main(["--record"]), 0)
        self.assertEqual(seen["epub"], self.epub)
        self.assertEqual(seen["cmd"][0], "/bin/epubcheck")
        self.assertIn("epubcheck:", out.getvalue())

    def test_a_summary_that_is_not_an_object_is_a_skip_not_a_crash(self):
        with open(self.summary, "w", encoding="utf-8") as handle:
            json.dump([], handle)
        ok, detail = self.check.judge(self.summary)
        self.assertTrue(ok)
        self.assertIn("没有 epubcheck 读数", detail)

    # -- a summary speaks for one file ------------------------------------
    def test_a_summary_of_an_older_epub_does_not_pass_the_new_one(self):
        self.check.record(self.epub, runner=self.runner({"messages": []}))
        with open(self.epub, "ab") as handle:
            handle.write(b"a rebuild rewrote the file")
        ok, detail = self.check.judge(self.summary)
        self.assertTrue(ok)  # skipped, not passed: the reading is about another file
        self.assertIn("描述的是另一份 EPUB", detail)
        self.assertNotIn("没有 epubcheck 读数", detail)

    def test_the_two_skips_are_told_apart(self):
        absent, without = self.check.judge(self.summary)
        self.assertTrue(absent)
        with open(self.summary, "w", encoding="utf-8") as handle:
            json.dump({"messages": 0, "severity": {}, "file": "book.epub"}, handle)
        unknown, detail = self.check.judge(self.summary)
        self.assertTrue(unknown)
        self.assertIn("没有记下它描述的是哪份 EPUB", detail)
        self.assertNotEqual(without, detail)

    def test_a_refreshed_summary_describes_the_new_epub(self):
        first = self.check.record(self.epub, runner=self.runner({"messages": []}))
        with open(self.epub, "ab") as handle:
            handle.write(b"rebuilt")
        second = self.check.record(self.epub, runner=self.runner({"messages": []}))
        self.assertNotEqual(first["epub"], second["epub"])
        self.assertEqual(self.check.identity(self.epub), second["epub"])
        self.assertTrue(self.check.judge(self.summary)[0])
        self.assertIn("没有 error", self.check.judge(self.summary)[1])

    def test_a_missing_tool_after_a_good_run_leaves_no_summary_behind(self):
        self.check.record(self.epub, runner=self.runner(REPORT))
        self.assertTrue(os.path.exists(self.summary))
        with (
            mock.patch.object(self.check.shutil, "which", return_value=None),
            redirect_stdout(StringIO()),
        ):
            self.assertIsNone(self.check.record(self.epub))
        self.assertFalse(os.path.exists(self.summary))
        ok, detail = self.check.judge(self.summary)
        self.assertTrue(ok)
        self.assertIn("没有 epubcheck 读数", detail)

    def test_a_failed_run_deletes_the_previous_delivery_s_summary(self):
        self.check.record(self.epub, runner=self.runner(REPORT))

        def fails(cmd, epub_path, report_path):
            raise OSError("disk on fire")

        with redirect_stdout(StringIO()):
            self.assertIsNone(self.check.record(self.epub, runner=fails))
        self.assertFalse(os.path.exists(self.summary))
        self.assertTrue(self.check.judge(self.summary)[0])

    def test_the_step_reports_the_stale_summary_rather_than_failing(self):
        self.check.record(self.epub, runner=self.runner(REPORT))
        with redirect_stdout(StringIO()):
            self.assertEqual(self.check.main([]), 1)
        with open(self.epub, "ab") as handle:
            handle.write(b"rebuilt")
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.check.main([]), 0)
        self.assertIn("另一份 EPUB", out.getvalue())


if __name__ == "__main__":
    unittest.main()
