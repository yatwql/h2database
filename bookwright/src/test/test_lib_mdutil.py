#!/usr/bin/env python3
"""Markdown/HTML helpers: heading parsing and plain-text extraction."""

from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


class HtmlHeadingParserTest(unittest.TestCase):
    """One parser feeds the print, outline and verification steps."""

    def setUp(self):
        self.mdutil = importlib.import_module("lib._mdutil")

    def test_parses_levels_ids_and_plain_text(self):
        found = self.mdutil.html_headings('<h1 id="a">A <code>x</code></h1><h4 id="b">B</h4>')
        self.assertEqual(
            [(h["index"], h["level"], h["id"], h["text"]) for h in found],
            [(0, 1, "a", "A x"), (1, 4, "b", "B")],
        )

    def test_ignores_headings_without_an_id(self):
        self.assertEqual(self.mdutil.html_headings("<h2>no id</h2>"), [])

    def test_drops_zero_width_space(self):
        found = self.mdutil.html_headings('<h2 id="z">第1章\u200b标题</h2>')
        self.assertEqual(found[0]["text"], "第1章标题")


class FigureShapeTest(unittest.TestCase):
    """The caption shape lives here, so every audit reads the same one."""

    def setUp(self):
        self.mdutil = importlib.import_module("lib._mdutil")

    def caption(self, line: str) -> tuple[str, str] | None:
        """What every audit reads: the shared caption regex, not a wrapper around it."""
        match = self.mdutil.FIGURE_CAPTION_RE.match(line.strip())
        return (match.group(1), match.group(2).strip()) if match else None

    def test_a_numeric_caption_parses(self):
        self.assertEqual(self.caption("**图 7-1: 执行计划**"), ("7-1", "执行计划"))

    def test_an_appendix_caption_parses(self):
        self.assertEqual(self.caption("**图 A-3a: 附录图**"), ("A-3a", "附录图"))

    def test_trailing_blanks_are_tolerated(self):
        self.assertEqual(self.caption("**图 1-2: x**   "), ("1-2", "x"))

    def test_a_body_line_is_not_a_caption(self):
        self.assertIsNone(self.caption("如图 7-1 所示，执行计划分三段。"))

    def test_the_label_and_separator_come_from_the_language_pack(self):
        """A book writing `Figure` declares it; the shapes are built, not hardcoded."""
        english = self.mdutil.figure_patterns("Figure")
        self.assertTrue(english["caption"].match("**Figure 1-1: Title**"))
        self.assertIsNone(english["caption"].match("**图 1-1: 标题**"))
        self.assertTrue(english["reference"].search("see Figure 2-3"))

    def test_either_colon_is_accepted_with_the_default_separator(self):
        self.assertEqual(self.caption("**图 1-1: 半角**"), ("1-1", "半角"))
        self.assertEqual(self.caption("**图 1-1： 全角**"), ("1-1", "全角"))

    def test_the_default_constants_carry_the_default_shapes(self):
        """The module-level shapes are the defaults; a parser asks `figure_shapes()`.

        They stay for the callers that compare a shape rather than parse with it, so what
        they must not do is claim to be the book's shapes after a book switch.
        """
        default = self.mdutil.figure_patterns()
        self.assertEqual(self.mdutil.FIGURE_LABEL, self.mdutil.DEFAULT_FIGURE_LABEL)
        for constant, key in (
            ("FIGURE_CAPTION_RE", "caption"),
            ("FIGURE_PREFIX_RE", "prefix"),
            ("FIGURE_LINE_RE", "line"),
            ("FIGURE_LINE_UNBOLD_RE", "line_unbold"),
            ("FIGURE_REF_RE", "reference"),
        ):
            self.assertEqual(getattr(self.mdutil, constant).pattern, default[key].pattern)

    def test_one_book_process_parses_the_chinese_caption_as_before(self):
        """The shapes a single-book process reads are the ones it always read."""
        shapes = self.mdutil.figure_shapes()
        match = shapes["caption"].match("**图 1-1: 标题**")
        assert match is not None
        self.assertEqual((match.group(1), match.group(2)), ("1-1", "标题"))
        self.assertEqual(shapes["reference"].findall("见图 1-1 和 图 2-3"), ["1-1", "2-3"])
        self.assertEqual(self.mdutil.figure_label(), self.mdutil.FIGURE_LABEL)

    def test_the_prefix_matcher_accepts_a_caption_only(self):
        self.assertTrue(self.mdutil.FIGURE_PREFIX_RE.match("**图 9-4: 锁等待**"))
        self.assertFalse(self.mdutil.FIGURE_PREFIX_RE.match("**图 无编号**"))


