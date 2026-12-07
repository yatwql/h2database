#!/usr/bin/env python3
"""repair_boxes: move the edge that disagrees with the box's own walls, nothing else."""

from __future__ import annotations

import unittest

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


if __name__ == "__main__":
    unittest.main()
