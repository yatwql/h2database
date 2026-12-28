#!/usr/bin/env python3
"""Prose-quality score: the anchors, the table reader and the two verdict exits."""

from __future__ import annotations

import io
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture
from _cases import FixtureCase

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT

TOTALS = {
    "avg_sentence": 20.0,
    "long_sentence_ratio": 5.0,
    "long_sentence_chars": 60,
    "avg_paragraph": 200.0,
    "bullet_ratio": 10.0,
    "coords_per_file": 25.0,
    "h3_per_file": 8.0,
    "duplicate_ratio": 2.0,
    "empty_cell_ratio": 0.0,
}


class ProseQualitySurfacesTest(unittest.TestCase):
    """The score anchors, the table reader and the two verdict exits."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "prose_quality")

    def test_the_score_clamps_at_both_anchors(self):
        self.assertEqual(self.mod._score(50, 28, 45, higher_is_better=False), 0.0)
        self.assertEqual(self.mod._score(10, 28, 45, higher_is_better=False), 100.0)
        self.assertAlmostEqual(self.mod._score(30, 28, 45, higher_is_better=False), 100 * 15 / 17)
        self.assertEqual(self.mod._score(0, 20, 4), 0.0)
        self.assertEqual(self.mod._score(30, 20, 4), 100.0)
        self.assertAlmostEqual(self.mod._score(12, 20, 4), 50.0)

    def test_a_table_at_the_end_of_the_text_is_measured(self):
        rows, empty, ragged = self.mod._table_metrics("| a | b |\n|---|---|\n| 1 |  |\n")
        self.assertEqual((rows, empty, ragged), (2, 1, 0))

    def test_a_ragged_table_is_counted(self):
        rows, _empty, ragged = self.mod._table_metrics(
            "| a | b |\n|---|---|\n| 1 | 2 |\n| 1 | 2 | 3 |\n"
        )
        self.assertEqual((rows, ragged), (3, 3))

    def test_a_table_without_a_body_is_skipped(self):
        self.assertEqual(self.mod._table_metrics("|---|---|\n|---|---|\n"), (0, 0, 0))

    def test_a_clean_report_states_the_verdict(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "measure", return_value={"totals": TOTALS}),
            mock.patch.object(self.mod, "score", return_value=(99.0, {"x": 99.0})),
            mock.patch.dict(self.mod._config.STYLE_POLICY, {"prose": {"min_composite": 80}}),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("文风评分达标", buffer.getvalue())

    def test_a_score_below_the_target_fails_unless_warn_only(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "measure", return_value={"totals": TOTALS}),
            mock.patch.object(self.mod, "score", return_value=(10.0, {"x": 10.0})),
            mock.patch.dict(self.mod._config.STYLE_POLICY, {"prose": {"min_composite": 80}}),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main([]), 1)
            self.assertEqual(self.mod.main(["--warn-only"]), 0)
        self.assertIn("未达目标", buffer.getvalue())


class ProseUnrecordedTest(FixtureCase):
    """A chapter the ratchet has no record for is named, not silently let through."""

    def test_unrecorded_names_only_the_chapters_with_no_row(self):
        module = self.module("prose_quality")
        report = {
            "per_file": {
                "ch1-test.md": {"long_sentence_ratio": 10.0},
                "ch2-test.md": {"long_sentence_ratio": 5.0},
            }
        }
        self.assertEqual(module.unrecorded(report, {"ch1-test.md": 10.0}), ["ch2-test.md"])
        self.assertEqual(module.unrecorded(report, {"ch1-test.md": 10.0, "ch2-test.md": 5.0}), [])

    def test_the_report_says_so_when_nothing_is_recorded(self):
        module = self.module("prose_quality")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            module.main(["--warn-only"])
        self.assertIn("未记录：", buffer.getvalue())


class ProseThinSectionRatchetTest(FixtureCase):
    """The per-chapter thin-section reading is recorded and judged beside the ratios."""

    def test_a_chapter_with_more_thin_sections_than_recorded_fails(self):
        module = self.module("prose_quality")
        report = {
            "per_file": {
                "ch1-test.md": {"long_sentence_ratio": 5.0, "thin_sections": 4},
            }
        }
        with (
            mock.patch.object(module, "recorded_ratios", return_value={"ch1-test.md": 5.0}),
            mock.patch.object(module, "recorded_thin_sections", return_value={"ch1-test.md": 3}),
        ):
            problems = module.chapter_ratchet(report)
        self.assertEqual(problems, ["ch1-test.md：薄节 4 > 记录 3"])

    def test_update_records_both_long_sentences_and_thin_sections(self):
        module = self.module("prose_quality")
        report = {
            "per_file": {
                "ch1-test.md": {"long_sentence_ratio": 5.0, "thin_sections": 4},
            }
        }
        with mock.patch.object(module._baseline, "save_at") as save:
            module.chapter_ratchet(report, update=True)
        payload = save.call_args.args[1]
        self.assertEqual(payload["chapters"], {"ch1-test.md": 5.0})
        self.assertEqual(payload["thin_sections"], {"ch1-test.md": 4})


class ProseDriftTest(unittest.TestCase):
    """A record the reading has left far behind is named, not silently held."""

    def setUp(self):
        self.mod = _fixture.load_module(BOOK_ROOT, "prose_quality")

    def test_a_stale_record_is_printed_with_both_numbers(self):
        report = {"per_file": {"ch1-test.md": {"long_sentence_ratio": 5.0}}}
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "recorded_ratios", return_value={"ch1-test.md": 50.0}),
            redirect_stdout(buffer),
        ):
            self.mod.note_drift(report)
        self.assertIn("复核：", buffer.getvalue())
        self.assertIn("ch1-test.md", buffer.getvalue())

    def test_a_record_in_step_with_the_reading_says_nothing(self):
        report = {"per_file": {"ch1-test.md": {"long_sentence_ratio": 50.0}}}
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "recorded_ratios", return_value={"ch1-test.md": 51.0}),
            redirect_stdout(buffer),
        ):
            self.mod.note_drift(report)
        self.assertEqual(buffer.getvalue(), "")


class ProseLongSentenceThresholdTest(FixtureCase):
    """The length that makes a sentence long is configured, not compiled in."""

    def set_toolchain(self, key: str, value: int) -> None:
        """Write one number into the fixture book's `[toolchain]`."""
        rel = os.path.join("data", "config", "base.json")
        payload = json.loads(self.read(os.path.join(self.root, rel)))
        payload["toolchain"][key] = value
        self.write(rel, json.dumps(payload, ensure_ascii=False))

    def test_the_reading_moves_when_the_configured_length_moves(self):
        module = self.module("prose_quality")
        self.assertEqual(module.long_sentence_chars(), module.LONG_SENTENCE_CHARS)
        self.assertLess(module.measure()["totals"]["long_sentence_ratio"], 100)

        self.set_toolchain("long_sentence_chars", 5)
        module = self.module("prose_quality")
        totals = module.measure()["totals"]
        self.assertEqual(totals["long_sentence_chars"], 5)
        self.assertEqual(totals["long_sentence_ratio"], 100.0)

    def test_the_report_names_the_number_that_counted_and_says_if_it_is_the_default(self):
        module = self.module("prose_quality")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            module.main([])
        self.assertIn(f">{module.LONG_SENTENCE_CHARS} 字（默认值）", buffer.getvalue())

        self.set_toolchain("long_sentence_chars", 30)
        module = self.module("prose_quality")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            module.main([])
        self.assertIn(">30 字）", buffer.getvalue())


class ProseTableEdgesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "prose_quality")

    def test_a_table_that_ends_the_text_is_still_measured(self):
        rows, _empty, _ragged = self.mod._table_metrics("| 名称 | 值 |\n| --- | --- |\n| a | 1 |")
        self.assertEqual(rows, 2)


class ProseWrapInvarianceTest(unittest.TestCase):
    """Re-wrapping a paragraph moves no reading: the line wrap is layout, not text."""

    # one long paragraph, the shape the manuscript's wrap produced most often
    PARAGRAPH = (
        "优化器把全部状态压在两张表上：待优化的 `TableFilter` 数组与它要满足的 WHERE 条件，"
        "条件树在 `optimize()` 里被反复改写，代价模型只读不改，索引选择按每个过滤器的可用项排序，"
        "连接顺序在枚举阶段一次定下，构造见 `Optimizer.java:51`。"
    )
    ENGLISH = (
        "The optimizer keeps its state in two tables, the filters and their condition, "
        "and the cost model only reads them while the search rewrites the tree."
    )

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "prose_quality")

    def write(self, text: str) -> str:
        path = os.path.join(self.tmp.name, "ch1-test.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def reading(self, text: str) -> dict:
        _name, metrics, _dup, _bad = self.mod._file_metrics(self.write(text))
        return {key: metrics[key] for key in ("sentences", "avg_sentence", "long_sentence_ratio")}

    @staticmethod
    def wrap(text: str, width: int = 30, *, at: str = r"(?<=[，。、])") -> str:
        """`text` with a break inserted at each `at` boundary until the line is `width` wide.

        A break goes where the manuscript's own wrap put one — after a clause mark in
        Chinese prose, at a space in English — so the wrapped text carries every
        character the one-line version does, minus the space a break consumes.
        """
        lines: list[str] = []
        current = ""
        for piece in re.split(at, text):
            if not piece:
                continue
            if current and len(current) + len(piece) > width:
                lines.append(current.rstrip())
                current = piece.lstrip()
            else:
                current += piece
        lines.append(current.rstrip())
        return "# 标题\n\n" + "\n".join(lines)

    def test_a_wrapped_paragraph_reads_as_the_one_line_version(self):
        plain = self.reading("# 标题\n\n" + self.PARAGRAPH)
        self.assertEqual(self.reading(self.wrap(self.PARAGRAPH)), plain)

    def test_an_english_paragraph_keeps_its_space_across_the_break(self):
        plain = self.reading("# 标题\n\n" + self.ENGLISH)
        self.assertEqual(self.reading(self.wrap(self.ENGLISH, 20, at=r"(?<= )")), plain)

    def test_a_wrapped_bullet_is_still_one_sentence(self):
        bullet = "- 连接顺序在枚举阶段一次定下，" + "代价模型只读不改，索引选择按可用项排序，" * 3
        plain = self.reading("# 标题\n\n" + bullet)
        self.assertEqual(self.reading(self.wrap(bullet, 24)), plain)


if __name__ == "__main__":
    unittest.main()
