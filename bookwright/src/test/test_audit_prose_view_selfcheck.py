#!/usr/bin/env python3
"""Structure must never stand in for content, in every reading the gates take.

`rf-258` was one instance of a class: a gate counted a token over the raw file, and the
caption, the picture line or a fence supplied that token, so the reading could not fail.
The fix for one gate is a fix for one gate; this case pins the class. It builds a
manuscript whose figures have a caption, a picture line and a drawing and whose prose is
empty, then asks the prose-derived readings the same question in four places — every one
of them must see nothing, and the citation reading must see that no figure is introduced.
A gate that answers otherwise is reading structure as prose, which is exactly the defect
this file exists to catch before a reader does.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

# A figure with every structural token a reader-visible figure carries: a caption that
# reads `图 N-M`, a picture line that repeats the number, and a drawing. No prose.
FIGURE = "**图 {number}: {title}**\n\n![图 {number}: {title}](assets/diagrams/x.svg)\n\n```text\n{body}\n```\n\n"


class ProseViewSelfCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.config = _fixture.load_module(self.root, "_config")
        self.contract = _fixture.load_module(self.root, "content_contract")
        self.prose = _fixture.load_module(self.root, "prose_quality")
        self.style = _fixture.load_module(self.root, "style_rules")
        self.manuscript = os.path.join(self.root, "data", "manuscript")
        self.chapter = [path for path in self.config.chapter_files() if "ch1" in path][0]
        self.figures = 3

    def write_structure_only(self) -> None:
        """Figures in full, prose in none: the state a raw-text reading mistakes for cited."""
        body = "\n".join(
            FIGURE.format(
                number=f"1-{index}",
                title=f"第 {index} 张图的标题",
                body=f"┌─────┐\n│ box │\n└─────┘\n排序过程如图 1-{index} 所示",
            )
            for index in range(1, self.figures + 1)
        )
        with open(self.chapter, "w", encoding="utf-8") as handle:
            handle.write("# 第1章 结构不算内容\n\n" + body)

    def test_a_caption_and_a_picture_line_are_not_a_citation(self):
        self.write_structure_only()
        # the fixture module is loaded dynamically, so its return type is widened here
        findings: list[dict] = list(self.contract.citation_problems(self.contract.figures()))
        uncited = [(int(item["chapter"]), int(item["number"])) for item in findings]
        mine = sorted(pair for pair in uncited if pair[0] == 1)
        self.assertEqual(
            mine,
            [(1, index) for index in range(1, self.figures + 1)],
            "the caption and the picture line must not stand in for a prose sentence",
        )

    def test_a_drawing_is_not_a_figure_reference_in_prose(self):
        self.write_structure_only()
        # the fence body carries `如图 1-N 所示` too: a reference inside a drawing is part
        # of the drawing, not a sentence introducing it, so the form check sees no prose
        # references at all — and therefore no variants to report
        self.assertEqual(self.contract.reference_form_problems(), [])

    def test_a_caption_is_not_a_sentence(self):
        self.write_structure_only()
        metrics = self.prose.measure()["per_file"]
        # a build may leave front matter out of `per_file`; either way it has no sentences
        row = metrics.get(os.path.basename(self.chapter), {})
        self.assertEqual(
            row.get("sentences", 0),
            0,
            "captions, picture lines and fences are not sentences",
        )

    def test_a_drawing_does_not_trip_the_style_rules(self):
        self.write_structure_only()
        self.assertEqual(self.style.check_file(self.chapter), [])


if __name__ == "__main__":
    unittest.main()
