#!/usr/bin/env python3
"""Book layout: a book's directory holds what its own `[paths]` declares."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT

BOOK_TOML = """\
[paths]
manuscript = "manuscript"
dist = "dist"
tmp = "tmp"
state = "state"
srcref = "srcref"
cache = "cache"
baselines = "baselines"
book = "meta"
docs = "../../docs"
library = ".."
"""


class BookLayoutTest(unittest.TestCase):
    def setUp(self):
        self.layout = _fixture.load_module(BOOK_ROOT, "book_layout")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "books", "demo")
        os.makedirs(os.path.join(self.root, "meta"))
        with open(os.path.join(self.root, "meta", "book.toml"), "w", encoding="utf-8") as fh:
            fh.write(BOOK_TOML)
        for name in ("manuscript", "dist", "baselines"):
            os.makedirs(os.path.join(self.root, name))

    def test_allowed_entries_come_from_the_book_paths(self):
        allowed = self.layout.allowed_entries(self.root)
        self.assertIn("manuscript", allowed)
        self.assertIn("meta", allowed)
        self.assertNotIn("docs", allowed)  # declared, but outside the book root
        self.assertNotIn("library", allowed)  # the container is not the book's

    def test_a_declared_book_reports_no_stray_entry(self):
        self.assertEqual(self.layout.stray_entries(self.root), [])

    def test_a_log_directory_inside_the_book_is_stray(self):
        os.makedirs(os.path.join(self.root, "logs"))
        self.assertEqual(self.layout.stray_entries(self.root), ["logs"])

    def test_a_stray_file_is_reported_too(self):
        with open(os.path.join(self.root, "notes.txt"), "w", encoding="utf-8") as fh:
            fh.write("x")
        self.assertEqual(self.layout.stray_entries(self.root), ["notes.txt"])

    def test_main_is_red_and_names_the_entry(self):
        out = StringIO()
        with mock.patch.object(self.layout, "book_roots", return_value=[self.root]):
            with redirect_stdout(out):
                self.assertEqual(self.layout.main([]), 0)
            os.makedirs(os.path.join(self.root, "logs"))
            with redirect_stdout(StringIO()) as red:
                code = self.layout.main([])
        self.assertEqual(code, 1)
        self.assertIn("每本书的顶层条目", out.getvalue())
        self.assertIn("logs", red.getvalue())

    def test_json_reports_one_problem_per_book(self):
        os.makedirs(os.path.join(self.root, "logs"))
        out = StringIO()
        with mock.patch.object(self.layout, "book_roots", return_value=[self.root]):
            with redirect_stdout(out):
                code = self.layout.main(["--json"])
        payload = json.loads(out.getvalue())
        self.assertEqual(code, 1)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["books"][0]["stray"], ["logs"])


class FallbackTest(BookLayoutTest):
    """A tree that is not a container still holds one book, and an unreadable one holds none."""

    def test_a_flat_tree_falls_back_to_the_book_in_force(self):
        with mock.patch.object(self.layout._books, "container_books", return_value=[]):
            roots = self.layout.book_roots()
        self.assertEqual(len(roots), 1)

    def test_an_unreadable_book_config_still_licenses_meta(self):
        broken = os.path.join(self.tmp.name, "books", "broken")
        os.makedirs(os.path.join(broken, "meta"))
        with open(os.path.join(broken, "meta", "book.toml"), "w", encoding="utf-8") as fh:
            fh.write("this is not toml = = =")
        self.assertEqual(self.layout.allowed_entries(broken), {"meta"})

    def test_a_root_that_cannot_be_listed_has_no_strays(self):
        self.assertEqual(self.layout.stray_entries(os.path.join(self.tmp.name, "nope")), [])


if __name__ == "__main__":
    unittest.main()
