#!/usr/bin/env python3
"""align_boxes: put every row back on its box's columns, moving whitespace only.

The command's licence is narrow on purpose — a space moves, a glyph never does — so the
cases here are about the two halves of that licence: a row that can be brought home is
brought home and stays home on a second run, and a row that cannot (a cell as wide as its
frame, or no space beside the wall) is named and left. The reading it prints is the same
reading `readability` records; a case asserts the two agree on one fixture, because a
command and a gate disagreeing about which row is off is the failure this pair exists to
prevent.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

# A frame twelve columns wide, one aligned row, and one row drawn a column too wide: the
# defect plan-55 was written for, in its smallest honest form.
FRAME = "┌" + "─" * 12 + "┐"
ALIGNED = "│ a" + " " * 10 + "│"
TOO_WIDE = "│ bb" + " " * 10 + "│"
CLOSED = "└" + "─" * 12 + "┘"

# Six columns of cell: a frame that no longer holds the text drawn in it.
NARROW = "┌" + "─" * 6 + "┐"
NARROW_CLOSED = "└" + "─" * 6 + "┘"


def drawn(*rows: str) -> str:
    """A manuscript whose one `text` fence draws these rows."""
    return "# 第1章 测试\n\n```text\n" + "\n".join(rows) + "\n```\n"


def write_chapter(root: str, name: str, text: str) -> str:
    """Put one chapter where the command reads it, and hand back the path."""
    path = os.path.join(root, "data", "manuscript", name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


class DrawingTest(unittest.TestCase):
    """The re-lay itself, on shapes small enough to count by hand."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "align_boxes")

    def test_a_row_a_column_out_is_read_and_put_back(self):
        lines = drawn(FRAME, ALIGNED, TOO_WIDE, CLOSED).split("\n")
        laid, readings = self.mod.scan(lines, "ch1-test.md")
        self.assertEqual(len(readings), 1)
        self.assertTrue(readings[0].fixable)
        self.assertEqual((readings[0].left, readings[0].right), (0, 13))
        self.assertEqual(readings[0].row, 3)
        self.assertEqual(laid[5], "│ bb" + " " * 9 + "│")
        self.assertEqual(self.mod.glyphs("\n".join(laid)), self.mod.glyphs("\n".join(lines)))

    def test_a_second_pass_over_the_same_drawing_changes_nothing(self):
        lines = drawn(FRAME, ALIGNED, TOO_WIDE, CLOSED).split("\n")
        once, _readings = self.mod.scan(lines, "ch1-test.md")
        twice, readings = self.mod.scan(once, "ch1-test.md")
        self.assertEqual(twice, once)
        self.assertEqual(readings, [])

    def test_a_clean_drawing_has_nothing_to_do(self):
        lines = drawn(FRAME, ALIGNED, CLOSED).split("\n")
        laid, readings = self.mod.scan(lines, "ch1-test.md")
        self.assertEqual(laid, lines)
        self.assertEqual(readings, [])

    def test_a_left_wall_a_column_out_moves_without_dragging_the_cell(self):
        frame = "┌────┐"
        lines = drawn(frame, "│ a  │", " │ b │", "└────┘").split("\n")
        laid, readings = self.mod.scan(lines, "ch1-test.md")
        self.assertEqual(len(readings), 1)
        self.assertEqual(laid[5], "│  b │")

    def test_cjk_counts_as_two_columns(self):
        """Read as one column each, the fix would push the wall the wrong way."""
        lines = drawn(NARROW, "│ 汉字  │", NARROW_CLOSED).split("\n")
        laid, readings = self.mod.scan(lines, "ch1-test.md")
        self.assertEqual(len(readings), 1)
        self.assertTrue(readings[0].fixable)
        self.assertEqual(laid[4], "│ 汉字 │")
        self.assertEqual(
            self.mod._mdutil.display_width(laid[4]), self.mod._mdutil.display_width(NARROW)
        )

    def test_a_cell_as_wide_as_its_frame_is_listed_not_narrowed(self):
        """No character may be dropped, so no whitespace edit reaches the two columns."""
        lines = drawn(NARROW, "│abcdefg│", NARROW_CLOSED).split("\n")
        laid, readings = self.mod.scan(lines, "ch1-test.md")
        self.assertEqual(laid, lines)
        self.assertEqual([item.reason for item in readings], [self.mod.WIDE_CELL])
        self.assertFalse(readings[0].fixable)

    def test_a_row_with_no_space_beside_its_wall_is_named_not_guessed(self):
        lines = drawn("┌────┐", "│ abcd│", "└────┘").split("\n")
        laid, readings = self.mod.scan(lines, "ch1-test.md")
        self.assertEqual(laid, lines)
        self.assertEqual([item.reason for item in readings], [self.mod.NO_ROOM])
        self.assertFalse(readings[0].fixable)

    def test_a_nested_box_s_row_moves_without_shifting_the_outer_frame(self):
        """The inner wall moves through its own whitespace; the outer frame stays put."""
        outer = "┌" + "─" * 16 + "┐"
        inner_top = "│  ┌────────┐    │"
        inner_row = "│  │ text    │   │"
        inner_bottom = "│  └────────┘    │"
        outer_bottom = "└" + "─" * 16 + "┘"
        lines = drawn(outer, inner_top, inner_row, inner_bottom, outer_bottom).split("\n")
        laid, readings = self.mod.scan(lines, "ch1-test.md")
        self.assertEqual(len(readings), 1)
        self.assertEqual(laid[5], "│  │ text   │    │")
        self.assertTrue(laid[5].endswith("│"))

    def test_a_wall_that_has_to_move_right_takes_a_space_with_it(self):
        lines = drawn(FRAME, "│ bb" + " " * 8 + "│", CLOSED).split("\n")
        laid, readings = self.mod.scan(lines, "ch1-test.md")
        self.assertEqual(len(readings), 1)
        self.assertEqual(laid[4], "│ bb" + " " * 9 + "│")

    def test_the_two_shifts_leave_a_row_alone_at_zero(self):
        row = "│ ab │"
        self.assertEqual(self.mod.shift_right_wall(row, 5, 0), row)
        self.assertEqual(self.mod.shift_left_wall(row, 0, 0), row)

    def test_a_right_wall_pushed_right_through_a_text_gap_takes_the_space_with_it(self):
        self.assertEqual(self.mod.shift_right_wall("│ a│ b", 3, 1), "│ a │b")

    def test_a_right_wall_pushed_right_with_no_gap_space_is_refused(self):
        self.assertIsNone(self.mod.shift_right_wall("│ a│b", 3, 1))

    def test_a_right_wall_pulled_left_with_no_cell_space_is_refused(self):
        self.assertIsNone(self.mod.shift_right_wall("│x│ y", 2, -1))

    def test_a_left_wall_pushed_right_through_space_leaves_the_cell_in_place(self):
        self.assertEqual(self.mod.shift_left_wall("│  a", 0, 1), " │ a")

    def test_a_left_wall_pulled_left_with_no_leading_space_is_refused(self):
        self.assertIsNone(self.mod.shift_left_wall("x│ a", 1, -1))

    def test_a_row_shared_by_two_boxes_is_moved_once_and_then_seen_as_done(self):
        body = [
            "┌──────┐",
            "│      │",
            "┌──────┐",
            "│ aa    │",
            "└──────┘",
            "└──────┘",
        ]
        laid, readings = self.mod.align_fence(body, "x", 0)
        self.assertEqual(laid[3], "│ aa   │")
        self.assertEqual([(item.row, item.fixable) for item in readings], [(4, True), (4, True)])

    def test_two_boxes_whose_columns_alternate_leave_the_row_refused_at_the_pass_bound(self):
        body = [
            "┌────────┐",
            "│ a      │",
            " ┌──────┐ ",
            "│ text   │",
            " └──────┘ ",
            "└────────┘",
        ]
        laid, readings = self.mod.align_fence(body, "x", 0)
        self.assertEqual(laid, body)
        self.assertEqual([item.reason for item in readings], [self.mod.NO_ROOM])

    def test_a_row_missing_the_other_wall_is_not_guessed(self):
        body = ["┌────┐", "│ ab", "└────┘"]
        box = self.mod.boxgraph.boxes(body)[0]
        text, reason = self.mod.relayout_row("│ ab", body, box)
        self.assertEqual((text, reason), ("│ ab", self.mod.NO_ROOM))

    def test_a_left_wall_with_no_space_beside_it_is_named(self):
        lines = drawn("    ┌────┐", "   │abcd │", "    └────┘").split("\n")
        laid, readings = self.mod.scan(lines, "ch1-test.md")
        self.assertEqual(laid, lines)
        self.assertEqual([item.reason for item in readings], [self.mod.NO_ROOM])

    def test_one_fence_can_hold_a_moveable_row_and_a_refused_one(self):
        lines = drawn(FRAME, ALIGNED, TOO_WIDE, CLOSED, "┌────┐", "│ abcd│", "└────┘").split("\n")
        laid, readings = self.mod.scan(lines, "ch1-test.md")
        self.assertEqual(laid[5], "│ bb" + " " * 9 + "│")
        self.assertEqual(laid[8], "│ abcd│")
        self.assertEqual(sorted(item.fixable for item in readings), [False, True])

    def test_a_row_away_from_its_box_is_another_box_s_business(self):
        two_boxes = [
            "┌──────┐   ┌──────┐",
            "│ a    │──→│ b    │",
            "└──────┘   └──────┘",
        ]
        laid, readings = self.mod.scan(drawn(*two_boxes).split("\n"), "ch1-test.md")
        self.assertEqual(readings, [])
        self.assertIn("│ a    │──→│ b    │", laid)


