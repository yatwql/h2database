#!/usr/bin/env python3
"""The three sentences a figure needs: each draft is one the gate already accepts.

The command derives a caption, a citation sentence and a cluster bridge from the fence's
statement row. What these cases hold it to is not the wording — that is a person's — but the
predicate: the draft, put where the gate reads it, passes, and a deliberately displaced
sentence does not. A figure whose fence states nothing has no drafts and says why.
"""

from __future__ import annotations

import importlib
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

from lib import _mdutil, write_checks  # noqa: E402 - after the path insert above

_clusters = importlib.import_module("figure_clusters")

# One `###` section, three figures close enough to be a cluster, each with a statement row.
CHAPTER_ONE = """# 第1章 测试章节

### 1.1 三层结构

**图 1-1: 三层 B-Tree 完整结构示意图**

```text
<!-- 示意：三层 B-Tree 的分界键把键空间切成叶子区段，键为示例数据 -->
┌──────────────┐
│ Root（分界键）│
└──────────────┘
```

**图 1-2: 展示二分查找每层丢掉一半分支**

```text
<!-- 示意：二分查找从根往下每层丢掉一半分支，键为示例数据 -->
┌──────────────┐
│ Leaf（区段）  │
└──────────────┘
```

**图 1-3: 展示满页分裂的前后三态**

```text
<!-- 示意：满页分裂的前、中、后三态，中位键上推到父节点 -->
┌──────────────┐
│ Split（三态）│
└──────────────┘
```
"""

# A fence that states nothing about itself: no `示意：`, no `源：`.
CHAPTER_TWO = """# 第2章 测试章节

### 2.1 无处可读的一张图

**图 2-1: 展示一个没有声明行的图**

```text
┌──────────────┐
│ 只有画，没有声明 │
└──────────────┘
```
"""


def with_caption(lines: list[str], at: int, text: str) -> list[str]:
    """`lines` with the title of the caption on line `at` (0-based) replaced by `text`."""
    stripped = lines[at].strip()
    match = _mdutil.figure_shapes()["caption"].match(stripped)
    assert match is not None  # `at` came from the derivation's own caption reading
    start, end = match.span(2)
    candidate = list(lines)
    candidate[at] = stripped[:start] + text + stripped[end:]
    return candidate


def with_line(lines: list[str], at: int, text: str) -> list[str]:
    """`lines` with `text` inserted as a line of its own just above line `at` (0-based)."""
    candidate = list(lines)
    candidate.insert(at, text)
    return candidate


