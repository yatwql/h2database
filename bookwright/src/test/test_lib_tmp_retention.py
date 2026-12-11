#!/usr/bin/env python3
"""Scratch retention: the two `tmp` trees expire, what a build reads back does not."""

from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

DAY = 86400.0
# The window both packaged defaults carry; the tests age files either side of it.
WINDOW = 45


def _aged(path: str, days: float, size: int = 8) -> str:
    """Write ``size`` bytes and back-date both timestamps ``days`` days."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(b"x" * size)
    stamp = time.time() - days * DAY
    os.utime(path, (stamp, stamp))
    return path


class PruneScratchTest(unittest.TestCase):
    """`lib._fsutil.prune_scratch`: files past the window, and nothing else."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "tmp")
        for name in ("pdf-pages", "weld", "cache"):
            os.makedirs(os.path.join(self.root, name))
        self.fsutil = __import__("lib._fsutil", fromlist=["prune_scratch"])

    def prune(self, days: float = WINDOW) -> dict:
        cache = os.path.join(self.root, "cache")
        return self.fsutil.prune_scratch((self.root,), time.time() - days * DAY, never=(cache,))

    def left(self) -> list[str]:
        return sorted(
            os.path.relpath(os.path.join(folder, name), self.root).replace(os.sep, "/")
            for folder, _dirs, names in os.walk(self.root)
            for name in names
        )

    def test_files_past_the_window_go_and_young_ones_stay(self):
        _aged(os.path.join(self.root, "pdf-pages", "old.json"), WINDOW + 15)
        _aged(os.path.join(self.root, "pdf-pages", "new.json"), 2)

        counts = self.prune()

        self.assertEqual(self.left(), ["pdf-pages/new.json"])
        self.assertEqual(counts["files"], 1)
        self.assertEqual(counts["bytes"], 8)

    def test_a_recent_read_keeps_the_entry_the_manuscript_still_uses(self):
        # `tmp/weld/` is a cache keyed by the digest of its inputs: a hit hands the bytes
        # back without rewriting the entry, so an entry written long ago is still in use
        # when a build read it. Write time alone would age out exactly the hot keys.
        path = _aged(os.path.join(self.root, "weld", "hot.ttf"), WINDOW + 30)
        with open(path, "rb") as handle:
            handle.read()
        if os.stat(path).st_atime == os.stat(path).st_mtime:
            self.skipTest("this filesystem does not record reads (noatime)")

        self.prune()

        self.assertIn("weld/hot.ttf", self.left())

    def test_a_never_subtree_is_not_entered(self):
        # `cache/` is derived data a later step reads back; only `tmp/` is scratch.
        _aged(os.path.join(self.root, "cache", "derived.bin"), WINDOW + 30)

        counts = self.prune()

        self.assertEqual(self.left(), ["cache/derived.bin"])
        self.assertEqual(counts["files"], 0)

    def test_a_second_run_removes_nothing(self):
        _aged(os.path.join(self.root, "weld", "old.ttf"), WINDOW + 30)
        self.prune()

        self.assertEqual(self.prune(), {"files": 0, "dirs": 0, "bytes": 0})

    def test_a_directory_goes_only_when_the_prune_emptied_it(self):
        _aged(os.path.join(self.root, "pdf-pages", "old.json"), WINDOW + 30)
        _aged(os.path.join(self.root, "weld", "new.ttf"), 1)

        counts = self.prune()

        self.assertFalse(os.path.isdir(os.path.join(self.root, "pdf-pages")))
        self.assertTrue(os.path.isdir(os.path.join(self.root, "weld")))
        self.assertEqual(counts["dirs"], 1)
        # the tree it was asked to prune is never removed itself
        self.assertTrue(os.path.isdir(self.root))

    def test_emptied_directories_go_until_a_parent_still_holds_something(self):
        _aged(os.path.join(self.root, "pdf-pages", "2024-01", "old.json"), WINDOW + 30)
        _aged(os.path.join(self.root, "pdf-pages", "new.json"), 1)

        self.prune()

        self.assertFalse(os.path.isdir(os.path.join(self.root, "pdf-pages", "2024-01")))
        self.assertTrue(os.path.isdir(os.path.join(self.root, "pdf-pages")))

    def test_a_tree_inside_a_never_subtree_is_not_walked(self):
        cache = os.path.join(self.root, "cache")
        inner = _aged(os.path.join(cache, "nested", "derived.bin"), WINDOW + 30)

        self.prune()

        self.assertTrue(os.path.isfile(inner))

    def test_a_missing_tree_is_not_an_error(self):
        counts = self.fsutil.prune_scratch(
            (os.path.join(self.tmp.name, "gone"),), time.time() - DAY
        )
        self.assertEqual(counts, {"files": 0, "dirs": 0, "bytes": 0})

    def test_a_read_only_tree_keeps_its_files(self):
        path = _aged(os.path.join(self.root, "weld", "old.ttf"), WINDOW + 30)
        os.chmod(os.path.join(self.root, "weld"), 0o500)
        self.addCleanup(os.chmod, os.path.join(self.root, "weld"), 0o700)

        counts = self.prune()

        self.assertEqual(counts["files"], 0)
        self.assertTrue(os.path.isfile(path))

    def test_a_symlink_is_skipped_rather_than_followed(self):
        target = _aged(os.path.join(self.tmp.name, "outside.txt"), WINDOW + 30)
        os.symlink(target, os.path.join(self.root, "weld", "linked.ttf"))

        counts = self.prune()

        self.assertTrue(os.path.isfile(target))
        self.assertEqual(counts["files"], 0)

    def test_a_symlinked_root_is_not_pruned_through_the_link(self):
        # `data/tmp -> /big/scratch`：链接点名的那棵树不属于这个构建
        target = os.path.join(self.tmp.name, "big", "scratch")
        old = _aged(os.path.join(target, "old.json"), WINDOW + 30)
        link = os.path.join(self.tmp.name, "linked-tmp")
        os.symlink(target, link)

        counts = self.fsutil.prune_scratch((link,), time.time() - WINDOW * DAY)

        self.assertTrue(os.path.isfile(old))
        self.assertEqual(counts, {"files": 0, "dirs": 0, "bytes": 0})

    def test_a_root_that_resolves_into_a_never_subtree_is_not_walked(self):
        # 根本身不是链接，上面一层是：解析之后才看得出它落在 `cache/` 里
        cache = os.path.join(self.root, "cache")
        old = _aged(os.path.join(cache, "tmp", "derived.bin"), WINDOW + 30)
        alias = os.path.join(self.tmp.name, "alias")
        os.symlink(cache, alias)

        counts = self.fsutil.prune_scratch(
            (os.path.join(alias, "tmp"),), time.time() - WINDOW * DAY, never=(cache,)
        )

        self.assertTrue(os.path.isfile(old))
        self.assertEqual(counts["files"], 0)


