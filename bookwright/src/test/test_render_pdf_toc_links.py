#!/usr/bin/env python3
"""TOC links: the pass replaces its own work instead of stacking a second copy.

The step runs on the finished PDF, and a book is rebuilt many times; running it twice
on one file must leave one set of links. It tags every annotation it draws (`/NM
toc-link-<n>`), which is what makes that possible — measured on this book, a second pass
without the tag check left 1971 annotations against 657 TOC entries and the TOC_LINKS
gate went red.
"""

from __future__ import annotations

import importlib.util
import io
import os
import sys
import unittest

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

HAS_PYPDF = importlib.util.find_spec("pypdf") is not None
SKIP = "pypdf is the only dependency of the annotation pass"

TAGS = ("layer:render", "tier:fast")


@unittest.skipUnless(HAS_PYPDF, SKIP)
class DropLeftoversTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from render import pdf_toc_links

        cls.links = pdf_toc_links

    def page_with(self, annotations):
        from pypdf import PdfReader, PdfWriter
        from pypdf.annotations import Link
        from pypdf.generic import NameObject, TextStringObject

        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        for named, target in annotations:
            link = Link(rect=(10, 10, 100, 20), target_page_index=0)
            link[NameObject("/Dest")] = TextStringObject(target)
            if named:
                link[NameObject("/NM")] = TextStringObject(named)
            writer.add_annotation(0, link)
        buffer = io.BytesIO()
        writer.write(buffer)
        buffer.seek(0)
        return PdfReader(buffer)

    def test_our_own_annotations_are_replaced(self):
        reader = self.page_with([("toc-link-1", "page-1"), ("toc-link-2", "page-2")])
        self.assertEqual(self.links._drop_targetless_links(reader), 2)
        self.assertEqual(len(reader.pages[0].get("/Annots") or []), 0)

    def test_links_that_are_not_ours_survive(self):
        reader = self.page_with([("toc-link-1", "page-1"), (None, "page-2")])
        self.assertEqual(self.links._drop_targetless_links(reader), 1)
        self.assertEqual(len(reader.pages[0].get("/Annots") or []), 1)

    def test_a_tag_with_another_prefix_is_left_alone(self):
        reader = self.page_with([("external-7", "page-1")])
        self.assertEqual(self.links._drop_targetless_links(reader), 0)
        self.assertEqual(len(reader.pages[0].get("/Annots") or []), 1)


if __name__ == "__main__":
    unittest.main()
