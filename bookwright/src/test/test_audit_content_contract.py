#!/usr/bin/env python3
"""The manuscript-contract checker, tested on fixture manuscripts.

This is a test of the *tool*, not of this book: whether 图 7-7 carries the right
drawing is a question about the manuscript, and the answer belongs to the content
gates (`make.py check --only content_contract`, surfaced in the quality screen) — a
unit suite that asserted on this book's numbering would go red for a reason that has
nothing to do with the toolchain.
"""

from __future__ import annotations

import json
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


def write_citation_baseline(root: str, cc, files: dict[str, int] | None = None) -> None:
    """Record the figure-citation ratchet: the state the checks below must not trip over."""
    counts = cc.citation_counts(cc.citation_problems(cc.figures())) if files is None else files
    path = os.path.join(root, "data", "baselines", "figure-citations.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(
            {"schema": 1, "gate": "content_contract", "kind": "counts", "files": counts},
            handle,
            ensure_ascii=False,
        )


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

    def test_figure_order_fails_the_run_with_no_flag(self):
        # the book's own check runs this gate with no flag (`scripts/check-book.sh` ->
        # `make.py check --category content`, the same command this book's CI runs), so
        # a chapter that does not read 1…N has to fail there: a `--strict`-only finding
        # is green by default, which is how a mis-numbered chapter sat behind a green line
        self.write(os.path.basename(self.chapter), self.figure(1, 5, "甲"))
        write_citation_baseline(self.root, self.mod)  # so only the numbering can fail
        self.assertEqual(self.mod.main([]), 1)

    def test_strict_is_still_what_carries_the_other_findings(self):
        # the drawing under a caption citing another figure: advisory by default, and
        # `--strict` is a review's switch for turning the rest into a failure
        self.write(
            os.path.basename(self.chapter),
            self.figure(1, 1, "甲", body="┌──┐\n如图 1-2 所示，\n└──┘") + self.figure(1, 2, "乙"),
        )
        write_citation_baseline(self.root, self.mod)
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

    def test_a_table_figure_is_not_asked_for_a_drawing(self):
        # the table under the caption is the figure: a caption with no drawing beside it
        # is not a caption whose drawing went missing
        found = self.figure("**图 1-1: 说明**\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n")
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


