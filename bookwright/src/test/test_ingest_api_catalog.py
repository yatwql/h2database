#!/usr/bin/env python3
"""API catalog rendering from a source inventory."""

from __future__ import annotations

import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")
_fixture.ensure_tools_path()


class ApiCatalogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "api_catalog", sub="ingest")

    def test_catalog_lists_packages_units_apis_and_coordinates(self):
        inventory = {
            "packages": {
                "org.example": {
                    "path": "org/example",
                    "classes": [
                        {
                            "name": "Engine",
                            "kind": "type",
                            "public": True,
                            "rel": "org/example/Engine.java",
                            "line": 10,
                            "api": ["run", "stop"],
                            "api_lines": {"run": 20, "stop": 30},
                        }
                    ],
                },
                "org.example.test": {
                    "path": "org/example/test",
                    "classes": [{"name": "EngineTest", "kind": "type", "public": True}],
                },
            }
        }
        text, counts = self.mod._build(inventory)
        self.assertEqual(counts, {"packages": 1, "units": 1, "apis": 2})
        self.assertIn("## org.example", text)
        self.assertIn("### `Engine` — `org/example/Engine.java:10`", text)
        self.assertIn("- `Engine.run` — `org/example/Engine.java:20`", text)
        self.assertNotIn("EngineTest", text)

    def test_write_catalog_is_idempotent(self):
        with mock.patch.object(
            self.mod, "build_catalog", return_value=("x\n", {"packages": 0, "units": 0, "apis": 0})
        ):
            target = self.root + "/data/tmp/catalog.md"
            first = self.mod.write_catalog(target)
            second = self.mod.write_catalog(target)
        self.assertTrue(first["changed"])
        self.assertFalse(second["changed"])


if __name__ == "__main__":
    unittest.main()
