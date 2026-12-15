#!/usr/bin/env python3
"""Font dictionaries of one PDF: families, embedding, Type3 glyphs."""

from __future__ import annotations

import os
import sys
import unittest
from importlib import import_module

TAGS = ("layer:lib", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

pdf_fonts = import_module("lib.pdf_fonts")


class _Node(dict):
    """A PDF object that resolves to itself, like pypdf's indirect references."""

    def __init__(self, *args, idnum=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.idnum = idnum

    def get_object(self):
        return self


class _Stream(_Node):
    def __init__(self, data: bytes):
        super().__init__()
        self.data = data

    def get_data(self) -> bytes:
        return self.data


class _Reader:
    def __init__(self, *fonts):
        self.pages = [{"/Resources": _Node({"/Font": font_map})} for font_map in fonts]


def _font(name: str, *, subtype: str = "/TrueType", program: str = "", idnum=None) -> _Node:
    descriptor = {program: _Stream(b"")} if program else {}
    return _Node(
        {"/BaseFont": name, "/Subtype": subtype, "/FontDescriptor": descriptor},
        idnum=idnum,
    )


class EmbeddingTest(unittest.TestCase):
    def test_a_font_program_means_embedded(self):
        self.assertTrue(pdf_fonts.font_is_embedded(_font("Arial", program="/FontFile2")))
        self.assertFalse(pdf_fonts.font_is_embedded(_font("Arial")))

    def test_a_type3_font_counts_as_embedded_and_an_unreadable_one_is_unknown(self):
        self.assertTrue(pdf_fonts.font_is_embedded(_font("Drawn", subtype="/Type3")))
        self.assertIsNone(pdf_fonts.font_is_embedded(object()))

    def test_a_composite_face_keeps_its_program_on_the_descendant(self):
        font = _Node(
            {
                "/BaseFont": "CJK",
                "/Subtype": "/Type0",
                "/DescendantFonts": [_Node({"/FontDescriptor": {"/FontFile3": _Stream(b"")}})],
            }
        )
        self.assertTrue(pdf_fonts.font_is_embedded(font))

    def test_only_fonts_without_a_program_are_reported(self):
        embedded = _font("AAAAAA+Sans", program="/FontFile2")
        missing = _font("BBBBBB+DroidSansFallback")
        reader = _Reader({"/F1": embedded, "/F2": missing})
        self.assertEqual(pdf_fonts.non_embedded_fonts(reader), ["BBBBBB+DroidSansFallback"])


class FamilyAndType3Test(unittest.TestCase):
    def test_subset_prefixes_are_not_families(self):
        reader = _Reader(
            {"/F1": _font("ABCDEF+DejaVuSans"), "/F2": _font("GHIJKL+DejaVuSans")},
            {"/F3": _font("DroidSansFallback")},
        )
        self.assertEqual(pdf_fonts.font_families(reader), ["DejaVuSans", "DroidSansFallback"])

    def test_type3_fonts_are_counted_once_per_object(self):
        drawn = _font("Drawn", subtype="/Type3", idnum=7)
        reader = _Reader({"/F1": drawn}, {"/F2": drawn})
        self.assertEqual(pdf_fonts.type3_fonts(reader), {7})

    def test_type3_glyphs_come_from_the_to_unicode_map(self):
        drawn = _font("Drawn", subtype="/Type3", idnum=9)
        drawn["/ToUnicode"] = _Stream(b"<0041> <4E2D>\n<0042> <6587>")
        reader = _Reader({"/F1": drawn})
        self.assertEqual(pdf_fonts.type3_glyphs(reader), ["中", "文"])

    def test_a_missing_map_contributes_no_glyph(self):
        self.assertEqual(pdf_fonts.type3_glyphs(_Reader({"/F1": _font("Drawn", subtype="/Type3")})), [])


if __name__ == "__main__":
    unittest.main()
