#!/usr/bin/env python3
"""compare_prose: a rewrite may lower the reading, it may not lower what the prose says."""

from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

# The chapter a run is judged on, in the fixture book and in the real one: a case that
# touches prose writes the copy under a temp root and reads the real file only to prove
# it was left alone.
FIXTURE_CHAPTER = os.path.join("data", "manuscript", "ch1-test.md")
REAL_CHAPTER = os.path.join(_fixture.BOOK_ROOT, "manuscript", "ch6-2-storage-algorithms.md")

# A paragraph of the fixture chapter, and the same paragraph with one sentence gone.
TWO_SENTENCES = "正文一段。详见第2章《测试章节》。"
ONE_SENTENCE = "正文一段。"


def git(root: str, *args: str) -> None:
    """One git call in the fixture repository; a failure is a case failure, not a skip."""
    done = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} 失败：{done.stderr.strip()}")


class InventoryTest(unittest.TestCase):
    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "compare_prose")

    def test_a_split_sentence_keeps_everything_it_carried(self):
        before = (
            "`MVStore.commit` 在 `MVStore.java:412-460` 写入 3 个 chunk，通常一次提交只落一个版本。"
        )
        after = (
            "`MVStore.commit` 在 `MVStore.java:412-460` 写入 3 个 chunk。通常一次提交只落一个版本。"
        )
        self.assertEqual(self.mod.losses(self.mod.inventory(before), self.mod.inventory(after)), [])

    def test_a_dropped_hedge_is_a_loss(self):
        before = "写入通常只有一次。"
        after = "写入只有一次。"
        self.assertTrue(self.mod.losses(self.mod.inventory(before), self.mod.inventory(after)))

    def test_a_dropped_identifier_is_a_loss(self):
        before = "`MVStore` 与 `MVMap` 都写入同一文件。"
        after = "两者都写入同一文件。"
        lost = self.mod.losses(self.mod.inventory(before), self.mod.inventory(after))
        self.assertEqual(len(lost), 2, lost)

    def test_code_fences_are_not_part_of_the_comparison(self):
        before = "正文。\n\n```java\n`Only.In.Code`\n```\n"
        after = "正文。\n"
        self.assertEqual(self.mod.losses(self.mod.inventory(before), self.mod.inventory(after)), [])

    def test_an_unclosed_fence_is_not_part_of_the_comparison_either(self):
        before = "正文。\n\n```java\n`Only.In.Code` 写入 10 块\n"
        after = "正文。\n"
        self.assertEqual(self.mod.losses(self.mod.inventory(before), self.mod.inventory(after)), [])

    def test_the_reading_matches_the_gate_measure(self):
        ratio, long_sentences, total = self.mod.long_ratio("短句。" + "很长的句子" * 20 + "。")
        self.assertEqual(long_sentences, 1)
        self.assertEqual(total, 1)
        self.assertAlmostEqual(ratio, 100.0)

    def test_splitting_a_long_sentence_lowers_the_reading(self):
        before = "这一段由两个分句组成" + "，" + "很长" * 25 + "。"
        after = "这一段由两个分句组成。很长的第二个分句。"
        self.assertLess(self.mod.long_ratio(after)[0], self.mod.long_ratio(before)[0])


