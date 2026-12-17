#!/usr/bin/env python3
"""Markers leave the text layer without moving what comes after them.

`render/pdf_marker_text.py` decodes each text run through its face's `/ToUnicode` and
rewrites the codes that spell `__hdr_N__`/`__CONTENT__`. These cases pin the three
outcomes the pass can have — rewritten to the face's space code, deleted when the face
states none, and left alone (and counted) when the face cannot be decoded — and that a
second pass finds nothing. The pages are built here, so no book, browser or delivered
file is involved.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from decimal import Decimal
from unittest import mock

TAGS = ("layer:render", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

marker_text = importlib.import_module("render.pdf_marker_text")
markers = importlib.import_module("render.pdf_markers")

HAS_PIKEPDF = importlib.util.find_spec("pikepdf") is not None
SKIP_REASON = "pikepdf is the pass's only reader; without it there is nothing to rewrite"

# `<code> → <character>`: the letters of a marker, a digit, a space and two letters after
# it, so a page can show what follows the marker as well as the marker itself
CODES = {
    0x0001: "_",
    0x0002: "h",
    0x0003: "d",
    0x0004: "r",
    0x0005: "1",
    0x0006: " ",
    0x0007: "A",
    0x0008: "B",
    0x0009: "C",
}
MARKER = [0x0001, 0x0001, 0x0002, 0x0003, 0x0004, 0x0001, 0x0005, 0x0001, 0x0001]
AFTER = [0x0007, 0x0008]


def cmap(table: dict[int, str]) -> str:
    entries = "\n".join(f"<{code:04X}><{ord(text):04X}>" for code, text in sorted(table.items()))
    return (
        "/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
        "1 begincodespacerange\n<0000><FFFF>\nendcodespacerange\n"
        f"{len(table)} beginbfchar\n{entries}\nendbfchar\nendcmap\n"
    )


def run(codes: list[int]) -> bytes:
    return b"".join(code.to_bytes(2, "big") for code in codes)


def write_page(path: str, drawing: list[int], table: dict[int, str] | None) -> str:
    """One page drawing `codes` with a Type0 face; `table` is its `/ToUnicode`."""
    from pypdf import PdfWriter
    from pypdf.generic import (
        ArrayObject,
        DecodedStreamObject,
        DictionaryObject,
        NameObject,
        NumberObject,
    )

    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    descendant = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/CIDFontType2"),
            NameObject("/BaseFont"): NameObject("/Fixture"),
            NameObject("/CIDSystemInfo"): DictionaryObject(
                {
                    NameObject("/Registry"): NameObject("/Adobe"),
                    NameObject("/Ordering"): NameObject("/Identity"),
                    NameObject("/Supplement"): NumberObject(0),
                }
            ),
            NameObject("/DW"): NumberObject(500),
            NameObject("/CIDToGIDMap"): NameObject("/Identity"),
        }
    )
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type0"),
            NameObject("/BaseFont"): NameObject("/Fixture"),
            NameObject("/Encoding"): NameObject("/Identity-H"),
            NameObject("/DescendantFonts"): ArrayObject([writer._add_object(descendant)]),
        }
    )
    if table is not None:
        stream = DecodedStreamObject()
        stream.set_data(cmap(table).encode("latin-1"))
        font[NameObject("/ToUnicode")] = writer._add_object(stream)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    body = DecodedStreamObject()
    body.set_data(b"BT /F1 12 Tf 10 800 Td <" + run(drawing).hex().encode() + b"> Tj ET\n")
    page[NameObject("/Contents")] = writer._add_object(body)
    with open(path, "wb") as handle:
        writer.write(handle)
    return path


def shown(path: str) -> str:
    from pypdf import PdfReader

    return PdfReader(path).pages[0].extract_text() or ""


def drawn(path: str) -> bytes:
    """The bytes of the page's one text run, as the file states them."""
    import pikepdf

    pdf = pikepdf.open(path)
    for instruction in pikepdf.parse_content_stream(pdf.pages[0]):
        if str(instruction.operator) == "Tj":
            return bytes(instruction.operands[0])
    raise AssertionError("the fixture page draws no text")


