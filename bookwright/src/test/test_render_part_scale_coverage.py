#!/usr/bin/env python3
"""Part scale coverage: a part is either measured, or named with the reason it is not.

A reading that covers only part of a PDF is not a wrong reading — a part printed at 1:1
is not recorded, and a part whose sheets came back without a page transform cannot be
judged. What a count of the second kind cannot do is say which chapter it is about. The
renderer therefore names every part it could not speak for
(`render/pdf_split.unread_spans`), and this module pins the split of `spans` between the
two: every part is either measured, or named with the reason it was not.

Built from a synthetic PDF of page transforms, not from a build: the question is the
bookkeeping over `spans`, and a rendered chapter is not needed to ask it.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from importlib import import_module
from unittest import mock

import _fixture

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

from test_render_part_scale import FITS, SHRUNK_TO_TWO_THIRDS, write_scale_pdf  # noqa: E402


class PartScaleCoverageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.split = import_module("render.pdf_split")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def pdf(self, scales: tuple[float, ...]) -> str:
        return write_scale_pdf(os.path.join(self.tmp.name, "book.pdf"), scales)

    def mixed_spans(self) -> list[dict]:
        """Four parts: one shrunk, one at 1:1, one unreadable, one with no sheets."""
        return [
            {"name": "第1章 引言", "start": 0, "pages": 2},
            {"name": "第6章 H2 数据库核心算法分析", "start": 2, "pages": 2},
            {"name": "第7章 SQL 执行全流程", "start": 4, "pages": 2},
            {"name": "part-001", "start": 6, "pages": 0},
        ]

    def mixed_scales(self) -> list[float | None]:
        shrunk = SHRUNK_TO_TWO_THIRDS / FITS  # the reading `page_scales` reports for it
        return [FITS, FITS, shrunk, shrunk, None, None]

    def test_every_part_is_measured_or_named(self):
        spans = self.mixed_spans()
        scales = self.mixed_scales()
        rows = self.split.part_scales(spans, scales)
        named = {part["name"] for part in self.split.unread_spans(spans, scales)}
        # the split over `spans` is exhaustive and disjoint: a part is named exactly when
        # it has no page that read, whatever its reason — and a part that read is not
        for span in spans:
            held = scales[span["start"] : span["start"] + span["pages"]]
            self.assertEqual(
                span["name"] in named,
                not any(scale is not None for scale in held),
                span["name"],
            )
        # of the two that read, only the shrunk one is a row; the 1:1 part has nothing to
        # report, which is why a row list alone cannot answer "was every part measured"
        self.assertEqual([row["name"] for row in rows], ["第6章 H2 数据库核心算法分析"])
        self.assertEqual(named, {"第7章 SQL 执行全流程", "part-001"})

    def test_a_part_with_no_reading_is_named_not_counted(self):
        spans = [{"name": "第7章 SQL 执行全流程", "start": 0, "pages": 2}]
        unread = self.split.unread_spans(spans, [None, None])
        self.assertEqual(len(unread), 1)
        self.assertEqual(unread[0]["name"], "第7章 SQL 执行全流程")
        self.assertEqual(unread[0]["pages"], 2)
        self.assertEqual(unread[0]["reason"], self.split.UNREAD_NO_TRANSFORM)

    def test_a_part_with_no_sheets_says_so_rather_than_blaming_the_transform(self):
        # the part carries no body sheet: there is no reading to lose, and a reason of
        # "the transform is unreadable" would send the reader looking for a defect
        unread = self.split.unread_spans([{"name": "part-001", "start": 4, "pages": 0}], [FITS])
        self.assertEqual(len(unread), 1)
        self.assertEqual(unread[0]["name"], "part-001")
        self.assertEqual(unread[0]["pages"], 0)
        self.assertEqual(unread[0]["reason"], self.split.UNREAD_NO_SHEETS)
        # and the reason says what the part is, not that pages were not kept: the same
        # book was measured whole, its parts simply add up (rf-374)
        self.assertIn("不含正文页", self.split.UNREAD_NO_SHEETS)
        self.assertNotIn("保留", self.split.UNREAD_NO_SHEETS)

    def test_an_unread_part_is_placed_in_the_book(self):
        """A part with no body sheet occupies no page — so its place is said as the sheet
        it follows, and a part that has pages is said as the range it holds."""
        empty = {"name": "part-001", "start": 11, "pages": 0, "reason": "无"}
        held = {"name": "第2章 存储", "start": 4, "pages": 3, "reason": "无"}
        self.assertEqual(self.split.unread_line(empty), "part-001（整册第 11 页之后，无）")
        self.assertEqual(self.split.unread_line(held), "第2章 存储（整册第 5–7 页，无）")
        first = {"name": "part-001", "start": 0, "pages": 0, "reason": "无"}
        self.assertEqual(self.split.unread_line(first), "part-001（整册开头，无）")

    def test_a_book_that_is_the_sum_of_its_parts_has_no_gap(self):
        spans = [
            {"name": "前置", "start": 0, "pages": 2},
            {"name": "第1章 引言", "start": 2, "pages": 3},
            {"name": "part-001", "start": 5, "pages": 0},
        ]
        self.assertEqual(self.split.page_count_gap(spans, 5), 0)

    def test_pages_no_part_accounts_for_are_reported(self):
        """The arithmetic that separates a part with nothing in it from lost pages."""
        spans = [{"name": "第1章 引言", "start": 0, "pages": 3}]
        self.assertEqual(self.split.page_count_gap(spans, 12), 9)
        self.assertEqual(self.split.page_count_gap(spans, 1), -2)

    def test_a_part_with_one_reading_is_judged_even_when_some_pages_are_not(self):
        spans = [{"name": "第7章 SQL 执行全流程", "start": 0, "pages": 3}]
        shrunk = SHRUNK_TO_TWO_THIRDS / FITS
        scales = [shrunk, None, None]
        self.assertEqual(self.split.unread_spans(spans, scales), [])
        log = mock.MagicMock()
        with mock.patch.object(self.split._log, "get_logger", return_value=log):
            rows = self.split.part_scales(spans, scales)
        self.assertEqual(rows[0]["pages"], 1)
        # the two unreadable pages are still reported in the page count
        _line, *args = log.warning.call_args.args
        self.assertEqual(args[:2], [2, 0])
        self.assertEqual(args[2], "每个分部仍有读数，只是个别页不可读")

    def test_the_line_names_every_unread_part_with_its_reason(self):
        log = mock.MagicMock()
        with mock.patch.object(self.split._log, "get_logger", return_value=log):
            self.split.part_scales(self.mixed_spans(), self.mixed_scales())
        log.warning.assert_called_once()
        _line, *args = log.warning.call_args.args
        self.assertEqual(args[:2], [2, 2])  # the two unreadable pages, the two parts
        names = args[2]
        self.assertIn("第7章 SQL 执行全流程", names)
        self.assertIn(self.split.UNREAD_NO_TRANSFORM, names)
        self.assertIn("part-001", names)
        self.assertIn(self.split.UNREAD_NO_SHEETS, names)
        # a part that was measured is not named as missing
        self.assertNotIn("第6章 H2 数据库核心算法分析", names)
        self.assertNotIn("第1章 引言", names)

    def test_a_reading_that_covers_every_part_says_nothing(self):
        spans = [
            {"name": "第1章 引言", "start": 0, "pages": 2},
            {"name": "第6章 H2 数据库核心算法分析", "start": 2, "pages": 2},
        ]
        scales = self.split.page_scales(self.pdf((FITS, FITS, FITS, FITS)))
        self.assertEqual(self.split.unread_spans(spans, scales), [])
        log = mock.MagicMock()
        with mock.patch.object(self.split._log, "get_logger", return_value=log):
            self.split.part_scales(spans, scales)
        log.warning.assert_not_called()

    def test_a_part_with_no_sheets_is_named_even_when_every_other_part_reads(self):
        # the shape a delivered edition reports when every page of it reads: the one part
        # without a reading is a part with nothing in it, and naming it says so
        spans = [
            {"name": "第7章 SQL 执行全流程", "start": 0, "pages": 2},
            {"name": "part-001", "start": 2, "pages": 0},
        ]
        scales = self.split.page_scales(self.pdf((SHRUNK_TO_TWO_THIRDS, SHRUNK_TO_TWO_THIRDS)))
        self.assertEqual(
            self.split.unread_spans(spans, scales),
            [
                {
                    "name": "part-001",
                    "start": 2,
                    "pages": 0,
                    "reason": self.split.UNREAD_NO_SHEETS,
                }
            ],
        )
        log = mock.MagicMock()
        with mock.patch.object(self.split._log, "get_logger", return_value=log):
            self.split.part_scales(spans, scales)
        log.warning.assert_called_once()
        _line, *args = log.warning.call_args.args
        self.assertEqual(args[:2], [0, 1])  # no page went unread; one part has no sheets
        self.assertIn("part-001", args[2])


if __name__ == "__main__":
    unittest.main()
