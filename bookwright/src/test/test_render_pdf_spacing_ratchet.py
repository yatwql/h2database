#!/usr/bin/env python3
"""CJK_SPACING: the configured ceiling says what a reader must not see; the recorded
ratio says what this book already reaches, and the tighter one fails the run.

Without the second one a value can drift from 0.017 to 0.049 under an unchanged 0.05
ceiling and nobody notices — the weld did exactly that to this book.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()


class SpacingRatchetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.verify = _fixture.load_module(self.root, "verify_pdf")
        self.baselines = os.path.join(self.root, "data", "baselines")
        os.makedirs(self.baselines, exist_ok=True)

    def record_file(self, payload: dict) -> None:
        with open(os.path.join(self.baselines, "cjk-spacing.json"), "w", encoding="utf-8") as fh:
            json.dump(payload, fh)

    def test_no_record_means_the_configured_ceiling_is_the_only_limit(self):
        with mock.patch.object(self.verify._config, "THRESHOLDS", {"pdf_cjk_spacing_max": 0.05}):
            limit, why = self.verify.spacing_limit("pdf")
        self.assertEqual(limit, 0.05)
        self.assertIn("ceiling", why)

    def test_a_recorded_ratio_below_the_ceiling_becomes_the_limit(self):
        self.record_file({"editions": {"pdf": 0.028}})
        with mock.patch.object(self.verify._config, "THRESHOLDS", {"pdf_cjk_spacing_max": 0.05}):
            limit, why = self.verify.spacing_limit("pdf")
        self.assertEqual(limit, 0.028)
        self.assertIn("ratchet", why)

    def test_a_record_above_the_ceiling_does_not_loosen_it(self):
        self.record_file({"editions": {"pdf": 0.2}})
        with mock.patch.object(self.verify._config, "THRESHOLDS", {"pdf_cjk_spacing_max": 0.05}):
            limit, _why = self.verify.spacing_limit("pdf")
        self.assertEqual(limit, 0.05)

    def test_recording_a_ratio_above_the_ceiling_is_refused(self):
        # the record is a ratchet: writing a reading the gate is meant to fail would
        # ratify the regression. Widening the ceiling is a reviewed configuration edit.
        with mock.patch.object(self.verify._config, "THRESHOLDS", {"pdf_cjk_spacing_max": 0.042}):
            with self.assertRaises(self.verify._errors.ToolError) as caught:
                self.verify.record_spacing("pdf", 0.043)
        self.assertIn("pdf_cjk_spacing_max", str(caught.exception))
        self.assertEqual(self.verify.recorded_spacing("pdf"), 0.0)

    def test_a_ratio_exactly_at_the_ceiling_is_recorded(self):
        with mock.patch.object(self.verify._config, "THRESHOLDS", {"pdf_cjk_spacing_max": 0.042}):
            self.verify.record_spacing("pdf", 0.042)
        self.assertEqual(self.verify.recorded_spacing("pdf"), 0.042)

    def test_the_tolerance_is_read_from_config_with_a_default(self):
        with mock.patch.object(self.verify._config, "THRESHOLDS", {"pdf_cjk_spacing_tolerance": 0.004}):
            self.assertAlmostEqual(self.verify.spacing_tolerance(), 0.004)
        with mock.patch.object(self.verify._config, "THRESHOLDS", {}):
            self.assertAlmostEqual(self.verify.spacing_tolerance(), 0.002)

    def test_a_reading_inside_the_noise_band_above_the_record_still_passes(self):
        # the ratio is read off the whole file, so reflowing a table moves it by a few
        # pairs in a thousand while the justification it tracks has not changed: that is
        # noise around the record, not a regression the ratchet is meant to catch
        self.record_file({"editions": {"pdf-print": 0.019}})
        thresholds = {"pdf_cjk_spacing_max": 0.042, "pdf_cjk_spacing_tolerance": 0.002}
        with mock.patch.object(self.verify._config, "THRESHOLDS", thresholds):
            limit, _why = self.verify.spacing_limit("pdf-print")
            band = self.verify.spacing_tolerance()
        self.assertLessEqual(0.0196, limit + band)
        self.assertGreater(0.0196, limit)

    def test_a_reading_beyond_the_noise_band_still_fails(self):
        self.record_file({"editions": {"pdf-print": 0.019}})
        thresholds = {"pdf_cjk_spacing_max": 0.042, "pdf_cjk_spacing_tolerance": 0.002}
        with mock.patch.object(self.verify._config, "THRESHOLDS", thresholds):
            limit, _why = self.verify.spacing_limit("pdf-print")
            band = self.verify.spacing_tolerance()
        self.assertGreater(0.024, limit + band)

    def test_the_recorded_values_of_both_editions_pass_under_the_configured_ceiling(self):
        # the measured ratios and the tightened ceiling are what a delivery reports; a
        # ceiling below them would turn a green delivery red without anything changing
        self.record_file({"editions": {"pdf": 0.028, "pdf-print": 0.019}})
        with mock.patch.object(self.verify._config, "THRESHOLDS", {"pdf_cjk_spacing_max": 0.042}):
            self.assertAlmostEqual(self.verify.spacing_limit("pdf")[0], 0.028)
            self.assertAlmostEqual(self.verify.spacing_limit("pdf-print")[0], 0.019)

    def test_a_ratio_between_the_record_and_the_ceiling_fails_that_edition_only(self):
        # one ceiling covers both editions, the records differ: 0.035 is over the
        # delivery edition's floor and far over the print edition's even tighter one
        self.record_file({"editions": {"pdf": 0.028, "pdf-print": 0.019}})
        measured = 0.035
        with mock.patch.object(self.verify._config, "THRESHOLDS", {"pdf_cjk_spacing_max": 0.042}):
            self.assertGreater(measured, self.verify.spacing_limit("pdf")[0])
            self.assertGreater(measured, self.verify.spacing_limit("pdf-print")[0])
        # and the same reading is under the configured ceiling either way
        self.assertLess(measured, 0.042)

    def test_the_two_editions_are_recorded_apart(self):
        self.record_file({"editions": {"pdf": 0.028, "pdf-print": 0.019}})
        self.assertEqual(self.verify.recorded_spacing("pdf"), 0.028)
        self.assertEqual(self.verify.recorded_spacing("pdf-print"), 0.019)

    def test_recording_keeps_the_shared_envelope_and_the_other_edition(self):
        self.record_file({"editions": {"pdf": 0.028}})
        path = self.verify.record_spacing("pdf-print", 0.019)
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        self.assertEqual(payload["gate"], "cjk_spacing")
        self.assertEqual(payload["keyed_by"], "edition")
        self.assertEqual(payload["editions"], {"pdf": 0.028, "pdf-print": 0.019})

    def test_a_non_numeric_record_is_not_a_limit(self):
        self.record_file({"editions": {"pdf": "abc"}})
        self.assertEqual(self.verify.recorded_spacing("pdf"), 0.0)

    def test_an_unwritable_record_is_a_reported_error(self):
        # the read may fail (that is the "no record yet" path); the write is the error
        real_open = open

        def open_for_write(path, mode="r", *rest, **kwargs):
            if "w" in mode:
                raise OSError("read-only")
            return real_open(path, mode, *rest, **kwargs)

        with mock.patch("builtins.open", side_effect=open_for_write):
            with self.assertRaises(self.verify._errors.ToolError):
                self.verify.record_spacing("pdf", 0.03)

    def test_the_cli_records_the_measured_ratio(self):
        from render import pdf_text_layer

        class Report:
            failures: list = []
            checks: list = []

        with (
            mock.patch.object(self.verify, "verify", return_value=Report()),
            mock.patch.object(pdf_text_layer, "pdf_readings", return_value=(["text"], 0.031)),
        ):
            self.assertEqual(self.verify.main(["--record-cjk"]), 0)
        self.assertEqual(self.verify.recorded_spacing("pdf"), 0.031)

    def test_the_gate_fails_on_the_tighter_of_record_and_ceiling(self):
        """The verdict is `report.add("CJK_SPACING", spacing <= limit)`, not a literal."""
        from render import pdf_text_layer

        self.record_file({"editions": {"pdf": 0.028}})
        report_cls = self.verify.Report
        shown = {"一": 5, "二": 2}
        with (
            mock.patch.object(self.verify._config, "THRESHOLDS", {"pdf_cjk_spacing_max": 0.042}),
            mock.patch.object(pdf_text_layer, "source_counts", return_value={"一": 3}),
            mock.patch.object(pdf_text_layer, "pdf_readings", return_value=(shown, 0.035)),
        ):
            report = report_cls()
            self.verify._check_text_layer(report, "/tmp/whatever.pdf")
        failed = {name for name, ok, _detail in report.checks if not ok}
        self.assertIn("CJK_SPACING", failed)
        with (
            mock.patch.object(self.verify._config, "THRESHOLDS", {"pdf_cjk_spacing_max": 0.042}),
            mock.patch.object(pdf_text_layer, "source_counts", return_value={"一": 3}),
            mock.patch.object(pdf_text_layer, "pdf_readings", return_value=(shown, 0.028)),
        ):
            report = report_cls()
            self.verify._check_text_layer(report, "/tmp/whatever.pdf")
        failed = {name for name, ok, _detail in report.checks if not ok}
        self.assertNotIn("CJK_SPACING", failed)

    def test_an_unreadable_record_is_not_a_limit(self):
        with open(os.path.join(self.baselines, "cjk-spacing.json"), "w", encoding="utf-8") as fh:
            fh.write("{not json")
        self.assertEqual(self.verify.recorded_spacing("pdf"), 0.0)


if __name__ == "__main__":
    unittest.main()