class ManuscriptCase(unittest.TestCase):
    """A fixture book whose manuscript a case writes, and the command it is read by.

    `figures.py` also exists in `audit/`, so the command is named by its directory rather
    than by its basename: a basename lookup reaches the audit one first.
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        _fixture.refresh_config(self.root)
        # the book this process reads is a temporary directory the cleanup above removes
        self.addCleanup(_fixture.refresh_config, _fixture.BOOK_ROOT)

    def script(self) -> str:
        return _fixture.resolve_script("figures.py", "manuscript")

    def run_script(self, *args: str) -> tuple[int, str]:
        return _fixture.run_inproc(self.root, self.script(), *args)

    def figures_module(self):
        return _fixture.load_module(self.root, "figures", sub="manuscript")

    def write(self, name: str, text: str) -> None:
        path = os.path.join(self.root, "data", "manuscript", name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def lines(self, name: str) -> list[str]:
        path = os.path.join(self.root, "data", "manuscript", name)
        with open(path, encoding="utf-8") as handle:
            return handle.read().split("\n")


class DerivedSentenceTest(ManuscriptCase):
    def setUp(self) -> None:
        super().setUp()
        self.write("ch1-test.md", CHAPTER_ONE)
        self.write("ch2-test.md", CHAPTER_TWO)

    def run_derive(self, figure: str) -> tuple[int, str]:
        return self.run_script("--derive", figure, "--json")

    def derive(self, figure: str) -> dict:
        code, out = self.run_derive(figure)
        self.assertEqual(code, 0, out[-600:])
        payload = json.loads(out[out.index("{") :])
        for draft in payload["drafts"]:
            self.assertEqual(draft["complaint"], "", draft)
        return payload

    def test_the_derived_caption_passes_the_topic_rule_and_a_displaced_one_does_not(self):
        payload = self.derive("图 1-1")
        caption = payload["drafts"][0]
        self.assertEqual(caption["kind"], "图注")
        lines = self.lines("ch1-test.md")
        at = payload["line"] - 1
        self.assertEqual(write_checks.topic_drifts(with_caption(lines, at, caption["text"])), [])
        # the same words over the drawing next door are what the rule exists for
        displaced = self.derive("图 1-2")["drafts"][0]["text"]
        flagged = write_checks.topic_drifts(with_caption(lines, at, displaced))
        self.assertEqual([drift.fig_id for drift in flagged], ["1-1"])

    def test_the_derived_citation_is_the_accepted_form_and_a_mention_is_not(self):
        payload = self.derive("图 1-1")
        sentence = payload["drafts"][1]["text"]
        reference = _mdutil.figure_shapes()["reference"].search(sentence)
        assert reference is not None  # the draft always names its own figure
        self.assertEqual(reference.group(1), "1-1")
        self.assertTrue(write_checks.accepted_citation(sentence, reference))
        mention = "图 1-1 中画出了层与叶子的关系。"
        found = _mdutil.figure_shapes()["reference"].search(mention)
        assert found is not None
        self.assertFalse(write_checks.accepted_citation(mention, found))

    def test_the_derived_bridge_is_read_by_the_cluster_gate_and_a_plain_lead_in_is_not(self):
        payload = self.derive("图 1-1")
        bridge = [draft for draft in payload["drafts"] if draft["kind"] == "桥接句"]
        self.assertEqual(len(bridge), 1)
        for member in ("图 1-1", "图 1-2", "图 1-3"):
            self.assertIn(member, bridge[0]["text"])
        lines = self.lines("ch1-test.md")
        first = payload["line"] - 1
        self.assertTrue(
            _clusters.has_bridge(with_line(lines, first, bridge[0]["text"]), first + 1)[0]
        )
        plain = "下面开始讲三层结构。"
        self.assertFalse(_clusters.has_bridge(with_line(lines, first, plain), first + 1)[0])

    def test_a_fence_without_a_statement_row_is_refused_with_a_reason(self):
        code, out = self.run_derive("图 2-1")
        self.assertEqual(code, 1, out[-600:])
        payload = json.loads(out[out.index("{") :])
        self.assertEqual(payload["drafts"], [])
        self.assertIn("声明行", payload["refusal"])

    def test_a_figure_outside_a_cluster_derives_only_caption_and_citation(self):
        self.write("ch5-test.md", CHAPTER_LONE)
        code, out = self.run_script("--derive", "图 5-1", "--chapter", "ch5-test.md", "--json")
        self.assertEqual(code, 0, out[-600:])
        payload = json.loads(out[out.index("{") :])
        for draft in payload["drafts"]:
            self.assertEqual(draft["complaint"], "", draft)
        self.assertEqual([draft["kind"] for draft in payload["drafts"]], ["图注", "引用句"])

    def test_the_text_report_says_a_lone_figure_has_no_bridge(self):
        self.write("ch5-test.md", CHAPTER_LONE)
        code, out = self.run_script("--derive", "图 5-1", "--chapter", "ch5-test.md")
        self.assertEqual(code, 0, out[-600:])
        self.assertIn("不在图簇里", out)


CHAPTER_NO_FENCE = """# 第3章 测试章节

### 3.1 图注下面什么都没画

**图 3-1: 展示一张没有围栏的图**

这里没有围栏。
"""

CHAPTER_DUPLICATE = """# 第4章 测试章节

### 4.1 同一个图号出现两次

**图 1-1: 展示第一处**

```text
<!-- 示意：第一处的声明行 -->
┌───┐
└───┘
```

**图 1-1: 展示第二处**

```text
<!-- 示意：第二处的声明行 -->
┌───┐
└───┘
```
"""


CHAPTER_LONE = """# 第5章 测试章节

### 5.1 单独一张图

**图 5-1: 展示单独一张图的结构**

