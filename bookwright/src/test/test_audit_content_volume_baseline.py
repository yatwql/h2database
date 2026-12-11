#!/usr/bin/env python3
"""The volume baseline: who may record one, what counts as a shrink, and how an
imported snapshot becomes the floor."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT


class ContentVolumeBaselineTest(unittest.TestCase):
    """The reviewed floor only moves up unless a shrink is accepted by hand."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "content_volume")
        self.path = os.path.join(self.tmp.name, "content-volume.json")

    def book(self, lines: int, files: dict | None = None) -> dict:
        payload = files if files is not None else {"ch1.md": {"bytes": lines * 10, "lines": lines}}
        return {
            "manuscript": {"files": payload, "total": {"bytes": lines * 10, "lines": lines}},
            "delivered": {},
        }

    def write(self, payload: dict) -> None:
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)

    def read(self) -> dict:
        with open(self.path, encoding="utf-8") as fh:
            return json.load(fh)

    def clean(self, **overrides) -> dict:
        info = {
            "commit": "abc1234",
            "committed_at": "2026-06-30T10:00:00+08:00",
            "author": "reviewer",
            "dirty": "",
        }
        info.update(overrides)
        return info

    def run_main(self, *args: str, info: dict | None = None) -> int:
        with (
            mock.patch.object(self.mod, "baseline_path", lambda: self.path),
            mock.patch.object(self.mod, "provenance", lambda: info or self.clean()),
            mock.patch("sys.stdout", new=io.StringIO()),
            mock.patch("sys.stderr", new=io.StringIO()),
        ):
            return self.mod.main(list(args))

    def test_uncommitted_manuscript_is_refused(self):
        self.write(self.book(100))
        with mock.patch.object(self.mod, "snapshot", lambda: self.book(120)):
            code = self.run_main(
                "--update-baseline", info=self.clean(dirty=" M data/manuscript/ch1.md")
            )
        self.assertEqual(code, 1)

    def test_nobody_named_means_no_baseline(self):
        self.write(self.book(100))
        with mock.patch.object(self.mod, "snapshot", lambda: self.book(120)):
            code = self.run_main("--update-baseline", info=self.clean(author=""))
        self.assertEqual(code, 1)

    def test_the_recorded_baseline_names_its_review(self):
        self.write(self.book(100))
        with mock.patch.object(self.mod, "snapshot", lambda: self.book(120)):
            self.assertEqual(
                self.run_main("--update-baseline", "--reviewed-by", "阿龙", "--reason", "定稿评审"),
                0,
            )
        reviewed = self.read()["reviewed"]
        self.assertEqual(reviewed["by"], "阿龙")
        self.assertEqual(reviewed["commit"], "abc1234")
        self.assertEqual(reviewed["reason"], "定稿评审")

    def test_a_smaller_manuscript_counts_as_a_shrink(self):
        drops = self.mod.shrunk(self.book(100), self.book(90))
        self.assertTrue(any("ch1.md" in item for item in drops))
        self.assertTrue(any("total" in item for item in drops))

    def test_an_equal_or_larger_manuscript_does_not(self):
        self.assertEqual(self.mod.shrunk(self.book(100), self.book(100)), [])
        self.assertEqual(self.mod.shrunk(self.book(100), self.book(120)), [])

    def test_a_missing_chapter_counts_as_a_shrink(self):
        drops = self.mod.shrunk(self.book(100), self.book(0, files={}))
        self.assertTrue(any("gone" in item for item in drops))

    def test_updating_the_baseline_refuses_to_lower_it(self):
        self.write(self.book(100))
        with mock.patch.object(self.mod, "snapshot", lambda: self.book(90)):
            self.assertEqual(self.run_main("--update-baseline"), 1)

    def test_accepting_the_shrink_records_the_reason(self):
        self.write(self.book(100))
        with mock.patch.object(self.mod, "snapshot", lambda: self.book(90)):
            self.assertEqual(
                self.run_main("--update-baseline", "--accept-shrink", "--reason", "删掉重复章节"), 0
            )
        recorded = self.read()["accepted_shrinks"][0]
        self.assertEqual(recorded["reason"], "删掉重复章节")
        self.assertTrue(recorded["drops"])

    def snapshot_ledger(self, label: str, lines: int) -> None:
        directory = os.path.join(self.tmp.name, "data", "baselines")
        os.makedirs(directory, exist_ok=True)
        payload = {
            "snapshot": label,
            "files": {"ch1.md": {"bytes": lines * 10, "lines": lines}},
            "totals": {"files": 1, "bytes": lines * 10, "lines": lines},
        }
        with open(os.path.join(directory, f"snapshot-{label}.json"), "w", encoding="utf-8") as fh:
            json.dump(payload, fh)

    def test_an_imported_snapshot_can_become_the_floor(self):
        self.snapshot_ledger("june", 120)
        with mock.patch.object(self.mod._config, "TOOLCHAIN_ROOT", self.tmp.name):
            payload = self.mod.from_snapshot("june")
        self.assertEqual(payload["manuscript"]["total"]["lines"], 120)
        self.assertEqual(payload["source"]["snapshot"], "june")
        self.assertEqual(payload["delivered"], {})

    def test_a_snapshot_without_a_ledger_is_rejected(self):
        with (
            mock.patch.object(self.mod._config, "TOOLCHAIN_ROOT", self.tmp.name),
            mock.patch("sys.stdout", new=io.StringIO()),
            mock.patch("sys.stderr", new=io.StringIO()),
        ):
            code = self.mod.main(["--update-baseline", "--from-snapshot", "absent"])
        self.assertEqual(code, 2)

    def test_a_decided_snapshot_keeps_its_source_after_recording(self):
        self.write(self.book(100))
        self.snapshot_ledger("june", 90)
        with (
            mock.patch.object(self.mod._config, "TOOLCHAIN_ROOT", self.tmp.name),
            mock.patch.object(self.mod, "snapshot", lambda: self.book(100)),
        ):
            code = self.run_main(
                "--update-baseline",
                "--from-snapshot",
                "june",
                "--accept-shrink",
                "--reason",
                "历史版本",
            )
        self.assertEqual(code, 0)
        self.assertEqual(self.read()["source"]["snapshot"], "june")

    def test_a_growing_baseline_is_recorded_without_a_flag(self):
        self.write(self.book(100))
        with mock.patch.object(self.mod, "snapshot", lambda: self.book(120)):
            self.assertEqual(self.run_main("--update-baseline"), 0)
        self.assertNotIn("accepted_shrinks", self.read())

    def test_an_accepted_shrink_survives_a_later_clean_re_record(self):
        self.write(self.book(100))
        with mock.patch.object(self.mod, "snapshot", lambda: self.book(90)):
            self.assertEqual(
                self.run_main("--update-baseline", "--accept-shrink", "--reason", "删掉重复章节"),
                0,
            )
        self.assertEqual(len(self.read()["accepted_shrinks"]), 1)
        with mock.patch.object(self.mod, "snapshot", lambda: self.book(110)):
            self.assertEqual(self.run_main("--update-baseline", "--reason", "补回一节"), 0)
        recorded = self.read()["accepted_shrinks"]
        self.assertEqual([item["reason"] for item in recorded], ["删掉重复章节"])
        self.assertTrue(recorded[0]["drops"])


if __name__ == "__main__":
    unittest.main()
