#!/usr/bin/env python3
"""Drafting a paragraph: facts go in, a proposal comes out, nothing touches the manuscript."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()


class DraftParagraphTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "draft_paragraph")

    def draft(self, *args: str, reply: str = "先给结论：这段实现的关键在这几行，见 `MVStore.java:10`。") -> tuple[int, str]:
        buffer = io.StringIO()
        with mock.patch.object(self.mod._llm, "complete", return_value=reply), \
                redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def proposals(self) -> list[str]:
        folder = os.path.join(self.root, "data", "tmp", "llm")
        found = []
        for base, _dirs, names in os.walk(folder):
            found += [os.path.join(base, name) for name in names if name.endswith(".json")]
        return found

    def test_a_compliant_reply_becomes_a_proposal(self):
        code, out = self.draft("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        files = self.proposals()
        self.assertEqual(len(files), 1, files)
        with open(files[0], encoding="utf-8") as fh:
            proposal = json.load(fh)
        for field in ("task", "file", "section", "text", "facts"):
            self.assertIn(field, proposal)
        self.assertEqual(proposal["file"], "ch1-test.md")

    def test_the_manuscript_is_not_touched(self):
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "rb") as fh:
            before = fh.read()
        self.draft("--chapter", "ch1-test.md")
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), before)

    def test_an_invented_number_produces_no_proposal(self):
        code, out = self.draft("--chapter", "ch1-test.md",
                               reply="本章覆盖 9999 个包，见 `MVStore.java:10`。")
        self.assertEqual(code, 1)
        self.assertIn("未通过契约", out)
        self.assertEqual(self.proposals(), [])

    def test_the_weakest_chapter_is_chosen_when_asked(self):
        code, out = self.draft("--weakest")
        self.assertEqual(code, 0, out[-300:])
        self.assertTrue(self.proposals())

    def test_no_target_is_a_clean_refusal(self):
        code, out = _fixture.run_inproc(self.root, "core/draft_paragraph.py")
        self.assertEqual(code, 1)
        self.assertIn("--chapter", out)


if __name__ == "__main__":
    unittest.main()
