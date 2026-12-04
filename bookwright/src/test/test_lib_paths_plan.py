#!/usr/bin/env python3
"""`[paths]` resolution: what is required, what falls back, and what may not leave.

The rules live in `lib/_paths.py` because `_config` is close to its line budget, so
they are tested where they live: a required key with no value is an error, a key with
a default is not, and a path is refused when it leaves the tree.
"""

from __future__ import annotations

import importlib
import os
import sys
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

_parallel = importlib.import_module("lib._parallel")


class AdaptiveWorkerTest(unittest.TestCase):
    """A knob is a number, a wish for fewer, or a wish to adapt — nothing else."""

    def test_a_missing_or_broken_knob_adapts(self):
        with mock.patch.object(_parallel, "usable_cpus", return_value=16):
            for setting in (None, "", "many", 0):
                with self.subTest(setting=setting):
                    self.assertEqual(_parallel._adaptive_workers(setting, 4), 4)

    def test_a_negative_knob_is_one_worker(self):
        self.assertEqual(_parallel._adaptive_workers(-3, 4), 1)

    def test_a_positive_knob_is_taken_and_capped(self):
        self.assertEqual(_parallel._adaptive_workers(2, 4), 2)
        self.assertEqual(_parallel._adaptive_workers(9, 4), 4)

    def test_a_small_machine_gets_one_worker_however_it_is_asked(self):
        with mock.patch.object(_parallel, "usable_cpus", return_value=3):
            self.assertEqual(_parallel._adaptive_workers(0, 4), 1)


class RequiredAndFallbackTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.config = _fixture.load_module(self.root, "_config").current()

    def test_a_required_key_with_no_value_is_an_error(self):
        error = importlib.import_module("lib._config").ConfigError
        with self.assertRaises(error):
            self.config._tree_rel("nowhere")

    def test_a_key_with_a_default_uses_it(self):
        self.assertTrue(self.config.diagrams_dir().endswith(os.path.join("assets", "diagrams")))

    def test_an_absolute_value_is_taken_as_it_stands(self):
        absolute = os.path.join(self.root, "docs")
        self.assertEqual(self.config._tree_rel("docs", absolute), absolute)

    def test_a_reference_outside_the_tree_is_refused(self):
        error = importlib.import_module("lib._config").ConfigError
        with self.assertRaises(error):
            self.config._contained(os.path.join(self.root, "..", "outside"), "paths")


if __name__ == "__main__":
    unittest.main()
