#!/usr/bin/env python3
"""Artifact stability: a metric that leaves its band is reported, a small move is not."""

from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

TAGS = ("layer:audit", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

stability = importlib.import_module("audit.stability")


class MeasureTest(unittest.TestCase):
    def test_a_tree_without_dist_measures_nothing(self):
        # a fresh checkout has no artifacts yet; that is "nothing to compare"
        with mock.patch.object(stability._config, "DIST_DIR", "/nonexistent-dist"):
            self.assertEqual(stability.measure(), {})


class CompareTest(unittest.TestCase):
    def test_a_page_count_that_leaves_its_band_is_reported(self):
        before = {"pdf": {"pages": 800, "bytes": 7000000, "chars": 900000, "cjk": 200000}}
        after = {"pdf": {"pages": 849, "bytes": 7000000, "chars": 900000, "cjk": 200000}}
        problems = stability.compare(after, before)
        self.assertEqual(len(problems), 1)
        self.assertIn("pages 800→849", problems[0])

    def test_a_move_inside_the_band_is_silent(self):
        before = {"pdf": {"pages": 800, "bytes": 7000000, "chars": 900000, "cjk": 200000}}
        after = {"pdf": {"pages": 810, "bytes": 7200000, "chars": 910000, "cjk": 202000}}
        self.assertEqual(stability.compare(after, before), [])

    def test_an_artifact_the_baseline_never_saw_is_reported(self):
        problems = stability.compare({"epub": {"pages": 0}}, {"pdf": {"pages": 1}})
        self.assertTrue(any("基线里没有" in line for line in problems))

    def test_the_round_trip_records_what_it_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "stability.json")
            with mock.patch.object(stability, "baseline_path", return_value=path):
                stability.write_baseline({"pdf": {"pages": 1}})
                self.assertEqual(stability.read_baseline(), {"pdf": {"pages": 1}})
            with open(path, encoding="utf-8") as handle:
                stored = json.load(handle)
            # the file carries the shared envelope, so the baseline inventory can say
            # which gate owns it, what shape it stores, and when it was recorded
            self.assertEqual(stored["artifacts"], {"pdf": {"pages": 1}})
            self.assertEqual(stored["kind"], "records")
            self.assertEqual(stored["gate"], "stability")
            self.assertTrue(stored["updated"])


if __name__ == "__main__":
    unittest.main()
