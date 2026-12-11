"""Status lines degrade instead of raising: a missing file must never break a report.

The web console and the TUI both print these, so a deleted artifact or a missing
optional reader has to produce an empty or placeholder string, not an exception.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

_status = __import__("lib.status", fromlist=["_mb", "_pages", "_pages_cached", "_stamp"])


class ArtifactLineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.missing = os.path.join(self.tmp.name, "gone.pdf")

    def test_a_missing_file_has_no_stamp(self):
        self.assertEqual(_status._stamp(self.missing), "")

    def test_a_present_file_has_a_minute_stamp(self):
        path = os.path.join(self.tmp.name, "there.pdf")
        with open(path, "wb") as handle:
            handle.write(b"%PDF")
        self.assertRegex(_status._stamp(path), r"^\d{4}-\d\d-\d\d \d\d:\d\d$")

    def test_a_missing_file_has_no_size(self):
        self.assertEqual(_status._mb(self.missing), "?")

    def test_a_present_file_reports_megabytes(self):
        path = os.path.join(self.tmp.name, "there.pdf")
        with open(path, "wb") as handle:
            handle.write(b"x" * 2048)
        self.assertEqual(_status._mb(path), "0.00 MB")

    def test_a_missing_file_has_no_page_count(self):
        self.assertEqual(_status._pages(self.missing), "")

    def test_a_page_count_skips_everything_that_is_not_a_pdf(self):
        self.assertEqual(_status._pages_cached("book.epub", 1.0), "")
        self.assertEqual(_status._pages_cached("book.html", 1.0), "")

    def test_a_missing_reader_is_not_an_error(self):
        with mock.patch.dict("sys.modules", {"pypdf": None}):
            self.assertEqual(_status._pages_cached("book.pdf", 1.0), "")

    def test_an_unreadable_pdf_has_no_page_count(self):
        reader = mock.Mock(side_effect=RuntimeError("broken"))
        module = mock.Mock(PdfReader=reader)
        with mock.patch.dict("sys.modules", {"pypdf": module}):
            self.assertEqual(_status._pages_cached("/tmp/broken.pdf", 2.0), "")

    def test_a_pdf_reports_its_page_count(self):
        reader = mock.Mock()
        reader.return_value.pages = [1, 2, 3]
        module = mock.Mock(PdfReader=reader)
        with mock.patch.dict("sys.modules", {"pypdf": module}):
            self.assertEqual(_status._pages_cached("/tmp/three.pdf", 3.0), "3 页")


class SourceFactsTest(unittest.TestCase):
    """Facts about the source tree and the artifacts, each degrading to a blank."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "status")

    def state(self, body: str) -> str:
        path = os.path.join(self.root, "data", "state", "source-inventory.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_a_broken_inventory_falls_back_to_the_configured_source(self):
        self.state("{not json")
        facts = self.mod.source_facts()
        self.assertTrue(facts["root"])
        self.assertEqual(facts["version"], "")

    def test_the_inventory_supplies_root_and_version(self):
        self.state('{"root": "/src/h2", "source_version": "2.5.259"}')
        facts = self.mod.source_facts()
        self.assertEqual((facts["root"], facts["version"]), ("/src/h2", "2.5.259"))
        self.assertTrue(facts["changed"])

    def test_the_inventory_supplies_the_content_identity(self):
        self.state('{"root": "/src/h2", "source_version": "2.5.259", "source_digest": "3f9a1c2e"}')
        facts = self.mod.source_facts()
        self.assertEqual(facts["digest"], "3f9a1c2e")
        text = self.mod.render(True, "build", 1.0, 0, source=facts, artifacts=[])
        self.assertIn("source=2.5.259@3f9a1c2e", text)

    def test_an_inventory_without_the_identity_stamps_the_version_alone(self):
        self.state('{"root": "/src/h2", "source_version": "2.5.259"}')
        text = self.mod.render(True, "build", 1.0, 0, source=self.mod.source_facts(), artifacts=[])
        self.assertIn("source=2.5.259", text)
        self.assertNotIn("@", text)

    def test_nothing_delivered_yields_no_artifact_rows(self):
        self.assertEqual(self.mod.artifact_facts(os.path.join(self.root, "nowhere")), [])

    def test_an_absent_inventory_falls_back_to_the_configured_source(self):
        facts = self.mod.source_facts()
        self.assertEqual(facts["version"], "")
        self.assertEqual(facts["changed"], "")
        self.assertTrue(facts["root"])

    def test_a_run_without_source_or_artifacts_prints_only_the_verdict(self):
        text = self.mod.render(True, "build", 1.25, 0, source={}, artifacts=[])
        self.assertEqual(text.splitlines(), ["✓ 完成  build   用时 1.2s   退出码 0"])

    def test_source_without_a_version_or_stamp_prints_the_root_alone(self):
        text = self.mod.render(
            False,
            "build",
            2.0,
            1,
            source={"root": "/src/h2"},
            artifacts=[
                {"name": "book.pdf", "pages": "3 页", "size": "1 MB", "changed": "2026-01-01 08:00"}
            ],
        )
        self.assertIn("  源码 /src/h2", text)
        self.assertNotIn("版本", text)
        self.assertNotIn("清单更新于", text)
        self.assertIn("    book.pdf   3 页   1 MB   2026-01-01 08:00", text)


if __name__ == "__main__":
    unittest.main()
