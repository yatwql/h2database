#!/usr/bin/env python3
"""One commit, one domain: the staged paths decide, and nothing else is read."""

from __future__ import annotations

import importlib
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TAGS = ("layer:core", "tier:fast")

DOMAIN = importlib.import_module("core.commit_domain")


class DomainOfTest(unittest.TestCase):
    def test_the_code_test_config_and_docs_are_four_domains(self):
        self.assertEqual(DOMAIN.domain_of("bookwright/src/python/make.py"), "工具链代码")
        self.assertEqual(DOMAIN.domain_of("bookwright/src/test/test_make.py"), "工具链测试")
        self.assertEqual(DOMAIN.domain_of("bookwright/data/config/base.json"), "工具链配置")
        self.assertEqual(DOMAIN.domain_of("bookwright/docs/managements/testplan.md"), "工具链文档")

    def test_the_config_defaults_are_configuration_not_code(self):
        """They ship as a new book's starting values, so a change to them lands in config."""
        self.assertEqual(
            DOMAIN.domain_of("bookwright/src/python/lib/_defaults/style.json"), "工具链配置"
        )

    def test_a_frozen_snapshot_belongs_to_the_book(self):
        """A snapshot is one book's frozen history, not toolchain state."""
        self.assertEqual(
            DOMAIN.domain_of("bookwright/data/snapshots/x/2026-12-12/manifest.json"), "书籍"
        )

    def test_a_book_is_its_own_domain(self):
        self.assertEqual(DOMAIN.domain_of("bookwright/books/x/manuscript/ch1.md"), "书籍")
        self.assertEqual(DOMAIN.domain_of("bookwright/books/x/baselines/claims.json"), "书籍")

    def test_an_unknown_path_is_named_rather_than_guessed(self):
        self.assertEqual(DOMAIN.domain_of("bookwright/somewhere/odd.txt"), "其他")


class ProblemsTest(unittest.TestCase):
    def test_one_domain_is_no_problem(self):
        self.assertEqual(DOMAIN.problems(["bookwright/src/python/make.py"]), [])

    def test_two_domains_are_refused_with_the_files_named(self):
        found = DOMAIN.problems(
            ["bookwright/src/python/make.py", "bookwright/books/x/manuscript/ch1.md"]
        )
        self.assertEqual(len(found), 3)
        self.assertIn("2 个域", found[0])

    def test_the_changelog_and_folder_map_ride_with_any_domain(self):
        paths = [
            "bookwright/src/python/make.py",
            "bookwright/docs/managements/changelog.md",
            "bookwright/docs/managements/folder.md",
        ]
        self.assertEqual(DOMAIN.problems(paths), [])

    def test_nothing_staged_is_no_problem(self):
        self.assertEqual(DOMAIN.problems([]), [])


if __name__ == "__main__":
    unittest.main()
