#!/usr/bin/env python3
"""repair_boxes: move the edge that disagrees with the box's own walls, nothing else."""

from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()


class RepairTest(unittest.TestCase):
    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "repair_boxes")

    def test_a_long_bottom_edge_shrinks_first_when_the_walls_agree_with_the_top(self):
        drawn = ["┌───┐", "│   │", "└────┘"]
        fixed, changes, refused = self.mod.repair(drawn)[:3]
        self.assertEqual(fixed[2], "└───┘")
        self.assertEqual(fixed[0], drawn[0])
        self.assertEqual(changes, ["行 1：底边 6→5"])
        self.assertEqual(refused, [])

    def test_the_edge_that_disagrees_with_the_interior_moves(self):
        drawn = ["┌────┐", "│     │", "└──────┘"]
        fixed, _changes, _refused = self.mod.repair(drawn)[:3]
        self.assertEqual(fixed[2], "└────┘")

    def test_a_row_after_the_corner_is_never_eaten(self):
        drawn = ["┌────┐  │", "│    │  │", "└──────┘  │"]
        fixed = self.mod.repair(drawn)[0]
        self.assertTrue(fixed[2].endswith("┘  │"), fixed[2])

    def test_a_box_without_an_interior_wall_still_closes_on_its_content(self):
        drawn = ["┌──────┐", "│      ", "  └───────┘"]
        outcome = self.mod.repair(drawn)
        self.assertTrue(outcome is None or outcome[1] == [])

    def test_a_clean_drawing_has_nothing_to_do(self):
        self.assertIsNone(self.mod.repair(["┌──┐", "└──┘"]))

    def test_a_clean_box_holding_a_name_is_left_alone(self):
        self.assertIsNone(
            self.mod.repair(["┌──────────────┐", "│ ValueInteger │", "└──────────────┘"])
        )

    def test_a_column_inside_a_name_is_not_a_candidate(self):
        rows = ["│ ValueInteger", "│ ValueLong  │"]
        self.assertEqual(self.mod._cuts_word(rows, 11), 14)
        self.assertIsNone(self.mod._cuts_word(rows, 14))

    def test_an_edge_that_would_cut_a_name_moves_to_the_word_boundary(self):
        """The nearest column is inside `ValueInteger`; the edge goes after the whole name."""
        drawn = ["┌──────────┐", "│ ValueInteger", "│ ValueLong  │", "└─────────┘"]
        fixed, changes, _refused = self.mod.repair(drawn)[:3]
        self.assertEqual(fixed[0], "┌─────────────┐")
        self.assertEqual(fixed[3], "└─────────────┘")
        self.assertEqual(changes, ["行 1：顶边 12→15，底边 11→15"])

    def test_the_chosen_column_is_never_inside_a_name_on_any_row(self):
        """One row's name ends where another row's name is still running.

        The end of the first name is past the candidate column but inside the second
        name, so the longest end is not the safe one: the column offered has to clear
        every name in the box, not just the ones the candidate cut.
        """
        rows = ["│ ValueInt", "│       ExtendedName"]
        self.assertEqual(self.mod._cuts_word(rows, 5), 20)
        checked = 0
        for column in range(len(rows[0]) + 1):
            chosen = self.mod._cuts_word(rows, column)
            if chosen is None:
                continue
            checked += 1
            for row in rows:
                for found in self.mod.WORD_RUN.finditer(row):
                    self.assertFalse(found.start() < chosen < found.end(), (column, chosen, row))
        self.assertGreater(checked, 0)

    def test_a_refusal_carries_the_marker_the_count_looks_for(self):
        """No candidate outlives the fence's verdict: the note says so in one spelling."""
        drawn = ["┌────┐", "│ a  │", "└──────┘"]
        with mock.patch.object(self.mod, "_candidates", return_value=[]):
            _fixed, changes, refused = self.mod.repair(drawn)
        self.assertEqual(changes, [])
        self.assertEqual(refused, [f"行 1：{self.mod.REFUSED}"])

    def test_a_refused_box_beside_a_repaired_one_is_counted(self):
        """`--json`'s `refused` counts the notes `repair` wrote, not a second spelling."""
        with tempfile.TemporaryDirectory() as book:
            folder = os.path.join(book, "manuscript")
            os.makedirs(folder)
            with open(os.path.join(folder, "ch1-test.md"), "w", encoding="utf-8") as handle:
                handle.write("```text\n┌────┐\n│ a  │\n└──────┘\n```\n")

            def outcome(lines: list[str]):
                return list(lines), ["行 1：底边 6→5"], [f"行 2：{self.mod.REFUSED}"]

            buffer = io.StringIO()
            with mock.patch.object(self.mod, "repair", side_effect=outcome):
                with contextlib.redirect_stdout(buffer):
                    self.assertEqual(self.mod.main(["--root", book, "--json"]), 0)
            report = json.loads(buffer.getvalue())
        self.assertEqual(report["fences"], 1)
        self.assertEqual(report["refused"], 1, report)

    def test_a_fence_that_only_refuses_is_reported_and_left_alone(self):
        """Nothing to repair is not nothing to say: a refusal is a place to look.

        The fence used to be dropped before reporting, so a drawing whose repair the
        search could not find printed no row and `--json` counted no refusal.
        """
        with tempfile.TemporaryDirectory() as book:
            folder = os.path.join(book, "manuscript")
            os.makedirs(folder)
            path = os.path.join(folder, "ch1-test.md")
            original = "```text\n┌────┐\n│ a  │\n└──────┘\n```\n"
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(original)

            def outcome(lines: list[str]):
                return list(lines), [], [f"行 {n}：{self.mod.REFUSED}" for n in (1, 3)]

            buffer = io.StringIO()
            with mock.patch.object(self.mod, "repair", side_effect=outcome):
                with contextlib.redirect_stdout(buffer):
                    self.assertEqual(self.mod.main(["--root", book, "--json", "--apply"]), 0)
            report = json.loads(buffer.getvalue())
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), original, "a refusal is not an edit")
        self.assertEqual(report["fences"], 0, report)
        self.assertEqual(report["files_written"], 0, report)
        self.assertEqual(report["refused"], 2, "a place, not a fence")
        self.assertEqual(len(report["report"]), 1, report)


if __name__ == "__main__":
    unittest.main()
