#!/usr/bin/env python3
"""What a file in `dist/` is: one answer, read four ways.

Three readers and the name's producer all have to decide whether a PDF in `dist/` is
the print edition. They used to spell `-print` themselves, which made a name that
merely contains the word look like the print edition to some of them and not to
others.
"""

from __future__ import annotations

import importlib
import os
import unittest

import _fixture
from _cases import FixtureCase

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


class ArtifactKindTest(FixtureCase):
    def setUp(self):
        super().setUp()
        # `FixtureCase.dist` is a helper for one artifact; this is the directory
        self.dist_dir = os.path.join(self.root, "dist")
        os.makedirs(self.dist_dir, exist_ok=True)
        self.artifacts = importlib.import_module("lib._artifacts")
        self.stages = importlib.import_module("lib._stages")
        self.compare = self.module("compare")
        self.stability = self.module("stability")
        self.config = importlib.import_module("lib._config")

    def pdf(self, name: str) -> str:
        """A readable one-page PDF: the stability gate measures what it is given."""
        from pypdf import PdfWriter

        path = os.path.join(self.dist_dir, name)
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with open(path, "wb") as handle:
            writer.write(handle)
        return path

    def test_the_edition_suffix_has_one_spelling(self):
        self.assertEqual(self.artifacts.PRINT_SUFFIX, "-print")
        book = self.config.current()
        self.assertEqual(
            os.path.basename(book.merged_print_pdf()),
            f"{book.merged_name}{self.artifacts.PRINT_SUFFIX}.pdf",
        )

    def test_the_four_readers_agree_on_the_books_own_names(self):
        book = self.config.current()
        print_name = os.path.basename(book.merged_print_pdf())
        plain_name = os.path.basename(book.merged_pdf())
        self.pdf(print_name)
        self.pdf(plain_name)

        self.assertEqual(self.artifacts.artifact_kind(print_name), "pdf-print")
        self.assertEqual(self.compare._artifact_key(print_name, {}), "pdf-print")
        self.assertEqual(self.stages._produced("print", self.dist_dir), [print_name])
        self.assertEqual(self.stages._produced("deliver", self.dist_dir), [plain_name])
        self.assertEqual(sorted(self.stability.measure()), ["pdf", "pdf-print"])

        self.assertEqual(self.artifacts.artifact_kind(plain_name, "pdf"), "pdf")
        self.assertEqual(self.compare._artifact_key(plain_name, {"kind": "pdf"}), "pdf")

    def test_a_name_that_merely_contains_print_is_the_standard_edition(self):
        name = "printer-preview.pdf"
        self.pdf(name)

        self.assertEqual(self.artifacts.artifact_kind(name), "pdf")
        self.assertEqual(self.compare._artifact_key(name, {}), "pdf")
        self.assertEqual(self.stages._produced("print", self.dist_dir), [])
        self.assertEqual(self.stages._produced("deliver", self.dist_dir), [name])
        self.assertEqual(sorted(self.stability.measure()), ["pdf"])


if __name__ == "__main__":
    unittest.main()