class QualifierTest(unittest.TestCase):
    """`约` is a hedge only as a word of its own before a quantity; 约束 and 节约 are not."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "compare_prose")

    def test_a_constraint_is_not_a_hedge(self):
        self.assertEqual(self.mod.HEDGE.findall("约束、约定、制约、契约"), [])
        before = "写入顺序受约束。"
        after = "写入顺序受限制。"
        self.assertEqual(self.mod.losses(self.mod.inventory(before), self.mod.inventory(after)), [])

    def test_an_approximation_is_still_a_hedge(self):
        self.assertIn("约", self.mod.HEDGE.findall("约 30 行"))
        self.assertIn("约", self.mod.HEDGE.findall("约30块"))
        self.assertIn("约", self.mod.HEDGE.findall("约 10 块"))

    def test_a_word_that_carries_yue_is_not_an_approximation(self):
        # 节约 10 度 is a saving and 合约 10 条 is a contract: the 约 belongs to the word in
        # front of it, not to the number behind it, so rewriting one away lost nothing
        self.assertEqual(self.mod.HEDGE.findall("节约 10 度、合约 10 条"), [])
        self.assertEqual(self.mod.HEDGE.findall("约 10 块，节约 10 度"), ["约"])
        lost = self.mod.losses(
            self.mod.inventory("节约 10 度电。"), self.mod.inventory("省下 10 度电。")
        )
        self.assertEqual(lost, [])

    def test_every_word_that_ends_in_yue_is_read_as_a_word(self):
        # the guard names these words, so each has to hold: a quantity behind any of them
        # is the word's own, not an approximation the gate would miss being dropped
        words = (
            "节约",
            "合约",
            "违约",
            "契约",
            "条约",
            "租约",
            "续约",
            "解约",
            "履约",
            "规约",
            "制约",
        )
        for word in words:
            self.assertEqual(self.mod.HEDGE.findall(f"{word} 10 条"), [], word)
        self.assertEqual(self.mod.HEDGE.findall("规约一致"), [])

    def test_a_dropped_strength_word_is_a_loss(self):
        before = "所有块分配都要经过它。"
        after = "块分配要经过它。"
        self.assertTrue(self.mod.losses(self.mod.inventory(before), self.mod.inventory(after)))


class SpellingTest(unittest.TestCase):
    """A rewrite may spell one fact another way; the gate compares what the prose says."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "compare_prose")

    def test_a_quantity_written_in_numerals_is_the_same_quantity(self):
        before = "每一段空闲都约 10 块。"
        after = "每一段空闲都十块左右。"
        self.assertEqual(self.mod.losses(self.mod.inventory(before), self.mod.inventory(after)), [])

    def test_a_composite_numeral_reads_as_its_value(self):
        self.assertEqual(dict(self.mod.quantities("占二十五块。")), {"25": 1})

    def test_a_section_word_scales_the_numerals_before_it(self):
        self.assertEqual(self.mod.chinese_number("十亿"), 10**9)

    def test_a_character_that_is_not_a_numeral_is_ignored(self):
        self.assertEqual(self.mod.chinese_number("x十"), 10)

    def test_digits_scaled_by_a_section_word_are_one_quantity(self):
        self.assertEqual(dict(self.mod.quantities("共 50 万条记录。")), {"500000": 1})
        lost = self.mod.losses(
            self.mod.inventory("共 50 万条记录。"),
            self.mod.inventory("共五十万条记录。"),
        )
        self.assertEqual(lost, [])

    def test_a_numeral_in_front_of_a_word_is_not_a_quantity(self):
        self.assertEqual(dict(self.mod.quantities("一般情况一致，上下文也一样。")), {})

    def test_a_space_before_the_measure_word_keeps_the_quantity(self):
        # the digits branch already reads `10 块`; a numeral with the same space is the
        # rewrite a notation swap leaves behind, and reading `十 块` as no quantity
        # reported that swap as a lost one
        self.assertEqual(dict(self.mod.quantities("占十 块。")), {"10": 1})
        lost = self.mod.losses(
            self.mod.inventory("占 25 块。"), self.mod.inventory("占二十五 块。")
        )
        self.assertEqual(lost, [])

    def test_a_changed_value_is_still_a_loss(self):
        # the other direction of the swap: both sides are numerals the measure word accepts,
        # so only the value tells them apart — a `chinese_number` that lost a composite or a
        # digit would read this rewrite as clean
        lost = self.mod.losses(self.mod.inventory("共三人。"), self.mod.inventory("共四人。"))
        self.assertTrue(any("3" in line for line in lost), lost)
        lost = self.mod.losses(self.mod.inventory("占二十五块。"), self.mod.inventory("占二十块。"))
        self.assertTrue(any("25" in line for line in lost), lost)

    def test_a_left_right_pair_is_not_an_approximation(self):
        self.assertEqual(dict(self.mod.hedges("左右子树与上下文")), {})
        self.assertEqual(dict(self.mod.hedges("十块左右")), {"≈": 1})

    def test_a_dropped_quantity_is_still_a_loss(self):
        lost = self.mod.losses(
            self.mod.inventory("每一段空闲都约 10 块。"),
            self.mod.inventory("每一段空闲都约块。"),
        )
        self.assertTrue(any("10" in line for line in lost), lost)

    def test_a_dropped_approximation_is_still_a_loss(self):
        lost = self.mod.losses(
            self.mod.inventory("每一段空闲大约 10 块。"),
            self.mod.inventory("每一段空闲有 10 块。"),
        )
        self.assertTrue(any("≈" in line for line in lost), lost)

    def test_a_sentence_that_is_gone_still_loses_what_it_carried(self):
        before = "空闲块都小于 10 块。任何 10 块以上的分配都要扩展文件。"
        after = "空闲块都小于 10 块。"
        self.assertTrue(self.mod.losses(self.mod.inventory(before), self.mod.inventory(after)))


