#!/usr/bin/env python3
"""The archive screen's rows and the three keys it adds.

Rows only, so the tests are about what a row says and what a key does with it — the
deleting itself is `core/archives.py`, and the colours are the channel's.
"""

from __future__ import annotations

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


TAGS = ("layer:app", "tier:fast")

RECORDS = [
    {
        "date": "2026-12-01",
        "kinds": ["dist", "manuscript"],
        "files": 3,
        "bytes": 3 * 1048576,
        "retention_days": 45,
    },
    {"date": "2026-12-02", "kinds": [], "files": 0, "bytes": 0, "retention_days": 45},
]
TRASH = [{"entry": "2026-12-01-20261202-101010", "date": "2026-12-01", "files": 3, "bytes": 1}]


class RowsTest(unittest.TestCase):
    def setUp(self):
        self.rows = __import__("app.tui_archives", fromlist=["x"])
        self.menu = __import__("core.menu", fromlist=["x"])

    def test_one_row_per_dated_copy_names_what_it_holds_and_how_big(self):
        with mock.patch.object(self.rows.archives, "list_archives", return_value=RECORDS), mock.patch.object(
            self.rows.archives, "trash", return_value=[]
        ):
            rows = self.rows.archive_rows()
        self.assertEqual(rows[0][0], "1")
        self.assertEqual(rows[0][1], self.menu.ARCHIVE_DELETE_PREFIX + "2026-12-01")
        self.assertIn("产物 + 手稿", rows[0][2])
        self.assertIn("3.0 MB", rows[0][2])
        self.assertIn("（空）", rows[1][2])
        self.assertEqual(rows[-1][1], self.menu.BACK_ACTION)

    def test_the_trash_row_counts_what_waits_there(self):
        with mock.patch.object(self.rows.archives, "list_archives", return_value=RECORDS), mock.patch.object(
            self.rows.archives, "trash", return_value=TRASH
        ):
            rows = self.rows.archive_rows()
        trash = next(row for row in rows if row[0] == "t")
        self.assertIn("现在 1 份", trash[2])
        self.assertEqual(trash[1], self.menu.OPEN_PREFIX + self.menu.ARCHIVE_TRASH_SCREEN)

    def test_an_unreadable_archive_tree_is_a_row_not_a_crash(self):
        with mock.patch.object(self.rows.archives, "list_archives", side_effect=OSError("权限不足")):
            rows = self.rows.archive_rows()
        self.assertIn("读不出归档", rows[0][2])

    def test_an_empty_book_says_so(self):
        with mock.patch.object(self.rows.archives, "list_archives", return_value=[]), mock.patch.object(
            self.rows.archives, "trash", return_value=[]
        ):
            rows = self.rows.archive_rows()
        self.assertIn("还没有归档副本", " ".join(row[2] for row in rows))

    def test_the_trash_screen_lists_entries_and_says_when_it_is_empty(self):
        with mock.patch.object(self.rows.archives, "trash", return_value=TRASH):
            rows = self.rows.trash_rows()
        self.assertEqual(rows[0][1], self.menu.ARCHIVE_RESTORE_PREFIX + TRASH[0]["entry"])
        self.assertIn("恢复 2026-12-01", rows[0][2])
        with mock.patch.object(self.rows.archives, "trash", return_value=[]):
            self.assertIn("回收站是空的", " ".join(row[2] for row in self.rows.trash_rows()))
        with mock.patch.object(self.rows.archives, "trash", side_effect=OSError("坏")):
            self.assertIn("读不出回收站", self.rows.trash_rows()[0][2])

    def test_a_row_that_is_not_a_copy_yields_no_key(self):
        rows = [("1", self.menu.BACK_ACTION, "返回")]
        self.assertEqual(self.rows.delete_row(rows, 0), "")
        self.assertEqual(self.rows.restore_row([], 0), "")
        self.assertEqual(self.rows.delete_row([], 5), "")


class KeysTest(unittest.TestCase):
    def setUp(self):
        self.rows = __import__("app.tui_archives", fromlist=["x"])
        self.menu = __import__("core.menu", fromlist=["x"])
        self.paint = mock.Mock(side_effect=lambda code, text: f"{code}:{text}")

    def row(self, date="2026-12-01"):
        return [("1", self.menu.ARCHIVE_DELETE_PREFIX + date, "x")]

    def test_delete_asks_first_and_runs_the_action(self):
        run = mock.Mock(return_value=(0, "已移进\n"))
        with mock.patch.object(self.rows, "delete_row", return_value="2026-12-01"):
            out = self.rows.delete([], 0, lambda _q: True, self.paint, run)
        run.assert_called_once_with("archive-delete", date="2026-12-01")
        self.assertEqual(out, "0:已移进")

    def test_declining_delete_runs_nothing(self):
        run = mock.Mock()
        with mock.patch.object(self.rows, "delete_row", return_value="2026-12-01"):
            out = self.rows.delete([], 0, lambda _q: False, self.paint, run)
        run.assert_not_called()
        self.assertIn("未改动", out)

    def test_a_row_without_a_date_is_refused(self):
        out = self.rows.delete([("1", "x", "y")], 0, lambda _q: True, self.paint, mock.Mock())
        self.assertTrue(out.startswith("2:"))

    def test_restore_runs_the_restore_action(self):
        run = mock.Mock(return_value=(0, "已恢复\n"))
        with mock.patch.object(self.rows, "restore_row", return_value="2026-12-01-20261202-101010"):
            out = self.rows.restore([], 0, self.paint, run)
        run.assert_called_once_with("archive-restore", date="2026-12-01-20261202-101010")
        self.assertEqual(out, "0:已恢复")

    def test_restore_on_a_row_that_is_not_a_copy_is_refused(self):
        out = self.rows.restore([], 0, self.paint, mock.Mock())
        self.assertTrue(out.startswith("2:"))

    def test_empty_trash_asks_before_removing_for_good(self):
        run = mock.Mock(return_value=(0, "已清空\n"))
        self.assertEqual(self.rows.empty_trash(lambda _q: True, self.paint, run), "0:已清空")
        run.assert_called_once_with("archive-empty-trash")
        run.reset_mock()
        out = self.rows.empty_trash(lambda _q: False, self.paint, run)
        run.assert_not_called()
        self.assertIn("未改动", out)


if __name__ == "__main__":
    unittest.main()
