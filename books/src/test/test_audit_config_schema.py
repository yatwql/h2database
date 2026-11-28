#!/usr/bin/env python3
"""The configuration registry: one home per key, one reader per row, no duplicates."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

REPO = os.path.dirname(os.path.dirname(_fixture.TOOLS_DIR))  # books/, the book root


class ConfigSchemaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.registry = _fixture.load_module(self.root, "_config_schema")

    def style(self) -> dict:
        with open(os.path.join(self.root, "data", "config", "style.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def write_style(self, payload: dict) -> None:
        with open(
            os.path.join(self.root, "data", "config", "style.json"), "w", encoding="utf-8"
        ) as fh:
            json.dump(payload, fh)

    def kinds(self, findings: list[dict]) -> list[str]:
        return [item["kind"] for item in findings]

    def test_an_unregistered_key_is_reported(self):
        payload = self.style()
        payload["quality"]["no_such_knob"] = 1
        self.write_style(payload)
        findings = self.registry.findings()
        self.assertIn("UNREGISTERED", self.kinds(findings))
        self.assertTrue(any(item["key"] == "quality.no_such_knob" for item in findings), findings)

    def test_an_open_table_takes_free_keys(self):
        payload = self.style()
        payload.setdefault("style_rules", {})["terminology"] = [{"term": "X", "use": "Y"}]
        self.write_style(payload)
        findings = self.registry.findings()
        self.assertFalse(any(item["key"].startswith("style_rules.") for item in findings), findings)

    def test_a_key_declared_in_two_files_is_duplicated(self):
        # `index_main_min` lives in style.json [thresholds]; declaring it in book.toml too
        # is exactly the ambiguity the rule is about
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n[thresholds]\nindex_main_min = 2\n")
        findings = self.registry.findings()
        self.assertIn("DUPLICATE", self.kinds(findings))

    def test_a_registry_row_without_a_reader_is_reported(self):
        payload = self.registry.schema()
        payload["entries"]["style.json"]["quality.max_table_rows"] = ""
        with mock.patch.object(self.registry, "schema", return_value=payload):
            findings = self.registry.findings()
        self.assertIn("READERLESS", self.kinds(findings))

    def test_the_gate_exits_non_zero_with_findings(self):
        payload = self.style()
        payload["quality"]["no_such_knob"] = 1
        self.write_style(payload)
        code, out = _fixture.run_inproc(self.root, "audit/config_schema.py")
        self.assertEqual(code, 1, out[-300:])
        self.assertIn("no_such_knob", out)

    def test_the_gate_passes_on_this_repository(self):
        code, out = _fixture.run_inproc(REPO, "audit/config_schema.py")
        self.assertEqual(code, 0, out[-400:])


if __name__ == "__main__":
    unittest.main()
