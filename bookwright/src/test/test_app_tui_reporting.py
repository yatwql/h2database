#!/usr/bin/env python3
"""Progress and timing: the stage lines a run streams, and the wait the menu promises."""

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


def menu_estimate(action: str) -> tuple[int, int]:
    """The estimate as the menu module computes it (no book needed for defaults)."""
    module = importlib.import_module("core.menu")
    return module.estimate(action) or (0, 0)


class ProgressLinesTest(unittest.TestCase):
    """Progress lines drop repeats and keep the stamp; a joined line is unwrapped."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.tui = _fixture.load_module(self.root, "tui")

    def outcome(self):
        return self.tui.menu.Outcome(
            action="build", label="构建", code=0, output_lines=1, tail="", elapsed=1.0
        )

    def run_with(self, lines: list[str]):
        def fake(action, label, force=False, on_progress=None):
            progress = on_progress or (lambda _line: None)
            for line in lines:
                progress(line)
            return self.outcome()

        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.menu, "run_report", side_effect=fake),
            redirect_stdout(buffer),
        ):
            self.tui._run_with_progress("build", "构建", False)
        return buffer.getvalue()

    def test_a_callback_receives_each_canonical_line(self):
        seen = []
        lines = self.tui.progress.ProgressLines("build", on_line=seen.append)
        lines.feed("  .. to_pdf")
        self.assertEqual(len(seen), 1)
        self.assertIn("标准版 PDF", seen[0])

    def test_a_repeated_stage_is_printed_once(self):
        out = self.run_with(["  .. to_pdf", "  .. to_pdf"])
        self.assertEqual(out.count("标准版 PDF（第 1/2 步：生成标准版 PDF）：开始"), 1)

    def test_a_blank_line_is_ignored(self):
        out = self.run_with(["   ", "  .. to_pdf"])
        self.assertEqual(out.strip().count("标准版 PDF（第 1/2 步：生成标准版 PDF）：开始"), 1)

    def test_a_log_line_loses_its_timestamp(self):
        out = self.run_with(["2026-01-01 00:00:00 INFO x Rendered 20 chapter part(s)"])
        self.assertNotIn("2026-01-01", out)
        self.assertIn("Rendered 20 chapter part(s)", out)

    def test_a_failure_closes_the_artifact_line(self):
        out = self.run_with(["  .. to_pdf", "  FAIL to_pdf (rc=1)"])
        self.assertIn("第 1/2 步：生成标准版 PDF）：开始", out)
        self.assertIn("失败（rc=1）", out)

    def test_developer_detail_stays_out_of_the_terminal(self):
        out = self.run_with(["h2-source-code-analysis.md   2.34 MB   2026-11-26"])
        self.assertNotIn("2.34 MB", out)

    def test_the_run_ends_with_one_verdict_line(self):
        out = self.run_with(["  .. to_pdf"])
        self.assertIn("✅ 共构建 2 份产物", out)

    def test_a_finished_run_lists_what_it_produced(self):
        sizes = [("标准版 PDF", "920 页 / 7.49 MB"), ("EPUB", "0.63 MB")]
        with mock.patch.object(self.tui.actions, "artifact_sizes", return_value=sizes):
            out = self.run_with(["  .. to_pdf"])
        # the padding is by character count, so assert the content, not the column
        self.assertIn("标准版 PDF", out)
        self.assertIn("920 页 / 7.49 MB", out)
        self.assertIn("0.63 MB", out)

    def test_a_failed_run_says_which_artifact_failed(self):
        def fake(action, label, force=False, on_progress=None):
            return self.tui.menu.Outcome(
                action=action, label=label, code=1, output_lines=1, tail="", elapsed=2.0
            )

        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.menu, "run_report", side_effect=fake),
            redirect_stdout(buffer),
        ):
            self.tui._run_with_progress("build", "构建", False)
        self.assertIn("❌ 失败：Markdown 与 HTML（退出码 1）", buffer.getvalue())


class StepFailureLineTest(unittest.TestCase):
    """A failed step names the artifact and the reason, not the script."""

    def test_a_failed_step_is_reported_with_its_reason(self):
        tui = _fixture.load_module(_fixture.build_book(tempfile.mkdtemp()), "tui")
        done = tui._Completion()
        self.assertEqual(
            done.feed("  FAIL to_epub (timeout)"),
            "构建产物 3/5 · EPUB（第 1/3 步：生成 EPUB）：失败（timeout）",
        )

    def test_the_stage_line_names_the_artifact_that_failed(self):
        tui = _fixture.load_module(_fixture.build_book(tempfile.mkdtemp()), "tui")
        self.assertEqual(
            tui._stage_text("  FAIL verify_pdf (exit 1)"),
            "构建产物 4/5 · 标准版 PDF（第 2/2 步：校验标准版 PDF）：失败（exit 1）",
        )


class MenuEstimateTest(unittest.TestCase):
    """The wait a menu promises is measured, and tightens as runs accumulate."""

    def setUp(self):
        self.menu = importlib.import_module("core.menu")

    def test_the_range_comes_from_recorded_runs(self):
        runs = [{"mode": "deliver", "seconds": s} for s in (95, 100, 104, 108, 112)]
        with mock.patch.object(self.menu._perfhistory, "history", return_value=runs):
            low, high = self.menu.estimate("deliver")
        self.assertLessEqual(low, 100)
        self.assertGreaterEqual(high, 108)
        # the static table said 60-150; measured runs say something narrower
        self.assertLess(
            high - low, self.menu.ESTIMATES["deliver"][1] - self.menu.ESTIMATES["deliver"][0]
        )

    def test_without_history_the_table_is_the_fallback(self):
        with mock.patch.object(self.menu._perfhistory, "history", return_value=[]):
            self.assertEqual(self.menu.estimate("deliver"), self.menu.ESTIMATES["deliver"])

    def test_the_full_delivery_adds_the_two_measured_halves(self):
        """Both halves are ranges now: a single recorded sample no longer collapses it.

        `deliver` and `print` each add their low and their high, so 100+45 is the low
        bound and the widened upper bounds add up behind it.
        """
        runs = [{"mode": "deliver", "seconds": 100}, {"mode": "print", "seconds": 45}]
        with mock.patch.object(self.menu._perfhistory, "history", return_value=runs):
            low, high = self.menu.estimate("deliver-all")
        self.assertEqual(low, 145)
        self.assertGreater(high, low)


class SharedFormattingTest(unittest.TestCase):
    """CLI, Web and TUI consume the same canonical progress lines."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.tui = _fixture.load_module(self.root, "tui")

    def test_finished_make_output_uses_the_shared_artifact_lines(self):
        raw = (
            "=== make build: 4 step(s) ===\n"
            "  .. cover_stats\n"
            "  ok   cover_stats (0.13s)\n"
            "  .. rebuild_merged\n"
            "  ok   rebuild_merged (0.07s)\n"
            "  .. to_html\n"
            "  ok   to_html (0.50s)\n"
            "  .. archive\n"
            "  ok   archive (0.06s)\n"
            "OK\n"
        )
        out = self.tui.progress.format_output("build", raw)
        self.assertNotIn("=== make", out)
        self.assertNotIn("archive", out)
        self.assertEqual(out.count("Markdown：完成"), 1)
        self.assertIn("构建产物 1/2 · Markdown（第 2/2 步：合并 Markdown 正文）：开始", out)
        self.assertIn("构建产物 2/2 · HTML：完成（共 1 步，0.50s）", out)

    def test_plain_text_without_make_markers_is_preserved(self):
        self.assertEqual(self.tui.progress.format_output("build", "done"), "done")


if __name__ == "__main__":
    unittest.main()
