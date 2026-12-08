#!/usr/bin/env python3
"""Stage lines: the renderer prints them, the step runner reads and sums them back.

The two halves have one contract — the line shape — so the test proves the round trip
(a `Timer` mark parses back to the number it printed) and the sum, which is what makes
the phases accountable for the step's own total.
"""

from __future__ import annotations

import importlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

_stages = __import__("lib._stages", fromlist=["stages"])
_config = __import__("lib._config", fromlist=["config"])


class StageLineTest(unittest.TestCase):
    def test_a_line_carries_the_name_and_the_rounded_seconds(self):
        self.assertEqual(
            _stages.format_line("render-parts", 12.3456), "  stage render-parts 12.35s"
        )

    def test_the_printed_line_parses_back_to_what_it_says(self):
        out = io.StringIO()
        timer = _stages.Timer(out=out)
        timer.step("html")
        timer.step("render-parts")
        self.assertEqual(
            [name for name, _seconds in _stages.parse(out.getvalue())], ["html", "render-parts"]
        )
        self.assertEqual(_stages.parse(out.getvalue()), timer.entries)

    def test_the_stage_lines_add_up_to_what_the_timer_measured(self):
        printed = "\n".join(
            [
                "some step output",
                _stages.format_line("merge", 3.25),
                "  unrelated line mentioning a stage",
                _stages.format_line("weld", 41.5),
                _stages.format_line("compress", 2.75),
            ]
        )
        stages = _stages.parse(printed)
        self.assertEqual([name for name, _s in stages], ["merge", "weld", "compress"])
        # 47.5s of phases against a step that reported 47.6s: the difference is what
        # the step spent outside any phase, which is the reading the sum is meant to give
        self.assertAlmostEqual(sum(seconds for _name, seconds in stages), 47.5, places=2)
        self.assertLess(abs(sum(seconds for _name, seconds in stages) - 47.6), 2.0)

    def test_a_line_without_the_fixed_shape_is_not_a_stage(self):
        for text in ("stage html 1.0", "  stage 1.0s", "  stage html abcs", "STAGE html 1.00s"):
            with self.subTest(text=text):
                self.assertEqual(_stages.parse(text), [])

    def test_a_name_with_a_space_is_refused_rather_than_dropped(self):
        """`parse` splits the line on spaces, so a spaced name would vanish from the readings."""
        with self.assertRaises(ValueError):
            _stages.format_line("text layer", 1.0)
        timer = _stages.Timer(out=io.StringIO())
        with self.assertRaises(ValueError):
            timer.step("text layer")
        self.assertEqual(timer.entries, [])
        for name in ("", " text", "text\tlayer"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                _stages.format_line(name, 1.0)

    def test_a_hyphenated_name_round_trips_through_the_line(self):
        line = _stages.format_line("text-layer", 7.4512)
        self.assertEqual(_stages.parse(line), [("text-layer", 7.45)])
        out = io.StringIO()
        timer = _stages.Timer(out=out)
        timer.step("text-layer")
        self.assertEqual([name for name, _s in _stages.parse(out.getvalue())], ["text-layer"])

    def test_a_paused_interval_is_not_counted_in_the_stage_that_follows(self):
        """A nested timer reports what runs inside `paused()`; the outer phase must skip it.

        The clock is scripted: open at 0.0, the nested work runs from 10.0 to 15.0, and
        the outer phase is closed at 16.0. The 5s inside the pause belong to the nested
        timer, so the outer phase is 16.0 - 5.0 = 11.0 — dropping the `resumed` offset
        reports 16.0, and `-=` instead of `+=` reports 21.0.
        """
        out = io.StringIO()
        with mock.patch.object(_stages.time, "perf_counter", side_effect=[0.0, 10.0, 15.0, 16.0]):
            timer = _stages.Timer(out=out)
            with timer.paused():
                pass
            elapsed = timer.step("merge")
        self.assertEqual(elapsed, 11.0)
        self.assertEqual(timer.entries, [("merge", 11.0)])
        self.assertIn("stage merge 11.00s", out.getvalue())


class AnnounceTest(unittest.TestCase):
    """One stage line is said three ways: printed, logged, handed on."""

    def test_every_line_is_printed_logged_and_handed_on(self):
        log = mock.Mock()
        sink: list[tuple[str, float]] = []
        out = io.StringIO()
        with redirect_stdout(out):
            found = _stages.announce(
                "  stage browser 1.25s\n  stage weld 2.50s\n", "to_pdf", log, sink
            )
        self.assertEqual(found, [("to_pdf.browser", 1.25), ("to_pdf.weld", 2.5)])
        self.assertIn("stage to_pdf.weld 2.50s", out.getvalue())
        self.assertEqual(
            log.info.call_args_list,
            [
                mock.call("stage %s %.2fs", "to_pdf.browser", 1.25),
                mock.call("stage %s %.2fs", "to_pdf.weld", 2.5),
            ],
        )
        self.assertEqual(sink, found)

    def test_a_step_that_printed_no_stages_says_nothing(self):
        log = mock.Mock()
        self.assertEqual(_stages.announce("ok\n", "to_pdf", log), [])
        log.info.assert_not_called()


class StageTableTest(unittest.TestCase):
    """A finished run leaves one line per step, the step's phases gathered under it."""

    def test_one_line_per_step_with_its_phases_in_order(self):
        stages = [
            ("to_pdf.browser", 18.98),
            ("to_pdf.weld", 61.51),
            ("verify_pdf.geometry", 4.41),
        ]
        self.assertEqual(
            _stages.stage_table(stages),
            [
                "to_pdf: browser 18.98s weld 61.51s（阶段合计 80.49s）",
                "verify_pdf: geometry 4.41s（阶段合计 4.41s）",
            ],
        )

    def test_no_stages_means_no_table(self):
        self.assertEqual(_stages.stage_table([]), [])


class SkipLineTest(unittest.TestCase):
    """`[skip]` is a step saying what it did not do; the run has to say it out loud."""

    def test_only_the_tagged_lines_come_back(self):
        text = "ok\n  [skip] epubcheck 未安装\nsome sentence\n"
        self.assertEqual(_stages.skip_lines(text), ["[skip] epubcheck 未安装"])

    def test_a_skipped_reading_is_one_line_carrying_the_reason(self):
        notes = ["[skip] epubcheck 未安装（book.epub 未做阅读侧校验）"]
        lines = _stages.delivery_summary("deliver", notes)
        self.assertEqual(len(lines), 1)
        self.assertIn("跳过", lines[0])
        self.assertIn("未安装", lines[0])

    def test_a_reading_that_ran_is_not_reported_as_skipped(self):
        lines = _stages.delivery_summary("deliver", [])
        self.assertEqual(len(lines), 1)
        self.assertIn("已校验", lines[0])
        self.assertNotIn("跳过", lines[0])

    def test_only_a_delivery_says_whether_the_epub_was_read(self):
        self.assertEqual(_stages.delivery_summary("print", ["[skip] x"]), [])
        self.assertEqual(_stages.delivery_summary("check", []), [])


class WeldGlyphCutTest(unittest.TestCase):
    """The weld line names at most six characters and counts the rest."""

    def test_a_long_glyph_list_is_cut_to_six_and_counted(self):
        # a line for a person: six characters, then the count
        line = _stages._weld_line(
            {"applied": False, "reason": "缺字形", "type3": list("abcdefghij")}
        )
        self.assertIn("abcdef", line)
        self.assertIn("等 10 个", line)

    def test_a_short_glyph_list_is_printed_whole(self):
        line = _stages._weld_line({"applied": False, "reason": "缺字形", "type3": list("ab")})
        self.assertIn("ab", line)
        self.assertNotIn("等", line)


class ArtifactLinesTest(unittest.TestCase):
    """The delivery ends with what was produced, not with how long each step took."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def dist(self, *names: str) -> str:
        for name in names:
            with open(os.path.join(self.tmp.name, name), "wb") as handle:
                handle.write(b"x" * 2048)
        return self.tmp.name

    def test_a_delivery_lists_its_artifacts_with_size_and_pages(self):
        folder = self.dist("book.pdf", "book.epub", "book-print.pdf")
        lines = _stages.artifact_lines("deliver", folder, pages=lambda _p: 850)
        self.assertTrue(any("book.pdf" in line and "850 页" in line for line in lines))
        self.assertTrue(any("book.epub" in line for line in lines))
        # the print edition is its own delivery, not part of the standard one
        self.assertFalse(any("book-print.pdf" in line for line in lines))

    def test_a_print_run_lists_only_the_print_edition(self):
        folder = self.dist("book.pdf", "book-print.pdf")
        lines = _stages.artifact_lines("print", folder, pages=lambda _p: 822)
        self.assertEqual(len(lines), 1)
        self.assertIn("book-print.pdf", lines[0])
        self.assertIn("822 页", lines[0])

    def test_any_other_command_lists_nothing(self):
        folder = self.dist("book.pdf")
        self.assertEqual(_stages.artifact_lines("check", folder), [])

    def test_a_missing_dist_directory_is_not_an_error(self):
        self.assertEqual(_stages.artifact_lines("deliver", os.path.join(self.tmp.name, "nope")), [])


class WeldLinesTest(unittest.TestCase):
    """What the size column cannot say: the weld's verdict, read from the book's state."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # the verdict is state, not a deliverable: it is read through `state_path`.
        # `weld_lines` imports `lib._config` when it runs, so the module to patch is the
        # one bound now — a `from lib import _config` taken at import time can be the
        # copy the fixture dropped when it switched books
        current = importlib.import_module("lib._config")
        patcher = mock.patch.object(
            current, "state_path", side_effect=lambda name: os.path.join(self.tmp.name, name)
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def dist(self, *names: str, editions: dict | None = None) -> str:
        """The files and the summary; every entry carries the file's own size+mtime.

        The welder records what it welded, so a case that wants a verdict shown has to
        give the entry the fingerprint of the file that sits next to it.
        """
        for name in names:
            with open(os.path.join(self.tmp.name, name), "wb") as handle:
                handle.write(b"x" * 2048)
        if editions is not None:
            stamped = {
                name: {**entry, **self.fingerprint(name)} for name, entry in editions.items()
            }
            summary = os.path.join(self.tmp.name, _stages.WELD_SUMMARY)
            with open(summary, "w", encoding="utf-8") as handle:
                json.dump({"editions": stamped}, handle)
        return self.tmp.name

    def fingerprint(self, name: str) -> dict:
        """Size and mtime of a written file, as the welder records them."""
        info = os.stat(os.path.join(self.tmp.name, name))
        return {"size": info.st_size, "mtime_ns": info.st_mtime_ns}

    def test_an_applied_weld_is_one_line_next_to_the_artifact(self):
        folder = self.dist("book.pdf", editions={"book.pdf": {"applied": True, "reason": ""}})
        self.assertEqual(_stages.weld_lines("deliver", folder), ["焊接：生效"])

    def test_a_skipped_weld_names_the_characters_that_stopped_it(self):
        folder = self.dist(
            "book.pdf",
            editions={
                "book.pdf": {
                    "applied": False,
                    "reason": "有字体没有嵌入 TrueType 程序",
                    "type3": ["⑪"],
                }
            },
        )
        self.assertEqual(
            _stages.weld_lines("deliver", folder),
            ["焊接：跳过（有字体没有嵌入 TrueType 程序：⑪）"],
        )

    def test_a_skip_without_a_reason_still_reads_as_a_skip(self):
        folder = self.dist("book.pdf", editions={"book.pdf": {"applied": False}})
        self.assertEqual(_stages.weld_lines("deliver", folder), ["焊接：跳过（原因未记）"])

    def test_the_print_run_reads_only_its_own_edition(self):
        folder = self.dist(
            "book.pdf",
            "book-print.pdf",
            editions={"book.pdf": {"applied": True}, "book-print.pdf": {"applied": False}},
        )
        self.assertEqual(_stages.weld_lines("print", folder), ["焊接：跳过（原因未记）"])
        self.assertEqual(_stages.weld_lines("deliver", folder), ["焊接：生效"])

    def test_no_summary_is_no_line(self):
        folder = self.dist("book.pdf")
        self.assertEqual(_stages.weld_lines("deliver", folder), [])

    def test_only_a_delivery_reports_a_weld(self):
        folder = self.dist("book.pdf", editions={"book.pdf": {"applied": True}})
        self.assertEqual(_stages.weld_lines("check", folder), [])

    def test_a_verdict_written_for_another_file_is_not_shown(self):
        # the PDF was rewritten after the summary: the verdict belongs to the build that
        # wrote it, not to this artifact
        folder = self.dist("book.pdf", editions={"book.pdf": {"applied": True}})
        with open(os.path.join(folder, "book.pdf"), "wb") as handle:
            handle.write(b"y" * 4096)
        self.assertEqual(_stages.weld_lines("deliver", folder), [_stages.WELD_UNRECORDED])

    def test_a_summary_without_a_fingerprint_is_not_a_verdict(self):
        folder = self.dist("book.pdf")
        summary = os.path.join(folder, _stages.WELD_SUMMARY)
        with open(summary, "w", encoding="utf-8") as handle:
            json.dump({"editions": {"book.pdf": {"applied": True}}}, handle)
        self.assertEqual(_stages.weld_lines("deliver", folder), [_stages.WELD_UNRECORDED])


if __name__ == "__main__":
    unittest.main()
