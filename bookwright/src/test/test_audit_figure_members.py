#!/usr/bin/env python3
"""The audit that asks whether a drawing's names exist in the source tree.

One case per shape that matters: a name the tree never spells is reported, a name it does
spell is not, and a conceptual drawing (no calls, no dotted members) is not accused of
anything. Whether a figure is *faithful* is `audit/figure_facts.py`'s question and needs a
provenance range; this one needs nothing but the tree.
"""

from __future__ import annotations

import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


class FigureNamesTest(unittest.TestCase):
    def setUp(self):
        from audit import figure_members

        self.mod = figure_members

    def test_a_call_is_a_claim_the_tree_must_satisfy(self):
        names = self.mod.figure_names(["│  store()  │", "│  flushAll()  │"])
        self.assertIn("store", names)
        self.assertIn("flushAll", names)

    def test_a_dotted_member_names_both_sides(self):
        names = self.mod.figure_names(["MVStore.moveRoot()"])
        self.assertIn("MVStore", names)
        self.assertIn("moveRoot", names)

    def test_a_drawing_without_api_shapes_accuses_nobody(self):
        names = self.mod.figure_names(["┌──────┐", "│ YES  │", "└──────┘", "COW + Derby"])
        self.assertEqual(names, set())

    def test_statement_rows_are_not_read_as_drawing(self):
        names = self.mod.figure_names(["<!-- 源：A.java:1-2 -->", "│  draw()  │"])
        self.assertNotIn("源", names)


class SourceNamesTest(unittest.TestCase):
    def test_the_vocabulary_comes_from_what_the_tree_spells(self):
        from audit import figure_members

        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "Widget.java")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("class Widget { void spin() { calls(); } }\n")
            names = figure_members.source_names([root])
        self.assertIn("Widget", names)
        self.assertIn("spin", names)
        self.assertIn("calls", names)

    def test_a_name_the_tree_never_spells_stays_absent(self):
        from audit import figure_members

        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "Widget.java")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("class Widget {}\n")
            names = figure_members.source_names([root])
        self.assertNotIn("acquireFileLock", names)


if __name__ == "__main__":
    unittest.main()
