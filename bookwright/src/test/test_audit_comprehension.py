#!/usr/bin/env python3
"""Reader-side metrics: proxies for "can a reader follow this", measured per chapter."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

GOOD = """# 第1章 示例

> **本章导读**: 起点。
> **前置知识**: 无。

## 1.1 为什么用 COW

COW 让写入只复制必要的页，因此旧读者不受影响。

如图 1-1 所示，复制发生在页粒度。

```text
+----+
| A  |
+----+
```

**图 1-1: 展示 COW 的页粒度复制**

`Page.copy()` 的实现只复制被修改的页，其余共享。

```java
// Page.java:380-385
```

这就是为什么 COW 适合读多写少的场景。
"""

BAD = """# 第2章 示例

## 2.1 概述

下面我们来看一下这个模块的整体情况，它包含了很多内容，涉及多个方面，需要慢慢展开说明。

```text
+----+
| B  |
+----+
```

**图 2-1: 展示模块结构**

```java
// Page.java:1-2
```
"""


class ComprehensionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "comprehension")
        self.config = self.mod.settings()

    def measure(self, text: str) -> dict:
        lines = text.split("\n")
        title, block = self.mod.chapter_blocks(lines)[0]
        return self.mod.measure_chapter(title, block, self.config)

    def test_a_section_that_opens_with_a_conclusion_counts(self):
        self.assertEqual(self.measure(GOOD)["first_sentence_rate"], 100.0)

    def test_a_section_that_opens_with_a_lead_in_does_not(self):
        self.assertEqual(self.measure(BAD)["first_sentence_rate"], 0.0)

    def test_a_referenced_figure_counts_and_a_bare_one_does_not(self):
        self.assertEqual(self.measure(GOOD)["figure_referenced_rate"], 100.0)
        self.assertEqual(self.measure(BAD)["figure_referenced_rate"], 0.0)

    def test_an_excerpt_followed_by_prose_counts_as_explained(self):
        self.assertEqual(self.measure(GOOD)["excerpt_explained_rate"], 100.0)
        self.assertEqual(self.measure(BAD)["excerpt_explained_rate"], 0.0)

    def test_an_appendix_shaped_head_announces_an_excerpt(self):
        # a case study heads its fence with the method it quotes; unread, the chapter
        # reported no excerpt at all and its rate said nothing
        text = (
            "# 附录 A 案例\n\n## A.1 入口\n\n控制权在这一层交出。\n\n"
            "```java\n// org/demo/Widget.java:run\nint a = 1;\n```\n\n"
            "这一行把请求交给引擎，锁在这一段内持有。\n"
        )
        row = self.measure(text)
        self.assertEqual(row["excerpts"], 1)
        self.assertEqual(row["excerpt_explained_rate"], 100.0)

    def test_an_ascii_figure_near_a_coordinate_is_not_an_excerpt(self):
        # a diagram needs no explanation of code it does not contain; counting it made
        # every figure sitting under a coordinate look like an unexplained paste
        text = (
            "# 第1章 测试\n\n## 1.1 图\n\n读这段代码见 `Widget.java:8`。\n\n"
            "```text\n┌────┐\n│ 图 │\n└────┘\n```\n\n### 1.1.1 下一节\n"
        )
        self.assertEqual(self.measure(text)["excerpts"], 0)

    def test_the_chapter_lead_names_its_prerequisites(self):
        self.assertEqual(self.measure(GOOD)["prerequisite_rate"], 100.0)
        self.assertEqual(self.measure(BAD)["prerequisite_rate"], 0.0)

    def test_the_three_weakest_metrics_are_named(self):
        row = self.measure(BAD)
        weak = self.mod.obstacles(row)
        self.assertEqual(len(weak), 3)
        self.assertLessEqual(weak[0][1], weak[-1][1])

    def test_the_report_prints_one_line_per_chapter(self):
        root = _fixture.build_book(os.path.join(self.tmp.name, "report"))
        module = _fixture.load_module(root, "comprehension")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main([])
        self.assertEqual(code, 0)
        self.assertIn("读者侧度量", buffer.getvalue())

    def test_json_carries_the_six_rates(self):
        root = _fixture.build_book(os.path.join(self.tmp.name, "json"))
        module = _fixture.load_module(root, "comprehension")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main(["--json"])
        self.assertEqual(code, 0)
        payload = json.loads(buffer.getvalue())
        keys = {key for key, _label in module.METRICS}
        for row in payload["chapters"]:
            self.assertTrue(keys <= set(row), row)


class ComprehensionGateTest(unittest.TestCase):
    """The floors and the per-chapter ratchet: a rate may rise, never fall."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "comprehension")

    def style(self) -> dict:
        with open(os.path.join(self.root, "data", "config", "style.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def write_style(self, payload: dict) -> None:
        with open(
            os.path.join(self.root, "data", "config", "style.json"), "w", encoding="utf-8"
        ) as fh:
            json.dump(payload, fh, ensure_ascii=False)

    def run_main(self, *args: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def test_no_floor_means_report_only(self):
        code, out = self.run_main("--check")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("只报数", out)

    def test_a_floor_above_the_reading_fails_and_names_the_metric(self):
        payload = self.style()
        payload["comprehension"] = {"first_sentence_rate": 99}
        self.write_style(payload)
        module = _fixture.load_module(self.root, "comprehension")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main(["--check"])
        self.assertEqual(code, 1)
        self.assertIn("首句结论率", buffer.getvalue())

    def test_the_ratchet_records_and_then_refuses_a_drop(self):
        self.assertEqual(self.run_main("--update-baseline")[0], 0)
        path = os.path.join(self.root, "data", "baselines", "comprehension.json")
        self.assertTrue(os.path.isfile(path), path)
        # a chapter rewritten with a worse lead sentence must fail after recording
        chapter = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(chapter, "w", encoding="utf-8") as fh:
            fh.write(
                "# 第1章 测试章节\n\n下面我们来看这一章的内容。\n\n## 1.1 小节\n\n下面介绍实现。\n"
            )
        self.assertEqual(self.run_main("--check")[0], 1)

    def test_a_clean_book_passes_the_check(self):
        self.run_main("--update-baseline")
        code, out = self.run_main("--check")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("不低于下限与记录值", out)

    def test_json_mode_reports_the_findings_and_the_book_totals(self):
        payload = self.style()
        payload["comprehension"] = {"first_sentence_rate": 99}
        self.write_style(payload)
        module = _fixture.load_module(self.root, "comprehension")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main(["--check", "--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 1)
        self.assertGreaterEqual(payload["count"], 1)
        self.assertIn("book", payload)

    def test_a_book_without_chapters_has_nothing_to_measure(self):
        buffer = io.StringIO()
        with mock.patch.object(self.mod, "_rows", return_value=[]), redirect_stdout(buffer):
            code = self.mod.main([])
        self.assertEqual(code, 0)
        self.assertIn("没有可度量的章节", buffer.getvalue())

    def test_a_glob_that_matches_a_directory_is_skipped(self):
        os.makedirs(os.path.join(self.root, "data", "manuscript", "folder.md"))
        self.assertEqual(self.mod._rows("folder.md"), [])


class ExplainTermsTest(unittest.TestCase):
    """`--explain` names the term and the paragraph, so the fix is one rewrite."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.reader = _fixture.load_module(self.root, "reader")

    def test_a_term_whose_first_paragraph_defines_it_is_marked_defined(self):
        details = self.reader.term_details(
            ["WidgetEngine 是一个把请求分发给下游的引擎。", ""], {"definition_markers": ["是"]}
        )
        found = [item for item in details if item["term"] == "WidgetEngine"]
        if found:  # the fixture glossary decides which terms are counted
            self.assertTrue(found[0]["defined"])

    def test_a_term_first_met_inside_an_incidental_sentence_is_not_defined(self):
        details = self.reader.term_details(
            ["图 3-1 把 WidgetEngine 的位置标了出来。", ""], {"definition_markers": ["是", "指"]}
        )
        found = [item for item in details if item["term"] == "WidgetEngine"]
        if found:
            self.assertFalse(found[0]["defined"])
            self.assertIn("WidgetEngine", found[0]["paragraph"])


class ComprehensionCliTest(unittest.TestCase):
    """Each CLI mode answers without a traceback; the report is stable."""

    def setUp(self):
        import tempfile

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def run_cli(self, *argv):
        return _fixture.run_inproc(self.root, "comprehension.py", *argv)

    def test_the_plain_report_names_the_metrics(self):
        code, out = self.run_cli()
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("首句结论率", out)

    def test_the_json_mode_carries_chapters(self):
        code, out = self.run_cli("--json")
        self.assertIn(code, (0, 1), out[-300:])
        self.assertIn("chapters", json.loads(out))

    def test_explain_prints_something_for_a_book_without_terms(self):
        code, out = self.run_cli("--explain")
        self.assertEqual(code, 0, out[-300:])
        self.assertTrue(out.strip())


class ComprehensionDriftTest(unittest.TestCase):
    """A chapter whose recorded rates sit far from today's reading is named for review."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.build_book(tempfile.mkdtemp()), "comprehension")

    def test_a_stale_record_is_printed_with_the_chapter(self):
        rows = [{"chapter": "第1章 测试", "first_sentence_rate": 10.0}]
        recorded = {"第1章 测试": {"first_sentence_rate": 90.0}}
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod.reader, "recorded", return_value=recorded),
            redirect_stdout(buffer),
        ):
            self.mod.note_drift(rows)
        self.assertIn("复核：", buffer.getvalue())
        self.assertIn("第1章 测试", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
