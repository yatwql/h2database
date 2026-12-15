#!/usr/bin/env python3
"""The snapshot screens: list, freeze, delete, compare and the trash."""

from __future__ import annotations

import importlib
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:app", "tier:fast")

_fixture.ensure_tools_path()

RECORDS = [
    {
        "label": "2026-06-15-june-manuscript",
        "path": "/snapshots/test-book/2026-06-15-june-manuscript",
        "date": "2026-06-15",
        "kind": "pair",
        "holds": "manuscript",
        "companions": ["2026-06-15-june"],
        "batch_agrees": True,
        "files": 3,
        "bytes": 120,
    },
    {
        "label": "2026-06-15-june",
        "path": "/snapshots/test-book/2026-06-15-june",
        "date": "2026-06-15",
        "kind": "pair",
        "holds": "artifacts",
        "companions": ["2026-06-15-june-manuscript"],
        "batch_agrees": False,
        "files": 2,
        "bytes": 900,
    },
    {
        "label": "2026-05-01-old",
        "path": "/snapshots/test-book/2026-05-01-old",
        "date": "2026-05-01",
        "kind": "artifacts",
        "holds": "artifacts",
        "companions": [],
        "batch_agrees": None,
        "files": 1,
        "bytes": 10,
    },
]

TRASH = [
    {
        "entry": "2026-05-01-old-20260615-120000",
        "name": "2026-05-01-old",
        "label": "2026-05-01-old",
        "path": "/snapshots/.trash/2026-05-01-old-20260615-120000",
        "deleted_at": "2026-06-15T12:00:00",
        "kind": "artifacts",
        "files": 1,
        "bytes": 10,
    }
]


class SnapshotScreenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.tui = _fixture.load_module(self.root, "tui")
        self.rows_module = importlib.import_module("app.tui_snapshots")
        self.keys = importlib.import_module("app.keys")
        self.menu = importlib.import_module("core.menu")
        self.calls: list[str] = []
        self.kwargs: list[dict] = []

    def press(
        self,
        *keys: str,
        answers: list[str] | None = None,
        typed: list[str] | None = None,
        results: list[tuple[int, str]] | None = None,
    ):
        """Run the menu with scripted keys, typed prompts and y/n answers."""
        queue = list(keys)

        def fake_read_key() -> str:
            return queue.pop(0) if queue else self.keys.KEY_ESC

        outcomes = list(results or [])

        def fake_run(action: str, **kwargs):
            self.calls.append(action)
            self.kwargs.append(kwargs)
            if outcomes:
                return outcomes.pop(0)
            return 0, f"输出-{action}\n"

        answers_list = list(answers or [])
        typed_list = list(typed or [])
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui.keys, "read_key", side_effect=fake_read_key),
            mock.patch.object(self.tui.actions, "run", side_effect=fake_run),
            mock.patch.object(self.tui, "confirm", side_effect=lambda *a, **k: bool(answers_list and answers_list.pop(0) == "y")),
            mock.patch("builtins.input", side_effect=lambda _prompt="": typed_list.pop(0) if typed_list else ""),
            redirect_stdout(buffer),
        ):
            code = self.tui.main([])
        return code, buffer.getvalue()

    def rows(self, screen: str):
        with mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS):
            return self.tui.screen_rows(screen)

    # -- the listing ------------------------------------------------------
    def test_an_unreadable_report_text_is_empty(self):
        path = os.path.join(self.tmp.name, "report.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("report")
        with mock.patch.object(
            self.rows_module._fsutil, "read_text_raw", side_effect=OSError("denied")
        ):
            self.assertEqual(self.rows_module.report_text(path), "")

    def test_the_screen_offers_the_three_ways_to_freeze_one(self):
        rows = self.rows(self.menu.SNAPSHOTS_SCREEN)
        self.assertEqual(
            [row[1] for row in rows[:3]],
            [
                self.menu.SNAPSHOT_CREATE_PREFIX + "pair",
                self.menu.SNAPSHOT_CREATE_PREFIX + "artifacts",
                self.menu.SNAPSHOT_CREATE_PREFIX + "manuscript",
            ],
        )

    def test_every_snapshot_gets_a_row_that_compares_it(self):
        rows = self.rows(self.menu.SNAPSHOTS_SCREEN)
        snapshots = [row for row in rows if row[1].startswith(self.menu.SNAPSHOT_COMPARE_PREFIX)]
        self.assertEqual(len(snapshots), len(RECORDS))
        self.assertEqual(snapshots[0][1], self.menu.SNAPSHOT_COMPARE_PREFIX + RECORDS[0]["label"])

    def test_a_row_says_what_it_holds_whether_it_is_paired_and_whether_it_is_one_batch(self):
        rows = self.rows(self.menu.SNAPSHOTS_SCREEN)
        paired = next(row for row in rows if RECORDS[0]["label"] in row[1])
        self.assertIn("手稿", paired[2])
        self.assertIn("成对", paired[2])
        self.assertIn("同批", paired[2])
        single = next(row for row in rows if RECORDS[2]["label"] in row[1])
        self.assertIn("单边", single[2])
        self.assertIn("—", single[2])

    def test_the_trash_row_and_the_back_row_close_the_screen(self):
        rows = self.rows(self.menu.SNAPSHOTS_SCREEN)
        self.assertEqual(rows[-2][1], self.menu.OPEN_PREFIX + self.menu.SNAPSHOT_TRASH_SCREEN)
        self.assertEqual(rows[-1][1], self.menu.BACK_ACTION)

    def test_an_empty_book_still_shows_the_ways_to_freeze_one(self):
        with mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=[]):
            rows = self.tui.screen_rows(self.menu.SNAPSHOTS_SCREEN)
        self.assertIn("还没有快照", " ".join(row[2] for row in rows))

    def test_a_listing_that_cannot_be_read_says_so_instead_of_going_blank(self):
        with mock.patch.object(
            self.rows_module.snapshots,
            "list_snapshots",
            side_effect=self.rows_module.snapshots.SnapshotError("权限不足"),
        ):
            rows = self.tui.screen_rows(self.menu.SNAPSHOTS_SCREEN)
        self.assertIn("读不出快照", " ".join(row[2] for row in rows))
        with mock.patch.object(
            self.rows_module.snapshots,
            "list_trash",
            side_effect=self.rows_module.snapshots.SnapshotError("权限不足"),
        ):
            rows = self.tui.screen_rows(self.menu.SNAPSHOT_TRASH_SCREEN)
        self.assertIn("读不出回收站", " ".join(row[2] for row in rows))

    def test_the_screen_names_its_own_keys(self):
        with mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS):
            text = self.tui.menu_text(self.menu.SNAPSHOTS_SCREEN)
        self.assertIn("比对", text)
        self.assertIn("[x]", text)

    def test_the_three_creation_rows_carry_their_letter(self):
        """1/2/3 answer to M/D/B, and the row shows it: the list renumbers, the letters do not."""
        with mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS):
            text = self.tui.menu_text(self.menu.SNAPSHOTS_SCREEN)
        for shown in ("1/B", "2/D", "3/M"):
            self.assertIn(shown, text)

    def test_each_letter_freezes_the_kind_it_stands_for(self):
        for letter, action in (
            ("m", "snapshot-manuscript"),
            ("d", "snapshot-artifacts"),
            ("b", "snapshot-pair"),
        ):
            self.calls.clear()
            with mock.patch.object(
                self.rows_module.snapshots, "list_snapshots", return_value=RECORDS
            ):
                code, _out = self.press("5", "3", letter, "\x00", "0", "0", "q", typed=["june"])
            self.assertEqual(code, 0, letter)
            self.assertEqual(self.calls, [action], letter)

    def test_the_delete_key_is_not_one_of_the_letters(self):
        self.assertEqual(self.menu.SNAPSHOT_DELETE_KEY, "x")
        self.assertNotIn(self.menu.SNAPSHOT_DELETE_KEY, self.menu.aliases(self.menu.SNAPSHOTS_SCREEN))

    # -- freezing one -----------------------------------------------------
    def test_a_creation_row_runs_the_kind_it_names_with_the_label_that_was_typed(self):
        with mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS):
            code, _out = self.press("5", "3", "1", "\x00", "0", "0", "q", typed=["june"])
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["snapshot-pair"])
        self.assertEqual(self.kwargs[0]["label"], "june")

    def test_a_taken_label_asks_before_the_old_snapshot_is_replaced(self):
        with mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS):
            code, out = self.press(
                "5",
                "3",
                "3",
                "\x00",
                "0",
                "0",
                "q",
                answers=["y"],
                typed=["june"],
                results=[(2, "error: 快照 june 已经存在\n"), (0, "快照已建立：june\n")],
            )
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["snapshot-manuscript", "snapshot-manuscript"])
        self.assertTrue(self.kwargs[-1].get("force"))
        self.assertIn("快照已建立", out)

    def test_declining_the_overwrite_leaves_the_old_snapshot_alone(self):
        with (
            mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS),
            mock.patch.object(self.tui, "confirm", return_value=False),
            mock.patch.object(self.tui.actions, "run", return_value=(2, "error: 快照 june 已经存在")) as run,
        ):
            status = self.tui.create_snapshot("manuscript", reader=lambda _p: "june")
        self.assertEqual(run.call_count, 1)
        self.assertFalse(run.call_args.kwargs.get("force"))
        self.assertIn("已经存在", status)

    # -- deleting one -----------------------------------------------------
    def test_delete_acts_on_the_row_under_the_cursor_and_asks_first(self):
        with mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS):
            code, out = self.press(
                "5", "3", self.keys.KEY_DOWN, self.keys.KEY_DOWN, self.keys.KEY_DOWN, "x",
                "\x00", "0", "0", "q", answers=["y"],
            )
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["snapshot-delete"])
        self.assertEqual(self.kwargs[0]["label"], RECORDS[0]["label"])
        self.assertIn("回收站", out)

    def test_declining_the_delete_moves_nothing(self):
        with mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS):
            code, out = self.press(
                "5", "3", self.keys.KEY_DOWN, self.keys.KEY_DOWN, self.keys.KEY_DOWN, "x",
                "\x00", "0", "0", "q", answers=["n"],
            )
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, [])
        self.assertIn("已取消", out)

    def test_delete_on_a_creation_row_says_what_to_do_instead_of_running(self):
        with mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS):
            code, out = self.press("5", "3", "x", "\x00", "0", "0", "q")
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, [])
        self.assertIn("这一行不是快照", out)

    # -- comparing --------------------------------------------------------
    def test_compare_opens_the_report_and_names_the_file_it_was_saved_to(self):
        detail = {
            "label": RECORDS[0]["label"],
            "sides": ("manuscript", "artifacts"),
            "code": 0,
            "text": "报告正文\n报告已保存：reports/compare-june.md\n",
            "report": "/reports/compare-june.md",
        }
        opened: list[str] = []
        with (
            mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS),
            mock.patch.object(self.tui.actions, "snapshot_compare_detail", return_value=detail),
            mock.patch.object(self.tui, "viewer", side_effect=lambda text, title="": opened.append(text)),
        ):
            code, out = self.press(
                "5", "3", self.keys.KEY_DOWN, self.keys.KEY_DOWN, self.keys.KEY_DOWN,
                self.keys.KEY_ENTER, "\x00", "0", "0", "q",
            )
        self.assertEqual(code, 0)
        self.assertIn("报告正文", opened[0])
        self.assertIn("/reports/compare-june.md", out)
        # 按下去就有答复：进度行先出，报告出来之后才开查看器
        self.assertIn("正在比对", out)
        self.assertIn("用时", out)

    def test_the_viewer_shows_the_saved_report_not_the_summary(self):
        """报告文件在时看报告：页数、密度、字体那几节只在报告里。"""
        with tempfile.TemporaryDirectory() as folder:
            report = os.path.join(folder, "compare.md")
            with open(report, "w", encoding="utf-8") as fh:
                fh.write("# 质量比对报告\n\n| 页数 | 955 | 990 |\n")
            detail = {"label": "june", "sides": ("manuscript",), "code": 0,
                      "text": "控制台摘要\n", "report": report}
            opened: list[str] = []
            with (
                mock.patch.object(self.tui.actions, "snapshot_compare_detail", return_value=detail),
                mock.patch.object(self.tui, "viewer", side_effect=lambda text, title="": opened.append(text)),
            ):
                status = self.tui.compare_snapshot("june")
        self.assertIn("# 质量比对报告", opened[0])
        self.assertIn("页数", opened[0])
        self.assertNotIn("控制台摘要", opened[0])
        self.assertIn("报告已保存", status)

    def test_a_refused_comparison_shows_the_refusal_and_no_viewer(self):
        detail = {"label": "x", "sides": (), "code": 2, "text": "error: 没有可比的读数\n", "report": ""}
        with mock.patch.object(self.tui.actions, "snapshot_compare_detail", return_value=detail):
            with mock.patch.object(self.tui, "viewer") as viewer:
                status = self.tui.compare_snapshot("x")
        viewer.assert_not_called()
        self.assertIn("没有可比的读数", status)

    def test_the_viewer_scrolls_by_line_and_closes(self):
        text = "\n".join(f"第 {index} 行" for index in range(1, 61))
        pressed = iter([self.tui.keys.KEY_DOWN, self.tui.keys.KEY_DOWN, " ", "q"])
        buffer = io.StringIO()
        with (
            mock.patch.object(self.tui, "_viewer_height", return_value=5),
            mock.patch.object(self.tui, "clear_screen"),
            mock.patch.object(self.tui.sys, "stdout", buffer),
        ):
            self.tui.viewer(text, "报告", reader=lambda: next(pressed))
        frames = buffer.getvalue()
        self.assertIn("1-5/60", frames)
        self.assertIn("3-7/60", frames)
        self.assertIn("8-12/60", frames)

    # -- the helpers behind the rows --------------------------------------
    def test_a_kind_the_table_does_not_carry_is_refused_without_running_anything(self):
        with mock.patch.object(self.tui.actions, "run") as run:
            status = self.tui.create_snapshot("everything", reader=lambda _p: "")
        run.assert_not_called()
        self.assertIn("未知的快照类型", status)

    def test_a_row_that_names_no_snapshot_is_refused_before_any_question(self):
        with mock.patch.object(self.tui, "confirm") as question:
            self.assertIn("这一行不是快照", self.tui.delete_snapshot(""))
            self.assertIn("这一行不是快照", self.tui.compare_snapshot(""))
            self.assertIn("这一行不是回收站里的快照", self.tui.restore_snapshot(""))
        question.assert_not_called()

    def test_a_delete_the_service_refuses_is_quoted_rather_than_reported_as_done(self):
        with (
            mock.patch.object(self.tui, "confirm", return_value=True),
            mock.patch.object(self.tui.actions, "run", return_value=(2, "error: 没有名为 x 的快照\n")),
        ):
            status = self.tui.delete_snapshot("x")
        self.assertIn("没有名为 x 的快照", status)

    def test_restoring_over_a_live_copy_offers_to_move_it_aside(self):
        refusal = (2, "error: 快照 june 已经在书里\n")
        with (
            mock.patch.object(self.tui, "confirm", return_value=True),
            mock.patch.object(
                self.tui.actions, "run", side_effect=[refusal, (0, "已恢复：/snapshots/june\n")]
            ) as run,
        ):
            status = self.tui.restore_snapshot("june")
        self.assertEqual(run.call_count, 2)
        self.assertTrue(run.call_args.kwargs["force"])
        self.assertIn("已恢复", status)

    def test_declining_to_move_the_live_copy_leaves_it_in_place(self):
        refusal = (2, "error: 快照 june 已经在书里\n")
        with (
            mock.patch.object(self.tui, "confirm", return_value=False),
            mock.patch.object(self.tui.actions, "run", return_value=refusal) as run,
        ):
            status = self.tui.restore_snapshot("june")
        self.assertEqual(run.call_count, 1)
        self.assertIn("已经在书里", status)

    def test_a_trash_that_cannot_be_emptied_is_quoted(self):
        with (
            mock.patch.object(self.tui, "confirm", return_value=True),
            mock.patch.object(self.tui.actions, "run", return_value=(2, "error: 回收站只读\n")),
        ):
            status = self.tui.empty_trash()
        self.assertIn("回收站只读", status)

    def test_the_viewer_falls_back_to_a_page_count_when_stdin_is_not_a_terminal(self):
        with mock.patch.object(self.tui.os, "get_terminal_size", side_effect=OSError("no tty")):
            self.assertEqual(self.tui._viewer_height(), 19)

    # -- the trash --------------------------------------------------------
    def test_the_trash_screen_lists_what_can_be_put_back(self):
        with mock.patch.object(self.rows_module.snapshots, "list_trash", return_value=TRASH):
            rows = self.tui.screen_rows(self.menu.SNAPSHOT_TRASH_SCREEN)
        self.assertEqual(rows[0][1], self.menu.SNAPSHOT_RESTORE_PREFIX + TRASH[0]["entry"])
        self.assertIn("2026-05-01-old", rows[0][2])
        self.assertEqual(rows[-2][1], self.menu.SNAPSHOT_EMPTY_TRASH_ACTION)

    def test_an_empty_trash_says_so_rather_than_looking_broken(self):
        with mock.patch.object(self.rows_module.snapshots, "list_trash", return_value=[]):
            rows = self.tui.screen_rows(self.menu.SNAPSHOT_TRASH_SCREEN)
        self.assertIn("回收站是空的", rows[0][2])
        self.assertEqual(rows[-2][1], self.menu.SNAPSHOT_EMPTY_TRASH_ACTION)

    def test_restoring_a_trashed_snapshot_passes_its_entry(self):
        with mock.patch.object(self.rows_module.snapshots, "list_trash", return_value=TRASH):
            code, _out = self.press("5", "3", "t", "1", "\x00", "0", "0", "0", "q")
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["snapshot-restore"])
        self.assertEqual(self.kwargs[0]["label"], TRASH[0]["entry"])

    def test_emptying_the_trash_asks_before_the_one_step_that_cannot_be_undone(self):
        with (
            mock.patch.object(self.rows_module.snapshots, "list_trash", return_value=TRASH),
            mock.patch.object(self.rows_module.snapshots, "list_snapshots", return_value=RECORDS),
        ):
            code, out = self.press("5", "3", "t", "x", "\x00", "0", "0", "0", "q", answers=["y"])
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["snapshot-empty-trash"])
        self.assertIn("不可撤销", out)

    def test_declining_to_empty_leaves_the_trash_as_it_was(self):
        with mock.patch.object(self.rows_module.snapshots, "list_trash", return_value=TRASH):
            code, out = self.press("5", "3", "t", "x", "\x00", "0", "0", "0", "q", answers=["n"])
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, [])
        self.assertIn("已取消", out)


if __name__ == "__main__":
    unittest.main()
