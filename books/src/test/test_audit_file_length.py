#!/usr/bin/env python3
"""The file-length budget gate and the ledger writer it points at: budgets, growth rows,
and the measurement `core/ledger.py` writes back."""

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

BOOK_ROOT = os.path.dirname(os.path.dirname(_fixture.TOOLS_DIR))


class FileLengthUnitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "file_length")
        self.measure = _fixture.load_module(BOOK_ROOT, "_file_length")
        self.ledger_mod = _fixture.load_module(BOOK_ROOT, "ledger")

    def test_budgets_cover_every_kind(self):
        table = self.mod.budgets()
        self.assertTrue(table)
        for kind, values in table.items():
            self.assertIn("limit", values, kind)
            self.assertGreater(values["limit"], 0)

    def test_targets_are_relative_and_labelled(self):
        targets = self.mod.targets()
        self.assertTrue(targets)
        for path, kind in targets[:5]:
            self.assertTrue(os.path.isabs(path))
            self.assertIsInstance(kind, str)

    def test_a_non_numeric_growth_limit_falls_back_to_the_default(self):
        with mock.patch.object(
            self.measure._config, "STYLE_POLICY", {"thresholds": {"ledger_growth": "many"}}
        ):
            self.assertEqual(self.measure.growth_limit(), self.measure.GROWTH_DEFAULT)

    def test_main_reports_the_length_budgets(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main([])
        self.assertIsInstance(code, int)
        self.assertRegex(buffer.getvalue(), r"(budget|长度|行数|行|limit|提醒线)")

    def test_json_output_lists_findings(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(["--json"])
        payload = json.loads(buffer.getvalue())
        self.assertIn(code, (0, 1))
        self.assertIn("ledger", payload)

    # -- growth ledger ----------------------------------------------------
    def ledger_book(self, body: str, files: dict[str, str]) -> str:
        root = os.path.join(self.tmp.name, "book")
        for name, text in files.items():
            path = os.path.join(root, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        ledger = os.path.join(root, "docs", "managements")
        os.makedirs(ledger, exist_ok=True)
        with open(os.path.join(ledger, "review-findings.md"), "w", encoding="utf-8") as fh:
            fh.write(body)
        return root

    def test_a_registered_length_that_drifted_slightly_is_not_reported(self):
        root = self.ledger_book(
            "| `src/python/a.py` 9 行 | 占比 1%，拆法 |\n", {"src/python/a.py": "x = 1\n"}
        )
        self.assertEqual(self.mod.check_ledger(root), [])

    def test_growth_past_the_threshold_since_the_ledger_is_reported(self):
        body = "x\n" * 30
        root = self.ledger_book(
            "| `src/python/a.py` 10 行 | 占比 1%，拆法 |\n", {"src/python/a.py": body}
        )
        self.write_state(root, {"src/python/a.py": 10})
        findings = self.mod.check_ledger(root)
        self.assertEqual([f["kind"] for f in findings], ["LEDGER"])
        self.assertIn("增长 20 行", findings[0]["detail"])

    def test_growth_inside_the_threshold_is_tolerated(self):
        body = "x\n" * 14
        root = self.ledger_book(
            "| `src/python/a.py` 10 行 | 占比 1%，拆法 |\n", {"src/python/a.py": body}
        )
        self.write_state(root, {"src/python/a.py": 10})
        self.assertEqual(self.mod.check_ledger(root), [])

    def test_update_ledger_writes_the_measurement_and_the_baseline(self):
        body = "x\n" * 30
        root = self.ledger_book(
            "| `src/python/a.py` 10 行 | 占比 1%，拆法 |\n", {"src/python/a.py": body}
        )
        self.write_state(root, {"src/python/a.py": 10})
        self.assertEqual(self.ledger_mod.update_ledger(root), 1)
        ledger = os.path.join(root, "docs", "managements", "review-findings.md")
        with open(ledger, encoding="utf-8") as handle:
            self.assertIn("`src/python/a.py` 30 行", handle.read())
        self.assertEqual(self.mod.check_ledger(root), [])
        self.assertEqual(
            self.measure.read_state(self.measure.state_path(root)), {"src/python/a.py": 30}
        )

    def test_the_growth_threshold_comes_from_the_config(self):
        with mock.patch.dict(
            self.measure._config.STYLE_POLICY, {"thresholds": {"ledger_growth": 3}}
        ):
            self.assertEqual(self.measure.growth_limit(), 3)
        with mock.patch.dict(self.measure._config.STYLE_POLICY, {"thresholds": {}}):
            self.assertEqual(self.measure.growth_limit(), self.measure.GROWTH_DEFAULT)

    def write_state(self, root: str, files: dict[str, int]) -> None:
        path = self.measure.state_path(root)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"files": files}, handle)

    def test_a_registered_file_that_is_gone_is_reported(self):
        root = self.ledger_book("| `src/python/gone.py` 3 行 | 占比 1%，拆法 |\n", {})
        details = [f["detail"] for f in self.mod.check_ledger(root)]
        self.assertTrue(any("does not exist" in d for d in details))

    def test_a_matching_row_passes(self):
        root = self.ledger_book(
            "| `src/python/b.py` 2 行 | 占比 1%，拆法 |\n", {"src/python/b.py": "x = 1\ny = 2\n"}
        )
        self.assertEqual(self.mod.check_ledger(root), [])

    # -- declared budgets ------------------------------------------------
    def test_every_budget_kind_is_declared_in_the_config(self):
        self.assertEqual(self.mod.check_declared_budgets(), [])

    def test_a_kind_missing_from_the_config_is_reported(self):
        with mock.patch.dict(self.mod._config.STYLE_POLICY, {"limits": {"sources": {}}}):
            details = [f["detail"] for f in self.mod.check_declared_budgets()]
        self.assertTrue(any("manuscript" in d for d in details))
        self.assertFalse(any("sources" in d for d in details))


class FileLengthEdgeTest(unittest.TestCase):
    """The budget gate's error paths: unreadable state, stale rows, warnings."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "file_length")
        self.measure = _fixture.load_module(BOOK_ROOT, "_file_length")
        self.ledger_mod = _fixture.load_module(BOOK_ROOT, "ledger")
        self.root = os.path.join(self.tmp.name, "book")
        os.makedirs(self.root, exist_ok=True)

    def ledger(self, body: str) -> str:
        directory = os.path.join(self.root, "docs", "managements")
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, "review-findings.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def seed(self, name: str, body: str) -> None:
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)

    def test_growth_limit_falls_back_when_the_config_is_not_a_number(self):
        with mock.patch.dict(
            self.mod._config.STYLE_POLICY, {"thresholds": {"ledger_growth": "many"}}
        ):
            self.assertEqual(self.measure.growth_limit(), self.measure.GROWTH_DEFAULT)

    def test_measured_of_a_book_without_a_ledger_is_empty(self):
        self.assertEqual(self.measure.measured(self.root), {})

    def test_measured_skips_rows_it_cannot_parse(self):
        self.seed("src/python/a.py", "x = 1\n")
        self.ledger("这不是台账行\n| `src/python/a.py` 9 行 | 占比 1%，拆法 |\n")
        self.assertEqual(self.measure.measured(self.root), {"src/python/a.py": 1})

    def test_update_ledger_without_a_ledger_updates_nothing(self):
        self.assertEqual(self.ledger_mod.update_ledger(self.root), 0)

    def test_a_dry_run_reports_the_rows_and_writes_nothing(self):
        body = "| `src/python/chapters.py` 3 行 | 占比 97%，拆法 |\n"
        path = self.ledger(body)
        self.ledger_mod.update_ledger(self.root, dry_run=True)
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), body)

    def test_update_ledger_leaves_a_row_for_a_missing_file_alone(self):
        body = "| `src/python/gone.py` 3 行 | 占比 1%，拆法 |\n"
        path = self.ledger(body)
        self.assertEqual(self.ledger_mod.update_ledger(self.root), 0)
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), body)

    def test_scan_separates_over_budget_from_warning(self):
        path = os.path.join(self.root, "src", "python", "a.py")
        self.seed("src/python/a.py", "x\n" * 10)
        limits = {"sources": {"limit": 4, "warn": 2}}
        with mock.patch.object(self.mod, "targets", return_value=[(path, "sources")]):
            over, warn = self.mod.scan(limits)
        self.assertEqual(len(over), 1)
        self.assertEqual(over[0]["lines"], 10)
        self.assertEqual(warn, [])
        limits = {"sources": {"limit": 40, "warn": 2}}
        with mock.patch.object(self.mod, "targets", return_value=[(path, "sources")]):
            over, warn = self.mod.scan(limits)
        self.assertEqual(over, [])
        self.assertEqual(len(warn), 1)

    def test_the_writer_reports_how_many_rows_it_touched(self):
        # writing the ledger is `core/ledger.py`; the gate only reports that it is stale
        buffer = io.StringIO()
        with (
            mock.patch.object(self.ledger_mod, "update_ledger", return_value=3),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.ledger_mod.main([]), 0)
        self.assertIn("3", buffer.getvalue())

    def test_main_prints_over_budget_files_and_ledger_rows(self):
        over = [{"file": "src/python/a.py", "kind": "sources", "lines": 900, "limit": 800}]
        ledger = [{"file": "src/python/b.py", "line": 12, "detail": "雨过天晴"}]
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "scan", return_value=(over, [])),
            mock.patch.object(self.mod, "check_ledger", return_value=ledger),
            mock.patch.object(self.mod, "check_declared_budgets", return_value=[]),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main([]), 1)
        text = buffer.getvalue()
        self.assertIn("超出长度上限 1 个文件", text)
        self.assertIn("src/python/a.py", text)
        self.assertIn("src/python/b.py:12", text)

    def test_main_reports_a_within_budget_tree(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "scan", return_value=([], [])),
            mock.patch.object(self.mod, "check_ledger", return_value=[]),
            mock.patch.object(self.mod, "check_declared_budgets", return_value=[]),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("文件长度预算通过", buffer.getvalue())

    def test_the_gate_runs_as_a_script(self):
        # a fixture book declares no budgets, so the report must name them rather
        # than depend on how long the real tree happens to be today
        book = _fixture.build_book(os.path.join(self.tmp.name, "book"))
        code, out = _fixture.run_inproc(book, "file_length.py", "--json")
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertEqual(sorted(payload), ["ledger", "over", "undeclared", "warn"])
        self.assertTrue(any("budget" in item["kind"].lower() for item in payload["undeclared"]))


if __name__ == "__main__":
    unittest.main()

if __name__ == "__main__":
    unittest.main()
