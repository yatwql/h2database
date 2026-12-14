#!/usr/bin/env python3
"""repair_boxes: move the edge that disagrees with the box's own walls, nothing else."""

from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()


class RepairCase(unittest.TestCase):
    """The module under test; no cases of its own, so nothing is inherited and re-run."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "repair_boxes")


class RepairTest(RepairCase):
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

    def test_a_candidate_that_would_pass_over_a_neighbour_box_is_skipped(self):
        drawn = ["┌───┐┌───┐", "│   ││   │", "└───────┘└───┘"]
        fixed, changes, _refused = self.mod.repair(drawn)[:3]
        self.assertEqual(fixed[2], "└───┘└───┘")
        self.assertEqual(changes, ["行 1：底边 9→5"])

    def test_a_candidate_whose_bottom_would_cross_a_neighbour_box_is_skipped(self):
        drawn = ["┌────┐", "│    │┌──┐", "└──────┘└──┘"]
        fixed, changes, _refused = self.mod.repair(drawn)[:3]
        self.assertEqual(fixed[2], "└────┘└──┘")
        self.assertEqual(changes, ["行 1：底边 8→6"])

    def test_a_bottom_row_that_blocks_the_dash_edit_is_rebuilt_from_the_top(self):
        drawn = ["┌────┐", "│    │", "└────│┘"]
        fixed, changes, refused = self.mod.repair(drawn)
        self.assertNotIn(self.mod.REFUSED, " ".join(refused))
        self.assertEqual(changes, ["行 1：底边 7→6"])
        self.assertEqual(fixed[2], "└────┘┘")

    def test_a_candidate_that_cannot_move_or_rebuild_is_skipped(self):
        drawn = ["┌────┐", "│    │", "└────x┘"]
        fixed, changes, _refused = self.mod.repair(drawn)[:3]
        self.assertEqual(fixed[0], "┌─────┐")
        self.assertEqual(changes, ["行 1：顶边 6→7"])

    def test_a_candidate_that_does_not_reduce_the_ragged_count_is_skipped(self):
        drawn = ["┌───┐", "│   │", "└────┘"]
        boxes = self.mod.boxgraph.boxes(drawn)
        with mock.patch.object(self.mod, "_candidates", return_value=[4]):
            with mock.patch.object(self.mod.boxgraph, "boxes", side_effect=[boxes, boxes, boxes]):
                _fixed, changes, refused = self.mod.repair(drawn)
        self.assertEqual(changes, [])
        self.assertEqual(refused, [f"行 1：{self.mod.REFUSED}"])

    def test_a_candidate_that_turns_an_aligned_box_open_is_skipped(self):
        drawn = ["┌───┐", "│   │", "└────┘"]
        real = self.mod.boxgraph.boxes(drawn)
        aligned = self.mod.boxgraph.Box(
            top=3, left=0, right=2, bottom=4, bottom_left=0, bottom_right=2, kind="closed"
        )
        opened = self.mod.boxgraph.Box(top=3, left=0, right=2, kind="open")
        with mock.patch.object(self.mod, "_candidates", return_value=[4]):
            with mock.patch.object(
                self.mod.boxgraph,
                "boxes",
                side_effect=[[real[0], aligned], [real[0], aligned], [opened, opened]],
            ):
                _fixed, changes, refused = self.mod.repair(drawn)
        self.assertEqual(changes, [])
        self.assertEqual(refused, [f"行 1：{self.mod.REFUSED}"])

    def test_the_default_root_comes_from_the_active_config(self):
        with mock.patch("lib._lazy.config", types.SimpleNamespace(BOOK_DIR="/tmp/a-book")):
            self.assertEqual(self.mod._config_dir(), "/tmp/a-book")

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


class MoveTest(RepairCase):
    """`_move` refuses every edit that is not a dash between a corner and its neighbour."""

    def test_a_corner_already_at_the_column_is_left_as_it_is(self):
        self.assertEqual(self.mod._move("└───┘", 4, 4), "└───┘")

    def test_a_corner_past_the_end_of_its_row_has_no_edit(self):
        self.assertIsNone(self.mod._move("└──┘", 10, 12))

    def test_a_position_that_is_not_a_corner_has_no_edit(self):
        self.assertIsNone(self.mod._move("└──┘", 1, 2))

    def test_removing_a_column_that_holds_text_has_no_edit(self):
        self.assertIsNone(self.mod._move("└─x─┘", 4, 1))

    def test_a_candidate_left_of_the_left_wall_is_not_offered(self):
        """A right edge at or left of the left wall names no column worth trying."""
        box = types.SimpleNamespace(top=0, bottom=2, closed=True, left=3, right=2, bottom_right=2)
        offered = self.mod._candidates(["┌───┐", "│ a │", "└────┘"], box)
        self.assertEqual(offered, [4])


class BottomRebuildTest(RepairCase):
    """A bottom row is rebuilt only when it is border characters and nothing else."""

    def test_a_border_row_is_rebuilt_from_the_top(self):
        rebuilt = self.mod._rebuild_bottom("┌─┬─┐", "└───┘", 0, 4)
        self.assertEqual(rebuilt, "└─┴─┘")

    def test_a_row_carrying_text_is_left_alone(self):
        self.assertIsNone(self.mod._rebuild_bottom("┌─┬─┐", "└─x─┘", 0, 4))


class ReportTest(unittest.TestCase):
    """`main` over a fence that only refuses still reports it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "repair_boxes")
        self.path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def write(self, text: str) -> None:
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_a_clean_chapter_reports_nothing_and_exits_zero(self):
        self.write("# 第1章 测试章节\n\n```text\n┌───┐\n│   │\n└───┘\n```\n")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--root", self.root]), 0)

    def test_json_reports_the_fences_it_looked_at(self):
        self.write("# 第1章 测试章节\n\n```text\n┌───┐\n│   │\n└────┘\n```\n")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.main(["--root", self.root, "--json"])
        self.assertIn("fence", buffer.getvalue())


def _book_with(root: str, text: str) -> str:
    """A manuscript folder `main --root` scans, with one fence in it."""
    folder = os.path.join(root, "manuscript")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "ch1-test.md")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


DRAWN = "# 第1章\n\n```text\n┌───┐\n│   │\n└────┘\n```\n"


class ApplyAndTextReportTest(unittest.TestCase):
    """The two ways out of `main`: the write it makes and the lines it prints."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "repair_boxes")

    def test_apply_writes_the_repaired_fence_back(self):
        path = _book_with(self.root, DRAWN)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--root", self.root, "--apply"]), 0)
        with open(path, encoding="utf-8") as handle:
            self.assertIn("└───┘", handle.read())
        self.assertIn("围栏 1 个 · 写回文件 1 个", buffer.getvalue())

    def test_the_text_report_names_each_note_it_made(self):
        _book_with(self.root, DRAWN)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--root", self.root]), 0)
        printed = buffer.getvalue()
        self.assertIn("ch1-test.md:", printed)
        self.assertIn("底边 6→5", printed)

    def test_a_fence_nothing_needs_to_move_is_left_alone(self):
        path = _book_with(self.root, "# 第1章\n\n```text\n┌───┐\n│   │\n└───┘\n```\n")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--root", self.root, "--apply"]), 0)
        with open(path, encoding="utf-8") as handle:
            self.assertIn("└───┘", handle.read())
        self.assertIn("围栏 0 个 · 写回文件 0 个", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
