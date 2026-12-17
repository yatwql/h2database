"""The structure pass: a compactor may shrink the file, never change the document.

pikepdf rewrites the object graph and the cross-reference streams through qpdf and
leaves every font program alone, which is why it is the one compression left after
ghostscript was measured to rebuild CJK `/ToUnicode` (`render/pdf_size.py`). What these
cases pin is the acceptance rule, not qpdf: a rewrite is adopted only when it is smaller
*and* keeps the page count, and the module's absence is reported rather than passed over.
"""

from __future__ import annotations

import importlib
import os
import tempfile
import unittest
from unittest import mock

import _fixture
import pikepdf
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

_size = importlib.import_module("render.pdf_size")
_text_layer = importlib.import_module("render.pdf_text_layer")

_font_ref = None


def write_pdf(path: str, pages: int, text: str = "", filler: int = 0) -> None:
    """A PDF with `pages` sheets, optionally carrying `text` on every page."""
    writer = PdfWriter()
    font = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
    )
    for _ in range(pages):
        page = writer.add_blank_page(width=595, height=842)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        body = ["BT", "/F1 12 Tf", "14 TL", "40 800 Td", f"({text}) Tj" if text else "", "ET"]
        stream.set_data("\n".join(body).encode("utf-8"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    with open(path, "wb") as handle:
        writer.write(handle)
    if filler:
        with open(path, "ab") as handle:
            handle.write(b"%" + b"x" * filler + b"\n")


class FakeDocument:
    """Stands in for an open pikepdf document; `save` writes the rewrite."""

    def __init__(self, pages: int, filler: int, text: str = ""):
        self.pages, self.filler, self.text = pages, filler, text

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def save(self, path, **_kwargs):
        write_pdf(path, self.pages, text=self.text, filler=self.filler)


class ShrinkTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pdf = os.path.join(self.tmp.name, "book.pdf")
        write_pdf(self.pdf, 3, filler=4096)
        self.before = os.path.getsize(self.pdf)
        self.log = mock.MagicMock()
        patcher = mock.patch.object(_size._log, "get_logger", return_value=self.log)
        patcher.start()
        self.addCleanup(patcher.stop)

    def rewrite(self, pages: int, filler: int = 0):
        return mock.patch.object(pikepdf, "open", return_value=FakeDocument(pages, filler))

    def test_a_smaller_rewrite_with_the_same_pages_replaces_the_file(self):
        with (
            mock.patch.object(_size, "available", return_value="10.18.2"),
            self.rewrite(pages=3),
        ):
            outcome = _size.shrink(self.pdf)
        self.assertTrue(outcome["applied"])
        self.assertLess(outcome["after"], outcome["before"])
        self.assertFalse(os.path.exists(self.pdf + ".size.tmp"))

    def test_a_bigger_rewrite_is_declined(self):
        with (
            mock.patch.object(_size, "available", return_value="10.18.2"),
            self.rewrite(pages=3, filler=8192),
        ):
            outcome = _size.shrink(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertEqual(os.path.getsize(self.pdf), self.before)
        self.assertIn("未采用", self.log.info.call_args[0][0])

    def test_a_rewrite_that_loses_pages_is_declined(self):
        # a "compression" that drops pages is a different document, whatever it saves
        with (
            mock.patch.object(_size, "available", return_value="10.18.2"),
            self.rewrite(pages=1),
        ):
            outcome = _size.shrink(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertEqual(len(PdfReader(self.pdf).pages), 3)

    def test_a_failing_tool_leaves_the_file_alone_and_says_so(self):
        with (
            mock.patch.object(_size, "available", return_value="10.18.2"),
            mock.patch.object(pikepdf, "open", side_effect=RuntimeError("damaged")),
        ):
            outcome = _size.shrink(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertEqual(os.path.getsize(self.pdf), self.before)
        self.assertIn("结构压缩失败", self.log.warning.call_args[0][0])

    def test_a_host_without_the_module_is_told_apart_from_a_pass_that_did_nothing(self):
        with mock.patch.object(_size, "available", return_value=None):
            outcome = _size.shrink(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertIsNone(outcome["tool"])
        self.assertIn("未安装", self.log.info.call_args[0][0])
        self.assertEqual(os.path.getsize(self.pdf), self.before)

    def test_the_real_pass_keeps_every_page_and_every_character(self):
        # the rule above is about the rewrite we accept; this one is about the rewrite
        # pikepdf actually produces on a text-bearing file
        write_pdf(self.pdf, 4, text="Chapter One", filler=0)
        pages_before = len(PdfReader(self.pdf).pages)
        chars_before = char_counts(self.pdf)
        outcome = _size.shrink(self.pdf)
        self.assertTrue(outcome["tool"])
        self.assertEqual(len(PdfReader(self.pdf).pages), pages_before)
        self.assertEqual(char_counts(self.pdf), chars_before)
        self.assertEqual(os.path.exists(self.pdf + ".size.tmp"), False)


def char_counts(path: str) -> dict:
    """Every character the text layer shows, and how often."""
    return dict(_text_layer.pdf_counts(path))


class EntryPointTest(unittest.TestCase):
    def test_the_script_reports_a_missing_file_with_its_own_exit_code(self):
        path = os.path.join(tempfile.mkdtemp(), "absent.pdf")
        code = _size._errors.run(_size.main, [path])
        self.assertEqual(code, 1)


class AbsentOrBrokenToolTest(unittest.TestCase):
    def test_a_broken_spec_lookup_reads_as_absent(self):
        with mock.patch.object(_size.importlib.util, "find_spec", side_effect=ImportError("x")):
            self.assertIsNone(_size.available())

    def test_a_missing_spec_reads_as_absent(self):
        with mock.patch.object(_size.importlib.util, "find_spec", return_value=None):
            self.assertIsNone(_size.available())

    def test_an_unreadable_rewrite_has_no_page_count(self):
        with mock.patch("pypdf.PdfReader", side_effect=ValueError("broken")):
            self.assertEqual(_size._pages("/tmp/whatever.pdf"), 0)


if __name__ == "__main__":
    unittest.main()
