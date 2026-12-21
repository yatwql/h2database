#!/usr/bin/env python3
"""覆盖率报告：读数从数据文件来，不重跑用例；五个维度都在。"""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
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
        with mock.patch.dict(self.mod._config.THRESHOLDS, {"coverage_fail_under": 90}):
            text = self.text()
        self.assertIn("90 / 100", text)
        self.assertIn("30 / 40", text)
        self.assertIn("PASS", text)
        with mock.patch.dict(self.mod._config.THRESHOLDS, {"coverage_fail_under": 91}):
            self.assertIn("FAIL", self.text())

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

class DataSourcesTest(unittest.TestCase):
    """读数从哪来：coverage 数据文件、逐文件下限、套件标签。"""

    def setUp(self):
        self.mod = __import__("audit.coverage_report", fromlist=["x"])

    def test_a_failed_measurement_is_reported_as_no_data(self):
        done = mock.Mock(returncode=1, stdout="", stderr="no data")
        with mock.patch.object(self.mod.subprocess, "run", return_value=done):
            self.assertEqual(self.mod._coverage_json(), {})

    def test_a_measurement_file_that_cannot_be_read_is_no_data(self):
        done = mock.Mock(returncode=0)
        with (
            mock.patch.object(self.mod.subprocess, "run", return_value=done),
            mock.patch.object(self.mod.os.path, "isfile", return_value=True),
            mock.patch.object(self.mod._fsutil, "read_text", side_effect=OSError("gone")),
        ):
            self.assertEqual(self.mod._coverage_json(), {})

    def test_an_unreadable_baseline_is_no_floor(self):
        with mock.patch.object(self.mod._fsutil, "read_text", side_effect=OSError("gone")):
            self.assertEqual(self.mod._baseline(), {})

    def test_the_baseline_keeps_only_numbers(self):
        payload = json.dumps({"files": {"a.py": 90.0, "b.py": "n/a"}})
        with mock.patch.object(self.mod._fsutil, "read_text", return_value=payload):
            self.assertEqual(self.mod._baseline(), {"a.py": 90.0})

    def test_suites_are_counted_from_their_tags(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, tags in (
                ("test_a.py", "'layer:lib', 'tier:fast'"),
                ("test_b.py", "'layer:core', 'tier:slow'"),
            ):
                with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                    handle.write(f"TAGS = ({tags})\n")
            paths = [os.path.join(folder, name) for name in sorted(os.listdir(folder))]
            with mock.patch.object(self.mod.glob, "glob", return_value=paths):
                counts = self.mod._suite_counts()
        self.assertEqual(counts["layer"]["lib"], 1)
        self.assertEqual(counts["tier"]["slow"], 1)
        self.assertEqual(counts["layer"]["core"], 1)


class EdgeCaseTest(unittest.TestCase):
    """几条只在异常输入上才走到的分支。"""

    def setUp(self):
        self.mod = __import__("audit.coverage_report", fromlist=["x"])
        self.suites = {"layer": mock.Mock(**{"items.return_value": []}), "tier": mock.Mock(**{"items.return_value": []})}

    def test_a_path_outside_src_python_counts_as_other(self):
        self.assertEqual(self.mod._layer_of("scripts/run-long.sh"), "other")
        self.assertEqual(self.mod._layer_of("src/python/audit/x.py"), "audit")

    def test_a_mistyped_threshold_falls_back_to_the_packaged_default(self):
        with mock.patch.object(self.mod._config, "THRESHOLDS", {"coverage_fail_under": "many"}):
            text = self.mod.render(DATA, {}, self.suites)
        self.assertIn("`88%`", text)

    def test_a_file_with_no_statements_is_left_out_of_the_layers(self):
        data = {"totals": DATA["totals"], "files": {"src/python/audit/empty.py": {"summary": {"num_statements": 0, "covered_lines": 0, "percent_covered": 100.0}, "missing_lines": []}}}
        text = self.mod.render(data, {}, self.suites)
        self.assertNotIn("empty.py", text)


class WriteTest(unittest.TestCase):
    def setUp(self):
        self.mod = __import__("audit.coverage_report", fromlist=["x"])

    def test_the_document_is_written_where_the_index_points(self):
        written = {}
        with (
            mock.patch.object(self.mod, "_coverage_json", return_value=DATA),
            mock.patch.object(self.mod, "_baseline", return_value={}),
            mock.patch.object(self.mod, "_suite_counts", return_value={"layer": mock.Mock(**{"items.return_value": []}), "tier": mock.Mock(**{"items.return_value": []})}),
            mock.patch.object(self.mod._fsutil, "write_text", side_effect=lambda path, text: written.update({"path": path, "text": text})),
            mock.patch.object(self.mod._fsutil, "ensure_dir"),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.mod.main([]), 0)
        self.assertTrue(written["path"].endswith("test-coverage.md"))
        self.assertIn("语句覆盖", written["text"])

    def test_no_measured_data_still_writes_the_honest_line(self):
        written = {}
        with (
            mock.patch.object(self.mod, "_coverage_json", return_value={}),
            mock.patch.object(self.mod, "_baseline", return_value={}),
            mock.patch.object(self.mod, "_suite_counts", return_value={"layer": mock.Mock(**{"items.return_value": []}), "tier": mock.Mock(**{"items.return_value": []})}),
            mock.patch.object(self.mod._fsutil, "write_text", side_effect=lambda path, text: written.update({"text": text})),
            mock.patch.object(self.mod._fsutil, "ensure_dir"),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("没有可读的覆盖率数据", written["text"])


if __name__ == "__main__":
    unittest.main()