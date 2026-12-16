#!/usr/bin/env python3
"""Traces gate: both scopes, pattern classes, exemptions and CLI."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT


class TracesUnitTest(unittest.TestCase):
    def setUp(self):
        self.traces = _fixture.load_module(BOOK_ROOT, "traces")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def doc(self, text: str) -> str:
        path = os.path.join(self.tmp.name, "doc.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def scan_docs(self, text: str) -> list[dict]:
        path = self.doc(text)
        with mock.patch.object(self.traces, "doc_files", return_value=[path]):
            return self.traces.scan_docs()

    def scan_owned(self, text: str) -> list[dict]:
        """Scan as `review-findings.md`, the file that owns an evidence column."""
        path = os.path.join(self.tmp.name, "review-findings.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        with mock.patch.object(self.traces, "doc_files", return_value=[path]):
            return self.traces.scan_docs()

    # -- documentation scope ---------------------------------------------
    def test_review_round_is_reported(self):
        findings = self.scan_docs("本文经过第 3 轮评审。\n")
        self.assertEqual(findings[0]["kind"], "review-round")

    def test_batch_and_relative_time_are_reported(self):
        kinds = {f["kind"] for f in self.scan_docs("第 2 批改动；本轮新增。\n")}
        self.assertIn("batch", kinds)
        self.assertIn("relative-time", kinds)

    def test_changelog_is_exempt(self):
        path = os.path.join(self.tmp.name, "changelog.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("第 3 轮\n")
        with mock.patch.object(self.traces, "doc_files", return_value=[path]):
            self.assertEqual(self.traces.scan_docs(), [])

    def test_clean_document_has_no_findings(self):
        self.assertEqual(self.scan_docs("本文描述当前状态。\n"), [])

    # -- narrative classes: which attempt, which draft, what it became -----
    def test_a_draft_narrative_is_reported(self):
        # the sentence this rule exists for, taken from the ledger cleanup it found
        findings = self.scan_docs("第一版改写把 §A.2.7 的首句拉长到 77 字。\n")
        self.assertEqual(findings[0]["kind"], "trial-narrative")

    def test_tried_and_it_did_not_work_is_reported(self):
        findings = self.scan_docs("试过整体抬高字号，没用。\n")
        self.assertEqual(findings[0]["kind"], "trial-narrative")

    def test_what_it_became_afterwards_is_reported(self):
        findings = self.scan_docs("后来改成按章计数。\n")
        self.assertEqual(findings[0]["kind"], "trial-narrative")

    def test_a_trial_run_is_not_a_trial_narrative(self):
        # 试运行 is an operation the reader may be told to do, not an attempt of ours
        self.assertEqual(self.scan_docs("每次构建前试运行一遍导入检查。\n"), [])

    def test_a_rollback_to_the_earlier_wording_is_reported(self):
        kinds = {f["kind"] for f in self.scan_docs("这条判据已回退。\n回退到原来的口径。\n")}
        self.assertEqual(kinds, {"rollback-narrative"})

    def test_a_fallback_is_not_a_rollback(self):
        # the boundary: 「回退到」 also names today's behaviour branch, which the reader
        # needs; eight live sentences in this tree read that way
        self.assertEqual(self.scan_docs("字段缺失时回退到现行字面量。\n"), [])

    def test_a_before_and_after_pair_of_readings_is_reported(self):
        findings = self.scan_docs("**改前 → 改后**：综合 79.9 → **80.4**。\n")
        self.assertEqual(findings[0]["kind"], "reading-pair")

    def test_one_reading_is_not_a_pair(self):
        self.assertEqual(self.scan_docs("long_lines 336 → 41\n"), [])

    def test_a_target_measured_against_the_baseline_is_not_a_pair(self):
        # also the boundary: a plan states today's goal by naming the baseline it left
        self.assertEqual(self.scan_docs("ch9 长句比不高于改前的 29.0%（改后 24.9%）。\n"), [])

    def test_a_ledger_cell_opening_with_a_connector_is_reported(self):
        row = "| rf-1 | 标题 | 顺带补了 `diagrams.save_baseline()` 的包封 |\n"
        findings = self.scan_owned(row)
        self.assertEqual([f["kind"] for f in findings], ["evidence-connector"])

    def test_the_same_connector_in_another_document_is_not_reported(self):
        # only the ledger has an evidence column; nowhere else does a cell continue a step
        row = "| 项 | 说明 | 顺带补了 `diagrams.save_baseline()` 的包封 |\n"
        self.assertEqual(self.scan_docs(row), [])

    def test_a_ledger_paragraph_opening_with_a_connector_is_not_reported(self):
        self.assertEqual(self.scan_owned("另外，工具链还支持离线检查。\n"), [])

    def test_evidence_cell_ignores_prose_lines(self):
        self.assertIsNone(self.traces.evidence_cell("随后按章计数。"))
        self.assertEqual(
            self.traces.evidence_cell("| rf-1 | x | 随后按章计数 |"), "随后按章计数"
        )

    # -- code scope -------------------------------------------------------
    def scan_code(self, text: str) -> list[dict]:
        path = os.path.join(self.tmp.name, "mod.py")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        with mock.patch.object(self.traces, "code_files", return_value=[path]):
            return self.traces.scan_code()

    def test_code_comment_with_a_round_is_reported(self):
        findings = self.scan_code("# 第 2 轮补的\nx = 1\n")
        self.assertEqual(findings[0]["kind"], "review-round")

    def test_migration_note_is_reported(self):
        findings = self.scan_code("# 迁移自旧模块\nx = 1\n")
        self.assertEqual(findings[0]["kind"], "migration-note")

    def test_docstring_lines_are_scanned(self):
        trigger = "迁移" + "自"  # built at runtime: the literal must not appear in code
        findings = self.scan_code('"""' + trigger + ' old_module"""\n')
        self.assertEqual(findings[0]["kind"], "migration-note")
        self.assertIn("old_module", findings[0]["text"])

    def test_plain_code_is_clean(self):
        self.assertEqual(self.scan_code("x = 1\ny = 2\n"), [])

    def test_a_comment_may_not_say_which_attempt_worked(self):
        findings = self.scan_code("# 试过低一点，不行\nx = 1\n")
        self.assertEqual(findings[0]["kind"], "trial-narrative")

    def test_a_comment_may_not_say_what_it_was_rolled_back_from(self):
        findings = self.scan_code("# 已回退到原先的超时值\nx = 1\n")
        self.assertEqual(findings[0]["kind"], "rollback-narrative")

    def test_a_comment_may_not_carry_a_before_and_after_pair(self):
        findings = self.scan_code("# 改动前 336 行，改动后 41 行\nx = 1\n")
        self.assertEqual(findings[0]["kind"], "reading-pair")

    def test_a_comment_about_a_failure_path_is_clean(self):
        # the boundary in a comment's register: a failure is behaviour, not history
        self.assertEqual(self.scan_code("# 读不到时回退到默认值\nx = 1\n"), [])

    def test_a_note_in_a_json_config_is_scanned_like_a_comment(self):
        path = os.path.join(self.tmp.name, "config.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('{\n  "_note": "第 3 轮评审后改的",\n  "key": 1\n}\n')
        with mock.patch.object(self.traces, "code_files", return_value=[path]):
            findings = self.traces.scan_code()
        self.assertEqual([f["kind"] for f in findings], ["review-round"])

    # -- helpers and CLI --------------------------------------------------
    def test_comment_lines_marks_comments_and_docstrings(self):
        # a docstring is the first statement of its block, so the prose a gate must read
        # is the module's own and the ones inside classes and functions
        lines = self.traces.comment_lines('"""d"""\n# c\nx = 1\n')
        self.assertEqual([n for n, _ in lines], [1, 2])

    def test_a_string_in_the_middle_of_a_module_is_not_prose(self):
        lines = self.traces.comment_lines('x = 1\n"""not a docstring"""\n')
        self.assertEqual(lines, [])

    def test_json_output_reports_the_scope(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.traces.main(["--kind", "docs", "--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(payload["kind"], "docs")

    def test_human_output_names_the_scope(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.traces.main(["--kind", "code"])
        self.assertIn("代码", buffer.getvalue())

    def test_a_finding_is_named_with_its_file_and_line(self):
        finding = {"file": "docs/x.md", "line": 7, "kind": "review-round", "text": "第 2 轮"}
        buffer = io.StringIO()
        with (
            mock.patch.object(self.traces, "scan_docs", return_value=[finding]),
            redirect_stdout(buffer),
        ):
            code = self.traces.main(["--kind", "docs"])
        self.assertEqual(code, 1)
        self.assertIn("docs/x.md:7  [review-round]", buffer.getvalue())

    def test_the_traces_script_reports_through_the_error_wrapper(self):
        code, out = _fixture.run_inproc(BOOK_ROOT, "traces.py", "--kind", "docs")
        self.assertEqual(code, 0, out[-300:])


if __name__ == "__main__":
    unittest.main()
