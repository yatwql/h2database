#!/usr/bin/env python3
"""Interactive menu: arrows navigate, one key runs, every run reports back."""

from __future__ import annotations

import importlib
import io
import os
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:app", "tier:fast")

_fixture.ensure_tools_path()


class Tty(io.StringIO):
    """A stdout substitute that claims to be a terminal."""

    def isatty(self) -> bool:
        return True


class TuiInteractionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.tui = _fixture.load_module(self.root, "tui")
        self.keys = importlib.import_module("app.keys")
        self.menu = importlib.import_module("core.menu")
        self.calls: list[str] = []
        self.kwargs: list[dict] = []

    def press(self, *keys: str, answers: list[str] | None = None):
        """Run the menu with scripted key presses, returning (code, output)."""
        queue = list(keys)

        def fake_read_key() -> str:
            return queue.pop(0) if queue else self.keys.KEY_ESC

        def fake_run(action: str, **kwargs):
            self.calls.append(action)
            self.kwargs.append(kwargs)
            return 0, f"输出-{action}-第一行\n输出-{action}-第二行"

        answers_list = list(answers or [])
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.keys, "read_key", side_effect=fake_read_key),
            mock.patch.object(self.tui.actions, "run", side_effect=fake_run),
            mock.patch.object(
                self.tui,
                "confirm",
                side_effect=lambda *a, **k: bool(answers_list and answers_list.pop(0) == "y"),
            ),
            redirect_stdout(buffer),
        ):
            code = self.tui.main([])
        return code, buffer.getvalue()

    # -- two-level structure ---------------------------------------------
    def test_the_main_screen_carries_the_frequent_actions(self):
        keys = [row[0] for row in self.tui.screen_rows("main")]
        self.assertEqual(keys, ["1", "2", "3", "4", "5", "6", "7", "0"])
        actions = [row[1] for row in self.tui.screen_rows("main")]
        self.assertIn("deliver-all", actions)
        self.assertIn("@open:library", actions)

    def test_the_books_screen_is_reached_through_its_category(self):
        rows = self.tui.screen_rows("library")
        self.assertEqual([row[0] for row in rows], ["1", "2", "3", "4", "5", "0"])
        self.assertIn("@open:archives", [row[1] for row in rows])
        self.assertIn("@open:books", [row[1] for row in rows])
        self.assertIn("@open:snapshots", [row[1] for row in rows])
        self.assertIn("rebuild-book", [row[1] for row in rows])
        self.assertEqual(self.tui.menu.parent_of("books"), "library")

    def test_the_main_screen_runs_actions_without_a_category(self):
        actions = [row[1] for row in self.tui.screen_rows("main")]
        self.assertIn("build", actions)
        self.assertIn("deliver", actions)

    def test_enter_on_the_main_screen_runs_the_default_action(self):
        # the default row is the full delivery (menu item 6)
        code, out = self.press(self.keys.KEY_ENTER, "q", answers=["y"])
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["deliver-all"])
        self.assertIn("主菜单", out)

    def test_a_category_screen_carries_a_back_row(self):
        for screen in ("quality", "config"):
            with self.subTest(screen=screen):
                keys = [row[0] for row in self.tui.screen_rows(screen)]
                self.assertEqual(keys[-1], "0")
                self.assertEqual(self.tui.screen_rows(screen)[-1][1], self.menu.BACK_ACTION)

    def test_zero_returns_to_the_previous_level_without_quitting(self):
        code, out = self.press("4", "0", "q")
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, [])
        self.assertIn("主菜单", out)

    def test_zero_on_the_main_screen_quits(self):
        code, _out = self.press("0")
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, [])

    def test_any_key_collapses_a_finished_result_instead_of_quitting(self):
        code, out = self.press("2", "0", "2", "q")
        self.assertEqual(code, 0)
        # the action ran twice: the first key returned to the menu, it did not exit
        self.assertEqual(self.calls, ["build", "build"])
        self.assertIn("按任意键回到菜单", out)

    def test_a_digit_under_a_finished_result_only_returns_to_the_menu(self):
        code, out = self.press("2", "2", "q")
        self.assertEqual(code, 0)
        # `3` dismissed the result instead of starting a second build under it
        self.assertEqual(self.calls, ["build"])
        self.assertIn("按任意键回到菜单", out)

    def test_escape_under_a_finished_result_does_not_leave_the_screen(self):
        code, out = self.press("7", "2", self.keys.KEY_ESC, "0", "q")
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["content-check"])  # the second `0` left the category
        self.assertIn("质量", out)

    def test_archive_screens_build_their_rows(self):
        with (
            mock.patch.object(
                self.tui.tui_archives, "archive_rows", return_value=[("a", "b", "c")]
            ),
            mock.patch.object(self.tui.tui_archives, "trash_rows", return_value=[]),
        ):
            self.assertEqual(self.tui.screen_rows(self.menu.ARCHIVES_SCREEN), [("a", "b", "c")])
            self.assertEqual(self.tui.screen_rows(self.menu.ARCHIVE_TRASH_SCREEN), [])

    def test_confirm_treats_an_interrupt_as_no(self):
        for error in (KeyboardInterrupt, EOFError):
            with self.subTest(error=error):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertFalse(
                        self.tui.confirm("继续？", reader=mock.Mock(side_effect=error()))
                    )
                self.assertEqual(out.getvalue(), "\n")

    def test_run_entry_lifts_the_artifact_block_and_lists_sizes(self):
        outcome = mock.Mock(ok=True, label="demo", elapsed=1.0, code=0)
        outcome.tail = "out\n=== 产物（1）===\nblock"
        with (
            mock.patch.object(self.menu, "artifacts", return_value="a.pdf"),
            mock.patch.object(self.menu, "needs_confirmation", return_value=False),
            mock.patch.object(self.menu, "short_artifacts", return_value="a.pdf"),
            mock.patch.object(self.menu, "plan", return_value=""),
            mock.patch.object(self.menu, "estimate", return_value=None),
            mock.patch.object(self.menu, "log_location", return_value="logs"),
            mock.patch.dict(self.menu.ORDERED_ARTIFACTS, {"demo": ["a.pdf"]}),
            mock.patch.object(self.tui, "_run_with_progress", return_value=outcome),
            mock.patch.object(self.tui.actions, "artifact_sizes", return_value=[("a.pdf", "1 KB")]),
        ):
            text = self.tui.run_entry("demo", "演示")
        self.assertNotIn("block", text)
        self.assertIn("      a.pdf      1 KB", text)

    def test_deleting_a_snapshot_that_was_declined_says_so(self):
        with mock.patch.object(self.tui, "confirm", return_value=False):
            text = self.tui.delete_snapshot("june")
        self.assertIn("已取消", text)
        self.assertIn("june", text)

    def test_viewer_scrolls_up_and_by_a_page(self):
        keys = ["x", self.keys.KEY_UP, "b", "q"]
        out = io.StringIO()
        with (
            mock.patch.object(self.tui, "_viewer_height", return_value=1),
            mock.patch.object(self.tui, "clear_screen"),
            mock.patch.object(self.tui.keys, "read_key", side_effect=keys),
            redirect_stdout(out),
        ):
            self.tui.viewer("l1\nl2\nl3", "title")
        self.assertIn("title", out.getvalue())

    def test_the_main_screen_reads_as_three_groups(self):
        text = self.tui.menu_text("main")
        order = [name for name in ("源码成书", "书籍管理", "配置与管理") if name in text]
        self.assertEqual(order, ["源码成书", "书籍管理", "配置与管理"], text)
        self.assertLess(text.index("源码成书"), text.index("1/A"))
        self.assertLess(text.index("书籍管理"), text.index("5/B"))
        self.assertLess(text.index("配置与管理"), text.index("6/C"))

    def test_every_main_row_sits_inside_a_group_except_exit(self):
        groups = self.tui.menu.groups_for("main")
        grouped = {key for _title, keys in groups for key in keys}
        rows = {key for key, _action, _label in self.tui.screen_rows("main")}
        self.assertEqual(rows - grouped, {"0"})

    def test_a_sub_screen_has_no_group_headings(self):
        text = self.tui.menu_text("quality")
        for name in ("源码成书", "书籍管理", "配置与管理"):
            self.assertNotIn(name, text)

    def test_the_result_frame_does_not_show_an_input_prompt(self):
        _code, out = self.press("3", "q")
        tail = [line for line in out.splitlines() if line.strip()][-3:]
        self.assertFalse(any(line.strip() == "❯" for line in tail), tail)

    def test_escape_at_a_sub_level_goes_back_and_at_main_quits(self):
        code, out = self.press("8", self.keys.KEY_ESC, "q")
        self.assertEqual(code, 0)
        self.assertIn("主菜单", out)

    def test_q_quits_from_a_sub_level(self):
        code, _out = self.press("6", "q")
        self.assertEqual(code, 0)

    def test_the_cursor_starts_on_the_everyday_action(self):
        self.assertEqual(self.menu.default_cursor("main"), self.menu.index_of("main", "4"))

    def test_enter_inside_a_category_runs_its_default_entry(self):
        code, out = self.press("7", self.keys.KEY_ENTER, "q")
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["content-audit"])
        self.assertIn("检查手稿中图的编号与引用", out)

    def test_digit_key_runs_immediately_without_enter(self):
        self.press("7", "1")
        self.assertEqual(self.calls, ["content-audit"])

    def test_the_source_screen_default_row_is_the_llm_mode(self):
        keys = [row[0] for row in self.tui.screen_rows("config")]
        self.assertEqual(keys, ["1", "2", "3", "4", "5", "6", "0"])
        self.press("1", "1", answers=["y"])
        self.assertEqual(self.calls, ["analyze-llm"])

    def test_the_llm_ingest_asks_before_overwriting_written_prose(self):
        self.press("1", "l", answers=["n"])
        self.assertEqual(self.calls, ["analyze-llm"])
        self.assertFalse(self.kwargs[0].get("force"))

    def test_confirming_the_rewrite_passes_force(self):
        _code, out = self.press("1", "l", answers=["y"])
        self.assertEqual(self.calls, ["analyze-llm"])
        self.assertTrue(self.kwargs[0].get("force"))
        self.assertIn("--force", out)

    def test_longform_review_runs_from_the_quality_screen_without_confirmation(self):
        code, out = self.press("7", "3")
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["longform-review"])
        self.assertIn("longform-review", out)

    def test_replan_requires_confirmation_and_runs_the_action(self):
        self.press("1", "3", answers=["n"])
        self.assertEqual(self.calls, [])
        self.calls.clear()
        code, out = self.press("1", "3", answers=["y"])
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["replan-chapters"])
        self.assertTrue(self.kwargs[0].get("force"))
        self.assertIn("replan-chapters", out)

    def test_rebuild_book_requires_confirmation_and_passes_force(self):
        code, out = self.press("5", "5", answers=["n"])
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, [])
        self.assertIn("已取消", out)
        self.calls.clear()
        self.kwargs.clear()
        code, out = self.press("5", "5", answers=["y"])
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["rebuild-book"])
        self.assertTrue(self.kwargs[0].get("force"))
        self.assertIn("--force", out)

    def test_plan_chapters_shortcut_previews_without_confirmation(self):
        code, out = self.press("1", "v")
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["plan-chapters"])
        self.assertIn("plan-chapters", out)

    def test_l_shortcut_runs_the_llm_ingest(self):
        """`l` lives on the source screen now: the main screen only opens that screen."""
        for pressed in ("l", "L"):
            with self.subTest(key=pressed):
                self.calls.clear()
                self.press("1", pressed, answers=["n"])
                self.assertEqual(self.calls, ["analyze-llm"])

    def test_a_placeholder_book_runs_the_llm_mode_without_overwrite_confirmation(self):
        with mock.patch.object(self.tui.actions, "_fresh_placeholder_book", return_value=True):
            self.press("1", "l")
        self.assertEqual(self.calls, ["analyze-llm"])
        self.assertTrue(self.kwargs[0].get("force"))

    def test_arrows_move_within_a_screen_and_wrap(self):
        # the cursor starts on the full delivery (item 4); up lands on EPUB + PDF
        self.press(self.keys.KEY_UP, self.keys.KEY_ENTER, answers=["y"])
        self.assertEqual(self.calls, ["deliver"])

    # -- settings and provider priority -----------------------------------
    def settings_rows(self):
        return [
            {"key": "dist", "value": "dist", "kind": "str", "description": "产物目录"},
            {"key": "llm.provider", "value": "main", "kind": "str", "description": "默认 provider"},
        ]

    def test_the_settings_screen_lists_writable_keys(self):
        with mock.patch.object(self.tui.settings, "list_settings", self.settings_rows):
            rows = self.tui.screen_rows(self.menu.SETTINGS_SCREEN)
        self.assertEqual([row[0] for row in rows], ["1", "2", "0"])
        self.assertIn("dist", rows[0][2])

    def test_editing_a_setting_goes_through_the_settings_layer(self):
        edited = mock.Mock(return_value="out")
        with (
            mock.patch.object(self.tui.settings, "list_settings", self.settings_rows),
            mock.patch.object(self.tui.settings, "set_value", edited),
        ):
            status = self.tui.edit_setting("dist", reader=lambda _p: "out")
        self.assertEqual(status, "已更新 dist = out")
        edited.assert_called_once_with("dist", "out")

    def test_the_provider_screen_lists_the_fallback_order(self):
        order = [{"name": "a", "priority": 10}, {"name": "b", "priority": 20}]
        with mock.patch.object(self.tui.settings, "provider_order", lambda: order):
            rows = self.tui.screen_rows(self.menu.PROVIDERS_SCREEN)
        self.assertEqual([row[0] for row in rows], ["1", "2", "0"])
        self.assertIn("a", rows[0][2])

    def test_moving_a_provider_up_or_down_uses_the_settings_layer(self):
        moved = mock.Mock(return_value="b, a")
        with mock.patch.object(self.tui.settings, "move_provider", moved):
            up = self.tui.edit_provider("a", reader=lambda _p: "u")
            cancel = self.tui.edit_provider("a", reader=lambda _p: "")
        self.assertIn("b, a", up)
        self.assertEqual(cancel, "未修改")
        moved.assert_called_once_with("a", -1)

    def test_c_opens_the_settings_screen(self):
        code, out = self.press("c", "0", "q")
        self.assertEqual(code, 0)
        self.assertIn("配置项", out)

    # -- reporting --------------------------------------------------------
    def test_each_run_reports_timing_exit_code_and_output_tail(self):
        _code, out = self.press("7", "2")
        self.assertIn("输出-content-check-第二行", out)
        self.assertIn("退出码 0", out)
        self.assertIn("用时", out)
        self.assertIn("✓ 完成", out)

    def test_llm_entries_carry_a_badge_in_the_menu(self):
        text = self.tui.menu_text("main")
        llm_rows = [line for line in text.splitlines() if "LLM" in line]
        self.assertTrue(llm_rows)

    def test_help_and_refresh_do_not_run_actions(self):
        _code, out = self.press("?", "r", "q")
        self.assertIn("两级菜单", out)
        self.assertIn("配置已重新读取", out)
        self.assertEqual(self.calls, [])

    def test_unknown_key_warns_and_menu_survives(self):
        _code, out = self.press("z", "q")
        self.assertIn("无效按键", out)

    def test_deliver_asks_before_rebuilding(self):
        self.press("4", answers=["n"])
        self.assertEqual(self.calls, [])
        _code, out = self.press("4", answers=["n"])
        self.assertIn("已取消", out)

    def test_deliver_runs_when_confirmed(self):
        self.press("3", answers=["y"])
        self.assertEqual(self.calls, ["deliver"])

    def test_the_books_screen_lists_candidates_and_marks_the_active_one(self):
        rows = self.tui.screen_rows("books")
        self.assertEqual(rows[-1][1], "@back")
        self.assertTrue(rows[0][2].startswith("● "))
        self.assertTrue(rows[0][1].startswith("@book:"))

    def test_switching_books_rebinds_the_active_book(self):
        other = os.path.join(self.tmp.name, "second-book")
        _fixture.build_book(other)
        # switch_book writes BOOK_ROOT for child processes; leaving it set would
        # point later suites at a temp directory this test deletes
        previous = os.environ.get("BOOK_ROOT")
        self.addCleanup(
            lambda: (
                os.environ.__setitem__("BOOK_ROOT", previous)
                if previous is not None
                else os.environ.pop("BOOK_ROOT", None)
            )
        )
        with mock.patch.object(self.tui._llm, "session_track") as tracked:
            message = self.tui.switch_book(other)
        tracked.assert_called_once()
        self.assertIn("已切换", message)
        active = self.tui._config.current().root
        self.assertEqual(os.path.abspath(active), os.path.abspath(other))

    def test_switching_to_a_directory_without_a_book_is_refused(self):
        empty = os.path.join(self.tmp.name, "empty")
        os.makedirs(empty, exist_ok=True)
        before = self.tui._config.current().root
        self.assertIn("没有找到 book.toml", self.tui.switch_book(empty))
        self.assertEqual(self.tui._config.current().root, before)

    def test_a_frame_is_cleared_before_it_is_drawn(self):
        buffer = Tty()
        with (
            mock.patch.object(self.tui, "USE_COLOR", True),
            mock.patch.object(self.tui.sys, "stdout", buffer),
        ):
            self.tui.clear_screen()
        self.assertTrue(buffer.getvalue().startswith("\033[H\033[2J"))

    def test_piped_output_stays_plain_text(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui, "USE_COLOR", False),
            mock.patch.object(self.tui.sys, "stdout", buffer),
        ):
            self.tui.clear_screen()
        self.assertEqual(buffer.getvalue(), "")

    def test_the_menu_loop_clears_each_frame(self):
        buffer = Tty()
        with (
            mock.patch.object(self.tui, "USE_COLOR", True),
            mock.patch.object(self.tui.sys, "stdout", buffer),
            mock.patch.object(self.tui.keys, "read_key", side_effect=KeyboardInterrupt),
        ):
            self.tui.main([])
        self.assertIn("\033[H\033[2J", buffer.getvalue())

    def test_the_rendered_menu_ends_with_a_newline_before_prompts(self):
        buffer = io.StringIO()
        with mock.patch.object(self.tui.sys, "stdout", buffer):
            self.tui._draw("main", {}, "")
        self.assertTrue(buffer.getvalue().endswith("\n"))

    def test_the_new_book_key_asks_for_a_name_and_a_source(self):
        answers = iter(["测试新书", "", "python", ""])
        created = []
        target = os.path.join(self.tmp.name, "created-book")
        with mock.patch(
            "core.scaffold.create_book",
            lambda name, source, slug="", source_lang="": (
                created.append((name, source, slug, source_lang)) or (target, ["book.toml"])
            ),
        ):
            message = self.tui.new_book(reader=lambda prompt="": next(answers))
        self.assertEqual(created, [("测试新书", "", "", "python")])
        self.assertIn("已新建", message)

    def test_the_new_book_prompts_take_a_directory_and_language(self):
        answers = iter(["BoltDB 源代码分析", "boltdb", "go", ""])
        created = []
        target = os.path.join(self.tmp.name, "boltdb")
        with mock.patch(
            "core.scaffold.create_book",
            lambda name, source, slug="", source_lang="": (
                created.append((name, slug, source_lang)) or (target, ["book.toml"])
            ),
        ):
            self.tui.new_book(reader=lambda prompt="": next(answers))
        self.assertEqual(created, [("BoltDB 源代码分析", "boltdb", "go")])

    def test_an_unknown_source_language_is_reported_without_creating(self):
        answers = iter(["demo", "", "brainfuck", ""])
        with mock.patch("core.scaffold.create_book") as create:
            said = self.tui.new_book(reader=lambda prompt="": next(answers))
        create.assert_not_called()
        self.assertIn("未知编程语言", said)

    def test_the_language_prompt_accepts_a_list_number_and_is_required(self):
        answers = iter(["demo", "", "5", ""])
        created = []
        target = os.path.join(self.tmp.name, "demo")
        with mock.patch(
            "core.scaffold.create_book",
            lambda name, source, slug="", source_lang="": (
                created.append(source_lang) or (target, ["book.toml"])
            ),
        ):
            self.tui.new_book(reader=lambda prompt="": next(answers))
        self.assertEqual(created, ["python"])
        with mock.patch("core.scaffold.create_book") as create:
            said = self.tui.new_book(reader=lambda prompt="": "" if "编程语言" in prompt else "x")
        create.assert_not_called()
        self.assertIn("编程语言必填", said)

    def test_a_repository_source_is_cloned_into_the_new_book(self):
        answers = iter(["repo-book", "", "java", "https://github.com/a/b.git"])
        target = _fixture.build_book(os.path.join(self.tmp.name, "repo-book"))
        cloned = []
        with (
            mock.patch(
                "core.scaffold.create_book",
                lambda name, source, slug="", source_lang="": (target, ["book.toml"]),
            ),
            mock.patch("core.fetch_source.main", lambda argv: cloned.append(argv) or 0),
        ):
            message = self.tui.new_book(reader=lambda prompt="": next(answers))
        self.assertTrue(cloned)
        self.assertIn("克隆", message)
        with open(os.path.join(target, "data", "book", "book.toml"), encoding="utf-8") as fh:
            self.assertRegex(fh.read(), r'src_main = "[^"]*srcref/a__b"')

    def test_letter_shortcuts_alias_the_digits(self):
        self.assertEqual(self.tui.menu.resolve("main", "A"), "1")
        self.assertEqual(self.tui.menu.resolve("main", "m"), "2")
        self.assertEqual(self.tui.menu.resolve("main", "e"), "3")
        self.assertEqual(self.tui.menu.resolve("main", "F"), "4")
        self.assertEqual(self.tui.menu.resolve("main", "B"), "5")
        self.assertEqual(self.tui.menu.resolve("main", "c"), "6")
        self.assertEqual(self.tui.menu.resolve("main", "t"), "7")
        self.assertEqual(self.tui.menu.resolve(self.tui.menu.SOURCE_SCREEN, "l"), "1")
        self.assertEqual(self.tui.menu.resolve(self.tui.menu.SOURCE_SCREEN, "g"), "2")
        self.assertEqual(self.tui.menu.resolve(self.tui.menu.SOURCE_SCREEN, "r"), "2")
        self.assertEqual(self.tui.menu.resolve("library", "s"), "1")
        self.assertEqual(self.tui.menu.resolve("library", "N"), "2")
        self.assertEqual(self.tui.menu.resolve("library", "B"), "5")
        self.assertEqual(
            self.tui.menu.resolve("config", "s"), "s"
        )  # only main/library have letters

    def test_a_row_shows_its_letter_beside_the_digit(self):
        self.assertEqual(self.tui.menu.display_key("main", "1"), "1/A")
        self.assertEqual(self.tui.menu.display_key("main", "2"), "2/M")
        self.assertEqual(self.tui.menu.display_key("main", "3"), "3/E")
        self.assertEqual(self.tui.menu.display_key("main", "4"), "4/F")
        self.assertEqual(self.tui.menu.display_key("main", "5"), "5/B")
        self.assertEqual(self.tui.menu.display_key("main", "6"), "6/C")
        self.assertEqual(self.tui.menu.display_key("main", "7"), "7/T")
        self.assertEqual(self.tui.menu.display_key(self.tui.menu.SOURCE_SCREEN, "1"), "1/L")
        self.assertEqual(self.tui.menu.display_key(self.tui.menu.SOURCE_SCREEN, "2"), "2/R")
        self.assertEqual(self.tui.menu.display_key("library", "1"), "1/S")
        self.assertEqual(self.tui.menu.display_key("library", "2"), "2/N")
        self.assertEqual(self.tui.menu.display_key("main", "0"), "0/Q")
        self.assertIn(
            "2/M",
            [
                self.tui.menu.display_key("main", key)
                for key in ("1", "2", "3", "4", "5", "6", "7", "8")
            ],
        )

    def test_the_letter_is_drawn_in_its_own_colour(self):
        with mock.patch.object(self.tui, "USE_COLOR", True):
            rendered = self.tui._key("1/A", None, self.tui.PALETTE["shortcut"])
        self.assertIn(self.tui.PALETTE["shortcut"], rendered)
        self.assertIn("A", rendered)
        self.assertEqual(self.tui.menu.display_key("quality", "1"), "1")

    def test_pressing_a_letter_runs_the_same_action_as_its_digit(self):
        # `a` opens the source screen (源码 → 手稿), where `g` is 补齐缺失章节
        self.press("a", "g")
        self.assertEqual(self.calls, ["analyze"])
        self.calls.clear()
        self.press("m")
        self.assertEqual(self.calls, ["build"])

    def test_a_step_line_names_the_artifact_not_the_script(self):
        cases = {
            "  .. to_pdf": "构建产物 4/5 · 标准版 PDF（第 1/2 步：生成标准版 PDF）：开始",
            "  ok   to_pdf (12.34s)": "构建产物 4/5 · 标准版 PDF（第 1/2 步：生成标准版 PDF）：完成（12.34s）",
            "  .. verify_print": "构建产物 5/5 · 印刷版 PDF（第 2/2 步：校验印刷版 PDF）：开始",
            "=== make deliver: 6 step(s) ===": "",
        }
        for raw, expected in cases.items():
            with self.subTest(line=raw):
                self.assertEqual(self.tui._stage_text(raw), expected)

    def test_an_artifact_built_by_two_steps_reports_completion_once(self):
        # Markdown is cover_stats then rebuild_merged; two `完成` lines read as two files
        done = self.tui._Completion()
        self.assertIsNone(done.feed("  ok   cover_stats (0.13s)"))
        self.assertEqual(
            done.feed("  ok   rebuild_merged (0.07s)"),
            "构建产物 1/5 · Markdown：完成（共 2 步，0.20s）",
        )

    def test_a_single_step_artifact_still_reports_its_own_time(self):
        done = self.tui._Completion()
        self.assertEqual(
            done.feed("  ok   to_html (2.51s)"), "构建产物 2/5 · HTML：完成（共 1 步，2.51s）"
        )

    def test_a_garbled_duration_does_not_break_the_run(self):
        done = self.tui._Completion()
        self.assertIsNone(done.feed("  ok   to_epub (n/a)"))

    def test_the_heartbeat_names_the_artifact_not_the_stage_it_entered(self):
        self.assertEqual(self.tui._alive_text("标准版 PDF：开始"), "标准版 PDF")
        self.assertEqual(self.tui._alive_text(""), "准备中")

    def test_a_multi_artifact_run_states_the_order_first(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.actions, "run", side_effect=lambda *a, **k: (0, "ok")),
            mock.patch.object(self.tui, "confirm", return_value=True),
            redirect_stdout(buffer),
        ):
            self.tui.run_entry("deliver-all", "全量交付", force=True)
        self.assertIn("产物：Markdown → HTML → EPUB → 标准版 PDF → 印刷版 PDF", buffer.getvalue())

    def test_a_single_artifact_run_states_no_plan(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.actions, "run", side_effect=lambda *a, **k: (0, "ok")),
            redirect_stdout(buffer),
        ):
            self.tui.run_entry("status", "状态")
        self.assertNotIn("产物：", buffer.getvalue())

    def test_the_confirmation_says_which_artifacts_will_be_rewritten(self):
        asked: list[str] = []

        def fake_confirm(question, reader=None, default_yes=False):
            asked.append(question)
            return False

        with (
            mock.patch.object(self.tui, "confirm", side_effect=fake_confirm),
            redirect_stdout(io.StringIO()),
        ):
            text = self.tui.run_entry("deliver-all", "手稿 → 全量交付")
        self.assertEqual(len(asked), 1)
        # one glance, no paths: the progress line and the outcome carry those
        self.assertIn("5 份产物", asked[0])
        self.assertIn("印刷 PDF", asked[0])
        self.assertIn("覆盖", asked[0])
        self.assertLess(len(asked[0]), 60)
        self.assertIn("未改动", text)

    def test_the_progress_and_outcome_name_the_artifacts(self):
        outcome = self.menu.Outcome(
            action="build", label="构建", code=0, output_lines=1, tail="done", elapsed=1.0
        )
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.menu, "run_report", return_value=outcome),
            redirect_stdout(buffer),
        ):
            text = self.tui.run_entry("build", "手稿 → Markdown + HTML")
        self.assertIn("正在构建 Markdown 与 HTML", buffer.getvalue())
        self.assertIn("已构建：合并 Markdown 与 HTML", text)

    def test_a_long_run_says_it_is_still_alive_every_tick(self):
        """The header promises progress every ten seconds; a slow step must deliver it."""
        outcome = self.menu.Outcome(
            action="deliver-all",
            label="交付",
            code=0,
            output_lines=1,
            tail="done",
            elapsed=0.2,
        )

        def slow(*_args, **_kwargs):
            threading.Event().wait(0.12)
            return outcome

        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui, "TICK_SECONDS", 0.02),
            mock.patch.object(self.tui.menu, "run_report", side_effect=slow),
            mock.patch.object(self.tui, "confirm", return_value=True),
            redirect_stdout(buffer),
        ):
            self.tui.run_entry("deliver-all", "全部产物")
        self.assertIn("仍在构建", buffer.getvalue())

    def test_a_failed_run_says_the_artifacts_were_not_updated(self):
        outcome = self.menu.Outcome(
            action="deliver", label="交付", code=1, output_lines=1, tail="step failed", elapsed=1.0
        )
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.menu, "run_report", return_value=outcome),
            mock.patch.object(self.tui, "confirm", return_value=True),
            redirect_stdout(buffer),
        ):
            text = self.tui.run_entry("deliver", "EPUB + PDF")
        self.assertIn("未更新", text)

    def test_the_estimate_is_a_short_range_not_a_guess(self):
        """The menu promises a range; the shaping is what this case judges.

        The numbers come from this machine's recorded runs, so the case supplies them:
        reading the live history made it pass or fail with whatever the suite had
        built before it (the P2 tier builds, and a history of equal samples collapsed
        the range to a single number).
        """
        measured = {"build": (1, 3), "deliver": (90, 120), "print": (40, 60)}
        menu = importlib.import_module("core.menu")
        with mock.patch.object(menu, "_mode_range", side_effect=lambda mode: measured.get(mode)):
            self.assertEqual(menu.estimate("build"), (1, 3))
            # `print` has no measured mode of its own: the static table answers, and
            # `deliver-all` is the one that adds the two measured halves
            self.assertEqual(menu.estimate("print"), menu.ESTIMATES["print"])
            self.assertEqual(menu.estimate("deliver-all"), (130, 180))
            for action in ("build", "deliver", "print", "deliver-all"):
                low, high = menu.estimate(action)
                self.assertLess(low, high)

    def test_equal_samples_still_span_a_range(self):
        """Every recorded run taking the same time must not turn the range into a number."""
        menu = importlib.import_module("core.menu")
        with mock.patch.object(menu, "_mode_samples", return_value=[92.0] * 6):
            low, high = menu._mode_range("deliver")
        self.assertEqual(low, 92)
        self.assertGreater(high, low)
        self.assertLessEqual(high, 120)

    def test_the_outcome_compares_the_actual_time_with_the_estimate(self):
        outcome = self.menu.Outcome(
            action="print", label="印刷版", code=0, output_lines=1, tail="done", elapsed=43.0
        )
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.menu, "run_report", return_value=outcome),
            mock.patch.object(self.tui, "confirm", return_value=True),
            redirect_stdout(buffer),
        ):
            text = self.tui.run_entry("print", "印刷版 PDF")
        self.assertIn("用时 43 秒", text)
        self.assertIn("预计", text)

    def test_a_duration_carries_its_unit(self):
        # m:ss reads as an hour to anyone skimming; the unit is spelled out instead
        self.assertEqual(self.tui._duration(40), "40 秒")
        self.assertEqual(self.tui._duration(100), "1 分 40 秒")
        self.assertEqual(self.tui._duration(3900), "1 小时 5 分")

    def test_a_run_without_an_estimate_reports_only_the_elapsed_time(self):
        outcome = self.menu.Outcome(
            action="check", label="门禁", code=0, output_lines=1, tail="done", elapsed=2.0
        )
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.menu, "run_report", return_value=outcome),
            mock.patch.object(self.tui.menu, "estimate", return_value=None),
            redirect_stdout(buffer),
        ):
            text = self.tui.run_entry("check", "全部门禁")
        self.assertNotIn("预计", buffer.getvalue())
        self.assertNotIn("预计", text)
        self.assertIn("用时 2 秒", text)

    def test_an_analysis_run_says_what_moved_in_the_source(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.actions, "run", side_effect=lambda *a, **k: (0, "ok")),
            mock.patch.object(
                self.tui._source_state,
                "change_line",
                return_value=("源码清单：已变化（新增包 b）", True),
            ),
            redirect_stdout(buffer),
        ):
            self.tui.run_entry("analyze", "源码 → 手稿")
        self.assertIn("源码清单：已变化", buffer.getvalue())

    def test_a_render_run_does_not_repeat_the_source_summary(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.actions, "run", side_effect=lambda *a, **k: (0, "ok")),
            redirect_stdout(buffer),
        ):
            self.tui.run_entry("build", "手稿 → Markdown + HTML")
        self.assertNotIn("源码清单", buffer.getvalue())

    def test_the_settings_entry_opens_the_configuration_editor(self):
        with mock.patch.object(self.tui, "configure", return_value="配置页"):
            self.assertEqual(self.tui.run_entry("settings", "配置"), "配置页")

    def test_once_starts_and_logs_the_llm_session_on_exit(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.actions, "run", return_value=(0, "ok\n")),
            mock.patch.object(self.tui._llm, "session_start") as start,
            mock.patch.object(self.tui._llm, "log_session_usage") as logged,
            redirect_stdout(buffer),
        ):
            code = self.tui.main(["--once", "status"])
        self.assertEqual(code, 0)
        start.assert_called_once()
        logged.assert_called_once()

    def test_an_interrupt_also_logs_the_llm_session_on_exit(self):
        with (
            mock.patch.object(self.tui.keys, "read_key", side_effect=KeyboardInterrupt),
            mock.patch.object(self.tui._llm, "session_start") as start,
            mock.patch.object(self.tui._llm, "log_session_usage") as logged,
            redirect_stdout(io.StringIO()),
        ):
            code = self.tui.main([])
        self.assertEqual(code, 0)
        start.assert_called_once()
        logged.assert_called_once()

    def test_once_settings_prints_the_editor_to_stdout(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui, "configure", return_value="配置页\n"),
            redirect_stdout(buffer),
        ):
            code = self.tui.main(["--once", "settings"])
        self.assertEqual(code, 0)
        self.assertEqual(buffer.getvalue(), "配置页\n")

    def test_a_group_whose_rows_are_gone_renders_nothing_for_it(self):
        with mock.patch.object(self.menu, "MENU_GROUPS", (("已消失的分组", ("nonexistent",)),)):
            text = self.tui.menu_text("main")
        self.assertNotIn("已消失的分组", text)
        self.assertIn("源码 → 手稿", text)

    def test_the_quit_row_exits_through_the_handler(self):
        # walk from the default row down to 退出, however many rows that is
        rows = self.menu.entries("main")
        downs = len(rows) - 1 - self.menu.default_cursor("main")
        presses = (self.keys.KEY_DOWN,) * downs + (self.keys.KEY_ENTER,)
        code, out = self.press(*presses)
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, [])
        self.assertTrue(out.endswith("\n"), out[-40:])


