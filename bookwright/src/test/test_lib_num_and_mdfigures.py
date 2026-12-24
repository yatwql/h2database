#!/usr/bin/env python3
"""The coercions and the one-figure-source rule, on their own edges."""

from __future__ import annotations

import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


class InternalMarkerStripTest(unittest.TestCase):
    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "_mdfigures")

    def test_a_longform_marker_joined_to_prose_is_stripped_too(self):
        text = "正文一句。<!-- /longform:architecture -->\n下一句。\n"
        self.assertEqual(self.mod.strip_internal_markers(text), "正文一句。\n下一句。\n")

    def test_a_standalone_marker_line_is_dropped(self):
        text = "<!-- longform:flows -->\n正文。\n<!-- /longform:flows -->\n"
        self.assertEqual(self.mod.strip_internal_markers(text), "正文。\n")


class CoercionTest(unittest.TestCase):
    """A mistyped knob must not turn a report into a traceback."""

    def setUp(self):
        self.num = _fixture.load_module(_fixture.BOOK_ROOT, "_num")

    def test_int_accepts_numbers_and_numeric_strings(self):
        self.assertEqual(self.num.as_int(7), 7)
        self.assertEqual(self.num.as_int("7"), 7)
        self.assertEqual(self.num.as_int(7.9), 7)

    def test_int_falls_back_on_absent_or_text(self):
        self.assertEqual(self.num.as_int(None, 5), 5)
        self.assertEqual(self.num.as_int("seven", 5), 5)
        self.assertEqual(self.num.as_int([], 5), 5)

    def test_float_accepts_numbers_and_numeric_strings(self):
        self.assertAlmostEqual(self.num.as_float("2.5"), 2.5)
        self.assertAlmostEqual(self.num.as_float(3), 3.0)

    def test_float_falls_back_on_absent_or_text(self):
        self.assertAlmostEqual(self.num.as_float(None, 1.5), 1.5)
        self.assertAlmostEqual(self.num.as_float("n/a", 1.5), 1.5)


