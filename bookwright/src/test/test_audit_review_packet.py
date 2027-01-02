#!/usr/bin/env python3
"""Review packet: the single-chapter packet is self-contained and reads only whitelisted input."""

from __future__ import annotations

import hashlib
import json
import os
import unittest

import _fixture
from _cases import Base

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


class ChapterPacketTest(Base):
    def setUp(self):
        super().setUp()
        book = self.path("data", "book", "book.toml")
        with open(book, encoding="utf-8") as fh:
            text = fh.read()
        with open(book, "w", encoding="utf-8") as fh:
            fh.write(text.replace('root = "../h2/src/main"', 'src_main = "source"'))
        lines = [f"// line {number}" for number in range(1, 16)]
        lines[9] = "    // SENTINEL_SOURCE_LINE_10"
        self.write("source/MVStore.java", "\n".join(lines) + "\n")

    def path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    def packet(self, *args: str) -> tuple[int, str]:
        return self.run_script("audit/review_packet.py", "--chapter", "ch1-test.md", *args)

    def plant_leaks(self) -> list[str]:
        sentinels = [
            "LEAK_BENCHMARK_REPORT_SENTINEL",
            "LEAK_AUTOMATIC_SCORE_SENTINEL",
            "LEAK_OTHER_REVIEW_SENTINEL",
            "LEAK_TEST_REPORT_SENTINEL",
        ]
        self.write(
            "data/tmp/benchmarks/bench-x.json",
            json.dumps({"score": 99, "note": sentinels[0] + " " + sentinels[1]}),
        )
        self.write("data/tmp/plan999-blind/reviews/reviewer-1.md", sentinels[2])
        self.write("test-reports/latest/report.json", json.dumps({"report": sentinels[3]}))
        return sentinels

    def test_packet_inlines_target_glossary_referenced_map_and_source(self):
        code, out = self.packet()
        self.assertEqual(code, 0, out)
        # target chapter
        self.assertIn("# 第1章 测试章节", out)
        self.assertIn("正文一段。", out)
        # end-of-book glossary
        self.assertIn("## 书末术语表（只读快照）", out)
        self.assertIn("**ACID**: 事务特性。", out)
        self.assertIn("`back/glossary.md`", out)
        # explicitly referenced chapter snapshot (ch1 references 第2章)
        self.assertIn("## 被本章明确引用的章节快照（只读）", out)
        self.assertIn("### 第2章《测试章节》 — `ch2-test.md`", out)
        self.assertIn("另一个章节。详见第1章《测试章节》。", out)
        # book-level map / TOC names every chapter and marks the target
        self.assertIn("## 书级地图 / 目录（只读）", out)
        self.assertIn("`ch1-test.md` — 测试章节（目标章）", out)
        self.assertIn("第2章 `ch2-test.md` — 测试章节", out)
        # source snapshot at the cited file:line coordinate
        self.assertIn("## 源码快照（只读）", out)
        self.assertIn("### 源码：`MVStore.java`", out)
        self.assertIn("SENTINEL_SOURCE_LINE_10", out)
        self.assertIn("### 源码目录（只读）", out)

    def test_packet_does_not_leak_reports_scores_or_other_reviews(self):
        sentinels = self.plant_leaks()
        code, out = self.packet()
        self.assertEqual(code, 0, out)
        for sentinel in sentinels:
            self.assertNotIn(sentinel, out)
        self.assertNotIn(self.root, out)
        self.assertIn("不读取基准报告、自动评分、门禁结论或他人评审", out)

    def test_two_invocations_produce_identical_inputs_and_manifest(self):
        code, first = self.packet()
        self.assertEqual(code, 0, first)
        code, second = self.packet()
        self.assertEqual(code, 0, second)
        self.assertEqual(first, second)
        code, manifest_text = self.packet("--json")
        self.assertEqual(code, 0, manifest_text)
        manifest = json.loads(manifest_text)
        self.assertEqual(manifest["chapter"], "ch1-test.md")
        self.assertEqual(manifest["referenced_chapters"], [2])
        roles = [item["role"] for item in manifest["inputs"]]
        self.assertEqual(roles[0], "target")
        self.assertIn("glossary", roles)
        self.assertIn("referenced", roles)
        self.assertIn("book_map", roles)
        self.assertIn("source", roles)
        self.assertIn("source_directory", roles)
        self.assertTrue(all(len(item["sha256"]) == 64 for item in manifest["inputs"]))
        map_record = next(item for item in manifest["inputs"] if item["role"] == "book_map")
        directory_record = next(
            item for item in manifest["inputs"] if item["role"] == "source_directory"
        )
        self.assertGreater(map_record["bytes"], 0)
        self.assertGreater(directory_record["bytes"], 0)
        target = manifest["inputs"][0]
        with open(self.path("data", "manuscript", "ch1-test.md"), "rb") as fh:
            expected = hashlib.sha256(fh.read()).hexdigest()
        self.assertEqual(target["sha256"], expected)
        self.assertNotIn(self.root, json.dumps(manifest, ensure_ascii=False))

    def test_internal_markers_are_stripped_from_snapshots(self):
        path = self.path("data", "manuscript", "ch2-test.md")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n<!-- 围栏 ch2:2-1 -->\n")
        code, out = self.packet()
        self.assertEqual(code, 0, out)
        self.assertNotIn("围栏 ch2:2-1", out)

    def test_packet_expands_cited_line_to_complete_enclosing_method(self):
        lines = [f"// line {number}" for number in range(1, 17)]
        lines[0] = "public class MVStore {"
        lines[1] = "  void bump() {"
        lines[8] = "    int a = 1;"
        lines[9] = "    // SENTINEL_SOURCE_LINE_10"
        lines[12] = "    return;"
        lines[14] = "  }"
        lines[15] = "}"
        self.write("source/MVStore.java", "\n".join(lines) + "\n")
        code, out = self.packet()
        self.assertEqual(code, 0, out)
        self.assertIn("SENTINEL_SOURCE_LINE_10", out)
        self.assertIn("int a = 1;", out)
        self.assertIn("return;", out)
    def test_unknown_chapter_is_rejected_with_exit_two(self):
        code, out = self.run_script("audit/review_packet.py", "--chapter", "ch-missing.md")
        self.assertEqual(code, 2)
        self.assertIn("unknown chapter", out)

    def test_default_chapter_packet_keeps_complete_sources_beyond_300kb(self):
        path = self.path("data", "manuscript", "ch1-test.md")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n" + ("填充内容 " * 30000) + "\n")
        code, out = self.packet()
        self.assertEqual(code, 0, out)
        self.assertGreater(len(out.encode("utf-8")), 300000)
        self.assertNotIn("已达 --max-bytes 上限", out)
        self.assertIn("SENTINEL_SOURCE_LINE_10", out)
        self.assertIn("### 源码：`MVStore.java`", out)
        self.assertIn("## 书末术语表（只读快照）", out)

    def test_byte_cap_truncates_and_names_omitted_sections(self):
        code, out = self.packet("--max-bytes", "3000")
        self.assertEqual(code, 0, out)
        self.assertIn("已达 --max-bytes 上限", out)
        self.assertIn("未纳入的段落", out)
        self.assertLessEqual(len(out.encode("utf-8")), 3600)


if __name__ == "__main__":
    unittest.main()
