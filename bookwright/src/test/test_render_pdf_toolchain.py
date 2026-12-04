#!/usr/bin/env python3
"""In-process smoke + behaviour tests for every delivery script.

Each script is executed with ``runpy`` against the fixture book, so coverage
counts the real code paths (a subprocess run would not) while staying
deterministic and offline.

Environment-dependent scripts (PDF/EPUB toolchain) run only when their
optional dependencies are importable; otherwise they are skipped by name so the
gap stays visible instead of silently passing.
"""

import importlib.util
import os
import sys
import unittest

from _cases import SharedBookCase

TAGS = ("layer:render", "tier:slow")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
    for _sub in ("lib", "audit", "manuscript", "render", "ingest"):
        _path = os.path.join(TOOLS_DIR, _sub)
        if _path not in sys.path:
            sys.path.insert(0, _path)

SLOW = os.environ.get("BOOK_SLOW") == "1"
HAS_PLAYWRIGHT = importlib.util.find_spec("playwright") is not None


class TestPdfToolchain(SharedBookCase):
    """Chromium-backed pipeline: PDF render -> verify -> TOC links -> print PDF.

    Both PDFs are rendered once for the class (`delivery`, `print_grade`) instead of
    once per case, so a case reads the artifact `to_pdf` wrote rather than building a
    byte-identical copy of it.
    """

    delivery: tuple[int, str] = (0, "")
    print_grade: tuple[int, str] = (0, "")

    @classmethod
    def setUpClass(cls) -> None:
        # without this the renders below would run for a module whose cases are all
        # skipped, and a bare `pytest test_render_pdf_toolchain.py` would cost a render
        if not (SLOW and HAS_PLAYWRIGHT):
            raise unittest.SkipTest("slow suite: set BOOK_SLOW=1")
        super().setUpClass()
        for step in ("merge.py", "to_html.py"):
            cls.run_class_script(step)
        cls.delivery = cls.render("to_pdf.py")
        cls.print_grade = cls.render("print_pdf.py")

    @unittest.skipUnless(SLOW and HAS_PLAYWRIGHT, "slow suite: set BOOK_SLOW=1")
    def test_to_pdf_then_verify(self):
        code, out = type(self).delivery
        self.assertEqual(code, 0, out[-400:])
        self.assertNotIn("Traceback", out)
        code2, out2 = self.run_script("verify_pdf.py")
        self.assertEqual(code2, 0, out2[-400:])
        self.assertIn("PDF 交付校验通过", out2)
        self.assertNotIn("Traceback", out2)

    @unittest.skipUnless(SLOW and HAS_PLAYWRIGHT, "slow suite: set BOOK_SLOW=1")
    def test_add_pdf_toc_links_runs(self):
        # `to_pdf` already wrote this artifact's links: the standalone step must not
        # leave a second set on the PDF the other cases read
        with self.restored("dist", "test-book.pdf"):
            code, out = self.run_script("pdf_toc_links.py")
            self.assertEqual(code, 0, out[-400:])
            self.assertIn("TOC links added", out)
            self.assertNotIn("Traceback", out)

    @unittest.skipUnless(SLOW and HAS_PLAYWRIGHT, "slow suite: set BOOK_SLOW=1")
    def test_pdf_print_grade_runs(self):
        code, out = type(self).print_grade
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("Print-grade PDF", out)
        self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
