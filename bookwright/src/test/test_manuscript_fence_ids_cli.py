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
TWO_BLOCKS = "# 第1章 测试章节\n\n```text\n甲\n```\n\n```text\n乙\n```\n"
ONE_BLOCK = "# 第1章 测试章节\n\n" + BLOCK


class Book:
    """A fixture book with the fence-id module loaded, and its one chapter's path."""

    def __init__(self, case: unittest.TestCase) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        case.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "fence_ids")
        self.path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def put(self, text: str) -> None:
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def take(self) -> str:
        with open(self.path, encoding="utf-8") as handle:
            return handle.read()


class CheckAndWriteTest(unittest.TestCase):
    """A fence without an id is the one thing `check` reports."""

    def setUp(self):
        self.book = Book(self)

    def test_an_unstamped_fence_is_reported(self):
        self.book.put(ONE_BLOCK)
        code, report = self.book.mod.check("ch1-test.md")
        self.assertEqual(code, 1)
        self.assertEqual(report["files"], 1)
        self.assertTrue(report["problems"])

    def test_write_stamps_it_and_the_check_then_passes(self):
        self.book.put(ONE_BLOCK)
        code, report = self.book.mod.write("ch1-test.md")
        self.assertEqual(code, 0)
        self.assertEqual(report["written"], 1)
        self.assertIn("围栏", self.book.take())
        self.assertEqual(self.book.mod.check("ch1-test.md")[0], 0)

    def test_a_chapter_without_fences_writes_nothing(self):
        self.book.put("# 第1章 测试章节\n\n正文一句。\n")
        code, report = self.book.mod.write("ch1-test.md")
        self.assertEqual((code, report["written"]), (0, 0))


class MoveTest(unittest.TestCase):
    """Moving needs a chapter and a known id."""

    def setUp(self):
        self.book = Book(self)

    def test_moving_without_a_chapter_is_refused(self):
        code, _report = self.book.mod.move(None, "a", "b", True)
        self.assertEqual(code, 2)

    def test_an_unknown_id_is_refused(self):
        self.book.put(ONE_BLOCK)
        code, report = self.book.mod.move("ch1-test.md", "nope", "nope2", True)
        self.assertEqual(code, 1)
        self.assertFalse(report["moved"])

    def test_a_fence_moves_and_the_ids_stay_unique(self):
        self.book.put(TWO_BLOCKS)
        with redirect_stdout(io.StringIO()):
            self.book.mod.main(["--write", "--chapter", "ch1-test.md"])
        text = self.book.take()
        first = text.split("<!-- 围栏 ")[1].split(" -->")[0]
        second = text.split("<!-- 围栏 ")[2].split(" -->")[0]
        code, report = self.book.mod.move("ch1-test.md", second, first, True)
        self.assertEqual(code, 0)
        self.assertTrue(report["moved"])
        self.assertEqual(self.book.mod.check("ch1-test.md")[0], 0)

    def test_moving_a_fence_before_its_current_neighbour_changes_nothing(self):
        adjacent = "# 第1章 测试章节\n\n```text\n甲\n```\n```text\n乙\n```\n"
        self.book.put(adjacent)
        with redirect_stdout(io.StringIO()):
            self.book.mod.main(["--write", "--chapter", "ch1-test.md"])
        text = self.book.take()
        first = text.split("<!-- 围栏 ")[1].split(" -->")[0]
        second = text.split("<!-- 围栏 ")[2].split(" -->")[0]
        code, report = self.book.mod.move("ch1-test.md", first, second, True)
        self.assertEqual(code, 0)
        self.assertFalse(report["moved"])
        self.assertEqual(report["problem"], "位置没变")
        self.assertEqual(self.book.take(), text)


class ArgumentRefusalTest(unittest.TestCase):
    """Every malformed combination exits 2, before any file is touched."""

    def setUp(self):
        self.book = Book(self)

    def test_two_actions_at_once(self):
        self.assertEqual(self.book.mod.main(["--check", "--write"]), 2)

    def test_after_and_before_together(self):
        self.assertEqual(self.book.mod.main(["--move", "a", "--after", "b", "--before", "c"]), 2)

    def test_move_without_a_target(self):
        self.assertEqual(self.book.mod.main(["--move", "a"]), 2)

    def test_a_target_without_a_move(self):
        self.assertEqual(self.book.mod.main(["--after", "b"]), 2)


class MainTest(unittest.TestCase):
    """The two exits a caller sees: report first, then a clean run."""

    def setUp(self):
        self.book = Book(self)

    def test_check_exits_non_zero_and_says_so(self):
        self.book.put(ONE_BLOCK)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.book.mod.main(["--check", "--chapter", "ch1-test.md"]), 1)
        self.assertIn("围栏", buffer.getvalue())

    def test_write_then_check_exits_zero(self):
        self.book.put(ONE_BLOCK)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.book.mod.main(["--write", "--chapter", "ch1-test.md"]), 0)
            self.assertEqual(self.book.mod.main(["--check", "--chapter", "ch1-test.md"]), 0)

    def test_check_json_carries_the_problems(self):
        self.book.put(ONE_BLOCK)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.book.mod.main(["--check", "--chapter", "ch1-test.md", "--json"])
        self.assertEqual(code, 1)
        self.assertIn("problems", buffer.getvalue())


class WholeBookTest(unittest.TestCase):
    """No `--chapter` means every manuscript: both the check and the write walk them."""

    def setUp(self):
        self.book = Book(self)

    def test_the_default_action_checks_the_whole_book(self):
        self.book.put(ONE_BLOCK)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.book.mod.main([]), 1)

    def test_write_walks_every_manuscript_file(self):
        self.book.put(ONE_BLOCK)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.book.mod.main(["--write"]), 0)
        self.assertIn("围栏", self.book.take())


if __name__ == "__main__":
    unittest.main()
