#!/usr/bin/env python3
"""The weld's plan and its program: what is decided before a PDF is in the way.

`render/pdf_font_plan.py` turns the collected part tables into one code space per face, and
`render/pdf_font_program.py` builds that face's program — or hands back the stored one when
the inputs are unchanged. These cases pin the decisions that have no file to show them: a
new code per (outline, width, character) so two parts' numbering lands on one shape only
when the shape *and* what it says agree; a cache keyed by the inputs, so an unchanged book
skips the weld and an unusable entry falls back to it. The rewrite that spends them is
`test_render_pdf_font_merge.py`'s.
"""

from __future__ import annotations

import importlib
import io
import os
import sys
import tempfile
import unittest
from array import array
from unittest import mock

TAGS = ("layer:render", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

font_merge = importlib.import_module("render.pdf_font_merge")
font_plan = importlib.import_module("render.pdf_font_plan")
font_program = importlib.import_module("render.pdf_font_program")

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
        plans, problem = font_plan.face_plans(tables)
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
        plans, _problem = font_plan.face_plans(tables)
        plan = plans["Face"]
        self.assertNotEqual(plan["codes"]["a"][1], plan["codes"]["b"][1])
        self.assertEqual(plan["text"][plan["codes"]["a"][1]], "甲")
        self.assertEqual(plan["text"][plan["codes"]["b"][1]], "乙")

    def test_the_notdef_keeps_code_zero(self) -> None:
        tables = [{"a": record("Face", [EMPTY, SQUARE], [600, 1000], {1: "甲"})}]
        plans, _problem = font_plan.face_plans(tables)
        self.assertEqual(plans["Face"]["codes"]["a"][0], 0)

    def test_a_face_that_was_not_collected_abandons_the_pass(self) -> None:
        broken = record("Face", [EMPTY], [1000], {})
        broken["skip"] = "/CIDToGIDMap /Foo 不是 /Identity"
        plans, problem = font_plan.face_plans([{"a": broken}])
        self.assertEqual(plans, {})
        self.assertIn("/CIDToGIDMap", problem)

    def test_the_space_code_is_left_to_the_space(self) -> None:
        glyphs = [EMPTY] + [bytes([code]) * 16 for code in range(1, 34)]
        table = record(
            "Face", glyphs, [1000] * 34, {code: chr(0x4E00 + code) for code in range(1, 34)}
        )
        plans, _problem = font_plan.face_plans([{"a": table}])
        plan = plans["Face"]
        self.assertNotIn(font_plan.SPACE_CODE, plan["codes"]["a"].values())
        self.assertIsNone(plan["sources"][font_plan.SPACE_CODE])
        self.assertIsNone(plan["text"][font_plan.SPACE_CODE])
        # 33 shapes plus `.notdef` and the unassigned code
        self.assertEqual(len(plan["sources"]), 35)

    def test_a_space_glyph_keeps_the_space_code(self) -> None:
        glyphs = [EMPTY] + [bytes([code]) * 16 for code in range(1, 33)]
        text = {code: chr(0x4E00 + code) for code in range(1, 32)}
        text[font_plan.SPACE_CODE] = font_plan.SPACE
        table = record("Face", glyphs, [1000] * 33, text)
        plans, _problem = font_plan.face_plans([{"a": table}])
        plan = plans["Face"]
        self.assertEqual(plan["codes"]["a"][font_plan.SPACE_CODE], font_plan.SPACE_CODE)
        self.assertEqual(plan["text"][font_plan.SPACE_CODE], font_plan.SPACE)


class PlanRefusalTest(unittest.TestCase):
    def test_a_face_that_cannot_be_planned_abandons_the_pass(self) -> None:
        tables = [{"a": record("Face", [EMPTY], [1000], {1: "甲"}, digest="a")}]
        with mock.patch.object(font_plan, "face_plan", return_value="bad"):
            plans, problem = font_plan.face_plans(tables)
        self.assertEqual((plans, problem), ({}, "bad"))

    def test_a_face_that_needs_too_many_codes_is_refused(self) -> None:
        tables = [
            {"a": record("Face", [EMPTY, SQUARE], [1000, 1000], {1: "甲"}, digest="a")}
        ]
        with mock.patch.object(font_plan, "allocate", return_value=None):
            plans, problem = font_plan.face_plans(tables)
        self.assertEqual(plans, {})
        self.assertIn("字形超过", problem)

    def test_allocate_refuses_past_the_two_byte_limit(self) -> None:
        plan = {
            "sources": [None] * (font_plan.MAX_CODES + 2),
            "widths": [1000],
            "text": [None],
            "cid_of": {},
        }
        self.assertIsNone(font_plan.allocate(plan, (b"x", 500.0, "甲"), "d", 1))


class WeldGlyphTest(unittest.TestCase):
    def _program(self) -> bytes:
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.ttGlyphPen import TTGlyphPen

        def box():
            pen = TTGlyphPen(None)
            pen.moveTo((0, 0))
            pen.lineTo((100, 0))
            pen.lineTo((100, 100))
            pen.lineTo((0, 100))
            pen.closePath()
            return pen.glyph()

        empty = TTGlyphPen(None).glyph()
        box_glyph = box()
        pen = TTGlyphPen({"box": box_glyph, ".notdef": empty})
        pen.addComponent("box", (1, 0, 0, 1, 0, 0))
        composite = pen.glyph()
        builder = FontBuilder(1000, isTTF=True)
        builder.setupGlyphOrder([".notdef", "box", "comp"])
        builder.setupCharacterMap({0x61: "box", 0x62: "comp"})
        builder.setupGlyf({".notdef": empty, "box": box_glyph, "comp": composite})
        builder.setupHorizontalMetrics(
            {".notdef": (500, 0), "box": (600, 0), "comp": (700, 0)}
        )
        builder.setupHorizontalHeader(ascent=800, descent=-200)
        builder.setupNameTable({"familyName": "Fixture", "styleName": "Regular"})
        builder.setupOS2()
        builder.setupPost()
        buffer = io.BytesIO()
        builder.font.save(buffer)
        return buffer.getvalue()

    def plan(self) -> dict:
        tpl = "tpl"
        return {
            "face": "Face",
            "template": tpl,
            "records": {
                tpl: {
                    "face": "Face",
                    "glyphs": (b"", b"boxes", b"comps"),
                    "widths": array("d", [1000, 600, 700]),
                }
            },
            "cid_of": {},
            "sources": [None, None, (tpl, 2)],
            "widths": [500.0, 500.0, 700.0],
            "text": [None, None, "甲"],
        }

    def test_weld_copies_placeholders_and_composite_components(self) -> None:
        try:
            import fontTools  # noqa: F401
        except ImportError:
            self.skipTest("fontTools not installed")
        data, problem = font_program.weld(self.plan(), lambda digest: self._program())
        self.assertEqual(problem, "")
        self.assertTrue(data)

    def test_a_component_past_the_two_byte_limit_is_refused(self) -> None:
        try:
            from fontTools.ttLib import TTFont
        except ImportError:
            self.skipTest("fontTools not installed")
        source = TTFont(io.BytesIO(self._program()))
        plan = self.plan()
        component = source["glyf"]["comp"].components[0]
        with mock.patch.object(font_program.pdf_font_plan, "allocate", return_value=None):
            with self.assertRaises(ValueError):
                font_program._component_cid(plan, "tpl", component, source)

    def test_an_unreadable_program_comes_back_as_a_problem(self) -> None:
        try:
            import fontTools  # noqa: F401
        except ImportError:
            self.skipTest("fontTools not installed")
        data, problem = font_program.weld(self.plan(), lambda digest: b"not a font")
        self.assertEqual(data, b"")
        self.assertTrue(problem)


class WeldCacheTest(unittest.TestCase):
    """The welded program is keyed by its inputs, so an unchanged book skips 61s.

    `weld` is patched out on purpose: these cases are about what the cache decides —
    hit, miss, invalidation, a corrupt entry — not about glyphs, which `PlanTest` and
    the real deliver runs cover.
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.object(font_program._config, "tmp_dir", return_value=self.tmp.name)
        patcher.start()
        self.addCleanup(patcher.stop)
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("BOOK_WELD_CACHE", None)

    def plan(self, template: str = "a" * 64, other: str = "b" * 64) -> dict:
        return font_plan.face_plans(
            [
                {
                    template: record(
                        "F", (1, 2), (500.0, 600.0), {1: "甲", 2: "乙"}, digest=template
                    ),
                    other: record("F", (1, 3), (500.0, 700.0), {1: "甲", 3: "丙"}, digest=other),
                }
            ]
        )[0]["F"]

    def weld(self, calls: list):
        def fake(plan, program):
            calls.append(plan["template"])
            return b"\x00\x01\x00\x00welded", ""

        return mock.patch.object(font_program, "weld", side_effect=fake)

    def test_the_second_call_reuses_the_stored_program(self) -> None:
        calls: list = []
        plan = self.plan()
        with self.weld(calls):
            first, problem, hit = font_program.welded_program(plan, lambda digest: b"")
            self.assertEqual(problem, "")
            self.assertFalse(hit)
            second, _problem, hit = font_program.welded_program(plan, lambda digest: b"")
        self.assertEqual(calls, ["a" * 64])
        self.assertTrue(hit)
        # the reuse has to hand back the bytes a weld produced, not an equivalent:
        # that is what keeps the delivered file byte-identical either way
        self.assertEqual(first, second)

    def test_one_changed_part_invalidates_the_key(self) -> None:
        calls: list = []
        with self.weld(calls):
            font_program.welded_program(self.plan(), lambda digest: b"")
            font_program.welded_program(self.plan(other="c" * 64), lambda digest: b"")
        self.assertEqual(len(calls), 2)

    def test_a_key_names_the_template_too(self) -> None:
        self.assertNotEqual(
            font_program.weld_key(self.plan(template="a" * 64)),
            font_program.weld_key(self.plan(template="d" * 64)),
        )

    def test_a_corrupt_entry_falls_back_to_welding(self) -> None:
        plan = self.plan()
        path = font_program.cache_path(font_program.weld_key(plan))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(b"not a font program")
        calls: list = []
        with self.weld(calls):
            data, problem, hit = font_program.welded_program(plan, lambda digest: b"")
        self.assertEqual(calls, ["a" * 64])
        self.assertFalse(hit)
        self.assertEqual(problem, "")
        # and the unusable entry is replaced, so the next run does reuse
        self.assertEqual(font_program.cached_program(font_program.weld_key(plan)), data)

    def test_the_hit_count_rides_on_the_pass_line_not_on_a_line_of_its_own(self) -> None:
        """A cache hit happens inside a pass: it must not read as a second pass.

        The count used to be logged the moment the programs were in hand, which put
        `复用上次焊接 …` in front of the pass's own `字体合并 …` line for the same artifact.
        A log reader sees two welds, and the artifact looks welded twice.
        """
        plan = self.plan()
        log = mock.Mock()
        result: dict = {"reason": ""}
        with self.weld([]):
            # the pass that fills the cache
            font_program.welded_program(plan, lambda digest: b"")
            welded = font_program.weld_all({"F": plan}, lambda digest: b"", log, "b.pdf", result)
        self.assertEqual(welded is None, False)
        self.assertEqual((result["reused"], result["reused_of"]), (1, 1))
        self.assertEqual(log.info.call_args_list, [])
        result.update(
            faces=1,
            programs_before=2,
            programs_after=1,
            stored_before=10,
            stored_after=5,
            before=100,
            after=60,
        )
        line = font_merge.summary_line("b.pdf", result)
        self.assertEqual(line.count("直接取自"), 1)
        self.assertIn("1/1 面直接取自", line)

    def test_a_fresh_weld_says_so_in_the_same_one_line(self) -> None:
        result = {
            "reason": "",
            "reused": 0,
            "reused_of": 2,
            "faces": 2,
            "programs_before": 4,
            "programs_after": 2,
            "stored_before": 10,
            "stored_after": 5,
            "before": 100,
            "after": 60,
        }
        line = font_merge.summary_line("b.pdf", result)
        self.assertNotIn("直接取自", line)
        self.assertIn("字体合并 b.pdf：2 面", line)

    def test_a_cache_that_cannot_be_written_is_not_a_failure(self) -> None:
        with mock.patch.object(font_program.os, "makedirs", side_effect=OSError("ro")):
            self.assertIsNone(font_program.store_program("key", b"\x00\x01\x00\x00x"))

    def test_a_face_that_cannot_be_welded_stops_the_pass(self) -> None:
        plan = self.plan()
        log = mock.Mock()
        result = {"reason": ""}
        with mock.patch.object(
            font_program, "welded_program", return_value=(b"", "bad", False)
        ):
            welded = font_program.weld_all({"F": plan}, lambda digest: b"", log, "b.pdf", result)
        self.assertIsNone(welded)
        self.assertIn("焊接失败", result["reason"])
        self.assertTrue(log.info.called)

    def test_the_switch_forces_a_fresh_weld(self) -> None:
        calls: list = []
        plan = self.plan()
        with self.weld(calls), mock.patch.dict(os.environ, {"BOOK_WELD_CACHE": "0"}):
            font_program.welded_program(plan, lambda digest: b"")
            font_program.welded_program(plan, lambda digest: b"")
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
