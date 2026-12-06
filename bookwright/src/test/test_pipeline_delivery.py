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

from _cases import ScriptTestBase, SharedBookCase

TAGS = ("layer:pipeline", "tier:slow")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
    for _sub in ("lib", "audit", "manuscript", "render", "ingest"):
        _path = os.path.join(TOOLS_DIR, _sub)
        if _path not in sys.path:
            sys.path.insert(0, _path)

SLOW = os.environ.get("BOOK_SLOW") == "1"
HAS_PYPDF = importlib.util.find_spec("pypdf") is not None
HAS_PLAYWRIGHT = importlib.util.find_spec("playwright") is not None
HAS_PANDOC = bool(__import__("shutil").which("pandoc"))


class TestFullDeliveryPipeline(SharedBookCase):
    """Build -> PDF (+TOC links) -> print PDF -> EPUB -> verify, all in-process.

    The class builds the book and renders both PDFs once; every case reads the same
    artifacts, so a case that rewrites one puts it back (`restored`) and the next case
    still sees what `to_pdf` produced.
    """

    delivery: tuple[int, str] = (0, "")
    print_grade: tuple[int, str] = (0, "")

    @classmethod
    def setUpClass(cls) -> None:
        # the renders below belong to the cases that read them: without a slow suite
        # run, or without a browser, they must not happen at all
        if not SLOW:
            raise unittest.SkipTest("slow suite: set BOOK_SLOW=1")
        if os.environ.get("BOOK_TEST_GUARD"):
            # these renders write the checked-out book's dist/ on purpose; under the
            # commit hook that is a guarded path, and the slow lane is where they belong
            raise unittest.SkipTest("guarded tree: delivery renders would write production dist")
        super().setUpClass()
        for step in ("merge.py", "to_html.py"):
            cls.run_class_script(step)
        if HAS_PLAYWRIGHT:
            cls.delivery = cls.render("to_pdf.py")
            cls.print_grade = cls.render("print_pdf.py")

    @unittest.skipUnless(SLOW and HAS_PLAYWRIGHT, "slow suite: set BOOK_SLOW=1")
    def test_pdf_render_verify_and_toc_links(self):
        code, out = type(self).delivery
        self.assertEqual(code, 0, out[-400:])
        code, out = self.run_script("verify_pdf.py")
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("PDF 交付校验通过", out)
        # `to_pdf` writes the links itself (plan-29): the standalone step would add a
        # second set to the TOC page and leave the page numbers stale
        code, out = self.run_script("verify_pdf.py", "--require-toc-links")
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("PDF 交付校验通过", out)

    @unittest.skipUnless(SLOW and HAS_PLAYWRIGHT, "slow suite: set BOOK_SLOW=1")
    def test_print_grade_pdf(self):
        code, out = type(self).delivery
        self.assertEqual(code, 0, out[-400:])
        code, out = type(self).print_grade
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("Print-grade PDF", out)
        self.assertNotIn("Traceback", out)

    @unittest.skipUnless(SLOW and HAS_PLAYWRIGHT, "slow suite: set BOOK_SLOW=1")
    def test_pdf_from_html(self):
        # this step renders straight into the delivery PDF path the class shares, so
        # the artifact goes back afterwards or the TOC-link verifier below reads a
        # file `to_pdf` never wrote
        with self.restored("dist", "test-book.pdf"):
            code, out = self.run_script("pdf_from_html.py")
            self.assertEqual(code, 0, out[-400:])
            self.assertIn("PDF saved", out)
            self.assertNotIn("Traceback", out)

    @unittest.skipUnless(SLOW and HAS_PANDOC, "slow suite: set BOOK_SLOW=1")
    def test_epub_build_and_verify(self):
        code, out = self.run_script("to_epub.py")
        self.assertEqual(code, 0, out[-400:])
        code, out = self.run_script("verify_epub.py")
        self.assertEqual(code, 0, out[-400:])


class TestDeliveryScripts(ScriptTestBase):
    def setUp(self):
        super().setUp()
        self.run_script("merge.py")
        self.run_script("to_html.py")

    @unittest.skipUnless(HAS_PYPDF, "pypdf not installed")
    def test_verify_pdf_reports_missing_artifact(self):
        code, out = self.run_script("verify_pdf.py")
        self.assertEqual(code, 1)
        self.assertIn("EXISTS", out)

    @unittest.skipUnless(HAS_PYPDF, "pypdf not installed")
    def test_verify_epub_reports_missing_artifact(self):
        code, out = self.run_script("verify_epub.py")
        self.assertEqual(code, 1)
        self.assertIn("EXISTS", out)

    @unittest.skipUnless(SLOW and HAS_PANDOC, "slow suite: set BOOK_SLOW=1")
    def test_to_epub_smoke(self):
        code, out = self.run_script("to_epub.py")
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("epubcheck", out)
        self.assertNotIn("Traceback", out)

    # `pdf_from_html` is covered by TestFullDeliveryPipeline.test_pdf_from_html:
    # the same script, the same two assertions after the full prelude.


if __name__ == "__main__":
    unittest.main()