class HandleDispatchAndNewBookTest(unittest.TestCase):
    """Every menu action reaches its own handler, and a failed create is reported."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.tui = _fixture.load_module(self.root, "tui")
        self.menu = importlib.import_module("core.menu")

    def test_quit_and_back_answer_their_own_exits(self):
        self.assertEqual(self.tui.handle(self.menu.QUIT_ACTION, "退出", "main"), (True, "main", ""))
        quit_now, screen, said = self.tui.handle(self.menu.BACK_ACTION, "返回", "quality")
        self.assertFalse(quit_now)
        self.assertEqual((screen, said), (self.menu.parent_of("quality"), ""))

    def test_a_screen_action_switches_without_a_status_line(self):
        action = self.menu.OPEN_PREFIX + "quality"
        self.assertEqual(self.tui.handle(action, "质量", "main"), (False, "quality", ""))

    def test_each_prefixed_action_reaches_its_handler(self):
        with (
            mock.patch.object(self.tui, "edit_setting", return_value="set"),
            mock.patch.object(self.tui, "edit_provider", return_value="move"),
            mock.patch.object(self.tui, "new_book", return_value="new"),
            mock.patch.object(self.tui, "switch_book", return_value="switch"),
        ):
            mock.patch.object(self.tui, "delete_snapshot", return_value="del").start()
            self.addCleanup(mock.patch.stopall)
            cases = {
                "@set:print_scale": "set",
                "@move:demo": "move",
                self.menu.NEW_BOOK_ACTION: "new",
                self.menu.BOOK_ACTION_PREFIX + "other-book": "switch",
                self.menu.SNAPSHOT_DELETE_PREFIX + "june": "del",
            }
            for action, expected in cases.items():
                with self.subTest(action=action):
                    quit_now, screen, status = self.tui.handle(action, "x", "main")
                    self.assertFalse(quit_now)
                    self.assertEqual((screen, status), ("main", expected))

    def test_restoring_a_trashed_archive_uses_the_archive_handler(self):
        with mock.patch.object(self.tui.tui_archives, "restore", return_value="已恢复") as restore:
            keys = importlib.import_module("app.keys")
            status = self.tui._screen_key(self.menu.ARCHIVE_TRASH_SCREEN, [], 0, keys.KEY_ENTER)
        self.assertEqual(status, "已恢复")
        restore.assert_called_once()

    def test_an_interrupted_action_returns_the_shell_status(self):
        with (
            mock.patch.object(self.tui.keys, "read_key", return_value="1"),
            mock.patch.object(self.tui, "handle", side_effect=KeyboardInterrupt()),
            redirect_stdout(io.StringIO()) as out,
        ):
            code = self.tui.main([])
        self.assertEqual(code, 130)
        self.assertTrue(out.getvalue().endswith("\n"))

    def test_an_empty_book_name_cancels_without_creating_anything(self):
        with mock.patch("core.scaffold.create_book") as create:
            said = self.tui.new_book(lambda _prompt="": "")
        create.assert_not_called()
        self.assertIn("书名不能为空", said)

    def test_a_failed_create_is_reported_instead_of_raising(self):
        with mock.patch("core.scaffold.create_book", side_effect=OSError("denied")):
            said = self.tui.new_book(
                lambda _prompt="": (
                    "demo" if "书名" in _prompt else ("java" if "编程语言" in _prompt else "")
                )
            )
        self.assertIn("新建失败", said)
        self.assertIn("denied", said)


class BookScreenRowTest(unittest.TestCase):
    """The books screen lists neighbours, including the ones that cannot be read."""

    def test_an_unreadable_neighbour_still_gets_a_row(self):
        root = _fixture.build_book(tempfile.mkdtemp())
        tui = _fixture.load_module(root, "tui")
        error = tui._config.ConfigError
        with (
            mock.patch.object(tui._config, "candidate_books", return_value=["/elsewhere/broken"]),
            mock.patch.object(tui._config, "Config", side_effect=error("bad")),
        ):
            rows = tui.screen_rows(tui.menu.BOOKS_SCREEN)
        self.assertTrue(any("配置读不出" in label for _key, _action, label in rows), rows)


class SourceScreenDefaultTest(unittest.TestCase):
    """源码变更走的那一行是缺省项：`1` 进来源屏，回车即进入 LLM 增强模式。"""

    def test_the_source_screen_defaults_to_the_llm_row(self):
        import os
        import sys

        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import _fixture

        root = _fixture.build_book("/tmp/source-default-probe")
        menu = _fixture.load_module(root, "menu")
        self.assertEqual(
            menu.default_cursor(menu.SOURCE_SCREEN), menu.index_of(menu.SOURCE_SCREEN, "1")
        )
        self.assertEqual(menu.entries(menu.SOURCE_SCREEN)[0][1], "analyze-llm")


if __name__ == "__main__":
    unittest.main()
