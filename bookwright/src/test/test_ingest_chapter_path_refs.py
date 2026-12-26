#!/usr/bin/env python3
"""Re-export contract for the source-unit and call-path reference helpers."""

from __future__ import annotations

import importlib
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

HELPERS = (
    "_clip",
    "_coord",
    "_failure_sample",
    "_file_owner",
    "_file_siblings",
    "_file_units",
    "_invariant_sample",
    "_largest_file",
    "_path_sample",
    "_public_count",
    "_sibling_phrase",
    "_top_unit_anchor",
    "_unit_file",
    "_unit_path_refs",
    "_unit_rows",
    "_zero_entry_units",
)


class ReferenceHelperReexportTest(unittest.TestCase):
    def test_moved_helpers_keep_their_chapter_sections_names(self):
        sections = importlib.import_module("ingest.chapter_sections")
        refs = importlib.import_module("ingest.chapter_path_refs")
        for name in HELPERS:
            with self.subTest(name=name):
                self.assertIs(getattr(sections, name), getattr(refs, name))
