#!/usr/bin/env python3
"""覆盖率报告：读数从数据文件来，不重跑用例；五个维度都在。"""

from __future__ import annotations

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


TAGS = ("layer:audit", "tier:fast")

DATA = {
    "totals": {
        "num_statements": 100,
        "covered_lines": 90,
        "num_branches": 40,
        "covered_branches": 30,
        "missing_lines": 10,
        "missing_branches": 10,
        "percent_covered": 90.0,
    },
    "files": {
        "src/python/audit/good.py": {
            "summary": {"num_statements": 50, "covered_lines": 50, "percent_covered": 100.0,
                        "missing_lines": 0},
            "missing_lines": [],
        },
        "src/python/render/thin.py": {
            "summary": {"num_statements": 50, "covered_lines": 40, "percent_covered": 80.0,
                        "missing_lines": 10},
            "missing_lines": [3, 4, 5],
        },
    },
}


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.mod = __import__("audit.coverage_report", fromlist=["x"])
        self.suites = {"layer": mock.Mock(), "tier": mock.Mock()}
        self.suites["layer"].items.return_value = [("audit", 80)]
        self.suites["tier"].items.return_value = [("fast", 241)]

    def text(self, floors=None):
        return self.mod.render(DATA, floors or {}, self.suites)

    def test_the_totals_are_the_measured_ones(self):
        text = self.text()
        self.assertIn("90 / 100", text)
        self.assertIn("30 / 40", text)
        self.assertIn("PASS", text)

    def test_the_layers_are_aggregated_by_directory(self):
        text = self.text()
        self.assertIn("| `audit` | 50 | 100.0% |", text)
        self.assertIn("| `render` | 50 | 80.0% |", text)

    def test_a_file_below_its_recorded_floor_is_named_with_the_gap(self):
        text = self.text({"src/python/render/thin.py": 90.0})
        self.assertIn("`src/python/render/thin.py` | 80.0% | 90.0% | -10.0pt", text)

    def test_a_file_at_its_floor_is_not_reported_as_below(self):
        text = self.text({"src/python/audit/good.py": 100.0})
        self.assertIn("全部不低于记录值", text)

    def test_no_measured_data_is_stated_not_guessed(self):
        text = self.mod.render({}, {}, self.suites)
        self.assertIn("没有可读的覆盖率数据", text)


class MainTest(unittest.TestCase):
    def setUp(self):
        self.mod = __import__("audit.coverage_report", fromlist=["x"])

    def test_the_json_view_carries_the_same_totals(self):
        out = io.StringIO()
        with (
            mock.patch.object(self.mod, "_coverage_json", return_value=DATA),
            mock.patch.object(self.mod, "_baseline", return_value={}),
            mock.patch.object(self.mod, "_suite_counts", return_value={"layer": {}, "tier": {}}),
            redirect_stdout(out),
        ):
            self.assertEqual(self.mod.main(["--json"]), 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["totals"]["covered_lines"], 90)
        self.assertEqual(payload["files"], 2)

    def test_a_dry_run_writes_nothing(self):
        with (
            mock.patch.object(self.mod, "_coverage_json", return_value=DATA),
            mock.patch.object(self.mod, "_baseline", return_value={}),
            mock.patch.object(self.mod, "_suite_counts", return_value={"layer": {}, "tier": {}}),
            mock.patch.object(self.mod._fsutil, "write_text") as write,
            redirect_stdout(io.StringIO()),
        ):
            self.mod.main(["--dry-run"])
        write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
