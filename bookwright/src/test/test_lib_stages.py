#!/usr/bin/env python3
"""Stage lines: the renderer prints them, the step runner reads and sums them back.

The two halves have one contract — the line shape — so the test proves the round trip
(a `Timer` mark parses back to the number it printed) and the sum, which is what makes
the phases accountable for the step's own total.
"""

from __future__ import annotations

import io
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

_stages = __import__("lib._stages", fromlist=["stages"])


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

    def test_the_total_is_the_sum_of_the_marks(self):
        timer = _stages.Timer(out=io.StringIO())
        timer.step("a")
        timer.step("b")
        self.assertAlmostEqual(timer.total(), sum(s for _n, s in timer.entries), places=2)


if __name__ == "__main__":
    unittest.main()