def tj_instruction(path: str, first: list[int] = MARKER, kern: bytes = b"-120"):
    """(the open PDF, its one `TJ` instruction) — the instruction dies with the file."""
    import pikepdf

    pdf = pikepdf.open(path)
    page = pdf.pages[0]
    page.Contents = pdf.make_stream(
        b"BT /F1 12 Tf 10 800 Td [<"
        + run(first).hex().encode()
        + b"> "
        + kern
        + b" <"
        + run(AFTER).hex().encode()
        + b">] TJ ET\n"
    )
    for instruction in pikepdf.parse_content_stream(page):
        if str(instruction.operator) == "TJ":
            return pdf, instruction
    raise AssertionError("the fixture page draws no array of strings")


@unittest.skipUnless(HAS_PIKEPDF, SKIP_REASON)
class StripMarkerText(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def path(self, name: str = "page.pdf") -> str:
        return os.path.join(self.folder.name, name)

    def test_marker_is_removed_from_the_text_layer(self):
        path = write_page(self.path(), MARKER + AFTER, CODES)
        self.assertIn("__hdr_1__AB", shown(path))

        result = marker_text.strip(path)

        self.assertEqual(
            {"pages": 1, "runs": 1, "markers": 1, "undecodable": 0},
            {key: result[key] for key in ("pages", "runs", "markers", "undecodable")},
        )
        self.assertNotIn("__hdr_1__", shown(path))
        self.assertIn("AB", shown(path))

    def test_marker_codes_become_the_face_space_code(self):
        path = write_page(self.path(), MARKER + AFTER, CODES)

        marker_text.strip(path)

        # the run keeps its length, so every glyph after the marker keeps its position
        self.assertEqual(run([0x0006] * len(MARKER) + AFTER), drawn(path))

    def test_marker_codes_are_deleted_when_the_face_states_no_space(self):
        path = write_page(self.path(), MARKER + AFTER, {k: v for k, v in CODES.items() if v != " "})

        result = marker_text.strip(path)

        self.assertEqual(1, result["markers"])
        self.assertEqual(run(AFTER), drawn(path))
        self.assertEqual("AB", shown(path))

    def test_undecodable_face_is_left_alone_and_counted(self):
        path = write_page(self.path(), MARKER + AFTER, None)
        original = drawn(path)

        result = marker_text.strip(path)

        self.assertEqual(1, result["undecodable"])
        self.assertEqual(0, result["markers"])
        self.assertEqual(0, result["pages"])
        self.assertEqual(original, drawn(path))

    def test_page_without_markers_is_untouched(self):
        path = write_page(self.path(), AFTER, CODES)
        with open(path, "rb") as handle:
            before = handle.read()

        result = marker_text.strip(path)

        self.assertEqual(0, result["pages"])
        with open(path, "rb") as handle:
            self.assertEqual(before, handle.read())

    def test_content_anchor_is_a_marker_too(self):
        anchor = [
            0x0001,
            0x0001,
            0x0009,
            0x000A,
            0x000B,
            0x000C,
            0x000D,
            0x000B,
            0x000C,
            0x0001,
            0x0001,
        ]
        table = {**CODES, 0x000A: "O", 0x000B: "N", 0x000C: "T", 0x000D: "E"}
        path = write_page(self.path(), anchor, table)

        result = marker_text.strip(path)

        self.assertEqual(1, result["markers"])
        self.assertEqual(run([0x0006] * len(anchor)), drawn(path))

    def test_second_pass_finds_nothing(self):
        path = write_page(self.path(), MARKER + AFTER, CODES)
        marker_text.strip(path)
        with open(path, "rb") as handle:
            once = handle.read()

        result = marker_text.strip(path)

        self.assertEqual(0, result["markers"])
        with open(path, "rb") as handle:
            self.assertEqual(once, handle.read())

    def test_marker_pages_names_the_pages_that_still_show_one(self):
        path = write_page(self.path(), MARKER + AFTER, CODES)
        with mock.patch.object(
            marker_text.pdf_pages, "cached_page_texts", side_effect=lambda _path: [shown(path)]
        ):
            self.assertEqual([0], marker_text.marker_pages(path))
            marker_text.strip(path)
            self.assertEqual([], marker_text.marker_pages(path))

    def test_missing_reader_is_reported_rather_than_silent(self):
        path = write_page(self.path(), MARKER + AFTER, CODES)

        with mock.patch.object(marker_text, "available", return_value=None):
            result = marker_text.strip(path)

        self.assertEqual("未安装 pikepdf", result["skipped"])
        self.assertIn("__hdr_1__", shown(path))

    def test_a_face_the_page_does_not_name_leaves_its_run_undecodable(self):
        path = write_page(self.path(), MARKER + AFTER, CODES)
        import pikepdf

        with pikepdf.open(path, allow_overwriting_input=True) as pdf:
            page = pdf.pages[0]
            page.Contents = pdf.make_stream(
                b"BT /F9 12 Tf 10 800 Td <" + run(MARKER + AFTER).hex().encode() + b"> Tj ET\n"
            )
            pdf.save(path)

        result = marker_text.strip(path)

        self.assertEqual(1, result["undecodable"])
        self.assertEqual(0, result["markers"])

    def test_a_tj_array_is_rewritten_item_by_item(self):
        """`TJ` draws a list: the kerning numbers between its strings are not text."""
        path = write_page(self.path(), MARKER + AFTER, CODES)
        pdf, instruction = tj_instruction(path)
        self.addCleanup(pdf.close)
        face = {"codes": CODES, "width": 2, "space": run([0x0006])}

        updated, found = marker_text._strip_run(instruction, face, "TJ")

        self.assertEqual(1, found)
        self.assertEqual(run([0x0006] * len(MARKER)), bytes(updated.operands[0][0]))
        self.assertEqual(-120, updated.operands[0][1])
        self.assertEqual(run(AFTER), bytes(updated.operands[0][2]))

    def test_a_tj_array_without_a_marker_is_the_same_instruction(self):
        path = write_page(self.path(), AFTER, CODES)
        pdf, instruction = tj_instruction(path, first=AFTER)
        self.addCleanup(pdf.close)

        returned, found = marker_text._strip_run(
            instruction, {"codes": CODES, "width": 2, "space": run([0x0006])}, "TJ"
        )

        self.assertEqual(0, found)
        self.assertIs(instruction, returned)

    def test_a_real_valued_kerning_is_not_read_as_text(self):
        """pikepdf decodes a PDF real to `Decimal`: `bytes()` on one raises, so it is no run."""
        path = write_page(self.path(), MARKER + AFTER, CODES)
        import pikepdf

        with pikepdf.open(path, allow_overwriting_input=True) as pdf:
            page = pdf.pages[0]
            page.Contents = pdf.make_stream(
                b"BT /F1 12 Tf 10 800 Td [<"
                + run(MARKER).hex().encode()
                + b"> -0.5 <"
                + run(AFTER).hex().encode()
                + b">] TJ ET\n"
            )
            pdf.save(path)

        result = marker_text.strip(path)

        self.assertEqual(1, result["markers"])
        self.assertNotIn("__hdr_1__", shown(path))
        self.assertIn("AB", shown(path))
        pdf = pikepdf.open(path)
        self.addCleanup(pdf.close)
        found = [
            instruction
            for instruction in pikepdf.parse_content_stream(pdf.pages[0])
            if str(instruction.operator) == "TJ"
        ]
        self.assertTrue(found, "the stripped page no longer draws a TJ array")
        # `== -0.5` would hold for a float too; the type is the claim, not the value
        self.assertIsInstance(found[0].operands[0][1], Decimal)

    def test_a_page_that_draws_with_tj_is_stripped_as_well(self):
        """Chromium states some runs as a `TJ` array, and a marker inside one is text."""
        path = write_page(self.path(), MARKER + AFTER, CODES)
        import pikepdf

        with pikepdf.open(path, allow_overwriting_input=True) as pdf:
            page = pdf.pages[0]
            page.Contents = pdf.make_stream(
                b"BT /F1 12 Tf 10 800 Td [<"
                + run(MARKER).hex().encode()
                + b"> -120 <"
                + run(AFTER).hex().encode()
                + b">] TJ ET\n"
            )
            pdf.save(path)

        result = marker_text.strip(path)

        self.assertEqual(1, result["markers"])
        self.assertNotIn("__hdr_1__", shown(path))
        self.assertIn("AB", shown(path))

    def test_a_null_operand_is_carried_through_and_the_marker_still_goes(self):
        """pikepdf decodes a PDF `null` to `None`: it is no text, so it is no run."""
        path = write_page(self.path(), MARKER + AFTER, CODES)
        import pikepdf

        with pikepdf.open(path, allow_overwriting_input=True) as pdf:
            page = pdf.pages[0]
            page.Contents = pdf.make_stream(
                b"BT /F1 12 Tf 10 800 Td [<"
                + run(MARKER).hex().encode()
                + b"> null <"
                + run(AFTER).hex().encode()
                + b">] TJ ET\n"
            )
            pdf.save(path)

        result = marker_text.strip(path)

        self.assertEqual(1, result["markers"])
        self.assertNotIn("__hdr_1__", shown(path))
        self.assertIn("AB", shown(path))
        pdf = pikepdf.open(path)
        self.addCleanup(pdf.close)
        found = [
            instruction
            for instruction in pikepdf.parse_content_stream(pdf.pages[0])
            if str(instruction.operator) == "TJ"
        ]
        self.assertTrue(found, "the stripped page no longer draws a TJ array")
        self.assertIsNone(found[0].operands[0][1])

    def test_a_skipped_pass_is_logged_as_a_warning(self):
        class Recorder:
            def __init__(self) -> None:
                self.warnings: list[str] = []
                self.infos: list[str] = []

            def warning(self, template: str, *args) -> None:
                self.warnings.append(template % args)

            def info(self, template: str, *args) -> None:
                self.infos.append(template % args)

        recorder = Recorder()
        marker_text.log_result(
            "page.pdf",
            {"skipped": "未安装 pikepdf", "pages": 0, "markers": 0, "runs": 0, "undecodable": 0},
            recorder,
        )

        self.assertEqual(1, len(recorder.warnings))
        self.assertIn("未安装 pikepdf", recorder.warnings[0])
        self.assertEqual([], recorder.infos)


class ReaderProbe(unittest.TestCase):
    """`available()` answers a version or None — a probe that fails is still an answer."""

    def test_a_host_without_the_reader_has_no_version(self):
        with mock.patch.object(importlib.util, "find_spec", return_value=None):
            self.assertIsNone(marker_text.available())

    def test_a_probe_that_raises_counts_as_absent(self):
        with mock.patch.object(importlib.util, "find_spec", side_effect=ValueError("no module")):
            self.assertIsNone(marker_text.available())


class FaceTable(unittest.TestCase):
    """The face a `Tf` names, read once: a width, a table, and nothing when unnamed."""

    def test_a_face_the_page_does_not_name_is_none(self):
        page = types.SimpleNamespace(Resources={"/Font": {}})
        self.assertIsNone(marker_text._face(page, "/F9", {}))

    def test_a_direct_face_is_keyed_by_identity_and_draws_one_byte_per_code(self):
        font = {"/Subtype": "/TrueType"}
        page = types.SimpleNamespace(Resources={"/Font": {"/F1": font}})
        faces: dict = {}

        entry = marker_text._face(page, "/F1", faces)

        self.assertEqual((1, {}), (entry["width"], entry["codes"]))
        self.assertIs(entry, marker_text._face(page, "/F1", faces))
        self.assertEqual(1, len(faces))


class MarkerVocabulary(unittest.TestCase):
    def test_one_regex_states_what_a_marker_reads_as(self):
        for text in ("__hdr_0__", "__hdr_657__", "__CONTENT__"):
            self.assertTrue(markers.MARKER_TEXT_RE.search(text), text)
        self.assertIsNotNone(markers.MARKER_RE.search("__hdr_9__"))
        self.assertIsNone(markers.MARKER_TEXT_RE.search("__hdr_x__"))


if __name__ == "__main__":
    unittest.main()
