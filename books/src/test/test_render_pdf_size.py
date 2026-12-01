"""The structure pass: a compactor may shrink the file, never change the document.

qpdf rewrites the object graph and the cross-reference streams and leaves every font
program alone, which is why it is the one compression left after ghostscript was
measured to rebuild CJK `/ToUnicode` (`render/pdf_size.py`). What these cases pin is
the acceptance rule, not qpdf: a rewrite is adopted only when it is smaller *and* keeps
the page count, and the tool's absence is reported rather than passed over in silence.
"""

from __future__ import annotations

import importlib
import os
import tempfile
import unittest
from unittest import mock

import _fixture
from pypdf import PdfReader, PdfWriter

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

_size = importlib.import_module("render.pdf_size")


def write_pdf(path: str, pages: int, filler: int = 0) -> None:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=595, height=842)
    with open(path, "wb") as handle:
        writer.write(handle)
    if filler:
        with open(path, "ab") as handle:
            handle.write(b"%" + b"x" * filler + b"\n")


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
        def run(command, **_kwargs):
            write_pdf(command[-1], pages, filler=filler)

        return mock.patch.object(_size.subprocess, "run", side_effect=run)

    def test_a_smaller_rewrite_with_the_same_pages_replaces_the_file(self):
        with (
            mock.patch.object(_size, "available", return_value="/usr/bin/qpdf"),
            self.rewrite(pages=3),
        ):
            outcome = _size.shrink(self.pdf)
        self.assertTrue(outcome["applied"])
        self.assertLess(outcome["after"], outcome["before"])
        self.assertFalse(os.path.exists(self.pdf + ".size.tmp"))

    def test_a_bigger_rewrite_is_declined(self):
        with (
            mock.patch.object(_size, "available", return_value="/usr/bin/qpdf"),
            self.rewrite(pages=3, filler=8192),
        ):
            outcome = _size.shrink(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertEqual(os.path.getsize(self.pdf), self.before)
        self.assertIn("未采用", self.log.info.call_args[0][0])

    def test_a_rewrite_that_loses_pages_is_declined(self):
        # a "compression" that drops pages is a different document, whatever it saves
        with (
            mock.patch.object(_size, "available", return_value="/usr/bin/qpdf"),
            self.rewrite(pages=1),
        ):
            outcome = _size.shrink(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertEqual(len(PdfReader(self.pdf).pages), 3)

    def test_a_failing_tool_leaves_the_file_alone_and_says_so(self):
        with (
            mock.patch.object(_size, "available", return_value="/usr/bin/qpdf"),
            mock.patch.object(_size.subprocess, "run", side_effect=OSError("no exec")),
        ):
            outcome = _size.shrink(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertEqual(os.path.getsize(self.pdf), self.before)
        self.assertIn("结构压缩失败", self.log.warning.call_args[0][0])

    def test_a_host_without_the_tool_is_told_apart_from_a_pass_that_did_nothing(self):
        with mock.patch.object(_size, "available", return_value=None):
            outcome = _size.shrink(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertIsNone(outcome["tool"])
        self.assertIn("未安装", self.log.info.call_args[0][0])
        self.assertEqual(os.path.getsize(self.pdf), self.before)


class EntryPointTest(unittest.TestCase):
    def test_the_script_reports_a_missing_file_with_its_own_exit_code(self):
        path = os.path.join(tempfile.mkdtemp(), "absent.pdf")
        code = _size._errors.run(_size.main, [path])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
