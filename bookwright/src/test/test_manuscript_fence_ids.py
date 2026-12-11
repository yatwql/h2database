#!/usr/bin/env python3
"""The stable id every `text` fence carries: written, verified, renumbered, moved.

A fence's offset is not its identity, and a refactor that names fences by line numbers
breaks on its own third anchor. `lib/fenceids.py` derives an id instead — the figure
number when a caption owns the fence, a content handle when nothing does — and the cases
here are about the four ways it is used: stamp, check, follow a renumbering, and move a
block by id.

Whether *this* book's fences are stamped is a content question, answered by the
`fence_ids` step each time the gates run.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from lib import _mdutil, fenceids, figurenumbers  # noqa: E402

CHAPTER = "ch1"

# Two captioned drawings and one that nothing names: the three shapes an id is derived
# from, in the order the chapter reads them.
CHAPTER_TEXT = """# 第1章 测试

**图 1-1: 甲的流程**

```text
┌─────┐
│ run() │
└─────┘
```

**图 1-2: 乙的流程**

```text
┌──────┐
│ stop() │
└──────┘
```

```text
┌───────┐
│ open() │
└───────┘
```
"""


def _stamped(text: str = CHAPTER_TEXT) -> str:
    text, _count = fenceids.stamp(text, CHAPTER)
    return text


def _problems(text: str) -> list[dict]:
    """`problems()` reads files, so a case writes its text where the gate would."""
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, "ch1-test.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return fenceids.problems([path])


def _kinds(problems: list[dict]) -> list[str]:
    return [item["kind"] for item in problems]


class StampTest(unittest.TestCase):
    """One row per fence, the row it should carry, and a second run that does nothing."""

    def test_every_fence_carries_exactly_one_id(self):
        text = _stamped()
        marks = [line for line in text.split("\n") if _mdutil.carries_fence_mark(line)]
        self.assertEqual(len(marks), 3)
        self.assertEqual(_problems(text), [])

    def test_a_second_stamp_is_a_no_op(self):
        text = _stamped()
        again, changed = fenceids.stamp(text, CHAPTER)
        self.assertEqual(changed, 0)
        self.assertEqual(again, text)

    def test_a_captioned_fence_is_named_by_its_figure_number(self):
        text = _stamped()
        self.assertIn(_mdutil.fence_mark(CHAPTER, "1-1"), text)
        self.assertIn(_mdutil.fence_mark(CHAPTER, "1-2"), text)

    def test_an_uncaptioned_fence_is_named_by_its_content(self):
        # the slug follows the drawing, so rewriting the drawing renames it rather than
        # leaving an id that names nothing
        text = _stamped()
        before = [line for line in text.split("\n") if _mdutil.carries_fence_mark(line)][-1]
        edited = text.replace("│ open() │", "│ close() │")
        after, changed = fenceids.stamp(edited, CHAPTER)
        new = [line for line in after.split("\n") if _mdutil.carries_fence_mark(line)][-1]
        self.assertEqual(changed, 1)
        self.assertNotEqual(before, new)


class ProblemsTest(unittest.TestCase):
    """What `--check` reads: missing, stale, and two fences answering one id."""

    def _problems(self, text: str) -> list[dict]:
        return _problems(text)

    def _missing_row(self) -> str:
        lines = _stamped().split("\n")
        at = next(i for i, line in enumerate(lines) if _mdutil.carries_fence_mark(line))
        del lines[at]
        return "\n".join(lines)

    def test_a_fence_without_a_row_is_missing(self):
        self.assertEqual(_kinds(self._problems(self._missing_row())), ["MISSING"])

    def test_an_id_that_no_longer_matches_its_caption_is_stale(self):
        text = _stamped().replace("**图 1-1: 甲的流程**", "**图 1-5: 甲的流程**")
        self.assertIn("MISMATCH", _kinds(self._problems(text)))

    def test_two_fences_answering_one_id_are_both_reported(self):
        # copying one fence's row into another makes the id name neither of them
        lines = _stamped().split("\n")
        marks = [i for i, line in enumerate(lines) if _mdutil.carries_fence_mark(line)]
        lines.insert(marks[1] + 2, lines[marks[0]])
        found = self._problems("\n".join(lines))
        self.assertIn("DUPLICATE_ID", _kinds(found))

    def test_two_identical_uncaptioned_drawings_get_ordinals(self):
        # the same drawing twice is interchangeable, and an ordinal is the only honest
        # distinction between them; without it the chapter's ids would collide
        body = "```text\n┌───┐\n│ a() │\n└───┘\n```\n"
        text, _changed = fenceids.stamp(f"# 第1章 测试\n\n{body}\n{body}", CHAPTER)
        marks = [line.strip() for line in text.split("\n") if _mdutil.carries_fence_mark(line)]
        self.assertEqual(len(marks), 2)
        self.assertTrue(marks[0].endswith("-1 -->"), marks)
        self.assertTrue(marks[1].endswith("-2 -->"), marks)


class RenumberTest(unittest.TestCase):
    """A figure id is the figure number, so renumbering has to take the row with it."""

    def test_renumbering_a_caption_renumbers_its_fence_id(self):
        text = _stamped()
        rewritten, counts = figurenumbers.rewrite(text, {(1, 1): 9, (1, 2): 2})
        self.assertEqual(counts["marks"], 1)
        self.assertIn(_mdutil.fence_mark(CHAPTER, "1-9"), rewritten)
        self.assertNotIn(_mdutil.fence_mark(CHAPTER, "1-1"), rewritten)


class MoveTest(unittest.TestCase):
    """A move names two ids, and refuses anything that would change what exists."""

    def _ids(self, text: str) -> list[str]:
        return [fenceids.ident(block) for block in fenceids.fences(text.split("\n"))]

    def test_a_move_names_a_block_and_its_new_neighbour(self):
        text = _stamped()
        self.assertEqual(self._ids(text)[:2], ["1-1", "1-2"])
        moved, problem = fenceids.move(text, CHAPTER, "1-2", "1-1", before=True)
        self.assertEqual(problem, "")
        self.assertEqual(self._ids(moved)[:2], ["1-2", "1-1"])

    def test_a_captioned_block_takes_its_caption_with_it(self):
        # moving the drawing alone would print its title over the previous figure
        moved, problem = fenceids.move(_stamped(), CHAPTER, "1-2", "1-1", before=True)
        self.assertEqual(problem, "")
        self.assertLess(moved.index("**图 1-2"), moved.index("**图 1-1"))

    def test_an_unknown_id_names_no_move(self):
        _moved, problem = fenceids.move(_stamped(), CHAPTER, "9-9", "1-1")
        self.assertIn("没有 id 为 9-9", problem)

    def test_a_move_that_would_drop_an_id_is_refused(self):
        text = _stamped()
        moved, problem = fenceids.move(text, CHAPTER, "1-1", "1-1")
        self.assertEqual(moved, text)
        self.assertIn("同一块围栏", problem)


class CommandTest(unittest.TestCase):
    """The CLI reads the book's chapter list, so a fixture book is what it runs on."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "fence_ids")
        self.path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def test_a_stamped_chapter_passes_the_check(self):
        self.mod.write("ch1-test.md")
        code, report = self.mod.check("ch1-test.md")
        self.assertEqual(code, 0, report)

    def test_an_unstamped_chapter_fails_the_check(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(CHAPTER_TEXT)
        code, report = self.mod.check("ch1-test.md")
        self.assertEqual(code, 1)
        self.assertEqual(len(report["problems"]), 3)


if __name__ == "__main__":
    unittest.main()
