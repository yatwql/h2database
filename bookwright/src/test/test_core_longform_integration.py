#!/usr/bin/env python3
"""LLM ingest modes end with a bounded read-only longform review pass."""

from __future__ import annotations

import contextlib
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()


class LongformIntegrationTest(unittest.TestCase):
    """LLM ingest modes end with a bounded read-only longform review pass."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.actions = _fixture.load_module(self.root, "actions")
        self.report_path = os.path.join(self.root, "data", "state", "longform-report.json")

    def write_llm(self, **values) -> None:
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        lines = [
            line
            for line in lines
            if not line.strip().startswith(("longform_review", "longform_rounds"))
        ]
        block = [f"{key} = {value}" for key, value in values.items()]
        at = lines.index("[llm]") + 1
        lines[at:at] = block
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        self.actions._config.current().refresh()

    def report(self, *, errors: int = 0) -> dict:
        return {
            "chapters": ["ch1-test.md", "ch2-test.md"],
            "counts": {"findings": 2, "calls": 8, "errors": errors},
            "tasks": [{"status": "repaired"}, {"status": "accepted"}],
        }

    def fake_run(self, calls: list, *, chapters="chapters written: 2\n", volume='{"count": 0}'):
        def run(script, *args):
            calls.append((script, args))
            if script == "ingest/chapters.py":
                return 0, chapters
            if script == self.actions.VOLUME_SCRIPT:
                return 0, volume
            return 0, ""

        return run

    @contextlib.contextmanager
    def idle_llm(self):
        with (
            mock.patch.object(self.actions._llm, "take_totals", return_value={}),
            mock.patch.object(self.actions._llm, "usage_cursor", return_value=("usage", 0)),
            mock.patch.object(self.actions._llm, "usage_since", return_value=[]),
            mock.patch.object(self.actions._llm, "since", return_value={"calls": 1}),
            mock.patch.object(self.actions._llm, "summary_line", return_value=""),
            mock.patch.object(self.actions._llm, "budget_line", return_value=""),
        ):
            yield

    def test_after_ingest_refreshes_config_after_chapter_plan_rewrites_book_toml(self):
        config = self.actions._config.current()
        self.assertEqual(
            len([p for p in config.chapter_files(include_cover=False) if os.path.isfile(p)]), 2
        )
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        text = text.replace('    "ch2-test.md",\n]', '    "ch2-test.md",\n    "ch3-new.md",\n]')
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        new_chapter = os.path.join(self.root, "data", "manuscript", "ch3-new.md")
        with open(new_chapter, "w", encoding="utf-8") as fh:
            fh.write("# 第3章 新章节\n\n新增内容。\n")
        out: list[str] = []
        report = self.report()
        with mock.patch.object(
            self.actions.ingest_report.longform_rounds,
            "bounded_review",
            return_value=(report, self.report_path),
        ) as review:
            self.actions.ingest_report.after_ingest(out, True, True)
        review.assert_called_once()
        self.assertEqual(len(review.call_args.args[0]), 3)
        self.assertTrue(review.call_args.args[0][-1].endswith("ch3-new.md"))

    def test_config_defaults_and_book_overrides(self):
        cfg = self.actions._config.current()
        self.assertTrue(cfg.llm_longform_review())
        self.assertEqual(cfg.llm_longform_rounds(), 1)
        self.write_llm(longform_review="false", longform_rounds="2")
        cfg = self.actions._config.current()
        self.assertFalse(cfg.llm_longform_review())
        self.assertEqual(cfg.llm_longform_rounds(), 2)

    def test_analyze_llm_runs_bounded_review_and_appends_summary(self):
        calls = []
        expected = [
            path
            for path in self.actions._config.chapter_files(include_cover=False)
            if os.path.isfile(path)
        ]
        report = self.report()
        with (
            mock.patch.object(self.actions, "_fresh_placeholder_book", return_value=False),
            mock.patch.object(self.actions, "_run", side_effect=self.fake_run(calls)),
            mock.patch.object(
                self.actions.ingest_report.longform_rounds,
                "bounded_review",
                return_value=(report, self.report_path),
            ) as review,
            self.idle_llm(),
        ):
            code, text = self.actions.analyze(use_llm=True)
        self.assertEqual(code, 0)
        review.assert_called_once_with(expected, 1)
        self.assertIn("LLM 长文审稿：2 章，2 发现，修复 1", text)
        self.assertIn("报告：data/state/longform-report.json", text)

    def test_analyze_placeholder_and_confirm_paths_run_the_review(self):
        for kwargs, placeholder in (
            ({"use_llm": True, "force": True}, False),
            ({"use_llm": True}, True),
        ):
            with self.subTest(kwargs=kwargs, placeholder=placeholder):
                calls = []
                with (
                    mock.patch.object(
                        self.actions, "_fresh_placeholder_book", return_value=placeholder
                    ),
                    mock.patch.object(self.actions, "_run", side_effect=self.fake_run(calls)),
                    mock.patch.object(
                        self.actions.ingest_report.longform_rounds,
                        "bounded_review",
                        return_value=(self.report(), self.report_path),
                    ) as review,
                    self.idle_llm(),
                ):
                    code, text = self.actions.analyze(**kwargs)
                self.assertEqual(code, 0)
                review.assert_called_once()
                self.assertIn("LLM 长文审稿：", text)

    def test_replan_chapters_runs_the_review(self):
        calls = []
        with (
            mock.patch.object(self.actions, "_run", side_effect=self.fake_run(calls)),
            mock.patch.object(
                self.actions.ingest_report.longform_rounds,
                "bounded_review",
                return_value=(self.report(), self.report_path),
            ) as review,
            self.idle_llm(),
        ):
            code, text = self.actions.replan_chapters()
        self.assertEqual(code, 0)
        review.assert_called_once()
        self.assertIn("LLM 长文审稿：2 章，2 发现，修复 1", text)

    def test_deterministic_modes_do_not_run_the_review(self):
        for kwargs in (
            {"use_llm": False, "force": True},
            {"refresh": True},
            {"markers": True},
        ):
            with self.subTest(kwargs=kwargs):
                calls = []
                with (
                    mock.patch.object(self.actions, "_fresh_placeholder_book", return_value=False),
                    mock.patch.object(self.actions, "_run", side_effect=self.fake_run(calls)),
                    mock.patch.object(
                        self.actions.ingest_report.longform_rounds, "bounded_review"
                    ) as review,
                    self.idle_llm(),
                ):
                    code, _text = self.actions.analyze(**kwargs)
                self.assertEqual(code, 0)
                review.assert_not_called()

    def test_toggle_off_skips_with_a_reason(self):
        self.write_llm(longform_review="false")
        calls = []
        with (
            mock.patch.object(self.actions, "_fresh_placeholder_book", return_value=False),
            mock.patch.object(self.actions, "_run", side_effect=self.fake_run(calls)),
            mock.patch.object(
                self.actions.ingest_report.longform_rounds, "bounded_review"
            ) as review,
            self.idle_llm(),
        ):
            code, text = self.actions.analyze(use_llm=True)
        self.assertEqual(code, 0)
        review.assert_not_called()
        self.assertIn("LLM 长文审稿：已关闭", text)

    def test_rounds_follow_the_book_and_are_clamped(self):
        self.write_llm(longform_rounds="2")
        calls = []
        with (
            mock.patch.object(self.actions, "_fresh_placeholder_book", return_value=False),
            mock.patch.object(self.actions, "_run", side_effect=self.fake_run(calls)),
            mock.patch.object(
                self.actions.ingest_report.longform_rounds,
                "bounded_review",
                return_value=(self.report(), self.report_path),
            ) as review,
            self.idle_llm(),
        ):
            self.actions.analyze(use_llm=True)
        self.assertEqual(review.call_args.args[1], 2)
        self.write_llm(longform_rounds="9")
        with (
            mock.patch.object(self.actions, "_fresh_placeholder_book", return_value=False),
            mock.patch.object(self.actions, "_run", side_effect=self.fake_run(calls)),
            mock.patch.object(
                self.actions.ingest_report.longform_rounds,
                "bounded_review",
                return_value=(self.report(), self.report_path),
            ) as review,
            self.idle_llm(),
        ):
            self.actions.analyze(use_llm=True)
        self.assertEqual(
            review.call_args.args[1], self.actions.ingest_report.longform_rounds.MAX_ROUNDS
        )

    def test_a_longform_failure_does_not_flip_a_successful_ingest(self):
        for error in (
            self.actions._llm.LLMError("provider down"),
            RuntimeError("report directory gone"),
        ):
            with self.subTest(error=type(error).__name__):
                calls = []
                with (
                    mock.patch.object(self.actions, "_fresh_placeholder_book", return_value=False),
                    mock.patch.object(self.actions, "_run", side_effect=self.fake_run(calls)),
                    mock.patch.object(
                        self.actions.ingest_report.longform_rounds,
                        "bounded_review",
                        side_effect=error,
                    ),
                    self.idle_llm(),
                ):
                    code, text = self.actions.analyze(use_llm=True)
                self.assertEqual(code, 0)
                self.assertIn("LLM 长文审稿：未完成", text)
                self.assertIn("内容体积", text)

    def test_standalone_longform_review_action_is_advertised_and_runs(self):
        self.assertIn("longform-review", self.actions.ACTIONS)
        self.assertIn("longform-review", self.actions.DISPATCH)
        self.assertIn("longform-review", self.actions.LLM_ACTIONS)
        with (
            mock.patch.object(
                self.actions.ingest_report.longform_rounds,
                "bounded_review",
                return_value=(self.report(), self.report_path),
            ) as review,
            mock.patch.object(self.actions._llm, "session_track", return_value=("usage", 0)),
            mock.patch.object(self.actions._llm, "usage_since", return_value=[]),
        ):
            code, text = self.actions.run("longform-review")
        self.assertEqual(code, 0)
        review.assert_called_once()
        self.assertIn("LLM 长文审稿：2 章，2 发现，修复 1", text)
        self.assertIn("longform-report.json", text)

    def test_standalone_longform_review_returns_failure_without_chapters(self):
        with mock.patch.object(
            self.actions.ingest_report.longform_rounds, "post_generation_files", return_value=[]
        ):
            code, text = self.actions.longform_review()
        self.assertEqual(code, 2)
        self.assertIn("没有可审的章节文件", text)
