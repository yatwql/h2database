#!/usr/bin/env python3
"""The PDF text layer: wrong characters are found by comparing with the source text."""

from __future__ import annotations

import importlib
import os
import re
import sys
import unittest
from collections import Counter

TAGS = ("layer:render", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

layer = importlib.import_module("render.pdf_text_layer")

# one CMap block, with the count operand the grammar puts in front of it
BLOCK_RE = re.compile(r"(\d+)\s+begin(bfchar|bfrange)(.*?)end\2", re.S)


def declared_counts(stream: str) -> list[tuple[str, int, int]]:
    """(kind, declared count, pairs found) for every block of a CMap stream."""
    found = []
    for match in BLOCK_RE.finditer(stream):
        entries = [line for line in match.group(3).splitlines() if line.strip()]
        found.append((match.group(2), int(match.group(1)), len(entries)))
    return found


def counts(text: str) -> Counter:
    return layer.char_counts(text)


class PlanTest(unittest.TestCase):
    def test_the_same_character_off_by_one_byte_is_paired(self):
        # 区 0x533A printed as 刺 0x523A; the counts agree, and only one candidate does
        source = counts("区分区和区域")
        shown = counts("刺分刺和刺域")
        mapping, notes = layer.plan("区分区和区域", source, shown, "刺分刺和刺域")
        self.assertEqual(mapping, {"刺": "区"})
        self.assertEqual(notes, [])

    def test_a_character_that_is_only_sometimes_wrong_is_not_rewritten(self):
        # 然 is a real character of the book; 78 of its occurrences are really 父.
        # A count cannot say which, so the pair is reported and left alone.
        source = counts("自然然后父节点自然")
        shown = counts("自然然后然节点自然")
        mapping, notes = layer.plan("自然然后父节点自然", source, shown, "自然然后然节点自然")
        self.assertEqual(mapping, {})
        self.assertTrue(any("父" in note or "然" in note for note in notes))

    def test_an_unequal_pair_is_reported_not_guessed(self):
        # three 甲 in the source, one in the text layer, and one stray 丙: one stray
        # cannot explain two missing characters, so nothing is rewritten
        source = counts("甲甲甲")
        shown = counts("甲丙")
        mapping, notes = layer.plan("甲甲甲", source, shown, "甲丙")
        self.assertEqual(mapping, {})
        self.assertTrue(notes)


class RepairTest(unittest.TestCase):
    def test_a_bfchar_entry_is_rewritten_and_a_wide_range_is_left_alone(self):
        cmap = (
            "begincmap\n1 begincodespacerange\n<0000><FFFF>\nendcodespacerange\n"
            "2 beginbfchar\n<3497><66FF>\n<3498><6600>\nendbfchar\n"
            "1 beginbfrange\n<3EFF><3FFF><7167>\nendbfrange\nendcmap"
        )
        updated, changed, blocked = layer._rewrite_cmap(cmap, {"昀": "最"})
        self.assertEqual(changed, 1)
        self.assertIn("<3498><6700>", updated)
        self.assertNotIn("<3498><6600>", updated)
        self.assertEqual(blocked, [])

    def test_a_range_that_hides_a_wrong_character_is_reported(self):
        cmap = "beginbfrange\n<6700><6702><6600>\nendbfrange"
        _updated, changed, blocked = layer._rewrite_cmap(cmap, {"昀": "最"})
        self.assertEqual(changed, 0)
        self.assertTrue(blocked)

    def test_every_rewritten_block_declares_the_pairs_it_carries(self):
        # the count operand is part of the block: a dropped entry must lower it, and a
        # block appended at the end must carry one at all
        cmap = (
            "begincmap\n1 begincodespacerange\n<0000><FFFF>\nendcodespacerange\n"
            "3 beginbfchar\n<3497><66FF>\n<3498><6600>\n<3499><523A>\nendbfchar\n"
            "2 beginbfrange\n<3EFF><3EFF><6600>\n<4000><4002><5000>\nendbfrange\nendcmap"
        )
        updated, changed, _blocked = layer._rewrite_cmap(cmap, {"昀": "最", "刺": "区"})
        self.assertEqual(changed, 3)
        counts = declared_counts(updated)
        self.assertEqual(counts, [("bfchar", 1, 1), ("bfrange", 1, 1), ("bfchar", 3, 3)])
        for kind, declared, pairs in counts:
            self.assertEqual(declared, pairs, f"{kind} declares {declared}, carries {pairs}")

    def test_nothing_to_repair_touches_no_file(self):
        self.assertEqual(
            layer.repair("/nonexistent.pdf", {}), {"fonts": 0, "entries": 0, "blocked": []}
        )


if __name__ == "__main__":
    unittest.main()
