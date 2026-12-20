#!/usr/bin/env python3
"""One commit, one domain: the staged paths decide, and nothing else is read."""

from __future__ import annotations

import importlib
import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TAGS = ("layer:core", "tier:fast")

DOMAIN = importlib.import_module("core.commit_domain")


class DomainOfTest(unittest.TestCase):
    def test_the_code_test_config_and_docs_are_four_domains(self):
        self.assertEqual(DOMAIN.domain_of("bookwright/src/python/make.py"), "工具链代码")
        self.assertEqual(DOMAIN.domain_of("bookwright/src/test/test_make.py"), "工具链测试")
        self.assertEqual(DOMAIN.domain_of("bookwright/data/config/base.json"), "工具链配置")
        self.assertEqual(DOMAIN.domain_of("bookwright/docs/managements/testplan.md"), "工具链文档")

    def test_tree_language_template_and_config_are_configuration(self):
        for path in (
            "bookwright/data/config/style.json",
            "bookwright/data/language/zh.json",
            "bookwright/data/templates/templates.toml",
        ):
            self.assertEqual(DOMAIN.domain_of(path), "工具链配置", path)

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


class StagedTest(unittest.TestCase):
    """`staged` is the only reader of git's staged list, and git may say no."""

    def test_staged_returns_the_non_blank_lines_git_reports(self):
        result = SimpleNamespace(returncode=0, stdout="bookwright/a.py\n\nbookwright/b.md\n")
        with mock.patch.object(DOMAIN.subprocess, "run", return_value=result) as run:
            self.assertEqual(DOMAIN.staged("repo"), ["bookwright/a.py", "bookwright/b.md"])
        self.assertIn("-C", run.call_args.args[0])

    def test_a_failing_git_command_yields_no_staged_paths(self):
        result = SimpleNamespace(returncode=128, stdout="")
        with mock.patch.object(DOMAIN.subprocess, "run", return_value=result):
            self.assertEqual(DOMAIN.staged(), [])


class CliTest(unittest.TestCase):
    """The hook calls `main`, so its two exits are what a commit sees."""

    def test_a_single_domain_lists_and_exits_zero(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = DOMAIN.main(["--list", "--paths", "bookwright/src/python/make.py"])
        self.assertEqual(code, 0)
        self.assertIn("工具链代码", buffer.getvalue())

    def test_two_domains_exit_non_zero_when_checking(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = DOMAIN.main(
                ["--check", "--paths", "bookwright/src/python/make.py", "bookwright/books/x/a.md"]
            )
        self.assertEqual(code, 1)
        self.assertIn("2 个域", buffer.getvalue())

    def test_two_domains_without_check_only_report(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                DOMAIN.main(["--paths", "bookwright/src/python/make.py", "bookwright/docs/x.md"]),
                0,
            )


if __name__ == "__main__":
    unittest.main()
