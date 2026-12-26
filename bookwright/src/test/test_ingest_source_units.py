#!/usr/bin/env python3
"""The moved unit helpers stay reachable through `source_model` under the same names."""

from __future__ import annotations

import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

from ingest import source_model, source_units  # noqa: E402

MOVED_NAMES = (
    "DATA_KINDS",
    "FUNCTION_KINDS",
    "TYPE_KINDS",
    "_units_of",
    "call_degrees",
    "is_substantive_unit",
    "is_test_dependency",
    "is_test_package",
    "is_test_unit",
    "package_public_entries",
    "path_unit_edges",
    "public_api_count",
    "resolve_path_unit",
    "unit_has_method",
    "unit_kind",
    "unit_matches_file",
)


class SourceUnitsReexportTest(unittest.TestCase):
    def test_source_model_reexports_the_same_objects(self):
        for name in MOVED_NAMES:
            with self.subTest(name=name):
                self.assertIs(getattr(source_model, name), getattr(source_units, name))

    def test_unit_kind_normalises_adapter_spellings(self):
        self.assertEqual(source_units.unit_kind({"kind": "struct"}), "type")
        self.assertEqual(source_units.unit_kind({"kind": "method"}), "function")
        self.assertEqual(source_units.unit_kind({"kind": "var"}), "const")
        self.assertEqual(source_units.unit_kind({"kind": ""}), "type")
        self.assertEqual(source_units.unit_kind({"kind": "mystery"}), "unknown")