class FigureFormTest(unittest.TestCase):
    """`ascii` form drops the picture line; `image` keeps it and drops its fence."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "_mdfigures")

    def test_ascii_keeps_prose_that_sat_between_picture_and_fence(self):
        # the paragraph between the picture line and its drawing is not a layout accident:
        # the fallback form drops the picture and the marker and must leave both the
        # paragraph and the fence it introduced
        text = (
            "**图 1-1**\n\n![图 1-1](a.svg)\n<!-- ascii-fallback -->\n\n正文。\n\n"
            "```text\n┌──┐\n└──┘\n```\n"
        )
        out, counts = self.mod.apply_diagram_form(text, "ascii")
        self.assertNotIn("![", out)
        self.assertIn("正文。", out)
        self.assertIn("┌──┐", out)
        self.assertIn("```text", out)
        self.assertEqual(counts["images"], 1)

    def test_image_form_finds_the_fence_behind_a_lead_in_paragraph(self):
        # the same text in the other form: the picture replaces the drawing, so the window
        # that looks past the paragraph for the fence is what keeps the reader from
        # getting both. Without it the fence stays and the figure is drawn twice.
        text = (
            "**图 1-1**\n\n![图 1-1](a.svg)\n<!-- ascii-fallback -->\n\n正文。\n\n"
            "```text\n┌──┐\n└──┘\n```\n"
        )
        out, counts = self.mod.apply_diagram_form(text, "image")
        self.assertIn("![图 1-1]", out)
        self.assertNotIn("┌──┐", out)
        self.assertEqual(counts["fallbacks"], 1)

    def test_image_form_drops_the_fence_and_keeps_the_picture(self):
        text = "**图 1-1**\n\n![图 1-1](a.svg)\n<!-- ascii-fallback -->\n```text\n┌──┐\n```\n"
        out, _counts = self.mod.apply_diagram_form(text, "image")
        self.assertIn("![图 1-1]", out)
        self.assertNotIn("┌──┐", out)

    def test_a_listing_under_the_picture_is_not_read_as_its_fallback(self):
        # a `java` fence is a quotation the book prints in either form: the picture
        # replaced the drawing, not the listing, and only one fence is a figure
        text = "**图 1-1**\n\n![图 1-1](a.svg)\n<!-- ascii-fallback -->\n```java\nint a;\n```\n"
        out, counts = self.mod.apply_diagram_form(text, "image")
        self.assertIn("int a;", out)
        self.assertEqual(counts["fallbacks"], 0)

    def test_the_statement_rows_of_a_fence_do_not_reach_the_delivery(self):
        # a fence prints its contents literally, so the rows a writer and the gates read
        # would reach the reader as labels in the middle of the drawing
        text = (
            "**图 1-1**\n\n![图 1-1](a.svg)\n<!-- ascii-fallback -->\n"
            "```text\n<!-- 源：pkg/A.java:4-9 -->\n┌──┐\n省略：内部字段\n```\n"
        )
        out, _counts = self.mod.apply_diagram_form(text, "ascii")
        self.assertIn("┌──┐", out)
        self.assertNotIn("源：", out)
        self.assertNotIn("省略：", out)

    def test_a_line_that_is_not_a_figure_picture_is_left_alone(self):
        text = "普通链接：![截图](shot.png)\n"
        out, counts = self.mod.apply_diagram_form(text, "ascii")
        self.assertIn("![截图]", out)
        self.assertEqual(counts["images"], 0)

    def test_ascii_form_leaves_text_without_pictures_byte_identical(self):
        text = "# 标题\n\n正文一。\n\n```text\n图\n```\n"
        out, counts = self.mod.apply_diagram_form(text, "ascii")
        self.assertEqual(out, text)
        self.assertEqual(counts["images"], 0)


class OwnedFenceTest(unittest.TestCase):
    """`owned_fence` finds a drawing by the caption that owns it, not by a pairing."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "_mdfigures")

    def fence(self, text: str, index: int = 0):
        return self.mod.owned_fence(text.split("\n"), index)

    def test_a_caption_owns_the_fence_under_its_blank_line(self):
        found, reason = self.fence("**图 1-1: 甲**\n\n```text\n┌──┐\n└──┘\n```\n")
        self.assertEqual(reason, "")
        self.assertEqual(found[0], 2)
        self.assertEqual(found[1], 6)
        self.assertEqual(found[2], ["┌──┐", "└──┘"])

    def test_the_picture_line_and_its_marker_are_an_index_not_a_precondition(self):
        text = (
            "**图 1-1: 甲**\n\n![图 1-1: 甲](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n┌──┐\n└──┘\n```\n"
        )
        found, reason = self.fence(text)
        self.assertEqual(reason, "")
        self.assertEqual(found[2], ["┌──┐", "└──┘"])

    def test_a_drawing_behind_a_lead_in_belongs_to_the_caption_above_it(self):
        found, reason = self.fence("**图 1-1: 甲**\n\n这一段说明读法。\n\n```text\n图\n```\n")
        self.assertEqual(reason, "")
        self.assertEqual(found[2], ["图"])

    def test_a_table_under_the_caption_is_the_figure(self):
        found, reason = self.fence("**图 1-1: 甲**\n\n| a | b |\n| --- | --- |\n")
        self.assertIsNone(found)
        self.assertEqual(reason, "table-figure")

    def test_a_listing_under_the_caption_is_not_a_drawing(self):
        found, reason = self.fence("**图 1-1: 甲**\n\n```java\nint a;\n```\n")
        self.assertIsNone(found)
        self.assertEqual(reason, "code-fence")

    def test_a_caption_with_nothing_drawn_owns_nothing(self):
        found, reason = self.fence("**图 1-1: 甲**\n\n正文一段。\n")
        self.assertIsNone(found)
        self.assertEqual(reason, "no-fence")

    def test_the_neighbours_drawing_is_not_stolen(self):
        # two captions over one drawing: this book's own shape, and the first one owns
        # nothing rather than reaching past its neighbour for the fence
        text = "**图 1-1: 甲**\n**图 1-2: 乙**\n\n```text\n图\n```\n"
        found, reason = self.mod.owned_fence(text.split("\n"), 0)
        self.assertIsNone(found)
        self.assertEqual(reason, "no-fence")
        found, reason = self.mod.owned_fence(text.split("\n"), 1)
        self.assertEqual(reason, "")
        self.assertEqual(found[2], ["图"])

    def test_a_heading_ends_the_block_a_caption_owns(self):
        # the fence under the next heading is the next section's drawing: taking it would
        # write it into this figure's asset and compare it against it, green either way
        found, reason = self.fence("**图 1-1: 甲**\n\n## 下一节\n\n```text\n图\n```\n")
        self.assertIsNone(found)
        self.assertEqual(reason, "no-fence")

    def test_a_provenance_line_reads_back_as_the_range_it_was_written_from(self):
        # the writer and the figure-content gate meet on this one shape
        tag = self.mod.source_tag("pkg/Type.java", 1234, 1290)
        self.assertEqual(tag, "<!-- 源：pkg/Type.java:1234-1290 -->")
        self.assertEqual(self.mod.source_range(tag), ("pkg/Type.java", 1234, 1290))
        self.assertIsNone(self.mod.source_range("<!-- 源：pkg/Type.java:12 -->"))
        self.assertTrue(self.mod.carries_omission("省略：private 字段"))
        self.assertFalse(self.mod.carries_omission("└── Table"))