class FigureShapesFollowTheBookTest(unittest.TestCase):
    """One process, two books: the figure shapes follow the book in force at call time.

    The TUI switches books inside a process (`BOOK_ROOT`, then `_config.reset`); shapes
    resolved at import kept parsing the first book's captions with the second book's
    manuscript. Two fixture books with different language packs are the case: one writes
    `图`, the other `Figure`.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.chinese = _fixture.build_book(os.path.join(self.tmp.name, "zh-book"))
        self.english = _fixture.build_book(os.path.join(self.tmp.name, "en-book"))
        with open(
            os.path.join(self.english, "data", "language", "en.json"), "w", encoding="utf-8"
        ) as fh:
            json.dump(
                {"code": "en", "figures": {"label": "Figure", "caption_separator": ":："}},
                fh,
                ensure_ascii=False,
            )
        self.mdutil = importlib.import_module("lib._mdutil")
        self.config = importlib.import_module("lib._config")
        previous_root = os.environ.get("BOOK_ROOT")
        previous_language = os.environ.get("BOOK_LANGUAGE")
        self.addCleanup(self.config.reset, self.config.current())
        self.addCleanup(self._restore_env, "BOOK_ROOT", previous_root)
        self.addCleanup(self._restore_env, "BOOK_LANGUAGE", previous_language)

    @staticmethod
    def _restore_env(name: str, value: str | None) -> None:
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value

    def read(self, root: str, language: str | None) -> None:
        """Make `root` the active book, as `tui.switch_book` does."""
        os.environ["BOOK_ROOT"] = root
        if language is None:
            os.environ.pop("BOOK_LANGUAGE", None)
        else:
            os.environ["BOOK_LANGUAGE"] = language
        self.config.reset(self.config.Config(root))

    def test_the_caption_and_the_reference_follow_the_book(self):
        self.read(self.chinese, None)
        self.assertEqual(self.mdutil.figure_label(), "图")
        self.assertIsNotNone(self.mdutil.figure_shapes()["caption"].match("**图 1-1: 标题**"))
        self.assertIsNone(self.mdutil.figure_shapes()["caption"].match("**Figure 1-1: Title**"))

        self.read(self.english, "en")
        self.assertEqual(self.mdutil.figure_label(), "Figure")
        caption = self.mdutil.figure_shapes()["caption"]
        self.assertIsNone(caption.match("**图 1-1: 标题**"))
        self.assertIsNotNone(caption.match("**Figure 1-1: Title**"))
        self.assertEqual(
            self.mdutil.figure_shapes()["reference"].findall("see Figure 2-3"), ["2-3"]
        )

        self.read(self.chinese, None)
        self.assertEqual(self.mdutil.figure_label(), "图")
        self.assertIsNotNone(self.mdutil.figure_shapes()["caption"].match("**图 1-1: 标题**"))

    def test_the_switch_is_read_not_re_imported(self):
        """The module is loaded once: what changes is the book it reads, not the module."""
        before = self.mdutil.FIGURE_CAPTION_RE
        self.read(self.english, "en")
        self.assertIs(importlib.import_module("lib._mdutil"), self.mdutil)
        self.assertIs(self.mdutil.FIGURE_CAPTION_RE, before)
        self.assertNotEqual(
            self.mdutil.figure_shapes()["caption"].pattern, self.mdutil.FIGURE_CAPTION_RE.pattern
        )


class ExcerptHeadShapeTest(unittest.TestCase):
    """Two ends of one head: a line span, and a method a case study names."""

    def setUp(self):
        self.mdutil = importlib.import_module("lib._mdutil")
        self.head = self.mdutil.excerpt_head_re((".java",))

    def groups(self, line: str) -> dict:
        match = self.head.match(line)
        if match is None:
            raise AssertionError(f"not an excerpt head: {line}")
        return match.groupdict()

    def test_a_line_span_head_parses(self):
        self.assertEqual(self.groups("// Thing.java:12-20")["start"], "12")
        self.assertEqual(self.groups("// Thing.java:12-20")["end"], "20")

    def test_a_method_head_parses_as_a_method(self):
        groups = self.groups("// org/demo/Thing.java:run")
        self.assertEqual(groups["path"], "org/demo/Thing.java")
        self.assertEqual(groups["method"], "run")
        self.assertIsNone(groups["start"])

    def test_a_word_after_the_method_name_is_an_annotation(self):
        self.assertEqual(self.groups("// org/demo/Thing.java:run 关键片段")["method"], "run")

    def test_a_number_that_is_not_a_line_number_stays_unreadable(self):
        self.assertIsNone(self.head.match("// Thing.java:12abc"))

    def test_a_head_line_without_a_suffix_is_not_a_head(self):
        self.assertIsNone(self.head.match("// see Thing:12"))


class ShapingSamplesTest(unittest.TestCase):
    """Generated inputs: the shapes are pinned over a range, not one example."""

    def setUp(self):
        self.mdutil = importlib.import_module("lib._mdutil")

    def test_code_spans_and_links_survive_spacing(self):
        text = "用`MVStore.open()`打开，详见[图 1-1](ch1.md)。"
        spaced = self.mdutil.space_cjk_latin(text)
        self.assertIn("`MVStore.open()`", spaced)
        self.assertIn("[图 1-1](ch1.md)", spaced)

    def test_a_latin_only_line_is_untouched(self):
        self.assertEqual(self.mdutil.space_cjk_latin("plain ascii text"), "plain ascii text")

    def test_slugify_is_stable_and_lowercases(self):
        for title in (f"第{n}章 主题 {n}" for n in range(1, 21)):
            slug = self.mdutil.slugify(title)
            self.assertEqual(slug, self.mdutil.slugify(title))
            self.assertEqual(slug, slug.lower())
            self.assertNotIn(" ", slug)

    def test_every_generated_caption_round_trips(self):
        for chapter in range(1, 13):
            for index in range(1, 6):
                line = f"**图 {chapter}-{index}: 展示第{index}张图**"
                match = self.mdutil.FIGURE_CAPTION_RE.match(line)
                self.assertIsNotNone(match)
                assert match is not None
                self.assertEqual(
                    (match.group(1), match.group(2).strip()),
                    (f"{chapter}-{index}", f"展示第{index}张图"),
                )


class FenceMaskTest(unittest.TestCase):
    """One answer to "is this line code?", shared by every line-scanning gate."""

    def setUp(self):
        self.mdutil = importlib.import_module("lib._mdutil")

    def test_the_fence_lines_and_their_body_are_marked(self):
        lines = ["正文", "```text", "**图 1-1: 代码块内不算**:", "```", "结尾"]
        self.assertEqual(self.mdutil.fence_mask(lines), [False, True, True, True, False])

    def test_a_fence_left_open_marks_the_rest_of_the_file(self):
        self.assertEqual(self.mdutil.fence_mask(["a", "```", "b"]), [False, True, True])

    def test_an_indented_fence_still_counts(self):
        self.assertEqual(self.mdutil.fence_mask(["   ```", "x"]), [True, True])


class SectionSpanTest(unittest.TestCase):
    """The span a section keeps: it ends at the next heading of the same or a higher level."""

    def setUp(self):
        self.mdutil = importlib.import_module("lib._mdutil")

    def test_a_section_does_not_bleed_into_the_next_chapter(self):
        lines = [
            "# 第1章 前章",
            "",
            "## 1.1 小节",
            "",
            "正文一段。",
            "",
            "# 第2章 后章",
            "",
            "## 2.1 小节",
            "",
            "正文两段。",
        ]
        self.assertEqual(self.mdutil.section_span(lines, "1.1 小节"), (3, 6))
        self.assertEqual(self.mdutil.section_span(lines, "2.1 小节"), (9, 11))

    def test_a_heading_without_a_body_is_an_empty_span(self):
        lines = ["## 1.1 小节", "## 1.2 下一节", "", "正文。"]
        self.assertEqual(self.mdutil.section_span(lines, "1.1 小节"), (1, 1))

    def test_no_match_is_none(self):
        self.assertIsNone(self.mdutil.section_span(["# 第1章 前章", "", "正文。"], "9.9 不存在"))


class ProseShapeTest(unittest.TestCase):
    """The shapes the prose audits share: fence blocks and sentence boundaries."""

    def setUp(self):
        self.mdutil = importlib.import_module("lib._mdutil")

    def test_a_fenced_block_leaves_the_prose_around_it(self):
        text = "前面。\n\n```java\nclass A {}\n```\n\n后面。"
        stripped = self.mdutil.strip_fences(text)
        self.assertIn("前面。", stripped)
        self.assertIn("后面。", stripped)
        self.assertNotIn("class A", stripped)

    def test_prose_only_drops_the_lines_that_are_not_sentences(self):
        text = (
            "# 第1章 标题\n\n"
            "正文一句。正文二句。\n\n"
            "| 变更点 | 之前 → 现在 |\n|---|---|\n| a | b；c 与 d |\n\n"
            "**图 1-1: 图注说明。**\n\n"
            "<!-- 源：A.java:1-2 -->\n\n"
            "> 引用的一句。\n"
        )
        prose = self.mdutil.prose_only(text)
        self.assertIn("正文一句。", prose)
        self.assertIn("引用的一句。", prose)
        for absent in ("变更点", "图 1-1", "源：", "# 第1章"):
            self.assertNotIn(absent, prose, absent)

    def test_prose_only_can_drop_blockquotes_too(self):
        prose = self.mdutil.prose_only("> 引用。\n\n正文。", keep_blockquotes=False)
        self.assertNotIn("引用", prose)
        self.assertIn("正文。", prose)

    def test_a_sentence_split_keeps_no_leading_space(self):
        parts = importlib.import_module("lib._sentences").sentence_split_re().split("第一句。 第二句！")
        self.assertEqual([part.strip() for part in parts if part.strip()], ["第一句。", "第二句！"])


class SplitSentencesTest(unittest.TestCase):
    """A sentence comes back as its own span: the text read equals the text sliced.

    The separator is mark plus the whitespace after it, so a reader that advances a cursor
    by the split piece's length drops that whitespace once per boundary and reads every
    sentence after the first from further left than it sits. These cases pin the spans.
    """

    def setUp(self):
        self.sentences = importlib.import_module("lib._sentences")

    def test_consecutive_sentences_each_come_back_whole(self):
        self.assertEqual(self.sentences.split_sentences("甲。乙。丙。"), ["甲。", "乙。", "丙。", ""])

    def test_a_space_after_the_mark_does_not_shift_the_next_sentence(self):
        self.assertEqual(self.sentences.split_sentences("第一句。 第二句。"), ["第一句。", "第二句。", ""])

    def test_several_spaces_after_the_mark_shift_nothing_either(self):
        self.assertEqual(self.sentences.split_sentences("甲。  乙。"), ["甲。", "乙。", ""])

    def test_a_line_break_after_the_mark_is_a_boundary_too(self):
        self.assertEqual(self.sentences.split_sentences("甲。\n\n乙。"), ["甲。", "乙。", ""])

    def test_chinese_and_latin_sentences_split_the_same_way(self):
        self.assertEqual(
            self.sentences.split_sentences("它叫 Page。A page is 1 KB! 再看这句？"),
            ["它叫 Page。", "A page is 1 KB!", "再看这句？", ""],
        )

    def test_a_text_without_a_terminator_is_one_sentence(self):
        self.assertEqual(self.sentences.split_sentences("没有句末符号的一句"), ["没有句末符号的一句"])

    def test_a_dot_inside_a_code_span_is_not_a_boundary(self):
        self.assertEqual(
            self.sentences.split_sentences("看 `foo.bar` 这个名字。下一句。"),
            ["看 `foo.bar` 这个名字。", "下一句。", ""],
        )

    def test_a_spaced_negation_bang_is_not_a_sentence_boundary(self):
        text = "在 ! tx.db.NoSync || IgnoreNoSync 成立时调用 fdatasync。最后执行 tx.stats.Write ++。"
        self.assertEqual(
            self.sentences.split_sentences(text),
            ["在 ! tx.db.NoSync || IgnoreNoSync 成立时调用 fdatasync。", "最后执行 tx.stats.Write ++。", ""],
        )

    def test_a_negation_bang_inside_a_call_is_not_a_sentence_boundary(self):
        text = '其前置约束由断言 _assert(!tx.managed, "managed")（tx.go:145）守住。'
        self.assertEqual(self.sentences.split_sentences(text), [text, ""])


class UnclosedFenceTest(unittest.TestCase):
    """A fence the author forgot to close is a fence to the end of the file, everywhere."""

    def setUp(self):
        self.mdutil = importlib.import_module("lib._mdutil")

    def test_a_fence_left_open_hides_its_body_and_keeps_the_prose_before_it(self):
        self.assertEqual(self.mdutil.split_fences("intro\n```"), ["intro"])
        self.assertEqual(self.mdutil.split_fences("```"), [])

    def test_prose_measurement_hides_an_unclosed_fence_too(self):
        text = "引入。\n\n```text\n写入 10 块，见 A.java:12\n"
        stripped = self.mdutil.strip_fences(text)
        self.assertIn("引入。", stripped)
        for inside in ("A.java:12", "10 块"):
            self.assertNotIn(inside, stripped, inside)


class PrintWidthCountsTest(unittest.TestCase):
    """Which glyphs a page draws at one em and which at the mono advance."""

    def setUp(self):
        self.mdutil = importlib.import_module("lib._mdutil")

    def test_a_drawing_glyph_and_an_ideograph_are_wide_and_ascii_is_narrow(self):
        self.assertEqual(self.mdutil.print_width_counts("│─┌→▲中文ab"), (7, 2))

    def test_the_counts_cover_every_character_once(self):
        text = "mixed 混排 with 空格"
        wide, narrow = self.mdutil.print_width_counts(text)
        self.assertEqual(wide + narrow, len(text))

    def test_a_column_budget_is_not_the_print_width(self):
        """`display_width` budgets a diagram in columns; a box glyph prints one em."""
        self.assertEqual(self.mdutil.display_width("││"), 2)
        self.assertEqual(self.mdutil.print_width_counts("││"), (2, 0))


if __name__ == "__main__":
    unittest.main()
