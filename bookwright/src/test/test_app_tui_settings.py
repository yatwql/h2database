#!/usr/bin/env python3
"""The settings prompt: values and provider order change, or are refused without raising."""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:app", "tier:fast")

_fixture.ensure_tools_path()


class EditSettingTest(unittest.TestCase):
    """The settings prompt refuses anything it cannot apply, without raising."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.tui = _fixture.load_module(self.root, "tui")

    def answer(self, *replies: str):
        queue = list(replies)
        return lambda _prompt="": queue.pop(0) if queue else ""

    def settings_row(self):
        return [{"key": "k", "value": "v", "description": "说明"}]

    def test_a_non_numeric_choice_changes_nothing(self):
        with (
            mock.patch.object(self.tui.settings, "list_settings", return_value=self.settings_row()),
            redirect_stdout(io.StringIO()),
        ):
            text = self.tui.configure(reader=self.answer("abc"))
        self.assertEqual(text, "未修改")

    def test_an_out_of_range_choice_changes_nothing(self):
        with (
            mock.patch.object(self.tui.settings, "list_settings", return_value=self.settings_row()),
            redirect_stdout(io.StringIO()),
        ):
            text = self.tui.configure(reader=self.answer("99"))
        self.assertEqual(text, "未修改")

    def test_an_empty_value_changes_nothing(self):
        with mock.patch.object(
            self.tui.settings, "list_settings", return_value=self.settings_row()
        ):
            text = self.tui.edit_setting("k", reader=self.answer(""))
        self.assertEqual(text, "未修改")

    def test_a_rejected_value_is_reported_as_a_failure(self):
        with (
            mock.patch.object(
                self.tui.settings, "list_settings", return_value=[{"key": "k", "value": "v"}]
            ),
            mock.patch.object(
                self.tui.settings, "set_value", side_effect=ValueError("not allowed")
            ),
        ):
            text = self.tui.edit_setting("k", reader=self.answer("new"))
        self.assertIn("修改失败", text)

    def test_a_rejected_provider_move_is_reported_as_a_failure(self):
        with mock.patch.object(self.tui.settings, "move_provider", side_effect=KeyError("a")):
            text = self.tui.edit_provider("a", reader=self.answer("u"))
        self.assertIn("修改失败", text)

        with (
            mock.patch.object(
                self.tui.settings, "list_settings", return_value=[{"key": "k", "value": "v"}]
            ),
            mock.patch.object(self.tui.settings, "set_value", return_value="nv"),
        ):
            text = self.tui.edit_setting("k", reader=self.answer("new"))
        self.assertIn("已更新 k = nv", text)


class SettingEditAndConfirmTest(unittest.TestCase):
    """The two prompts that take a keypress: editing a setting and confirming."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.tui = _fixture.load_module(self.root, "tui")

    def reader(self, *answers: str):
        remaining = list(answers)
        return lambda _prompt="": remaining.pop(0) if remaining else ""

    def rows(self) -> list[dict]:
        return [{"key": "book.title", "value": "旧名", "description": "书名"}]

    def test_an_empty_answer_leaves_the_setting_alone(self):
        with (
            mock.patch.object(self.tui.settings, "list_settings", self.rows),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.tui.configure(self.reader("1", "")), "未修改")

    def test_a_changed_value_is_stored_and_reported(self):
        with (
            mock.patch.object(self.tui.settings, "list_settings", self.rows),
            mock.patch.object(self.tui.settings, "set_value", return_value="新名"),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(
                self.tui.configure(self.reader("1", "新名")), "已更新 book.title = 新名"
            )

    def test_a_rejected_value_is_reported_instead_of_crashing(self):
        with (
            mock.patch.object(self.tui.settings, "list_settings", self.rows),
            mock.patch.object(self.tui.settings, "set_value", side_effect=ValueError("bad")),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.tui.configure(self.reader("1", "x")), "修改失败：bad")

    def test_confirm_accepts_y_and_yes_and_chinese_yes(self):
        for answer in ("y", "YES", "是"):
            with self.subTest(answer=answer):
                self.assertTrue(self.tui.confirm("继续？", self.reader(answer)))

    def test_confirm_defaults_to_no(self):
        self.assertFalse(self.tui.confirm("继续？", self.reader("")))
        self.assertFalse(self.tui.confirm("继续？", self.reader("n")))

    def test_the_main_screens_write_rows_open_on_yes(self):
        """`3`–`6` 的确认缺省是 Y：按了那个键就已经表过态，回车即开工；n 仍然是否。"""
        for action in ("build", "deliver", "deliver-all", "print"):
            with self.subTest(action=action):
                self.assertTrue(self.tui.menu.default_yes(action))
        for action in ("analyze", "analyze-llm", "status"):
            with self.subTest(action=action):
                self.assertFalse(self.tui.menu.default_yes(action))
        self.assertTrue(self.tui.confirm("继续？", self.reader(""), default_yes=True))
        self.assertFalse(self.tui.confirm("继续？", self.reader("n"), default_yes=True))


if __name__ == "__main__":
    unittest.main()
