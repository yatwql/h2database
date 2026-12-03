#!/usr/bin/env python3
"""The weld's plan and its per-face dictionaries, without a PDF in the way.

`render/pdf_font_merge.py` turns the collected part tables into one code space per face.
These cases pin the decisions that have no file to show them: a new code per (outline,
width, character) so two parts' numbering lands on one shape only when the shape *and*
what it says agree; `/W` written in the flat form pypdf reads back; a `/ToUnicode` of
single-code entries only; and a code the tables cannot explain refusing the rewrite
instead of guessing. The switch itself is read through `lib._config`, never at import.
"""

from __future__ import annotations

import importlib
import os
import sys
import unittest
from array import array
from unittest import mock

TAGS = ("layer:render", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

font_merge = importlib.import_module("render.pdf_font_merge")

SQUARE = b"\x01" * 16
TRIANGLE = b"\x02" * 16
EMPTY = b"\x00" * 16


def record(face: str, glyphs, widths, text, digest: str = "") -> dict:
    """One part's table for one face, shaped as `render/pdf_font_map.py` builds it."""
    return {
        "face": face,
        "base_font": f"ABCDEF+{face}",
        "program": digest,
        "glyphs": tuple(glyphs),
        "widths": array("d", widths),
        "unicode": dict(text),
        "skip": "",
    }


class PlanTest(unittest.TestCase):
    def test_two_parts_numbering_one_shape_differently_share_one_code(self) -> None:
        tables = [
            {
                "a": record(
                    "Face", [EMPTY, SQUARE, TRIANGLE], [1000, 1000, 1000], {1: "甲", 2: "乙"}
                )
            },
            {
                "b": record(
                    "Face", [EMPTY, TRIANGLE, SQUARE], [1000, 1000, 1000], {1: "乙", 2: "甲"}
                )
            },
        ]
        plans, problem = font_merge._plan(tables)
        self.assertEqual(problem, "")
        plan = plans["Face"]
        # two shapes plus the reserved `.notdef`, whatever order the parts numbered them in
        self.assertEqual(len(plan["sources"]), 3)
        self.assertEqual(plan["text"][plan["codes"]["a"][2]], "乙")
        self.assertEqual(plan["codes"]["a"][2], plan["codes"]["b"][1])
        self.assertEqual(plan["codes"]["a"][1], plan["codes"]["b"][2])

    def test_one_shape_with_two_characters_keeps_both(self) -> None:
        tables = [
            {"a": record("Face", [EMPTY, SQUARE], [1000, 1000], {1: "甲"})},
            {"b": record("Face", [EMPTY, SQUARE], [1000, 1000], {1: "乙"})},
        ]
        plans, _problem = font_merge._plan(tables)
        plan = plans["Face"]
        self.assertNotEqual(plan["codes"]["a"][1], plan["codes"]["b"][1])
        self.assertEqual(plan["text"][plan["codes"]["a"][1]], "甲")
        self.assertEqual(plan["text"][plan["codes"]["b"][1]], "乙")

    def test_the_notdef_keeps_code_zero(self) -> None:
        tables = [{"a": record("Face", [EMPTY, SQUARE], [600, 1000], {1: "甲"})}]
        plans, _problem = font_merge._plan(tables)
        self.assertEqual(plans["Face"]["codes"]["a"][0], 0)

    def test_a_face_that_was_not_collected_abandons_the_pass(self) -> None:
        broken = record("Face", [EMPTY], [1000], {})
        broken["skip"] = "/CIDToGIDMap /Foo 不是 /Identity"
        plans, problem = font_merge._plan([{"a": broken}])
        self.assertEqual(plans, {})
        self.assertIn("/CIDToGIDMap", problem)

    def test_the_space_code_is_left_to_the_space(self) -> None:
        glyphs = [EMPTY] + [bytes([code]) * 16 for code in range(1, 34)]
        table = record(
            "Face", glyphs, [1000] * 34, {code: chr(0x4E00 + code) for code in range(1, 34)}
        )
        plans, _problem = font_merge._plan([{"a": table}])
        plan = plans["Face"]
        self.assertNotIn(font_merge.SPACE_CODE, plan["codes"]["a"].values())
        self.assertIsNone(plan["sources"][font_merge.SPACE_CODE])
        self.assertIsNone(plan["text"][font_merge.SPACE_CODE])
        # 33 shapes plus `.notdef` and the unassigned code
        self.assertEqual(len(plan["sources"]), 35)

    def test_a_space_glyph_keeps_the_space_code(self) -> None:
        glyphs = [EMPTY] + [bytes([code]) * 16 for code in range(1, 33)]
        text = {code: chr(0x4E00 + code) for code in range(1, 32)}
        text[font_merge.SPACE_CODE] = font_merge.SPACE
        table = record("Face", glyphs, [1000] * 33, text)
        plans, _problem = font_merge._plan([{"a": table}])
        plan = plans["Face"]
        self.assertEqual(plan["codes"]["a"][font_merge.SPACE_CODE], font_merge.SPACE_CODE)
        self.assertEqual(plan["text"][font_merge.SPACE_CODE], font_merge.SPACE)


class WidthsTest(unittest.TestCase):
    def test_widths_come_out_flat_with_one_run_per_value(self) -> None:
        plan = {"widths": [1000, 600, 600, 1000, 500]}
        self.assertEqual(font_merge._widths(plan, 1000), [1, 2, 600, 4, 4, 500])

    def test_a_face_of_default_widths_states_none(self) -> None:
        plan = {"widths": [1000, 1000, 1000]}
        self.assertEqual(font_merge._widths(plan, 1000), [])


class CmapTest(unittest.TestCase):
    def test_entries_are_single_codes_only(self) -> None:
        plan = {"text": [None, "甲", "乙", None]}
        body = font_merge._cmap(plan).decode("latin-1")
        self.assertNotIn("beginbfrange", body)
        self.assertIn("2 beginbfchar", body)
        self.assertIn("<0001><7532>", body)
        self.assertIn("<0002><4E59>", body)
        self.assertNotIn("<0000><", body)

    def test_blocks_hold_at_most_a_hundred_entries(self) -> None:
        plan = {"text": [None] + [chr(0x4E00 + index) for index in range(250)]}
        body = font_merge._cmap(plan).decode("latin-1")
        self.assertIn("100 beginbfchar", body)
        self.assertIn("50 beginbfchar", body)


class RecodeTest(unittest.TestCase):
    def test_a_code_is_replaced_by_its_new_code(self) -> None:
        self.assertEqual(
            font_merge._recode_string(b"\x00\x01\x00\x02", {1: 9, 2: 7}), b"\x00\x09\x00\x07"
        )

    def test_an_unknown_code_refuses_the_rewrite(self) -> None:
        self.assertIsNone(font_merge._recode_string(b"\x00\x01\x00\x05", {1: 9}))

    def test_an_odd_length_string_refuses_the_rewrite(self) -> None:
        self.assertIsNone(font_merge._recode_string(b"\x00\x01\x02", {1: 9}))


class SwitchTest(unittest.TestCase):
    def test_the_switch_is_read_through_the_config_and_defaults_off(self) -> None:
        with mock.patch.object(font_merge._config, "THRESHOLDS", {}):
            self.assertFalse(font_merge.enabled())
        with mock.patch.object(font_merge._config, "THRESHOLDS", {"pdf_font_merge": True}):
            self.assertTrue(font_merge.enabled())


if __name__ == "__main__":
    unittest.main()