class PairingAgreementTest(unittest.TestCase):
    """One fixture, three readers: the owner they name has to be the same drawing.

    This is the case rf-259 was: the predicate read downward only, the asset pairing read
    adjacency, and the audit read either direction — so one file could satisfy one reader
    and violate another, and nothing failed.
    """

    CAPTION = "**图 1-1: 说明**"
    DRAWING = "┌──┐\n└──┘"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.cc = _fixture.load_module(self.root, "content_contract")
        self.fq = _fixture.load_module(self.root, "figurequality")
        self.md = _fixture.load_module(self.root, "_mdfigures")
        self.name = "ch1-test.md"

    def chapter(self, body: str) -> list[str]:
        path = os.path.join(self.root, "data", "manuscript", self.name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return body.split("\n")

    def test_a_caption_under_an_ascii_only_drawing_is_paired_by_all_three(self):
        lines = self.chapter(f"```text\n{self.DRAWING}\n```\n\n{self.CAPTION}\n")
        caption = lines.index(self.CAPTION)
        fence, reason = self.md.owned_fence(lines, caption)
        self.assertEqual(reason, "")
        self.assertEqual(fence[2], self.DRAWING.split("\n"))
        # the audit's distance is the distance to that fence
        self.assertEqual(self.cc._attachment_gap(lines, caption), caption - fence[0])
        # and the asset pairing is the same drawing, not the next one
        paired = self.fq.pairs(self.name)
        self.assertEqual([item["figure"] for item in paired], ["图 1-1"])
        self.assertEqual(paired[0]["body"], "".join(row + "\n" for row in fence[2]))

    def test_the_pairing_is_the_asset_row_under_the_caption(self):
        # a figure that carries a picture line is paired with the fence it owns and the
        # asset row it names: the two are one answer, so they cannot name different figures
        lines = self.chapter(
            f"{self.CAPTION}\n\n![图 1-1: 说明](assets/diagrams/fig-1-1.svg)\n"
            f"<!-- ascii-fallback -->\n\n```text\n{self.DRAWING}\n```\n"
        )
        fence, _reason = self.md.owned_fence(lines, 0)
        paired = self.fq.pairs(self.name)
        self.assertEqual(len(paired), 1)
        self.assertEqual(paired[0]["asset"], "assets/diagrams/fig-1-1.svg")
        self.assertEqual(paired[0]["body"], "".join(row + "\n" for row in fence[2]))


class ReferenceFormTest(unittest.TestCase):
    """Prose cites a figure one way: `如图 X-M 所示`, counted against a per-file ratchet."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.cc = _fixture.load_module(self.root, "content_contract")
        self.config = _fixture.load_module(self.root, "_config")
        # the fixture's own chapter list decides what the checker reads; the ratchet is
        # keyed by which of those files the prose is in
        self.name = os.path.basename(
            [path for path in self.config.chapter_files() if "ch1" in path][0]
        )

    def chapter(self, body: str, name: str | None = None) -> None:
        path = os.path.join(self.root, "data", "manuscript", name or self.name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)

    def problems(self) -> list[dict]:
        return [
            item
            for item in self.cc.reference_form_problems()
            if os.path.basename(item["path"]) == self.name
        ]

    def write_baseline(self, files: dict[str, int]) -> None:
        path = os.path.join(self.root, "data", "baselines", "figure-refs.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(
                {"schema": 1, "gate": "content_contract", "kind": "counts", "files": files},
                handle,
                ensure_ascii=False,
            )

    def test_the_accepted_form_is_clean(self):
        self.chapter("如图 1-1 所示，这里解释一下。\n")
        self.assertEqual(self.problems(), [])

    def test_a_reference_split_by_the_line_wrap_is_clean(self):
        # the manuscript is hard-wrapped: the phrase, not the line, is what a reader sees
        self.chapter(
            "每条路径上的子指针均需先经 Page Pointer 解码才能加载下一层。如图 1-1\n所示，这一层只留 64 位。\n"
        )
        self.assertEqual(self.problems(), [])

    def test_a_reference_without_ru_is_reported(self):
        self.chapter("图 1-1 所示，这里解释一下。\n")
        self.assertEqual(len(self.problems()), 1)

    def test_a_reference_with_jian_tu_is_reported(self):
        self.chapter("见图 1-1，这里解释一下。\n")
        self.assertEqual(len(self.problems()), 1)

    def test_a_reference_with_zhong_is_reported(self):
        self.chapter("图 1-1 中的核心调用顺序说明：先取命令，再初始化。\n")
        self.assertEqual(len(self.problems()), 1)

    def test_a_parenthetical_reference_is_reported(self):
        self.chapter("下面是分层（图 1-1）。\n")
        self.assertEqual(len(self.problems()), 1)

    def test_an_enumeration_is_reported_one_finding_per_figure(self):
        # a joined list names several figures; the accepted form names one
        self.chapter("图 1-1、图 1-2 所示，两层各做一件事。\n")
        self.assertEqual(len(self.problems()), 2)

    def test_two_numbers_joined_by_yu_are_not_the_accepted_form(self):
        # 如图 1-1 与 1-2 所示 is the same problem one character later: the sentence splits
        self.chapter("如图 1-1 与 1-2 所示，两层各做一件事。\n")
        self.assertEqual(len(self.problems()), 1)

    def test_a_drawing_naming_another_figure_is_not_prose(self):
        # inside a fence the reference is quoted art, which is what SOURCE_CITES_OTHER judges
        self.chapter("**图 1-1: 说明**\n\n```text\n图 1-2 所示\n```\n")
        self.assertEqual(self.problems(), [])

    def test_a_caption_is_a_figure_not_a_reference(self):
        self.chapter("**图 1-1: 说明**\n")
        self.assertEqual(self.problems(), [])

    def test_reference_form_count_equal_to_baseline_passes(self):
        self.chapter("图 1-1 所示，这里解释一下。\n")
        self.write_baseline(self.cc.reference_counts(self.cc.reference_form_problems()))
        write_citation_baseline(self.root, self.cc)  # this case is about the other ratchet
        self.assertEqual(self.cc.main([]), 0)

    def test_reference_form_count_above_baseline_fails(self):
        self.chapter("图 1-1 所示，这里解释一下。\n")
        counts = self.cc.reference_counts(self.cc.reference_form_problems())
        counts[self.name] -= 1  # the baseline was written before the prose added a variant
        self.write_baseline(counts)
        self.assertEqual(self.cc.main([]), 1)


class CitationTest(unittest.TestCase):
    """A figure the prose never names is reported, counted per manuscript file."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.cc = _fixture.load_module(self.root, "content_contract")
        self.config = _fixture.load_module(self.root, "_config")
        self.name = os.path.basename(
            [path for path in self.config.chapter_files() if "ch1" in path][0]
        )

    def chapter(self, body: str) -> None:
        path = os.path.join(self.root, "data", "manuscript", self.name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)

    def picture(self, number: int = 1) -> str:
        """A caption with its picture line: two mentions of the number, neither prose."""
        return (
            f"**图 1-{number}: 甲**\n\n"
            f"![图 1-{number}: 甲](assets/fig-1-{number}.svg)\n"
            "<!-- ascii-fallback -->\n```text\n图\n```\n\n"
        )

    def uncited(self) -> list[int]:
        return [
            item["number"]
            for item in self.cc.citation_problems(self.cc.figures())
            if os.path.basename(item["path"]) == self.name
        ]

    def write_baseline(self, files: dict[str, int]) -> None:
        write_citation_baseline(self.root, self.cc, files)

    def test_a_pictured_figure_nobody_mentions_is_reported(self):
        # the picture line repeats the caption, so counting the file never saw this
        self.chapter(self.picture())
        self.assertEqual(self.uncited(), [1])

    def test_a_pictured_figure_the_prose_names_once_passes(self):
        self.chapter(self.picture() + "分界键把键空间切成叶子区段，如图 1-1 所示。\n")
        self.assertEqual(self.uncited(), [])

    def test_citation_count_equal_to_baseline_passes(self):
        self.chapter(self.picture())
        self.write_baseline(self.cc.citation_counts(self.cc.citation_problems(self.cc.figures())))
        self.assertEqual(self.cc.main([]), 0)

    def test_citation_count_above_baseline_fails(self):
        self.chapter(self.picture())
        counts = self.cc.citation_counts(self.cc.citation_problems(self.cc.figures()))
        counts[self.name] -= 1  # the baseline was written before the figure lost its lead
        self.write_baseline(counts)
        self.assertEqual(self.cc.main([]), 1)


class CaptionChapterTest(unittest.TestCase):
    """A caption's chapter number is the chapter of the file it sits in (rf-326 ①)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.cc = _fixture.load_module(self.root, "content_contract")
        self.config = _fixture.load_module(self.root, "_config")
        names = [os.path.basename(path) for path in self.config.chapter_files()]
        self.first = [name for name in names if "ch1" in name][0]
        self.second = [name for name in names if "ch2" in name][0]

    def chapter(self, name: str, body: str) -> None:
        path = os.path.join(self.root, "data", "manuscript", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)

    def figure(self, chapter: int, number: int, title: str) -> str:
        return FIGURE.format(chapter=chapter, number=number, title=title, body="|──|")

    def test_the_fixture_books_own_captions_are_clean(self):
        self.assertEqual(self.cc.chapter_mismatch_problems(self.cc.figures()), [])

    def test_a_caption_numbered_into_another_chapter_is_reported(self):
        # the shape chapter ten had: its first figure numbered into chapter nine's series,
        # so chapter nine read 1…4 in order and chapter ten read 1…1 — both sides green
        self.chapter(
            self.first,
            self.figure(1, 1, "甲") + self.figure(1, 2, "乙") + self.figure(1, 3, "丙"),
        )
        self.chapter(self.second, self.figure(1, 4, "丁") + self.figure(2, 1, "戊"))
        report = self.cc.check()
        self.assertEqual(report["order"], [])
        found = report["chapter"]
        self.assertEqual([(item["chapter"], item["number"]) for item in found], [(1, 4)])
        self.assertIn(self.second, found[0]["detail"])

    def test_a_caption_numbered_into_another_chapter_fails_the_run_with_no_flag(self):
        self.chapter(
            self.first,
            self.figure(1, 1, "甲") + self.figure(1, 2, "乙"),
        )
        self.chapter(self.second, self.figure(1, 3, "丙") + self.figure(2, 1, "丁"))
        write_citation_baseline(self.root, self.cc)
        self.assertEqual(self.cc.main([]), 1)

    def test_a_lettered_appendix_caption_is_not_judged(self):
        # an appendix figures itself A-1…: the letter is not part of any 1…N series, and
        # the file's H1 number has nothing to say about it
        self.chapter(
            self.first,
            self.figure(1, 1, "甲") + "**图 A-1: 乙**\n\n```text\n|──|\n```\n",
        )
        self.assertEqual(self.cc.chapter_mismatch_problems(self.cc.figures()), [])


class FigureCountParityTest(unittest.TestCase):
    """The two counters read different caps of the same captions, and say which (rf-338).

    `figures.py` counts the book's captions; `content_contract` judges the chapter 1…N
    series alone. Both printed a number and neither said what it left out, so 595 next to
    574 read as two answers to one question. The difference stays nameable only while one
    report prints the breakdown and the other names the class it counts.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.cc = _fixture.load_module(self.root, "content_contract")
        self.config = _fixture.load_module(self.root, "_config")
        self.figures = _fixture.load_module(self.root, "figures")
        names = [os.path.basename(path) for path in self.config.chapter_files()]
        self.first = [name for name in names if "ch1" in name][0]
        self.second = [name for name in names if "ch2" in name][0]

    def chapter(self, name: str, body: str) -> None:
        path = os.path.join(self.root, "data", "manuscript", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)

    def figure(self, figure_id: str, title: str) -> str:
        return f"**图 {figure_id}: {title}**\n\n```text\n|──|\n```\n\n"

    def test_a_lettered_variant_and_an_appendix_figure_are_counted_apart(self):
        # neither joins a 1…N run: `1-2b` sits after a number the run already has, and
        # `A-1` starts an appendix's letter series
        self.chapter(
            self.first,
            self.figure("1-1", "甲") + self.figure("1-2b", "乙") + self.figure("A-1", "丙"),
        )
        self.chapter(self.second, "")
        result = self.figures.audit(self.config.chapter_files(include_cover=False))
        self.assertEqual(result["counts"], {"chapter": 1, "variant": 1, "appendix": 1})
        self.assertEqual(result["total_figures"], 3)
        self.assertEqual(
            result["total_figures"],
            len(self.cc.figures()) + result["counts"]["variant"] + result["counts"]["appendix"],
        )

    def test_the_figure_report_names_the_class_the_other_gate_counts(self):
        self.chapter(self.first, self.figure("1-1", "甲") + self.figure("1-2b", "乙"))
        self.chapter(self.second, "")
        code, output = _fixture.run_inproc(self.root, "figures.py")
        self.assertEqual(code, 0)
        self.assertIn("by class: chapter series 1 · lettered variants 1 · appendix 0", output)
        self.assertIn("content_contract judges the chapter series alone: 1", output)


if __name__ == "__main__":
    unittest.main()
