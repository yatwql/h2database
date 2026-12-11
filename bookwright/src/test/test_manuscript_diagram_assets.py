#!/usr/bin/env python3
"""diagram_assets: the judgements it makes about pictures, on fixture text."""

from __future__ import annotations

import importlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()


def caption_block(prose: int) -> str:
    """A caption, a lead-in of `prose` lines, and the drawing it owns."""
    rows = ["**图 1-1: 说明**", ""] + [f"第{step}句导语。" for step in range(prose)]
    rows += ["", "```text", "┌──┐", "└──┘", "```", ""]
    return "\n".join(rows)


class DiagramAssetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "diagram_assets")
        self.svg = _fixture.load_module(self.root, "svgfigures")
        self.fq = _fixture.load_module(self.root, "figurequality")

    def test_alt_text_replaces_the_characters_that_end_the_syntax(self):
        self.assertEqual(self.mod.alt_text("查询（含 JOIN）"), "查询·含 JOIN·")
        self.assertEqual(self.mod.alt_text("plain"), "plain")

    def test_a_light_ink_is_not_printable(self):
        quality = importlib.import_module("lib.figurequality")
        self.assertGreater(quality.luminance("#e6edf3"), quality.MIN_LUMINANCE)
        self.assertLess(quality.luminance("#1f2328"), quality.MIN_LUMINANCE)

    def test_a_colour_that_is_not_six_hex_digits_is_treated_as_white(self):
        quality = importlib.import_module("lib.figurequality")
        self.assertEqual(quality.luminance("#abc"), 1.0)
        self.assertEqual(quality.luminance("#zzzzzz"), 1.0)

    def test_the_judgements_are_the_ones_the_library_owns(self):
        # the command imports them back, so a judgement reaches the entry points and a
        # case can still patch it on the CLI module
        for name in (
            "figure_states",
            "block_limit",
            "contrast_problems",
            "switch_problems",
            "lead_in_kind",
            "manuscript_files",
        ):
            self.assertEqual(getattr(self.mod, name).__module__, "lib.figurequality", name)

    def test_a_lead_in_says_which_way_it_points(self):
        quality = importlib.import_module("lib.figurequality")
        self.assertEqual(quality.lead_in_kind("上图展示了三层结构"), "back")
        self.assertEqual(quality.lead_in_kind("以下按调用顺序列出"), "forward")
        self.assertEqual(quality.lead_in_kind("这张图画的是三层结构"), "neutral")

    def test_a_structural_drawing_that_drops_words_is_not_used(self):
        # a tree label set keeps no field or method words, so coverage is low
        body = "├── Table\n│   fields: schema, id\n└── MVTable\n│   基于 TransactionMap 行存储\n"
        self.assertLess(self.svg.text_coverage(body), 0.98)

    def test_a_verbatim_tree_has_full_coverage(self):
        body = "├── Table\n├── TableBase\n└── MVTable\n"
        self.assertGreaterEqual(self.svg.text_coverage(body), 0.98)

    def test_the_block_limit_comes_from_the_book_itself(self):
        # p95 of the prose blocks this book puts between a caption and its fence: a
        # measurement of the manuscript, so two different manuscripts give two different
        # limits — a constant in the toolchain cannot answer both. Patched where the
        # function reads it (`block_limit`'s own module), not on an import of the module.
        short = self.at("data/manuscript/ch1-test.md", caption_block(2))
        long = self.at("data/manuscript/ch2-test.md", caption_block(6))
        reading = self.mod.block_limit.__globals__
        with mock.patch.dict(reading, {"manuscript_files": lambda: [short]}):
            self.assertEqual(self.mod.block_limit(), 2)
        with mock.patch.dict(reading, {"manuscript_files": lambda: [short, long]}):
            self.assertEqual(self.mod.block_limit(), 6)

    # ── 状态机、切换、可读性、写图片行：都有判据，都得有用例 ──────────────
    def write(self, body: str, name: str = "ch1-test.md") -> str:
        path = os.path.join(self.root, "data", "manuscript", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_a_caption_with_a_picture_is_paired(self):
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n<!-- ascii-fallback -->\n\n```text\n图\n```\n"
        )
        states = self.mod.figure_states()
        self.assertEqual([e["figure"] for e in states.get("paired", [])], ["1-1"])

    def test_a_short_fence_is_skipped_by_the_page_guard(self):
        self.write("**图 1-1: 说明**\n\n```text\n一行\n```\n")
        states = self.mod.figure_states()
        self.assertEqual([e["figure"] for e in states.get("short-fence", [])], ["1-1"])

    def at(self, rel: str, body: str) -> str:
        """Write one file at its path inside the fixture book and return it."""
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_a_code_listing_is_not_a_drawing(self):
        self.write("**图 1-1: 说明**\n\n```java\nint a;\n```\n")
        self.assertIn("code-fence", self.mod.figure_states())

    def test_a_table_under_the_caption_is_the_figure(self):
        self.write("**图 1-1: 说明**\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n")
        states = self.mod.figure_states()
        self.assertEqual([e["figure"] for e in states.get("table-figure", [])], ["1-1"])

    def test_a_table_figure_is_not_a_gap_a_drawing_would_fill(self):
        self.table_book("**图 1-1: 说明**\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n")
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.mod.gaps()
        self.assertIn("table-figure 1", out.getvalue())
        self.assertIn("no-fence 0", out.getvalue())

    def table_book(self, chapter: str) -> None:
        """One chapter with the given body, and a second one with no caption at all."""
        self.write(chapter)
        self.write("# 第2章 测试章节\n\n正文一段。\n", "ch2-test.md")

    def test_the_decide_reading_counts_the_state_machines_table_figure(self):
        self.table_book("**图 1-1: 说明**\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n")
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.mod.decide()
        self.assertIn("table figure 1 · prose figure 0", out.getvalue())

    def test_the_decide_reading_uses_the_state_machines_window(self):
        # four prose lines under the caption put the table past `TABLE_WINDOW`, so the
        # machine reads the caption as pictureless prose; a reading with a wider window
        # of its own would still call it a table figure here
        lines = ["**图 1-1: 说明**", ""] + [f"第{step}句导语。" for step in range(4)]
        lines += ["", "| a | b |", "| --- | --- |", "| 1 | 2 |", ""]
        self.table_book("\n".join(lines))
        self.assertNotIn("table-figure", self.mod.figure_states())
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.mod.decide()
        self.assertIn("table figure 0 · prose figure 1", out.getvalue())

    def test_a_caption_and_its_fence_are_read_with_one_window(self):
        # five prose lines between the caption and its drawing: past the four-line
        # look-ahead this count used to give it, inside the window a fence is owned by
        lines = ["**图 1-1: 说明**", ""] + [f"第{step}句导语。" for step in range(5)]
        lines += ["", "```text", "┌──┐", "└──┘", "```", ""]
        self.write("\n".join(lines))
        mdfigures = importlib.import_module("lib._mdfigures")
        owned, reason = mdfigures.owned_fence(lines, 0)
        self.assertIsNotNone(owned, reason)
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.mod.gaps()
        self.assertRegex(out.getvalue(), r"lead-in +图 1-1 +ch1-test\.md")

    def test_a_long_block_that_names_a_structure_is_a_prose_figure(self):
        drawing = "".join(f"行{i}\n" for i in range(25))
        self.write(f"**图 1-1: 说明**\n\n这一段讲层次。\n```text\n{drawing}```\n")
        states = self.mod.figure_states()
        self.assertEqual([e["figure"] for e in states.get("prose-figure", [])], ["1-1"])

    def test_a_long_block_without_a_structure_is_only_movable(self):
        drawing = "".join(f"行{i}\n" for i in range(25))
        self.write(f"**图 1-1: 说明**\n\n这一段说一句话。\n```text\n{drawing}```\n")
        states = self.mod.figure_states()
        self.assertEqual([e["figure"] for e in states.get("movable", [])], ["1-1"])

    def test_a_manuscript_without_captions_has_no_block_limit(self):
        self.write("# 第1章 无图\n\n正文一段。\n")
        self.write("# 第2章 无图\n\n正文一段。\n", "ch2-test.md")
        self.assertEqual(self.mod.block_limit(), 0)

    def test_a_manifest_that_cannot_be_read_is_the_same_as_none(self):
        quality = importlib.import_module("lib.figurequality")
        self.assertEqual(quality.recorded_form(os.path.join(self.root, "nope.json")), "")
        self.assertEqual(
            quality.recorded_form(self.at("data/book/figure-manifest.json", "{not json")), ""
        )
        listed = self.at("data/book/figure-manifest.json", "[1, 2]")
        self.assertEqual(quality.recorded_form(listed), "")

    def test_a_picture_that_can_fall_back_switches(self):
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n<!-- ascii-fallback -->\n\n```text\n图\n```\n"
        )
        self.assertEqual(self.mod.switch_problems(), [])

    def test_a_light_asset_is_reported_by_the_contrast_gate(self):
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n<!-- ascii-fallback -->\n\n```text\n图\n```\n"
        )
        asset = os.path.join(self.root, "data", "manuscript", "assets", "diagrams", "fig-1-1.svg")
        os.makedirs(os.path.dirname(asset), exist_ok=True)
        with open(asset, "w", encoding="utf-8") as handle:
            handle.write('<svg><text fill="#e6edf3">浅色</text></svg>')
        problems = self.mod.contrast_problems()
        self.assertTrue(any("1-1" in problem for problem in problems), problems)

    def test_a_thin_stroke_or_a_small_font_is_not_printable(self):
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n图\n```\n"
        )
        self.at(
            "data/manuscript/assets/diagrams/fig-1-1.svg",
            '<svg><g stroke-width="0.5"/><text font-size="9" fill="#1f2328">甲</text></svg>',
        )
        problems = self.mod.contrast_problems()
        self.assertTrue(any("线宽" in problem for problem in problems), problems)
        self.assertTrue(any("字号" in problem for problem in problems), problems)

    def test_a_manifest_left_by_another_form_fails_the_gate(self):
        # the gate rewrites the manifest, so the form it compares has to be the one on
        # disk *before* the rewrite: read after it and the judgement always passes
        self.write("**图 1-1: 说明**\n\n```text\n图\n```\n")
        manifest = os.path.join(self.root, "data", "book", "figure-manifest.json")
        with open(manifest, "w", encoding="utf-8") as handle:
            json.dump({"total": 0, "diagram_form": "image", "states": {}}, handle)
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = self.mod.gate()
        self.assertEqual(code, 1, out.getvalue())
        self.assertIn("figure-manifest 记的是 image 形态", out.getvalue())

    def test_image_form_that_swallows_a_picture_is_reported(self):
        # the picture below sits inside the span the first one's fence removal covers:
        # the image form then renders neither its `![…]` nor its drawing
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n![图 1-1 附图](assets/diagrams/fig-1-1b.svg)\n\n"
            "```text\n图\n```\n"
        )
        problems = self.mod.switch_problems()
        self.assertTrue(any("image 形态少 1 张图片" in problem for problem in problems), problems)

    def test_apply_writes_the_picture_line_under_the_caption(self):
        path = self.write("**图 1-1: 查询（含 JOIN）**\n\n\n```text\n图\n```\n")
        code, message = self.mod.apply_figure("ch1-test.md", "图 1-1")
        self.assertEqual(code, 0, message)
        text = open(path, encoding="utf-8").read()
        self.assertIn("![图 1-1: 查询·含 JOIN·](assets/diagrams/fig-1-1.svg)", text)
        self.assertIn("<!-- ascii-fallback -->", text)

    def test_apply_is_reachable_from_the_command_line(self):
        # the picture line is written by a person running a command, not by a script of
        # their own: an `apply_figure` nobody can reach is how the row was written by hand
        path = self.write("**图 1-1: 查询（含 JOIN）**\n\n```text\n图\n```\n")
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = self.mod.main(["--apply", "--chapter", "ch1-test.md", "--figure", "图 1-1"])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("![图 1-1: 查询·含 JOIN·]", open(path, encoding="utf-8").read())

    def test_apply_without_a_figure_is_a_usage_error(self):
        with mock.patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit) as caught:
                self.mod.main(["--apply", "--chapter", "ch1-test.md"])
        self.assertEqual(caught.exception.code, 2)

    def test_two_action_flags_at_once_are_a_usage_error(self):
        # one run does one thing: --apply with --svg would silently drop one of them
        code = self.mod.main(["--apply", "--chapter", "ch1-test.md", "--figure", "图 1-1", "--svg"])
        self.assertEqual(code, 2)

    def test_a_caption_followed_by_another_caption_is_reported_as_a_pair(self):
        # the shape a shared drawing leaves behind — and the shape a lost drawing leaves
        self.write("**图 1-1: 甲**\n\n**图 1-2: 乙**\n\n```text\n图\n```\n")
        pairs = self.fq.adjacent_pairs()
        self.assertEqual([(p["figure"], p["next_figure"]) for p in pairs], [("1-1", "1-2")])

    def test_a_caption_with_its_own_drawing_is_not_a_pair(self):
        self.write("**图 1-1: 甲**\n\n```text\n图\n```\n\n**图 1-2: 乙**\n\n```text\n图\n```\n")
        self.assertEqual(self.fq.adjacent_pairs(), [])


class RegenerateTest(unittest.TestCase):
    """`--regenerate`: one command per form, and every skip says why."""

    PICTURE = "![图 1-1: 甲](assets/diagrams/fig-1-1.svg)"
    MARKER = "<!-- ascii-fallback -->"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "diagram_assets")
        self.chapter = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        # the second chapter carries no caption, so a count is the first one's figures
        self.at("ch2-test.md", "# 第2章 测试章节\n\n正文一段。\n")

    def at(self, name: str, body: str) -> str:
        path = os.path.join(self.root, "data", "manuscript", name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def write(self, body: str) -> str:
        return self.at("ch1-test.md", body)

    def read(self) -> str:
        with open(self.chapter, encoding="utf-8") as handle:
            return handle.read()

    def run_cli(self, *args: str) -> tuple[int, str]:
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = self.mod.main([*args])
        return code, out.getvalue()

    def asset(self) -> str:
        """The file that holds the SVG asset of 图 1-1 in the fixture book."""
        return os.path.join(self.root, "data", "manuscript", "assets", "diagrams", "fig-1-1.svg")

    def asset_text(self) -> str:
        with open(self.asset(), encoding="utf-8") as handle:
            return handle.read()

    def outline_faces(self) -> bool:
        """Whether the two faces the outline renderer names are files on this machine."""
        svg = self.mod.svgfigures
        return bool(
            svg._first_existing(svg.LATIN_FACE_CANDIDATES)
            and svg._first_existing(svg.CJK_FACE_CANDIDATES)
        )

    def movable_figure(self) -> str:
        """A caption whose drawing sits under its lead-in, picture and marker above it.

        The state machine calls this figure `movable` — the drawing is long enough and
        the lead-in names no structure — so `--form ascii` re-anchors the block. No
        blank line inside it: the machine measures the drawing's height from
        `offset + fence`, so a blank line there reads as a one-row drawing.
        """
        drawing = "".join(f"行{index}\n" for index in range(24))
        return (
            f"**图 1-1: 甲**\n这一段说明读法。\n{self.PICTURE}\n{self.MARKER}\n"
            f"```text\n<!-- 源：pkg/A.java:1-2 -->\n{drawing}```\n"
        )

    def test_the_svg_form_writes_the_asset_of_a_caption_that_has_a_picture(self):
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n┌───┐\n│ A │\n└───┘\n```\n"
        )
        code, out = self.run_cli("--regenerate")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(self.asset()), out)
        self.assertIn("写 1 / 跳过 0", out)

    def test_the_svg_form_reports_the_state_machine_skips_instead_of_failing(self):
        self.write(
            "**图 1-1: 表**\n\n| a | b |\n| --- | --- |\n\n"
            "**图 1-2: 代码**\n\n```java\nint a;\n```\n\n"
            "**图 1-3: 无图**\n\n正文一段。\n\n"
            "**图 1-4: 没图片行**\n\n```text\n图\n```\n"
        )
        code, out = self.run_cli("--regenerate", "--form", "svg")
        self.assertEqual(code, 0, out)
        self.assertIn("写 0", out)
        for reason in ("table-figure", "code-fence", "no-fence", "no-image-line"):
            self.assertIn(reason, out)

    def test_the_svg_form_skips_a_drawing_that_belongs_to_the_next_section(self):
        # the fence under the heading is the next section's drawing: writing it into this
        # figure's asset is the one mistake a re-check cannot catch, because it compares
        # against the same wrong body
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n## 下一节\n\n```text\n┌───┐\n└───┘\n```\n"
        )
        code, out = self.run_cli("--regenerate", "--form", "svg")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.isfile(self.asset()), out)
        self.assertIn("写 0", out)
        self.assertIn("no-fence", out)

    def test_the_ascii_form_leaves_a_table_figure_a_table(self):
        # a converted table figure has no fence to rewrite: --regenerate names the skip
        # and writes nothing, which is what keeps a conversion from being undone
        body = "**图 1-1: 说明**\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n"
        path = self.write(body)
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        self.assertIn("table-figure 1", out)
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), body)

    def test_the_ascii_form_adds_the_provenance_line_and_keeps_the_drawing(self):
        before = (
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n<!-- 围栏 ch1:1-1 -->\n<!-- 源：pkg/A.java:4-9 -->\n┌───┐\n│ A │\n└───┘\n"
            "省略：字段 x\n```\n"
        )
        self.write(before)
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        # already normalised: neither statement is invented and nothing is reordered
        self.assertEqual(self.read(), before)
        self.assertIn("写 0 / 移动 0", out)

    def test_the_ascii_form_writes_the_range_the_lead_in_names(self):
        # a fence that declares nothing takes the one range the paragraph above it names:
        # a figure rewritten by this command must not come back untraced (plan-45)
        self.write("**图 1-1: 说明**\n\n见 `pkg/A.java:4-9` 一段。\n\n```text\n┌───┐\n└───┘\n```\n")
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        self.assertIn("写 1", out)
        self.assertIn("<!-- 源：pkg/A.java:4-9 -->", self.read())

    def test_a_lead_in_that_names_two_ranges_leaves_the_figure_a_sketch(self):
        # two coordinates is a choice nobody made, so no range is written; the figure is
        # still given its statement — the one thing it may not come back without
        self.write(
            "**图 1-1: 说明**\n\n见 `pkg/A.java:4-9` 与 `pkg/B.java:1-2`。\n\n```text\n┌───┐\n└───┘\n```\n"
        )
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        self.assertIn("写 1", out)
        text = self.read()
        self.assertIn("<!-- 示意：说明（示意画法，不渲染单一源码声明） -->", text)
        self.assertNotIn("源：", text)

    def test_the_ascii_form_moves_a_movable_drawing_under_its_caption(self):
        drawing = "".join(f"行{index}\n" for index in range(24))
        neighbour = f"**图 1-2: 乙**\n以下是调用顺序。\n```text\n{drawing}```\n"
        self.write(
            f"**图 1-1: 甲**\n这一段说明读法，见 `pkg/A.java:1-2`。\n```text\n<!-- 源：pkg/A.java:1-2 -->\n{drawing}```\n\n"
            + neighbour
        )
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        self.assertIn("移动 1", out)
        lines = self.read().split("\n")
        first = lines.index("**图 1-1: 甲**")
        self.assertEqual(lines[first + 1], "")
        self.assertEqual(lines[first + 2], "```text")
        # the lead-in is preserved below the drawing, and the neighbour keeps its own
        # rows; it gains the statement every regenerated figure is given
        self.assertIn("这一段说明读法，见 `pkg/A.java:1-2`。", self.read())
        self.assertTrue(
            self.read().endswith(
                neighbour.replace(
                    "```text\n",
                    "```text\n<!-- 围栏 ch1:1-2 -->\n"
                    "<!-- 示意：乙（示意画法，不渲染单一源码声明） -->\n",
                )
            ),
            self.read(),
        )
        # a forward-looking sentence keeps the drawing below it: moving it would invert
        # the reference the prose makes
        self.assertIn("anchored", out)

    def test_the_ascii_form_reanchor_keeps_the_picture_line_and_its_marker(self):
        # the two rows are what `diagram_form = "image"` renders: a re-anchor that drops
        # them leaves the picture unreachable from the manuscript
        self.write(self.movable_figure())
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        self.assertIn("移动 1", out)
        text = self.read()
        self.assertEqual(text.count(self.PICTURE), 1, text)
        self.assertEqual(text.count(self.MARKER), 1, text)
        lines = text.split("\n")
        first = lines.index("**图 1-1: 甲**")
        self.assertEqual(
            lines[first + 1 : first + 6],
            ["", self.PICTURE, self.MARKER, "", "```text"],
            text,
        )
        # the lead-in is still the sentence that introduces the drawing, now below it
        self.assertGreater(text.index("这一段说明读法。"), text.index("```text"))

    def test_a_check_after_the_ascii_reanchor_is_still_in_step(self):
        self.write(self.movable_figure())
        code, out = self.run_cli("--regenerate")
        self.assertEqual(code, 0, out)
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        self.assertIn("移动 1", out)
        # caption, picture, marker and fence read as one block again, so the asset is
        # still found from the caption: without the pair the check has nothing to compare
        # and is green for the wrong reason
        code, out = self.run_cli("--check")
        self.assertEqual(code, 0, out)
        self.assertIn("1 个带资产", out)

    def test_a_check_after_an_ascii_rewrite_of_a_tagged_fence_is_still_in_step(self):
        # the asset is written first, from the drawing alone, the way the book has them;
        # then the fence is tagged and one omission row is written into the middle of the
        # drawing, so the rewrite actually moves the statement rows. The statement rows
        # are not drawing: the asset keeps matching, and no `源：`/`省略：` text is drawn
        # into the picture as a label.
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n┌───┐\n│ A │\n└───┘\n```\n"
        )
        code, out = self.run_cli("--regenerate")
        self.assertEqual(code, 0, out)
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n<!-- 源：pkg/A.java:4-9 -->\n┌───┐\n│ A │\n"
            "省略：字段 x\n└───┘\n```\n"
        )
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        self.assertIn("写 1", out)
        self.assertIn("省略：字段 x\n```", self.read())
        code, out = self.run_cli("--check")
        self.assertEqual(code, 0, out)
        with open(self.asset(), encoding="utf-8") as handle:
            payload = handle.read()
        self.assertNotIn("源：", payload)
        self.assertNotIn("省略：", payload)

    def test_a_second_ascii_run_after_a_move_changes_nothing(self):
        self.write(self.movable_figure())
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        self.assertIn("移动 1", out)
        moved = self.read()
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        self.assertIn("写 0 / 移动 0", out)
        self.assertEqual(self.read(), moved)

    def test_a_figure_whose_text_names_no_range_is_written_as_a_sketch(self):
        # no range anywhere around it: the figure still says what it is, because a
        # regenerated figure must never come back without a statement row (plan-53)
        self.write("**图 1-1: 说明**\n\n```text\n┌───┐\n└───┘\n```\n")
        code, out = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out)
        self.assertIn("写 1", out)
        self.assertIn("<!-- 示意：说明（示意画法，不渲染单一源码声明） -->", self.read())

    def test_a_target_pattern_writes_only_the_files_it_selects(self):
        picture = (
            "**图 {n}: 说明**\n\n![图 {n}: 说明](assets/diagrams/fig-{slug}.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n┌───┐\n│ A │\n└───┘\n```\n"
        )
        self.write(picture.format(n="1-1", slug="1-1"))
        self.at("ch2-test.md", picture.format(n="2-1", slug="2-1"))
        code, out = self.run_cli("--regenerate", "--target", "ch2-test.md")
        self.assertEqual(code, 0, out)
        self.assertIn("写 1", out)
        second = self.asset().replace("fig-1-1.svg", "fig-2-1.svg")
        self.assertTrue(os.path.isfile(second), out)
        self.assertFalse(os.path.isfile(self.asset()), out)

    def test_a_target_that_selects_no_manuscript_names_the_pattern_and_fails(self):
        # a mistyped pattern used to report "写 0 / 跳过 0": a clean-looking batch over a
        # target that does not exist, which is the one answer a reader cannot question
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n┌───┐\n└───┘\n```\n"
        )
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            code, out = self.run_cli("--regenerate", "--target", "ch9-*.md")
        self.assertEqual(code, 2, out)
        self.assertIn("ch9-*.md", err.getvalue())
        self.assertNotIn("写 0", out)
        self.assertFalse(os.path.isfile(self.asset()), out)

    def test_paths_is_an_option_of_the_writer_it_changes_the_asset_of(self):
        # `--paths` used to be an action, so `--svg --paths` was rejected as two actions
        # and the `paths=` it threads into the writer could never be true
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n┌───┐\n│ A │\n└───┘\n```\n"
        )
        # without the flag the asset is the text rendering, whatever the machine has
        code, out = self.run_cli("--regenerate")
        self.assertEqual(code, 0, out)
        self.assertIn("<text", self.asset_text())
        if not self.outline_faces():
            # the outlines read two faces off the machine; without them the writer refuses
            # the empty asset (`test_the_writer_refuses_an_asset_nothing_was_drawn_into`)
            self.skipTest("描边渲染要读本机的两个字体文件")
        code, out = self.run_cli(
            "--svg", "--chapter", "ch1-test.md", "--figure", "图 1-1", "--paths"
        )
        self.assertEqual(code, 0, out)
        self.assertNotIn("<text", self.asset_text())
        # `<path` is the drawn case: the absence of `<text` alone is also true of an asset
        # with nothing in it at all
        self.assertIn("<path", self.asset_text())
        # the batch writer takes the same flag
        os.remove(self.asset())
        code, out = self.run_cli("--regenerate", "--paths")
        self.assertEqual(code, 0, out)
        self.assertIn("写 1", out)
        self.assertNotIn("<text", self.asset_text())
        self.assertIn("<path", self.asset_text())

    def test_the_writer_refuses_an_asset_nothing_was_drawn_into(self):
        # `from_text_with_paths` drops a run whose face it cannot read and fontTools is
        # optional, so without a face every label goes and the asset is an empty `<g>`:
        # `--check` agrees with it (it is what the renderer produces) and the contrast gate
        # finds no `font-size` to judge, so neither can refuse it. The writer does.
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n┌───┐\n│ A │\n└───┘\n```\n"
        )
        code, out = self.run_cli("--regenerate")
        self.assertEqual(code, 0, out)
        good = self.asset_text()
        with mock.patch.object(self.mod.svgfigures, "_face", return_value=None):
            # the premise: without a face the renderer emits nothing it drew
            empty = self.mod.expected_body(self.mod.pairs("ch1-test.md")[0], paths=True)
            self.assertNotIn("<path", empty)
            self.assertNotIn("<text", empty)
            with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                code, out = self.run_cli("--regenerate", "--paths")
        self.assertEqual(code, 1, out)
        self.assertNotIn("写 1", out)
        self.assertIn("图 1-1", err.getvalue())
        self.assertIn("没有画出任何内容", err.getvalue())
        # refused, not overwritten: the good asset is still the text rendering it was
        self.assertEqual(self.asset_text(), good)

    def test_paths_beside_a_run_that_writes_no_svg_asset_is_a_usage_error(self):
        with mock.patch("sys.stderr", new_callable=io.StringIO):
            code, _out = self.run_cli("--paths")
        self.assertEqual(code, 2)
        with mock.patch("sys.stderr", new_callable=io.StringIO):
            code, _out = self.run_cli("--regenerate", "--form", "ascii", "--paths")
        self.assertEqual(code, 2)

    def test_form_without_regenerate_is_a_usage_error(self):
        with mock.patch("sys.stderr", new_callable=io.StringIO):
            code, _out = self.run_cli("--form", "ascii")
        self.assertEqual(code, 2)


class AssetDriftRatchetTest(unittest.TestCase):
    """The gate fails on a stale asset the baseline never accepted, and only on that.

    The stale assets are a backlog one pass cannot clear (110 of them when the ratchet was
    recorded), so the count is kept per file and may fall; a drawing that goes out of step
    with its fence from now on is new and fails here.
    """

    STALE = "<svg><desc>Generated from the manuscript figure</desc><text>旧</text></svg>"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "diagram_assets")
        self.at("ch2-test.md", "# 第2章 测试章节\n\n正文一段。\n")
        # the fixture book ships a chapter of its own under this name: this class writes
        # the file it judges instead of adding figures to it
        self.body = ""

    def at(self, name: str, body: str) -> str:
        path = os.path.join(self.root, "data", "manuscript", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def figure(self, number: int, stale: bool = False) -> None:
        """One captioned picture and its asset, in step unless `stale`."""
        body = f"第{number}图"
        self.body += (
            f"**图 1-{number}: 说明**\n\n"
            f"![图 1-{number}: 说明](assets/diagrams/fig-1-{number}.svg)\n"
            "<!-- ascii-fallback -->\n\n"
            f"```text\n{body}\n```\n\n"
        )
        self.at("ch1-test.md", self.body)
        item = [row for row in self.mod.pairs("ch1-test.md") if row["figure"] == f"图 1-{number}"][
            0
        ]
        payload = self.STALE if stale else self.mod.expected_body(item)
        asset = os.path.join(self.root, "data", "manuscript", item["asset"])
        os.makedirs(os.path.dirname(asset), exist_ok=True)
        with open(asset, "w", encoding="utf-8") as handle:
            handle.write(payload)

    def path(self) -> str:
        return os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def read(self) -> str:
        with open(self.path(), encoding="utf-8") as handle:
            return handle.read()

    def record(self) -> dict[str, int]:
        """Take the stale count as measured, and write it where the gate reads it."""
        counts = self.mod.stale_counts(self.mod.drift())
        baseline = os.path.join(self.root, "data", "baselines", "figure-assets.json")
        os.makedirs(os.path.dirname(baseline), exist_ok=True)
        with open(baseline, "w", encoding="utf-8") as handle:
            json.dump(
                {"schema": 1, "gate": "figure_assets", "kind": "counts", "files": counts},
                handle,
                ensure_ascii=False,
            )
        return counts

    def run_gate(self) -> tuple[int, str]:
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = self.mod.gate()
        return code, out.getvalue()

    def test_a_count_equal_to_the_recorded_one_passes(self):
        self.figure(1, stale=True)
        self.assertEqual(self.record(), {"ch1-test.md": 1})
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)
        self.assertIn("资产与围栏不一致 1 张", out)

    def test_one_more_stale_asset_fails_the_gate(self):
        self.figure(1, stale=True)
        self.record()
        self.figure(2, stale=True)
        code, out = self.run_gate()
        self.assertEqual(code, 1, out)
        self.assertIn("ch1-test.md 2 张资产与围栏不一致 > 已接受 1 张", out)

    def test_a_count_below_the_recorded_one_passes(self):
        # the ratchet holds a backlog, not a floor: re-rendering a figure lowers the count
        self.figure(1, stale=True)
        self.figure(2, stale=True)
        counts = self.record()
        self.assertEqual(counts, {"ch1-test.md": 2})
        self.figure(1)
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)


class AssetElsewhereTest(unittest.TestCase):
    """The caption whose asset draws another fence is named, and counted apart.

    `drift()` compares an asset with the fence its caption owns, so a caption that owns
    none — because its own picture line renders a different drawing — was invisible to the
    gate: the one pair that provably disagrees was the one nothing read.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "diagram_assets")
        self.write("ch2-test.md", "# 第2章 测试章节\n\n正文一段。\n")

    def write(self, name: str, body: str) -> str:
        path = os.path.join(self.root, "data", "manuscript", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def caption_under_a_drawing(self) -> None:
        """A drawing, then a caption below it carrying a picture of another figure."""
        self.write(
            "ch1-test.md",
            "```text\n┌──┐\n└──┘\n```\n\n**图 1-1: 说明**\n\n"
            "![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n",
        )
        asset = os.path.join(self.root, "data", "manuscript", "assets", "diagrams", "fig-1-1.svg")
        os.makedirs(os.path.dirname(asset), exist_ok=True)
        with open(asset, "w", encoding="utf-8") as handle:
            handle.write(self.mod.expected_body({"body": "另一张图\n"}))

    def run_gate(self) -> tuple[int, str]:
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = self.mod.gate()
        return code, out.getvalue()

    def test_the_figure_is_reported_by_name(self):
        self.caption_under_a_drawing()
        rows = self.mod.elsewhere()
        self.assertEqual(
            [(row["file"], row["figure"]) for row in rows], [("ch1-test.md", "图 1-1")]
        )
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)
        self.assertIn("图注与资产不符 图 1-1 ch1-test.md", out)

    def test_the_reading_keeps_it_out_of_the_drift_count(self):
        # one number over both reasons would let a fall among the stale assets hide these
        self.caption_under_a_drawing()
        _code, out = self.run_gate()
        self.assertIn("资产与围栏不一致 0 张", out)
        self.assertIn("图注与其资产不符 1 张", out)


class _TreeBook(unittest.TestCase):
    """A fixture book with a source tree beside it, as a real book has.

    A mixin: its cases put `unittest.TestCase` last in their bases as well, and saying it
    here is what makes the cleanup this `setUp` registers visible — to a reader and to a
    checker — instead of relying on the class it is mixed into.

    `[sources].src_main` is `../h2/src/main`, resolved against the book root, so a book
    built in a subdirectory of the temp dir has its tree in the temp dir too. Nothing is
    mocked: the writer's own walk of that tree is what the cases judge.
    """

    TREE = ("class Widget {\n  private int count;\n  void run() {}\n}\n",)
    PICTURE = "![图 1-1: 甲](assets/diagrams/fig-1-1.svg)"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(os.path.join(self.tmp.name, "book"))
        self.mod = _fixture.load_module(self.root, "diagram_assets")
        self.tree = os.path.join(self.tmp.name, "h2", "src", "main", "org", "example")
        self.java("Widget.java", self.TREE[0])
        self.chapter = self.at("data/manuscript/ch1-test.md", "# 第1章 测试章节\n")
        # a second chapter without captions, so a renumbering count is the first one's
        self.at("data/manuscript/ch2-test.md", "# 第2章 测试章节\n\n正文一段。\n")

    def at(self, rel: str, body: str) -> str:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def java(self, name: str, body: str) -> str:
        """One source file of the analysed tree: a class the writer may find or fail to."""
        path = os.path.join(self.tree, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def figure(self, title: str, drawing: str, lead_in: str = "") -> str:
        """One captioned fence, with the sentence a writer puts above it when they cite one."""
        prose = f"{lead_in}\n\n" if lead_in else "\n"
        return f"**图 1-1: {title}**\n{prose}```text\n{drawing}\n```\n"

    def write(self, body: str) -> None:
        with open(self.chapter, "w", encoding="utf-8") as handle:
            handle.write(body)

    def read(self) -> str:
        with open(self.chapter, encoding="utf-8") as handle:
            return handle.read()

    def run_cli(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            code = self.mod.main([*args])
        return code, out.getvalue(), err.getvalue()

    def asset(self) -> str:
        return os.path.join(self.root, "data", "manuscript", "assets", "diagrams", "fig-1-1.svg")


class SourceCheckedWriteTest(_TreeBook, unittest.TestCase):
    """What `--regenerate` asks the source tree before it writes (`plan-53`①②③)."""

    # ── ① 分不清的名字，先问源码 ─────────────────────────────────────────────
    def test_a_body_naming_a_member_the_tree_lacks_is_refused(self):
        # the defect of the 13 `figures:` commits: a name nobody could have read here
        before = self.figure(
            "职责", "┌─────────────────────┐\n│ collectDirtyPages() │\n└─────────────────────┘"
        )
        self.write(before)
        code, out, err = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 1, out + err)
        self.assertIn("collectDirtyPages", err)
        self.assertIn("图 1-1", err)
        self.assertEqual(self.read(), before)

    def test_the_svg_form_refuses_the_same_body_instead_of_drawing_it(self):
        self.write(
            f"**图 1-1: 职责**\n\n{self.PICTURE}\n<!-- ascii-fallback -->\n\n"
            "```text\n┌─────────────────────┐\n│ collectDirtyPages() │\n└─────────────────────┘\n```\n"
        )
        code, out, err = self.run_cli("--regenerate")
        self.assertEqual(code, 1, out + err)
        self.assertIn("collectDirtyPages", err)
        self.assertFalse(os.path.isfile(self.asset()), out)

    def test_a_name_the_tree_spells_is_written(self):
        self.write(
            self.figure(
                "职责",
                "┌──────────────┐\n│ Widget.run() │\n└──────────────┘",
                "见 `Widget.java:1-3` 一段。",
            )
        )
        code, out, err = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("点名了树里没有的成员", err)

    # ── ② 出处由生成器给出 ──────────────────────────────────────────────────
    def test_a_traced_drawing_states_its_range_and_nothing_else(self):
        self.write(
            self.figure(
                "职责",
                "┌──────────────┐\n│ Widget.run() │\n└──────────────┘",
                "见 `Widget.java:1-3` 一段。",
            )
        )
        code, out, err = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out + err)
        text = self.read()
        self.assertIn("<!-- 源：Widget.java:1-3 -->", text)
        self.assertEqual(text.count("源：") + text.count("示意："), 1, text)

    def test_a_drawing_that_spans_classes_is_written_as_a_sketch(self):
        # one file's range cannot speak for a map across classes: the caption's lead-in
        # names Widget.java, but the drawing is about two files
        self.java("Gadget.java", "class Gadget {\n  void open() {}\n}\n")
        self.write(
            self.figure(
                "两个组件的协作",
                "┌────────────────┐\n│ Widget.run()   │\n│ Gadget.open()  │\n└────────────────┘",
                "见 `Widget.java:1-3` 一段。",
            )
        )
        code, out, err = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out + err)
        text = self.read()
        self.assertEqual(text.count("源：") + text.count("示意："), 1, text)
        self.assertIn("示意：两个组件的协作", text)
        self.assertNotIn("源：", text)

    def test_a_statement_row_a_person_wrote_is_replaced(self):
        # 7-2 carried a `源：` row rendering no part of it; the writer states the source
        # from what it knows, so the row a person guessed does not survive a regeneration
        self.java("Gadget.java", "class Gadget {\n  void open() {}\n}\n")
        self.write(
            self.figure(
                "两个组件的协作",
                "┌────────────────┐\n│ Widget.run()   │\n│ Gadget.open()  │\n└────────────────┘",
                "见 `Widget.java:1-3` 一段。",
            ).replace(
                "```text\n",
                "```text\n<!-- 源：Gadget.java:82-82 -->\n",
            )
        )
        code, out, err = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("Gadget.java:82-82", self.read())

    # ── ③ 声明行也受列宽预算约束 ──────────────────────────────────────────
    def test_a_statement_row_is_shortened_to_the_column_budget(self):
        mdutil = importlib.import_module("lib._mdutil")
        # the gate's own number, read the way the gate reads it
        budget = int(importlib.import_module("lib._config").THRESHOLDS["ascii_max_cols"])
        title = "很长的图题" * 12  # 120 columns as a title: the row would be twice the budget
        self.write(self.figure(title, "┌───┐\n└───┘"))
        code, out, err = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out + err)
        text = self.read()
        self.assertIn("示意：", text)
        rows = text.split("```text\n", 1)[1].split("\n```", 1)[0].split("\n")
        over = [row for row in rows if mdutil.display_width(row) > budget]
        self.assertEqual(over, [], text)


