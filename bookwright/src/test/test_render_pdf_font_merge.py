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
import json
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

from lib import _stages  # noqa: E402 - after the path insert
from render import verify_pdf  # noqa: E402 - the Type3 reader the weld reuses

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


class WeldCacheTest(unittest.TestCase):
    """The welded program is keyed by its inputs, so an unchanged book skips 61s.

    `_weld` is patched out on purpose: these cases are about what the cache decides —
    hit, miss, invalidation, a corrupt entry — not about glyphs, which `PlanTest` and
    the real deliver runs cover.
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.object(font_merge._config, "tmp_dir", return_value=self.tmp.name)
        patcher.start()
        self.addCleanup(patcher.stop)
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("BOOK_WELD_CACHE", None)

    def plan(self, template: str = "a" * 64, other: str = "b" * 64) -> dict:
        return font_merge._plan(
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

        return mock.patch.object(font_merge, "_weld", side_effect=fake)

    def test_the_second_call_reuses_the_stored_program(self) -> None:
        calls: list = []
        plan = self.plan()
        with self.weld(calls):
            first, problem, hit = font_merge._face_program(plan, lambda digest: b"")
            self.assertEqual(problem, "")
            self.assertFalse(hit)
            second, _problem, hit = font_merge._face_program(plan, lambda digest: b"")
        self.assertEqual(calls, ["a" * 64])
        self.assertTrue(hit)
        # the reuse has to hand back the bytes a weld produced, not an equivalent:
        # that is what keeps the delivered file byte-identical either way
        self.assertEqual(first, second)

    def test_one_changed_part_invalidates_the_key(self) -> None:
        calls: list = []
        with self.weld(calls):
            font_merge._face_program(self.plan(), lambda digest: b"")
            font_merge._face_program(self.plan(other="c" * 64), lambda digest: b"")
        self.assertEqual(len(calls), 2)

    def test_a_key_names_the_template_too(self) -> None:
        self.assertNotEqual(
            font_merge.weld_key(self.plan(template="a" * 64)),
            font_merge.weld_key(self.plan(template="d" * 64)),
        )

    def test_a_corrupt_entry_falls_back_to_welding(self) -> None:
        plan = self.plan()
        path = font_merge.cache_path(font_merge.weld_key(plan))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(b"not a font program")
        calls: list = []
        with self.weld(calls):
            data, problem, hit = font_merge._face_program(plan, lambda digest: b"")
        self.assertEqual(calls, ["a" * 64])
        self.assertFalse(hit)
        self.assertEqual(problem, "")
        # and the unusable entry is replaced, so the next run does reuse
        self.assertEqual(font_merge.cached_program(font_merge.weld_key(plan)), data)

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
            font_merge._face_program(plan, lambda digest: b"")  # the pass that fills the cache
            welded = font_merge._weld_all({"F": plan}, lambda digest: b"", log, "b.pdf", result)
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

    def test_the_switch_forces_a_fresh_weld(self) -> None:
        calls: list = []
        plan = self.plan()
        with self.weld(calls), mock.patch.dict(os.environ, {"BOOK_WELD_CACHE": "0"}):
            font_merge._face_program(plan, lambda digest: b"")
            font_merge._face_program(plan, lambda digest: b"")
        self.assertEqual(len(calls), 2)


class AdoptionTest(unittest.TestCase):
    """The rule that lets a rewrite replace the merged file: three conditions, all needed.

    The before-side of the text check is the page text the split render already took, not
    a second extraction of the merged file, so the rule itself is pinned here:
    a code pointed at the wrong glyph has to read back as a different page of text, and a
    smaller file must not buy it an adoption.
    """

    def plan(self) -> dict:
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
        return plans["Face"]

    def read_back(self, plan: dict, digest: str, codes: list[int]) -> str:
        """What a reader copies for one part's run of codes, through the welded CMap."""
        mapping = plan["codes"][digest]
        return "".join(plan["text"][mapping[code]] or "" for code in codes)

    def test_an_intact_remap_reads_back_the_text_it_started_from(self) -> None:
        plan = self.plan()
        before = ["甲乙"]
        after = [self.read_back(plan, "a", [1, 2])]
        self.assertEqual(after, before)
        self.assertEqual(font_merge.adoption_problem(before, after, 100, 60), "")

    def test_one_code_pointed_at_the_wrong_glyph_fails_the_text_check(self) -> None:
        """A mis-weld must be a different character, not a smaller file.

        Every code is allocated per (outline, width, character); pointing one old code at
        another's new code is exactly what a wrong union would do, and it leaves the page
        count and the page order untouched — so the text comparison is the only condition
        that can catch it.
        """
        plan = self.plan()
        plan["codes"]["a"][1] = plan["codes"]["a"][2]  # code 1 now reads 乙's glyph
        before = ["甲乙"]
        after = [self.read_back(plan, "a", [1, 2])]
        self.assertNotEqual(after, before)
        self.assertEqual(
            font_merge.adoption_problem(before, after, 100, 60),
            "第 1 页文本不同（2 → 2 字符）",
        )

    def test_a_lost_page_fails_before_the_text_is_compared(self) -> None:
        self.assertEqual(
            font_merge.adoption_problem(["甲", "乙"], ["甲"], 100, 60),
            "页数变了（2 → 1）",
        )

    def test_a_reading_that_failed_is_no_reading(self) -> None:
        # `_texts` returns [] when the extractor raises: an empty after-side must not be
        # read as "no character changed" and adopt on the size alone
        self.assertEqual(font_merge.adoption_problem(["甲"], [], 100, 60), "页数变了（1 → 0）")

    def test_a_rewrite_that_is_not_smaller_is_not_adopted(self) -> None:
        self.assertEqual(font_merge.adoption_problem(["甲"], ["甲"], 60, 60), "没有更小")


