#!/usr/bin/env python3
"""围栏之外的样例块：列 0 上的键值/表格样例要被点名，围栏内的、正文断行的不判。

The cases record a clean fixture chapter, then move one block across the fence: the same
lines inside a `` ```text `` fence pass, at column 0 they fail, a list or a table row is
exempt, and prose wrapped mid-sentence never becomes a block. A second run over an
unchanged manuscript leaves the baseline byte-identical.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

CHAPTER = "# 第1章 示例\n\n本节的判断来自 `Widget.run()`，见 `Widget.java:12-20`。\n"

SAMPLE = (
    "H:2,blockSize:4096,format:3,created:1712345678,\n"
    "formatRead:3,chunk:5,block:12,version:42,clean:1,\n"
    "fletcher:0xABCD1234\n"
)
FENCED = CHAPTER + "\n```text\n<!-- 围栏 ch1:header-0a1b2c3d -->\n" + SAMPLE + "```\n"
UNFENCED = CHAPTER + "\n" + SAMPLE
WRAPPED_PROSE = (
    CHAPTER
    + "\n旧的 `VersionedValue` 被追加到 `undoLogs[txId]`，随后真正的\n"
    + "`VersionedValue` 写入数据 map。\n"
)
LISTED = (
    CHAPTER
    + "\n- `H:2` 是 header 版本\n"
    + "- `blockSize:4096` 是块大小\n"
    + "- `format:3` 是格式版本\n"
)
TABULATED = (
    CHAPTER + "\n| 键 | 值 |\n" + "| --- | --- |\n" + "| `H` | 2 |\n" + "| `blockSize` | 4096 |\n"
)


class UnfencedSamplesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "unfenced_samples")
        self.chapter = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        self.write(CHAPTER)

    def write(self, text: str) -> None:
        with open(self.chapter, "w", encoding="utf-8") as handle:
            handle.write(text)

    def run_gate(self, *args: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def baseline_path(self) -> str:
        return self.mod._baseline.path_for(self.mod.BASELINE)

    def recorded(self) -> dict[str, int]:
        self.assertEqual(self.run_gate("--update-baseline")[0], 0)
        return self.mod.recorded() or {}

    def test_a_sample_block_at_column_zero_fails(self):
        self.recorded()
        self.write(UNFENCED)
        code, out = self.run_gate()
        self.assertEqual(code, 1, out)
        self.assertIn("ch1-test.md:5", out)
        self.assertIn("连续 3 行", out)

    def test_the_same_block_inside_a_fence_passes(self):
        self.recorded()
        self.write(FENCED)
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)
        self.assertIn("0 处", out)

    def test_a_list_of_the_same_keys_passes(self):
        self.recorded()
        self.write(LISTED)
        self.assertEqual(self.run_gate()[0], 0)

    def test_a_table_of_the_same_keys_passes(self):
        self.recorded()
        self.write(TABULATED)
        self.assertEqual(self.run_gate()[0], 0)

    def test_prose_wrapped_mid_sentence_is_not_a_block(self):
        self.recorded()
        self.write(WRAPPED_PROSE)
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)

    def test_one_shaped_line_alone_is_not_a_block(self):
        self.recorded()
        self.write(CHAPTER + "\n截至 12 月，`blockSize:4096` 是默认值。\n")
        self.assertEqual(self.run_gate()[0], 0)

    def test_a_recorded_manuscript_is_a_no_op_on_the_second_run(self):
        self.write(UNFENCED)
        self.assertEqual(self.run_gate("--update-baseline")[0], 0)
        with open(self.baseline_path(), encoding="utf-8") as handle:
            first = handle.read()
        self.assertEqual(self.run_gate()[0], 0)
        self.assertEqual(self.run_gate()[0], 0)
        with open(self.baseline_path(), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), first)
        self.assertEqual(json.loads(first)["files"]["ch1-test.md"], 1)

    def test_accepting_a_rise_over_the_recorded_stock_is_refused(self):
        self.recorded()
        self.write(UNFENCED)
        self.assertEqual(self.run_gate()[0], 1)
        code, out = self.run_gate("--update-baseline")
        self.assertEqual(code, 1, out)
        self.assertIn("拒绝重记", out)

    def test_json_output_reports_each_block(self):
        self.recorded()
        self.write(UNFENCED)
        code, out = self.run_gate("--json")
        payload = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["findings"], [{"file": "ch1-test.md", "line": 5, "length": 3}])


class ReadingOnlyTest(UnfencedSamplesTest):
    """Without a record the gate only reads: a first run must not fail a book."""

    def test_no_baseline_reports_the_reading_and_passes(self):
        path = self.baseline_path()
        if os.path.exists(path):
            os.remove(path)
        self.write(UNFENCED)
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)
        self.assertIn("尚无基线", out)
        self.assertIn("连续 3 行", out)

    def test_a_fallen_stock_is_named_for_tightening(self):
        self.write(UNFENCED)
        self.recorded()
        self.write(FENCED)
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)
        self.assertIn("可 --update-baseline 收紧", out)


if __name__ == "__main__":
    unittest.main()