class GeneratedNumberingTest(_TreeBook, unittest.TestCase):
    """④ 插删一张图之后，编号与引用由工具接手，不靠人手改."""

    def test_deleting_a_figure_renumbers_the_rest_and_its_references(self):
        three = (
            "**图 1-1: 甲**\n\n```text\n┌──┐\n└──┘\n```\n\n"
            "**图 1-2: 乙**\n\n```text\n┌──┐\n└──┘\n```\n\n"
            "**图 1-3: 丙**\n\n```text\n┌──┐\n└──┘\n```\n\n如图 1-3 所示，丙。\n"
        )
        self.write(three)
        # the author deletes the middle figure and its drawing; every number after it
        # shifts, and the prose that pointed at 1-3 now points at 1-2
        self.write(three.replace("**图 1-2: 乙**\n\n```text\n┌──┐\n└──┘\n```\n\n", ""))
        code, out, err = self.run_cli("--regenerate", "--form", "ascii")
        self.assertEqual(code, 0, out + err)
        text = self.read()
        self.assertIn("**图 1-2: 丙**", text)
        self.assertIn("如图 1-2 所示，丙。", text)
        self.assertNotIn("图 1-3", text)
        # nothing is left pointing at a figure the chapter no longer has
        self.assertEqual(sorted(_captions(text)), ["1-1", "1-2"], text)


def _captions(text: str) -> set[str]:
    """The figure numbers a chapter's captions carry: the reading the numbering is about."""
    util = importlib.import_module("lib._mdutil")
    found = set()
    for line in text.split("\n"):
        match = util.FIGURE_CAPTION_RE.match(line.strip())
        if match:
            found.add(match.group(1))
    return found


if __name__ == "__main__":
    unittest.main()
