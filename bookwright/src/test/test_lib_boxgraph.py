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

    def test_a_fork_row_opens_no_box(self):
        drawn = [
            "    N ≤ 10?",
            " ┌────┴────┐",
            " │         │",
            "YES        NO",
            " │         │",
            " ▼         ▼",
            "┌──────┐  ┌──────┐",
            "│      │  │      │",
            "└──────┘  └──────┘",
        ]
        found = self.mod.boxes(drawn)
        self.assertEqual([(b.top, b.left, b.right) for b in found], [(6, 0, 7), (6, 10, 17)])
        self.assertEqual(self.mod.defects(drawn), [])

    def test_a_fork_row_that_closes_on_its_own_columns_is_a_box(self):
        found = self.mod.boxes(["┌──┴──┐", "│     │", "└─────┘"])
        self.assertEqual([b.kind for b in found], ["closed"])
        self.assertEqual((found[0].bottom_left, found[0].bottom_right), (0, 6))

    def test_a_skewed_box_whose_top_carries_a_stem_is_still_reported(self):
        # a `┴` on a top edge is where a stem arrives; it does not make the row an elbow,
        # so a bottom that disagrees with it is a ragged border and not a correct drawing
        found = self.mod.defects(["┌───┴───┐", "│       │", "└─────────┘"])
        self.assertEqual([b.kind for b in found], ["skewed"])
        self.assertEqual((found[0].left, found[0].right), (0, 8))
        self.assertEqual((found[0].bottom_left, found[0].bottom_right), (0, 10))

    def test_a_bottom_that_carries_a_downward_stem_is_still_a_bottom(self):
        found = self.mod.boxes(["┌────────────┐", "│ N ≤ 20?    │", "└────┬───────┘", "     │"])
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].aligned)
        self.assertEqual((found[0].bottom_left, found[0].bottom_right), (0, 13))

    def test_a_fork_row_does_not_borrow_the_bottom_of_the_box_below_it(self):
        # a branching row turns down into columns a later box fills, and that box's own
        # bottom is not this row's edge: taking it reports a skewed box in a correct drawing
        drawn = ["┌──┴──┐", "│     │", "┌──────┐", "│      │", "└──────┘"]
        found = self.mod.boxes(drawn)
        self.assertEqual([(b.top, b.kind) for b in found], [(2, "closed")])

    def test_a_fork_row_over_a_box_of_its_own_width_is_no_box(self):
        # the corners of an elbow row can land exactly on the columns of the box below it;
        # that box's bottom is still its own, so the elbow closes on nothing (rf-253)
        drawn = ["┌──┴──┐", "│     │", "┌─────┐", "│     │", "└─────┘"]
        found = self.mod.boxes(drawn)
        self.assertEqual([(b.top, b.kind) for b in found], [(2, "closed")])
        self.assertEqual(self.mod.defects(drawn), [])

    def test_a_ragged_box_without_junctions_is_still_reported(self):
        found = self.mod.defects(["┌───┐", "│   │", "└────┘"])
        self.assertEqual([b.kind for b in found], ["skewed"])
        self.assertEqual((found[0].bottom_left, found[0].bottom_right), (0, 5))

    def test_a_bottom_a_nearer_box_owns_is_not_borrowed(self):
        drawn = [
            "┌──────────┐",
            "│          │",
            "┌───────┐",
            "│       │",
            "└───────┘",
            "└────────────┘",
        ]
        outer, inner = self.mod.boxes(drawn)
        self.assertEqual((inner.bottom_left, inner.bottom_right), (0, 8))
        self.assertEqual(outer.kind, "skewed")
        self.assertEqual((outer.bottom_left, outer.bottom_right), (0, 13))

    def test_a_narrower_bottom_is_skewed(self):
        found = self.mod.defects(["┌────┐", "│    │", "└───┘"])
        self.assertEqual([b.kind for b in found], ["skewed"])
        self.assertEqual(found[0].bottom_right, 4)

    def test_a_drawing_without_boxes_has_nothing_to_report(self):
        self.assertEqual(
            self.mod.summary(["  A ──► B", "  │", "  ▼"]), {"closed": 0, "open": 0, "skewed": 0}
        )


