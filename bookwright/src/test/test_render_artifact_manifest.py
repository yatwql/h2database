#!/usr/bin/env python3
"""The delivery record: which manuscript an artifact set was built from."""

from __future__ import annotations

import importlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _fixture

TAGS = ("layer:render", "tier:fast")

MANIFEST = importlib.import_module("render.artifact_manifest")


class DigestTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "artifact_manifest")

    def test_the_digest_moves_when_the_manuscript_moves(self):
        before = self.mod.manuscript_digest()
        chapter = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(chapter, "a", encoding="utf-8") as handle:
            handle.write("\n补一句。\n")
        self.assertNotEqual(self.mod.manuscript_digest(), before)

    def test_the_digest_is_stable_across_calls(self):
        self.assertEqual(self.mod.manuscript_digest(), self.mod.manuscript_digest())


class ProblemsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "artifact_manifest")

    def test_no_record_is_reported_as_unknown(self):
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, "test-book.md"), "w", encoding="utf-8") as handle:
            handle.write("# chapter\n")
        with mock.patch.object(
            self.mod, "manifest_path", return_value=os.path.join(self.tmp.name, "x.json")
        ):
            found = self.mod.problems()
        self.assertEqual(len(found), 1)
        self.assertIn("没有交付记录", found[0])

    def test_a_checkout_that_never_delivered_reports_nothing(self):
        with mock.patch.object(
            self.mod, "manifest_path", return_value=os.path.join(self.tmp.name, "x.json")
        ):
            self.assertEqual(self.mod.problems(), [])

    def test_a_record_that_outlived_a_cleared_dist_reports_nothing(self):
        """The record lives in the state directory: clearing `dist/` leaves nothing to judge."""
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        artifact = os.path.join(dist, "test-book.md")
        with open(artifact, "w", encoding="utf-8") as handle:
            handle.write("# chapter\n")
        self.mod.write()  # the record names one artifact
        with open(self.mod.manifest_path(), encoding="utf-8") as handle:
            recorded = json.load(handle)
        self.assertEqual(recorded["artifacts"], {"test-book.md": os.path.getsize(artifact)})
        os.remove(artifact)  # `dist/` is empty again; the record is not
        path = self.mod.manifest_path()
        self.assertTrue(os.path.isfile(path))
        self.assertNotIn(os.path.join(self.root, "dist"), path)
        # the old predicate judged this record and would report the missing artifact
        self.assertEqual(self.mod.problems(), [])

    def test_a_record_from_other_text_is_reported(self):
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, "test-book.md"), "w", encoding="utf-8") as handle:
            handle.write("# chapter\n")
        path = os.path.join(self.tmp.name, "artifacts.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "manuscript_digest": "deadbeef",
                    "built_at": "2026-01-01T00:00:00Z",
                    "artifacts": {},
                },
                handle,
            )
        with mock.patch.object(self.mod, "manifest_path", return_value=path):
            found = self.mod.problems()
        self.assertEqual(len(found), 1)
        self.assertIn("另一版正文", found[0])

    def test_a_record_of_this_text_reports_nothing(self):
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, "test-book.md"), "w", encoding="utf-8") as handle:
            handle.write("# chapter\n")
        path = os.path.join(self.tmp.name, "artifacts.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "manuscript_digest": self.mod.manuscript_digest(),
                    "built_at": "x",
                    "artifacts": {},
                },
                handle,
            )
        with mock.patch.object(self.mod, "manifest_path", return_value=path):
            self.assertEqual(self.mod.problems(), [])


class SizeTest(unittest.TestCase):
    """A record whose artifact was rebuilt afterwards is named, not waved through."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "artifact_manifest")
        self.path = os.path.join(self.tmp.name, "artifacts.json")

    def test_a_rebuilt_artifact_is_named_with_both_sizes(self):
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, "test-book.pdf"), "wb") as handle:
            handle.write(b"x" * 20)
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "manuscript_digest": self.mod.manuscript_digest(),
                    "built_at": "x",
                    "artifacts": {"test-book.pdf": 99},
                },
                handle,
            )
        with mock.patch.object(self.mod, "manifest_path", return_value=self.path):
            found = self.mod.problems()
        self.assertEqual(len(found), 1)
        self.assertIn("记录 99 字节", found[0])
        self.assertIn("20", found[0])

    def test_a_record_matching_the_file_reports_nothing(self):
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, "test-book.pdf"), "wb") as handle:
            handle.write(b"x" * 20)
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "manuscript_digest": self.mod.manuscript_digest(),
                    "built_at": "x",
                    "artifacts": {"test-book.pdf": 20},
                },
                handle,
            )
        with mock.patch.object(self.mod, "manifest_path", return_value=self.path):
            self.assertEqual(self.mod.problems(), [])


class CliTest(unittest.TestCase):
    """Three exits: check (silent when clean), json, and write."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "artifact_manifest")

    def test_a_checkout_that_never_delivered_passes_silently(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--check"]), 0)
        self.assertIn("同版", buffer.getvalue())

    def test_json_reports_the_digest(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--json"]), 0)
        self.assertIn("digest", buffer.getvalue())

    def test_write_records_the_delivery(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--write"]), 0)
        self.assertTrue(os.path.isfile(self.mod.manifest_path()))


class EdgeTest(unittest.TestCase):
    """The paths a delivery can take: unreadable dist, missing artifact, bad record."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "artifact_manifest")
        self.path = os.path.join(self.tmp.name, "artifacts.json")

    def test_an_unreadable_dist_has_nothing_to_report(self):
        with mock.patch.object(self.mod._config, "DIST_DIR", os.path.join(self.tmp.name, "nope")):
            self.assertEqual(self.mod.delivered(), {})

    def test_a_dist_that_cannot_be_listed_has_nothing_to_report(self):
        os.makedirs(os.path.join(self.root, "dist"), exist_ok=True)
        with mock.patch.object(self.mod.os, "listdir", side_effect=OSError("denied")):
            self.assertEqual(self.mod.delivered(), {})

    def test_a_recorded_artifact_that_is_gone_is_named(self):
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, "test-book.md"), "w", encoding="utf-8") as handle:
            handle.write("# chapter\n")
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "manuscript_digest": self.mod.manuscript_digest(),
                    "built_at": "x",
                    "artifacts": {"gone.pdf": 10},
                },
                handle,
            )
        with mock.patch.object(self.mod, "manifest_path", return_value=self.path):
            found = self.mod.problems()
        self.assertEqual(len(found), 1)
        self.assertIn("dist/ 里没有", found[0])

    def test_an_unreadable_record_asks_for_a_new_delivery(self):
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, "test-book.md"), "w", encoding="utf-8") as handle:
            handle.write("# chapter\n")
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        with mock.patch.object(self.mod, "manifest_path", return_value=self.path):
            found = self.mod.problems()
        self.assertEqual(len(found), 1)
        self.assertIn("读不出", found[0])


if __name__ == "__main__":
    unittest.main()
