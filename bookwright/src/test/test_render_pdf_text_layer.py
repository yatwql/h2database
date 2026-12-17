#!/usr/bin/env python3
"""The PDF text layer: wrong characters are found by comparing with the source text."""

from __future__ import annotations

import importlib
import os
import re
import sys
import tempfile
import unittest
from collections import Counter
from unittest import mock

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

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


# Chromium's CMap for the subset that printed 昀 where the source said 最
def cmap_stream(*blocks: str) -> str:
    return (
        "begincmap\n1 begincodespacerange\n<0000><FFFF>\nendcodespacerange\n"
        + "\n".join(blocks)
        + "\nendcmap"
    )


def build_pdf(path: str, cmap: str | None) -> None:
    """A one-page PDF with one font, carrying `cmap` as its `/ToUnicode` stream."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=200)
    font = DictionaryObject()
    font[NameObject("/Type")] = NameObject("/Font")
    font[NameObject("/Subtype")] = NameObject("/Type1")
    font[NameObject("/BaseFont")] = NameObject("/Helvetica")
    if cmap is not None:
        stream = DecodedStreamObject()
        stream.set_data(cmap.encode("latin-1"))
        font[NameObject("/ToUnicode")] = writer._add_object(stream)
    fonts = DictionaryObject()
    fonts[NameObject("/F1")] = writer._add_object(font)
    resources = DictionaryObject()
    resources[NameObject("/Font")] = fonts
    page[NameObject("/Resources")] = resources
    with open(path, "wb") as handle:
        writer.write(handle)


def windowed(char: str, indexes) -> str:
    """One occurrence of `char` per index, each between its own 8-character neighbours."""
    return "".join(f"L{index:02d}abcde{char}R{index:02d}vwxyz" for index in indexes)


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

    def test_a_surplus_no_count_matches_is_still_paired_when_one_byte_away(self):
        # four 刺 shown, three 区 and one 甲 short: no count pairs up, but 刺 0x523A is
        # exactly one byte from 区 0x533A and only that neighbour is a character the
        # book uses, so the pair is evidence
        source_text, pdf_text = "区分区和区域甲", "刺分刺和刺域刺"
        mapping, notes = layer.plan(source_text, counts(source_text), counts(pdf_text), pdf_text)
        self.assertEqual(mapping, {"刺": "区"})
        self.assertEqual(notes, ["源文 甲×1，文本层少 1 次"])

    def test_a_byte_neighbour_pair_that_does_not_close_the_shortfall_is_reported(self):
        # two 刺 shown, three 区 short: the neighbour still fixes which character was
        # meant, and the occurrence it does not explain stays in the notes
        source_text, pdf_text = "区分区和区域", "刺分刺和域"
        mapping, notes = layer.plan(source_text, counts(source_text), counts(pdf_text), pdf_text)
        self.assertEqual(mapping, {"刺": "区"})
        self.assertEqual(notes, ["源文 区×3，文本层少 1 次"])

    def test_a_vote_that_settles_part_of_a_shortfall_leaves_the_rest_reported(self):
        # 甲 is short six times but only four of its occurrences are printed as 丙; the
        # other two are a different stray, so the pair covers four and two are reported
        source_text = windowed("甲", range(6))
        pdf_text = windowed("丙", range(4)) + windowed("丁", range(4, 6))
        mapping, notes = layer.plan(source_text, counts(source_text), counts(pdf_text), pdf_text)
        self.assertEqual(mapping, {"丙": "甲"})
        self.assertIn("源文 甲×6，文本层少 2 次", notes)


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


class SourceCountsTest(unittest.TestCase):
    """The merged document is the ground truth: what the renderers were handed."""

    def test_only_the_characters_a_reader_would_search_for_are_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "merged.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("最怕昀光，ＡＢＣ　abc\n")
            self.assertEqual(
                layer.source_counts(path),
                Counter(
                    {
                        "最": 1,
                        "怕": 1,
                        "昀": 1,
                        "光": 1,
                        "，": 1,
                        "Ａ": 1,
                        "Ｂ": 1,
                        "Ｃ": 1,
                        "　": 1,
                    }
                ),
            )

    def test_a_merged_document_that_is_not_there_is_no_baseline(self):
        self.assertEqual(layer.source_counts("/nonexistent/merged.md"), Counter())
        self.assertEqual(layer.read_source("/nonexistent/merged.md"), "")


class ContextVoteTest(unittest.TestCase):
    """Neighbours identify where in the source an occurrence was printed from."""

    def test_the_character_between_its_own_neighbours_wins_the_vote(self):
        source = windowed("甲", range(3))
        shown = windowed("丙", range(3))
        self.assertEqual(layer._context_vote("丙", shown, source), ("甲", 3, 0))

    def test_a_repeated_neighbourhood_is_searched_again_until_the_context_matches(self):
        # both occurrences share their left neighbours; only the second is the same place
        left, right = "L00abcde", "R00vwxyz"
        source = left + "乙" + "X" * 8 + left + "甲" + right
        self.assertEqual(layer._context_vote("丙", left + "丙" + right, source), ("甲", 1, 0))

    def test_a_character_the_context_never_places_gets_no_vote(self):
        self.assertEqual(layer._context_vote("丙", "丙", "甲乙"), (None, 0, 0))

    def test_a_context_that_occurs_once_with_other_neighbours_gets_no_vote(self):
        # the left neighbours are there in the source, but never with these on the right
        self.assertEqual(
            layer._context_vote("丙", "L00abcde丙R00vwxyz", "L00abcde乙XXXXXXXX"), (None, 0, 0)
        )

    def test_a_split_vote_reports_its_runner_up(self):
        source = windowed("甲", [0]) + windowed("乙", [1])
        shown = windowed("丙", [0, 1])
        best, votes, runner = layer._context_vote("丙", shown, source)
        self.assertEqual((best, votes, runner), ("甲", 1, 1))

    def test_a_clear_majority_repairs_a_many_to_one_mapping(self):
        # six 甲 and two 乙 printed as one character: no count can unpick it, the
        # neighbourhoods can, and the surplus that the vote settles is left empty
        source_text = windowed("甲", range(6)) + windowed("乙", range(6, 8))
        pdf_text = windowed("丙", range(8))
        mapping, notes = layer.plan(source_text, counts(source_text), counts(pdf_text), pdf_text)
        self.assertEqual(mapping, {"丙": "甲"})
        self.assertEqual(notes, ["源文 乙×2，文本层少 2 次"])


class SyntheticPdfTest(unittest.TestCase):
    """A PDF with one font and one CMap: the smallest file `repair` can act on."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pdf = os.path.join(self.tmp.name, "figure.pdf")

    def stream(self) -> str:
        fonts = layer._fonts(PdfReader(self.pdf))
        return next(iter(fonts.values()))["/ToUnicode"].get_object().get_data().decode("latin-1")

    def test_the_font_that_carries_a_to_unicode_stream_is_the_one_repaired(self):
        build_pdf(self.pdf, cmap_stream("1 beginbfchar\n<0001><6600>\nendbfchar"))
        self.assertEqual(
            layer.repair(self.pdf, {"昀": "最"}), {"fonts": 1, "entries": 1, "blocked": []}
        )
        self.assertIn("<0001><6700>", self.stream())
        self.assertNotIn("<6600>", self.stream())

    def test_a_font_already_right_is_counted_and_left_alone(self):
        build_pdf(self.pdf, cmap_stream("1 beginbfchar\n<0001><6600>\nendbfchar"))
        self.assertEqual(layer.repair(self.pdf, {"昀": "最"})["entries"], 1)
        self.assertEqual(
            layer.repair(self.pdf, {"昀": "最"}), {"fonts": 1, "entries": 0, "blocked": []}
        )

    def test_a_wide_range_that_hides_the_character_is_reported_rather_than_split(self):
        build_pdf(self.pdf, cmap_stream("1 beginbfrange\n<0001><0003><6600>\nendbfrange"))
        result = layer.repair(self.pdf, {"昀": "最"})
        self.assertEqual(result["entries"], 0)
        self.assertEqual(result["blocked"], ["区间 <0001..0003> 含可疑字符"])

    def test_a_pdf_with_no_font_resources_carries_no_stream(self):
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        with open(self.pdf, "wb") as handle:
            writer.write(handle)
        self.assertEqual(layer._fonts(PdfReader(self.pdf)), {})
        self.assertEqual(
            layer.repair(self.pdf, {"昀": "最"}), {"fonts": 0, "entries": 0, "blocked": []}
        )

    def test_a_font_without_a_to_unicode_stream_is_not_a_font_to_repair(self):
        build_pdf(self.pdf, None)
        self.assertEqual(layer._fonts(PdfReader(self.pdf)), {})
        self.assertEqual(
            layer.repair(self.pdf, {"昀": "最"}), {"fonts": 0, "entries": 0, "blocked": []}
        )

    def test_a_pdf_that_cannot_be_written_back_is_reported_not_raised(self):
        build_pdf(self.pdf, cmap_stream("1 beginbfchar\n<0001><6600>\nendbfchar"))
        with mock.patch.object(PdfWriter, "write", side_effect=OSError("read-only")):
            result = layer.repair(self.pdf, {"昀": "最"})
        self.assertEqual(result["entries"], 0)
        self.assertEqual(result["blocked"], ["写回失败：read-only"])

    def test_apply_without_a_merged_document_says_so_and_measures_nothing(self):
        self.assertEqual(
            layer.apply("/nonexistent.pdf", "/nonexistent/merged.md"),
            {
                "mapping": {},
                "entries": 0,
                "blocked": [],
                "notes": ["没有可对照的合并稿"],
                "missing_after": [],
                "suspicious_after": [],
            },
        )

    def test_apply_reads_plans_rewrites_and_re_measures(self):
        # the text layer says 昀 eight times; the merged document says 最, so the two
        # readings pair up and the re-measure after the rewrite finds nothing left
        build_pdf(self.pdf, cmap_stream("1 beginbfchar\n<0001><6600>\nendbfchar"))
        merged = os.path.join(self.tmp.name, "merged.md")
        with open(merged, "w", encoding="utf-8") as handle:
            handle.write("最" * 8)
        before, after = "昀" * 8, "最" * 8
        with mock.patch.object(
            layer.pdf_pages, "cached_page_texts", side_effect=[[before], [after]]
        ):
            result = layer.apply(self.pdf, merged)
        self.assertEqual(result["mapping"], {"昀": "最"})
        self.assertEqual(result["entries"], 1)
        self.assertEqual(result["missing_after"], [])
        self.assertEqual(result["suspicious_after"], [])


if __name__ == "__main__":
    unittest.main()
