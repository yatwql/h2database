#!/usr/bin/env python3
"""structure.py: the merged document is judged only when it is current.

`check-book.sh --no-build` compares the chapters with whatever merge is already in
`dist/`. An edit made after that build leaves the two documents describing different
manuscripts, and the line counts then differ for a reason that is not a structural
defect. Both readings are driven here: a stale merge, and a current one that still
differs.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

HOUR = 3600.0
MERGED_CHECK = "Chapter files (+cover):"


class MergedFreshnessTest(unittest.TestCase):
    """A fixture book whose merge was really built, then aged against its manuscript."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.merged = os.path.join(self.root, "dist", "test-book.md")
        code, out = _fixture.run_inproc(self.root, "merge.py")
        self.assertEqual(code, 0, out[-400:])

    def stamp(self, path: str, offset: float) -> None:
        """Set a file's mtime ``offset`` seconds from now, so the order is not a race."""
        when = time.time() + offset
        os.utime(path, (when, when))

    def append(self, relative: str, text: str) -> str:
        path = os.path.join(self.root, relative)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def gate(self, *args: str) -> tuple[int, str]:
        return _fixture.run_inproc(self.root, "structure.py", *args)

    @staticmethod
    def merged_checks(out: str) -> list[dict]:
        """The recorded results for the line-count comparison, from the JSON report."""
        payload = json.loads([line for line in out.splitlines() if line.strip()][-1])
        return [item for item in payload["checks"] if MERGED_CHECK in item["name"]]

    def test_a_merge_older_than_the_manuscript_is_not_a_structure_failure(self):
        # the chapter gains a line the merge never saw: the counts differ, and that is
        # the only fact — nothing about the chapter itself is broken
        chapter = self.append("data/manuscript/ch1-test.md", "\n后加的一段。\n")
        self.stamp(self.merged, -HOUR)
        self.stamp(chapter, 0.0)
        _code, out = self.gate("--json")
        self.assertIn("合并稿落后于手稿，先 build", out)
        self.assertEqual(self.merged_checks(out), [], out[-600:])

    def test_internal_markers_are_stripped_by_both_sides_of_the_line_count(self):
        self.append(
            "data/manuscript/ch1-test.md",
            "\n<!-- generated:foo -->\n<!-- 围栏 ch1:1 -->\n正文段落。\n",
        )
        code, out = _fixture.run_inproc(self.root, "merge.py")
        self.assertEqual(code, 0, out[-400:])
        _code, out = self.gate("--json")
        self.assertEqual([item["ok"] for item in self.merged_checks(out)], [True], out[-600:])
        self.assertNotIn("MISMATCH", out)

    def test_a_current_merge_that_still_differs_fails(self):
        with open(self.merged, "a", encoding="utf-8") as handle:
            handle.write("\n合并稿里多出的一行\n")
        self.stamp(self.merged, HOUR)
        code, out = self.gate("--json")
        self.assertEqual(code, 1, out[-600:])
        self.assertEqual([item["ok"] for item in self.merged_checks(out)], [False], out[-600:])
        self.assertIn("MISMATCH", out)


if __name__ == "__main__":
    unittest.main()