class ParagraphTest(unittest.TestCase):
    """The loss a sentence count cannot show: the paragraph came back shorter."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "compare_prose")

    def test_a_paragraph_that_lost_a_sentence_is_reported(self):
        before = "第一句写在这里。第二句写在这里。\n\n第三句写在这里。\n"
        after = "第一句写在这里。\n\n第三句写在这里。\n"
        lost = self.mod.paragraph_losses(before, after)
        self.assertEqual(len(lost), 1, lost)
        self.assertIn("第 1 段少了 1 句", lost[0])

    def test_a_paragraph_split_in_two_is_not_a_loss(self):
        before = "第一句写在这里。第二句写在这里。\n\n第三句写在这里。\n"
        after = "第一句写在这里。\n\n第二句写在这里。\n\n第三句写在这里。\n"
        self.assertEqual(self.mod.paragraph_losses(before, after), [])


class ComparisonRunTest(unittest.TestCase):
    """`main()`'s verdict on a book in a throwaway repository, never on the real manuscript."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="compare-prose-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = _fixture.build_book(self.tmp)
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        git(
            self.root,
            "-c",
            "user.name=compare-prose",
            "-c",
            "user.email=compare-prose@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-q",
            "-m",
            "fixture book",
        )
        self.chapter = os.path.join(self.root, FIXTURE_CHAPTER)

    def rewrite(self, old: str, new: str) -> None:
        """Edit the fixture chapter the way a prose rewrite would, and nothing else."""
        with open(self.chapter, encoding="utf-8") as fh:
            text = fh.read()
        assert old in text, old
        with open(self.chapter, "w", encoding="utf-8") as fh:
            fh.write(text.replace(old, new, 1))

    def run_main(self, *args: str) -> tuple[int, str]:
        return _fixture.run_inproc(self.root, "compare_prose.py", *args)

    def test_an_untouched_book_says_nothing_changed(self):
        code, out = self.run_main("--root", self.root)
        self.assertEqual(code, 0, out)
        self.assertIn("没有手稿改动", out)
        self.assertNotIn("error:", out)

    def test_an_unknown_revision_is_not_a_pass(self):
        code, out = self.run_main("--root", self.root, "--since", "no-such-revision")
        self.assertEqual(code, 2, out)
        self.assertIn("error:", out)
        self.assertNotIn("没有手稿改动", out)

    def test_a_root_that_is_not_a_book_is_not_a_pass(self):
        empty = os.path.join(self.tmp, "not-a-book")
        os.makedirs(empty, exist_ok=True)
        code, out = self.run_main("--root", empty)
        self.assertEqual(code, 2, out)
        self.assertIn("error:", out)
        self.assertNotIn("没有手稿改动", out)

    def test_a_book_from_another_tree_has_no_revision_to_compare(self):
        elsewhere = tempfile.mkdtemp(prefix="compare-prose-elsewhere-")
        self.addCleanup(shutil.rmtree, elsewhere, True)
        other = _fixture.build_book(os.path.join(elsewhere, "book"))
        code, out = self.run_main("--root", other)
        self.assertEqual(code, 2, out)
        self.assertIn("不在 git 仓库", out)
        self.assertNotIn("没有手稿改动", out)

    def test_a_root_naming_the_meta_directory_is_read_as_its_book(self):
        code, out = self.run_main("--root", os.path.join(self.root, "meta"))
        self.assertEqual(code, 0, out)
        self.assertIn("没有手稿改动", out)

    def test_no_root_reads_the_active_book_manuscript(self):
        code, out = self.run_main()
        self.assertEqual(code, 0, out)
        self.assertIn("没有手稿改动", out)

    def test_a_book_without_a_manuscript_directory_is_refused(self):
        shutil.rmtree(os.path.join(self.root, "data", "manuscript"))
        code, out = self.run_main("--root", self.root)
        self.assertEqual(code, 2, out)
        self.assertIn("不是手稿目录", out)

    def test_a_relative_root_is_read_from_the_callers_directory(self):
        self.rewrite(TWO_SENTENCES, TWO_SENTENCES + "这一句是新加的观察。")
        untouched = _fixture.digest(REAL_CHAPTER)
        previous = os.getcwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(os.path.dirname(self.root))
        code, out = self.run_main("--root", os.path.basename(self.root))
        self.assertEqual(code, 0, out)
        self.assertIn("ch1-test.md", out)
        self.assertNotIn(os.path.basename(REAL_CHAPTER), out)
        self.assertEqual(_fixture.digest(REAL_CHAPTER), untouched)

    def test_a_paragraph_that_lost_a_sentence_stops_the_run(self):
        self.rewrite(TWO_SENTENCES, ONE_SENTENCE)
        code, out = self.run_main("--root", self.root)
        self.assertEqual(code, 1, out)
        self.assertIn("LOST", out)
        self.assertIn("段少了 1 句", out)


