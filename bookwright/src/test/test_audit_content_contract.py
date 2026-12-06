#!/usr/bin/env python3
"""The manuscript-contract checker, tested on fixture manuscripts.

This is a test of the *tool*, not of this book: whether 图 7-7 carries the right
drawing is a question about the manuscript, and the answer belongs to the content
gates (`make.py check --only content_contract`, surfaced in the quality screen) — a
unit suite that asserted on this book's numbering would go red for a reason that has
nothing to do with the toolchain.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

FIGURE = "**图 {chapter}-{number}: {title}**\n\n```text\n{body}\n```\n\n"
PROSE = "如图 {chapter}-{number} 所示，这里解释一下。\n\n"


class ContractTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.config = _fixture.load_module(self.root, "_config")
        self.mod = _fixture.load_module(self.root, "content_contract")
        self.manuscript = os.path.join(self.root, "data", "manuscript")
        # the fixture's own chapter list decides what the checker reads
        self.chapter = [path for path in self.config.chapter_files() if "ch1" in path][0]

    def write(self, name: str, body: str) -> None:
        with open(os.path.join(self.manuscript, name), "w", encoding="utf-8") as handle:
            handle.write(body)

    def figure(self, chapter: int, number: int, title: str, body: str = "┌──┐\n└──┘") -> str:
        return FIGURE.format(chapter=chapter, number=number, title=title, body=body)

    def test_a_chapter_numbered_in_reading_order_is_clean(self):
        self.write(
            os.path.basename(self.chapter),
            self.figure(1, 1, "甲")
            + PROSE.format(chapter=1, number=1)
            + self.figure(1, 2, "乙")
            + PROSE.format(chapter=1, number=2),
        )
        self.assertEqual(self.mod.order_problems(self.mod.figures()), [])

    def test_two_interleaved_series_are_reported(self):
        """The shape that was in this book: 1, 2, 65, 3, 66, 4."""
        self.write(
            os.path.basename(self.chapter),
            self.figure(1, 1, "甲")
            + self.figure(1, 2, "乙")
            + self.figure(1, 65, "丙")
            + self.figure(1, 3, "丁"),
        )
        found = self.mod.order_problems(self.mod.figures())
        self.assertEqual(len(found), 1)
        self.assertIn("不是 1…4", found[0]["detail"])

    def test_a_source_citing_another_figure_is_reported(self):
        """The 图 7-7 case: the art says 「如图 7-66 所示」 under a different caption."""
        self.write(
            os.path.basename(self.chapter),
            self.figure(1, 1, "甲", body="┌──┐\n如图 1-2 所示，\n└──┘") + self.figure(1, 2, "乙"),
        )
        bodies = self.mod.sources()
        found = self.mod.source_problems(self.mod.figures(), bodies)
        self.assertEqual(len(found), 1)
        self.assertIn("图 1-2", found[0]["detail"])

    def test_a_caption_with_prose_below_it_owns_no_source(self):
        """A duplicate caption has no drawing of its own — that is how the pairs look."""
        self.write(
            os.path.basename(self.chapter),
            self.figure(1, 1, "甲")
            + PROSE.format(chapter=1, number=2)
            + self.figure(1, 2, "乙")
            + PROSE.format(chapter=1, number=1),
        )
        bodies = self.mod.sources()
        self.assertTrue(bodies[(self.chapter, 1, 1)])
        self.assertTrue(bodies[(self.chapter, 1, 2)])

    def test_a_figure_nobody_cites_is_listed(self):
        self.write(
            os.path.basename(self.chapter),
            self.figure(1, 1, "甲") + PROSE.format(chapter=1, number=1) + self.figure(1, 2, "乙"),
        )
        uncited = [item["number"] for item in self.mod.citation_problems(self.mod.figures())]
        # 图 1-2 is never cited; 图 1-1 is (its own prose走过一遍)
        self.assertIn(2, uncited)

    def test_a_reference_to_a_figure_that_does_not_exist_is_reported(self):
        """Renumbering rewrites prose but not the numbers drawn inside an art block."""
        self.write(
            os.path.basename(self.chapter),
            self.figure(1, 1, "甲") + PROSE.format(chapter=1, number=1) + "如图 1-9 所示，乙。\n\n",
        )
        found = self.mod.dangling_problems(self.mod.figures())
        self.assertEqual([(item["chapter"], item["number"]) for item in found], [(1, 9)])

    def test_the_report_counts_every_kind(self):
        self.write(
            os.path.basename(self.chapter),
            self.figure(1, 1, "甲", body="┌──┐\n如图 1-2 所示，\n└──┘") + self.figure(1, 65, "乙"),
        )
        report = self.mod.check()
        self.assertGreaterEqual(report["figures"], 2)
        self.assertEqual(len(report["order"]), 1)
        self.assertEqual(len(report["sources"]), 1)

    def test_strict_is_what_fails_and_default_is_advisory(self):
        self.write(os.path.basename(self.chapter), self.figure(1, 5, "甲"))
        self.assertEqual(self.mod.main([]), 0)
        self.assertEqual(self.mod.main(["--strict"]), 1)


class DetachedSourceTest(unittest.TestCase):
    """A caption whose drawing sits far away reads as a caption with no figure."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.cc = _fixture.load_module(self.root, "content_contract")

    def figure(self, body: str, name: str = "ch1-test.md"):
        path = os.path.join(self.root, "data", "manuscript", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return self.cc.figures()

    def mine(self, found, chapter: int, number: int):
        """Only this case's own figure: the fixture book has figures of its own."""
        return [
            item
            for item in self.cc.detached_problems(found, 6)
            if (item["chapter"], item["number"]) == (chapter, number)
        ]

    def test_a_drawing_right_below_the_caption_is_attached(self):
        found = self.figure("**图 1-1: 说明**\n\n```text\n图\n```\n")
        self.assertEqual(self.mine(found, 1, 1), [])

    def test_a_drawing_far_below_the_caption_is_reported(self):
        body = "**图 1-1: 说明**\n\n" + "正文。\n\n" * 5 + "```text\n图\n```\n"
        found = self.figure(body)
        problems = self.mine(found, 1, 1)
        self.assertEqual(len(problems), 1)
        self.assertIn("图源在", problems[0]["detail"])

    def test_a_drawing_above_its_caption_is_attached(self):
        # art first, caption underneath is a legitimate order
        found = self.figure("```text\n图\n```\n\n**图 1-1: 说明**\n")
        self.assertEqual(self.mine(found, 1, 1), [])

    def test_adjacent_captions_share_the_drawing_below_the_last_of_them(self):
        # the first caption is followed by the second, not by a drawing of its own
        body = "**图 1-1: 说明**\n**图 1-2: 另一面**\n\n```text\n图\n```\n"
        found = self.figure(body)
        # a caption run counts as attached when the run's drawing follows it
        self.assertEqual(self.mine(found, 1, 1), [])
        self.assertEqual(self.mine(found, 1, 2), [])

    def chapter(self, body: str) -> None:
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)

    def test_two_figures_named_twice_in_one_sentence_are_reported(self):
        # moving a lead-in above its caption can leave both references in the sentence
        self.chapter("如图 1-1 所示，如图 1-2 所示，每层都做同一件事。\n")
        problems = self.cc.lead_dup_problems()
        self.assertEqual(len(problems), 1)
        self.assertIn("1-1", problems[0]["detail"])

    def test_a_combined_reference_is_not_reported(self):
        self.chapter("如图 1-1、图 1-2 所示，每层都做同一件事。\n")
        self.assertEqual(self.cc.lead_dup_problems(), [])
    def test_a_picture_line_is_a_drawing(self):
        body = "**图 1-1: 说明**\n\n![图 1-1: 说明](assets/x.svg)\n"
        self.assertEqual(self.mine(self.figure(body), 1, 1), [])

    def test_a_lead_in_between_caption_and_drawing_is_fine(self):
        body = "**图 1-1: 说明**\n\n如图 1-1 所示，看下面。\n\n```text\n图\n```\n"
        self.assertEqual(self.mine(self.figure(body), 1, 1), [])

    def test_a_caption_with_no_drawing_at_all_is_reported(self):
        found = self.figure("**图 1-1: 说明**\n\n只有正文，没有图。\n")
        problems = self.mine(found, 1, 1)
        self.assertEqual(len(problems), 1)
        self.assertIn("附近没有图源", problems[0]["detail"])


if __name__ == "__main__":
    unittest.main()
