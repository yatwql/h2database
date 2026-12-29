#!/usr/bin/env python3
"""写前校验：四个形状在落盘之前问一次，与门禁给出同一个答案。

每个形状都有「拒绝」与「放行」两向用例：写不进去的是形状，写进去的是内容。另有四组比对
——同一份文本，`lib/write_checks` 拒绝的行号必须就是门禁报红的行号。这条比对比任何单侧
用例都重要：写前校验与事后判红一旦给出两个答案，就等于这套工具链又长出了两套判据。
"""

from __future__ import annotations

import importlib
import json
import os
import tempfile
import unittest
from pathlib import Path

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

write_checks = importlib.import_module("lib.write_checks")
_captions = importlib.import_module("captions")
_style_rules = importlib.import_module("style_rules")


def manuscript(*figures: tuple[str, str]) -> str:
    """One file: (caption, drawing) pairs, in order — the shape `figures` are written in."""
    parts = ["# 第一章", ""]
    for number, (caption, drawing) in enumerate(figures, start=1):
        parts += [f"**图 1-{number}: {caption}**", "", "```text", drawing, "```", ""]
    return "\n".join(parts)


# 框、箭头、标签都在，标签只是模板给框起的名：结构判据说它是空壳。
SHELL = """### 1.1 示例小节

```text
<!-- 围栏 ch1:1-1 -->
  ┌────────────┐
  │ 目标       │
  └─────┬──────┘
        │ 用途
        ▼
  ┌────────────┐
  │ 结论       │
  └────────────┘
```
"""

# 同一个形状，框里写的是源里的名字：真图，不是空壳。
NAMED = """### 1.1 示例小节

```text
<!-- 围栏 ch1:1-1 -->
  ┌────────────┐
  │ Widget.run │
  └────────────┘
```
"""


def table(rows: int) -> str:
    """One Markdown table with `rows` body rows under a two-line header."""
    body = ["| 键 | 值 |", "| --- | --- |"]
    body += [f"| k{index} | v{index} |" for index in range(rows)]
    return "# 第一章\n\n" + "\n".join(body) + "\n"


class RegistryTest(unittest.TestCase):
    def test_the_four_shapes_are_registered_by_name(self):
        self.assertEqual(
            sorted(write_checks.SHAPES),
            [
                "adjacent-punctuation",
                "caption-topic",
                "placeholder-fence",
                "table-overrun",
            ],
        )

    def test_a_check_is_a_name_and_a_predicate(self):
        for check in write_checks.SHAPES.values():
            name, judge = check
            self.assertTrue(name)
            self.assertTrue(callable(judge))

    def test_an_unknown_name_is_refused_rather_than_ignored(self):
        with self.assertRaises(KeyError) as caught:
            write_checks.resolve(["no-such-shape"])
        self.assertIn("no-such-shape", str(caught.exception))


class WriteCheckedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "ch1.md")

    def test_a_clean_text_is_written(self):
        text = "# 第一章\n\n正文一段，没有形状问题。\n"
        self.assertEqual(write_checks.write_checked(self.path, text), [])
        with open(self.path, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), text)

    def test_a_refused_text_leaves_the_file_as_it_was(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("# 第一章\n\n原来的正文。\n")
        refusals = write_checks.write_prose(self.path, "# 第一章\n\n他按下开关：。\n")
        self.assertEqual([r.check for r in refusals], ["adjacent-punctuation"])
        self.assertEqual(refusals[0].line, 3)
        with open(self.path, encoding="utf-8") as fh:
            self.assertIn("原来的正文", fh.read())

    def test_only_the_requested_shapes_run(self):
        text = "# 第一章\n\n他按下开关：。\n"
        self.assertEqual(write_checks.write_checked(self.path, text, ("table-overrun",)), [])
        self.assertTrue(write_checks.write_checked(self.path, text, ("adjacent-punctuation",)))


class ShapeTest(unittest.TestCase):
    """Each shape: what it refuses, and what it must let through."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "ch1.md")

    def test_two_sentence_marks_in_a_row_are_refused(self):
        refusals = write_checks.write_prose(self.path, "# 第一章\n\n先切分句子：。再补一句。\n")
        self.assertEqual(len(refusals), 1)
        self.assertEqual(refusals[0].line, 3)

    def test_a_single_sentence_mark_is_written(self):
        self.assertEqual(
            write_checks.write_prose(self.path, "# 第一章\n\n先切分句子。再补一句。\n"), []
        )

    def test_an_overlong_table_is_refused(self):
        self.assertEqual(len(write_checks.overlong_tables(table(4), budget=3)), 1)
        self.assertEqual(write_checks.overlong_tables(table(3), budget=3), [])

    def test_a_caption_that_fits_the_neighbour_is_refused(self):
        text = manuscript(
            ("锁竞争与退避的次序", "锁竞争与退避的次序"),
            ("锁竞争与退避的次序", "空闲页回收与磁盘刷写"),
        )
        refusals = write_checks.write_caption_block(self.path, text)
        self.assertEqual(len(refusals), 1)
        self.assertEqual(refusals[0].check, "caption-topic")

    def test_a_caption_its_own_drawing_echoes_is_written(self):
        text = manuscript(("页面分裂时的键提升", "分裂把中间键提升到父页\n兄弟页同步更新"))
        self.assertEqual(write_checks.write_caption_block(self.path, text), [])

    def test_a_template_fence_is_refused(self):
        refusals = write_checks.write_drawing(self.path, "# 第一章\n\n" + SHELL)
        self.assertEqual([r.check for r in refusals], ["placeholder-fence"])
        self.assertEqual(refusals[0].line, 5)

    def test_a_fence_that_names_the_source_is_written(self):
        self.assertEqual(write_checks.write_drawing(self.path, "# 第一章\n\n" + NAMED), [])


class GateAgreementTest(unittest.TestCase):
    """The write side and the gate must read the same text the same way."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "ch1.md")

    def write(self, text: str) -> str:
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return text

    def test_punctuation_and_style_rules_report_the_same_line(self):
        text = self.write("# 第一章\n\n先切分句子：。再补一句。\n")
        ours = write_checks.adjacent_punctuation(text, self.path)
        theirs = [f for f in _style_rules.check_file(self.path) if f["kind"] == "PUNCT"]
        self.assertEqual([f.line for f in ours], [f["line"] for f in theirs])

    def test_caption_topic_and_captions_report_the_same_figure(self):
        text = self.write(
            manuscript(
                ("锁竞争与退避的次序", "锁竞争与退避的次序"),
                ("锁竞争与退避的次序", "空闲页回收与磁盘刷写"),
            )
        )
        ours = write_checks.caption_topic(text, self.path)
        theirs = _captions.topic_violations(self.path, text.splitlines())
        self.assertEqual([f.line for f in ours], [v.line for v in theirs])
        self.assertEqual(len(ours), 1)

    def test_placeholder_and_the_gate_report_the_same_fence(self):
        root = _fixture.build_book(
            os.path.join(self.tmp.name, "book"),
            extra={"data/manuscript/ch1-test.md": "# 第一章\n\n" + SHELL},
        )
        chapter = os.path.join(root, "data", "manuscript", "ch1-test.md")
        _fixture.refresh_config(root)
        gate = _fixture.load_module(root, "placeholders")
        text = Path(chapter).read_text(encoding="utf-8")
        ours = write_checks.placeholder_fence(text, chapter)
        theirs = gate.scan()
        self.assertEqual([f.line for f in ours], [item.line for item in theirs])
        self.assertEqual(len(ours), 1)

    def test_table_overrun_and_book_quality_read_the_same_number(self):
        style = dict(_fixture.STYLE_JSON)
        style["quality"] = {**style["quality"], "max_table_rows": 3}
        root = _fixture.build_book(
            os.path.join(self.tmp.name, "book"),
            extra={
                "data/config/style.json": json.dumps(style, ensure_ascii=False),
                "data/manuscript/ch1-test.md": table(4),
            },
        )
        chapter = os.path.join(root, "data", "manuscript", "ch1-test.md")
        _fixture.refresh_config(root)
        gate = _fixture.load_module(root, "book_quality")
        text = Path(chapter).read_text(encoding="utf-8")
        ours = write_checks.table_overrun(text, chapter)
        self.assertEqual(len(ours), 1)
        self.assertIn("4 body rows", ours[0].message)
        self.assertEqual(write_checks.table_row_budget(), 3)
        measured = gate.measure()["per_file"]["ch1-test.md"]["max_table_rows"]
        self.assertEqual(measured, 4)
        self.assertTrue(any("table_rows" in problem for problem in gate.failures(gate.measure())))


class CoreMethodDemandTest(unittest.TestCase):
    def test_type_without_verb_named_method_is_still_required(self):
        packages = {
            "demo": {
                "lines": 80,
                "files": 1,
                "key_classes": [
                    {
                        "name": "Widget",
                        "kind": "type",
                        "lines": 50,
                        "rel": "widget.go",
                        "line": 1,
                        "api": ["render"],
                        "api_lines": {"render": 5},
                    }
                ],
                "paths": [],
            }
        }
        self.assertIn("render", write_checks.core_method_demand(packages))

    def test_demand_and_mechanism_depth_use_the_same_required_set(self):
        packages = {
            "demo": {
                "lines": 80,
                "files": 1,
                "key_classes": [
                    {
                        "name": "Ledger",
                        "kind": "type",
                        "lines": 50,
                        "rel": "ledger.go",
                        "line": 1,
                        "api": ["Commit"],
                        "api_lines": {"Commit": 5},
                    }
                ],
                "paths": [],
            }
        }
        required = write_checks.core_method_demand(packages)
        covered, total, _missing = write_checks.mechanism_depth(
            "Commit 先写入 `tx.meta` = nil，再在 `err != nil` 时回滚。", required
        )
        self.assertEqual((covered, total), (1, 1))
        vague, _total, _methods = write_checks.mechanism_depth(
            "Commit 状态 分支 步骤 提交。", required
        )
        self.assertEqual(vague, 0)
        details = write_checks.mechanism_depth_details(
            "Commit 条件 `err != nil` 成立时回滚，随后写入 `tx.meta` = nil。", required
        )
        self.assertEqual(details["state"], ["Commit"])
        self.assertEqual(details["branch"], ["Commit"])
        self.assertEqual(details["step"], ["Commit"])
        entry_covered, entry_total = write_checks.mechanism_entry_coverage(
            "| 表格 | Commit |\n\nCommit 先写入 `tx.meta` = nil，再在条件 `err != nil` 时回滚。",
            ["Commit"],
        )
        self.assertEqual((entry_covered, entry_total), (1, 1))
        table_only = write_checks.mechanism_entry_coverage("| 表格 | Commit |\n", ["Commit"])
        self.assertEqual(table_only, (0, 1))

    def test_no_main_method_needs_one_concrete_dimension_not_cue_words(self):
        required = ["Len"]
        covered, total, _missing = write_checks.mechanism_depth(
            "`nodes.Len` 无主干调用；步骤 1 返回 `len(s)`。", required
        )
        self.assertEqual((covered, total), (1, 1))
        vague, _total, _methods = write_checks.mechanism_depth("`nodes.Len` 无主干调用。", required)
        self.assertEqual(vague, 0)


if __name__ == "__main__":
    unittest.main()
