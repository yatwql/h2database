#!/usr/bin/env python3
"""diagram_assets: the commands that read, and the runs that refuse to write."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()


class ReadingCommandTest(unittest.TestCase):
    """The commands that report: `--gaps`, `--decide`, `--plan`, `--audit` and `normalise`."""

    PICTURE = "![图 1-1: 甲](assets/diagrams/fig-1-1.svg)"
    MARKER = "<!-- ascii-fallback -->"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "diagram_assets")
        # a caption in one chapter is one row in every count below
        self.write(["# 第2章 测试章节", "", "正文一段。", ""], "ch2-test.md")

    def write(self, rows: list[str], name: str = "ch1-test.md") -> str:
        path = os.path.join(self.root, "data", "manuscript", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(rows))
        return path

    def read(self, name: str = "ch1-test.md") -> list[str]:
        with open(os.path.join(self.root, "data", "manuscript", name), encoding="utf-8") as handle:
            return handle.read().split("\n")

    def printed(self, call) -> str:
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            call()
        return out.getvalue()

    def caption_and_drawing(self, lead_in: str = "") -> list[str]:
        rows = ["**图 1-1: 说明**", ""]
        if lead_in:
            rows += [lead_in, ""]
        return rows + ["```text", "┌──┐", "└──┘", "```", ""]

    # ── normalise：导语搬到它指向的那一侧 ──────────────────────────────
    def test_prose_that_points_forward_stays_above_its_drawing(self):
        self.write(self.caption_and_drawing("以下按调用顺序列出。"))
        moved, message = self.mod.normalise("ch1-test.md")
        self.assertEqual(moved, 1)
        self.assertIn("向前 1、向后 0", message)
        lines = self.read()
        # above the drawing is still forward: the words point at the picture below them
        self.assertEqual(lines[:3], ["以下按调用顺序列出。", "", "**图 1-1: 说明**"])
        self.assertLess(lines.index("以下按调用顺序列出。"), lines.index("```"))

    def test_prose_that_points_back_moves_below_its_drawing(self):
        self.write(self.caption_and_drawing("上图展示了三层结构。"))
        moved, message = self.mod.normalise("ch1-test.md")
        self.assertEqual(moved, 1)
        self.assertIn("向前 0、向后 1", message)
        lines = self.read()
        self.assertGreater(lines.index("上图展示了三层结构。"), lines.index("```"))

    def test_a_caption_whose_prose_is_already_in_place_is_not_touched(self):
        self.write(self.caption_and_drawing())
        before = self.read()
        moved, message = self.mod.normalise("ch1-test.md")
        self.assertEqual(moved, 0)
        self.assertIn("搬走 0 段", message)
        self.assertEqual(self.read(), before)

    def test_a_block_longer_than_the_limit_is_left_where_it_is(self):
        # one run moves a paragraph, not a page: past `limit` the block stays put and the
        # pair is reported as a lead-in by `--gaps` instead
        prose = [f"第{step}句导语。" for step in range(30)]
        self.write(["**图 1-1: 说明**", ""] + prose + ["", "```text", "┌──┐", "└──┘", "```", ""])
        before = self.read()
        moved, _message = self.mod.normalise("ch1-test.md")
        self.assertEqual(moved, 0)
        self.assertEqual(self.read(), before)

    # ── gaps：四种原因各算一行 ────────────────────────────────────────
    def test_a_caption_a_picture_that_already_follows_it_is_not_a_gap(self):
        self.write(["**图 1-1: 说明**", "", self.PICTURE, ""])
        out = self.printed(self.mod.gaps)
        self.assertIn("ready 0", out)
        self.assertIn("no-fence 0", out)

    def test_a_caption_its_drawing_follows_directly_is_ready(self):
        self.write(self.caption_and_drawing())
        self.assertIn("ready 1", self.printed(self.mod.gaps))

    # ── decide：只有无图的图注才进这两类 ───────────────────────────
    def test_a_caption_that_has_its_drawing_is_neither_a_table_nor_prose(self):
        self.write(self.caption_and_drawing())
        out = self.printed(self.mod.decide)
        self.assertIn("table figure 0 · prose figure 0", out)

    # ── audit：能否只读不写 ────────────────────────────────────────
    def test_the_audit_can_report_the_states_without_recording_them(self):
        self.write(self.caption_and_drawing())
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            code = self.mod.audit(write_manifest=False)
        self.assertEqual(code, 0)
        manifest = os.path.join(self.root, "data", "book", "figure-manifest.json")
        self.assertFalse(os.path.exists(manifest))

    # ── plan：按能省下的字节排 ────────────────────────────────────
    def test_a_picture_a_structural_redraw_would_shrink_is_ranked_by_its_saving(self):
        tree = "".join(f"  ├── n{index}\n" for index in range(6))
        self.write(
            [
                "**图 1-1: 层次**",
                "",
                "![图 1-1: 层次](assets/diagrams/fig-1-1.svg)",
                "",
                self.MARKER,
                "",
                "```text",
                tree.rstrip("\n"),
                "```",
                "",
            ]
        )
        asset = os.path.join(self.root, "data", "manuscript", "assets", "diagrams", "fig-1-1.svg")
        os.makedirs(os.path.dirname(asset), exist_ok=True)
        with open(asset, "w", encoding="utf-8") as handle:
            handle.write("<svg>" + " " * 2000 + "</svg>")
        out = self.printed(self.mod.plan)
        self.assertIn("1-1", out)
        self.assertIn("tree", out)
        self.assertIn("共 1 张可重画", out)

    def test_a_book_whose_pictures_cannot_be_redrawn_says_so(self):
        free = os.path.join(self.root, "data", "manuscript", "assets", "diagrams", "fig-1-2.svg")
        os.makedirs(os.path.dirname(free), exist_ok=True)
        with open(free, "w", encoding="utf-8") as handle:
            handle.write("<svg>" + " " * 2000 + "</svg>")
        self.write(
            [
                # an asset the manuscript names and the tree does not have
                "**图 1-1: 缺资产**",
                "",
                "![图 1-1: 缺资产](assets/diagrams/fig-1-1.svg)",
                "",
                self.MARKER,
                "",
                "```text",
                "  ├── a",
                "```",
                "",
                # free art: a shape the generator does not pretend to draw
                "**图 1-2: 自由坐标**",
                "",
                "![图 1-2: 自由坐标](assets/diagrams/fig-1-2.svg)",
                "",
                self.MARKER,
                "",
                "```text",
                "  ~~~ 自由坐标图 ~~~",
                "```",
                "",
                # a drawing with no picture line has no asset to measure
                "**图 1-3: 只有 ASCII**",
                "",
                "```text",
                "  ├── a",
                "```",
                "",
                # an asset already smaller than the redraw would be saves nothing
                "**图 1-4: 已经够小**",
                "",
                "![图 1-4: 已经够小](assets/diagrams/fig-1-4.svg)",
                "",
                self.MARKER,
                "",
                "```text",
                "  ├── a",
                "  ├── b",
                "  └── c",
                "```",
                "",
            ]
        )
        small = os.path.join(self.root, "data", "manuscript", "assets", "diagrams", "fig-1-4.svg")
        with open(small, "w", encoding="utf-8") as handle:
            handle.write("<svg/>")
        out = self.printed(self.mod.plan)
        self.assertIn("没有可脚本化重画的图", out)

    # ── apply_figure：找不到就是用法错，已经写过就不重写 ─────────────
    def test_a_figure_the_chapter_does_not_have_is_a_usage_error(self):
        self.write(self.caption_and_drawing())
        code, message = self.mod.apply_figure("ch1-test.md", "图 9-9")
        self.assertEqual(code, 2)
        self.assertIn("图 9-9 not found in ch1-test.md", message)

    def test_a_figure_that_already_carries_an_image_line_is_left_alone(self):
        self.write(
            ["**图 1-1: 说明**", "", self.PICTURE, "", self.MARKER, "", "```text", "图", "```", ""]
        )
        before = self.read()
        code, message = self.mod.apply_figure("ch1-test.md", "图 1-1")
        self.assertEqual(code, 0)
        self.assertIn("already carries an image line", message)
        self.assertEqual(self.read(), before)

    # ── write_asset / _report：两个小接口各自的可读失败 ──────────────
    def test_an_asset_path_that_climbs_out_of_the_manuscript_is_refused(self):
        with self.assertRaises(self.mod._errors.ToolError) as caught:
            self.mod.write_asset({"figure": "1-1", "asset": "../outside.svg", "body": "图"})
        self.assertIn("资产路径不可用", str(caught.exception))

    def test_a_skip_list_longer_than_the_cap_is_counted_not_listed(self):
        skips = [("no-fence", str(index), "ch1-test.md") for index in range(21)]
        out = self.printed(lambda: self.mod._report(0, 0, skips))
        self.assertIn("跳过 21", out)
        self.assertIn("另有 1 条", out)

    # ── gate：紧邻的图注照样印出来，让读者自己看 ──────────────────
    def test_the_gate_names_the_captions_that_share_a_drawing(self):
        # not a verdict — this book's own shape — but a reader has to check it, so the
        # gate prints each pair instead of counting it silently
        self.write(["**图 1-1: 甲**", "", "**图 1-2: 乙**", "", "```text", "图", "```", ""])
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = self.mod.gate()
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("处图注紧邻", out.getvalue())
        self.assertIn("图 1-2「乙」", out.getvalue())


class BatchRefusalTest(unittest.TestCase):
    """A run that cannot save a chapter, and an asset a person drew instead."""

    PICTURE = "![图 1-1: 甲](assets/diagrams/fig-1-1.svg)"
    MARKER = "<!-- ascii-fallback -->"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "diagram_assets")
        self.write("# 第2章 测试章节\n\n正文一段。\n", "ch2-test.md")

    def write(self, body: str, name: str = "ch1-test.md") -> str:
        path = os.path.join(self.root, "data", "manuscript", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def asset(self) -> str:
        """The file that holds the SVG asset of 图 1-1 in the fixture book."""
        return os.path.join(self.root, "data", "manuscript", "assets", "diagrams", "fig-1-1.svg")

    def movable_figure(self) -> str:
        """A caption whose long, structureless drawing the state machine calls `movable`."""
        drawing = "".join(f"行{index}\n" for index in range(24))
        return (
            f"**图 1-1: 甲**\n这一段说明读法。\n{self.PICTURE}\n{self.MARKER}\n"
            f"```text\n<!-- 源：pkg/A.java:1-2 -->\n{drawing}```\n"
        )

    def test_a_chapter_that_cannot_be_written_back_fails_the_batch(self):
        # the move happened in memory and the write refused: the batch reports the file
        # and exits non-zero rather than counting a chapter it did not save
        self.write(self.movable_figure())
        failure = self.mod._errors.ToolError("磁盘满")
        with mock.patch.object(self.mod._fsutil, "write_text", side_effect=failure):
            with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                with mock.patch("sys.stdout", new_callable=io.StringIO):
                    code = self.mod.regenerate_ascii("ch1-test.md")
        self.assertEqual(code, 1)
        self.assertIn("磁盘满", err.getvalue())

    def test_a_hand_drawn_asset_is_not_drift(self):
        # an asset without the generator's mark was drawn by a person: it is reviewed as
        # prose, not compared byte for byte with the fence below it
        self.write(
            "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            "<!-- ascii-fallback -->\n\n```text\n┌───┐\n│ A │\n└───┘\n```\n"
        )
        os.makedirs(os.path.dirname(self.asset()), exist_ok=True)
        with open(self.asset(), "w", encoding="utf-8") as handle:
            handle.write('<svg><text fill="#1f2328">手画</text></svg>')
        self.assertEqual(self.mod.drift("ch1-test.md"), [])


if __name__ == "__main__":
    unittest.main()
