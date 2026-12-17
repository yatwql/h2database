#!/usr/bin/env python3
"""The weld's rewrite: one dictionary per face, the text it reads back, the verdict.

`render/pdf_font_merge.py` spends the plan and the programs (`render/pdf_font_plan.py`,
`render/pdf_font_program.py`) on the merged file. These cases pin what the rewrite states
and what it leaves behind: `/W` written in the flat form pypdf reads back; a `/ToUnicode`
of single-code entries only; a code the tables cannot explain refusing the rewrite instead
of guessing; the three conditions that let a rewrite replace the merged file; and the
verdict file a delivery block reads. The switch itself is read through `lib._config`,
never at import.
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

from lib import _config, _stages  # noqa: E402 - after the path insert
from render import verify_pdf  # noqa: E402 - the Type3 reader the weld reuses

font_merge = importlib.import_module("render.pdf_font_merge")
font_plan = importlib.import_module("render.pdf_font_plan")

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
        plans, problem = font_plan.face_plans(tables)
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
        # the verdict lives in the book's state, not beside the PDF: read it from there
        patcher = mock.patch.object(
            _config, "state_path", side_effect=lambda name: os.path.join(self.tmp.name, name)
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def pdf(self, name: str = "book.pdf") -> str:
        from pypdf import PdfWriter

        path = os.path.join(self.tmp.name, name)
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with open(path, "wb") as handle:
            writer.write(handle)
        return path

    def written(self) -> dict:
        summary = os.path.join(self.tmp.name, _stages.WELD_SUMMARY)
        with open(summary, encoding="utf-8") as handle:
            return json.load(handle)["editions"]

    def test_an_applied_pass_is_recorded_without_a_character_scan(self) -> None:
        path = self.pdf()
        with mock.patch.object(font_merge, "_type3_characters") as scan:
            font_merge.record(path, {"applied": True, "reason": ""})
        scan.assert_not_called()
        entry = self.written()["book.pdf"]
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
        editions = self.written()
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
        entry = self.written()["book.pdf"]
        self.assertFalse(entry["applied"])
        self.assertEqual(entry["type3"], ["⑪", "⑫"])

    def test_a_summary_that_cannot_be_written_is_not_a_failed_build(self) -> None:
        blocked = os.path.join(self.tmp.name, "blocked")
        with open(blocked, "wb") as handle:
            handle.write(b"not a directory")
        with mock.patch.object(
            _config, "state_path", side_effect=lambda name: os.path.join(blocked, name)
        ):
            self.assertEqual(font_merge.record(self.pdf(), {"applied": False}), "")

    def test_the_last_writer_redates_the_verdict_it_did_not_reach(self) -> None:
        # the weld runs mid-pipeline; the outline, the links and the compression pass
        # all rewrite the file afterwards, so the verdict has to be re-dated or it
        # would never match the artifact the block reads
        path = self.pdf()
        font_merge.record(path, {"applied": True, "reason": ""})
        with open(path, "ab") as handle:
            handle.write(b"% rewrite\n")
        font_merge.restamp(path)
        entry = self.written()["book.pdf"]
        info = os.stat(path)
        self.assertEqual((entry["size"], entry["mtime_ns"]), (info.st_size, info.st_mtime_ns))
        self.assertTrue(entry["applied"])

    def test_restamping_a_file_nobody_welded_records_nothing(self) -> None:
        path = self.pdf()
        font_merge.restamp(path)
        summary = os.path.join(self.tmp.name, _stages.WELD_SUMMARY)
        self.assertFalse(os.path.exists(summary))



class WeldDocumentEdgeTest(unittest.TestCase):
    class Ref:
        def __init__(self, obj):
            self.obj = obj

        def get_object(self):
            return self.obj

    class Form(dict):
        def __init__(self, subtype="/Form", resources=None):
            super().__init__()
            self["/Subtype"] = subtype
            if resources is not None:
                self["/Resources"] = resources
            self.written = None

        def write(self, data):
            self.written = data

    class FakePdf:
        class Array(list):
            pass

        class String(bytes):
            pass

        class Operator(str):
            pass

        class ContentStreamInstruction:
            def __init__(self, operands, operator):
                self.operands = operands
                self.operator = operator

        @staticmethod
        def unparse_content_stream(_out):
            return b"ok"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pdf = os.path.join(self.tmp.name, "book.pdf")
        with open(self.pdf, "wb") as handle:
            handle.write(b"x" * 100)
        log = mock.MagicMock()
        for patcher in (
            mock.patch.object(font_merge._log, "get_logger", return_value=log),
            mock.patch.object(
                _config, "state_path", side_effect=lambda name: os.path.join(self.tmp.name, name)
            ),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def backend(self, document):
        pdf = mock.MagicMock()
        pdf.open.return_value.__enter__.return_value = document
        return pdf

    def test_a_host_without_either_module_skips_the_merge(self):
        with mock.patch.object(font_merge.pdf_size, "available", return_value=None):
            result = font_merge._weld_document(self.pdf, [], [])
        self.assertEqual(result["reason"], "缺 pikepdf 或 fontTools")
        self.assertFalse(result["applied"])

    def test_a_plan_problem_abandons_the_pass_before_opening_the_file(self):
        with (
            mock.patch.object(font_merge.pdf_size, "available", return_value="1"),
            mock.patch.object(font_merge.pdf_font_map, "available", return_value="1"),
            mock.patch.object(
                font_merge.pdf_font_plan, "face_plans", return_value=({}, "面 problem")
            ),
        ):
            result = font_merge._weld_document(self.pdf, [], [])
        self.assertEqual(result["reason"], "面 problem")

    def test_a_face_whose_program_failed_leaves_the_document_alone(self):
        document = mock.Mock()
        with (
            mock.patch.object(font_merge.pdf_size, "available", return_value="1"),
            mock.patch.object(font_merge.pdf_font_map, "available", return_value="1"),
            mock.patch.object(
                font_merge.pdf_font_plan, "face_plans", return_value=({"Face": {}}, "")
            ),
            mock.patch.object(font_merge, "_backend", return_value=self.backend(document)),
            mock.patch.object(font_merge, "_fonts", return_value=({"d": 1}, lambda d: b"")),
            mock.patch.object(font_merge.pdf_font_program, "weld_all", return_value=None),
        ):
            result = font_merge._weld_document(self.pdf, [], [])
        self.assertFalse(result["applied"])

    def test_a_refused_rewrite_is_reported_without_saving(self):
        document = mock.Mock()
        with (
            mock.patch.object(font_merge.pdf_size, "available", return_value="1"),
            mock.patch.object(font_merge.pdf_font_map, "available", return_value="1"),
            mock.patch.object(
                font_merge.pdf_font_plan, "face_plans", return_value=({"Face": {}}, "")
            ),
            mock.patch.object(font_merge, "_backend", return_value=self.backend(document)),
            mock.patch.object(font_merge, "_fonts", return_value=({"d": 1}, lambda d: b"")),
            mock.patch.object(
                font_merge.pdf_font_program, "weld_all", return_value={"Face": b"p"}
            ),
            mock.patch.object(font_merge, "_write", return_value="内容流里出现了映射表解释不了的码位"),
        ):
            result = font_merge._weld_document(self.pdf, [], [])
        self.assertEqual(result["reason"], "内容流里出现了映射表解释不了的码位")

    def test_an_exception_is_reported_and_the_tmp_file_is_removed(self):
        tmp = self.pdf + ".merged-fonts.tmp"
        with open(tmp, "wb") as handle:
            handle.write(b"partial")
        document = mock.Mock()
        with (
            mock.patch.object(font_merge.pdf_size, "available", return_value="1"),
            mock.patch.object(font_merge.pdf_font_map, "available", return_value="1"),
            mock.patch.object(
                font_merge.pdf_font_plan, "face_plans", return_value=({"Face": {}}, "")
            ),
            mock.patch.object(font_merge, "_backend", return_value=self.backend(document)),
            mock.patch.object(font_merge, "_fonts", return_value=({"d": 1}, lambda d: b"")),
            mock.patch.object(
                font_merge.pdf_font_program, "weld_all", return_value={"Face": b"p"}
            ),
            mock.patch.object(font_merge, "_write", side_effect=RuntimeError("boom")),
        ):
            result = font_merge._weld_document(self.pdf, [], [])
        self.assertIn("改写失败", result["reason"])
        self.assertFalse(os.path.exists(tmp))

    def test_a_page_resource_without_fonts_has_none(self):
        page = mock.Mock()
        page.obj = {"/Resources": {}}
        self.assertEqual(font_merge._page_fonts(page), {})

    def test_page_fonts_are_inherited_from_the_parent(self):
        page = mock.Mock()
        page.obj = {"/Parent": {"/Resources": {"/Font": {"/F1": "font"}}}}
        self.assertEqual(font_merge._page_fonts(page), {"/F1": "font"})

    def test_a_page_with_no_resources_anywhere_has_no_fonts(self):
        page = mock.Mock()
        page.obj = {}
        self.assertEqual(font_merge._page_fonts(page), {})

    def test_a_font_without_descendants_or_a_program_has_none(self):
        self.assertIsNone(
            font_merge._program_of({"/Subtype": "/Type0", "/DescendantFonts": []})
        )
        self.assertIsNone(
            font_merge._program_of(
                {"/Subtype": "/Type0", "/DescendantFonts": [{"/FontDescriptor": {}}]}
            )
        )

    def test_a_program_stream_that_cannot_be_read_is_none(self):
        class Bad:
            def read_bytes(self):
                raise ValueError("bad")

        font = {
            "/Subtype": "/Type0",
            "/DescendantFonts": [{"/FontDescriptor": {"/FontFile2": Bad()}}],
        }
        self.assertIsNone(font_merge._program_of(font))

    def test_a_face_missing_its_program_is_reported(self):
        plan = {"Face": {"codes": {"d": {}}, "unmapped": 0}}
        self.assertEqual(
            font_merge._write(None, plan, {}, {}, {}), "面 Face 的程序不在文件里"
        )

    def test_a_page_whose_stream_cannot_be_re_spelled_abandons_the_write(self):
        plan = {"Face": {"codes": {"d": {}}, "unmapped": 0}}
        document = mock.Mock()
        document.pages = [mock.Mock()]
        with (
            mock.patch.object(font_merge, "_face_dictionary", return_value=object()),
            mock.patch.object(font_merge, "_rewrite_page", return_value=False),
        ):
            reason = font_merge._write(document, plan, {"Face": b"p"}, {"d": object()}, {})
        self.assertIn("映射表", reason)

    def test_a_page_without_resources_needs_no_rewrite(self):
        page = mock.Mock()
        page.obj = {}
        self.assertTrue(font_merge._rewrite_page(None, page, {}, {}))

    def test_a_page_whose_stream_cannot_be_parsed_is_not_rewritten(self):
        page = mock.Mock()
        page.obj = {"/Resources": {"/Font": {}}, "/Contents": None}
        with mock.patch.object(font_merge, "pikepdf_parse", return_value=None):
            self.assertFalse(font_merge._rewrite_page(None, page, {}, {}))

    def test_a_page_with_an_unexplained_code_is_not_rewritten(self):
        page = mock.Mock()
        page.obj = {"/Resources": {"/Font": {}}, "/Contents": None}
        with (
            mock.patch.object(font_merge, "pikepdf_parse", return_value=[]),
            mock.patch.object(font_merge, "_recode_stream", return_value=None),
        ):
            self.assertFalse(font_merge._rewrite_page(None, page, {}, {}))

    def test_page_resources_are_inherited_from_the_parent(self):
        page = mock.Mock()
        page.obj = {"/Parent": {"/Resources": {"/a": 1}}}
        self.assertEqual(font_merge._page_resources(page), {"/a": 1})

    def test_an_unparsable_stream_returns_none(self):
        pdf = mock.MagicMock()
        pdf.parse_content_stream.side_effect = ValueError("bad")
        with mock.patch.object(font_merge, "_backend", return_value=pdf):
            self.assertIsNone(font_merge.pikepdf_parse(None, None))

    def fake_stream(self, operands, operator):
        instruction = mock.Mock()
        instruction.operands = operands
        instruction.operator = operator
        return instruction

    def test_a_text_string_under_a_font_without_a_table_is_refused(self):
        pdf = self.FakePdf()
        inst = self.fake_stream([pdf.String(b"\x00\x01")], "Tj")
        with mock.patch.object(font_merge, "_backend", return_value=pdf):
            self.assertIsNone(font_merge._recode_stream([inst], {}, None))

    def test_a_string_with_an_unexplained_code_is_refused(self):
        pdf = self.FakePdf()
        inst = self.fake_stream([pdf.String(b"\x00\x05")], "Tj")
        with mock.patch.object(font_merge, "_backend", return_value=pdf):
            self.assertIsNone(font_merge._recode_stream([inst], {"": {1: 2}}, None))

    def test_text_operands_are_re_spelled_by_type(self):
        pdf = self.FakePdf()
        with mock.patch.object(font_merge, "_backend", return_value=pdf):
            arr = pdf.Array([pdf.String(b"\x00\x01")])
            self.assertIsInstance(font_merge._recode_operand(arr, {1: 2}), pdf.Array)
            self.assertIsNone(font_merge._recode_operand(arr, {}))
            self.assertEqual(font_merge._recode_operand(7, {}), 7)
            self.assertIsInstance(
                font_merge._recode_operand(pdf.String(b"\x00\x01"), {1: 2}), pdf.String
            )

    def test_forms_are_rewritten_or_refused_by_what_they_carry(self):
        good = self.Form(resources={"/Font": {"/F1": {"dummy": 1}}})
        skip_nonform = self.Form(subtype="/Image")
        skip_nores = self.Form(resources=None)
        no_font = self.Form(resources={"/Font": {}})
        resources = {
            "/XObject": {"/A": skip_nonform, "/B": skip_nores, "/C": no_font, "/D": good}
        }
        with (
            mock.patch.object(font_merge, "pikepdf_parse", return_value=[]),
            mock.patch.object(font_merge, "_digest_of", return_value="d"),
            mock.patch.object(font_merge, "_recode_stream", return_value=b"new"),
        ):
            self.assertTrue(font_merge._rewrite_forms(None, resources, {"d": {}}))
        self.assertEqual(good.written, b"new")

    def test_a_form_whose_stream_cannot_be_parsed_is_refused(self):
        form = self.Form(resources={"/Font": {"/F1": {}}})
        with mock.patch.object(font_merge, "pikepdf_parse", return_value=None):
            self.assertFalse(
                font_merge._rewrite_forms(None, {"/XObject": {"/A": form}}, {})
            )

    def test_a_form_with_an_unexplained_code_is_refused(self):
        form = self.Form(resources={"/Font": {"/F1": {}}})
        with (
            mock.patch.object(font_merge, "pikepdf_parse", return_value=[]),
            mock.patch.object(font_merge, "_digest_of", return_value="d"),
            mock.patch.object(font_merge, "_recode_stream", return_value=None),
        ):
            self.assertFalse(
                font_merge._rewrite_forms(None, {"/XObject": {"/A": form}}, {})
            )

    def test_a_text_gap_with_no_differing_page_still_names_the_cause(self):
        self.assertEqual(font_merge._text_gap(["a"], ["a"]), "逐页文本不同")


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
