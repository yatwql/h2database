#!/usr/bin/env python3
"""The picture generator lives in the toolchain, and its output is deterministic.

A figure has two renderings: the ASCII block the manuscript holds (what a reader of the
repository can diff) and the SVG that goes into the artifact. The second is produced
from the first, so the two can never be two different pictures — and the generator is
code, not a one-off script beside the assets.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

FIGURE = """┌──────┐      ┌──────┐
│ 解析 │─────▶│ 执行 │
└──────┘      └──────┘
"""

# a stack of two boxes with one arrow: the second shape a script can draw
LAYERED = "┌────┐\n│ 解析 │\n└────┘\n ▼\n┌────┐\n│ 执行 │\n└────┘\n"


class SvgFigureTest(unittest.TestCase):
    def setUp(self):
        self.svg = _fixture.load_module(_fixture.BOOK_ROOT, "svgfigures")

    def test_a_figure_survives_the_round_trip_of_its_own_bytes(self):
        first = self.svg.from_text(FIGURE)
        self.assertEqual(first, self.svg.from_text(FIGURE))

    def test_the_geometry_is_the_text_geometry(self):
        """CJK counts as two cells, so the run starts where the character starts."""
        payload = self.svg.from_text(FIGURE)
        self.assertIn('viewBox="0 0 ', payload)
        # the second run on line 1 begins after 6 cells plus the 6 spaces between them
        x = self.svg.x_of("┌──────┐      ┌──────┐", 14)
        self.assertGreater(x, self.svg.PADDING)
        self.assertIn(f'x="{x:.1f}"', payload)

    def test_one_run_per_string_not_per_character(self):
        """A `<text>` per character made a figure 35 KB instead of 6 KB."""
        payload = self.svg.from_text(FIGURE)
        runs = payload.count("<text")
        self.assertLess(runs, sum(len(line.strip()) for line in FIGURE.split("\n")))
        self.assertGreaterEqual(runs, 4)

    def test_no_timestamp_random_id_or_external_reference(self):
        payload = self.svg.from_text(FIGURE)
        # the namespace is the one allowed URL; an external reference is not
        self.assertNotIn("<image", payload)
        self.assertNotIn("xlink:href", payload)
        self.assertNotIn("<script", payload)
        self.assertNotRegex(payload, r'id="[0-9a-f]{6,}"')


class DiagramAssetTest(unittest.TestCase):
    """`diagram_assets.py` writes the asset from its fence, and reports drift."""

    CHAPTER = (
        "**图 1-1: 数据流**\n\n"
        "![图 1-1 数据流](assets/diagrams/fig-1-1.svg)\n"
        "<!-- ascii-fallback -->\n"
        "```text\n┌──────┐\n│ 解析 │\n└──────┘\n```\n"
    )

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.manuscript = os.path.join(self.root, "data", "manuscript")
        with open(os.path.join(self.manuscript, "ch1.md"), "w", encoding="utf-8") as handle:
            handle.write(self.CHAPTER)
        self.mod = _fixture.load_module(self.root, "diagram_assets")

    def test_a_missing_asset_is_reported(self):
        found = self.mod.drift("ch1.md")
        self.assertEqual([item["reason"] for item in found], ["missing"])

    def test_writing_the_asset_makes_it_match_its_fence(self):
        item = self.mod.pairs("ch1.md")[0]
        self.mod.write_asset(item)
        self.assertEqual(self.mod.drift("ch1.md"), [])

    def test_a_redrawn_fence_makes_the_asset_stale(self):
        self.mod.write_asset(self.mod.pairs("ch1.md")[0])
        with open(os.path.join(self.manuscript, "ch1.md"), "w", encoding="utf-8") as handle:
            handle.write(self.CHAPTER.replace("│ 解析 │", "│ 编译 │"))
        self.assertEqual([item["reason"] for item in self.mod.drift("ch1.md")], ["stale"])


class OutlineRenderingTest(unittest.TestCase):
    """The font-free rendering: every label is an outline, and a missing face draws none."""

    def setUp(self):
        self.svg = _fixture.load_module(_fixture.BOOK_ROOT, "svgfigures")

    def faces_present(self) -> bool:
        """Whether the two faces the renderer names are files on this machine."""
        return bool(
            self.svg._first_existing(self.svg.LATIN_FACE_CANDIDATES)
            and self.svg._first_existing(self.svg.CJK_FACE_CANDIDATES)
        )

    def test_the_labels_are_drawn_as_paths_rather_than_text(self):
        if not self.faces_present():
            self.skipTest("描边渲染要读本机的两个字体文件")
        payload = self.svg.from_text_with_paths(FIGURE)
        self.assertNotIn("<text", payload)
        # one `<path` per drawn run at least: a payload with no outline at all is the
        # failure mode this case exists for, and the absence of `<text` says nothing about it
        self.assertGreaterEqual(payload.count("<path"), 4)
        self.assertEqual(payload, self.svg.from_text_with_paths(FIGURE))

    def test_without_a_face_no_label_is_drawn(self):
        # fontTools is optional and the faces are files: an unreadable one takes every label
        # with it, which is why the asset writer refuses a rendering that drew nothing
        with mock.patch.object(self.svg, "_face", return_value=None):
            payload = self.svg.from_text_with_paths(FIGURE)
        self.assertNotIn("<path", payload)
        self.assertNotIn("<text", payload)
        self.assertIn("<svg", payload)


class StructuralShapeTest(unittest.TestCase):
    """Only the shapes a script can honestly draw get drawn; the rest stay vectorised."""

    def setUp(self):
        self.svg = _fixture.load_module(_fixture.BOOK_ROOT, "svgfigures")

    def test_a_tree_is_recognised_by_its_branches(self):
        body = "  ├── Table\n  │   ├── TableBase\n  └── MVTable\n"
        self.assertEqual(self.svg.classify_shape(body), "tree")
        self.assertIn("<text", self.svg.structural_from_text(body))

    def test_a_stack_of_boxes_is_layered(self):
        body = "┌────┐\n│ a  │\n└────┘\n ▼\n┌────┐\n│ b  │\n└────┘\n"
        self.assertEqual(self.svg.classify_shape(body), "layered")

    def test_a_chain_is_flow(self):
        self.assertEqual(self.svg.classify_shape("A → B → C"), "flow")

    def test_free_art_is_not_drawn(self):
        body = "  ~~~ 自由坐标图 ~~~\n   /\\  \n"
        self.assertEqual(self.svg.classify_shape(body), "free")
        self.assertEqual(self.svg.structural_from_text(body), "")

    def test_the_estimate_grows_with_the_element_count(self):
        small = "  ├── a\n  ├── b\n  └── c\n"
        big = "".join(f"  ├── n{index}\n" for index in range(12))
        self.assertLess(
            self.svg.structural_bytes(small, "tree"),
            self.svg.structural_bytes(big, "tree"),
        )

    def test_a_stack_of_boxes_is_estimated_by_its_boxes_and_arrows(self):
        self.assertEqual(self.svg.structural_elements(LAYERED, "layered"), 6)
        self.assertEqual(
            self.svg.structural_bytes(LAYERED, "layered"),
            self.svg.STRUCT_K + self.svg.STRUCT_PER * 6,
        )

    def test_a_chain_is_estimated_by_its_nodes(self):
        self.assertEqual(self.svg.structural_elements("A → B → C", "flow"), 6)

    def test_free_art_is_estimated_at_nothing(self):
        self.assertEqual(self.svg.structural_elements("~~~~", "free"), 0)

    def test_a_stack_of_boxes_is_drawn_one_box_per_title(self):
        payload = self.svg.structural_from_text(LAYERED)
        self.assertIn("structural layered", payload)
        self.assertEqual(payload.count("<rect"), 2)
        self.assertIn("解析", payload)
        self.assertEqual(payload, self.svg.structural_from_text(LAYERED))

    def test_a_box_with_no_title_keeps_its_frame_and_no_label(self):
        # the label is read off the next two rows; a box whose inside is blank has none
        body = "┌────┐\n│    │\n\n ▼\n┌────┐\n│    │\n"
        payload = self.svg.structural_from_text(body)
        self.assertEqual(payload.count("<rect"), 2)
        self.assertEqual(payload.count('<text x="32" y="42"></text>'), 1)

    def test_a_chain_is_drawn_with_one_arrow_between_its_nodes(self):
        payload = self.svg.structural_from_text("A → B → C")
        self.assertIn("structural flow", payload)
        self.assertEqual(payload.count("<rect"), 3)
        self.assertEqual(payload.count("<line"), 2)

    def test_a_chain_of_nothing_is_not_a_picture(self):
        # two arrows with no node between them: the shape is a chain, the drawing empty
        self.assertEqual(self.svg.classify_shape("→→"), "flow")
        self.assertEqual(self.svg.structural_from_text("→→"), "")

    def test_only_the_branch_lines_of_a_tree_become_nodes(self):
        body = "类名\n  ├── Table\n  │   ├── TableBase\n  └── MVTable\n"
        payload = self.svg.structural_from_text(body)
        self.assertEqual(payload.count("<text"), 3)
        self.assertNotIn("类名", payload)

    def test_a_fence_of_punctuation_keeps_all_of_itself(self):
        # no word in the body, so nothing can be dropped and coverage is complete
        self.assertEqual(self.svg.text_coverage("──┼──"), 1.0)


class WrittenFigureTest(unittest.TestCase):
    """`write` is the only entry point that touches disk, and it writes the same bytes."""

    def setUp(self):
        self.svg = _fixture.load_module(_fixture.BOOK_ROOT, "svgfigures")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_the_written_asset_is_the_rendering_of_its_fence(self):
        path = os.path.join(self.tmp.name, "fig-1-1.svg")
        self.assertEqual(self.svg.write(FIGURE, path), path)
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), self.svg.from_text(FIGURE))


class FontFaceTest(unittest.TestCase):
    """Which face a label is drawn with, and what happens when there is none."""

    def setUp(self):
        self.svg = _fixture.load_module(_fixture.BOOK_ROOT, "svgfigures")

    def test_the_first_candidate_that_is_a_file_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            present = os.path.join(tmp, "face.ttf")
            open(present, "wb").close()
            absent = os.path.join(tmp, "not-here.ttf")
            self.assertEqual(self.svg._first_existing([absent, present]), present)

    def test_no_candidate_at_all_is_the_empty_path(self):
        self.assertEqual(self.svg._first_existing(["/nonexistent/face.ttf"]), "")

    def test_a_face_file_that_is_not_there_is_no_face(self):
        self.assertIsNone(self.svg._face("/nonexistent/font.ttf"))

    def test_without_font_tools_every_label_is_left_undrawn(self):
        # fontTools is optional: the renderer says so by returning no face at all
        with mock.patch.dict(sys.modules, {"fontTools": None, "fontTools.ttLib": None}):
            self.assertIsNone(
                self.svg._face(self.svg._first_existing(self.svg.LATIN_FACE_CANDIDATES))
            )

    def test_a_run_with_no_face_draws_nothing_and_still_measures_its_cells(self):
        self.assertEqual(self.svg._run_path("ab", None, None), ("", 2))

    def test_a_character_the_face_cannot_map_is_skipped(self):
        self.assertEqual(self.svg._run_path("a", (None, {}, 1000, None), None), ("", 1))

    def test_a_glyph_that_draws_nothing_adds_no_path(self):
        latin = self.svg._face(self.svg._first_existing(self.svg.LATIN_FACE_CANDIDATES))
        if latin is None:
            self.skipTest("描边渲染要读本机的拉丁字体")
        # the space is in the cmap and draws no outline: a pen advance and no element
        self.assertEqual(self.svg._run_path(" ", latin, None), ("", 1))


if __name__ == "__main__":
    unittest.main()
