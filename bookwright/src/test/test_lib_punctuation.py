#!/usr/bin/env python3
"""The punctuation classes: one declaration in the language pack, one reader in `lib`.

Every gate that asks whether a sentence just ended, where a sentence may be cut and what
a line closes with reads `lib/_mdutil`'s three classes. These cases pin the three things
that keep it that way: the pack is where the marks come from, a different pack gives a
different answer, and the four sites that used to spell their own set follow the pack.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

ZH_PUNCTUATION = {"sentence_end": "。！？", "clause": "，：", "line_end": "。！？；："}
# A pack written for Latin prose: no CJK mark is a sentence end, and the comma that
# divides two clauses is the ASCII one.
EN_PUNCTUATION = {"sentence_end": ".!?", "clause": ",", "line_end": ".!?;:"}


def write_pack(root: str, code: str, punctuation: dict | None) -> None:
    """Give the fixture book a language pack, with or without a `punctuation` table."""
    pack: dict = {"code": code}
    if punctuation is not None:
        pack["punctuation"] = punctuation
    with open(os.path.join(root, "data", "language", f"{code}.json"), "w", encoding="utf-8") as fh:
        json.dump(pack, fh, ensure_ascii=False)


class PunctuationClassesTest(unittest.TestCase):
    """The three classes, read from the pack, with the Latin terminators added by `lib`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(os.path.join(self.tmp.name, "zh-book"))
        self.mdutil = importlib.import_module("lib._mdutil")
        self.config = importlib.import_module("lib._config")
        self.addCleanup(self.config.reset, self.config.current())
        self.addCleanup(self._restore_env)
        os.environ["BOOK_ROOT"] = self.root
        os.environ.pop("BOOK_LANGUAGE", None)

    def _restore_env(self):
        os.environ.pop("BOOK_ROOT", None)
        os.environ.pop("BOOK_LANGUAGE", None)

    def read(self, punctuation: dict | None) -> None:
        write_pack(self.root, "zh", punctuation)
        self.config.reset(self.config.Config(self.root))

    def test_the_pack_declares_where_a_sentence_may_end(self):
        self.read(ZH_PUNCTUATION)
        self.assertEqual(self.mdutil.punctuation("sentence_end"), "。！？")
        self.assertEqual(self.mdutil.punctuation("clause"), "，：")
        self.assertEqual(self.mdutil.punctuation("line_end"), "。！？；：")

    def test_the_readers_compose_what_the_gates_ask_for(self):
        self.read(ZH_PUNCTUATION)
        self.assertEqual(self.mdutil.sentence_end_marks(), "。！？!?")
        self.assertEqual(self.mdutil.clause_marks(), "，：")
        self.assertEqual(self.mdutil.hands_on_marks(), "：")
        self.assertEqual(self.mdutil.line_end_marks(), "。！？；：.!?;:")
        self.assertEqual(self.mdutil.line_terminals(), "。！？；：.!?;:…」）、")
        self.assertEqual(
            self.mdutil.sentence_re().findall("甲句。乙句？丙句！丁句."), ["。", "？", "！"]
        )

    def test_a_pack_without_the_table_still_has_the_classes(self):
        """An old book has no `punctuation` section; its marks are the shipped Chinese set."""
        self.read(None)
        self.assertEqual(self.mdutil.clause_marks(), "，：")
        self.assertEqual(
            self.mdutil.sentence_re().findall("甲句。乙句？丙句！丁句."), ["。", "？", "！"]
        )
        self.assertTrue(self.mdutil.closes_line("甲句。"))
        self.assertFalse(self.mdutil.closes_line("甲句"))

    def test_a_class_nobody_declares_is_an_error_not_a_default(self):
        self.read(ZH_PUNCTUATION)
        with self.assertRaises(KeyError):
            self.mdutil.punctuation("sentence_endings")