class GitFailureTest(unittest.TestCase):
    """Every way git can fail is a named refusal, not a traceback."""

    def setUp(self):
        self.mod = importlib.import_module("manuscript.compare_prose")

    def test_a_missing_git_binary_is_named(self):
        with mock.patch.object(self.mod.subprocess, "run", side_effect=OSError("no git")):
            with self.assertRaises(self.mod.CannotCompare) as raised:
                self.mod._git("rev-parse", "--show-toplevel")
        self.assertIn("无法执行 git", str(raised.exception))

    def test_a_git_timeout_is_named(self):
        with mock.patch.object(
            self.mod.subprocess, "run", side_effect=self.mod.subprocess.SubprocessError("slow")
        ):
            with self.assertRaises(self.mod.CannotCompare) as raised:
                self.mod._git("log")
        self.assertIn("超时", str(raised.exception))

    def test_a_git_call_that_cannot_start_is_named(self):
        with mock.patch.object(self.mod, "repo_root", return_value="/repo"):
            with mock.patch.object(self.mod.subprocess, "run", side_effect=OSError("no git")):
                with self.assertRaises(self.mod.CannotCompare) as raised:
                    self.mod._git("show", "x")
        self.assertIn("无法执行 git", str(raised.exception))

    def test_a_git_call_that_times_out_is_named(self):
        with mock.patch.object(self.mod, "repo_root", return_value="/repo"):
            with mock.patch.object(
                self.mod.subprocess, "run", side_effect=self.mod.subprocess.SubprocessError("slow")
            ):
                with self.assertRaises(self.mod.CannotCompare) as raised:
                    self.mod._git("show", "x")
        self.assertIn("超时", str(raised.exception))

    def test_a_path_git_does_not_hold_at_the_revision_is_none(self):
        with mock.patch.object(self.mod, "_git", side_effect=self.mod.CannotCompare("absent")):
            self.assertIsNone(self.mod.at_revision("data/manuscript/ch1-test.md", "HEAD"))

    def test_a_file_new_since_the_revision_is_reported_as_new(self):
        with mock.patch.object(self.mod, "at_revision", return_value=None):
            row = self.mod.compare("data/manuscript/new.md", REAL_CHAPTER, "HEAD")
        self.assertEqual(row, {"path": "data/manuscript/new.md", "new": True})

    def test_a_failed_git_call_is_named_with_its_stderr(self):
        found = mock.Mock(returncode=1, stdout="", stderr="fatal: bad revision")
        with mock.patch.object(self.mod.subprocess, "run", return_value=found):
            with self.assertRaises(self.mod.CannotCompare) as raised:
                self.mod._git("show", "nope")
        self.assertIn("bad revision", str(raised.exception))

    def test_a_tree_outside_git_is_refused(self):
        found = mock.Mock(returncode=128, stdout="", stderr="not a repository")
        with mock.patch.object(self.mod.subprocess, "run", return_value=found):
            with self.assertRaises(self.mod.CannotCompare) as raised:
                self.mod.repo_root()
        self.assertIn("不在 git 仓库里", str(raised.exception))


class PathspecTest(unittest.TestCase):
    """`manuscript_pathspec` turns a book (or its `meta/`) into the path git should diff."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = importlib.import_module("manuscript.compare_prose")

    def test_a_directory_that_is_not_a_book_is_refused(self):
        with self.assertRaises(self.mod.CannotCompare):
            self.mod.manuscript_pathspec(self.tmp.name)

    def test_a_pathspec_on_another_drive_is_refused(self):
        root = _fixture.build_book(os.path.join(self.tmp.name, "book"))
        with mock.patch.object(self.mod, "repo_root", return_value=root):
            with mock.patch.object(
                self.mod.os.path, "commonpath", side_effect=ValueError("different drives")
            ):
                with self.assertRaises(self.mod.CannotCompare) as raised:
                    self.mod.manuscript_pathspec(root)
        self.assertIn("不在 git 仓库", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
