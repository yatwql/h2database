#!/usr/bin/env python3
"""rewrite: four rewrite shapes as four sub-tasks of one command.

The command's whole claim is that the shape decides the licence, so the cases here test
that distinction rather than the prose: `bare-refs` rewrites a form the gate defines and
`--write` takes every finding, while `split-sentences` and `captions` propose and write
only what `--take` names — a `--write` with no selection has to leave the manuscript
byte-identical. `placeholders` locates and cannot write at all. Each sub-task also declares
the `make.py` steps its write obliges, and a case here holds that list to the step table.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

# A long sentence one comma can cut into two sentences that both stand: the shape
# `split-sentences` exists for. The book's boundary is 60 characters, and both halves here
# are under it, so the cut is arithmetic rather than a judgement.
LONG = (
    "这一层把读路径和写路径写在同一段里，读的时候容易以为两条路径共用同一个缓冲区，"
    "实际上写路径先在临时页上积累改动，提交时才替换根引用。"
)
# The same length, but every clause after a comma opens on a connective and has no subject
# of its own: the cut is arithmetic, the sentence it would leave is not the author's.
CONNECTIVE = (
    "这一层把读路径和写路径写在同一段里并且用同一套语言描述两者，"
    "因此在读到这里的时候读者会以为两条路径共用同一个缓冲区而错过它们的分界。"
)
# A comma that only looks like a clause boundary: it sits inside an inline code span.
SPAN_ONLY = (
    "这一段先声明 `pair(a，b)` 这个辅助函数的形状与它返回值的类型例如 `List` 与 `Map` "
    "之间的对应关系以及它在两处调用位置上的差别。"
)
# The default value of one limit, stated as two items after a colon: every comma in it
# separates an item, and a cut that lands on one leaves the lead-in holding one of them.
COLON_ENUMERATION = (
    "这个字节上限的缺省值分两部分：有页缓存时取 `Constants.DEFAULT_PAGE_SIZE` 也就是 16 KB，"
    "无缓存时取 `Integer.MAX_VALUE` 让这条判据整体失效。"
)
# One subject with two prepositional runs inside an em dash: a cut at that comma leaves
# both halves without a subject, the first `从 A 到 B` and the second the predicate only.
PREPOSITIONAL = (
    "几乎所有 Java 数据访问框架——从 Spring Boot 到 Hibernate，从 MyBatis 到 Flyway——"
    "都将 H2 作为默认的测试数据库。"
)


def chapter(heading: str, *paragraphs: str) -> str:
    """A chapter whose one section is `###` and whose prose is these paragraphs."""
    body = "\n\n".join(paragraphs)
    return (
        f"# 第1章 测试章节\n\n## 1.1 小节\n\n### {heading}\n\n{body}\n\n## 1.9 本章小结\n\n小结。\n"
    )


def figure(caption: str, *rows: str) -> str:
    """A captioned `text` fence: one figure as `_mdfigures.figure_blocks` reads them."""
    return f"{caption}\n\n```text\n<!-- 围栏 ch1:1-1 -->\n" + "\n".join(rows) + "\n```\n"


class BookCase(unittest.TestCase):
    """A fixture book, and the command loaded against it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "rewrite")

    def write_chapter(self, name: str, text: str) -> str:
        path = os.path.join(self.root, "data", "manuscript", name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def read(self, path: str) -> str:
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def main(self, *args: str) -> tuple[int, dict]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main([*args, "--json"])
        return code, json.loads(buffer.getvalue())

    def refs(self, report: dict) -> list[str]:
        return [item["ref"] for item in report["findings"] if item["proposal"]]

    def text(self, *args: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()


class TaskTableTest(unittest.TestCase):
    """The four shapes, and the gate list each of them carries instead of a memory."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "rewrite")

    def test_the_four_shapes_are_the_four_sub_tasks(self):
        self.assertEqual(
            sorted(self.mod.TASKS),
            ["bare-refs", "captions", "placeholders", "split-sentences"],
        )

    def test_every_declared_gate_is_a_step_make_py_runs(self):
        """The half of plan-57 that stops the list living in somebody's head."""
        make = _fixture.load_module(_fixture.BOOK_ROOT, "gate_trace")
        steps = set(make.steps())
        for task in self.mod.TASKS.values():
            for gate in task.gates:
                with self.subTest(task=task.name, gate=gate):
                    self.assertIn(gate, steps)

    def test_a_sub_task_that_writes_declares_gates_and_a_check_only_one_does_not(self):
        for task in self.mod.TASKS.values():
            with self.subTest(task=task.name):
                self.assertEqual(bool(task.gates), task.reach != self.mod.NONE)

    def test_the_command_is_not_a_make_step(self):
        """Ad-hoc by design: it takes a sub-task and a selection, never runs in a pipeline."""
        make = _fixture.load_module(_fixture.BOOK_ROOT, "gate_trace")
        self.assertNotIn("manuscript/rewrite.py", {script for script, _g in make.steps().values()})
        entries = _fixture.load_module(_fixture.BOOK_ROOT, "_entries")
        self.assertIn("manuscript/rewrite.py", entries.STANDALONE)


class SplitTest(BookCase):
    """`split-sentences`: the cut is arithmetic, the words are the author's."""

    def test_a_long_sentence_is_proposed_with_its_cut_and_the_file_is_untouched(self):
        path = self.write_chapter("ch1-test.md", chapter("1.1.1 小节", LONG))
        code, report = self.main("split-sentences", "--check")
        self.assertEqual(code, 0, report)
        self.assertEqual(report["totals"]["proposals"], 1)
        self.assertEqual(len(self.refs(report)), 1)
        self.assertIn("。", report["findings"][0]["proposal"])
        self.assertEqual(self.read(path), chapter("1.1.1 小节", LONG))

    def test_write_without_a_selection_writes_nothing(self):
        path = self.write_chapter("ch1-test.md", chapter("1.1.1 小节", LONG))
        before = self.read(path)
        code, report = self.main("split-sentences", "--write")
        self.assertEqual(code, 0, report)
        self.assertEqual(report["written"], [])
        self.assertEqual(self.read(path), before)

    def test_take_writes_the_cut_and_a_second_take_finds_nothing(self):
        path = self.write_chapter("ch1-test.md", chapter("1.1.1 小节", LONG))
        _code, report = self.main("split-sentences", "--check")
        taken = self.refs(report)[0]
        code, written = self.main("split-sentences", "--write", "--take", taken)
        self.assertEqual(code, 0, written)
        self.assertEqual(written["written"], ["ch1-test.md"])
        split = self.read(path)
        self.assertIn("缓冲区。实际上写路径", split)
        self.assertNotIn(LONG, split)
        code, again = self.main("split-sentences", "--write", "--take", "all")
        self.assertEqual(code, 0, again)
        self.assertEqual(again["written"], [])
        self.assertEqual(self.read(path), split)

    def test_a_half_that_cannot_stand_is_refused_with_its_reason(self):
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", CONNECTIVE))
        _code, report = self.main("split-sentences", "--check")
        self.assertEqual(report["totals"]["proposals"], 0)
        self.assertEqual(report["findings"][0]["reason"], self.mod.HALF_ALONE)

    def test_a_comma_inside_a_code_span_is_not_a_clause_boundary(self):
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", SPAN_ONLY))
        _code, report = self.main("split-sentences", "--check")
        self.assertEqual(report["totals"]["proposals"], 0)
        self.assertEqual(report["findings"][0]["reason"], self.mod.PROTECTED)

    def test_a_sentence_the_manuscript_wrapped_is_refused_not_re_wrapped(self):
        wrapped = LONG.replace("，", "，\n")
        path = self.write_chapter("ch1-test.md", chapter("1.1.1 小节", wrapped))
        _code, report = self.main("split-sentences", "--check")
        self.assertEqual(report["totals"]["proposals"], 0)
        self.assertEqual(report["findings"][0]["reason"], self.mod.WRAPPED)
        _code, written = self.main("split-sentences", "--write", "--take", "all")
        self.assertEqual(written["written"], [])
        self.assertEqual(self.read(path), chapter("1.1.1 小节", wrapped))

    def test_a_take_that_names_no_proposal_is_a_usage_error(self):
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", LONG))
        with self.assertRaises(SystemExit) as caught:
            self.main("split-sentences", "--write", "--take", "ch1-test.md:1:1")
        self.assertEqual(getattr(caught.exception, "exit_code", None), 2)

    def test_a_mistyped_long_line_knob_falls_back_to_the_default(self):
        with mock.patch.dict(self.mod._config.THRESHOLDS, {"long_sentence_chars": "wide"}):
            self.assertEqual(self.mod.long_limit(), self.mod.LONG_FALLBACK)

    def test_a_book_without_a_glossary_has_no_declared_terms(self):
        os.remove(os.path.join(self.root, "data", "manuscript", "back", "glossary.md"))
        self.assertEqual(self.mod.declared_terms(), [])

    def test_a_sentence_starting_the_section_opens_above_itself(self):
        self.assertTrue(self.mod.boundary_above(["甲"], 0, 0))

    def test_a_sentence_the_reader_extended_is_located_by_its_opening(self):
        lines = ["abcdefghijkl suffix"]
        self.assertEqual(self.mod.locate(lines, 0, 1, "abcdefghijkl tail"), (1, False))

    def test_a_sentence_not_found_in_the_section_has_no_line(self):
        self.assertEqual(self.mod.locate(["zzz"], 0, 1, "no such sentence"), (-1, False))

    def test_the_section_that_owns_the_sentence_is_a_heading_of_the_chapter(self):
        lines = chapter("1.1.1 小节", LONG).split("\n")
        (heading, _start, _end), *_rest = self.mod.section_of(lines)
        self.assertEqual(heading, "第1章 测试章节")
        self.assertIn("1.1.1 小节", [row[0] for row in _rest])


class StandAloneTest(BookCase):
    """The two halves a cut may not leave behind: a prepositional head, a half enumeration.

    Both were produced by this command before it could see them: `从 A 到 B——` opened a
    half with the subject in the other one, and `分两种：A` held one item of an enumeration
    stated as two. Each is refused, and the refusal is the only place the two rules are
    stated.
    """

    def test_a_half_that_opens_on_a_preposition_is_refused(self):
        self.assertFalse(self.mod.stands_alone(*PREPOSITIONAL.split("，", 1)))

    def test_a_half_whose_enumeration_holds_fewer_items_than_it_states_is_refused(self):
        self.assertFalse(self.mod.stands_alone(*COLON_ENUMERATION.split("，", 1)))

    def test_an_enumeration_whole_in_its_half_is_not_refused(self):
        self.assertTrue(
            self.mod.stands_alone(
                "上限的缺省值分两部分：有缓存时取 16 KB 和无缓存时取最大值",
                "读者据此判断内存库的行为",
            )
        )

    def test_a_declared_term_is_protected_everywhere_it_appears(self):
        sentence = "先看待优化的过滤器数组，再看待优化的过滤器数组。"
        spans = self.mod.protected_spans(sentence, ["待优化的过滤器数组"])
        self.assertEqual(len(spans), 2)
        self.assertEqual(spans[0][1] - spans[0][0], len("待优化的过滤器数组"))

    def test_a_sentence_is_never_cut_at_the_mark_that_hands_it_on(self):
        # the colon is the sentence's only clause mark: if it were a cut, the lead-in would
        # become a sentence of its own
        offset, reason = self.mod.cut_of(
            "缺省值分两部分：读路径和写路径共用同一个缓冲区并流经两套写回策略", 60, []
        )
        self.assertEqual((offset, reason), (-1, self.mod.PROTECTED))

    def test_the_two_shapes_are_proposed_by_nothing_but_refused_by_name(self):
        for text in (COLON_ENUMERATION, PREPOSITIONAL):
            self.write_chapter("ch1-test.md", chapter("1.1.1 小节", text))
            _code, report = self.main("split-sentences", "--check")
            self.assertEqual(report["totals"]["proposals"], 0, text)
            self.assertEqual(report["findings"][0]["reason"], self.mod.HALF_ALONE, text)


class BareRefsTest(BookCase):
    """`bare-refs`: one accepted form, and the gate reads the same variants."""

    def test_a_parenthetical_reference_is_rewritten_to_the_accepted_form(self):
        path = self.write_chapter(
            "ch1-test.md", chapter("1.1.1 小节", "正文提到（图 1-1）的写法。")
        )
        code, report = self.main("bare-refs", "--check")
        self.assertEqual(code, 1, report)
        self.assertEqual(report["totals"]["proposals"], 1)
        code, written = self.main("bare-refs", "--write")
        self.assertEqual(code, 0, written)
        self.assertIn("（如图 1-1 所示）", self.read(path))
        code, again = self.main("bare-refs", "--write")
        self.assertEqual(again["written"], [])
        self.assertEqual(code, 0)

    def test_a_see_reference_is_rewritten_to_the_accepted_form(self):
        path = self.write_chapter("ch1-test.md", chapter("1.1.1 小节", "细节见图 1-2。"))
        code, report = self.main("bare-refs", "--write")
        self.assertEqual(code, 0, report)
        self.assertIn("如图 1-2 所示", self.read(path))

    def test_the_accepted_form_is_not_a_finding(self):
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", "如图 1-1 所示，两个组件相连。"))
        code, report = self.main("bare-refs", "--check")
        self.assertEqual(code, 0, report)
        self.assertEqual(report["totals"]["findings"], 0)

    def test_an_enumeration_is_refused_because_it_needs_a_new_sentence(self):
        self.write_chapter(
            "ch1-test.md", chapter("1.1.1 小节", "两张图（图 1-1、图 1-2 所示）对照。")
        )
        _code, report = self.main("bare-refs", "--check")
        self.assertEqual(report["totals"]["proposals"], 0)
        self.assertEqual(report["findings"][0]["reason"], self.mod.NEEDS_SPLIT)

    def test_a_picture_line_broken_across_two_lines_is_named_not_rewritten(self):
        broken = "![图 1-1: 两个组件](\nassets/fig-1-1.svg)"
        path = self.write_chapter("ch1-test.md", chapter("1.1.1 小节", broken))
        _code, report = self.main("bare-refs", "--write", "--take", "all")
        self.assertEqual(report["findings"][0]["reason"], self.mod.PICTURE_LINE)
        self.assertEqual(report["written"], [])
        self.assertEqual(self.read(path), chapter("1.1.1 小节", broken))

    def test_the_command_and_the_gate_read_the_same_variants(self):
        """Two readings of one rule: the gate's count and this command's have to agree."""
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", "正文提到（图 1-1）与见图 1-2。"))
        gate = _fixture.load_module(self.root, "content_contract")
        expected = {
            (row["path"].split("/")[-1], row["line"]) for row in gate.reference_form_problems()
        }
        _code, report = self.main("bare-refs", "--check")
        found = {(row["file"], row["line"]) for row in report["findings"]}
        self.assertEqual(found, expected)

    def test_a_group_label_reference_is_split_into_two_accepted_sentences(self):
        line = "三类：图 1-1「甲」、图 1-2「乙」"
        rewritten, reason = self.mod.rewrite_once(line)
        self.assertEqual(reason, "")
        self.assertEqual(rewritten, "三类。如图 1-1 所示，「甲」；如图 1-2 所示，「乙」")

    def test_a_caption_verb_form_is_rewritten_to_the_accepted_form(self):
        rewritten, reason = self.mod.rewrite_once("图 1-1 展示两个组件的对照。")
        self.assertEqual(reason, "")
        self.assertEqual(rewritten, "如图 1-1 所示，两个组件的对照。")

    def test_a_line_with_every_reference_shape_converges_within_the_pass_bound(self):
        line = "图 1-5 展示两个组件；（图 1-1）；见图 1-2；三类：图 1-3「甲」、图 1-4「乙」。"
        rewritten, reason = self.mod.rewrite_reference(line)
        self.assertEqual(reason, "")
        self.assertTrue(rewritten.startswith("如图 1-5 所示，"))
        self.assertIn("（如图 1-1 所示）", rewritten)
        self.assertIn("如图 1-2 所示", rewritten)
        self.assertIn("如图 1-4 所示", rewritten)

    def test_chapter_narrows_the_run_to_one_file(self):
        self.write_chapter("ch2-test.md", chapter("1.1.1 小节", "正文提到（图 1-1）的写法。"))
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", "正文提到（图 1-2）的写法。"))
        code, report = self.main("bare-refs", "--check", "--chapter", "ch2-test.md")
        self.assertEqual(code, 1, report)
        self.assertEqual(list(report["files"]), ["ch2-test.md"])


class CaptionsTest(BookCase):
    """`captions`: the row supplies a candidate; a caption the gate accepts is untouched."""

    def test_a_verbless_caption_gets_one_derived_from_its_statement_row(self):
        text = chapter(
            "1.1.1 小节",
            figure(
                "**图 1-1: 两个组件的对照**",
                "<!-- 示意：两个组件的对照 -->",
                "┌──┐",
                "│A │",
                "└──┘",
            ),
        )
        self.write_chapter("ch1-test.md", text)
        code, report = self.main("captions", "--check")
        self.assertEqual(code, 0, report)
        self.assertEqual(report["totals"]["proposals"], 1)
        self.assertEqual(report["findings"][0]["proposal"], "**图 1-1: 展示两个组件的对照**")

    def test_a_caption_the_gate_accepts_is_never_touched(self):
        text = chapter(
            "1.1.1 小节",
            figure(
                "**图 1-1: 展示两个组件的对照**", "<!-- 示意：两个组件的对照 -->", "┌──┐", "└──┘"
            ),
        )
        self.write_chapter("ch1-test.md", text)
        _code, report = self.main("captions", "--write", "--take", "all")
        self.assertEqual(report["totals"]["findings"], 0)
        self.assertEqual(report["written"], [])

    def test_a_row_with_a_notice_is_refused(self):
        text = chapter(
            "1.1.1 小节",
            figure(
                "**图 1-1: 两个组件的对照**",
                "<!-- 示意：两个组件的对照（数值为示例） -->",
                "┌──┐",
                "└──┘",
            ),
        )
        self.write_chapter("ch1-test.md", text)
        _code, report = self.main("captions", "--check")
        self.assertEqual(report["totals"]["proposals"], 0)
        self.assertEqual(report["findings"][0]["reason"], self.mod.NOTE_ROW)

    def test_a_source_row_is_not_a_caption(self):
        text = chapter(
            "1.1.1 小节",
            figure(
                "**图 1-1: 两个组件的对照**",
                "<!-- 源：org/h2/MVStore.java:10-20 -->",
                "┌──┐",
                "└──┘",
            ),
        )
        self.write_chapter("ch1-test.md", text)
        _code, report = self.main("captions", "--check")
        self.assertEqual(report["findings"][0]["reason"], self.mod.SOURCE_ROW)

    def test_a_caption_without_a_fence_under_it_is_refused(self):
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", "**图 1-1: 两个组件的对照**"))
        _code, report = self.main("captions", "--check")
        self.assertEqual(report["findings"][0]["reason"], self.mod.NO_FENCE)

    def test_a_derived_caption_without_a_configured_verb_is_refused(self):
        caption = "**图 1-1: 两个组件的对照**"
        lines = [caption, "", "```text", "<!-- 示意：两个组件的对照 -->", "```"]
        shape = self.mod._mdutil.figure_shapes()["caption"]
        proposal, reason = self.mod.derived_caption(
            caption, shape.match(caption), lines, 0, shape, ""
        )
        self.assertEqual((proposal, reason), ("", self.mod.NO_VERBS))

    def test_a_derived_title_outside_the_caption_budget_is_refused(self):
        self.assertEqual(self.mod.derived_problem("短"), self.mod.OUT_OF_BUDGET)

    def test_a_caption_whose_derived_title_is_itself_is_not_proposed_again(self):
        text = chapter(
            "1.1.1 小节",
            figure(
                "**图 1-1: 展示性两个组件的对照**",
                "<!-- 示意：两个组件的对照 -->",
                "┌──┐",
                "└──┘",
            ),
        )
        self.write_chapter("ch1-test.md", text)
        with mock.patch.dict(self.mod.write_checks._config.CAPTIONS, {"leading_verbs": ["展示性"]}):
            _code, report = self.main("captions", "--check", "--chapter", "ch1-test.md")
        self.assertEqual(report["totals"]["findings"], 0)

    def test_a_line_that_is_not_a_caption_cannot_be_titled(self):
        shape = self.mod._mdutil.figure_shapes()["caption"]
        self.assertEqual(self.mod.titled("not a caption", shape, "展示…"), "")

    def test_take_writes_the_derived_caption_and_a_second_run_writes_nothing(self):
        text = chapter(
            "1.1.1 小节",
            figure("**图 1-1: 两个组件的对照**", "<!-- 示意：两个组件的对照 -->", "┌──┐", "└──┘"),
        )
        path = self.write_chapter("ch1-test.md", text)
        _code, report = self.main("captions", "--check")
        code, written = self.main("captions", "--write", "--take", self.refs(report)[0])
        self.assertEqual(code, 0, written)
        self.assertIn("展示两个组件的对照", self.read(path))
        _code, again = self.main("captions", "--write", "--take", "all")
        self.assertEqual(again["written"], [])


class PlaceholdersTest(BookCase):
    """`placeholders`: it locates the template's fences and cannot draw the figure."""

    def declare_template(self) -> None:
        """Put the template sentence in the book's own config, where the gate reads it."""
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, "a", encoding="utf-8") as handle:
            handle.write('\n[figures]\ntemplate_phrases = ["本节速览"]\n')
        self.mod = _fixture.load_module(self.root, "rewrite")

    def test_a_template_fence_is_located_with_its_line_and_id(self):
        text = chapter(
            "1.1.1 小节",
            figure("**图 1-1: 展示两个组件的对照**", "<!-- 示意：两个组件的对照 -->", "│本节速览│"),
        )
        self.write_chapter("ch1-test.md", text)
        self.declare_template()
        code, report = self.main("placeholders", "--check")
        self.assertEqual(code, 0, report)
        self.assertEqual(report["totals"]["findings"], 1)
        self.assertEqual(report["findings"][0]["line"], text.split("\n").index("```text") + 1)

    def test_write_is_a_usage_error_because_it_does_not_draw(self):
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", "正文。"))
        with self.assertRaises(SystemExit) as caught:
            self.main("placeholders", "--write")
        self.assertEqual(getattr(caught.exception, "exit_code", None), 2)

    def test_an_unclosed_fence_is_skipped(self):
        self.assertEqual(self.mod.template_fences(["```text", "┌──┐"], "ch1-test.md"), [])

    def test_a_closed_fence_without_a_template_phrase_is_not_reported(self):
        lines = ["```text", "<!-- 示意：两个组件的对照 -->", "┌──┐", "```"]
        self.assertEqual(self.mod.template_fences(lines, "ch1-test.md"), [])

    def test_every_located_fence_is_one_the_gate_also_judges(self):
        """A locator that claimed a fence the gate does not is a second judgment."""
        text = chapter(
            "1.1.1 小节",
            figure("**图 1-1: 展示两个组件的对照**", "<!-- 示意：两个组件的对照 -->", "│本节速览│"),
        )
        self.write_chapter("ch1-test.md", text)
        self.declare_template()
        gate = _fixture.load_module(self.root, "placeholders")
        judged = {(row.file, row.line) for row in gate.scan()}
        _code, report = self.main("placeholders", "--check")
        located = {
            (os.path.join(gate._config.MANUSCRIPT_DIR, row["file"]), row["line"])
            for row in report["findings"]
        }
        self.assertTrue(located)
        self.assertLessEqual(located, judged)


class ApplyTest(BookCase):
    """`apply` writes only the refs chosen, and only while the line still says it."""

    def finding(self, line: int, subject: str, proposal: str):
        return self.mod.Finding(
            ref=f"ch1-test.md:{line}:1",
            file="ch1-test.md",
            line=line,
            subject=subject,
            proposal=proposal,
        )

    def test_apply_writes_only_the_chosen_ref(self):
        path = self.write_chapter("ch1-test.md", "正文。\n其他。\n")
        first = self.finding(1, "正文。", "正文。改。")
        second = self.finding(2, "其他。", "其他。改。")
        written = self.mod.apply([first, second], {second.ref})
        self.assertEqual(written, ["ch1-test.md"])
        self.assertEqual(self.read(path), "正文。\n其他。改。\n")

    def test_apply_skips_a_proposal_whose_line_has_moved_on(self):
        path = self.write_chapter("ch1-test.md", "别的内容。\n")
        stale = self.finding(1, "旧句子。", "新句子。")
        self.assertEqual(self.mod.apply([stale], {stale.ref}), [])
        self.assertEqual(self.read(path), "别的内容。\n")


class CommandTest(BookCase):
    """The arguments every sub-task shares."""

    def test_check_and_write_are_mutually_exclusive(self):
        with self.assertRaises(SystemExit) as caught:
            self.main("bare-refs", "--check", "--write")
        self.assertEqual(caught.exception.code, 2)

    def test_an_unknown_sub_task_is_a_usage_error(self):
        with self.assertRaises(SystemExit) as caught:
            self.main("prose-polish", "--check")
        self.assertEqual(caught.exception.code, 2)

    def test_a_chapter_that_is_not_in_the_manuscript_is_a_usage_error(self):
        with self.assertRaises(SystemExit) as caught:
            self.main("bare-refs", "--check", "--chapter", "ch9-absent.md")
        self.assertEqual(getattr(caught.exception, "exit_code", None), 2)
        self.assertIn("ch9-absent.md", str(caught.exception))

    def test_a_locate_only_task_has_no_gates_to_rerun(self):
        self.assertEqual(
            self.mod.gates_line(self.mod.TASKS["placeholders"]),
            "只定位，不落笔：没有需要重跑的门禁",
        )

    def test_the_text_report_lists_writable_and_refused_findings(self):
        self.write_chapter(
            "ch1-test.md",
            chapter(
                "1.1.1 小节",
                "正文提到（图 1-1）的写法。",
                "两张图（图 1-2、图 1-3 所示）对照。",
            ),
        )
        code, out = self.text("bare-refs", "--check")
        self.assertEqual(code, 1, out)
        self.assertIn("留给人：", out)
        self.assertIn("可写", out)
        self.assertIn("→", out)
        self.assertIn(self.mod.NEEDS_SPLIT, out)

    def test_the_text_report_names_the_file_it_wrote(self):
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", "正文提到（图 1-1）的写法。"))
        code, out = self.text("bare-refs", "--write")
        self.assertEqual(code, 0, out)
        self.assertIn("已写回", out)

    def test_the_text_report_says_a_proposal_waits_for_take(self):
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", LONG))
        code, out = self.text("split-sentences", "--check")
        self.assertEqual(code, 0, out)
        self.assertIn("--take", out)

    def test_the_report_prints_the_gates_its_write_obliges(self):
        self.write_chapter("ch1-test.md", chapter("1.1.1 小节", "正文。"))
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.main(["split-sentences", "--check"])
        printed = buffer.getvalue()
        self.assertIn("make.py check --only", printed)
        for gate in self.mod.TASKS["split-sentences"].gates:
            self.assertIn(gate, printed)


if __name__ == "__main__":
    unittest.main()