class ThePackInForceIsAlignedTest(unittest.TestCase):
    """The pack this checkout runs on: its three classes may not disagree with each other.

    Two declarations of "where a sentence ends" is how the rules came apart — one reader
    counted a `；` as an end and another did not, with nothing to compare. These hold the
    shipped pack to what the classes mean: the measurement splits where a sentence ends, a
    mark that divides a sentence cannot end one, and every sentence end closes a line.
    """

    def setUp(self):
        self.config = importlib.import_module("lib._config")
        self.pack = self.config.Config(_fixture.BOOK_ROOT).language()
        self.marks = self.pack["punctuation"]

    def test_the_measurement_splits_at_least_where_a_sentence_ends(self):
        """A sentence end is a split for measurement; the `；` it also splits on is extra."""
        self.assertLessEqual(
            set(self.marks["sentence_end"]), set(self.pack["style"]["sentence_endings"])
        )

    def test_the_measurement_stays_inside_what_closes_a_line(self):
        self.assertLessEqual(
            set(self.pack["style"]["sentence_endings"]), set(self.marks["line_end"])
        )

    def test_a_mark_that_divides_a_sentence_does_not_end_one(self):
        self.assertFalse(set(self.marks["clause"]) & set(self.marks["sentence_end"]))

    def test_every_way_a_sentence_ends_closes_a_line(self):
        self.assertLessEqual(set(self.marks["sentence_end"]), set(self.marks["line_end"]))


