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
        self.assertEqual(
            [record["date"] for record in self.archives.list_archives()], ["2026-12-01"]
        )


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



class PathsAndPolicyTest(unittest.TestCase):
    """The pieces `core/archives.py` stands on: policy, slug, the directory walk."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = __import__("lib._archive", fromlist=["x"])

    def test_policy_falls_back_when_the_value_is_not_a_number(self):
        config = mock.Mock(POLICY={"archive": {"retention_days": "many", "dir": ""}})
        with mock.patch.object(self.mod, "_config", config):
            policy = self.mod.settings()
        self.assertEqual(policy["retention_days"], 45)
        self.assertEqual(policy["dir"], "data/archive")

    def test_policy_cannot_ask_for_zero_days(self):
        config = mock.Mock(POLICY={"archive": {"retention_days": 0}})
        with mock.patch.object(self.mod, "_config", config):
            self.assertEqual(self.mod.settings()["retention_days"], 1)

    def test_the_slug_carries_the_edition_only_when_one_is_selected(self):
        config = mock.Mock(MERGED_NAME="a-book", TITLE="A", current=mock.Mock(return_value=mock.Mock(edition="")))
        with mock.patch.object(self.mod, "_config", config):
            self.assertEqual(self.mod.book_slug(), "a-book")
        config.current = mock.Mock(return_value=mock.Mock(edition="v2"))
        with mock.patch.object(self.mod, "_config", config):
            self.assertEqual(self.mod.book_slug(), "a-book-v2")

    def test_the_slug_falls_back_to_the_title_then_to_a_name(self):
        for merged, title, expected in (("", "A Book", "A-Book"), ("", "", "book")):
            config = mock.Mock(MERGED_NAME=merged, TITLE=title, current=mock.Mock(return_value=mock.Mock(edition="")))
            with mock.patch.object(self.mod, "_config", config):
                self.assertEqual(self.mod.book_slug(), expected)

    def test_root_and_trash_root_sit_beside_each_other(self):
        config = mock.Mock(archive_dir=lambda: "/a")
        with mock.patch.object(self.mod, "_config", config), mock.patch.object(
            self.mod, "book_slug", return_value="b"
        ):
            self.assertEqual(self.mod.root(), os.path.join("/a", "b"))
            self.assertEqual(self.mod.trash_root(), os.path.join("/a", "b", ".trash"))
        self.assertEqual(self.mod.root("/x"), "/x")

    def test_the_walk_skips_the_trash_and_names_that_are_not_dates(self):
        book = os.path.join(self.tmp.name, "b")
        for name in ("2026-12-01", ".trash", "notes", "2026-12-02"):
            os.makedirs(os.path.join(book, name))
        self.assertEqual([day.strftime("%Y-%m-%d") for day, _p in self.mod.date_dirs(book)], ["2026-12-01", "2026-12-02"])
        self.assertEqual(self.mod.date_dirs(os.path.join(self.tmp.name, "gone")), [])

    def test_an_unreadable_directory_has_no_entries(self):
        with mock.patch("os.listdir", side_effect=OSError("nope")):
            self.assertEqual(self.mod.entries("/nowhere"), [])
            self.assertEqual(self.mod.trash_entries("/nowhere"), [])

    def test_find_is_exact_and_never_guesses(self):
        book = os.path.join(self.tmp.name, "b")
        os.makedirs(os.path.join(book, "2026-12-01", "manuscript"))
        with mock.patch.object(self.mod, "root", return_value=book):
            self.assertIsNotNone(self.mod.find("2026-12-01"))
            self.assertIsNone(self.mod.find("2026-12"))

    def test_a_file_that_vanishes_mid_walk_does_not_break_the_listing(self):
        book = os.path.join(self.tmp.name, "b")
        os.makedirs(os.path.join(book, "2026-12-01", "dist"))
        open(os.path.join(book, "2026-12-01", "dist", "a.md"), "w").close()
        with mock.patch("os.path.getsize", side_effect=OSError("gone")):
            files, size = self.mod._size(os.path.join(book, "2026-12-01"))
        self.assertEqual((files, size), (0, 0))


class RefusalTest(unittest.TestCase):
    """A delete or restore that would touch something else is refused, not guessed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = __import__("lib._archive", fromlist=["x"])
        self.book = os.path.join(self.tmp.name, "b")
        os.makedirs(os.path.join(self.book, "2026-12-01", "dist"))
        for name, value in (("root", self.book), ("trash_root", os.path.join(self.book, ".trash"))):
            patcher = mock.patch.object(self.mod, name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_an_unknown_date_is_refused(self):
        with self.assertRaises(FileNotFoundError):
            self.mod.to_trash("2020-01-01")

    def test_restoring_an_entry_that_is_not_there_is_refused(self):
        with self.assertRaises(FileNotFoundError):
            self.mod.restore("2026-12-01-20260101-000000")

    def test_emptying_refuses_a_path_outside_the_trash(self):
        stray = self.mod.trash_entries()
        self.assertEqual(stray, [])
        with mock.patch.object(
            self.mod, "trash_entries", return_value=[{"entry": "x", "path": os.path.join(self.tmp.name, "elsewhere")}]
        ):
            with self.assertRaises(ValueError):
                self.mod.empty_trash()

class ServiceErrorsTest(unittest.TestCase):
    """The service turns the filesystem's refusals into sentences an operator can act on."""

    def setUp(self):
        self.archives = _import()

    def test_a_move_that_fails_is_reported_not_swallowed(self):
        with mock.patch.object(self.archives._archive, "to_trash", side_effect=OSError("只读文件系统")):
            with self.assertRaises(self.archives.ArchiveError) as caught:
                self.archives.delete("2026-12-01")
        self.assertIn("只读", str(caught.exception))

    def test_restoring_without_a_name_says_what_to_pass(self):
        with self.assertRaises(self.archives.ArchiveError) as caught:
            self.archives.restore("")
        self.assertIn("目录名", str(caught.exception))

    def test_restoring_something_that_is_not_in_the_trash_is_reported(self):
        with mock.patch.object(self.archives._archive, "restore", side_effect=FileNotFoundError("x")):
            with self.assertRaises(self.archives.ArchiveError) as caught:
                self.archives.restore("2026-12-01-20260101-000000")
        self.assertIn("没有", str(caught.exception))

    def test_a_restore_that_cannot_move_is_reported(self):
        with mock.patch.object(self.archives._archive, "restore", side_effect=OSError("权限不足")):
            with self.assertRaises(self.archives.ArchiveError):
                self.archives.restore("2026-12-01-20260101-000000")

    def test_emptying_turns_a_refusal_into_an_error(self):
        with mock.patch.object(self.archives._archive, "empty_trash", side_effect=ValueError("越界")):
            with self.assertRaises(self.archives.ArchiveError) as caught:
                self.archives.empty_trash()
        self.assertIn("越界", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