class WallRowTest(unittest.TestCase):
    """A row of a box whose wall is not on the box's own column, judged per box."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "boxgraph")

    def test_a_row_pushed_one_column_right_is_reported(self):
        drawn = ["┌────┐", "│ ab │", "│ abc │", "└────┘"]
        self.assertEqual(self.mod.wall_rows(drawn), [(self.mod.boxes(drawn)[0], 2)])
        # the box still closes on its own columns: the slip is a row, not a skewed edge
        self.assertEqual([box.kind for box in self.mod.boxes(drawn)], ["closed"])

    def test_a_row_pushed_one_column_left_is_reported(self):
        drawn = ["  ┌────┐", "  │ ab │", " │ abc │", "  └────┘"]
        self.assertEqual([row for _box, row in self.mod.wall_rows(drawn)], [2])

    def test_a_correct_multi_box_drawing_reads_nothing(self):
        drawn = [
            "┌────────┐   ┌──────────┐",
            "│ a      │──→│ b        │",
            "└────────┘   └──────────┘",
        ]
        self.assertEqual(self.mod.wall_rows(drawn), [])

    def test_a_sibling_box_drawn_beside_a_taller_one_is_not_blamed(self):
        # the short box's rows sit inside the tall box's own row band; its walls are on
        # the short box's columns, so they are not the tall box's walls on the wrong one
        drawn = [
            "┌────────┐  ┌────────┐",
            "│ tall   │  │ short  │",
            "│        │  └────────┘",
            "│        │",
            "└────────┘",
        ]
        self.assertEqual(self.mod.wall_rows(drawn), [])

    def test_a_nested_drawing_is_not_blamed(self):
        drawn = [
            "┌────────────┐",
            "│ ┌────────┐ │",
            "│ │ inner  │ │",
            "│ └────────┘ │",
            "└────────────┘",
        ]
        self.assertEqual(self.mod.wall_rows(drawn), [])

    def test_a_connector_and_a_tree_row_are_not_blamed(self):
        drawn = [
            "┌──────────────┐",
            "│    │         │",
            "│    ▼         │",
            "│    ├── a     │",
            "│    └── b     │",
            "└──────────────┘",
        ]
        self.assertEqual(self.mod.wall_rows(drawn), [])

    def test_a_tree_drawing_without_boxes_reads_nothing(self):
        drawn = ["    ├── a", "    └── b", "        │", "        ▼"]
        self.assertEqual(self.mod.wall_rows(drawn), [])

    def test_cjk_rows_are_judged_in_display_columns(self):
        # `中` is two columns wide: a character-offset rule puts this wall two columns
        # off its corner, a column rule puts it exactly on it
        aligned = ["┌────────┐", "│ 中文   │", "└────────┘"]
        self.assertEqual(self.mod.wall_rows(aligned), [])
        self.assertEqual(self.mod.boxes(aligned)[0].right, 9)
        pushed = ["┌────────┐", "│ 中文    │", "└────────┘"]
        self.assertEqual([row for _box, row in self.mod.wall_rows(pushed)], [1])

    def test_a_row_of_another_box_is_left_to_that_box(self):
        # the naive reading (first and last non-space character of every row) reports the
        # sibling's and the connector's rows against both boxes; ownership does not
        drawn = [
            "┌──────┐  ┌──────┐",
            "│      │  │ b    │",
            "│      │  └──────┘",
            "└──────┘",
        ]
        self.assertEqual(self.mod.wall_rows(drawn), [])

    def test_an_open_box_has_no_interior_to_judge(self):
        self.assertEqual(self.mod.wall_rows(["┌────┐", "│ ab  │", "│ x    │"]), [])


if __name__ == "__main__":
    unittest.main()
