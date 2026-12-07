#!/usr/bin/env python3
"""boxgraph: which boxes a drawing opens, and whether each closes where it opened."""

from __future__ import annotations

import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


class BoxParseTest(unittest.TestCase):
    """The parser answers "which boxes", not "how many corner characters"."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "boxgraph")

    def test_a_closed_box_is_closed(self):
        found = self.mod.boxes(["┌──┐", "│  │", "└──┘"])
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].closed)
        self.assertTrue(found[0].aligned)
        self.assertEqual((found[0].left, found[0].right), (0, 3))

    def test_two_boxes_per_row_are_two_boxes(self):
        found = self.mod.boxes(["┌──┐  ┌──┐", "│  │  │  │", "└──┘  └──┘"])
        self.assertEqual([(b.left, b.right) for b in found], [(0, 3), (6, 9)])
        self.assertTrue(all(b.aligned for b in found))

    def test_three_boxes_above_two_is_not_a_defect(self):
        drawn = [
            "┌──┐ ┌──┐ ┌──┐",
            "│  │ │  │ │  │",
            "└──┘ └──┘ └──┘",
            "┌───────┐",
            "│       │",
            "└───────┘",
        ]
        self.assertEqual(self.mod.defects(drawn), [])

    def test_a_nested_box_pairs_innermost_first(self):
        found = self.mod.boxes(["┌────────┐", "│ ┌────┐ │", "│ └────┘ │", "└────────┘"])
        self.assertEqual([(b.left, b.right) for b in found], [(0, 9), (2, 7)])
        self.assertTrue(all(b.closed for b in found))
        self.assertEqual([c.left for c in found[0].children], [2])

    def test_a_missing_bottom_reports_the_box_as_open(self):
        found = self.mod.defects(["┌──┐", "│  │", "│  │"])
        self.assertEqual([(b.left, b.kind) for b in found], [(0, "open")])

    def test_a_bottom_that_starts_elsewhere_is_skewed(self):
        found = self.mod.defects(["┌────┐", "│    │", " └────┘"])
        self.assertEqual([b.kind for b in found], ["open"])

    def test_a_narrower_bottom_is_skewed(self):
        found = self.mod.defects(["┌────┐", "│    │", "└───┘"])
        self.assertEqual([b.kind for b in found], ["skewed"])
        self.assertEqual(found[0].bottom_right, 4)

    def test_a_drawing_without_boxes_has_nothing_to_report(self):
        self.assertEqual(
            self.mod.summary(["  A ──► B", "  │", "  ▼"]), {"closed": 0, "open": 0, "skewed": 0}
        )


if __name__ == "__main__":
    unittest.main()
