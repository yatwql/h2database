#!/usr/bin/env python3
"""Source-change reporting: did the analyzed tree move, and what moved in it."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


def inventory(packages: dict, lines: int, files: int) -> dict:
    return {
        "totals": {"packages": len(packages), "files": files, "lines": lines},
        "packages": {
            name: {"lines": lines // max(1, len(packages)), "files": 1} for name in packages
        },
    }


class DiffTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.state = _fixture.load_module(self.root, "_source_state")

    def test_packages_that_appeared_and_went_are_named(self):
        old = inventory({"a": 1, "b": 1}, 100, 2)
        new = inventory({"b": 1, "c": 1}, 120, 2)
        moved = self.state.diff(old, new)
        self.assertEqual(moved["added"], ["c"])
        self.assertEqual(moved["removed"], ["a"])
        self.assertEqual((moved["packages"], moved["files"], moved["lines"]), (0, 0, 20))

    def test_the_summary_says_how_much_moved(self):
        moved = self.state.diff(inventory({"a": 1}, 100, 1), inventory({"a": 1}, 90, 1))
        text = self.state.summary(moved)
        self.assertIn("包 0", text)
        self.assertIn("行 -10", text)

    def test_a_long_list_of_removed_packages_is_abbreviated(self):
        old = inventory({name: 1 for name in "abcd"}, 40, 4)
        new = inventory({}, 0, 0)
        text = self.state.summary(self.state.diff(old, new))
        self.assertIn("移除包 a, b, c 等 4 个", text)

    def test_an_inventory_that_cannot_be_read_loads_as_empty(self):
        broken = os.path.join(self.tmp.name, "broken.json")
        with open(broken, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        self.assertEqual(self.state.load(broken), {})
        self.assertEqual(self.state.load(os.path.join(self.tmp.name, "absent.json")), {})

    def test_a_long_list_of_new_packages_is_abbreviated(self):
        old = inventory({}, 0, 0)
        new = inventory({name: 1 for name in "abcd"}, 40, 4)
        text = self.state.summary(self.state.diff(old, new))
        self.assertIn("等 4 个", text)


class ChangeLineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.state = _fixture.load_module(self.root, "_source_state")
        self.current = self.state.inventory_path()
        self.previous = self.state.inventory_path(previous=True)
        os.makedirs(os.path.dirname(self.current), exist_ok=True)

    def write(self, path: str, payload: dict) -> None:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)

    def test_the_first_run_has_nothing_to_compare_with(self):
        line, changed = self.state.change_line(self.current, self.previous)
        self.assertIn("首次 ingest", line)
        self.assertTrue(changed)

    def test_an_identical_inventory_reads_as_unchanged(self):
        self.write(self.previous, inventory({"a": 1}, 10, 1))
        self.write(self.current, inventory({"a": 1}, 10, 1))
        line, changed = self.state.change_line(self.current, self.previous)
        self.assertIn("与上次一致", line)
        self.assertFalse(changed)

    def test_a_moved_tree_reports_what_moved_and_when(self):
        self.write(self.previous, inventory({"a": 1}, 10, 1))
        self.write(self.current, inventory({"a": 1, "b": 1}, 40, 2))
        line, changed = self.state.change_line(self.current, self.previous)
        self.assertTrue(changed)
        self.assertIn("已变化", line)
        self.assertIn("b", line)
        self.assertIn("上次分析", line)

    def test_the_recorded_identity_decides_whether_the_tree_moved(self):
        # the item's case: packages, files and lines are unchanged, the bytes are not
        self.write(self.previous, {**inventory({"a": 1}, 10, 1), "source_digest": "3f9a1c2e"})
        self.write(self.current, {**inventory({"a": 1}, 10, 1), "source_digest": "8a1b2c3d"})
        line, changed = self.state.change_line(self.current, self.previous)
        self.assertTrue(changed)
        self.assertIn("内容身份 3f9a1c2e → 8a1b2c3d", line)

    def test_the_same_identity_is_unchanged_though_the_file_differs(self):
        # a tool version bump rewrites the inventory without moving the tree
        self.write(
            self.previous,
            {**inventory({"a": 1}, 10, 1), "source_digest": "3f9a1c2e", "tool_version": "0.1"},
        )
        self.write(
            self.current,
            {**inventory({"a": 1}, 10, 1), "source_digest": "3f9a1c2e", "tool_version": "0.2"},
        )
        line, changed = self.state.change_line(self.current, self.previous)
        self.assertFalse(changed)
        self.assertIn("3f9a1c2e", line)

    def test_an_inventory_without_the_identity_falls_back_to_the_old_comparison(self):
        payload = inventory({"a": 1}, 10, 1)
        self.write(self.previous, payload)
        self.write(self.current, payload)
        self.assertFalse(self.state.change_line(self.current, self.previous)[1])
        # a new digest day alone does not mean the tree moved
        self.write(self.current, {**payload, "updated_at": "2026-12-15"})
        self.assertFalse(self.state.change_line(self.current, self.previous)[1])
        self.write(self.current, inventory({"a": 1, "b": 1}, 20, 2))
        self.assertTrue(self.state.change_line(self.current, self.previous)[1])

    def test_an_unreadable_previous_record_counts_as_changed(self):
        self.write(self.current, inventory({"a": 1}, 10, 1))
        self.write(self.previous, inventory({"a": 1}, 10, 1))
        real = self.state._fsutil.read_text

        def read(path):
            if path == self.previous:
                raise OSError("denied")
            return real(path)

        with mock.patch.object(self.state._fsutil, "read_text", side_effect=read):
            line, changed = self.state.change_line(self.current, self.previous)
        self.assertTrue(changed)
        self.assertIn("不可读", line)


class PreviewLineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.state = _fixture.load_module(self.root, "_source_state")
        self.current = self.state.inventory_path()
        self.previous = self.state.inventory_path(previous=True)
        os.makedirs(os.path.dirname(self.current), exist_ok=True)
        payload = {**inventory({"a": 1}, 10, 1), "source_digest": "3f9a1c2e"}
        for path in (self.current, self.previous):
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(payload, handle)

    def test_a_live_identity_matching_the_stored_digest_reads_as_unchanged(self):
        line, changed = self.state.preview_line("3f9a1c2e", self.current, self.previous)
        self.assertFalse(changed)
        self.assertIn("与上次一致", line)

    def test_a_moved_live_tree_is_reported_even_when_the_stored_pair_agrees(self):
        line, changed = self.state.preview_line("8a1b2c3d", self.current, self.previous)
        self.assertTrue(changed)
        self.assertIn("源码已变化", line)
        self.assertIn("3f9a1c2e → 8a1b2c3d", line)

    def test_an_empty_live_identity_falls_back_to_the_stored_pair(self):
        line, changed = self.state.preview_line("", self.current, self.previous)
        self.assertFalse(changed)
        self.assertIn("与上次一致", line)


class UpdatedAtTest(unittest.TestCase):
    """首页「源码」那一行要能看出这份清单是什么时候记的。"""

    def setUp(self):
        self.mod = __import__("lib._source_state", fromlist=["x"])
        self.mod._UPDATED.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.record = os.path.join(self.tmp.name, "source-inventory.json")

    def write(self, payload: dict) -> None:
        with open(self.record, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)

    def test_the_inventory_records_the_day_and_it_is_read_back(self):
        self.write({"updated_at": "2026-12-14"})
        self.assertEqual(self.mod.updated_at(self.record), "2026-12-14")

    def test_a_record_without_the_day_falls_back_to_its_mtime(self):
        self.write({})
        day = self.mod.updated_at(self.record)
        self.assertRegex(day, r"^\d{4}-\d{2}-\d{2}$")

    def test_the_answer_is_cached_so_the_header_can_redraw(self):
        self.write({"updated_at": "2026-12-01"})
        with mock.patch.object(self.mod, "load", wraps=self.mod.load) as load:
            self.mod.updated_at(self.record)
            self.mod.updated_at(self.record)
        self.assertEqual(load.call_count, 1)

    def test_an_unconfigured_path_has_no_day(self):
        self.assertEqual(self.mod.updated_at(""), "")


if __name__ == "__main__":
    unittest.main()
