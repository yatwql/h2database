#!/usr/bin/env python3
"""Part scale: the scale a part prints at is read off the produced PDF, not predicted.

The split renderer prints each chapter into its own sheet, and a chapter whose content
is wider than the printable column comes back scaled down — the body type, the leading
and the lines per page of that chapter alone change, while the page count says nothing.
`render/pdf_split.part_scales` groups the pages the merge wrote into the parts they came
from and reports the parts that read below 1:1, and `lib/_stages.scale_line` words them.
The DOM probe answers a different question and its number is logged as a prediction only.
"""

from __future__ import annotations

import io
import os
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from importlib import import_module
from unittest import mock

import _fixture
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

# Chromium writes the sheet's own transform first and the content's after it, and the
# two compose to points per pixel: 0.24 × 3.125 = 0.75 = 72/96, which is a page that
# fits its box. The numbers below were read off this book's deliverable: 3.125 on the
# 426 pages that fit, 2.0833335 where the printer shrank a part to two thirds.
PAGE_TRANSFORM = "0.24 0 0 -0.24 0 841.91998 cm"
FITS = 3.125
SHRUNK_TO_TWO_THIRDS = 2.0833335


def write_scale_pdf(path: str, scales: tuple[float, ...]) -> str:
    """A PDF whose pages carry the given content transform in place of `FITS`."""
    writer = PdfWriter()
    for scale in scales:
        page = writer.add_blank_page(width=594.96, height=841.92)
        content = f"{PAGE_TRANSFORM}\nq\n{scale!r} 0 0 {scale!r} 240.625 284.375 cm\nQ\n"
        stream = DecodedStreamObject()
        stream.set_data(content.encode("utf-8"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    with open(path, "wb") as handle:
        writer.write(handle)
    return path


class RenderWarningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.split = import_module("render.pdf_split")

    def test_scale_and_page_count_warnings_are_logged(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        work = os.path.join(temp.name, "work")
        os.makedirs(work)
        log = mock.MagicMock()
        with (
            mock.patch.object(self.split.tempfile, "mkdtemp", return_value=work),
            mock.patch.object(self.split, "render_parts", return_value=([], [], [], [])),
            mock.patch.object(self.split, "merge", return_value=5),
            mock.patch.object(self.split, "page_scales", return_value=[]),
            mock.patch.object(
                self.split, "part_scales", return_value=[{"name": "x", "scale": 0.5}]
            ),
            mock.patch.object(self.split._stages, "record_part_scales"),
            mock.patch.object(self.split._stages, "scale_line", return_value="缩放行"),
            mock.patch.object(self.split, "page_count_gap", return_value=2),
            mock.patch.object(self.split._log, "get_logger", return_value=log),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.split.render(None, os.path.join(temp.name, "out.pdf"), {}, []), 5)
        args = [call.args for call in log.warning.call_args_list]
        self.assertTrue(any("缩放行" in str(item) for item in args))
        self.assertTrue(any("分卷页数" in str(item) for item in args))

    def test_front_matter_scale_is_info_not_a_warning(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        work = os.path.join(temp.name, "work")
        os.makedirs(work)
        log = mock.MagicMock()
        front = [{"name": self.split.FRONT_PART, "scale": 0.828}]
        with (
            mock.patch.object(self.split.tempfile, "mkdtemp", return_value=work),
            mock.patch.object(self.split, "render_parts", return_value=([], [], [], [])),
            mock.patch.object(self.split, "merge", return_value=5),
            mock.patch.object(self.split, "page_scales", return_value=[]),
            mock.patch.object(self.split, "part_scales", return_value=front),
            mock.patch.object(self.split._stages, "record_part_scales"),
            mock.patch.object(self.split._stages, "scale_line", return_value="缩放行"),
            mock.patch.object(self.split, "page_count_gap", return_value=0),
            mock.patch.object(self.split._log, "get_logger", return_value=log),
            redirect_stdout(io.StringIO()),
        ):
            self.split.render(None, os.path.join(temp.name, "out.pdf"), {}, [])
        log.info.assert_called_once_with("%s", "缩放行")
        log.warning.assert_not_called()


class MeasuredPageScaleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.split = import_module("render.pdf_split")
        cls.stages = import_module("lib._stages")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def pdf(self, scales: tuple[float, ...]) -> str:
        return write_scale_pdf(os.path.join(self.tmp.name, "book.pdf"), scales)

    def test_a_page_whose_content_fits_reads_one(self):
        scales = self.split.page_scales(self.pdf((FITS, FITS)))
        self.assertEqual([round(scale, 3) for scale in scales], [1.0, 1.0])

    def test_a_shrunk_page_reads_its_own_shrink_factor(self):
        scales = self.split.page_scales(self.pdf((SHRUNK_TO_TWO_THIRDS,)))
        self.assertAlmostEqual(scales[0], 0.667, places=3)

    def test_a_page_without_a_transform_has_no_reading(self):
        path = os.path.join(self.tmp.name, "blank.pdf")
        writer = PdfWriter()
        writer.add_blank_page(width=594.96, height=841.92)
        with open(path, "wb") as handle:
            writer.write(handle)
        self.assertEqual(self.split.page_scales(path), [None])

    def test_a_page_with_a_zero_transform_has_no_reading(self):
        stream = b"0 0 0 -0 0 0 cm\nq 3.125 0 0 3.125 0 0 cm\n"
        self.assertIsNone(self.split._page_scale(stream))

    def test_a_page_whose_contents_cannot_be_read_has_no_reading(self):
        class Page:
            def get_contents(self):
                raise ValueError("bad")

        reader = types.SimpleNamespace(pages=[Page()])
        self.assertEqual(self.split.page_scales("ignored.pdf", reader), [None])

    def test_the_one_shrunk_page_run_is_the_one_measured_row(self):
        # three parts of two pages: only the middle one was printed smaller
        spans = [
            {"name": "第1章 引言", "start": 0, "pages": 2},
            {"name": "第7章 SQL 执行全流程", "start": 2, "pages": 2},
            {"name": "第8章 查询优化器", "start": 4, "pages": 2},
        ]
        path = self.pdf((FITS, FITS, SHRUNK_TO_TWO_THIRDS, SHRUNK_TO_TWO_THIRDS, FITS, FITS))
        rows = self.split.part_scales(spans, self.split.page_scales(path))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "第7章 SQL 执行全流程")
        self.assertAlmostEqual(rows[0]["scale"], 0.667, places=2)
        self.assertEqual(rows[0]["pages"], 2)

    def test_a_part_is_reported_at_its_smallest_page(self):
        spans = [{"name": "第7章 SQL 执行全流程", "start": 0, "pages": 3}]
        path = self.pdf((FITS, SHRUNK_TO_TWO_THIRDS, FITS))
        rows = self.split.part_scales(spans, self.split.page_scales(path))
        self.assertAlmostEqual(rows[0]["scale"], 0.667, places=2)

    def test_one_shrunk_page_in_a_part_that_otherwise_fits_counts_one_page(self):
        # the row's count is the pages that read at the reported scale, not the part's
        # extent: three sheets, one of them printed smaller, is one page of smaller type
        spans = [{"name": "第7章 SQL 执行全流程", "start": 0, "pages": 3}]
        path = self.pdf((SHRUNK_TO_TWO_THIRDS, FITS, FITS))
        rows = self.split.part_scales(spans, self.split.page_scales(path))
        self.assertEqual(rows[0]["pages"], 1)

    def test_pages_and_parts_without_a_reading_are_counted_in_one_line(self):
        spans = [
            {"name": "第1章 引言", "start": 0, "pages": 2},
            {"name": "第7章 SQL 执行全流程", "start": 2, "pages": 2},
        ]
        log = mock.MagicMock()
        shrunk = SHRUNK_TO_TWO_THIRDS / FITS  # the reading `page_scales` reports for it
        with mock.patch.object(self.split._log, "get_logger", return_value=log):
            rows = self.split.part_scales(spans, [None, None, shrunk, None])
        # the part that has a reading is still reported; the other one is not judged at all
        self.assertEqual([row["name"] for row in rows], ["第7章 SQL 执行全流程"])
        self.assertEqual(rows[0]["pages"], 1)
        log.warning.assert_called_once()
        _line, *counts = log.warning.call_args.args
        # three unreadable pages, and the part left unjudged is named rather than counted
        self.assertEqual(counts[:2], [3, 1])
        self.assertIn("第1章 引言", counts[2])
        self.assertIn(self.split.UNREAD_NO_TRANSFORM, counts[2])

    def test_a_file_every_page_of_which_reads_says_nothing_about_readings(self):
        spans = [{"name": "第1章 引言", "start": 0, "pages": 2}]
        log = mock.MagicMock()
        with mock.patch.object(self.split._log, "get_logger", return_value=log):
            self.split.part_scales(spans, [FITS, FITS])
        log.warning.assert_not_called()

    def test_a_row_says_it_was_measured_off_the_pdf(self):
        spans = [{"name": "第7章 SQL 执行全流程", "start": 0, "pages": 1}]
        rows = self.split.part_scales(
            spans, self.split.page_scales(self.pdf((SHRUNK_TO_TWO_THIRDS,)))
        )
        self.assertIn("pdf", rows[0]["measured_from"])

    def test_an_all_one_to_one_render_reports_nothing(self):
        spans = [{"name": "第1章 引言", "start": 0, "pages": 2}]
        self.assertEqual(
            self.split.part_scales(spans, self.split.page_scales(self.pdf((FITS, FITS)))), []
        )

    def test_the_line_names_the_part_the_scale_and_its_pages(self):
        spans = [{"name": "第7章 SQL 执行全流程", "start": 0, "pages": 54}]
        path = self.pdf((SHRUNK_TO_TWO_THIRDS,) * 54)
        rows = self.split.part_scales(spans, self.split.page_scales(path))
        line = self.stages.scale_line(rows[0])
        self.assertIn("第7章 SQL 执行全流程", line)
        self.assertIn("0.667", line)
        self.assertIn("54 页", line)
        # what sits in the artifact block is a reading, never a probe answer
        self.assertNotIn(self.split.PREDICTION_PREFIX, line)

    def test_a_row_written_before_the_reading_existed_is_not_reported(self):
        # an older state file holds probe answers; printing one as a measurement is the
        # defect this reading replaced, so a row that does not say how it was taken is
        # dropped from the artifact block instead
        entry = {
            "size": 1,
            "mtime_ns": 1,
            "parts": [{"name": "第7章 SQL 执行全流程", "scale": 0.4627, "percent": 46.3}],
        }
        with (
            mock.patch.object(self.stages, "_editions", return_value={"book.pdf": entry}),
            mock.patch.object(self.stages, "_describes", return_value=True),
            mock.patch.object(self.stages, "_produced", return_value=["book.pdf"]),
        ):
            self.assertEqual(self.stages.scale_lines("deliver", dist_dir=self.tmp.name), [])

    def test_a_row_without_a_readable_scale_still_names_its_part(self):
        line = self.stages.scale_line({"name": "第7章 SQL 执行全流程", "scale": None})
        self.assertIn("第7章 SQL 执行全流程", line)

    def test_a_probe_answer_is_worded_as_a_prediction(self):
        # the probe has answered 0.46 where the produced page read 0.67: the line has to
        # say so, because the two numbers are not the same measurement
        line = self.split.prediction_line("第7章 SQL 执行全流程", 0.4627)
        self.assertIn(self.split.PREDICTION_PREFIX, line)
        self.assertIn("非实测", line)
        self.assertIn("0.463", line)


if __name__ == "__main__":
    unittest.main()
