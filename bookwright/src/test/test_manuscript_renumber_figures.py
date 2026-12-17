#!/usr/bin/env python3
"""The figure-renumbering tool, on a fixture manuscript.

The tool exists because doing this by hand went wrong twice — a caption rewritten next
to the wrong fence, a reference left pointing at an old number — so these cases are
about its guarantees: it renumbers by reading order, it leaves the art's own numbers
alone, and it refuses to write a plan it cannot verify.

It is a test of the tool. Whether *this* book's numbering is right is a content
question, answered by `audit/content_contract.py` (a gate, not a unit case).
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

# The shape this book had: 1, 2, 65, 3 — an outlier numbered from another series.
INTERLEAVED = """**图 1-1: 甲**

```text
┌──┐
└──┘
```

如图 1-1 所示，甲。

**图 1-2: 乙**

```text
┌──┐
└──┘
```

**图 1-65: 丙**

```text
┌──┐
└──┘
```

如图 1-65 所示，丙。

**图 1-3: 丁**

```text
┌──┐
└──┘
```
"""


class ChapterOfFileTest(unittest.TestCase):
    """A caption's series is its file's, from the book's chapter table (rf-326 ①)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.config = _fixture.load_module(self.root, "_config")
        self.fignum = _fixture.load_module(self.root, "figurenumbers")

    def files(self) -> list[str]:
        return self.config.chapter_files()

    def by_name(self, needle: str) -> str:
        return [path for path in self.files() if needle in path][0]

    def test_a_chapter_file_carries_the_numbers_the_book_gives_it(self):
        allowed = self.fignum.chapters_by_file(self.files())
        self.assertEqual(allowed[self.by_name("ch1")], [1])
        self.assertEqual(allowed[self.by_name("ch2")], [2])

    def test_front_matter_carries_no_chapter_and_constrains_nothing(self):
        allowed = self.fignum.chapters_by_file(self.files())
        self.assertEqual(allowed[self.by_name("cover.md")], [])

    def test_a_file_that_owns_two_chapters_carries_both(self):
        # some chapter pairs share one file (`ch1-2`, `ch11-12`): both series belong in it
        with (
            mock.patch.object(
                self.fignum._config, "chapter_numbering", return_value={"ch1-test.md": [1, 6]}
            ),
            mock.patch.object(self.fignum._config, "chapter_coverage", return_value={}),
        ):
            allowed = self.fignum.chapters_by_file(self.files())
        self.assertEqual(allowed[self.by_name("ch1")], [1, 6])

    def test_a_continuation_file_inherits_the_chapter_it_continues(self):
        # `ch6-2`/`ch6-3` own no H1 of their own: `coverage` names the chapter they extend,
        # and their figures continue that chapter's series instead of starting over
        with (
            mock.patch.object(self.fignum._config, "chapter_numbering", return_value={}),
            mock.patch.object(
                self.fignum._config, "chapter_coverage", return_value={"ch2-test.md": [2]}
            ),
        ):
            allowed = self.fignum.chapters_by_file(self.files())
        self.assertEqual(allowed[self.by_name("ch2")], [2])
        self.assertEqual(allowed[self.by_name("ch1")], [])


class RenumberTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.config = _fixture.load_module(self.root, "_config")
        self.mod = _fixture.load_module(self.root, "renumber_figures")
        self.chapter = [path for path in self.config.chapter_files() if "ch1" in path][0]

    def write(self, body: str) -> None:
        with open(self.chapter, "w", encoding="utf-8") as handle:
            handle.write(body)

    def read(self) -> str:
        with open(self.chapter, encoding="utf-8") as handle:
            return handle.read()

    def test_the_plan_only_counts(self):
        self.write(INTERLEAVED)
        report = self.mod.plan(write=False)
        self.assertTrue(report["verified"])
        self.assertEqual(report["renumbered"], 2)
        self.assertIn("图 1-65", self.read())

    def test_writing_puts_the_captions_in_reading_order(self):
        self.write(INTERLEAVED)
        self.mod.plan(write=True)
        text = self.read()
        self.assertIn("**图 1-3: 丙**", text)
        self.assertIn("**图 1-4: 丁**", text)
        self.assertNotIn("图 1-65", text)

    def test_references_follow_the_captions(self):
        self.write(INTERLEAVED)
        self.mod.plan(write=True)
        self.assertIn("如图 1-3 所示，丙。", self.read())

    def test_the_art_keeps_its_own_numbers(self):
        art = (
            "**图 1-1: 甲**\n\n```text\n见 图 1-65 的说明\n```\n\n"
            "**图 1-2: 乙**\n\n```text\n┌──┐\n```\n"
        )
        self.write(art)
        self.mod.plan(write=True)
        self.assertIn("见 图 1-65 的说明", self.read())

    def test_the_command_still_reports_its_plan_the_way_it_did(self):
        # the CLI is what CI and a person run: `--json` is the machine reading, and the
        # plain run is one line plus the problems. Both stay reachable after the pass
        # moved into `lib` (a command that lost its output shape would be a silent break)
        self.write(INTERLEAVED)
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(self.mod.main(["--json"]), 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["renumbered"], 2)
        self.assertTrue(report["verified"])
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("2 个图号会改", out.getvalue())

    def test_the_pass_is_the_one_the_generator_runs(self):
        # `--regenerate` must renumber after it writes figures, and a layer may not import
        # its sibling: the pass is `lib/figurenumbers.py`, and this command is its CLI
        self.assertEqual(self.mod.plan.__module__, "lib.figurenumbers")
        for name in ("reading_order", "rewrite", "verify", "fence_mask", "split_id"):
            self.assertEqual(getattr(self.mod, name).__module__, "lib.figurenumbers", name)

    def test_a_deleted_figure_renumbers_the_ones_after_it(self):
        # the shape a deletion leaves: 1, 3, 4 with a reference that pointed at the
        # figure which has just moved up a number
        chain = (
            "**图 1-1: 甲**\n\n```text\n┌──┐\n└──┘\n```\n\n"
            "**图 1-2: 乙**\n\n```text\n┌──┐\n└──┘\n```\n\n"
            "**图 1-3: 丙**\n\n```text\n┌──┐\n└──┘\n```\n\n"
            "**图 1-4: 丁**\n\n```text\n┌──┐\n└──┘\n```\n\n如图 1-4 所示，丁。\n"
        )
        self.write(chain.replace("**图 1-2: 乙**\n\n```text\n┌──┐\n└──┘\n```\n\n", ""))
        report = self.mod.plan(write=True)
        self.assertTrue(report["verified"], report["problems"])
        text = self.read()
        self.assertIn("**图 1-3: 丁**", text)
        self.assertIn("如图 1-3 所示，丁。", text)
        self.assertNotIn("图 1-4", text)

    def test_a_reference_to_the_deleted_figure_is_refused_not_guessed(self):
        # which figure the prose meant is a decision, not a mapping: the plan is reported
        # and nothing is written, so the dangling reference stays where a person can see it
        before = "**图 1-1: 甲**\n\n```text\n┌──┐\n└──┘\n```\n\n如图 1-2 所示，乙。\n"
        self.write(before)
        report = self.mod.plan(write=True)
        self.assertFalse(report["verified"])
        self.assertTrue(any("1-2" in problem for problem in report["problems"]), report)
        self.assertEqual(self.read(), before)

    def test_a_caption_numbered_into_another_chapter_is_refused_not_rewritten(self):
        # the shape chapter ten had: its first figure numbered 9-40. Grouping by the
        # caption's own chapter read chapter nine as 1…40 — in order — and made that
        # caption into chapter nine's second figure, another chapter's series deciding
        # this file's numbers. Which chapter it was meant for is a decision, so the plan
        # reports it and writes nothing.
        self.write("**图 1-1: 甲**\n\n```text\n┌─┐\n└─┘\n```\n\n如图 1-1 所示，甲。\n")
        second = [path for path in self.config.chapter_files() if "ch2" in path][0]
        body = (
            "**图 1-40: 乙**\n\n```text\n┌─┐\n└─┘\n```\n\n"
            "**图 2-1: 丙**\n\n```text\n┌─┐\n└─┘\n```\n"
        )
        with open(second, "w", encoding="utf-8") as handle:
            handle.write(body)
        report = self.mod.plan(write=True)
        self.assertFalse(report["verified"], report["problems"])
        self.assertTrue(
            any("1-40" in problem and "2 章" in problem for problem in report["problems"]),
            report["problems"],
        )
        with open(second, encoding="utf-8") as handle:
            self.assertIn("图 1-40", handle.read())

    def test_a_lettered_variant_is_not_part_of_the_sequence(self):
        body = (
            "**图 1-1: 甲**\n\n```text\n┌──┐\n```\n\n"
            "**图 1-1b: 甲之二**\n\n```text\n┌──┐\n```\n\n"
            "**图 1-2: 乙**\n\n```text\n┌──┐\n```\n"
        )
        self.write(body)
        report = self.mod.plan(write=False)
        self.assertTrue(report["verified"])
        self.assertIn("图 1-1b", self.mod._fsutil.read_text(self.chapter))


if __name__ == "__main__":
    unittest.main()
