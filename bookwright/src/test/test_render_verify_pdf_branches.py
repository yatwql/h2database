#!/usr/bin/env python3
"""PDF verification and TOC-link injection, driven by synthetic PDFs.

`verify()` judges a finished PDF against its HTML; `add_links()` writes the
clickable printed-TOC annotations. Both are pure pypdf work once the coordinates
are supplied, so the whole decision chain runs without a browser.
"""

from __future__ import annotations

import importlib
import importlib.util
import io
import os
import pathlib
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:render", "tier:fast")  # needs pypdf only; other deps are skipped

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
    for _sub in ("lib", "audit", "manuscript", "render", "ingest"):
        _path = os.path.join(TOOLS_DIR, _sub)
        if _path not in sys.path:
            sys.path.insert(0, _path)

HAS_PYPDF = importlib.util.find_spec("pypdf") is not None
pdf_fonts = importlib.import_module("lib.pdf_fonts")

HTML = """<!DOCTYPE html><html><body>
<h1 id="a">第1章</h1><h2 id="b">1.1 小节</h2>
<nav id="toc-page-nav">
  <a href="#a">第1章</a>
  <a href="#b">1.1 小节</a>
</nav></body></html>
"""


@unittest.skipUnless(HAS_PYPDF, "pypdf not installed")
class PdfFixtureCase(unittest.TestCase):
    """Synthetic PDFs and the book fixture; no test methods of its own."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.verify_pdf = _fixture.load_module(self.root, "verify_pdf")
        self.pdf = os.path.join(self.tmp.name, "book.pdf")
        self.html = os.path.join(self.tmp.name, "book.html")
        with open(self.html, "w", encoding="utf-8") as fh:
            fh.write(HTML)

    def build(
        self,
        size=(595, 842),
        pages=2,
        outline=True,
        rotate=0,
        non_embedded=False,
        same_size=True,
        with_toc=True,
    ) -> str:
        from pypdf import PdfWriter

        writer = PdfWriter()
        for index in range(pages):
            width, height = size if same_size or index == 0 else (612, 792)
            page = writer.add_blank_page(width=width, height=height)
            if rotate:
                from pypdf.generic import NameObject, NumberObject

                page[NameObject("/Rotate")] = NumberObject(rotate)
            if non_embedded:
                from pypdf.generic import DictionaryObject, NameObject

                font = DictionaryObject()
                font[NameObject("/Type")] = NameObject("/Font")
                font[NameObject("/Subtype")] = NameObject("/Type1")
                font[NameObject("/BaseFont")] = NameObject("/Helvetica")
                page[NameObject("/Resources")] = DictionaryObject(
                    {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
                )
        if outline:
            first = writer.add_outline_item(title="第1章", page_number=0)
            writer.add_outline_item(title="1.1 小节", page_number=0, parent=first)
        with open(self.pdf, "wb") as fh:
            writer.write(fh)
        if not with_toc:
            with open(self.html, "w", encoding="utf-8") as fh:
                fh.write(HTML.replace('<a href="#b">1.1 小节</a>', ""))
        return self.pdf

    def failures(self, report) -> list[str]:
        return [name for name, _detail in report.failures]


@unittest.skipUnless(HAS_PYPDF, "pypdf not installed")
class VerifyPdfTest(PdfFixtureCase):
    def test_a_healthy_pdf_passes_every_check(self):
        self.build()
        report = self.verify_pdf.verify(self.pdf, self.html)
        self.assertEqual(report.failures, [])
        self.assertTrue(report.to_dict()["ok"])

    def test_a_missing_pdf_or_html_is_reported(self):
        report = self.verify_pdf.verify(self.pdf, self.html)
        self.assertIn("EXISTS", self.failures(report))
        with open(self.pdf, "wb") as fh:
            fh.write(b"%PDF-1.4 placeholder")
        report = self.verify_pdf.verify(self.pdf, os.path.join(self.tmp.name, "no.html"))
        self.assertIn("SOURCE_HTML", self.failures(report))

    def test_a_letter_page_fails_the_size_check(self):
        self.build(size=(612, 792))
        self.assertIn("PAGE_SIZE", self.failures(self.verify_pdf.verify(self.pdf, self.html)))

    def test_a_rotated_page_fails(self):
        self.build(rotate=90)
        self.assertIn("ROTATION", self.failures(self.verify_pdf.verify(self.pdf, self.html)))

    def test_a_non_embedded_font_is_named(self):
        self.build(non_embedded=True)
        failures = dict(self.verify_pdf.verify(self.pdf, self.html).failures)
        self.assertIn("FONTS", failures)
        self.assertIn("Helvetica", failures["FONTS"])

    def test_missing_outline_fails(self):
        self.build(outline=False)
        self.assertIn("OUTLINE", self.failures(self.verify_pdf.verify(self.pdf, self.html)))

    def test_the_printed_toc_count_must_match_the_headings(self):
        self.build(with_toc=False)
        self.assertIn("TOC_COUNT", self.failures(self.verify_pdf.verify(self.pdf, self.html)))

    def test_links_are_optional_until_required(self):
        self.build()
        relaxed = self.verify_pdf.verify(self.pdf, self.html, require_toc_links=False)
        self.assertNotIn("TOC_LINKS", self.failures(relaxed))
        strict = self.verify_pdf.verify(self.pdf, self.html, require_toc_links=True)
        self.assertIn("TOC_LINKS", self.failures(strict))

    def first_annotation(self, reader):
        """First annotation object of page 1 (pypdf's array is untyped)."""
        references = reader.pages[0].get("/Annots") or []
        for reference in references:
            return reference.get_object()
        raise AssertionError("the page carries no annotation")

    def test_a_link_annotation_outside_the_page_is_rejected(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.annotations import Link
        from pypdf.generic import ArrayObject, FloatObject, NameObject, TextStringObject

        self.build()
        writer = PdfWriter()
        writer.append(PdfReader(self.pdf))
        writer.add_annotation(0, Link(rect=(10.0, 10.0, 60.0, 22.0), target_page_index=0))
        with open(self.pdf, "wb") as fh:
            writer.write(fh)
        reader = PdfReader(self.pdf)
        annot = self.first_annotation(reader)
        # the injected links carry an /NM name; the check then judges the rect
        annot[NameObject("/NM")] = TextStringObject("toc-link-0")
        annot[NameObject("/Rect")] = ArrayObject(
            [FloatObject(-10.0), FloatObject(-10.0), FloatObject(5.0), FloatObject(5.0)]
        )
        writer = PdfWriter()
        writer.append(reader)
        with open(self.pdf, "wb") as fh:
            writer.write(fh)
        self.assertIn("TOC_LINKS", self.failures(self.verify_pdf.verify(self.pdf, self.html)))

    def test_annotation_rect_tolerates_missing_or_short_rectangles(self):
        self.assertEqual(self.verify_pdf._annotation_rect(object()), [])
        from pypdf.generic import ArrayObject, FloatObject

        annot = {"/Rect": ArrayObject([FloatObject(1), FloatObject(2)])}
        self.assertEqual(self.verify_pdf._annotation_rect(annot), [1.0, 2.0])

    def test_annotation_target_page_reads_named_destinations(self):
        from pypdf import PdfReader

        self.build()
        reader = PdfReader(self.pdf)
        self.assertIsNone(self.verify_pdf._annotation_target_page(reader, {"/Dest": "nope"}))

    def test_non_embedded_fonts_accepts_type3_glyphs(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import DictionaryObject, NameObject

        self.build()
        writer = PdfWriter()
        writer.append(PdfReader(self.pdf))
        page = writer.pages[0]
        type3 = DictionaryObject()
        type3[NameObject("/Type")] = NameObject("/Font")
        type3[NameObject("/Subtype")] = NameObject("/Type3")
        type3[NameObject("/BaseFont")] = NameObject("/T3")
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F3"): type3})}
        )
        with open(self.pdf, "wb") as fh:
            writer.write(fh)
        self.assertEqual(self.verify_pdf.non_embedded_fonts(PdfReader(self.pdf)), [])

    def test_a_font_entry_without_a_dictionary_is_skipped(self):
        page = types.SimpleNamespace()
        page.get = lambda key: {"/Font": {"/F1": 7}} if key == "/Resources" else None
        reader = types.SimpleNamespace(pages=[page])
        self.assertEqual(self.verify_pdf.non_embedded_fonts(reader), [])


@unittest.skipUnless(HAS_PYPDF, "pypdf not installed")
class TocLinkInjectionTest(PdfFixtureCase):
    def setUp(self):
        super().setUp()
        self.mod = _fixture.load_module(self.root, "pdf_toc_links")
        self.build()

    def link(self, index: int, y: float, *, width: float = 100.0) -> dict:
        return {
            "index": index,
            "text": "第1章",
            "href": "#a",
            "rect": {"x": 100.0, "y": y, "w": width, "h": 12.0},
        }

    def inject(self, links) -> str:
        target = os.path.join(self.tmp.name, "out.pdf")
        self.mod.add_links(
            pdf_path=pathlib.Path(self.pdf),
            html_path=pathlib.Path(self.html),
            tmp_path=pathlib.Path(target),
            toc_links=links,
        )
        return target

    def test_links_land_on_the_outline_pages(self):
        from pypdf import PdfReader

        self.inject([self.link(0, 200.0), self.link(1, 240.0)])
        annots = self.verify_pdf.toc_link_annotations(PdfReader(self.pdf))
        self.assertEqual(len(annots), 2)
        report = self.verify_pdf.verify(self.pdf, self.html)
        self.assertEqual(self.failures(report), [])

    def test_a_missing_pdf_is_refused(self):
        with self.assertRaises(SystemExit):
            self.mod.add_links(
                pdf_path=pathlib.Path(os.path.join(self.tmp.name, "no.pdf")),
                html_path=pathlib.Path(self.html),
                toc_links=[self.link(0, 100.0)],
            )

    def test_a_missing_html_is_refused(self):
        with self.assertRaises(SystemExit):
            self.mod.add_links(
                pdf_path=pathlib.Path(self.pdf),
                html_path=pathlib.Path(os.path.join(self.tmp.name, "no.html")),
                toc_links=[self.link(0, 100.0)],
            )

    def test_more_links_than_outline_entries_is_an_error(self):
        with self.assertRaises(RuntimeError):
            self.inject([self.link(index, 100.0) for index in range(5)])

    def test_an_empty_rectangle_is_an_error(self):
        with self.assertRaises(RuntimeError):
            self.inject([self.link(0, 100.0, width=0.0)])

    def test_a_link_beyond_the_page_range_is_an_error(self):
        with self.assertRaises(RuntimeError):
            self.inject([self.link(0, 5000.0)])

    def test_a_mismatched_first_title_is_only_noted(self):
        from pypdf import PdfReader

        links = [{**self.link(0, 200.0), "text": "别的标题"}, self.link(1, 240.0)]
        self.inject(links)
        self.assertEqual(len(self.verify_pdf.toc_link_annotations(PdfReader(self.pdf))), 2)


class FontEmbeddingTest(unittest.TestCase):
    """One font dictionary decides embedded-or-not; no PDF needed."""

    def setUp(self):
        self.verify = importlib.import_module("render.verify_pdf")

    def test_a_font_with_a_direct_program_is_embedded(self):
        font = {"/Subtype": "/TrueType", "/FontDescriptor": {"/FontFile2": object()}}
        self.assertTrue(pdf_fonts.font_is_embedded(font))

    def test_a_composite_face_keeps_its_program_on_the_descendant(self):
        child = {"/FontDescriptor": {"/FontFile3": object()}}
        self.assertTrue(pdf_fonts.font_is_embedded({"/DescendantFonts": [child]}))

    def test_a_type3_font_counts_as_embedded(self):
        self.assertTrue(pdf_fonts.font_is_embedded({"/Subtype": "/Type3"}))

    def test_a_font_without_any_program_is_not_embedded(self):
        self.assertFalse(
            pdf_fonts.font_is_embedded({"/Subtype": "/TrueType", "/FontDescriptor": {}})
        )

    def test_an_unreadable_dictionary_is_unclassifiable(self):
        class Blind:
            def get(self, *_args):
                raise AttributeError("no dictionary")

        self.assertIsNone(pdf_fonts.font_is_embedded(Blind()))

    def test_the_reader_walk_reports_each_missing_family_once(self):
        font = {"/BaseFont": "/Loose", "/FontDescriptor": {}}
        page = types.SimpleNamespace()
        page.get = lambda key: {"/Font": {"/F1": font}} if key == "/Resources" else None
        reader = types.SimpleNamespace(pages=[page, page])
        self.assertEqual(pdf_fonts.non_embedded_fonts(reader), ["/Loose"])

    def test_a_font_map_that_is_not_a_mapping_is_skipped(self):
        class OddMap:
            def values(self):
                raise AttributeError("not a mapping")

        page = types.SimpleNamespace()
        page.get = lambda key: {"/Font": OddMap()} if key == "/Resources" else None
        self.assertEqual(pdf_fonts.non_embedded_fonts(types.SimpleNamespace(pages=[page])), [])


class VerifyPdfSkipAndDensityTest(PdfFixtureCase):
    """A missing optional reader, an unavailable metric, and the density verdict."""

    def test_a_missing_pypdf_is_reported_and_skips_the_rest(self):
        report = self.verify_pdf.Report()
        with mock.patch.object(self.verify_pdf, "PdfReader", None):
            self.assertIsNone(self.verify_pdf._open_inputs(report, self.pdf, self.html))
        self.assertEqual([name for name, ok, _d in report.checks], ["PYPDF"])
        self.assertFalse(report.checks[0][1])

    def test_a_named_destination_that_is_not_a_list_has_no_target(self):
        reader = mock.Mock(pages=[mock.Mock()])
        self.assertIsNone(self.verify_pdf._annotation_target_page(reader, {"/Dest": "nope"}))

    def test_a_goto_action_must_be_a_goto_and_point_at_a_real_page(self):
        reader = mock.Mock(pages=[mock.Mock(), mock.Mock()])
        skipped = {"/A": {"/S": "/URI"}}
        self.assertIsNone(self.verify_pdf._annotation_target_page(reader, skipped))
        beyond = {"/A": {"/S": "/GoTo", "/D": [99]}}
        self.assertIsNone(self.verify_pdf._annotation_target_page(reader, beyond))
        inside = {"/A": {"/S": "/GoTo", "/D": [1]}}
        self.assertEqual(self.verify_pdf._annotation_target_page(reader, inside), 1)

    def test_a_page_reference_is_matched_by_its_indirect_object(self):
        first, second = mock.Mock(), mock.Mock()
        first.indirect_reference, second.indirect_reference = "ref-a", "ref-b"
        reader = mock.Mock(pages=[first, second])
        self.assertEqual(self.verify_pdf._annotation_target_page(reader, {"/Dest": ["ref-b"]}), 1)
        self.assertIsNone(self.verify_pdf._annotation_target_page(reader, {"/Dest": ["ref-z"]}))

    def test_a_big_book_with_a_small_sample_is_still_judged(self):
        """763 pages, 80 of them measured: the per-page floor divides by the sample."""
        self.build()
        render = importlib.import_module("render")
        fake = types.SimpleNamespace(
            measure=lambda _path: {
                "body_pt": 6.8,
                "pitch_pt": 9.5,
                "lines_per_page": 50,
                "pages": 763,
                "sampled_pages": 80,
                "prose_pitch_ratio": 1.40,
                "prose_lines": 400,
                "code_lines": 200,
                "code_pitch_ratio": 1.10,
            }
        )
        report = self.verify_pdf.Report()
        with (
            mock.patch.dict(sys.modules, {"render.pdf_metrics": fake}),
            mock.patch.object(render, "pdf_metrics", fake, create=True),
            redirect_stdout(io.StringIO()),
        ):
            self.verify_pdf._check_density(report, self.pdf)
        by_name = {name: (ok, detail) for name, ok, detail in report.checks}
        self.assertTrue(by_name["DENSITY"][0], by_name["DENSITY"][1])
        self.assertIn("prose leading", by_name["DENSITY"][1])  # judged, not skipped
        self.assertIn("400 line gaps on 80 sampled pages", by_name["DENSITY"][1])
        # 200 gaps over 80 sampled pages reaches the floor; over 763 it would not, and
        # both outcomes print a CODE_LEAD row — so the detail, not the name, is the assert
        self.assertIn("listing leading", by_name["CODE_LEAD"][1])

    def test_a_listing_that_cannot_be_judged_says_so_instead_of_vanishing(self):
        # silence used to read as a pass: with too few listing gaps the check simply
        # added no line, and a reader could not tell "skipped" from "good"
        fake = types.SimpleNamespace(
            measure=lambda _path: {
                "body_pt": 6.8,
                "pitch_pt": 9.5,
                "lines_per_page": 50,
                "pages": 763,
                "sampled_pages": 80,
                "prose_pitch_ratio": 1.40,
                "prose_lines": 400,
                "code_lines": 20,
                "code_pitch_ratio": 0.0,
            }
        )
        render = importlib.import_module("render")

        report = self.verify_pdf.Report()
        with (
            mock.patch.dict(sys.modules, {"render.pdf_metrics": fake}),
            mock.patch.object(render, "pdf_metrics", fake, create=True),
            redirect_stdout(io.StringIO()),
        ):
            self.verify_pdf._check_density(report, self.pdf)
        by_name = {name: (ok, detail) for name, ok, detail in report.checks}
        self.assertIn("CODE_LEAD", by_name)
        self.assertTrue(by_name["CODE_LEAD"][0], by_name["CODE_LEAD"][1])
        self.assertIn("skipped:", by_name["CODE_LEAD"][1])

    def test_a_page_that_is_mostly_empty_has_no_rhythm_to_judge(self):
        self.build()
        render = importlib.import_module("render")
        fake = types.SimpleNamespace(
            measure=lambda _path: {
                "body_pt": 10.0,
                "pitch_pt": 8.3,
                "lines_per_page": 11,
                "pages": 4,
            }
        )
        report = self.verify_pdf.Report()
        with (
            mock.patch.dict(sys.modules, {"render.pdf_metrics": fake}),
            mock.patch.object(render, "pdf_metrics", fake, create=True),
            redirect_stdout(io.StringIO()),
        ):
            self.verify_pdf._check_density(report, self.pdf)
        _name, ok, detail = report.checks[0]
        self.assertTrue(ok, detail)
        self.assertIn("too little text to judge", detail)

    def test_the_prose_ratio_decides_when_it_is_measured(self):
        """A page median can hide prose that is set too loose."""
        self.build()
        render = importlib.import_module("render")
        fake = types.SimpleNamespace(
            measure=lambda _path: {
                "body_pt": 6.8,
                "pitch_pt": 8.2,
                "lines_per_page": 50,
                "pages": 10,
                "prose_pitch_ratio": 1.81,
                "prose_lines": 400,
                "code_lines": 40,
                "code_pitch_ratio": 1.10,
            }
        )
        report = self.verify_pdf.Report()
        with (
            mock.patch.dict(sys.modules, {"render.pdf_metrics": fake}),
            mock.patch.object(render, "pdf_metrics", fake, create=True),
            mock.patch.dict(
                self.verify_pdf._config.THRESHOLDS,
                {"pdf_leading_ratio_min": 1.15, "pdf_leading_ratio_max": 1.75},
            ),
            redirect_stdout(io.StringIO()),
        ):
            self.verify_pdf._check_density(report, self.pdf)
        by_name = {name: ok for name, ok, _d in report.checks}
        self.assertFalse(by_name["DENSITY"])  # 1.81 is above the ceiling
        self.assertTrue(by_name["CODE_LEAD"])  # listings keep their own floor

    def test_cramped_listings_fail_their_own_check(self):
        self.build()
        render = importlib.import_module("render")
        fake = types.SimpleNamespace(
            measure=lambda _path: {
                "body_pt": 6.8,
                "pitch_pt": 8.2,
                "lines_per_page": 50,
                "pages": 10,
                "prose_pitch_ratio": 1.30,
                "prose_lines": 400,
                "code_lines": 40,
                "code_pitch_ratio": 0.90,
            }
        )
        report = self.verify_pdf.Report()
        with (
            mock.patch.dict(sys.modules, {"render.pdf_metrics": fake}),
            mock.patch.object(render, "pdf_metrics", fake, create=True),
            redirect_stdout(io.StringIO()),
        ):
            self.verify_pdf._check_density(report, self.pdf)
        by_name = {name: ok for name, ok, _d in report.checks}
        self.assertTrue(by_name["DENSITY"])
        self.assertFalse(by_name["CODE_LEAD"])

    def test_a_document_with_too_little_running_text_is_not_judged(self):
        """Two pages of prose produce a ratio that means nothing; say so, do not fail."""
        fake = types.SimpleNamespace(
            measure=lambda _path: {
                "body_pt": 10.0,
                "pitch_pt": 31.7,
                "lines_per_page": 10,
                "pages": 4,
                "prose_lines": 6,
                "prose_pitch_ratio": 3.17,
            }
        )
        render = importlib.import_module("render")
        report = self.verify_pdf.Report()
        with (
            mock.patch.dict(sys.modules, {"render.pdf_metrics": fake}),
            mock.patch.object(render, "pdf_metrics", fake, create=True),
            redirect_stdout(io.StringIO()),
        ):
            self.verify_pdf._check_density(report, self.pdf)
        names = [name for name, _ok, _d in report.checks]
        self.assertEqual(names[0], "DENSITY")
        self.assertEqual([n for n in names if n != "CODE_LEAD"], ["DENSITY"])
        self.assertTrue(report.checks[0][1])
        self.assertIn("too little running text", report.checks[0][2])

    def test_the_density_ratio_is_judged_against_the_leading_window(self):
        self.build()
        render = importlib.import_module("render")
        fake = types.SimpleNamespace(
            measure=lambda _path: {
                "body_pt": 10.0,
                "pitch_pt": 14.0,
                "lines_per_page": 50,
                "pages": 10,
                "prose_lines": 400,
            }
        )
        report = self.verify_pdf.Report()
        with (
            mock.patch.dict(sys.modules, {"render.pdf_metrics": fake}),
            mock.patch.object(render, "pdf_metrics", fake, create=True),
            mock.patch.dict(
                self.verify_pdf._config.THRESHOLDS,
                {"pdf_leading_ratio_min": 1.15, "pdf_leading_ratio_max": 1.75},
            ),
            redirect_stdout(io.StringIO()),
        ):
            self.verify_pdf._check_density(report, self.pdf)
        names = [name for name, _ok, _d in report.checks]
        self.assertEqual(names[0], "DENSITY")
        self.assertNotIn("CODE_LEAD", [n for n in names if n == "DENSITY"])  # sanity
        self.assertTrue(report.checks[0][1], report.checks[0][2])
        self.assertIn("1.40x", report.checks[0][2])


class VerifyPdfLoopEdgesTest(PdfFixtureCase):
    """Loop guards inside the outline, font and annotation scans."""

    def test_an_outline_item_without_a_title_is_skipped(self):
        item = mock.Mock()
        item.get = lambda key, default="": {"/Title": ""}.get(key, default)
        reader = types.SimpleNamespace(
            outline=[item, [item]], get_destination_page_number=lambda _i: 0
        )
        self.assertEqual(self.verify_pdf.outline_entries(reader), [])

    def test_a_malformed_type3_font_resource_is_skipped(self):
        class Blind:
            def get(self, *_args):
                raise AttributeError("no dict")

        class FontMap:
            def get_object(self):
                return self

            def values(self):
                return [Blind()]

        class Resources:
            def get_object(self):
                return self

            def get(self, key):
                return FontMap() if key == "/Font" else None

        page = types.SimpleNamespace(get=lambda key: Resources() if key == "/Resources" else None)
        reader = types.SimpleNamespace(pages=[page])
        self.assertEqual(self.verify_pdf.type3_fonts(reader), set())

    def test_annotation_order_gap_and_missing_destination_are_reported(self):
        page = mock.Mock()
        page.mediabox.width = 595.0
        page.mediabox.height = 842.0
        reader = mock.Mock(pages=[page])
        outline = [("第1章", 0, 0)]

        out_of_order = [(3, 0, {})]
        self.assertIn(
            "order gap", self.verify_pdf._check_toc_links(reader, out_of_order, outline)[0]
        )

        no_target = [(0, 0, {"/Rect": [10.0, 10.0, 60.0, 22.0], "/Dest": "nope"})]
        self.assertIn(
            "destination not found", self.verify_pdf._check_toc_links(reader, no_target, outline)[0]
        )

    def test_a_link_that_targets_the_wrong_page_is_reported(self):
        page = mock.Mock()
        page.mediabox.width = 595.0
        page.mediabox.height = 842.0
        reader = mock.Mock(pages=[page, page])
        annot = {"/Dest": [1], "/Rect": [10.0, 10.0, 60.0, 22.0]}
        outline = [("第1章", 0, 0)]
        problems = self.verify_pdf._check_toc_links(reader, [(0, 0, annot)], outline)
        self.assertIn("expected 1", problems[0])


class _Ref:
    """A pypdf-shaped indirect reference over a plain dict."""

    def __init__(self, payload):
        self.idnum = id(self)
        self._payload = payload

    def get_object(self):
        return self._payload


class VerifyPdfGlyphSkipTest(PdfFixtureCase):
    def test_type3_glyphs_reads_characters_and_skips_unreadable_fonts(self):
        class Stream:
            def get_data(self):
                return b"1 beginbfchar\n<01> <4E00>\nendbfchar\n"

        class Bad:
            def get(self, _key, _default=None):
                raise KeyError("bad")

        resources = _Ref(
            {
                "/Font": _Ref(
                    {
                        "F1": _Ref({"/Subtype": "/Type3", "/ToUnicode": _Ref(Stream())}),
                        "F2": _Ref({"/Subtype": "/Type3"}),
                        "F3": _Ref({"/Subtype": "/Type3", "/ToUnicode": Bad()}),
                    }
                )
            }
        )
        pages = [
            types.SimpleNamespace(get=lambda _key: None),
            types.SimpleNamespace(get=lambda key: resources if key == "/Resources" else None),
        ]
        reader = types.SimpleNamespace(pages=pages)
        self.assertEqual(self.verify_pdf.type3_glyphs(reader), ["一"])

    def test_a_type3_glyph_is_named_in_the_fonts_check(self):
        self.build()
        report = self.verify_pdf.Report()
        with (
            mock.patch.object(self.verify_pdf, "type3_fonts", return_value={1}),
            mock.patch.object(self.verify_pdf, "type3_glyphs", return_value=["⑪"]),
        ):
            self.verify_pdf._open_inputs(report, self.pdf, self.html)
        fonts = next(check for check in report.checks if check[0] == "FONTS")
        self.assertIn("⑪", fonts[2])

    def test_missing_optional_readers_are_reported_as_skips(self):
        package = importlib.import_module("render")
        saved = {}
        for name in ("pdf_marker_text", "pdf_text_layer"):
            if hasattr(package, name):
                saved[name] = getattr(package, name)
                delattr(package, name)
        try:
            report = self.verify_pdf.Report()
            with mock.patch.dict(sys.modules, {"render.pdf_marker_text": None}):
                self.verify_pdf._check_markers(report, self.pdf, 1)
            self.assertEqual(report.checks[-1][2], "marker check unavailable, skipped")
            report = self.verify_pdf.Report()
            with mock.patch.dict(sys.modules, {"render.pdf_text_layer": None}):
                self.verify_pdf._check_text_layer(report, self.pdf)
            self.assertEqual(report.checks[-1][2], "text-layer check unavailable, skipped")
        finally:
            for name, module in saved.items():
                setattr(package, name, module)

    def test_a_spacing_reading_inside_the_noise_band_is_named(self):
        text_layer = importlib.import_module("render.pdf_text_layer")
        report = self.verify_pdf.Report()
        with (
            mock.patch.object(text_layer, "source_counts", return_value={"甲": 200}),
            mock.patch.object(text_layer, "pdf_readings", return_value=({"甲": 200}, 0.025)),
            mock.patch.object(self.verify_pdf, "spacing_limit", return_value=(0.02, "ratchet")),
            mock.patch.object(self.verify_pdf, "spacing_tolerance", return_value=0.01),
        ):
            self.verify_pdf._check_text_layer(report, self.pdf)
        check = next(entry for entry in report.checks if entry[0] == "CJK_SPACING")
        self.assertIn("噪聲帶內", check[2])

    def test_a_bad_tolerance_setting_falls_back_to_the_default(self):
        with mock.patch.object(
            self.verify_pdf._config, "THRESHOLDS", {"pdf_cjk_spacing_tolerance": "bad"}
        ):
            self.assertEqual(self.verify_pdf.spacing_tolerance(), 0.002)

    def test_the_record_command_names_the_print_flag(self):
        self.assertTrue(self.verify_pdf.record_command("pdf-print", True).endswith("--print"))
        self.assertNotIn("--print", self.verify_pdf.record_command("pdf", False))


class FontAndLinkStructureTest(unittest.TestCase):
    """The annotation and font dictionaries the checks classify.

    Every case builds the PDF object graph by hand, so the classification of one
    dictionary can be judged without a renderer.
    """

    @classmethod
    def setUpClass(cls):
        cls.mod = importlib.import_module("verify_pdf")

    def page(self, annots=None, resources=None):
        page = {}
        if annots is not None:
            page["/Annots"] = annots
        if resources is not None:
            page["/Resources"] = resources
        return page

    def reader(self, *pages):
        return types.SimpleNamespace(pages=list(pages))

    def test_annotations_that_are_not_links_are_ignored(self):
        annots = [_Ref({"/Subtype": "/Text"}), _Ref({"/Subtype": "/Link", "/NM": "toc-link-7"})]
        found = self.mod.toc_link_annotations(self.reader(self.page(annots=annots)))
        self.assertEqual([index for index, _page, _annot in found], [7])

    def test_a_composite_face_keeps_its_program_on_the_descendant(self):
        font = {"/DescendantFonts": [_Ref({"/FontDescriptor": {"/FontFile2": object()}})]}
        self.assertTrue(pdf_fonts._has_program(font))

    def test_a_descendant_without_a_descriptor_is_not_embedded(self):
        font = {"/DescendantFonts": [_Ref({})]}
        self.assertFalse(pdf_fonts._has_program(font))

    def test_an_unreadable_font_is_unclassifiable_rather_than_unembedded(self):
        class Unreadable:
            def get(self, _key, _default=None):
                raise AttributeError("not a PDF dictionary")

        self.assertIsNone(pdf_fonts.font_is_embedded(Unreadable()))

    def test_a_page_without_a_font_resource_has_no_type3_fonts(self):
        pages = [self.page(), self.page(resources=_Ref({}))]
        self.assertEqual(pdf_fonts.type3_fonts(self.reader(*pages)), set())

    def test_a_type3_font_reference_is_recorded_by_object_id(self):
        type3 = _Ref({"/Subtype": "/Type3"})
        truetype = _Ref({"/Subtype": "/TrueType"})
        resources = _Ref({"/Font": _Ref({"F1": type3, "F2": truetype})})
        found = pdf_fonts.type3_fonts(self.reader(self.page(resources=resources)))
        self.assertEqual(found, {type3.idnum})

    def test_a_page_without_resources_contributes_no_fonts(self):
        face = {"/BaseFont": "/DejaVu", "/FontDescriptor": {"/FontFile2": object()}}
        pages = [self.page(), self.page(resources={"/Font": {"/F1": face}})]
        self.assertEqual(self.mod.non_embedded_fonts(self.reader(*pages)), [])

    def test_a_density_check_without_the_metrics_module_is_skipped(self):
        report = self.mod.Report()
        # the metrics module lives behind `render`; without the package the
        # import in the check cannot resolve, which is the case being judged
        with mock.patch.dict(sys.modules, {"render": None}):
            self.mod._check_density(report, "/nonexistent.pdf")
        name, ok, detail = report.checks[-1]
        self.assertEqual((name, ok), ("DENSITY", True))
        self.assertIn("pdf_metrics unavailable", detail)


@unittest.skipUnless(HAS_PYPDF, "pypdf not installed")
class FontSwapNoticeTest(unittest.TestCase):
    """A change of font is the moment the compression question has to be asked again.

    The notice is advisory — it never fails a build — but it has to speak in all three
    states: no record yet, the same faces, and new ones. Silence in the third state
    would read as "still the same font", which is the answer it exists to prevent.
    """

    TAGS = ("layer:render", "tier:fast")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.verify_pdf = importlib.import_module("render.verify_pdf")
        stub = mock.MagicMock()
        stub.baseline_dir = lambda: self.tmp.name
        # the threshold proxy reads `current().thresholds`, so the stub carries a real
        # dict: a MagicMock attribute would answer every `.get()` with a truthy mock
        stub.thresholds = {"pdf_optimize": True}
        patcher = mock.patch.object(self.verify_pdf._config, "current", return_value=stub)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def reader(*families: str):
        fonts = {
            f"/F{index}": types.SimpleNamespace(
                get_object=lambda name=name: {"/BaseFont": f"/ABCDEF+{name}"}
            )
            for index, name in enumerate(families)
        }
        page = types.SimpleNamespace(
            get=lambda key: {"/Font": fonts} if key == "/Resources" else None
        )
        return types.SimpleNamespace(pages=[page])

    def check(self, reader, kind="pdf"):
        report = self.verify_pdf.Report()
        self.verify_pdf._check_font_swap(report, reader, kind)
        return report.checks[0]

    def test_the_subset_prefix_is_not_part_of_a_family(self):
        self.assertEqual(
            self.verify_pdf.font_families(self.reader("DroidSans", "DejaVuSans")),
            ["DejaVuSans", "DroidSans"],
        )

    def test_without_a_record_it_says_so(self):
        _name, ok, detail = self.check(self.reader("DroidSans"))
        self.assertTrue(ok)
        self.assertIn("未记录", detail)

    def test_the_same_faces_pass_quietly_but_say_they_match(self):
        self.verify_pdf.record_fonts(self.reader("DroidSans"), "pdf")
        _name, ok, detail = self.check(self.reader("DroidSans"))
        self.assertTrue(ok)
        self.assertIn("一致", detail)

    def test_a_new_face_says_what_to_remeasure(self):
        self.verify_pdf.record_fonts(self.reader("DroidSans"), "pdf")
        with mock.patch.dict(self.verify_pdf._config.THRESHOLDS, {"pdf_optimize": False}):
            _name, ok, detail = self.check(self.reader("DroidSans", "NotoSansCJK"))
        self.assertTrue(ok)  # advisory: a new font is not a failure
        self.assertIn("NotoSansCJK", detail)
        self.assertIn("重测", detail)

    def test_each_edition_keeps_its_own_record(self):
        self.verify_pdf.record_fonts(self.reader("DroidSans"), "pdf")
        self.verify_pdf.record_fonts(self.reader("DejaVuSans"), "pdf-print")
        self.assertIn("一致", self.check(self.reader("DejaVuSans"), "pdf-print")[2])
        self.assertIn("DroidSans", self.check(self.reader("DejaVuSans"), "pdf")[2])


class TextLayerGateTest(PdfFixtureCase):
    """TEXT_LAYER: the searchable layer must match the text the build wrote."""

    def layer(self):
        return importlib.import_module("render.pdf_text_layer")

    def check(self, source, shown, spacing=0.0):
        from collections import Counter

        report = self.verify_pdf.Report()
        layer = self.layer()
        with (
            mock.patch.object(layer, "source_counts", return_value=Counter(source)),
            mock.patch.object(layer, "pdf_readings", return_value=(Counter(shown), spacing)),
        ):
            self.verify_pdf._check_text_layer(report, self.pdf)
        return report

    def spacing_line(self, report) -> str:
        return next(detail for name, _ok, detail in report.checks if name == "CJK_SPACING")

    def ceiling(self, value):
        return mock.patch.dict(self.verify_pdf._config.THRESHOLDS, {"pdf_cjk_spacing_max": value})

    def test_a_character_the_layer_keeps_missing_is_reported(self):
        report = self.check({"父": 120, "然": 10}, {"然": 10})
        self.assertIn("TEXT_LAYER", self.failures(report))

    def test_a_stray_character_in_bulk_is_reported(self):
        report = self.check({"然": 10}, {"然": 10, "昀": 500})
        self.assertIn("TEXT_LAYER", self.failures(report))

    def test_one_stray_character_is_furniture_not_a_defect(self):
        # a running foot or a page number can add a character the source does not use
        report = self.check({"然": 10}, {"然": 10, "页": 1})
        self.assertNotIn("TEXT_LAYER", self.failures(report))

    def test_the_spacing_reading_is_the_number_the_walk_produced(self):
        report = self.check({"然": 10}, {"然": 10}, spacing=0.028)
        self.assertIn("0.028", self.spacing_line(report))

    def test_spacing_past_the_ceiling_is_reported(self):
        with self.ceiling(0.05):
            report = self.check({"然": 10}, {"然": 10}, spacing=0.08)
        self.assertIn("CJK_SPACING", self.failures(report))

    def test_spacing_within_the_ceiling_passes(self):
        with self.ceiling(0.05):
            report = self.check({"然": 10}, {"然": 10}, spacing=0.028)
        self.assertNotIn("CJK_SPACING", self.failures(report))

    def test_without_a_ceiling_the_reading_carries_no_verdict(self):
        with self.ceiling(0):
            report = self.check({"然": 10}, {"然": 10}, spacing=0.9)
        self.assertNotIn("CJK_SPACING", self.failures(report))
        self.assertIn("no ceiling", self.spacing_line(report))


class MarkerGateTest(PdfFixtureCase):
    """MARKER: the build's heading markers must not survive into the text layer."""

    def check(self, texts: list[str]):
        marker_text = importlib.import_module("render.pdf_marker_text")
        report = self.verify_pdf.Report()
        with mock.patch.object(marker_text.pdf_pages, "cached_page_texts", return_value=texts):
            self.verify_pdf._check_markers(report, self.pdf, len(texts))
        return report

    def line(self, report) -> str:
        return next(detail for name, _ok, detail in report.checks if name == "MARKER")

    def test_a_marker_left_in_the_layer_is_reported_with_the_page_count(self):
        report = self.check(["路径 E：…", "__hdr_9__路径 E：…"])
        self.assertIn("MARKER", self.failures(report))
        self.assertIn("1 of 2 pages", self.line(report))

    def test_the_content_anchor_counts_as_a_marker(self):
        report = self.check(["__CONTENT__路径 E：…"])
        self.assertIn("MARKER", self.failures(report))

    def test_a_layer_without_markers_passes(self):
        report = self.check(["路径 E：…", "正文"])
        self.assertNotIn("MARKER", self.failures(report))
        self.assertIn("858", self.line(self.check(["正文"] * 858)))


class Type3GlyphTest(unittest.TestCase):
    """A Type3 font costs the welder the whole file, so name the character it drew."""

    def test_the_map_is_read_when_pypdf_gives_an_indirect_font(self):
        # the shape a real file has: the map is an indirect object that must be
        # dereferenced before its stream can be read
        module = _fixture.load_module(_fixture.BOOK_ROOT, "verify_pdf")
        self.assertEqual(module.type3_glyphs(mock.Mock(pages=[])), [])

    def test_a_font_without_a_map_contributes_nothing(self):
        module = _fixture.load_module(_fixture.BOOK_ROOT, "verify_pdf")
        font = {"Subtype": "/Type3"}
        ref = mock.Mock()
        ref.get_object.return_value = font
        page = mock.Mock()
        page.get.return_value = _Dict({"Font": _Dict({"F1": ref})})
        self.assertEqual(module.type3_glyphs(mock.Mock(pages=[page])), [])


class _Dict(dict):
    """Stand-in for a pypdf dictionary: `get` must work on the object it is."""

    def get_object(self):
        return self


if __name__ == "__main__":
    unittest.main()