class TmpRetentionSettingTest(unittest.TestCase):
    """`make.py` reads the window, names both trees and prunes before a build."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        config = __import__("lib._config", fromlist=["current"])
        previous = config.current()
        self.addCleanup(config.reset, previous)
        self.make = _fixture.load_module(self.root, "make")
        self.config = self.make._config
        self.fsutil = __import__("lib._fsutil", fromlist=["expire_scratch"])

    def test_the_window_comes_from_the_tmp_table(self):
        with mock.patch.dict(self.config.POLICY, {"tmp": {"retention_days": 7}}):
            self.assertEqual(self.fsutil.tmp_retention_days(), 7)

    def test_the_window_falls_back_to_the_archive_window(self):
        policy = {"tmp": {}, "archive": {"retention_days": 30}}
        with mock.patch.dict(self.config.POLICY, policy):
            self.assertEqual(self.fsutil.tmp_retention_days(), 30)

    def test_a_value_that_is_not_a_number_falls_back_instead_of_failing_a_build(self):
        with mock.patch.dict(self.config.POLICY, {"tmp": {"retention_days": "soon"}}):
            self.assertEqual(self.fsutil.tmp_retention_days(), WINDOW)

    def test_both_scratch_trees_are_named_once_each(self):
        roots = self.fsutil.scratch_dirs()

        self.assertEqual(len(roots), len(set(roots)))
        self.assertIn(os.path.join(self.root, "data", "tmp"), roots)

    def test_a_build_run_ages_the_scratch_trees(self):
        old = _aged(os.path.join(self.root, "data", "tmp", "pdf-pages", "old.json"), WINDOW + 20)

        counts = self.make.prune_scratch_for([("rebuild_merged", "render/merge.py", (), "build")])

        self.assertEqual(counts["files"], 1)
        self.assertFalse(os.path.exists(old))

    def test_a_run_that_only_judges_pays_nothing(self):
        kept = _aged(os.path.join(self.root, "data", "tmp", "pdf-pages", "old.json"), WINDOW + 20)

        counts = self.make.prune_scratch_for([("structure", "audit/structure.py", (), "verify")])

        self.assertEqual(counts, {"files": 0, "dirs": 0, "bytes": 0})
        self.assertTrue(os.path.isfile(kept))

    def test_a_build_says_what_it_removed_in_one_line(self):
        _aged(os.path.join(self.root, "data", "tmp", "pdf-pages", "old.json"), WINDOW + 20)

        with mock.patch.object(self.make.LOG, "info") as info:
            self.make.prune_scratch_for([("rebuild_merged", "render/merge.py", (), "build")])

        self.assertEqual(info.call_count, 1)
        self.assertIn("tmp retention", info.call_args.args[0])

    def test_a_build_with_nothing_to_expire_stays_quiet(self):
        with mock.patch.object(self.make.LOG, "info") as info:
            self.make.prune_scratch_for([("rebuild_merged", "render/merge.py", (), "build")])

        self.assertEqual(info.call_count, 0)

    def test_the_packaged_default_matches_the_archive_window(self):
        with open(self.config.default_path("base.json"), encoding="utf-8") as handle:
            packaged = json.load(handle)

        self.assertEqual(packaged["tmp"]["retention_days"], packaged["archive"]["retention_days"])


if __name__ == "__main__":
    unittest.main()
