#!/usr/bin/env python3
"""Table column widths: adaptive to the content, bounded by the configuration.

A 5-column table used to be laid out by the browser's default rule, which gave the
widest cell whatever it asked for and squeezed its neighbours to one character per
line. The shares below are weighted by the widest cell in each column and clamped to
the configured band, so no single cell can take the page — and a 2-column table (a
key/value pair) is left alone.
"""

from __future__ import annotations

import json
import re
import unittest
from importlib import import_module
from unittest import mock

import _fixture

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT
# the book's style, resolved once: a later case in the same process switches books, and the
# declaration this case reads must be the one the run started on
STYLE_PATH = import_module("lib._config").config_path("style.json")


class ColumnSharesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table_module = import_module("lib._mdtable")

    def test_the_shares_always_add_up_to_a_hundred(self):
        shares = self.table_module.column_shares([["a"], ["b"], ["c"], ["d"]], 8, 45)
        self.assertAlmostEqual(sum(shares), 100.0, places=0)

    def test_a_wide_column_gets_more_room_than_a_narrow_one(self):
        shares = self.table_module.column_shares([["x"], ["说明" * 20], ["y"]], 8, 45)
        self.assertGreater(shares[1], shares[0])
        self.assertGreater(shares[1], shares[2])

    def test_no_column_takes_more_than_the_configured_maximum(self):
        shares = self.table_module.column_shares([["a"], ["很长的一列" * 40], ["b"], ["c"]], 8, 45)
        self.assertLessEqual(max(shares), 45.0 + 0.1)

    def test_no_column_falls_below_the_configured_minimum(self):
        shares = self.table_module.column_shares([["很长的一列" * 40], ["b"], ["c"]], 8, 45)
        self.assertGreaterEqual(min(shares), 8.0 - 0.1)

    def test_cjk_counts_two_columns_so_a_chinese_column_is_weighted_up(self):
        wide = self.table_module.column_shares([["中文字" * 10], ["abc"]], 8, 45)
        narrow = self.table_module.column_shares([["abcdefghij" * 3], ["abc"]], 8, 45)
        self.assertGreater(wide[0] - wide[1], narrow[0] - narrow[1])

    def test_a_band_the_columns_cannot_fill_is_evened_out(self):
        # 12 columns × 8% floor = 96% ceiling for 100%: no assignment satisfies both,
        # so the shares are spread evenly instead of returning a short total
        shares = self.table_module.column_shares([["a"]] * 12, 8, 9)
        self.assertAlmostEqual(sum(shares), 100.0, places=0)

    def test_the_redistribution_respects_the_ceiling_of_every_column(self):
        shares = self.table_module.column_shares([["abc"], ["x" * 400], ["y"], ["z"]], 8, 45)
        self.assertLessEqual(max(shares), 45.1)
        self.assertAlmostEqual(sum(shares), 100.0, places=0)

    def test_an_empty_table_has_no_shares(self):
        self.assertEqual(self.table_module.column_shares([], 8, 45), [])


class TableHtmlTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table_module = import_module("lib._mdtable")
        cls.config = import_module("lib._config")

    def table(self, columns: int) -> list[str]:
        header = "| " + " | ".join(f"列{index}" for index in range(columns)) + " |"
        rule = "|" + "|".join("---" for _ in range(columns)) + "|"
        body = "| " + " | ".join("内容" for _ in range(columns)) + " |"
        return [header, rule, body, body]

    def test_a_narrow_table_gets_no_strategy(self):
        self.assertEqual(self.table_module.colgroup([["a"], ["b"]]), "")

    def declared_quality(self) -> dict:
        """The table knobs the book declares, read from its own `style.json`."""
        with open(STYLE_PATH, encoding="utf-8") as handle:
            quality = json.load(handle)["quality"]
        return {
            key: quality[key]
            for key in ("table_fixed_from_cols", "table_col_min_pct", "table_col_max_pct")
            if key in quality
        }

    def test_the_declared_threshold_gives_a_wider_table_a_colgroup(self):
        # the threshold is the book's, not the test's: read it from `style.json` and expect
        # a table one column wider than it to get the strategy it turns on
        declared = self.declared_quality()
        self.assertGreater(declared["table_fixed_from_cols"], 0)
        with mock.patch.object(self.table_module._config, "STYLE_POLICY", {"quality": declared}):
            low, high, fixed_from = self.table_module.table_knobs()
            self.assertEqual(fixed_from, declared["table_fixed_from_cols"])
            columns = [[f"列{index}", "内容" * index] for index in range(fixed_from + 1)]
            out = self.table_module.colgroup(columns)
        widths = [float(width) for width in re.findall(r"width:([\d.]+)%", out)]
        self.assertEqual(len(widths), len(columns))
        self.assertAlmostEqual(sum(widths), 100.0, places=0)
        self.assertGreaterEqual(min(widths), low - 0.1)
        self.assertLessEqual(max(widths), high + 0.1)

    def test_a_table_below_the_declared_threshold_is_left_alone(self):
        _low, _high, fixed_from = self.table_module.table_knobs()
        just_under = max(1, fixed_from - 1)
        self.assertEqual(
            self.table_module.colgroup([[f"列{index}", "内容"] for index in range(just_under)]),
            "",
        )

    def test_the_declared_threshold_itself_is_where_the_colgroup_starts(self):
        """A table of exactly the declared column count is fixed, one fewer is not.

        The count is the book's: moving the threshold is a `style.json` edit, and this
        case — and the one-column-narrower table it leaves alone — follow it without
        being edited.
        """
        declared = self.declared_quality()
        fixed_from = declared["table_fixed_from_cols"]
        self.assertGreater(fixed_from, 1)
        with mock.patch.object(self.table_module._config, "STYLE_POLICY", {"quality": declared}):
            low, high, _fixed = self.table_module.table_knobs()
            at_threshold = [[f"列{index}", "内容" * index] for index in range(fixed_from)]
            out = self.table_module.colgroup(at_threshold)
            under = [[f"列{index}", "内容"] for index in range(fixed_from - 1)]
            self.assertEqual(self.table_module.colgroup(under), "")
            self.assertEqual(self.table_module.shares_for(under), [])
        widths = [float(width) for width in re.findall(r"width:([\d.]+)%", out)]
        self.assertEqual(len(widths), fixed_from)
        self.assertAlmostEqual(sum(widths), 100.0, places=0)
        self.assertGreaterEqual(min(widths), low - 0.1)
        self.assertLessEqual(max(widths), high + 0.1)

    def test_a_wide_table_gets_proportional_columns_when_asked_for(self):
        quality = {"table_fixed_from_cols": 3}
        with mock.patch.object(self.table_module._config, "STYLE_POLICY", {"quality": quality}):
            out = self.table_module.colgroup([["列1"], ["列2"], ["列3"], ["列4"]])
        self.assertIn("<colgroup>", out)
        self.assertEqual(out.count("<col "), 4)

    def test_a_table_with_a_colgroup_is_fitted_by_the_runs_it_cannot_break(self):
        """A column's share of the column is what a run inside it has to fit in.

        The whole cell is not the measure: prose in a cell wraps at its spaces, so only
        the longest run that has nowhere to break decides whether the table is too wide.
        The table is charged for what a greedier share would need — here a 37-cell
        identifier in a 45% column asks for more of the printed column than the body
        size can give it, so the table is fitted.
        """
        quality = {"table_fixed_from_cols": 3, "table_col_min_pct": 8, "table_col_max_pct": 45}
        with mock.patch.object(self.table_module._config, "STYLE_POLICY", {"quality": quality}):
            columns = [
                ["标识符", "a_very_long_identifier_that_cannot_break", "b"],
                ["说明", "x", "y"],
                ["类型", "y", "z"],
            ]
            shares = self.table_module.shares_for(columns)
            cells = self.table_module.fit_cells(columns, shares)
        self.assertEqual(len(shares), 3)
        self.assertGreater(cells, 80.0)

    def test_a_table_without_a_colgroup_has_no_share_to_be_fitted_against(self):
        with mock.patch.object(
            self.table_module._config, "STYLE_POLICY", {"quality": {"table_fixed_from_cols": 5}}
        ):
            self.assertEqual(self.table_module.shares_for([["a"], ["b"], ["c"]]), [])
            self.assertEqual(self.table_module.colgroup([["a"], ["b"], ["c"]]), "")

    def test_a_table_of_short_cells_asks_for_less_than_the_column(self):
        quality = {"table_fixed_from_cols": 3, "table_col_min_pct": 8, "table_col_max_pct": 45}
        with mock.patch.object(self.table_module._config, "STYLE_POLICY", {"quality": quality}):
            columns = [["a", "b"], ["x", "y"], ["z", "w"]]
            cells = self.table_module.fit_cells(columns, self.table_module.shares_for(columns))
        self.assertLess(cells, 20.0)

    def test_the_cell_box_is_charged_at_the_share_that_decides_the_fit(self):
        """Padding and border sit inside a column's share, so the fit has to carry them.

        The widest run is in the column that decides the fit, so that cell's box costs
        `100 / share` of itself in table width — the same factor the run is scaled by.
        """
        quality = {"table_fixed_from_cols": 2, "table_col_min_pct": 8, "table_col_max_pct": 45}
        with mock.patch.object(self.table_module._config, "STYLE_POLICY", {"quality": quality}):
            columns = [["x" * 40], ["y"]]
            shares = self.table_module.shares_for(columns)
            box = self.table_module.fit_box_px(columns, shares, 26.0)
        self.assertGreater(shares[0], shares[1])
        self.assertAlmostEqual(box, 26.0 * 100.0 / shares[0], places=6)

    def test_a_table_with_no_shares_charges_no_box(self):
        self.assertEqual(self.table_module.fit_box_px([["a"], ["b"]], [], 26.0), 0.0)

    def test_the_strategy_is_off_until_a_book_asks_for_it(self):
        # the page count it costs has to be measured by the book before it is switched on
        with mock.patch.object(self.table_module._config, "STYLE_POLICY", {"quality": {}}):
            self.assertEqual(self.table_module.colgroup([["a"], ["b"], ["c"]]), "")

    def test_the_threshold_and_the_band_come_from_the_configuration(self):
        quality = {"table_fixed_from_cols": 2, "table_col_min_pct": 20, "table_col_max_pct": 60}
        with mock.patch.object(self.table_module._config, "STYLE_POLICY", {"quality": quality}):
            out = self.table_module.colgroup([["a"], ["b"]])
        self.assertIn("<colgroup>", out)
        self.assertIn("width:50.0%", out)

    def test_an_uncoercible_knob_falls_back_to_the_defaults(self):
        quality = {"table_col_min_pct": "eight", "table_fixed_from_cols": "three"}
        with mock.patch.object(self.table_module._config, "STYLE_POLICY", {"quality": quality}):
            self.assertEqual(self.table_module.table_knobs(), (8.0, 45.0, 0))

    def test_a_broken_band_falls_back_to_the_defaults(self):
        from unittest import mock

        quality = {"table_col_min_pct": 90, "table_col_max_pct": 10, "table_fixed_from_cols": 2}
        with mock.patch.object(self.table_module._config, "STYLE_POLICY", {"quality": quality}):
            low, high, fixed_from = self.table_module.table_knobs()
        self.assertEqual((low, high), (8.0, 45.0))
        self.assertEqual(fixed_from, 0)  # the fallback keeps the strategy off


if __name__ == "__main__":
    unittest.main()
