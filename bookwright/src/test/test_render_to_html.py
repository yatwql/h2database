#!/usr/bin/env python3
"""Branch coverage for the audit/report paths.

These exercise the error and edge branches (missing files, empty inputs,
threshold violations, alternate CLI modes) that the happy-path tests skip.
"""

import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

import _fixture
from _cases import Base, FixtureCase

TAGS = ("layer:render", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
    for _sub in ("lib", "audit", "manuscript", "render", "ingest"):
        _path = os.path.join(TOOLS_DIR, _sub)
        if _path not in sys.path:
            sys.path.insert(0, _path)


class DirectRenderHelperTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        config = _fixture.load_module(self.root, "_config")
        merged = config.merged_md()
        os.makedirs(os.path.dirname(merged), exist_ok=True)
        with open(merged, "w", encoding="utf-8") as handle:
            handle.write("# 试书\n\n正文。\n")
        self.mod = _fixture.load_module(self.root, "to_html")

    def test_wide_char_and_wrapped_join(self):
        self.assertFalse(self.mod._wide(""))
        self.assertFalse(self.mod._wide("a"))
        self.assertTrue(self.mod._wide("中"))
        self.assertEqual(self.mod.join_wrapped(["", "a", "b"]), "a b")

    def test_inline_html_renders_a_paragraph(self):
        self.assertEqual(self.mod._inline_html("正文"), "<p>正文</p>\n")

    def test_note_fit_at_floor_records_the_block(self):
        before = list(self.mod.FIT_AT_FLOOR)
        try:
            self.mod._note_fit_at_floor("块")
            self.assertIn("块", self.mod.FIT_AT_FLOOR)
        finally:
            self.mod.FIT_AT_FLOOR[:] = before

    def test_fit_open_tag_keeps_the_tag_when_the_fit_is_none(self):
        with (
            mock.patch.object(self.mod, "FIT_BLOCKS", True),
            mock.patch.object(self.mod, "_print_fit_text", return_value=None),
        ):
            parts = ["old"]
            self.mod._fit_open_tag(parts, 0, "text")
        self.assertEqual(parts, ["old"])

    def test_fit_open_tag_notes_a_clamped_listing(self):
        before = list(self.mod.FIT_AT_FLOOR)
        try:
            layout = mock.MagicMock(print_text_fit_overflows=mock.MagicMock(return_value=True))
            with (
                mock.patch.object(self.mod, "FIT_BLOCKS", True),
                mock.patch.object(self.mod, "_print_fit_text", return_value=9.0),
                mock.patch.object(self.mod, "LAYOUT", layout),
            ):
                parts = ["old"]
                self.mod._fit_open_tag(parts, 0, "text")
            self.assertIn("data-print-fit", parts[0])
            self.assertTrue(any("清单" in entry for entry in self.mod.FIT_AT_FLOOR))
        finally:
            self.mod.FIT_AT_FLOOR[:] = before

    def test_list_and_quote_helpers_keep_their_boundaries(self):
        html, used = self.mod._list_html(["- 一", "| x |"], 0)
        self.assertIn("<li>一</li>", html)
        self.assertEqual(used, 1)
        quoted = self.mod._quote_paragraphs(["- 一", "正文"])
        self.assertIn("<ul><li>一</li></ul>", quoted)
        self.assertIn("<p>正文</p>", quoted)


class TestStyleAndHtmlBranches(FixtureCase):
    def test_style_on_broken_tables(self):
        self.write(
            "data/manuscript/ch1-test.md", "# 第1章 测试章节\n\n| a | b |\n|---|---|\n| 1 |\n"
        )
        code, out = self.run_script("style.py")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("No WARN-level issues", out)

    def test_html_handles_unclosed_fence(self):
        self.write("data/manuscript/ch2-test.md", "# 第2章 测试章节\n\n```text\n未闭合\n")
        self.run_script("merge.py")
        code, out = self.run_script("to_html.py")
        self.assertEqual(code, 0, out[-300:])


class TestHtmlCoverBranches(Base):
    RICH_COVER = (
        "# 测试之书\n\n"
        "> 版本 v0.1 · 2026-01-01 · 1,000 行\n\n"
        "## 图书信息\n\n"
        "| 项目 | 内容 |\n|------|------|\n| 作者 | 某人 |\n| 页数 | 100 |\n\n"
        "## 阅读指引\n\n正文。\n"
    )

    def test_cover_info_table_rendered(self):
        self.write("data/manuscript/cover.md", self.RICH_COVER)
        self.run_script("merge.py")
        code, out = self.run_script("to_html.py")
        self.assertEqual(code, 0, out[-300:])
        html_path = os.path.join(self.root, "dist", "test-book.html")
        with open(html_path, encoding="utf-8") as fh:
            html = fh.read()
        self.assertIn("cover-info", html)

    def test_the_chapter_nav_follows_the_manuscript_not_a_hardcoded_list(self):
        # the renderer serves any book: its prev/next list has to come from this book's
        # own H1 headings, and every id must match the heading anchor
        self.write("data/manuscript/ch1-test.md", "# 第1章 测试章节\n\n正文。\n")
        self.write("data/manuscript/cover.md", self.RICH_COVER)
        self.run_script("merge.py")
        code, out = self.run_script("to_html.py")
        self.assertEqual(code, 0, out[-300:])
        with open(os.path.join(self.root, "dist", "test-book.html"), encoding="utf-8") as fh:
            html = fh.read()
        nav = re.search(r"const chapters = (\[.*?\]);", html, re.S)
        if nav is None:
            self.fail("chapter nav missing")
        entries = json.loads(nav.group(1))
        self.assertTrue(entries)
        self.assertIn("第1章 测试章节", [entry["title"] for entry in entries])
        ids = set(re.findall(r'id="([^"]+)"', html))
        self.assertEqual([entry["id"] for entry in entries if entry["id"] not in ids], [])
        self.assertNotIn("h2-doc-sidebar-collapsed", html)

    def test_missing_merged_md(self):
        _code, out = self.run_script("to_html.py")
        self.assertNotIn("Traceback", out)


class TableAndQuoteRenderingTest(Base):
    """Tables and blockquotes in the manuscript become their HTML elements."""

    CHAPTER = (
        "# 第1章 测试\n\n## 1.1 节\n\n> 提示：引用块。\n\n"
        "| 列一 | 列二 |\n| --- | --- |\n| a | b |\n"
    )
    COVER = (
        "# 测试之书\n\n> 版本 v0.1 · 2026-01-01 · 100 行\n\n"
        "## 图书信息\n\n| 项目 | 内容 |\n|------|------|\n| 作者 | 某人 |\n"
    )

    def test_a_markdown_table_becomes_a_table_element(self):
        self.write("data/manuscript/ch1-test.md", self.CHAPTER)
        self.write("data/manuscript/cover.md", self.COVER)
        self.run_script("merge.py")
        code, out = self.run_script("to_html.py")
        self.assertEqual(code, 0, out[-300:])
        with open(os.path.join(self.root, "dist", "test-book.html"), encoding="utf-8") as fh:
            html = fh.read()
        self.assertIn("<table", html)
        self.assertIn("<td>a</td>", html)  # cells keep their borders and content


class InlineCodeTest(FixtureCase):
    """A code span is literal: its `<`, `>` and `&` are text, not tags or entities."""

    def rendered(self) -> str:
        self.write(
            "data/manuscript/ch1-test.md",
            "# 第1章 测试章节\n\n"
            "集合是 `ArrayList<Table>` 的类型，判定写作 `a && b`，文件见 `Utils.java`。\n",
        )
        self.run_script("merge.py")
        code, out = self.run_script("to_html.py")
        self.assertEqual(code, 0, out[-300:])
        return self.read(self.dist("test-book.html"))

    def test_angle_brackets_inside_a_code_span_are_escaped(self):
        html = self.rendered()
        self.assertIn("<code>ArrayList&lt;Table&gt;</code>", html)
        self.assertNotIn("<Table>", html)

    def test_an_ampersand_inside_a_code_span_is_escaped_once(self):
        self.assertIn("<code>a &amp;&amp; b</code>", self.rendered())

    def test_a_plain_code_span_is_untouched(self):
        self.assertIn("<code>Utils.java</code>", self.rendered())


class WrappedParagraphTest(FixtureCase):
    """A hard-wrapped paragraph is one paragraph: the line break is layout, not structure."""

    def render(self, body: str) -> str:
        self.write("data/manuscript/ch1-test.md", "# 第1章 测试章节\n\n" + body)
        self.run_script("merge.py")
        code, out = self.run_script("to_html.py")
        self.assertEqual(code, 0, out[-300:])
        return self.read(self.dist("test-book.html"))

    def test_a_wrapped_paragraph_prints_as_one_paragraph(self):
        html = self.render(
            "调用方拿到结果用了不到十毫秒，但这十毫秒里引擎穿过了 JDBC、Session、\n"
            "Parser 与 B-Tree 八个层次。\n"
        )
        self.assertIn(
            "<p>调用方拿到结果用了不到十毫秒，但这十毫秒里引擎穿过了 JDBC、Session、Parser 与 B-Tree 八个层次。</p>",
            html,
        )
        self.assertNotIn("Session、</p>", html)

    def test_a_blank_line_is_still_a_paragraph_break(self):
        html = self.render("第一段。\n\n第二段。\n")
        self.assertIn("<p>第一段。</p>", html)
        self.assertIn("<p>第二段。</p>", html)
        self.assertNotIn("第一段。第二段。", html)

    def test_a_fence_inside_a_paragraph_is_not_swallowed(self):
        html = self.render("枢纽名：\n\n```text\n+--+\n```\n\n图后的一段。\n")
        self.assertIn("<p>枢纽名：</p>", html)
        self.assertIn("<pre><code>", html)
        self.assertIn("<p>图后的一段。</p>", html)

    def test_table_rows_are_not_glued_into_one_paragraph(self):
        html = self.render("| 甲 | 乙 |\n|---|---|\n| 1 | 2 |\n")
        self.assertNotIn("<p>| 甲", html)
        self.assertIn("<td>1</td>", html)

    def test_fenced_lines_keep_their_own_lines(self):
        html = self.render("```text\n第一行\n第二行\n```\n")
        self.assertIn("<pre><code>\n第一行\n第二行\n</code></pre>", html)
        self.assertNotIn("第一行 第二行", html)

    def test_list_items_are_not_glued_into_one_paragraph(self):
        html = self.render("- 第一项\n- 第二项\n")
        self.assertIn("<ul><li>第一项</li><li>第二项</li></ul>", html)
        self.assertNotIn("<p>- 第一项", html)

    def test_the_line_after_a_heading_is_not_swallowed(self):
        html = self.render("## 1.1 小节\n紧接在小节标题下面的正文。\n")
        self.assertIn("<p>紧接在小节标题下面的正文。</p>", html)

    def test_page_chrome_uses_delegated_handlers_not_inline_events(self):
        html = self.render("正文。\n")
        self.assertNotRegex(html, r"\son[a-z]+=\"")
        self.assertIn("t.closest('.scroll-hint')", html)
        self.assertIn("t.closest('#toggle-sidebar')", html)


if __name__ == "__main__":
    unittest.main()
