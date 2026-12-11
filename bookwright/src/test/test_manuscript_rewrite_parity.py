#!/usr/bin/env python3
"""One fixture, two readers: `rewrite.py --check` and the gate it precedes.

The four judgments the rewrite command shares with a gate — which lines of a chapter are
prose, what a reference form is, which phrases the book's template drew, what shape a
caption has — belong to one rule each in `lib` (`manuscript` may not import `audit`), and
two readers of one rule have to give one answer. `test_manuscript_rewrite.py` already
holds two of the four against the gate: the reference form in
`BareRefsTest.test_the_command_and_the_gate_read_the_same_variants` and the template
phrase in `PlaceholdersTest.test_every_located_fence_is_one_the_gate_also_judges`.

The cases here are the ones left. None of them restates a rule: each asks the rewrite
module and the gate module the same question about the same fixture book and holds the two
answers equal, so a reader of the rule that drifts is the only way these can fail.
"""

from __future__ import annotations

import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

# The four shape rules a caption's title is judged by — the length band, the vague trailing
# noun and the leading verb. Two further readings of a caption line stay outside this
# comparison: the gate's `TOPIC` (a caption that says nothing its own section does) is about
# meaning and cannot be derived from a statement row, and the line's tail is compared on its
# own below, where the gate takes it before any of these four.
SHAPE_KINDS = frozenset({"TOO_SHORT", "TOO_LONG", "VAGUE", "NO_VERB"})

# One chapter that puts every line kind next to the others: a reference the manuscript's
# own wrap broke in two, a caption, a picture line, a paragraph carrying two variants, and
# a fence whose body reads like prose but is a drawing.
PROSE_CHAPTER = """# 第1章 测试章节

## 1.1 小节

### 1.1.1 小节

如图 1-9
所示，读路径与写路径分开。

**图 1-9: 展示两条路径的分界**

![图 1-9: 展示两条路径的分界](assets/fig-1-9.svg)

正文提到（图 1-1）的写法，这里引用图 1-2。

```text
<!-- 围栏 ch1:1-1 -->
如图 1-3 所示
```

## 1.9 本章小结

小结。
"""

# One caption the gate accepts and one for each shape rule it can report, every one of them
# over a fence that names what it draws — so the command has a row to derive from and the
# comparison is about the shape, not about a missing declaration.
LONG_TITLE = "展示读路径与写路径在同一段里共用同一个缓冲区以及提交时才替换根引用的整个过程"
CAPTION_CHAPTER = f"""# 第1章 测试章节

## 1.1 小节

### 1.1.1 小节

**图 1-1: 展示两个组件的对照**

```text
<!-- 围栏 ch1:1-1 -->
<!-- 示意：两个组件的对照 -->
┌──┐
└──┘
```

**图 1-2: 两个组件的对照**

```text
<!-- 围栏 ch1:1-2 -->
<!-- 示意：两个组件的对照 -->
┌──┐
└──┘
```

**图 1-3: 展示比**

```text
<!-- 围栏 ch1:1-3 -->
<!-- 示意：两个组件 -->
┌──┐
└──┘
```

**图 1-4: {LONG_TITLE}**

```text
<!-- 围栏 ch1:1-4 -->
<!-- 示意：两条路径共用一个缓冲区 -->
┌──┐
└──┘
```

**图 1-5: 展示页面架构**

```text
<!-- 围栏 ch1:1-5 -->
<!-- 示意：页面架构 -->
┌──┐
└──┘
```
"""

# Two caption lines the gate reports for the tail rather than for the title: one carries prose
# after its closing bold, one carries a source coordinate in a parenthetical. Both have a
# statement row under them, so the command has a caption to propose and the comparison is
# about the tail rather than about a missing declaration.
TAIL_CHAPTER = """# 第1章 测试章节

## 1.1 小节

### 1.1.1 小节

**图 1-4: 展示两个组件的对照**后面还有正文

```text
<!-- 围栏 ch1:1-4 -->
<!-- 示意：两个组件的对照 -->
┌──┐
└──┘
```

**图 1-5: 展示甲**（见 org/h2/X.java:10-20）

```text
<!-- 围栏 ch1:1-5 -->
<!-- 示意：两个组件的对照 -->
┌──┐
└──┘
```
"""