```text
<!-- 示意：单独一张图的结构 -->
┌───┐
└───┘
```
"""


class DraftPredicateTest(ManuscriptCase):
    """Each `if` that can say no: the predicates the drafts are judged by, called directly."""

    def setUp(self) -> None:
        super().setUp()
        self.mod = self.figures_module()

    def test_a_book_that_declares_no_policy_has_no_draft(self):
        with mock.patch.dict(self.mod._config.CAPTIONS, {}, clear=True):
            self.assertIsNone(self.mod.caption_policy())
            text, reason = self.mod.caption("<!-- 示意：三层结构 -->", "1.1 小节")
        self.assertEqual(text, "")
        self.assertIn("没有声明", reason)

    def test_a_policy_needs_both_a_verb_and_a_length(self):
        with mock.patch.dict(
            self.mod._config.CAPTIONS, {"leading_verbs": ["展示"], "presets": {}}, clear=True
        ):
            self.assertIsNone(self.mod.caption_policy())

    def test_a_parenthesis_that_is_never_closed_keeps_the_rest_of_the_row(self):
        self.assertEqual(self.mod.without_notes("示意：（没有右括号"), "示意：（没有右括号")
        self.assertEqual(self.mod.without_notes("示意：主题（附注）"), "示意：主题")

    def test_a_declared_path_is_named_by_its_last_segment_without_suffix(self):
        self.assertEqual(self.mod.declared_stem("a/b/SplitView.java"), "SplitView")

    def test_a_source_row_names_the_declared_file_inside_its_section(self):
        subject, reason = self.mod.topic("<!-- 源：src/mm/SplitView.java:10-42 -->", "1.1 分裂视图")
        self.assertEqual((subject, reason), ("SplitView 的分裂视图", ""))

    def test_a_source_row_in_a_section_that_names_the_file_stands_alone(self):
        subject, _reason = self.mod.topic(
            "<!-- 源：src/mm/SplitView.java:10-42 -->", "1.1 SplitView 的形状"
        )
        self.assertEqual(subject, "SplitView 的形状")

    def test_a_source_row_in_a_section_without_a_heading_has_no_topic(self):
        subject, reason = self.mod.topic("<!-- 源：src/mm/SplitView.java:10-42 -->", "")
        self.assertEqual(subject, "")
        self.assertIn("没有 `###` 标题", reason)

    def test_a_row_that_states_nothing_has_no_topic(self):
        self.assertEqual(
            self.mod.topic("└────────┘", "1.1 小节"),
            ("", "围栏没有 `示意：`／`源：` 声明行，主题无从派生"),
        )

    def test_a_topic_too_long_for_one_caption_is_cut_at_a_clause(self):
        long_topic = "三层 B-Tree 的分界键把键空间切成叶子区段：每个叶子都记着相邻页"
        self.assertLessEqual(len(self.mod._clip(long_topic, 12)), 12)
        text, reason = self.mod.caption(f"<!-- 示意：{long_topic} -->", "1.1 小节")
        self.assertEqual(reason, "")
        self.assertLessEqual(len(text), 35)

    def test_a_subject_longer_than_the_caption_budget_is_clipped_to_fit(self):
        long_topic = "甲乙" * 20
        text, reason = self.mod.caption(f"<!-- 示意：{long_topic} -->", "1.1 小节")
        self.assertEqual(reason, "")
        self.assertLessEqual(len(text), 35)

    def test_a_caption_shorter_than_the_policy_minimum_is_refused(self):
        text, reason = self.mod.caption("<!-- 示意：甲乙 -->", "1.1 小节")
        self.assertEqual(text, "")
        self.assertIn("低于 6 字", reason)

    def test_a_statement_row_too_short_to_be_a_topic_is_refused(self):
        text, reason = self.mod.caption("<!-- 示意：短 -->", "1.1 小节")
        self.assertEqual(text, "")
        self.assertIn("给不出图注的主题", reason)

    def test_a_citation_needs_the_same_topic_the_caption_does(self):
        self.assertEqual(
            self.mod.citation("1-1", "└───┘", ""),
            ("", "围栏没有 `示意：`／`源：` 声明行，主题无从派生"),
        )

    def test_a_citation_sentence_that_names_no_figure_is_refused(self):
        self.assertIn("没有点名", self.mod._citation_complaint("这一节讲了层与叶子。", "1-1"))
        self.assertIn("1-2", self.mod._citation_complaint("如图 1-2 所示，层与叶子。", "1-1"))
        self.assertIn("写法", self.mod._citation_complaint("图 1-1 中画出了层与叶子。", "1-1"))

    def test_a_bridge_for_a_group_that_opens_no_section_is_built_from_its_own_row(self):
        lines = ["**图 1-1: 展示一簇图**", "", "```text", "<!-- 示意：无小节的桥接主体 -->", "```"]
        sentence, reason = self.mod.bridge([(1, "1-1")], lines)
        self.assertEqual(reason, "")
        self.assertIn("无小节的桥接主体", sentence)

    def test_a_group_that_can_state_nothing_has_no_bridge(self):
        lines = ["**图 1-1: 展示一簇图**", "", "```text", "┌───┐", "```"]
        self.assertEqual(
            self.mod.bridge([(1, "1-1")], lines),
            ("", "图簇第一张既不在 `###` 小节里，也没有声明行，桥接句的主体无从派生"),
        )

    def test_a_bridge_sentence_outside_the_bridge_word_list_is_refused(self):
        lines = ["**图 1-1: 展示一簇图**", "", "```text", "┌───┐", "```"]
        complain = self.mod._bridge_complaint(lines, [(1, "1-1")], "下面开始讲这个主题。", "1-1")
        self.assertIn("没有命中桥接词表", complain)

    def test_a_bridge_sentence_that_omits_a_cluster_member_is_refused(self):
        lines = ["**图 1-1: 展示一簇图**", "", "```text", "┌───┐", "```"]
        complain = self.mod._bridge_complaint(
            lines, [(1, "1-1"), (5, "1-2")], "这三张图共同刻画三层结构：图 1-1。", "1-1"
        )
        self.assertIn("1-2", complain)

    def test_a_sentence_whose_row_states_nothing_yields_no_caption(self):
        self.assertEqual(self.mod.suggested(["```text", "┌───┐", "```"], 0, ["┌───┐"]), "")

    def test_a_statement_row_yields_the_caption_a_fence_implies(self):
        lines = ["### 1.1 三层结构"]
        self.assertEqual(
            self.mod.suggested(lines, 0, ["<!-- 示意：三层结构 -->"]),
            "展示三层结构",
        )

    def test_a_refused_derivation_prints_its_reason(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.render(self.mod.derive("图 9-9"))
        self.assertIn("无从派生", buffer.getvalue())


class CommandLineTest(ManuscriptCase):
    """The ways out of `main`: the usage refusal, the text report and the exit codes."""

    def setUp(self) -> None:
        super().setUp()
        self.write("ch1-test.md", CHAPTER_ONE)
        self.write("ch2-test.md", CHAPTER_TWO)
        self.write("ch3-test.md", CHAPTER_NO_FENCE)

    def test_without_a_figure_the_command_prints_its_usage_and_exits_two(self):
        code, out = self.run_script()
        self.assertEqual(code, 2)
        self.assertIn("--derive", out)

    def test_the_text_report_lists_the_three_drafts(self):
        code, out = self.run_script("--derive", "图 1-1")
        self.assertEqual(code, 0, out[-600:])
        self.assertIn("声明行", out)
        self.assertIn("桥接句草案", out)

    def test_a_figure_that_is_not_in_the_manuscript_is_refused(self):
        code, out = self.run_script("--derive", "图 9-9")
        self.assertEqual(code, 1, out[-600:])
        self.assertIn("不在手稿里", out)

    def test_a_caption_without_a_fence_is_refused(self):
        code, out = self.run_script("--derive", "图 3-1", "--chapter", "ch3-test.md", "--json")
        self.assertEqual(code, 1, out[-600:])
        payload = json.loads(out[out.index("{") :])
        self.assertIn("围栏", payload["refusal"])

    def test_one_figure_number_in_two_places_is_refused(self):
        self.write("ch4-test.md", CHAPTER_DUPLICATE)
        code, out = self.run_script("--derive", "图 1-1", "--chapter", "ch[14]-test.md")
        self.assertEqual(code, 1, out[-600:])
        self.assertIn("同时出现在", out)


if __name__ == "__main__":
    unittest.main()