class PunctuationFollowsTheBookTest(unittest.TestCase):
    """One process, two packs: the classes are read per call, not compiled at import."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.chinese = _fixture.build_book(os.path.join(self.tmp.name, "zh-book"))
        self.english = _fixture.build_book(os.path.join(self.tmp.name, "en-book"))
        write_pack(self.chinese, "zh", ZH_PUNCTUATION)
        write_pack(self.english, "en", EN_PUNCTUATION)
        self.mdutil = importlib.import_module("lib._mdutil")
        self.config = importlib.import_module("lib._config")
        self.addCleanup(self.config.reset, self.config.current())
        self.addCleanup(self._restore_env)

    def _restore_env(self):
        os.environ.pop("BOOK_ROOT", None)
        os.environ.pop("BOOK_LANGUAGE", None)

    def read(self, root: str, language: str | None) -> None:
        os.environ["BOOK_ROOT"] = root
        if language is None:
            os.environ.pop("BOOK_LANGUAGE", None)
        else:
            os.environ["BOOK_LANGUAGE"] = language
        self.config.reset(self.config.Config(root))

    def test_the_classes_follow_the_pack_in_force(self):
        self.read(self.chinese, None)
        self.assertEqual(self.mdutil.sentence_end_marks(), "。！？!?")
        self.assertEqual(self.mdutil.clause_marks(), "，：")
        chinese_class = self.mdutil.sentence_re()

        self.read(self.english, "en")
        self.assertEqual(self.mdutil.sentence_end_marks(), ".!?")
        self.assertEqual(self.mdutil.clause_marks(), ",")
        self.assertEqual(self.mdutil.line_end_marks(), ".!?;:")
        self.assertIsNot(self.mdutil.sentence_re(), chinese_class)

        self.read(self.chinese, None)
        self.assertEqual(self.mdutil.clause_marks(), "，：")
        self.assertIs(self.mdutil.sentence_re(), chinese_class)

    def test_a_sentence_split_follows_the_pack(self):
        self.read(self.chinese, None)
        self.assertEqual(len(self.mdutil.sentence_re().split("甲句。乙句。")), 3)
        self.read(self.english, "en")
        self.assertEqual(len(self.mdutil.sentence_re().split("甲句。乙句。")), 1)


class TheFourSitesReadThePackTest(unittest.TestCase):
    """The four modules that each spelled their own set now answer from the pack.

    Each site is asked the same question under both packs: the answer follows the pack,
    which is what "one source" means for a caller that cannot see the reader.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.chinese = _fixture.build_book(os.path.join(self.tmp.name, "zh-book"))
        self.english = _fixture.build_book(os.path.join(self.tmp.name, "en-book"))
        write_pack(self.chinese, "zh", ZH_PUNCTUATION)
        write_pack(self.english, "en", EN_PUNCTUATION)
        self.mdutil = importlib.import_module("lib._mdutil")
        self.config = importlib.import_module("lib._config")
        self.metrics = importlib.import_module("lib.metrics")
        self.reader = importlib.import_module("lib.reader")
        self.write_checks = importlib.import_module("lib.write_checks")
        self.rewrite = importlib.import_module("manuscript.rewrite")
        self.addCleanup(self.config.reset, self.config.current())
        self.addCleanup(self._restore_env)

    def _restore_env(self):
        os.environ.pop("BOOK_ROOT", None)
        os.environ.pop("BOOK_LANGUAGE", None)

    def read(self, root: str, language: str | None) -> None:
        os.environ["BOOK_ROOT"] = root
        if language is None:
            os.environ.pop("BOOK_LANGUAGE", None)
        else:
            os.environ["BOOK_LANGUAGE"] = language
        self.config.reset(self.config.Config(root))

    def chapter(self, root: str) -> str:
        """One prose line in the fixture book, so `metrics` counts its sentences."""
        path = os.path.join(root, "manuscript", "chapters", "01-punct.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# 第一章\n\n这是第一句话。这是第二句话。这是第三句话。\n")
        return path

    def test_the_sentence_counter_of_the_metrics_follows_the_pack(self):
        path = self.chapter(self.chinese)
        self.read(self.chinese, None)
        self.assertEqual(self.metrics.manuscript(path)["sentences"], 3)
        self.read(self.english, "en")
        self.assertEqual(self.metrics.manuscript(path)["sentences"], 1)

    def test_the_first_sentence_of_the_reader_follows_the_pack(self):
        text = "这是第一句话。这是第二句话。"
        self.read(self.chinese, None)
        self.assertEqual(self.reader._first_sentence(text), "这是第一句话")
        self.read(self.english, "en")
        self.assertEqual(self.reader._first_sentence(text), text)

    def test_the_sentence_final_classifier_of_the_write_checks_follows_the_pack(self):
        self.read(self.chinese, None)
        self.assertEqual(
            self.write_checks.punctuation_marks("甲句。，"),
            [("PUNCT", "sentence-final mark followed by another mark: 。，")],
        )
        self.read(self.english, "en")
        self.assertEqual(
            self.write_checks.punctuation_marks("甲句。，"),
            [("PUNCT", "comma right after a sentence mark: 。，")],
        )

    def test_the_clause_cut_of_the_rewrite_follows_the_pack(self):
        self.read(self.chinese, None)
        self.assertEqual(self.rewrite.cut_of("甲句，乙句", 60, []), (2, ""))
        self.assertEqual(self.rewrite.cut_of("甲句,乙句", 60, []), (-1, self.rewrite.NO_CLAUSE))
        self.read(self.english, "en")
        self.assertEqual(self.rewrite.cut_of("甲句,乙句", 60, []), (2, ""))
        self.assertEqual(self.rewrite.cut_of("甲句，乙句", 60, []), (-1, self.rewrite.NO_CLAUSE))

    def test_the_line_ends_of_the_rewrite_follow_the_pack(self):
        lines = ["甲句。", "乙句"]
        self.read(self.chinese, None)
        self.assertTrue(self.rewrite.boundary_above(lines, 1, 0))
        self.read(self.english, "en")
        self.assertFalse(self.rewrite.boundary_above(lines, 1, 0))

    def test_the_four_modules_no_longer_spell_a_set_of_their_own(self):
        for module, name in (
            (self.mdutil, "SENTENCE_RE"),
            (self.mdutil, "TERMINALS"),
            (self.write_checks, "SENTENCE_FINAL"),
            (self.rewrite, "CLAUSE_MARK"),
            (self.rewrite, "LINE_ENDS"),
        ):
            self.assertFalse(hasattr(module, name), f"{module.__name__}.{name} is a second set")


if __name__ == "__main__":
    unittest.main()