class CommandTest(unittest.TestCase):
    """`--check` / `--write` / `--chapter` against a book, and the gate they turn red."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "align_boxes")

    def chapter(self, name: str, text: str) -> str:
        return write_chapter(self.root, name, text)

    def read(self, path: str) -> str:
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def run_main(self, *args: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def test_check_fails_on_a_row_it_could_move(self):
        self.chapter("ch1-test.md", drawn(FRAME, ALIGNED, TOO_WIDE, CLOSED))
        code, out = self.run_main("--check", "--json")
        self.assertEqual(code, 1, out)
        report = json.loads(out)
        self.assertEqual(report["files"], {"ch1-test.md": 1})
        self.assertEqual(report["totals"], {"rows": 1, "fixable": 1, "left": 0})

    def test_write_puts_it_back_and_a_second_write_writes_nothing(self):
        path = self.chapter("ch1-test.md", drawn(FRAME, ALIGNED, TOO_WIDE, CLOSED))
        code, out = self.run_main("--write")
        self.assertEqual(code, 0, out)
        fixed = self.read(path)
        self.assertIn("│ bb" + " " * 9 + "│", fixed)
        self.assertEqual(self.run_main("--check")[0], 0)
        code, out = self.run_main("--write", "--json")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["written"], [])
        self.assertEqual(self.read(path), fixed)

    def test_a_cell_as_wide_as_its_frame_does_not_turn_the_gate_red(self):
        path = self.chapter("ch1-test.md", drawn(NARROW, "│abcdefg│", NARROW_CLOSED))
        code, out = self.run_main("--check", "--json")
        self.assertEqual(code, 0, out)
        report = json.loads(out)
        self.assertEqual(report["rows"][0]["reason"], self.mod.WIDE_CELL)
        self.assertEqual(self.run_main("--write")[0], 0)
        self.assertEqual(self.read(path), drawn(NARROW, "│abcdefg│", NARROW_CLOSED))

    def test_chapter_limits_the_run_to_one_file(self):
        self.chapter("ch1-test.md", drawn(FRAME, ALIGNED, TOO_WIDE, CLOSED))
        self.chapter("ch2-test.md", drawn(FRAME, ALIGNED, CLOSED))
        code, out = self.run_main("--check", "--chapter", "ch2-test.md", "--json")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["files"], {})
        self.assertEqual(self.run_main("--check")[0], 1)

    def test_chapter_also_takes_a_path(self):
        path = self.chapter("ch1-test.md", drawn(FRAME, ALIGNED, TOO_WIDE, CLOSED))
        code, out = self.run_main("--check", "--chapter", path, "--json")
        self.assertEqual(code, 1, out)
        self.assertEqual(json.loads(out)["files"], {"ch1-test.md": 1})

    def test_a_chapter_that_does_not_exist_is_a_usage_error(self):
        with self.assertRaises(SystemExit) as caught:
            self.run_main("--check", "--chapter", "ch9-absent.md")
        # `_errors.ToolError` carries its message and its code together
        self.assertEqual(getattr(caught.exception, "exit_code", None), 2)
        self.assertIn("ch9-absent.md", str(caught.exception))

    def test_check_and_readability_read_the_same_rows(self):
        """One definition, two readers: the command may not see a row the gate misses."""
        self.chapter("ch1-test.md", drawn(FRAME, ALIGNED, TOO_WIDE, CLOSED))
        audit = _fixture.load_module(self.root, "readability")
        audit.readings.clear()
        audit.warnings.clear()
        audit.failures.clear()
        self.addCleanup(audit.readings.clear)
        with redirect_stdout(io.StringIO()):
            audit.main([])
        mine = json.loads(self.run_main("--check", "--json")[1])["files"]
        self.assertEqual(mine, audit.edge_alignment_counts(audit.readings))
        self.assertEqual(mine, {"ch1-test.md": 1})


class RatchetTest(unittest.TestCase):
    """The recording side: per-file counts that may fall and never rise.

    The record belongs to `readability` (it is the gate), not to this command: the
    command's job is to make the count fall. Both halves are exercised here because a
    ratchet nobody wrote is a reading that drifts quietly.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.audit = _fixture.load_module(self.root, "readability")
        for item in (self.audit.readings, self.audit.warnings, self.audit.failures):
            item.clear()
            self.addCleanup(item.clear)

    def run_audit(self, *args: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.audit.main(list(args))
        return code, buffer.getvalue()

    def test_the_record_names_every_file_it_measured_with_its_zero(self):
        saved = self.audit.save_alignment_baseline({"ch1-test.md": 2})
        with open(saved, encoding="utf-8") as handle:
            payload = json.load(handle)
        self.assertEqual(payload["files"], {"ch1-test.md": 2, "ch2-test.md": 0})
        self.assertEqual(payload["gate"], "readability.edge_alignment")
        self.assertEqual(payload["kind"], "counts")
        self.assertEqual(payload["keyed_by"], "manuscript-path")
        self.assertEqual(self.audit.load_alignment_baseline(), payload["files"])

    def test_a_row_above_the_record_fails_the_run(self):
        self.audit.save_alignment_baseline({})  # every file recorded, none carrying a row
        write_chapter(self.root, "ch1-test.md", drawn(FRAME, ALIGNED, TOO_WIDE, CLOSED))
        code, out = self.run_audit()
        self.assertEqual(code, 1, out[-300:])
        self.assertIn("1 row(s) with a wall off its box column > accepted 0", out)

    def test_a_row_below_the_record_asks_for_a_tightening(self):
        self.audit.save_alignment_baseline({"ch1-test.md": 3})
        code, out = self.run_audit()
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("rerun with --update-baseline to tighten the record", out)

    def test_the_flag_records_what_the_run_read(self):
        write_chapter(self.root, "ch1-test.md", drawn(FRAME, ALIGNED, TOO_WIDE, CLOSED))
        code, out = self.run_audit("--update-baseline")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.audit.load_alignment_baseline(), {"ch1-test.md": 1, "ch2-test.md": 0})


if __name__ == "__main__":
    unittest.main()
