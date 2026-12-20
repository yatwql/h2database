"""The layout object is the single place density numbers are read and checked."""

from __future__ import annotations

import json
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

# imported dynamically: the test path is set up above, at runtime
_layout = __import__("lib.layout", fromlist=["DEFAULTS", "Layout"])
DEFAULTS = _layout.DEFAULTS
Layout = _layout.Layout
_layout_typescale = _layout.TypeScale


class LayoutDefaultsTest(unittest.TestCase):
    def test_an_empty_mapping_yields_the_documented_defaults(self):
        layout, problems = Layout.from_mapping({})
        self.assertEqual(problems, [])
        self.assertEqual(layout.body_px, DEFAULTS["layout_body_px"])
        self.assertEqual(layout.spacing_scale, DEFAULTS["layout_spacing_scale"])

    def test_a_missing_mapping_behaves_like_an_empty_one(self):
        layout, problems = Layout.from_mapping(None)
        self.assertEqual(problems, [])
        self.assertEqual(layout.code_px, DEFAULTS["layout_code_px"])


class LayoutKeyListTest(unittest.TestCase):
    """One list of layout keys: the profile file, and nothing beside it."""

    def test_the_published_keys_are_exactly_what_the_file_declares(self):
        # the registry derives its rows from `KEYS`, so a key that reached the file
        # without reaching the tuple would be a key a book may write but the gate
        # rejects — the defect this list exists to stop
        with open(_layout.LAYOUT_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
        declared = {key for profile in data["profiles"].values() for key in profile}
        declared |= set(data["print"])
        self.assertEqual(set(_layout.KEYS) - {_layout.PROFILE_KEY}, declared)
        self.assertIn(_layout.PROFILE_KEY, _layout.KEYS)
        self.assertEqual(len(_layout.KEYS), len(set(_layout.KEYS)), "duplicate key")

    def test_a_print_knob_takes_the_books_value_and_otherwise_the_packaged_one(self):
        self.assertEqual(
            _layout.print_knob({}, "layout_print_lead_target"),
            _layout.PRINT_DEFAULTS["layout_print_lead_target"],
        )
        self.assertEqual(
            _layout.print_knob({"layout_print_lead_target": 0.1}, "layout_print_lead_target"), 0.1
        )
        # an explicit zero is a value, not "unset": the old `or 0.4` read it as unset
        self.assertEqual(
            _layout.print_knob({"layout_print_lead_target": 0}, "layout_print_lead_target"), 0
        )
        self.assertEqual(
            _layout.print_knob({"layout_print_adaptive": True}, "layout_print_adaptive"), True
        )


class LayoutCoercionTest(unittest.TestCase):
    def test_numbers_are_coerced_from_strings(self):
        layout, problems = Layout.from_mapping({"layout_spacing_scale": "0.7"})
        self.assertEqual(problems, [])
        self.assertAlmostEqual(layout.spacing_scale, 0.7)

    def test_an_integer_field_is_rounded_back_to_int(self):
        layout, _problems = Layout.from_mapping({"layout_body_px": "15"})
        self.assertIsInstance(layout.body_px, int)
        self.assertEqual(layout.body_px, 15)

    def test_a_non_numeric_value_keeps_the_default_and_is_reported(self):
        layout, problems = Layout.from_mapping({"layout_body_px": "big"})
        self.assertEqual(layout.body_px, DEFAULTS["layout_body_px"])
        self.assertTrue(any("layout_body_px" in p for p in problems))

    def test_a_value_outside_the_range_keeps_the_default_and_is_reported(self):
        layout, problems = Layout.from_mapping({"layout_code_px": 99})
        self.assertEqual(layout.code_px, DEFAULTS["layout_code_px"])
        self.assertTrue(any("layout_code_px" in p for p in problems))

    def test_a_blank_string_keeps_the_default(self):
        layout, problems = Layout.from_mapping({"layout_page_margin": "   "})
        self.assertEqual(layout.page_margin, DEFAULTS["layout_page_margin"])
        self.assertTrue(problems)


class LayoutSpacingTest(unittest.TestCase):
    def test_every_gap_is_multiplied_by_the_scale(self):
        layout, _ = Layout.from_mapping({"layout_para_gap_em": 1.0, "layout_spacing_scale": 0.5})
        self.assertEqual(layout.gap("para_gap_em"), "0.5em")

    def test_the_page_rule_takes_size_and_margin_from_the_config(self):
        layout, _ = Layout.from_mapping(
            {"layout_page_size": "B5", "layout_page_margin": "18mm 16mm"}
        )
        css = layout.apply("  @page { size: A4; margin: 24mm 20mm; }")
        self.assertIn("size: B5", css)
        self.assertIn("margin: 18mm 16mm", css)

    def test_describe_lists_every_field_for_the_build_log(self):
        layout, _ = Layout.from_mapping({})
        text = layout.describe()
        self.assertIn("body_px=", text)
        self.assertIn("spacing_scale=", text)


class TypeScaleTest(unittest.TestCase):
    """The shared half is relative; the paged half stays on the page."""

    def setUp(self):
        self.layout = Layout.from_mapping({"layout_body_px": 16, "layout_epub_code_em": 0.85})[0]

    def test_the_shared_scale_is_expressed_in_em(self):
        scale = self.layout.typescale()
        self.assertEqual(scale.css_substitutions()["font-size: 0.85em;"], "font-size: 0.85em;")
        self.assertTrue(scale.gap("para_gap_em").endswith("em"))

    def test_page_dimensions_are_kept_out_of_the_shared_scale(self):
        self.assertFalse(hasattr(self.layout.typescale(), "page_size"))
        self.assertEqual(self.layout.geometry().page_size, "A4")

    def test_spacing_scale_moves_the_gaps_and_nothing_else(self):
        tight = Layout.from_mapping({"layout_spacing_scale": 0.5})[0]
        self.assertEqual(tight.typescale().gap("para_gap_em"), "0.4em")
        self.assertEqual(tight.typescale().heading_em, self.layout.typescale().heading_em)

    def test_the_scale_reaches_the_stylesheet(self):
        css = "h1 { font-size: 1.6em; }\npre { font-size: 0.85em; }"
        scaled = self.layout.typescale().apply(css)
        self.assertIn("font-size: 1.6em", scaled)
        self.assertIn("font-size: 0.85em", scaled)


class BodySizeDerivationTest(unittest.TestCase):
    """The body size follows the reading density, not a hard-coded pixel count."""

    def test_an_explicit_size_wins(self):
        layout = Layout.from_mapping({"layout_body_px": 15})[0]
        self.assertEqual(layout.body_size_px(), 15)

    def test_zero_derives_the_size_from_the_column_and_the_line_length(self):
        layout = Layout.from_mapping(
            {"layout_body_px": 0, "layout_column_px": 800, "layout_chars_per_line": 40}
        )[0]
        self.assertEqual(layout.body_size_px(), 20)

    def test_a_derived_size_stays_inside_the_readable_range(self):
        wide = Layout.from_mapping(
            {"layout_body_px": 0, "layout_column_px": 1600, "layout_chars_per_line": 20}
        )[0]
        self.assertLessEqual(wide.body_size_px(), 24)
        narrow = Layout.from_mapping(
            {"layout_body_px": 0, "layout_column_px": 480, "layout_chars_per_line": 80}
        )[0]
        self.assertGreaterEqual(narrow.body_size_px(), 8)

    def test_with_neither_key_configured_the_sheet_is_the_input(self):
        """The size used to be read off the column, which is this function times the
        line length: with both keys unset the pair recursed, so a book that configured
        nothing crashed instead of deriving anything."""
        layout = Layout.from_mapping(
            {"layout_body_px": 0, "layout_column_px": 0, "layout_chars_per_line": 40}
        )[0]
        expected = int(layout.sheet_width_px() / 40)  # the solve rounds down
        self.assertEqual(layout.body_size_px(), expected)
        self.assertGreater(layout.body_size_px(), 0)

    def test_the_derived_column_never_exceeds_the_sheet(self):
        # the solve rounds down, so the reading measure cannot buy a text block wider
        # than the margins leave
        for measure in (30, 36, 40, 45, 52):
            layout = Layout.from_mapping(
                {"layout_body_px": 0, "layout_column_px": 0, "layout_chars_per_line": measure}
            )[0]
            self.assertLessEqual(layout.column(), layout.sheet_width_px() + 1)

    def test_the_floor_and_the_sheet_never_disagree_silently(self):
        """The floor may raise the size; it may not push the column past the paper.

        Both are documented promises, so the resolution is explicit: the sheet wins and
        the measure conflict is what gets reported.
        """
        floored = Layout.from_mapping(
            {
                "layout_body_px": 0,
                "layout_column_px": 0,
                "layout_chars_per_line": 45,
                "layout_body_min_ratio": 1.0,
            }
        )[0]
        self.assertLessEqual(floored.column(), floored.sheet_width_px() + 1)
        # an out-of-band measure is reported rather than bought with a wider column
        wide = Layout.from_mapping(
            {"layout_body_px": 0, "layout_column_px": 0, "layout_chars_per_line": 80}
        )[0]
        self.assertTrue(wide.measure_problems())

    def test_an_explicit_column_is_not_overridden_by_the_sheet(self):
        # the sheet floor is a rule about deriving a size, not about a column the book
        # asked for: mixing them made an explicit column print larger than it asked
        layout = Layout.from_mapping(
            {"layout_page_size": "B4", "layout_column_px": 420, "layout_chars_per_line": 40}
        )[0]
        self.assertEqual(layout.body_size_px(), 10)
        self.assertFalse([p for p in layout.measure_problems() if "区间" in p])

    def test_the_page_leading_comes_from_the_lead_ratio(self):
        layout = Layout.from_mapping({"layout_lead_ratio": 0.4})[0]
        self.assertEqual(layout.body_line_height(), 1.4)

    def test_the_reflowable_leading_is_its_own_value(self):
        # a reader may zoom, so the EPUB keeps a roomier leading than the page
        layout = Layout.from_mapping({"layout_lead_ratio": 0.4, "layout_epub_line_height": 1.6})[0]
        self.assertEqual(layout.typescale().body_line_height, 1.6)
        self.assertEqual(layout.body_line_height(), 1.4)


class PageGeometryTest(unittest.TestCase):
    """Page size and margin shorthand, as an author may write them."""

    def test_a_page_size_given_as_two_lengths_is_measured(self):
        layout = Layout.from_mapping({"layout_page_size": "210x297"})[0]
        self.assertEqual(layout.page_size_mm(), (210.0, 297.0))

    def test_an_unmeasurable_page_size_falls_back_to_a4(self):
        layout = Layout.from_mapping({"layout_page_size": "AxB"})[0]
        self.assertEqual(layout.page_size_mm(), (210.0, 297.0))

    def test_the_type_scale_describes_itself_for_the_build_log(self):
        text = Layout.from_mapping({})[0].typescale().describe()
        self.assertIn("type: body=", text)
        self.assertIn("spacing_scale=", text)

    def test_a_code_block_without_its_own_leading_follows_the_prose(self):
        layout = Layout.from_mapping({"layout_code_line_height": 0, "layout_lead_ratio": 0.4})[0]
        self.assertEqual(layout.code_line_height_value(), layout.body_line_height())

    def test_a_configured_code_leading_wins_over_the_prose(self):
        layout = Layout.from_mapping({"layout_code_line_height": 1, "layout_lead_ratio": 0.4})[0]
        self.assertEqual(layout.code_line_height_value(), 1.0)


class PrintColumnTest(unittest.TestCase):
    """The printed column is measured against the sheet, not chosen by hand."""

    def test_the_column_is_the_reading_measure_times_the_body_size(self):
        layout = Layout.from_mapping(
            {"layout_page_size": "A4", "layout_body_px": 16, "layout_chars_per_line": 42}
        )[0]
        self.assertEqual(layout.print_column(), 42 * 16)

    def test_the_margin_is_what_the_column_leaves(self):
        layout = Layout.from_mapping(
            {
                "layout_page_size": "A4",
                "layout_body_px": 16,
                "layout_chars_per_line": 42,
                "layout_page_margin": "24mm 20mm",
            }
        )[0]
        _vertical, horizontal = layout.print_margins_mm()
        # 210mm - 42 x 16px / 96dpi = 210 - 177.8 = 32.2mm, so 16.1mm each side
        self.assertAlmostEqual(horizontal, 16.1, delta=0.1)
        self.assertAlmostEqual(layout.printable_width_px(), 672, delta=1)

    def test_a_narrower_measure_widens_the_margins(self):
        layout = Layout.from_mapping(
            {"layout_page_size": "A4", "layout_body_px": 16, "layout_chars_per_line": 30}
        )[0]
        self.assertEqual(layout.print_column(), 480)
        self.assertAlmostEqual(layout.print_margins_mm()[1], (210 - 127) / 2, delta=0.1)

    def test_a_measure_wider_than_the_floor_shrinks_to_the_floor(self):
        layout = Layout.from_mapping(
            {
                "layout_page_size": "A4",
                "layout_body_px": 16,
                "layout_chars_per_line": 60,
                "layout_print_margin_min_mm": 16,
            }
        )[0]
        # 60 x 16 = 960px does not fit A4 at 16mm margins, so the column gives way
        self.assertLess(layout.print_column(), 960)
        self.assertEqual(layout.print_margins_mm()[1], 16.0)
        self.assertLessEqual(layout.print_column(), layout.printable_width_px() + 1)

    def test_an_explicit_column_overrides_the_measure(self):
        layout = Layout.from_mapping({"layout_column_px": 720})[0]
        self.assertEqual(layout.column(), 720)

    def test_the_page_margin_names_what_the_column_leaves(self):
        layout = Layout.from_mapping(
            {"layout_page_size": "A4", "layout_body_px": 16, "layout_chars_per_line": 42}
        )[0]
        self.assertEqual(layout.print_page_margin(), "24.0mm 16.1mm")

    def test_the_vertical_margin_is_the_configured_one(self):
        layout = Layout.from_mapping({"layout_page_margin": "30mm 20mm"})[0]
        self.assertEqual(layout.print_margins_mm()[0], 30.0)

    def test_four_configured_margins_still_only_lend_the_vertical_one(self):
        layout = Layout.from_mapping({"layout_page_margin": "10mm 12mm 14mm 16mm"})[0]
        self.assertEqual(layout.print_margins_mm()[0], 10.0)

    def test_a_named_size_or_an_explicit_one_both_resolve(self):
        self.assertEqual(
            Layout.from_mapping({"layout_page_size": "B5"})[0].page_size_mm(), (176.0, 250.0)
        )
        explicit = Layout.from_mapping({"layout_page_size": "200mmx300mm"})[0]
        self.assertEqual(explicit.page_size_mm(), (200.0, 300.0))

    def test_an_unknown_size_falls_back_to_a4(self):
        self.assertEqual(
            Layout.from_mapping({"layout_page_size": "tabloid-ish"})[0].page_size_mm(),
            (210.0, 297.0),
        )

    def test_a_broken_margin_does_not_break_the_fit(self):
        layout = Layout.from_mapping({"layout_page_margin": "wide"})[0]
        self.assertEqual(layout.print_margins_mm()[0], 0.0)
        self.assertGreater(layout.printable_width_px(), 0)

    def test_the_column_is_derived_unless_configured(self):
        derived = Layout.from_mapping({"layout_page_size": "A4"})[0]
        self.assertEqual(derived.column(), derived.chars_per_line * derived.body_size_px())
        self.assertEqual(derived.print_column(), derived.column())

    def test_the_code_size_shrinks_until_the_widest_line_fits(self):
        layout = Layout.from_mapping(
            {"layout_page_size": "A4", "layout_page_margin": "24mm 20mm", "layout_code_px": 10}
        )[0]
        # 100 columns at the screen size need 600px and the sheet has 642px
        self.assertEqual(layout.print_code_px(100), 10)
        # a long line cannot fit at the screen size, so the type follows it down
        narrow = layout.print_code_px(150)
        self.assertLess(narrow, 10)
        self.assertLessEqual(
            150 * layout.print_mono_advance * narrow, layout.printable_width_px() + 1.0
        )

    def test_the_code_size_never_drops_below_the_readable_floor(self):
        layout = Layout.from_mapping({"layout_print_code_min_px": 8})[0]
        self.assertEqual(layout.print_code_px(400), 8.0)

    def test_below_the_floor_the_column_wraps_instead(self):
        layout = Layout.from_mapping({"layout_print_code_min_px": 8})[0]
        self.assertTrue(layout.print_wraps(400))
        self.assertFalse(Layout().print_wraps(100))

    def test_the_wrap_knob_forces_wrapping(self):
        layout = Layout.from_mapping({"layout_print_wrap": 1})[0]
        self.assertTrue(layout.print_wraps(10))

    def test_the_wrap_knob_wraps_a_budget_line_that_otherwise_fits(self):
        """The switch is about the block, not about the fit.

        `print_wraps(100)` is False on the sheet alone; with the key set, the same
        line wraps, because one wide block scales the whole part it is printed in.
        """
        self.assertFalse(Layout().print_wraps(100))
        forced = Layout.from_mapping({"layout_print_wrap": 1})[0]
        self.assertTrue(forced.print_wraps(100))

    def test_a_wide_block_is_fitted_to_the_column_and_a_narrow_one_is_not(self):
        """The block gives, not the chapter: `cells * advance * size <= column`."""
        layout = Layout.from_mapping({"layout_code_px": 10})[0]
        listing = layout.print_code_px(100)
        self.assertIsNone(layout.print_block_fit(20, listing))
        fitted = layout.print_block_fit(130, listing)
        self.assertIsNotNone(fitted)
        self.assertLess(fitted, listing)
        self.assertLessEqual(130 * layout.print_mono_advance * fitted, layout.print_column() + 0.01)

    def test_a_block_is_never_fitted_below_the_readable_floor(self):
        """Past the floor the block stays as it is: a size nobody can read is not a fit."""
        layout = Layout.from_mapping({"layout_print_code_min_px": 6})[0]
        self.assertEqual(layout.print_block_fit(10_000, 16), 6.0)

    def test_a_table_is_fitted_against_the_body_size_it_inherits(self):
        layout = Layout.from_mapping({"layout_body_px": 16, "layout_chars_per_line": 40})[0]
        self.assertIsNone(layout.print_block_fit(10, layout.body_size_px()))
        fitted = layout.print_block_fit(120, layout.body_size_px())
        self.assertIsNotNone(fitted)
        self.assertLess(fitted, layout.body_size_px())

    def test_a_diagram_of_box_glyphs_is_charged_one_em_a_cell(self):
        """The face that draws `│` draws it as wide as `中`, not as wide as `x`.

        Charging a box-drawing glyph the mono advance computes a 97-cell diagram at 582px
        where paper shows 970px, so the fit never fires and the chapter it sits in is
        scaled instead — the case this arithmetic exists to get right.
        """
        layout = Layout.from_mapping({"layout_code_px": 10})[0]
        line = "│" * 97
        listing = layout.print_code_px(97)
        fitted = layout.print_fit_for_text(line, listing)
        self.assertIsNotNone(fitted)
        self.assertLessEqual(97 * fitted, layout.print_column() + 0.01)
        # the cell count the old model used put the same diagram *under* the column, so
        # it was never fitted while paper showed it overflowing
        self.assertGreater(97 * listing, layout.print_column())
        self.assertLess(97 * layout.print_mono_advance * listing, layout.print_column())

    def test_a_hundred_ascii_columns_still_fit_without_a_fit(self):
        """The line the width budget was solved for is not touched: it already fits."""
        layout = Layout()
        listing = layout.print_code_px(100)
        self.assertIsNone(layout.print_fit_for_text("x" * 100, listing))

    def test_a_cjk_cell_is_charged_one_em_and_an_ascii_cell_the_advance(self):
        layout = Layout.from_mapping({"layout_body_px": 16, "layout_chars_per_line": 40})[0]
        self.assertAlmostEqual(
            layout.print_text_em("中文中文中" + "a" * 10),
            5 + 10 * layout.print_mono_advance,
        )

    def test_tabs_and_multiline_text_are_measured_at_the_widest_line(self):
        layout = Layout.from_mapping({"layout_body_px": 16, "layout_chars_per_line": 40})[0]
        self.assertAlmostEqual(
            layout.print_text_em("\t"), layout.print_text_em(" " * 8)
        )
        self.assertGreater(layout.print_text_em("\t"), layout.print_text_em("x"))
        self.assertAlmostEqual(
            layout.print_text_em("a\n" + "b" * 20), layout.print_text_em("b" * 20)
        )

    def test_a_tables_fixed_box_is_charged_against_the_column(self):
        """Padding and border are pixels: the fit has to pay for them before the text.

        `box` 26px is the printed cell's own horizontal padding and border. A table whose
        text product equals the column *including* that box fits exactly — the case the
        old arithmetic called a fit while the cell's own box left the page.
        """
        layout = Layout.from_mapping({"layout_body_px": 16, "layout_chars_per_line": 40})[0]
        column = layout.print_column()
        box = 26.0
        em = 60.0
        size = (column - box) / em  # text + box fills the column exactly
        self.assertIsNone(layout.print_block_fit(em / layout.print_mono_advance, size, box))
        # a hair wider than the same column and the block is fitted below the size
        fitted = layout.print_block_fit(em / layout.print_mono_advance + 1, size, box)
        self.assertIsNotNone(fitted)
        self.assertLess(fitted, size)
        self.assertLessEqual((em + layout.print_mono_advance) * fitted + box, column + 0.01)

    def test_a_fit_that_ignores_the_box_is_larger_than_the_column_allows(self):
        """Without the box the same table resolves to a size that still overflows."""
        layout = Layout.from_mapping({"layout_body_px": 16, "layout_chars_per_line": 40})[0]
        column = layout.print_column()
        cells, box = 124.0, 26.0
        with_box = layout.print_block_fit(cells, 16, box)
        without = layout.print_block_fit(cells, 16)
        self.assertIsNotNone(with_box)
        self.assertIsNotNone(without)
        # the type alone fits at `without`; the cell box is what made it overflow
        self.assertLessEqual(cells * layout.print_mono_advance * without, column + 0.01)
        self.assertGreater(cells * layout.print_mono_advance * without + box, column)
        self.assertLess(with_box, without)

    def test_the_fit_never_goes_below_the_readable_floor(self):
        layout = Layout.from_mapping({"layout_print_code_min_px": 6})[0]
        self.assertEqual(layout.print_fit_for_em(10_000, 16), 6.0)

    def test_a_block_the_floor_cannot_rescue_is_reported_as_still_overflowing(self):
        """A clamped fit is emitted, and the caller is told it is still too wide.

        It is not silent: the sheet prints that block at the readable minimum and the
        renderer names it, because a block nobody can read is a redraw, not a fit.
        """
        layout = Layout.from_mapping({"layout_print_code_min_px": 6})[0]
        self.assertTrue(layout.print_fit_overflows(10_000, 16))
        self.assertTrue(layout.print_text_fit_overflows("│" * 4000, 16))
        # a block that fits, and one already at or below the floor, are not overflows
        self.assertFalse(layout.print_fit_overflows(10, 16))
        self.assertFalse(layout.print_fit_overflows(10_000, 6))

    def test_a_table_row_is_judged_by_the_run_it_cannot_break(self):
        """A row breaks at its dividers and inside a cell, so the row is not what overflows.

        The printed sheet sets table cells with `overflow-wrap: anywhere`
        (`render/html_shell.py`), so a row of paths is as narrow as its one longest run.
        Charging the whole row would keep naming a table the sheet has already brought
        inside the column, and the reading would stay blind to the real trigger.
        """
        layout = Layout.from_mapping({"layout_print_code_min_px": 6})[0]
        path = "`org/h2/expression/IntervalOperation.java:199`"
        row = "| " + " | ".join([path] * 3) + " |"
        # the three paths together are wider than the column, and each one is not
        self.assertGreater(layout.print_text_em(row) * 16, layout.print_column())
        self.assertLess(layout.print_text_em(path) * 16, layout.print_column())
        self.assertFalse(layout.print_text_fit_overflows(row, 16))

    def test_a_table_cell_holding_a_run_wider_than_the_column_still_overflows(self):
        """A single run has nowhere to break, and that is the table that must be redrawn."""
        layout = Layout.from_mapping({"layout_print_code_min_px": 6})[0]
        self.assertTrue(layout.print_text_fit_overflows(f"| 入口 | {'x' * 100} |", 16))

    def test_the_floor_is_the_one_base_json_and_the_layout_file_agree_on(self):
        """One default: the key is read from `base.json [toolchain]`, and the packaged
        layout file ships the same number instead of a second copy in the code."""
        # the book-free import is deliberate: this is the one case that asks what the
        # book actually declares, beside what the packaged file defaults to
        from lib import _config  # noqa: PLC0415 - importing the config loads a book

        thresholds = _config.THRESHOLDS
        self.assertEqual(
            float(thresholds["layout_print_code_min_px"]),
            float(_layout.PRINT_DEFAULTS["layout_print_code_min_px"]),
        )
        self.assertEqual(Layout().print_code_min_px, int(thresholds["layout_print_code_min_px"]))


class MeasureTest(unittest.TestCase):
    """The reading measure is `em` per line: font-, OS- and book-independent."""

    def test_the_measure_is_em_per_line(self):
        layout = Layout.from_mapping({"layout_body_px": 16, "layout_chars_per_line": 40})[0]
        self.assertEqual(layout.measure_em(), 40.0)

    def test_a_bigger_face_keeps_the_measure_and_widens_the_column(self):
        small = Layout.from_mapping({"layout_body_px": 12, "layout_chars_per_line": 40})[0]
        large = Layout.from_mapping({"layout_body_px": 14, "layout_chars_per_line": 40})[0]
        self.assertEqual(small.measure_em(), 40.0)
        self.assertEqual(large.measure_em(), 40.0)
        self.assertGreater(large.column(), small.column())

    def test_a_face_too_big_for_the_sheet_loses_the_measure_not_the_margin(self):
        # 40em at 18px is 720px; A4 keeps 16mm margins, so the column gives way
        layout = Layout.from_mapping({"layout_body_px": 18, "layout_chars_per_line": 40})[0]
        self.assertLess(layout.measure_em(), 40.0)
        self.assertEqual(layout.print_margins_mm()[1], 16.0)
        self.assertTrue(layout.measure_problems())

    def test_the_default_measure_lies_inside_the_band(self):
        self.assertEqual(Layout().measure_problems(), [])

    def test_a_measure_outside_the_band_is_reported(self):
        tight = Layout.from_mapping({"layout_chars_per_line": 20})[0]
        self.assertTrue(any("阅读区间" in p for p in tight.measure_problems()))
        wide = Layout.from_mapping({"layout_chars_per_line": 80})[0]
        self.assertTrue(any("阅读区间" in p for p in wide.measure_problems()))

    def test_a_column_wider_than_the_sheet_is_reported(self):
        # an override that ignores the paper: reported, and the column is clipped
        layout = Layout.from_mapping(
            {
                "layout_column_px": 900,
                "layout_chars_per_line_min": 0,
                "layout_chars_per_line_max": 200,
            }
        )[0]
        self.assertTrue(any("可印宽度" in p for p in layout.measure_problems()))
        self.assertLessEqual(layout.print_column(), layout.printable_width_px() + 1)


class DefaultsIdentityTest(unittest.TestCase):
    """A default layout must derive the default scale: identity, not a second copy.

    Two tables of defaults drift apart silently. Asserting that the derived object
    equals the dataclass's own defaults turns any second copy into a failing test
    instead of a slow divergence nobody notices.
    """

    def test_the_default_layout_derives_the_default_scale(self):
        self.assertEqual(_layout_typescale.from_layout(Layout()), _layout_typescale())

    def test_the_default_layout_derives_the_default_geometry(self):
        geometry = Layout().geometry()
        self.assertEqual(geometry.page_size, DEFAULTS["layout_page_size"])
        self.assertEqual(geometry.body_px, Layout().body_size_px())
        self.assertEqual(geometry.code_px, DEFAULTS["layout_code_px"])

    def test_the_scale_and_geometry_do_not_share_paged_fields(self):
        self.assertFalse(hasattr(_layout_typescale(), "page_size"))
        self.assertFalse(hasattr(Layout().geometry(), "heading_em"))


class LayoutProfileTest(unittest.TestCase):
    """Density defaults are data: a book names a profile, then overrides single keys."""

    def test_a_profile_is_resolvable(self):
        named, problems = Layout.from_mapping({"layout_profile": "reading"})
        self.assertEqual(problems, [])
        self.assertEqual(named, Layout.from_mapping({})[0])

    def test_every_profile_declares_the_same_keys(self):
        # two profiles that drifted apart would render two different books from one
        # name, so each carries every per-profile key or it is a broken install
        shapes = {tuple(sorted(profile)) for profile in _layout.PROFILES.values()}
        per_profile = tuple(sorted(set(DEFAULTS) - set(_layout.PRINT_ONLY_KEYS)))
        self.assertEqual(shapes, {per_profile})

    def test_a_print_only_key_is_defaulted_once_not_per_profile(self):
        """The print-only defaults are the `print` block's, not one copy per profile.

        Two copies of the same number are two places to edit and one to forget; the
        default is resolved from the block and the profiles do not carry the key.
        """
        self.assertIn("layout_print_code_min_px", _layout.PRINT_ONLY_KEYS)
        self.assertEqual(
            DEFAULTS["layout_print_code_min_px"],
            _layout.PRINT_DEFAULTS["layout_print_code_min_px"],
        )
        for profile in _layout.PROFILES.values():
            self.assertNotIn("layout_print_code_min_px", profile)

    def test_an_explicit_key_beats_the_profile(self):
        layout, problems = Layout.from_mapping(
            {"layout_profile": "compact", "layout_chars_per_line": 40}
        )
        self.assertEqual(problems, [])
        self.assertEqual(layout.chars_per_line, 40)
        # the rest of the profile is still in force
        self.assertEqual(layout.body_max_px, _layout.PROFILES["compact"]["layout_body_max_px"])

    def test_an_unknown_profile_is_reported_and_the_default_is_used(self):
        layout, problems = Layout.from_mapping({"layout_profile": "tiny"})
        self.assertTrue(any(_layout.PROFILE_KEY in p for p in problems), problems)
        self.assertEqual(layout, Layout.from_mapping({})[0])

    def test_the_compact_profile_sets_a_smaller_measure_than_the_reading_one(self):
        """Denser means smaller type on the same sheet, and a narrower column.

        The measure grows in `em` (more characters per line); what shrinks is the type
        it is measured in, which is the same statement from the reader's side.
        """
        reading = Layout.from_mapping({})[0]
        compact = Layout.from_mapping({"layout_profile": "compact"})[0]
        self.assertLess(compact.body_size_px(), reading.body_size_px())
        self.assertLess(compact.column(), reading.column())
        self.assertGreater(compact.chars_per_line, reading.chars_per_line)
        self.assertEqual(compact.measure_problems(), [])


if __name__ == "__main__":
    unittest.main()
