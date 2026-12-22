#!/usr/bin/env python3
"""Unit tests for core/source_sync.py and its actions.analyze() integration (plan-140)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest import mock

TESTS = os.path.dirname(os.path.abspath(__file__))
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)
TAGS = ("layer:core", "tier:fast")
PY_ROOT = os.path.normpath(os.path.join(TESTS, "..", "python"))
if PY_ROOT not in sys.path:
    sys.path.insert(0, PY_ROOT)

from core import actions, source_sync  # noqa: E402


class SourceSyncTest(unittest.TestCase):
    def test_sync_skips_when_source_root_missing(self):
        with mock.patch.object(source_sync, "_source_root", return_value=""):
            report = source_sync.sync_manuscript()
        self.assertEqual(report["status"], "skipped")
        self.assertEqual(report["unresolved"], [])
        self.assertIn("已跳过", source_sync.format_summary(report))

    def test_source_root_resolves_configured_tree_without_config_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.object(source_sync._config, "SOURCES", {"src_main": "srcref/demo"}),
                mock.patch.object(source_sync._config, "source_tree", return_value=tmp) as source_tree,
            ):
                self.assertEqual(source_sync._source_root(), tmp)
            source_tree.assert_called_once_with("src_main")

    def test_format_summary_reports_partial_and_unresolved_items(self):
        report = {
            "status": "partial",
            "chapters": 6,
            "excerpts": {"retargeted": 2, "unresolved": 1},
            "figures": {"ok": True, "files": 6},
            "glossary": {"status": "ok"},
            "audits": {
                "figure_facts": {"ok": True, "exit_code": 0},
                "content_depth": {"ok": False, "exit_code": 1},
            },
            "unresolved": [
                {"stage": "excerpt", "file": "ch1.md", "detail": "cannot retarget a.go"},
                {"stage": "content_depth", "file": "(audit)", "detail": "content_depth exited 1"},
            ],
        }
        text = source_sync.format_summary(report)
        self.assertIn("源同步：partial", text)
        self.assertIn("摘录重定位 2 / 未决 1", text)
        self.assertIn("content_depth=fail", text)
        self.assertIn("待人工核对项（2）", text)
        self.assertIn("[excerpt] ch1.md", text)

    def test_sync_excerpts_records_unretargeted_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            chapter = os.path.join(tmp, "ch1.md")
            with open(chapter, "w", encoding="utf-8") as fh:
                fh.write("# ch1\n")
            unresolved: list[dict] = []
            with (
                mock.patch.object(source_sync._config, "manuscript_rel", return_value="ch1.md"),
                mock.patch.object(
                    source_sync, "_run_script", return_value=(1, "cannot retarget a.go: missing")
                ),
            ):
                info = source_sync._sync_excerpts([chapter], unresolved)
        self.assertEqual(info, {"retargeted": 0, "unresolved": 1})
        self.assertEqual(unresolved[0]["stage"], "excerpt")
        self.assertEqual(unresolved[0]["file"], "ch1.md")
        self.assertIn("cannot retarget", unresolved[0]["detail"])

    def test_sync_figures_handles_empty_list(self):
        unresolved: list[dict] = []
        self.assertEqual(
            source_sync._sync_figures([], unresolved),
            {"ok": True, "files": 0, "summary": "no chapters"},
        )
        self.assertEqual(unresolved, [])

    def test_actions_analyze_runs_source_sync_on_refresh_and_llm_only(self):
        calls: list[tuple[str, tuple[str, ...]]] = []

        def fake_run(script: str, *args: str):
            calls.append((script, args))
            if script == actions.VOLUME_SCRIPT:
                return 0, '{"ok": true, "summary": "ok"}'
            return 0, f"ran {script}"

        with (
            mock.patch.object(actions, "_fresh_placeholder_book", return_value=False),
            mock.patch.object(actions, "_run", side_effect=fake_run),
            mock.patch.object(actions, "_volume_line", return_value=(0, "volume ok")),
            mock.patch.object(actions.ingest_report, "after_ingest"),
            mock.patch.object(actions.ingest_report, "chapters_written", return_value=False),
            mock.patch.object(actions, "_llm_report"),
        ):
            actions.analyze(refresh=True)
            self.assertIn("core/source_sync.py", [script for script, _ in calls])

            calls.clear()
            actions.analyze(use_llm=True)
            self.assertIn("core/source_sync.py", [script for script, _ in calls])

            calls.clear()
            actions.analyze(refresh=True, markers=True)
            self.assertNotIn("core/source_sync.py", [script for script, _ in calls])


if __name__ == "__main__":
    unittest.main()