class RecordTest(unittest.TestCase):
    """What one pass leaves beside the artifact: the block reads that file, not the log.

    The artifact block lives in `lib/_stages`, which may not import a renderer, so the
    decision has to survive as data — and the characters that stopped the pass have to
    come from the verifier's own Type3 scan rather than a second walk.
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def pdf(self, name: str = "book.pdf") -> str:
        from pypdf import PdfWriter

        path = os.path.join(self.tmp.name, name)
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with open(path, "wb") as handle:
            writer.write(handle)
        return path

    def written(self, path: str) -> dict:
        summary = os.path.join(os.path.dirname(path), _stages.WELD_SUMMARY)
        with open(summary, encoding="utf-8") as handle:
            return json.load(handle)["editions"]

    def test_an_applied_pass_is_recorded_without_a_character_scan(self) -> None:
        path = self.pdf()
        with mock.patch.object(font_merge, "_type3_characters") as scan:
            font_merge.record(path, {"applied": True, "reason": ""})
        scan.assert_not_called()
        entry = self.written(path)["book.pdf"]
        self.assertEqual(
            {key: entry[key] for key in ("applied", "reason", "type3")},
            {"applied": True, "reason": "", "type3": []},
        )
        # the verdict names the file it is about: a later build that rewrites the PDF
        # changes both numbers, which is what makes the verdict read as stale
        info = os.stat(path)
        self.assertEqual((entry["size"], entry["mtime_ns"]), (info.st_size, info.st_mtime_ns))

    def test_two_editions_keep_their_own_entry(self) -> None:
        first = self.pdf("book.pdf")
        second = self.pdf("book-print.pdf")
        font_merge.record(first, {"applied": True, "reason": ""})
        font_merge.record(second, font_merge.disabled_result())
        editions = self.written(first)
        self.assertTrue(editions["book.pdf"]["applied"])
        self.assertFalse(editions["book-print.pdf"]["applied"])
        self.assertIn(font_merge.SWITCH, editions["book-print.pdf"]["reason"])

    def test_a_refused_pass_names_the_characters_the_verifier_found(self) -> None:
        path = self.pdf()
        refused = {"applied": False, "reason": "有字体没有嵌入 TrueType 程序"}
        with (
            mock.patch.object(font_merge, "_weld_document", return_value=refused),
            mock.patch.object(verify_pdf, "type3_glyphs", return_value=["⑪", "⑫"]) as scan,
        ):
            font_merge.merge_fonts(path, [], [""])
        scan.assert_called_once()
        entry = self.written(path)["book.pdf"]
        self.assertFalse(entry["applied"])
        self.assertEqual(entry["type3"], ["⑪", "⑫"])

    def test_a_summary_that_cannot_be_written_is_not_a_failed_build(self) -> None:
        missing = os.path.join(self.tmp.name, "nope", "book.pdf")
        self.assertEqual(font_merge.record(missing, {"applied": False}), "")

    def test_the_last_writer_redates_the_verdict_it_did_not_reach(self) -> None:
        # the weld runs mid-pipeline; the outline, the links and the compression pass
        # all rewrite the file afterwards, so the verdict has to be re-dated or it
        # would never match the artifact the block reads
        path = self.pdf()
        font_merge.record(path, {"applied": True, "reason": ""})
        with open(path, "ab") as handle:
            handle.write(b"% rewrite\n")
        font_merge.restamp(path)
        entry = self.written(path)["book.pdf"]
        info = os.stat(path)
        self.assertEqual((entry["size"], entry["mtime_ns"]), (info.st_size, info.st_mtime_ns))
        self.assertTrue(entry["applied"])

    def test_restamping_a_file_nobody_welded_records_nothing(self) -> None:
        path = self.pdf()
        font_merge.restamp(path)
        summary = os.path.join(os.path.dirname(path), _stages.WELD_SUMMARY)
        self.assertFalse(os.path.exists(summary))


class SwitchTest(unittest.TestCase):
    def test_the_switch_is_read_through_the_config_and_defaults_off(self) -> None:
        # `enabled()` reads the environment first: a shell that exported it would make
        # this case pass for a reason it does not name
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BOOK_PDF_FONT_MERGE", None)
            with mock.patch.object(font_merge._config, "THRESHOLDS", {}):
                self.assertFalse(font_merge.enabled())
            with mock.patch.object(font_merge._config, "THRESHOLDS", {"pdf_font_merge": True}):
                self.assertTrue(font_merge.enabled())


if __name__ == "__main__":
    unittest.main()
