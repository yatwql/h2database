#!/usr/bin/env python3
"""Snapshot label resolution: the bare label, the dated name, and the report for an
unknown one."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = os.path.dirname(os.path.dirname(_fixture.TOOLS_DIR))


class SnapshotLabelTest(unittest.TestCase):
    """A snapshot answers to its bare label as well as its dated directory."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "snapshot")
        self.snapshots = os.path.join(self.tmp.name, "snapshots")
        os.makedirs(os.path.join(self.snapshots, "2026-06-11", "manuscript"))
        self.patch = mock.patch.object(self.mod, "SNAPSHOT_ROOT", self.snapshots)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_the_bare_label_resolves_to_the_dated_directory(self):
        self.assertTrue(self.mod.resolve("06-11").endswith("2026-06-11"))

    def test_the_dated_name_still_resolves(self):
        self.assertTrue(self.mod.resolve("2026-06-11"))

    def test_an_unknown_label_is_reported_with_the_known_ones(self):
        path, code = self.mod.require("missing")
        self.assertEqual((path, code), ("", 2))

if __name__ == "__main__":
    unittest.main()
