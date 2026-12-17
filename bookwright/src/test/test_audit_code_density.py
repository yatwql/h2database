#!/usr/bin/env python3
"""代码密度棘轮：每章的符号与坐标密度不许倒退，代码块占比不许上涨。

`audit/evidence.py` 用一把尺子量全书；这一层判的是「这一章有没有变薄」——
某章把真实类名删掉换成散文，全书平均仍可能在阈值内，而每章自己的记录值会当场报出。

The cases build a fixture chapter, record it, then edit it: a chapter that gains a
symbol or a coordinate passes; one that loses them fails; a chapter that pads its
density with pasted code fails the share ceiling.
"""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

PROSE = (
    "# 第1章 测试\n\n"
    "本节的判断来自 `Widget.run()` 与 `Gadget.open()` 两处调用，见 `Widget.java:12-20`。\n\n"
    "```java\nvoid run() {}\n```\n"
)
THINNER = (
    "# 第1章 测试\n\n"
    "本节的判断来自一次运行：它先打开，再关闭，过程中没有失败。\n\n"
    "```java\nvoid run() {}\n```\n"
)
PADDED = (
    "# 第1章 测试\n\n"
    "`Widget.run()` 见 `Widget.java:12-20`。\n\n"
    + "```java\n"
    + "\n".join(f"int field{index};" for index in range(40))
    + "\n```\n"
)


class CodeDensityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "code_density")
        self.path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def write(self, text: str) -> None:
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def run_gate(self) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main([])
        return code, buffer.getvalue()

    def test_the_first_run_records_and_then_passes(self):
        self.write(PROSE)
        self.mod.main(["--update-baseline"])
        self.assertEqual(self.run_gate()[0], 0)

    def test_a_chapter_that_loses_its_symbols_fails(self):
        self.write(PROSE)
        self.mod.main(["--update-baseline"])
        self.write(THINNER)
        self.assertEqual(self.run_gate()[0], 1)

    def test_a_chapter_that_pastes_code_to_raise_density_fails_the_ceiling(self):
        self.write(PROSE)
        self.mod.main(["--update-baseline"])
        self.write(PADDED)
        code, out = self.run_gate()
        self.assertEqual(code, 1)
        # the fixture declares no ceiling, so the ratchet is what catches the padding:
        # either way the failure names the share, not the symbol count
        self.assertTrue("code_share_pct" in out or "代码块占比" in out, out)

    def test_a_chapter_that_improves_does_not_fail(self):
        self.write(PROSE)
        self.mod.main(["--update-baseline"])
        self.write(PROSE + "\n`Widget.stop()` 见 `Widget.java:30-33`。\n")
        self.assertEqual(self.run_gate()[0], 0)

    def test_an_unrecorded_chapter_is_named_instead_of_passing_silently(self):
        self.write(PROSE)
        self.mod.main(["--update-baseline"])
        # a chapter the baseline has no row for: `judged()` has no floor to compare,
        # so the report is the only place that can say it was not judged
        path = os.path.join(self.root, "data", "baselines", "code-density.json")
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
        del payload["files"]["ch2-test.md"]
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)
        self.assertIn("未记录：ch2-test.md", out)

    def test_the_baseline_records_the_numbers_per_file(self):
        self.write(PROSE)
        self.mod.main(["--update-baseline"])
        path = os.path.join(self.root, "data", "baselines", "code-density.json")
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
        self.assertEqual(payload["kind"], "counts")
        row = payload["files"]["ch1-test.md"]
        self.assertIn("symbols_per_1000_chars", row)
        self.assertIn("code_share_pct", row)


class CodeDensityDriftTest(unittest.TestCase):
    """A record the reading has left far behind is named for review, not passed silently."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.build_book(tempfile.mkdtemp()), "code_density")

    def test_a_stale_record_is_printed_with_both_numbers(self):
        rows = {"ch1-test.md": {"symbols_per_1000_chars": 1.0, "coords_per_1000_chars": 1.0}}
        base = {"ch1-test.md": {"symbols_per_1000_chars": 5.0, "coords_per_1000_chars": 1.0}}
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.note_drift(rows, base)
        self.assertIn("复核：", buffer.getvalue())
        self.assertIn("ch1-test.md.symbols_per_1000_chars", buffer.getvalue())

    def test_a_record_in_step_with_the_reading_says_nothing(self):
        rows = {"ch1-test.md": {"symbols_per_1000_chars": 5.0, "coords_per_1000_chars": 1.0}}
        base = {"ch1-test.md": {"symbols_per_1000_chars": 5.0, "coords_per_1000_chars": 1.0}}
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.note_drift(rows, base)
        self.assertEqual(buffer.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
