#!/usr/bin/env python3
"""Content gap reporting: package priorities and duplicate excerpt locations."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


class ContentGapsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "content_gaps")

    def test_duplicate_blocks_report_same_file_locations(self):
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# c\n\n```java\na\n```\n\n```java\na\n```\n")
        with mock.patch.object(
            self.mod._config,
            "chapter_files",
            return_value=[path],
        ):
            rows = self.mod._duplicate_blocks()
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            [(x["start"], x["end"]) for x in rows[0]["locations"]],
            [(3, 5), (7, 9)],
        )

    def test_build_report_groups_missing_items_by_chapter_and_priority(self):
        coverage = {
            "summary": {
                "packages": 2,
                "units": 3,
                "apis": 4,
                "missing_packages": 1,
                "missing_units": 1,
                "missing_apis": 2,
            },
            "missing": {
                "packages": ["p.missing"],
                "units": ["p.one@U"],
                "apis": ["p.one@U.m", "p.one@U.n"],
            },
        }
        inventory = {
            "packages": {
                "p.one": {"lines": 200, "files": 2},
                "p.missing": {"lines": 50, "files": 1},
            }
        }
        outline = {"chapters": [{"file": "ch1-test.md", "packages": {"p.one": {}}}]}
        with (
            mock.patch.object(self.mod.source_coverage, "build_report", return_value=(coverage, 1)),
            mock.patch.object(self.mod, "_load_json", side_effect=[inventory, outline]),
            mock.patch.object(self.mod, "_duplicate_blocks", return_value=[]),
        ):
            report = self.mod.build_report()
        first = report["packages"][0]
        self.assertEqual(first["package"], "p.one")
        self.assertEqual(first["missing_units"], 1)
        self.assertEqual(first["missing_apis"], 2)
        self.assertEqual(first["chapters"], ["ch1-test.md"])
        self.assertEqual(report["by_chapter"]["ch1-test.md"]["apis"], 2)
        self.assertEqual(report["by_chapter"]["<unassigned>"]["packages"], 1)

    def test_print_report_lists_priorities_and_duplicates(self):
        report = {
            "summary": {
                "packages": 1,
                "units": 1,
                "apis": 1,
                "missing_packages": 0,
                "missing_units": 1,
                "missing_apis": 1,
            },
            "by_chapter": {"ch1-test.md": {"packages": 0, "units": 1, "apis": 1}},
            "packages": [
                {
                    "package": "p.one",
                    "priority": 10,
                    "lines": 10,
                    "missing_units": 1,
                    "missing_apis": 1,
                    "chapters": ["ch1-test.md"],
                }
            ],
            "duplicate_excerpts": [
                {"digest": "abc", "locations": [{"file": "ch1-test.md", "start": 1, "end": 3}]}
            ],
        }
        import io
        from contextlib import redirect_stdout

        buf = io.StringIO()
        with redirect_stdout(buf):
            self.mod._print_text(report)
        text = buf.getvalue()
        self.assertIn("p.one", text)
        self.assertIn("ch1-test.md", text)
        self.assertIn("重复源码摘录", text)
