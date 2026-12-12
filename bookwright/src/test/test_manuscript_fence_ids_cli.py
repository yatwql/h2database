#!/usr/bin/env python3
"""The fence-id command: check, write, move — and the refusals between them."""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

BLOCK = "```text\n甲\n```\n"


def open_book(case: unittest.TestCase) -> None:
    """Point `case` at a fresh fixture book with the fence-id module loaded."""
    case.tmp = tempfile.TemporaryDirectory()
    case.addCleanup(case.tmp.cleanup)
    case.root = _fixture.build_book(case.tmp.name)
    case.mod = _fixture.load_module(case.root, "fence_ids")
    case.path = os.path.join(case.root, "data", "manuscript", "ch1-test.md")


def put(case: unittest.TestCase, text: str) -> None:
    with open(case.path, "w", encoding="utf-8") as handle:
        handle.write(text)


def take(case: unittest.TestCase) -> str:
    with open(case.path, encoding="utf-8") as handle:
        return handle.read()


class CheckAndWriteTest(unittest.TestCase):
    def setUp(self):
        open_book(self)

    def test_an_unstamped_fence_is_reported(self):
        put(self, "# 第1章 测试章节\n\n" + BLOCK)
        code, report = self.mod.check("ch1-test.md")
        self.assertEqual(code, 1)
        self.assertEqual(report["files"], 1)
        self.assertTrue(report["problems"])

    def test_write_stamps_it_and_the_check_then_passes(self):
        put(self, "# 第1章 测试章节\n\n" + BLOCK)
        code, report = self.mod.write("ch1-test.md")
        self.assertEqual(code, 0)
        self.assertEqual(report["written"], 1)
        self.assertIn("围栏", take(self))
        self.assertEqual(self.mod.check("ch1-test.md")[0], 0)

    def test_a_chapter_without_fences_writes_nothing(self):
        put(self, "# 第1章 测试章节\n\n正文一句。\n")
        code, report = self.mod.write("ch1-test.md")
        self.assertEqual((code, report["written"]), (0, 0))


class MoveTest(unittest.TestCase):
    def setUp(self):
        open_book(self)

    def test_moving_without_a_chapter_is_refused(self):
        code, _report = self.mod.move(None, "a", "b", True)
        self.assertEqual(code, 2)

    def test_an_unknown_id_is_refused(self):
        put(self, "# 第1章 测试章节\n\n" + BLOCK)
        code, report = self.mod.move("ch1-test.md", "nope", "nope2", True)
        self.assertEqual(code, 1)
        self.assertFalse(report["moved"])


class MainTest(unittest.TestCase):
    def setUp(self):
        open_book(self)

    def test_check_exits_non_zero_and_says_so(self):
        put(self, "# 第1章 测试章节\n\n" + BLOCK)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--check", "--chapter", "ch1-test.md"]), 1)
        self.assertIn("围栏", buffer.getvalue())

    def test_write_then_check_exits_zero(self):
        put(self, "# 第1章 测试章节\n\n" + BLOCK)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.main(["--write", "--chapter", "ch1-test.md"]), 0)
            self.assertEqual(self.mod.main(["--check", "--chapter", "ch1-test.md"]), 0)


TWO_BLOCKS = "# 第1章 测试章节\n\n```text\n甲\n```\n\n```text\n乙\n```\n"


class ArgumentRefusalTest(unittest.TestCase):
    def setUp(self):
        open_book(self)

    """Every malformed combination exits 2, before any file is touched."""

    def test_two_actions_at_once(self):
        self.assertEqual(self.mod.main(["--check", "--write"]), 2)

    def test_after_and_before_together(self):
        self.assertEqual(self.mod.main(["--move", "a", "--after", "b", "--before", "c"]), 2)

    def test_move_without_a_target(self):
        self.assertEqual(self.mod.main(["--move", "a"]), 2)

    def test_a_target_without_a_move(self):
        self.assertEqual(self.mod.main(["--after", "b"]), 2)


class MoveOutcomeTest(unittest.TestCase):
    def setUp(self):
        open_book(self)

    def test_a_fence_moves_and_the_ids_stay_unique(self):
        put(self, TWO_BLOCKS)
        with redirect_stdout(io.StringIO()):
            self.mod.main(["--write", "--chapter", "ch1-test.md"])
        text = take(self)
        first = text.split("<!-- 围栏 ")[1].split(" -->")[0]
        second = text.split("<!-- 围栏 ")[2].split(" -->")[0]
        code, report = self.mod.move("ch1-test.md", second, first, True)
        self.assertEqual(code, 0)
        self.assertTrue(report["moved"])
        self.assertEqual(self.mod.check("ch1-test.md")[0], 0)


class JsonTest(unittest.TestCase):
    def setUp(self):
        open_book(self)

    def test_check_json_carries_the_problems(self):
        put(self, "# 第1章 测试章节\n\n" + BLOCK)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(["--check", "--chapter", "ch1-test.md", "--json"])
        self.assertEqual(code, 1)
        self.assertIn("problems", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
