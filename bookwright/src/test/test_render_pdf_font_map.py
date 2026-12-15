#!/usr/bin/env python3
"""The per-part font tables: every face described, and the part's bytes left alone.

`render/pdf_font_map.py` records what each part's codes meant, keyed by outline identity,
so that a merge can later put the parts into one glyph space. These cases pin the
recording itself: it describes every face of every part, it names the faces it could not
describe instead of dropping them, it identifies a glyph by the outline it draws rather
than by the code or the character a subset happened to pick, and collecting changes
nothing on disk. The parts are built here from a two-glyph TrueType program, so no real
book and no browser is involved.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

TAGS = ("layer:render", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

font_map = importlib.import_module("render.pdf_font_map")
split = importlib.import_module("render.pdf_split")
font_plan = importlib.import_module("render.pdf_font_plan")
font_program = importlib.import_module("render.pdf_font_program")

HAS_FONTTOOLS = importlib.util.find_spec("fontTools") is not None
SKIP_REASON = "fontTools is the collector's only dependency; without it there is nothing to read"

# `<code> → <character>`, one entry per form the real CMaps use: single pairs and a run
CMAP = """begincmap
1 begincodespacerange
<0000><FFFF>
endcodespacerange
2 beginbfchar
<0001><4E00>
<0002><4E01>
endbfchar
1 beginbfrange
<0003><0004><4E10>
endbfrange
endcmap"""

SQUARE = [(0, 0), (100, 0), (100, 100), (0, 100)]
TRIANGLE = [(0, 0), (100, 0), (50, 100)]
PENTAGON = [(0, 0), (100, 0), (120, 80), (50, 150), (-20, 80)]


def _glyph(points):
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    pen = TTGlyphPen(None)
    if points:
        pen.moveTo(points[0])
        for point in points[1:]:
            pen.lineTo(point)
        pen.closePath()
    return pen.glyph()


def program(order: list[str], shapes: dict) -> bytes:
    """A TrueType subset whose glyph ids follow `order`, as a producer would cut it."""
    from fontTools.fontBuilder import FontBuilder

    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder(order)
    builder.setupCharacterMap({0x61 + index: name for index, name in enumerate(order[1:])})
    builder.setupGlyf({name: _glyph(shapes.get(name, [])) for name in order})
    builder.setupHorizontalMetrics({name: (500, 0) for name in order})
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({"familyName": "Fixture", "styleName": "Regular"})
    builder.setupOS2()
    builder.setupPost()
    buffer = io.BytesIO()
    builder.font.save(buffer)
    return buffer.getvalue()


def write_part(path: str, faces: dict) -> str:
    """One part file whose page names every given face; `faces` is {resource: (font args)}."""
    from pypdf import PdfWriter
    from pypdf.generic import (
        ArrayObject,
        DecodedStreamObject,
        DictionaryObject,
        NameObject,
        NumberObject,
        TextStringObject,
    )

    writer = PdfWriter()
    resources = DictionaryObject()
    for key, (name, data, widths, encoding) in faces.items():
        program_stream = DecodedStreamObject()
        program_stream.set_data(data)
        program_stream[NameObject("/Length1")] = NumberObject(len(data))
        descriptor = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/FontDescriptor"),
                NameObject("/FontName"): NameObject(name),
                NameObject("/Flags"): NumberObject(4),
                NameObject("/FontBBox"): ArrayObject([NumberObject(0), NumberObject(1000)]),
                NameObject("/ItalicAngle"): NumberObject(0),
                NameObject("/Ascent"): NumberObject(800),
                NameObject("/Descent"): NumberObject(-200),
                NameObject("/CapHeight"): NumberObject(700),
                NameObject("/StemV"): NumberObject(80),
                NameObject("/FontFile2"): writer._add_object(program_stream),
            }
        )
        cmap = DecodedStreamObject()
        cmap.set_data(CMAP.encode("latin-1"))
        cid_font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/CIDFontType2"),
                NameObject("/BaseFont"): NameObject(name),
                NameObject("/CIDSystemInfo"): DictionaryObject(
                    {
                        NameObject("/Registry"): TextStringObject("Adobe"),
                        NameObject("/Ordering"): TextStringObject("Identity"),
                        NameObject("/Supplement"): NumberObject(0),
                    }
                ),
                NameObject("/FontDescriptor"): descriptor,
                NameObject("/DW"): NumberObject(1000),
                NameObject("/W"): ArrayObject(
                    [NumberObject(1), ArrayObject([NumberObject(width) for width in widths])]
                ),
                NameObject("/CIDToGIDMap"): NameObject("/Identity"),
            }
        )
        top = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type0"),
                NameObject("/BaseFont"): NameObject(name),
                NameObject("/Encoding"): NameObject(encoding),
                NameObject("/DescendantFonts"): ArrayObject([writer._add_object(cid_font)]),
                NameObject("/ToUnicode"): writer._add_object(cmap),
            }
        )
        resources[NameObject(key)] = writer._add_object(top)
    page = writer.add_blank_page(width=595, height=842)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): resources})
    body = DecodedStreamObject()
    body.set_data(b"BT /F1 12 Tf 40 800 Td <00010002> Tj ET")
    page[NameObject("/Contents")] = writer._add_object(body)
    with open(path, "wb") as handle:
        writer.write(handle)
    return path


class FixtureBook:
    """Two parts, two faces each, and the glyph ids assigned differently in each part."""

    def __init__(self, work_dir: str) -> None:
        shapes = {"square": SQUARE, "triangle": TRIANGLE}
        self.square_first = program([".notdef", "square", "triangle"], shapes)
        self.triangle_first = program([".notdef", "triangle", "square"], shapes)
        self.circle = program([".notdef", "circle"], {"circle": PENTAGON})
        self.parts = [
            write_part(
                os.path.join(work_dir, "part-000.pdf"),
                {
                    "/F1": ("/AAAAAA+Fixture", self.square_first, [500, 700], "/Identity-H"),
                    "/F2": ("/BBBBBB+Fallback", self.circle, [], "/Identity-H"),
                },
            ),
            write_part(
                os.path.join(work_dir, "part-001.pdf"),
                {
                    "/F1": ("/CCCCCC+Fixture", self.triangle_first, [500, 700], "/Identity-H"),
                    "/F2": ("/DDDDDD+Fallback", self.circle, [], "/Identity-H"),
                },
            ),
        ]
        self.tables = [font_map.collect_part(part) for part in self.parts]

    def face(self, index: int, name: str) -> dict:
        for record in self.tables[index].values():
            if record["face"] == name:
                return record
        raise AssertionError(f"part {index} has no table for face {name}")


class CollectTest(unittest.TestCase):
    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.book = FixtureBook(self.tmp.name)

    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def test_every_face_of_every_part_has_a_table(self):
        self.assertEqual(font_map.unaccounted(self.book.tables, self.book.parts), [])
        for part, table in zip(self.book.parts, self.book.tables, strict=True):
            faces = sorted(record["face"] for record in table.values())
            self.assertEqual(faces, ["Fallback", "Fixture"])
            for record in table.values():
                self.assertEqual(record["skip"], "", part)
                self.assertEqual(len(record["glyphs"]), 3 if record["face"] == "Fixture" else 2)
                self.assertEqual(len(record["widths"]), len(record["glyphs"]))

    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def test_a_glyph_is_the_outline_not_the_code_it_was_given(self):
        """The same outline under a different code gets the same identity, in either part.

        This is what makes two parts comparable at all: the second part numbers square
        and triangle the other way round, and no code in it means what the same code
        means in the first.
        """
        first = self.book.face(0, "Fixture")["glyphs"]
        second = self.book.face(1, "Fixture")["glyphs"]
        self.assertEqual(first[1], second[2])
        self.assertEqual(first[2], second[1])
        self.assertNotEqual(first[1], first[2])
        # a face that draws a different outline has a different identity for its glyph
        self.assertNotEqual(self.book.face(0, "Fallback")["glyphs"][1], first[1])

    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def test_a_code_carries_its_width_and_its_character(self):
        record = self.book.face(0, "Fixture")
        self.assertEqual(list(record["widths"]), [1000, 500, 700])  # /DW, then /W
        self.assertEqual(record["unicode"], {1: "一", 2: "丁", 3: "丐", 4: "丑"})
        fallback = self.book.face(0, "Fallback")["unicode"]
        self.assertEqual(fallback, {1: "一", 2: "丁", 3: "丐", 4: "丑"})

    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def test_collecting_leaves_the_part_bytes_alone(self):
        before = [hashlib.sha256(open(part, "rb").read()).hexdigest() for part in self.book.parts]
        for part in self.book.parts:
            font_map.collect_part(part)
        after = [hashlib.sha256(open(part, "rb").read()).hexdigest() for part in self.book.parts]
        self.assertEqual(before, after)

    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def test_a_face_missing_from_a_table_is_reported(self):
        # the gap a silent collector would leave: the part draws a face the table does
        # not describe, so a merge would have to guess that face's codes
        drop = next(iter(self.book.tables[0]))
        del self.book.tables[0][drop]
        problems = font_map.unaccounted(self.book.tables, self.book.parts)
        self.assertEqual(len(problems), 1)
        self.assertIn("part-000.pdf", problems[0])
        self.assertIn("没有映射表", problems[0])

    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def test_a_face_the_collector_cannot_read_is_reported(self):
        part = write_part(
            os.path.join(self.tmp.name, "part-002.pdf"),
            {"/F1": ("/EEEEEE+Fixture", self.book.square_first, [500, 700], "/WinAnsiEncoding")},
        )
        table = font_map.collect_part(part)
        record = next(iter(table.values()))
        self.assertIn("Identity-H", record["skip"])
        self.assertEqual(record["glyphs"], ())
        problems = font_map.unaccounted([table], [part])
        self.assertEqual(len(problems), 1)
        self.assertIn("未采集", problems[0])

    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def test_a_wide_part_prediction_is_logged(self):
        work = os.path.join(self.tmp.name, "work-wide")
        os.makedirs(work)
        first, second = self.book.parts
        page = FixturePage(first, second)
        original = page.evaluate

        def evaluate(script, payload=None):
            if "getBoundingClientRect" in script:
                return 5000
            return original(script, payload)

        page.evaluate = evaluate  # type: ignore[method-assign]
        log = mock.MagicMock()
        with mock.patch.object(split._log, "get_logger", return_value=log):
            split.render_parts(page, work, {}, [])
        self.assertTrue(log.info.called)
        self.assertTrue(any("≈" in str(call.args) for call in log.info.call_args_list))

    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def test_the_parts_a_render_returns_carry_the_tables(self):
        work = os.path.join(self.tmp.name, "work")
        os.makedirs(work)
        first, second = self.book.parts
        rendered, entries, tables, _shrunk = split.render_parts(
            FixturePage(first, second), work, {}, []
        )
        merged = os.path.join(self.tmp.name, "merged.pdf")
        self.assertEqual(len(tables), len(rendered))
        self.assertEqual(
            font_map.unaccounted(tables, [path for path, _keep, _pages in rendered]), []
        )
        self.assertEqual(split.merge(rendered, merged, entries, tables), 2)

    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def test_the_merged_bytes_do_not_depend_on_the_tables(self):
        """Stage A's whole claim: the tables describe the parts and write nothing.

        The weld that reads them is a separate switch, so it is held off here: with it
        on, the two runs differ by design (one has programs to weld, the other does not),
        and an assertion that they match would only be true on a machine without pikepdf.
        """
        merged = []
        with mock.patch.object(split.pdf_font_merge, "enabled", return_value=False):
            for index, tables in enumerate((self.book.tables, [{}, {}])):
                path = os.path.join(self.tmp.name, f"merged-{index}.pdf")
                split.merge(
                    [(part, [0], split._page_texts(part)) for part in self.book.parts],
                    path,
                    [],
                    tables,
                )
                merged.append(hashlib.sha256(open(path, "rb").read()).hexdigest())
        self.assertEqual(merged[0], merged[1])


class FixturePage:
    """The bit of Chromium `render_parts` drives: split the content, write each part."""

    def __init__(self, *parts: str) -> None:
        self.paths = list(parts)
        self.written = 0

    def set_viewport_size(self, _size):
        pass

    def emulate_media(self, **_kwargs):
        pass

    def evaluate(self, script, _payload=None):
        return [{"html": "x"}] if "holder" in script else None

    def pdf(self, path=None, **_kwargs):
        with open(self.paths[self.written], "rb") as source, open(str(path), "wb") as target:
            target.write(source.read())
        self.written += 1


class HelperEdgeTest(unittest.TestCase):
    class Ref:
        def __init__(self, obj):
            self.obj = obj

        def get_object(self):
            return self.obj

    @staticmethod
    def font(cid_font):
        return {
            "/Subtype": "/Type0",
            "/BaseFont": "AAAAAA+Face",
            "/Encoding": "/Identity-H",
            "/DescendantFonts": [HelperEdgeTest.Ref(cid_font)],
            "/ToUnicode": None,
        }

    def test_available_reports_absence_when_the_spec_lookup_breaks(self):
        font_map.available.cache_clear()
        self.addCleanup(font_map.available.cache_clear)
        with mock.patch.object(font_map.importlib.util, "find_spec", side_effect=ImportError("x")):
            self.assertIsNone(font_map.available())
        font_map.available.cache_clear()
        with mock.patch.object(font_map.importlib.util, "find_spec", return_value=None):
            self.assertIsNone(font_map.available())

    def test_a_cid_font_without_a_program_stream_is_none(self):
        self.assertIsNone(font_map._program({"/FontDescriptor": self.Ref({})}))

    def test_a_stream_that_cannot_be_decoded_is_none(self):
        class BadStream:
            def get_data(self):
                raise ValueError("bad")

        cid_font = {"/FontDescriptor": self.Ref({"/FontFile2": self.Ref(BadStream())})}
        self.assertIsNone(font_map._program(cid_font))

    def test_a_cid_map_that_is_not_identity_is_skipped(self):
        record = font_map._table(self.font({"/CIDToGIDMap": "/Other"}), b"prog", "digest")
        self.assertIn("/CIDToGIDMap", record["skip"])

    def test_a_program_whose_glyphs_cannot_be_read_is_skipped(self):
        with mock.patch.object(font_map, "_glyph_identities", return_value=(None, "bad")):
            record = font_map._table(
                self.font({"/CIDToGIDMap": "/Identity"}), b"prog", "digest"
            )
        self.assertEqual(record["skip"], "bad")

    @unittest.skipUnless(HAS_FONTTOOLS, SKIP_REASON)
    def test_a_program_that_is_not_a_font_cannot_be_read(self):
        glyphs, reason = font_map._glyph_identities(b"not a font")
        self.assertIsNone(glyphs)
        self.assertIn("读不出 TrueType 字形", reason)

    def test_a_non_numeric_operand_takes_the_default(self):
        self.assertEqual(font_map._number(object()), 0.0)

    class Num(float):
        def get_object(self):
            return self

    def test_widths_ignore_an_incomplete_w_entry(self):
        widths = font_map._widths({"/DW": self.Num(1000), "/W": [self.Num(1)]}, 3)
        self.assertEqual(list(widths), [1000, 1000, 1000])

    def test_widths_expand_a_list_entry_and_a_run(self):
        operands = [
            self.Num(1),
            [self.Num(500), self.Num(600)],
            self.Num(3),
            self.Num(4),
            self.Num(700),
        ]
        widths = font_map._widths({"/DW": self.Num(1000), "/W": operands}, 5)
        self.assertEqual(list(widths), [1000, 500, 600, 700, 700])

    def test_a_run_without_its_width_is_ignored(self):
        widths = font_map._widths(
            {"/DW": self.Num(1000), "/W": [self.Num(1), self.Num(2)]}, 4
        )
        self.assertEqual(list(widths), [1000, 1000, 1000, 1000])

    def test_a_face_without_a_cmap_has_no_unicode(self):
        self.assertEqual(font_map._unicode({"/ToUnicode": None}), {})

    def test_character_helpers_handle_bad_tokens(self):
        self.assertIsNone(font_map._character("zz"))
        self.assertEqual(font_map._character("41"), "A")
        self.assertIsNone(font_map._character("D800"))


class AbsentModuleTest(unittest.TestCase):
    """Without fontTools the collection is skipped, reported, and the build continues."""

    def test_nothing_is_collected_when_the_module_is_missing(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        part = write_part(
            os.path.join(tmp.name, "part-000.pdf"),
            {"/F1": ("/AAAAAA+Fixture", b"not read", [], "/Identity-H")},
        )
        with mock.patch.object(font_map, "available", return_value=None):
            tables = font_map.collect_part(part)
            problems = font_map.unaccounted([tables], [part])
        self.assertEqual(tables, {})
        self.assertEqual(len(problems), 1)
        self.assertIn("没有映射表", problems[0])


class OneExtractionTest(unittest.TestCase):
    """The weld reads the rewritten file once: the before-side arrives from the split.

    `merge_fonts` takes the page text `render_parts` already read; if it ever extracts the
    merged file again the pass pays a second walk over every page and the comparison stops
    being "the same text, read once on each side".
    """

    def test_only_the_rewritten_file_is_extracted(self):
        font_merge = importlib.import_module("render.pdf_font_merge")
        tables = [{"part": "part-000.pdf", "faces": {}}]
        with (
            mock.patch.object(font_merge.pdf_size, "available", return_value=True),
            mock.patch.object(font_merge.pdf_font_map, "available", return_value=True),
            mock.patch.object(font_plan, "face_plans", return_value=({}, "")),
            mock.patch.object(font_merge, "_backend") as backend,
            mock.patch.object(font_merge, "_fonts", return_value=(True, {})),
            mock.patch.object(font_program, "weld_all", return_value={}),
            mock.patch.object(font_merge, "_write", return_value=""),
            mock.patch.object(font_merge, "_texts", wraps=font_merge._texts) as texts,
            mock.patch.object(font_merge.os.path, "getsize", return_value=10),
        ):
            document = mock.MagicMock()
            document.__enter__.return_value = document
            backend.return_value.open.return_value = document
            font_merge.merge_fonts("merged.pdf", tables, ["a", "b"])
        self.assertEqual(texts.call_count, 1)
        self.assertEqual(texts.call_args[0][0], "merged.pdf.merged-fonts.tmp")


class PageTextsContractTest(unittest.TestCase):
    """The before-side the weld compares against: extractor spelling, whitespace kept.

    This text leaves the split render and comes back from a rewritten file; if either
    side were normalised the comparison would stop meaning "the same characters".
    """

    split = split

    def test_the_text_keeps_its_whitespace(self):
        page = mock.Mock()
        page.extract_text.return_value = "  first line\n second  "
        reader = mock.Mock(pages=[page])
        self.assertEqual(split._page_texts("x.pdf", reader), ["  first line\n second  "])

    def test_a_page_the_extractor_cannot_read_is_the_empty_string(self):
        page = mock.Mock()
        page.extract_text.return_value = None
        reader = mock.Mock(pages=[page])
        self.assertEqual(split._page_texts("x.pdf", reader), [""])

    def test_marker_scanning_is_whitespace_insensitive(self):
        match = split.MARKER_RE.search(split._strip_ws("  __hdr_3__  "))
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "3")


if __name__ == "__main__":
    unittest.main()
