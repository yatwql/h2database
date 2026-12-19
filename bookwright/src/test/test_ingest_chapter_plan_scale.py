#!/usr/bin/env python3
"""Scale-aware chapter planning: heavy components, thin buckets, connected books."""

from __future__ import annotations

import tempfile
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


class ChapterPlanScaleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "chapter_plan")

    def test_a_heavy_dependency_component_is_split_for_balanced_chapters(self):
        packages = {
            "hub": {
                "lines": 20000,
                "files": 20,
                "summary": "hub",
                "classes": [
                    {"name": f"Hub{index}", "lines": 100, "file": f"hub/{index}.go"}
                    for index in range(20)
                ],
            }
        }
        for index in range(9):
            packages[f"leaf{index}"] = {
                "lines": 100,
                "files": 1,
                "summary": f"leaf {index}",
                "depends_on": {"hub": 1},
                "classes": [{"name": f"Leaf{index}", "lines": 100}],
            }
        groups = self.mod._package_groups(packages, limit=8)
        flat = sorted(name for group in groups for name in group)
        self.assertEqual(flat, sorted(packages))
        self.assertGreater(len(groups), 1)
        self.assertLessEqual(max(len(group) for group in groups), 2)
        hub_group = next(group for group in groups if "hub" in group)
        self.assertLessEqual(sum(packages[name]["lines"] for name in hub_group), 20100)

    def test_a_thin_bucket_is_merged_into_a_neighbour_in_multi_chapter_books(self):
        buckets = [["a"], ["b"], ["c"], ["tiny"]]
        weights = {"a": 1000, "b": 1000, "c": 1000, "tiny": 1}
        merged = self.mod._merge_thin_package_buckets(buckets, weights)
        self.assertEqual(len(merged), 3)
        self.assertTrue(any("tiny" in bucket for bucket in merged))
        self.assertFalse(any(bucket == ["tiny"] for bucket in merged))
        self.assertEqual(self.mod._merge_thin_package_buckets([["a"], ["tiny"]], weights), [["a"], ["tiny"]])

    def test_a_connected_multi_package_book_gets_multiple_chapters(self):
        packages = {}
        for index in range(7):
            packages[f"pkg{index}"] = {
                "files": 2,
                "lines": 2500,
                "summary": f"pkg {index}",
                "depends_on": {f"pkg{(index + 1) % 7}": 1},
                "classes": [
                    {
                        "name": f"Unit{index}_{part}",
                        "kind": "type",
                        "lines": 100,
                        "file": f"pkg{index}/u{part}.py",
                        "summary": f"unit {part}",
                        "public_methods": 2,
                    }
                    for part in range(4)
                ],
            }
        plan = self.mod._deterministic_plan(packages)
        selectors = [selector for item in plan for selector in item["packages"]]
        self.assertEqual(sorted(selectors), sorted(packages))
        self.assertGreaterEqual(len(plan), 4)
        self.assertLessEqual(len(plan), 8)


if __name__ == "__main__":
    unittest.main()