class OwnedFenceAboveTest(unittest.TestCase):
    """A caption under its drawing owns it only when the fence is free and the bytes agree.

    The fixture is a book of its own: the asset is the evidence here, and writing one into
    the checkout's manuscript is what the suite's isolation guard forbids.
    """

    DRAWING = "┌──┐\n└──┘"
    FENCE = f"```text\n{DRAWING}\n```\n"
    PICTURE = "![图 1-1: 甲](assets/diagrams/fig-1-1.svg)\n"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "_mdfigures")

    def asset(self, body: str, name: str = "fig-1-1.svg") -> None:
        """Write an asset the way the generator would: its rendering of `body`."""
        path = os.path.join(self.root, "data", "manuscript", "assets", "diagrams", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.mod.rendered_body(body))

    def owned(self, text: str, index: int):
        return self.mod.owned_fence(text.split("\n"), index)

    def test_a_caption_under_its_drawing_owns_it_when_the_fence_is_free(self):
        found, reason = self.owned(self.FENCE + "\n**图 1-1: 甲**\n", 5)
        self.assertEqual(reason, "")
        self.assertEqual(found[0], 0)
        self.assertEqual(found[2], self.DRAWING.split("\n"))

    def test_a_picture_that_renders_the_fence_above_proves_the_caption_owns_it(self):
        self.asset(self.DRAWING)
        found, reason = self.owned(self.FENCE + "\n**图 1-1: 甲**\n\n" + self.PICTURE, 5)
        self.assertEqual(reason, "")
        self.assertEqual(found[0], 0)

    def test_a_picture_that_renders_another_fence_leaves_the_caption_owning_nothing(self):
        # the asset is the fourth opinion, and it is the one that can be checked: moving a
        # caption onto the drawing above it is a claim about which fence that drawing is
        self.asset("另一张图\n")
        found, reason = self.owned(self.FENCE + "\n**图 1-1: 甲**\n\n" + self.PICTURE, 5)
        self.assertIsNone(found)
        self.assertEqual(reason, "asset-elsewhere")

    def test_a_fence_another_caption_already_owns_is_not_taken(self):
        text = "**图 1-1: 甲**\n\n" + self.FENCE + "\n**图 1-2: 乙**\n"
        found, reason = self.owned(text, 7)
        self.assertIsNone(found)
        self.assertEqual(reason, "no-fence")

    def test_a_caption_above_the_fence_is_still_read_downward_first(self):
        # the caption nearest the drawing is the one that owns it, whichever way it reads
        text = self.FENCE + "\n**图 1-1: 甲**\n"
        found, _reason = self.owned(text, 5)
        self.assertEqual(found[0], 0)
        self.assertIsNone(self.owned(text, 0)[0])


class OmissionRowTest(unittest.TestCase):
    """The `省略：` row: every omitted name, on rows the fence's column budget can hold."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "_mdfigures")

    def names_of(self, rows: list[str]) -> list[str]:
        """The names a set of rows carries, in order — what the gate reads back."""
        joined = "、".join(row[len("省略：") :] for row in rows)
        return [name for name in joined.split("、") if name]

    def test_a_range_with_nothing_omitted_gets_no_row(self):
        self.assertEqual(self.mod.omission_rows([], 100), [])

    def test_the_row_names_every_omitted_member(self):
        self.assertEqual(self.mod.omission_rows(["count", "run"], 100), ["省略：count、run"])

    def test_a_list_too_long_for_the_budget_wraps_instead_of_losing_a_name(self):
        # a truncated list is exactly the silent omission the row exists to make visible, so
        # the name that does not fit opens the next row rather than disappearing
        names = [f"member{index:02d}Name" for index in range(12)]
        rows = self.mod.omission_rows(names, 40)
        self.assertGreater(len(rows), 1)
        self.assertEqual(self.names_of(rows), names)
        for row in rows:
            self.assertTrue(self.mod.carries_omission(row), row)
            self.assertLessEqual(self.mod._mdutil.display_width(row), 40, row)

    def test_a_sketch_row_is_a_statement_row_and_the_drawing_keeps_its_own(self):
        # a continuation line without the mark would print inside the picture: the gate
        # strips a row because it starts with the mark, so the wrap repeats the mark
        rows = self.mod.omission_rows([f"member{index:02d}Name" for index in range(6)], 40)
        self.assertTrue(all(self.mod.statement_row(row) for row in rows))


if __name__ == "__main__":
    unittest.main()