class ParityCase(unittest.TestCase):
    """A fixture book, the command loaded against it, and the gates it expects to meet."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.command = _fixture.load_module(self.root, "rewrite")

    def write_chapter(self, text: str) -> str:
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def gate(self, name: str):
        return _fixture.load_module(self.root, name)


class ProseBlocksTest(ParityCase):
    """Which lines of a chapter are prose: the reading the reference form rests on."""

    def test_the_command_and_the_gate_break_a_chapter_into_the_same_paragraphs(self):
        path = self.write_chapter(PROSE_CHAPTER)
        with open(path, encoding="utf-8") as handle:
            lines = handle.readlines()
        contract = self.gate("content_contract")
        self.assertEqual(
            self.command.prose_blocks(lines),
            contract.prose_paragraphs(path),
        )

        blocks = self.command.prose_blocks(lines)
        blocks_text = "\n".join(text for _first, text in blocks)
        self.assertEqual(len(blocks), 3)
        # The wrap is not a paragraph break: the reference the manuscript split in two is
        # one phrase to both readers, which is the whole reason neither judges per line.
        self.assertIn("如图 1-9\n所示，读路径与写路径分开。", blocks_text)
        for not_prose in ("**图 1-9", "![", "围栏 ch1:1-1", "### "):
            with self.subTest(line=not_prose):
                self.assertNotIn(not_prose, blocks_text)


class CaptionShapeTest(ParityCase):
    """A caption's shape: the four rules a derived caption has to satisfy."""

    def test_a_caption_is_judged_the_same_way_by_the_command_and_the_gate(self):
        path = self.write_chapter(CAPTION_CHAPTER)
        gate = self.gate("captions")
        threshold = gate.thresholds()["normal"]
        reported = {
            violation.line: violation.kind
            for violation in gate.scan(threshold)
            if os.path.basename(violation.file) == "ch1-test.md" and violation.kind in SHAPE_KINDS
        }
        with open(path, encoding="utf-8") as handle:
            lines = handle.readlines()
        findings = self.command.caption_findings(lines, "ch1-test.md")

        # The same captions, from the same chapter: a command that touched one the gate
        # accepts, or left one it reports, has read the shape its own way.
        self.assertTrue(reported)
        self.assertEqual({finding.line for finding in findings}, set(reported))

        # And the same kind for the same title, one title at a time: the five captions
        # above, read by the rule itself rather than through a whole-chapter scan.
        for title in (
            "两个组件的对照",
            "展示比",
            "展示页面架构",
            LONG_TITLE,
            "展示两个组件的对照",
        ):
            with self.subTest(title=title):
                kind, _hint = gate._classify(title, threshold)
                self.assertEqual(self.command.caption_problem(title), kind or "")


class CaptionTailTest(ParityCase):
    """The line's tail: prose after the closing bold, and the parenthetical that is not."""

    def read_pair(self, text: str) -> tuple[dict[int, str], dict, list[str]]:
        """The chapter written, then (`{line: kind}` from the gate, `{line: finding}`, lines)."""
        path = self.write_chapter(text)
        gate = self.gate("captions")
        reported = {
            violation.line: violation.kind
            for violation in gate.scan(gate.thresholds()["normal"])
            if os.path.basename(violation.file) == "ch1-test.md" and violation.kind != "TOPIC"
        }
        with open(path, encoding="utf-8") as handle:
            lines = handle.readlines()
        findings = {
            finding.line: finding for finding in self.command.caption_findings(lines, "ch1-test.md")
        }
        return reported, findings, lines

    @staticmethod
    def line_of(lines: list[str], caption: str) -> int:
        """The 1-based line a caption stands on, so a case names the line it means."""
        return lines.index(caption + "\n") + 1

    def test_prose_after_the_closing_bold_is_the_same_finding_on_both_readers(self):
        caption = "**图 1-4: 展示两个组件的对照**后面还有正文"
        reported, findings, lines = self.read_pair(TAIL_CHAPTER)
        line = self.line_of(lines, caption)
        # The gate reads the tail before the shape rules, and this title passes them: a reader
        # that only asked the title would call the line good and rewrite nothing.
        self.assertEqual(reported[line], "TRAILING")
        self.assertEqual(findings[line].reason, self.command.TRAILING)
        self.assertFalse(findings[line].writable)

    def test_a_parenthetical_after_the_closing_bold_leaves_the_title_to_the_gate(self):
        caption = "**图 1-5: 展示甲**（见 org/h2/X.java:10-20）"
        reported, findings, lines = self.read_pair(TAIL_CHAPTER)
        line = self.line_of(lines, caption)
        # `（见 …）` is part of the caption, so the gate judges the title — too short — and the
        # command proposes the row's caption instead of calling the line trailing.
        self.assertEqual(reported[line], "TOO_SHORT")
        self.assertNotEqual(findings[line].reason, self.command.TRAILING)
        self.assertTrue(findings[line].writable)


if __name__ == "__main__":
    unittest.main()
