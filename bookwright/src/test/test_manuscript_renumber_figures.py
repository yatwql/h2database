#!/usr/bin/env python3
"""The figure-renumbering tool, on a fixture manuscript.

The tool exists because doing this by hand went wrong twice — a caption rewritten next
to the wrong fence, a reference left pointing at an old number — so these cases are
about its guarantees: it renumbers by reading order, it leaves the art's own numbers
alone, and it refuses to write a plan it cannot verify.

It is a test of the tool. Whether *this* book's numbering is right is a content
question, answered by `audit/content_contract.py` (a gate, not a unit case).
"""

from __future__ import annotations

import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

# The shape this book had: 1, 2, 65, 3 — an outlier numbered from another series.
INTERLEAVED = """**图 1-1: 甲**

```text
┌──┐
└──┘
```

如图 1-1 所示，甲。

**图 1-2: 乙**

```text
┌──┐
└──┘
```

**图 1-65: 丙**

```text
┌──┐
└──┘
```

如图 1-65 所示，丙。

**图 1-3: 丁**

```text
┌──┐
└──┘
```
"""


class RenumberTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.config = _fixture.load_module(self.root, "_config")
        self.mod = _fixture.load_module(self.root, "renumber_figures")
        self.chapter = [path for path in self.config.chapter_files() if "ch1" in path][0]

    def write(self, body: str) -> None:
        with open(self.chapter, "w", encoding="utf-8") as handle:
            handle.write(body)

    def read(self) -> str:
        with open(self.chapter, encoding="utf-8") as handle:
            return handle.read()

    def test_the_plan_only_counts(self):
        self.write(INTERLEAVED)
        report = self.mod.plan(write=False)
        self.assertTrue(report["verified"])
        self.assertEqual(report["renumbered"], 2)
        self.assertIn("图 1-65", self.read())

    def test_writing_puts_the_captions_in_reading_order(self):
        self.write(INTERLEAVED)
        self.mod.plan(write=True)
        text = self.read()
        self.assertIn("**图 1-3: 丙**", text)
        self.assertIn("**图 1-4: 丁**", text)
        self.assertNotIn("图 1-65", text)

    def test_references_follow_the_captions(self):
        self.write(INTERLEAVED)
        self.mod.plan(write=True)
        self.assertIn("如图 1-3 所示，丙。", self.read())

    def test_the_art_keeps_its_own_numbers(self):
        art = (
            "**图 1-1: 甲**\n\n```text\n见 图 1-65 的说明\n```\n\n"
            "**图 1-2: 乙**\n\n```text\n┌──┐\n```\n"
        )
        self.write(art)
        self.mod.plan(write=True)
        self.assertIn("见 图 1-65 的说明", self.read())

    def test_a_lettered_variant_is_not_part_of_the_sequence(self):
        body = (
            "**图 1-1: 甲**\n\n```text\n┌──┐\n```\n\n"
            "**图 1-1b: 甲之二**\n\n```text\n┌──┐\n```\n\n"
            "**图 1-2: 乙**\n\n```text\n┌──┐\n```\n"
        )
        self.write(body)
        report = self.mod.plan(write=False)
        self.assertTrue(report["verified"])
        self.assertIn("图 1-1b", self.mod._fsutil.read_text(self.chapter))


if __name__ == "__main__":
    unittest.main()
