#!/usr/bin/env python3
"""The quality screen's analysis row opens its full report in the scrollable viewer."""

from __future__ import annotations

import importlib
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:app", "tier:fast")

_fixture.ensure_tools_path()


class ContentReportMenuTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.tui = _fixture.load_module(self.root, "tui")
        self.keys = importlib.import_module("app.keys")
        self.menu = self.tui.menu

    def long_report(self) -> str:
        return "\n".join(f"第 {index} 行 报告内容" for index in range(1, 121))

    def press(self, *keys: str):
        queue = list(keys)

        def fake_read_key() -> str:
            return queue.pop(0) if queue else self.keys.KEY_ESC

        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.keys, "read_key", side_effect=fake_read_key),
            redirect_stdout(buffer),
        ):
            code = self.tui.main([])
        return code, buffer.getvalue()

    def test_the_quality_screen_lists_the_content_report_row(self):
        rows = self.tui.screen_rows("quality")
        self.assertEqual([row[0] for row in rows], ["1", "2", "3", "4", "5", "6", "0"])
        self.assertEqual(rows[2][1], "longform-review")
        self.assertEqual(rows[5][1], "content-report")
        self.assertEqual(rows[5][2], "产物与手稿全维度分析")
        self.assertEqual(rows[-1][1], self.menu.BACK_ACTION)

    def test_handle_runs_the_action_and_shows_the_complete_report(self):
        report = self.long_report()
        with (
            mock.patch.object(self.tui.actions, "run", return_value=(0, report)) as run,
            mock.patch.object(self.tui, "viewer") as viewer,
            mock.patch.object(self.tui, "_terminal_columns", return_value=100),
        ):
            quit_now, screen, status = self.tui.handle(
                "content-report", "产物与手稿全维度分析", "quality"
            )
        self.assertFalse(quit_now)
        self.assertEqual(screen, "quality")
        run.assert_called_once_with("content-report", width=100)
        viewer.assert_called_once_with(report, "产物与手稿全维度分析")
        self.assertIn("已查看", status)

    def test_menu_entry_opens_the_viewer_with_the_full_long_report(self):
        report = self.long_report()
        with (
            mock.patch.object(self.tui.actions, "run", return_value=(0, report)) as run,
            mock.patch.object(self.tui, "viewer") as viewer,
            mock.patch.object(self.tui, "_terminal_columns", return_value=100),
        ):
            code, out = self.press("7", "6", "\x00", "q")
        self.assertEqual(code, 0)
        run.assert_called_once_with("content-report", width=100)
        viewer.assert_called_once_with(report, "产物与手稿全维度分析")
        shown = viewer.call_args.args[0]
        self.assertIn("第 1 行", shown)
        self.assertIn("第 120 行", shown)
        self.assertIn("正在汇总", out)
        self.assertIn("已查看", out)

    def test_a_failed_report_returns_the_error_text_without_opening_the_viewer(self):
        with (
            mock.patch.object(self.tui.actions, "run", return_value=(2, "error: 报告生成失败\n")),
            mock.patch.object(self.tui, "viewer") as viewer,
        ):
            status = self.tui.content_report()
        viewer.assert_not_called()
        self.assertIn("报告生成失败", status)


if __name__ == "__main__":
    unittest.main()
