#!/usr/bin/env python3
"""What counts as a formatter's diff rather than a decision: whitespace, or Python syntax."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


TAGS = ("layer:lib", "tier:fast")

CHURN = __import__("lib._churn", fromlist=["x"])


def completed(stdout: str, code: int = 0):
    found = mock.Mock()
    found.returncode = code
    found.stdout = stdout
    return found


class SameSyntaxTest(unittest.TestCase):
    def test_a_reflowed_call_is_the_same_code(self):
        before = 'call(one, two)\n'
        after = 'call(\n    one,\n    two,\n)\n'
        self.assertTrue(CHURN.same_syntax(before, after))

    def test_a_normalised_quote_is_the_same_code(self):
        self.assertTrue(CHURN.same_syntax("x = 'a'\n", 'x = "a"\n'))

    def test_an_edited_comparison_is_not(self):
        self.assertFalse(CHURN.same_syntax("if x < 150:\n    pass\n", "if x < 185:\n    pass\n"))

    def test_a_syntax_error_is_not_churn(self):
        self.assertFalse(CHURN.same_syntax("def broken(:\n", "def broken(:\n"))


class GitReadingTest(unittest.TestCase):
    """The two readings: changed paths, and the staged text of one of them."""

    def test_changed_paths_are_read_and_blank_lines_dropped(self):
        with mock.patch.object(CHURN.subprocess, "run", return_value=completed("a.py\n\nb.md\n")):
            self.assertEqual(CHURN._git_lines("/repo"), {"a.py", "b.md"})

    def test_a_missing_git_binary_yields_no_paths(self):
        with mock.patch.object(CHURN.subprocess, "run", side_effect=OSError("no git")):
            self.assertEqual(CHURN._git_lines("/repo"), set())

    def test_the_staged_text_comes_back_when_git_can_read_it(self):
        with mock.patch.object(CHURN.subprocess, "run", return_value=completed("x = 1\n")):
            self.assertEqual(CHURN._index_text("/repo", "a.py"), "x = 1\n")

    def test_a_path_git_cannot_read_gives_no_text(self):
        with mock.patch.object(CHURN.subprocess, "run", return_value=completed("", code=128)):
            self.assertEqual(CHURN._index_text("/repo", "new.py"), "")


class ChurnFilesTest(unittest.TestCase):
    def _tree(self, name: str, text: str) -> str:
        root = tempfile.mkdtemp()
        with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
            fh.write(text)
        return root

    def _diff_output(self, _cwd: str, *args: str) -> set[str]:
        return {"a.py"} if "-w" not in args else set()

    def test_a_whitespace_only_diff_is_named(self):
        root = self._tree("a.py", "x = 1\n")
        with (
            mock.patch.object(CHURN, "_git_lines", side_effect=self._diff_output),
            mock.patch.object(CHURN, "_index_text", return_value="x = 1\n"),
        ):
            self.assertEqual(CHURN.churn_files(root), ["a.py"])

    def test_a_quote_normalising_formatter_is_named_too(self):
        root = self._tree("a.py", 'x = "a"\ny = "b"\n')
        with (
            mock.patch.object(CHURN, "_git_lines", return_value={"a.py"}),
            mock.patch.object(CHURN, "_index_text", return_value="x = 'a'\ny = 'b'\n"),
        ):
            self.assertEqual(CHURN.churn_files(root), ["a.py"])

    def test_a_real_edit_is_not_named(self):
        root = self._tree("a.py", "x = 185\n")
        with (
            mock.patch.object(CHURN, "_git_lines", return_value={"a.py"}),
            mock.patch.object(CHURN, "_index_text", return_value="x = 150\n"),
        ):
            self.assertEqual(CHURN.churn_files(root), [])

    def test_a_path_that_escapes_the_checkout_is_not_read(self):
        self.assertFalse(CHURN._rewritten("../a.py", tempfile.mkdtemp()))

    def test_a_file_that_is_gone_is_not_churn(self):
        self.assertFalse(CHURN._rewritten("a.py", tempfile.mkdtemp()))

    def test_a_new_python_file_is_not_churn(self):
        root = self._tree("a.py", "x = 1\n")
        with (
            mock.patch.object(CHURN, "_git_lines", return_value={"a.py"}),
            mock.patch.object(CHURN, "_index_text", return_value=""),
        ):
            self.assertEqual(CHURN.churn_files(root), [])

    def test_a_markdown_reflow_stays_on_the_whitespace_rule(self):
        root = self._tree("a.md", "# one\n\ntext\n")
        with (
            mock.patch.object(
                CHURN, "_git_lines", side_effect=lambda _cwd, *a: {"a.md"} if "-w" not in a else set()
            ),
            mock.patch.object(CHURN, "_index_text", return_value="# one\n\ntext\n"),
        ):
            self.assertEqual(CHURN.churn_files(root), ["a.md"])


if __name__ == "__main__":
    unittest.main()
