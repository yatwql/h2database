#!/usr/bin/env python3
"""The three questions the tier chooser asks about a change set."""

from __future__ import annotations

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


TAGS = ("layer:lib", "tier:fast")

CHANGES = __import__("lib._changes", fromlist=["x"])


def completed(stdout: str, code: int = 0):
    found = mock.Mock()
    found.returncode = code
    found.stdout = stdout
    return found


class RepoRootTest(unittest.TestCase):
    def test_the_checkout_is_one_level_above_the_tree(self):
        root = CHANGES.repo_root()
        self.assertTrue(root)
        self.assertFalse(root.rstrip(os.sep).endswith("src"))


class ReaderTest(unittest.TestCase):
    def test_the_index_is_read_and_blank_lines_dropped(self):
        with mock.patch.object(CHANGES.subprocess, "run", return_value=completed("a.py\n\nb.py\n")):
            self.assertEqual(CHANGES.staged_files(), ["a.py", "b.py"])

    def test_a_failed_git_call_yields_no_paths(self):
        with mock.patch.object(CHANGES.subprocess, "run", return_value=completed("", code=1)):
            self.assertEqual(CHANGES.staged_files(), [])
            self.assertEqual(CHANGES.pushed_files(), [])

    def test_a_missing_git_binary_yields_no_paths(self):
        with mock.patch.object(CHANGES.subprocess, "run", side_effect=OSError("no git")):
            self.assertEqual(CHANGES.staged_files(), [])
            self.assertEqual(CHANGES.pushed_files(), [])
            self.assertEqual(CHANGES.changed_files(), [])

    def test_the_working_tree_merges_tracked_and_untracked(self):
        with mock.patch.object(
            CHANGES.subprocess,
            "run",
            side_effect=[completed("b.py\n"), completed("a.py\nb.py\n")],
        ):
            self.assertEqual(CHANGES.changed_files(), ["a.py", "b.py"])

    def test_the_push_range_is_sorted_and_stripped(self):
        with mock.patch.object(CHANGES.subprocess, "run", return_value=completed(" b.py \na.py\n")):
            self.assertEqual(CHANGES.pushed_files(), ["a.py", "b.py"])


if __name__ == "__main__":
    unittest.main()
