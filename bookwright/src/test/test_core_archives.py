#!/usr/bin/env python3
"""The archive manager: what a dated copy holds, and what deleting one does.

Two verbs, and the second one must be reversible by hand: the dated directories are a
safety net, so a delete moves them into `.trash/` rather than removing them.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


TAGS = ("layer:core", "tier:fast")


def _book_tree(root: str, dates: dict[str, dict[str, int]]) -> str:
    """A fake archive directory: {date: {kind: files}} -> <root>/archives/<slug>."""
    slug = os.path.join(root, "archives", "a-book")
    for date, kinds in dates.items():
        for kind, files in kinds.items():
            folder = os.path.join(slug, date, kind)
            os.makedirs(folder, exist_ok=True)
            for index in range(files):
                with open(os.path.join(folder, f"f{index}.md"), "w", encoding="utf-8") as fh:
                    fh.write("x" * 10)
    return slug


class HoldsTextTest(unittest.TestCase):
    def setUp(self):
        self.archives = _import()

    def test_the_words_name_what_a_copy_contains(self):
        self.assertEqual(self.archives.holds_text(["manuscript"]), "手稿")
        self.assertEqual(self.archives.holds_text(["dist", "manuscript"]), "产物 + 手稿")
        self.assertEqual(self.archives.holds_text([]), "（空）")


class ListTest(unittest.TestCase):
    def setUp(self):
        self.archives = _import()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.slug = _book_tree(self.tmp.name, {"2026-12-01": {"manuscript": 2, "dist": 1}})
        patcher = mock.patch.object(self.archives._archive, "root", return_value=self.slug)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_dated_copy_is_listed_with_its_contents_and_size(self):
        records = self.archives.list_archives()
        self.assertEqual([record["date"] for record in records], ["2026-12-01"])
        self.assertEqual(records[0]["kinds"], ["dist", "manuscript"])
        self.assertEqual(records[0]["files"], 3)
        self.assertEqual(records[0]["bytes"], 30)

    def test_the_trash_is_not_a_dated_copy(self):
        os.makedirs(os.path.join(self.slug, ".trash", "2026-11-01-120000"), exist_ok=True)
        self.assertEqual([record["date"] for record in self.archives.list_archives()], ["2026-12-01"])


class DeleteTest(unittest.TestCase):
    def setUp(self):
        self.archives = _import()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.slug = _book_tree(self.tmp.name, {"2026-12-01": {"manuscript": 1}})
        for name, value in (("root", self.slug), ("trash_root", os.path.join(self.slug, ".trash"))):
            patcher = mock.patch.object(self.archives._archive, name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_deleting_moves_the_date_into_the_trash_instead_of_removing_it(self):
        record = self.archives.delete("2026-12-01")
        self.assertFalse(os.path.isdir(os.path.join(self.slug, "2026-12-01")))
        self.assertTrue(os.path.isdir(record["moved_to"]))
        self.assertTrue(os.path.isfile(os.path.join(record["moved_to"], "manuscript", "f0.md")))
        self.assertEqual(record["remaining"], 0)

    def test_a_date_that_is_not_there_is_an_error_not_a_silent_no_op(self):
        with self.assertRaises(self.archives.ArchiveError):
            self.archives.delete("2020-01-01")

    def test_no_date_says_what_to_pass(self):
        with self.assertRaises(self.archives.ArchiveError) as caught:
            self.archives.delete("")
        self.assertIn("日期", str(caught.exception))


class TrashTest(unittest.TestCase):
    """A deleted copy waits in `.trash`; restoring puts it back on its own date."""

    def setUp(self):
        self.archives = _import()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.slug = _book_tree(self.tmp.name, {"2026-12-01": {"manuscript": 1}})
        for name, value in (("root", self.slug), ("trash_root", os.path.join(self.slug, ".trash"))):
            patcher = mock.patch.object(self.archives._archive, name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_a_deleted_copy_shows_up_in_the_trash_list(self):
        self.archives.delete("2026-12-01")
        records = self.archives.trash()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["date"], "2026-12-01")

    def test_restoring_puts_it_back_under_its_date(self):
        entry = os.path.basename(self.archives.delete("2026-12-01")["moved_to"])
        record = self.archives.restore(entry)
        self.assertEqual(record["date"], "2026-12-01")
        self.assertTrue(os.path.isdir(os.path.join(self.slug, "2026-12-01")))
        self.assertEqual(self.archives.trash(), [])

    def test_restoring_over_a_date_that_is_there_again_is_refused(self):
        entry = os.path.basename(self.archives.delete("2026-12-01")["moved_to"])
        _book_tree(self.tmp.name, {"2026-12-01": {"dist": 1}})
        with self.assertRaises(self.archives.ArchiveError):
            self.archives.restore(entry)

    def test_emptying_is_the_one_step_that_removes_for_good(self):
        self.archives.delete("2026-12-01")
        gone = self.archives.empty_trash()
        self.assertEqual(len(gone), 1)
        self.assertEqual(self.archives.trash(), [])
        self.assertFalse(os.path.isdir(os.path.join(self.slug, ".trash", gone[0])))


def _import():
    return __import__("core.archives", fromlist=["x"])


if __name__ == "__main__":
    unittest.main()
