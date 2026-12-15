#!/usr/bin/env python3
"""to_html: markdown and cover variants the real book relies on."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

MERGED = """<!-- versions: tool=0.1 source=0.0 doc=0.1 -->

# 第1章 测试

正文一段，含 `inline code` 与 **加粗**。

```text
+----+
| 图 |
+----+
```

**图 1-1: 展示组件**

---

```java
void run() {}
```

> 引用一行
"""

COVER = """# 测试之书

## 副标题

版本 v0.1 · 2026-01-01 · 100 行
深入剖析本书的全部实现细节。
共 12 章 + 5 附录 · 100 图

**作者：其·龙**
**联系邮箱：a@b.c**
"""


class ToHtmlVariantTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def build(self, merged: str = MERGED, cover: str = COVER) -> tuple[int, str, str]:
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, "test-book.md"), "w", encoding="utf-8") as fh:
            fh.write(merged)
        with open(
            os.path.join(self.root, "data", "manuscript", "cover.md"), "w", encoding="utf-8"
        ) as fh:
            fh.write(cover)
        code, out = _fixture.run_inproc(self.root, "to_html.py")
        html_path = os.path.join(dist, "test-book.html")
        html = ""
        if os.path.isfile(html_path):
            with open(html_path, encoding="utf-8") as fh:
                html = fh.read()
        return code, out, html

    def test_full_document_renders_every_block_type(self):
        code, out, html = self.build()
        self.assertEqual(code, 0, out[-500:])
        self.assertIn("<pre><code>", html)
        self.assertIn("fig-caption", html)
        self.assertIn("<hr>", html)
        self.assertIn("引用一行", html)  # blockquotes keep their text
        self.assertIn("<code>inline code</code>", html)

    def test_cover_title_is_rendered(self):
        code, out, html = self.build()
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("测试之书", html)

    def test_cover_without_metadata_still_renders(self):
        code, out, html = self.build(cover="# 只有标题\n")
        self.assertEqual(code, 0, out[-400:])
        self.assertTrue(html)
        self.assertIn("<h1", html)

    def test_unclosed_fence_at_end_is_closed(self):
        merged = MERGED + "\n```text\n未闭合的一段\n"
        code, out, html = self.build(merged=merged)
        self.assertEqual(code, 0, out[-500:])
        self.assertIn("</code></pre>", html)

    def test_bare_fence_after_auto_exit_is_consumed(self):
        merged = MERGED + "\n```text\n自动退出的块\n```\n普通段落\n```\n"
        code, out, html = self.build(merged=merged)
        self.assertEqual(code, 0, out[-500:])
        self.assertIn("普通段落", html)

    def test_cover_preamble_renders_author_tags_and_source_table(self):
        preamble = (
            "# 测试之书\n\n## 副标题\n\n"
            "版本 v0.1 · 2026-01-01 · 100 行\n"
            "深入剖析本书的全部实现细节。\n"
            "共 12 章 + 5 附录 · 100 图\n\n"
            "**作者：其·龙**\n**作者**: 其·龙\n\n"
            "## 源代码信息\n\n"
            "| 项目 | 值 |\n| --- | --- |\n| 版本 | 2.5.259 |\n\n"
        )
        merged = preamble + "\n# 第1章 测试\n\n正文。\n"
        code, out, html = self.build(merged=merged)
        self.assertEqual(code, 0, out[-400:])
        self.assertIn('class="author"', html)
        self.assertIn('class="tags"', html)
        self.assertIn("cover-info", html)
        self.assertEqual(html.count("其·龙"), 1)  # the duplicate author line is deduped

    def test_a_listing_clamped_at_the_floor_is_named_in_the_build(self):
        config = os.path.join(self.root, "data", "config", "base.json")
        with open(config, encoding="utf-8") as handle:
            payload = json.load(handle)
        payload["toolchain"]["layout_print_fit_blocks"] = True
        with open(config, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        merged = MERGED + "\n```text\n" + ("W" * 400) + "\n```\n"
        code, out, _html = self.build(merged=merged)
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("Print fit clamped to the readable floor", out)

    def test_headings_get_anchor_ids(self):
        _code, _out, html = self.build()
        self.assertRegex(html, r'<h1[^>]*id="')

    def test_a_heading_inside_a_fenced_sample_is_not_a_toc_entry(self):
        merged = (
            "# 第1章 测试\n\n```markdown\n# 示例标题\n```\n\n正文。\n"
            "# 第2章 紧随其后的标题\n\n正文。\n"
        )
        code, out, html = self.build(merged=merged)
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("# 示例标题", html)
        self.assertNotIn('href="#示例标题"', html)
        self.assertIn('href="#第2章-紧随其后的标题"', html)

    def test_a_mermaid_fence_is_skipped_without_opening_a_sample(self):
        merged = (
            "# 第1章 测试\n\n```mermaid\ngraph TD\n# 图注标题\n```\n\n正文。\n"
            "# 第2章 紧随其后的标题\n\n正文。\n"
        )
        code, out, html = self.build(merged=merged)
        self.assertEqual(code, 0, out[-400:])
        # a mermaid fence never enters the "inside a sample" state, so the heading
        # line it holds is still collected as a TOC entry
        self.assertIn('href="#图注标题"', html)
        self.assertIn('href="#第2章-紧随其后的标题"', html)

    def test_a_bare_fence_after_an_auto_exit_closes_nothing(self):
        merged = MERGED + "\n```text\n块内一行\n# 自动退出的标题\n```\n"
        code, out, html = self.build(merged=merged)
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("自动退出的标题", html)
        # the consumed fence adds no empty block of its own
        self.assertEqual(html.count("<pre>"), MERGED.count("```") // 2 * 2 - 1)

    def test_the_cover_info_table_stops_at_the_next_heading(self):
        preamble = (
            "# 测试之书\n\n## 源代码信息\n\n| 项目 | 值 |\n| --- | --- |\n"
            "| 版本 | 2.5.259 |\n\n## 作者的话\n\n| 章节 | 页 |\n| --- | --- |\n"
        )
        code, out, html = self.build(merged=preamble + "\n# 第1章 测试\n", cover=preamble)
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("<td>2.5.259</td>", html)
        self.assertNotIn("<td>章节</td>", html)

    def test_a_row_of_only_pipes_adds_no_columns(self):
        preamble = (
            "# 测试之书\n\n## 源代码信息\n\n| 项目 | 值 |\n| --- | --- |\n|\n| 版本 | 2.5.259 |\n"
        )
        code, out, html = self.build(merged=preamble + "\n# 第1章 测试\n", cover=preamble)
        self.assertEqual(code, 0, out[-400:])
        self.assertEqual(html.count("<th>"), 2)

    def test_a_generated_marker_is_not_rendered_as_prose(self):
        merged = MERGED + "\n<!-- generated:contents -->\n| a | b |\n| --- | --- |\n| 1 | 2 |\n"
        code, out, html = self.build(merged=merged)
        self.assertEqual(code, 0, out[-400:])
        self.assertNotIn("generated:contents", html)
        self.assertIn("<td>1</td>", html)


if __name__ == "__main__":
    unittest.main()
