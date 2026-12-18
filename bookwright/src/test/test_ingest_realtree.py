#!/usr/bin/env python3
"""Real-tree digest snapshot replay: normalization, hash and field-level diff."""

from __future__ import annotations

import importlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

realtree = importlib.import_module("ingest.realtree")


class SnapshotNormalizationTest(unittest.TestCase):
    def test_roots_versions_and_timestamps_are_dropped_at_every_level(self):
        inventory = {
            "root": "/abs/tree",
            "source_version": "1.0",
            "updated_at": "2026-01-01",
            "source_digest": "abc",
            "packages": {
                "p": {
                    "root": "/abs/tree/p",
                    "files": 1,
                    "classes": [{"root": "/abs", "name": "A"}],
                }
            },
        }
        normalized = realtree.normalize(inventory)
        self.assertNotIn("root", normalized)
        self.assertNotIn("source_version", normalized)
        self.assertNotIn("updated_at", normalized)
        self.assertEqual(normalized["source_digest"], "abc")
        package = normalized["packages"]["p"]
        self.assertNotIn("root", package)
        self.assertNotIn("root", package["classes"][0])
        self.assertEqual(package["classes"][0]["name"], "A")

    def test_hash_is_stable_across_key_order_and_sensitive_to_values(self):
        first = {"packages": {"p": {"lines": 1, "files": 2}}}
        second = {"packages": {"p": {"files": 2, "lines": 1}}}
        changed = {"packages": {"p": {"files": 2, "lines": 3}}}
        self.assertEqual(realtree.inventory_hash(first), realtree.inventory_hash(second))
        self.assertNotEqual(realtree.inventory_hash(first), realtree.inventory_hash(changed))

    def test_field_diff_names_changed_added_deleted_and_list_lengths(self):
        before = {"a": 1, "gone": True, "items": [{"name": "A"}, {"name": "B"}]}
        after = {"a": 2, "items": [{"name": "A"}], "new": "x"}
        rows = realtree.field_diff(before, after)
        joined = "\n".join(rows)
        self.assertIn("a: 1 -> 2", joined)
        self.assertIn("gone: (删除) true", joined)
        self.assertIn("new: (新增) \"x\"", joined)
        self.assertIn("items[]: 长度 2 -> 1", joined)


class SnapshotCompareTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.snapshot = os.path.join(self.tmp.name, "realtree", "go-digest.json")
        self.inventory = {
            "root": "/abs/secret",
            "source_version": "v1",
            "updated_at": "2026-01-01",
            "packages": {"p": {"files": 1, "summary": "one"}},
        }

    def run_compare(self, inventory: dict, update: bool = False) -> tuple[int, str]:
        output = io.StringIO()
        errors = io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = realtree.compare_or_save(
                inventory, self.snapshot, update=update, label="（go）"
            )
        return code, output.getvalue() + errors.getvalue()

    def test_first_run_saves_a_sanitized_snapshot_and_second_run_is_clean(self):
        code, output = self.run_compare(self.inventory)
        self.assertEqual(code, 0)
        self.assertIn("snapshot ->", output)
        with open(self.snapshot, encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("/abs/secret", text)
        self.assertNotIn("source_version", text)
        self.assertNotIn("updated_at", text)
        code, output = self.run_compare(self.inventory)
        self.assertEqual(code, 0)
        self.assertIn("一致", output)

    def test_changed_field_reports_hash_and_leaf_path(self):
        self.run_compare(self.inventory)
        changed = json.loads(json.dumps(self.inventory))
        changed["packages"]["p"]["summary"] = "two"
        code, output = self.run_compare(changed)
        self.assertEqual(code, 1)
        self.assertIn("->", output)
        self.assertIn("packages.p.summary", output)
        self.assertIn('"one" -> "two"', output)

    def test_update_overwrites_the_baseline_and_bad_snapshot_exits_two(self):
        self.run_compare(self.inventory)
        changed = json.loads(json.dumps(self.inventory))
        changed["packages"]["p"]["summary"] = "two"
        code, _output = self.run_compare(changed, update=True)
        self.assertEqual(code, 0)
        code, output = self.run_compare(changed)
        self.assertEqual(code, 0)
        self.assertIn("一致", output)
        with open(self.snapshot, "w", encoding="utf-8") as fh:
            fh.write("not json")
        code, output = self.run_compare(changed)
        self.assertEqual(code, 2)
        self.assertIn("无法读取快照", output)


if __name__ == "__main__":
    unittest.main()
