#!/usr/bin/env python3
"""图体空壳判据：围栏画的是图，还是只有模板的框。

两条判据各有自己的用例：书声明的模板句命中即判（`template`），以及不靠任何配置的结构
判据（`no-content`）。结构判据的负例是这本书里真实出现过的几种形状——画了表、画了树、
标签挂在框外、框画好却一个字没写、只有一条横线的碎片——它们都不是空壳。

存量按文件记账，只许降：记过账之后同文件再多一块即判红，`--update-baseline` 也拒绝重记。
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

# 模板句是书的配置，不是工具链的知识：夹具用一个中性的说法，真实书自己声明。
PHRASE = "速览框"
DECLARED = _fixture.BOOK_TOML + f'\n[figures]\ntemplate_phrases = ["{PHRASE}"]\n'

HEADING = "### 1.1 示例小节\n"

# 空壳：框、箭头、标签都在，标签只是模板给框起的名。
SHELL = (
    HEADING
    + "\n```text\n<!-- 围栏 ch1:1-1 -->\n"
    + PHRASE
    + "：1.1 示例小节\n"
    + "\n"
    + "  ┌────────────┐\n"
    + "  │ 目标       │\n"
    + "  └─────┬──────┘\n"
    + "        │ 用途\n"
    + "        ▼\n"
    + "  ┌────────────┐\n"
    + "  │ 结论       │\n"
    + "  └────────────┘\n"
    + "```\n"
)

# 同一个空壳多画一块框：存量上涨的用例把它写进来。
SHELL_TWICE = SHELL + SHELL.replace("1-1", "1-2")

# 真图：画的框里写着源里的名字。
NAMED = (
    HEADING
    + "\n```text\n<!-- 围栏 ch1:1-1 -->\n"
    + "  ┌────────────┐\n"
    + "  │ Widget.run │\n"
    + "  └────────────┘\n"
    + "```\n"
)

# 真图：表（列分隔交汇）。
TABLE = (
    HEADING
    + "\n```text\n<!-- 围栏 ch1:1-1 -->\n"
    + "  ┌──────┬──────┐\n"
    + "  │ 名称 │ 取值 │\n"
    + "  ├──────┼──────┤\n"
    + "  │ 甲   │ 乙   │\n"
    + "  └──────┴──────┘\n"
    + "```\n"
)

# 真图：标签挂在框外，是一条标签链而不是模板的框。
CHAIN = (
    HEADING
    + "\n```text\n<!-- 围栏 ch1:1-1 -->\n"
    + "  ┌────────────┐\n"
    + "  │ 目标       │\n"
    + "  └────────────┘\n"
    + "词法分析\n"
    + "```\n"
)

# 碎片：画了框却一个字没写，或只画了一条横线。它们不是模板，是坏掉的图。
BLANK_BOX = (
    HEADING
    + "\n```text\n<!-- 围栏 ch1:1-1 -->\n"
    + "  ┌────────────┐\n"
    + "  │            │\n"
    + "  └────────────┘\n"
    + "```\n"
)
RULE_ONLY = HEADING + "\n```text\n<!-- 围栏 ch1:1-1 -->\n───────\n```\n"


def run_gate(module) -> tuple[int, str]:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = module.main([])
    return code, buffer.getvalue()


class _PlaceholderCase(unittest.TestCase):
    """A fixture book, an optional `[figures] template_phrases`, one chapter file."""

    declares = True

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        extra = {"data/book/book.toml": DECLARED} if self.declares else None
        self.root = _fixture.build_book(self.tmp.name, extra=extra)
        self.mod = _fixture.load_module(self.root, "placeholders")
        self.path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def write(self, text: str) -> None:
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def baseline(self) -> dict:
        with open(
            os.path.join(self.root, "data", "baselines", "placeholders.json"), encoding="utf-8"
        ) as handle:
            return json.load(handle)


class TestDeclaredTemplate(_PlaceholderCase):
    def test_the_declared_phrase_makes_a_fence_a_placeholder(self):
        self.write(SHELL)
        self.mod.main(["--update-baseline"])
        found = self.mod.scan()
        self.assertEqual([item.why for item in found], ["template"])
        self.assertEqual(found[0].ident, "1-1")

    def test_the_baseline_records_counts_per_manuscript_file(self):
        self.write(SHELL)
        self.mod.main(["--update-baseline"])
        payload = self.baseline()
        self.assertEqual(payload["kind"], "counts")
        self.assertEqual(payload["gate"], "placeholders")
        self.assertEqual(payload["files"], {"ch1-test.md": 1})

    def test_one_more_shell_in_a_recorded_file_fails(self):
        self.write(SHELL)
        self.mod.main(["--update-baseline"])
        self.assertEqual(run_gate(self.mod)[0], 0)
        self.write(SHELL_TWICE)
        code, out = run_gate(self.mod)
        self.assertEqual(code, 1)
        self.assertIn("ch1-test.md", out)

    def test_recording_a_grown_stock_is_refused(self):
        self.write(SHELL)
        self.mod.main(["--update-baseline"])
        self.write(SHELL_TWICE)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(["--update-baseline"])
        self.assertEqual(code, 1)
        self.assertIn("拒绝重记", buffer.getvalue())
        self.assertEqual(self.baseline()["files"], {"ch1-test.md": 1})

    def test_a_shrunk_stock_passes_and_is_reported(self):
        self.write(SHELL_TWICE)
        self.mod.main(["--update-baseline"])
        self.write(SHELL)
        code, out = run_gate(self.mod)
        self.assertEqual(code, 0)
        self.assertIn("已下降", out)

    def test_the_reading_is_printed_before_any_baseline_exists(self):
        self.write(SHELL)
        code, out = run_gate(self.mod)
        self.assertEqual(code, 0)
        self.assertIn("尚无基线", out)

    def test_json_lists_the_findings_and_the_recorded_stock(self):
        self.write(SHELL)
        self.mod.main(["--update-baseline"])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(["--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["files"]["ch1-test.md"], 1)
        self.assertEqual(payload["findings"][0]["file"], "ch1-test.md")
        self.assertEqual(payload["over"], [])


class TestStructuralCriterion(_PlaceholderCase):
    """No `[figures]` table anywhere: the structural test alone has to answer."""

    declares = False

    def reasons(self, text: str) -> list[str]:
        self.write(text)
        return [item.why for item in self.mod.scan()]

    def test_a_shell_is_found_without_a_declared_phrase(self):
        self.assertEqual(self.reasons(SHELL), ["no-content"])

    def test_a_drawing_that_names_the_source_is_not_a_shell(self):
        self.assertEqual(self.reasons(NAMED), [])

    def test_a_table_is_not_a_shell(self):
        self.assertEqual(self.reasons(TABLE), [])

    def test_labels_outside_the_boxes_are_a_chain_not_a_shell(self):
        self.assertEqual(self.reasons(CHAIN), [])

    def test_boxes_left_blank_belong_to_a_broken_figure_not_a_template(self):
        self.assertEqual(self.reasons(BLANK_BOX), [])

    def test_a_rule_on_its_own_is_not_a_box(self):
        self.assertEqual(self.reasons(RULE_ONLY), [])

    def test_a_column_of_boxes_without_arrows_is_not_a_chain(self):
        columns = (
            HEADING + "\n```text\n<!-- 围栏 ch1:1-1 -->\n" + "  │ 目标 │    │ 结论 │\n" + "```\n"
        )
        self.assertEqual(self.reasons(columns), [])

    def test_the_coordinate_test_survives_the_digit_removal(self):
        with_coordinate = SHELL.replace(
            "  │ 目标       │\n", "  │ 目标       │ Widget.java:12-20\n"
        )
        self.assertEqual(self.reasons(with_coordinate), [])

    def test_an_unclosed_fence_is_not_a_fence_to_judge(self):
        self.assertEqual(self.reasons(HEADING + "\n```text\n  │ 目标 │\n"), [])


if __name__ == "__main__":
    unittest.main()
