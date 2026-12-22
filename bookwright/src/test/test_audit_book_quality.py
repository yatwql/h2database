#!/usr/bin/env python3
"""Book quality gate: the manuscript metrics and the thresholds they feed."""

from __future__ import annotations

import importlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture
from _cases import FixtureCase

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


def ladder_sections() -> str:
    """The four information-ladder headings every body chapter must carry."""
    stages = ("模块版图", "核心类型", "关键 API 与源码坐标", "阅读路径")
    return "".join(f"## 1.{i} {stage}\n\n详见第2章。\n" for i, stage in enumerate(stages, 1))


class BookQualityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        # refresh_config points the process at this book; put it back afterwards
        previous_env = os.environ.get("BOOK_ROOT")
        previous = importlib.import_module("lib._config").current()
        self.addCleanup(importlib.import_module("lib._config").reset, previous)
        if previous_env is None:
            self.addCleanup(os.environ.pop, "BOOK_ROOT", None)
        else:
            self.addCleanup(os.environ.__setitem__, "BOOK_ROOT", previous_env)
        _fixture.refresh_config(self.root)

    def gate(self):
        return _fixture.load_module(self.root, "book_quality")

    def rewrite_book_toml(self, files: str) -> None:
        """Replace the `[chapters] files` list of the fixture's book.toml."""
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        start = text.index("files = [")
        end = text.index("]", start) + 1
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text[:start] + f"files = {files}" + text[end:])

    def append_to_chapter(self, name: str, text: str) -> None:
        with open(os.path.join(self.root, "data", "manuscript", name), "a", encoding="utf-8") as fh:
            fh.write(text)

    def test_a_chapter_listed_but_absent_from_disk_is_skipped(self):
        self.rewrite_book_toml('["cover.md", "ch1-test.md", "ch2-test.md", "ch3-absent.md"]')
        module = self.gate()
        report = module.measure()
        self.assertNotIn("ch3-absent.md", report["per_file"])
        self.assertEqual(report["totals"]["files"], 2)

    def test_a_book_without_body_chapters_passes_and_says_so(self):
        self.rewrite_book_toml('["cover.md"]')
        module = self.gate()
        self.assertEqual(module.failures(module.measure()), [])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main([])
        self.assertEqual(code, 0)
        self.assertIn("全部达标", buffer.getvalue())

    def test_a_manuscript_that_meets_every_threshold_passes(self):
        for name in ("ch1-test.md", "ch2-test.md"):
            self.append_to_chapter(name, ladder_sections())
        module = self.gate()
        self.assertEqual(module.failures(module.measure()), [])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main([])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])

    def test_a_missing_ladder_layer_fails_the_gate(self):
        module = self.gate()
        problems = module.failures(module.measure())
        self.assertIn("chapter_ladder", " ".join(problems))

    def test_warn_only_turns_a_failing_gate_green(self):
        module = self.gate()
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main(["--warn-only"])
        self.assertEqual(code, 0)
        self.assertIn("未达标", buffer.getvalue())

    def test_the_book_quality_script_reports_through_the_error_wrapper(self):
        code, output = _fixture.run_inproc(self.root, "book_quality.py")
        self.assertEqual(code, 1, output[-300:])
        self.assertIn("未达标", output)

    def test_duplicate_excerpt_and_mechanism_keyword_readings_feed_the_gate(self):
        module = self.gate()
        block = "```go\nfunc RepeatedExcerptAcrossChapters() { return }\n```\n"
        for name in ("ch1-test.md", "ch2-test.md"):
            self.append_to_chapter(name, "\n" + block)
        state = os.path.join(self.root, "data", "state")
        os.makedirs(state, exist_ok=True)
        outline = {
            "chapters": [
                {
                    "file": name,
                    "packages": {
                        "pkg": {
                            "paths": [
                                {
                                    "entry": "ZzMechanismEntry",
                                    "sink": "pkg.sink",
                                    "hops": 1,
                                    "steps": [
                                        {
                                            "call": "pkg.step",
                                            "rel": "pkg.go",
                                            "line": 2,
                                        }
                                    ],
                                }
                            ]
                        }
                    },
                }
                for name in ("ch1-test.md", "ch2-test.md")
            ]
        }
        with open(os.path.join(state, "outline.json"), "w", encoding="utf-8") as fh:
            json.dump(outline, fh)
        report = module.measure()
        self.assertEqual(report["totals"]["cross_chapter_duplicate_fences"], 1)
        self.assertEqual(report["totals"]["mechanism_keyword_coverage"], 0.0)
        self.assertEqual(report["totals"]["mechanism_paths"], 2)
        self.assertEqual(report["totals"]["mechanism_steps"], 2)
        self.assertEqual(report["totals"]["mechanism_sinks"], 2)
        quality = module._config.POLICY.setdefault("quality", {})
        saved = {
            key: quality.get(key)
            for key in (
                "max_duplicate_excerpts",
                "min_mechanism_keyword_pct",
                "mechanism_sections_min",
            )
        }
        try:
            quality["max_duplicate_excerpts"] = 0
            quality["min_mechanism_keyword_pct"] = 80
            quality["mechanism_sections_min"] = 1
            problems = " ".join(module.failures(report))
        finally:
            for key, value in saved.items():
                if value is None:
                    quality.pop(key, None)
                else:
                    quality[key] = value
        self.assertIn("duplicate_excerpts", problems)
        self.assertIn("mechanism_keyword_coverage", problems)

    def test_title_and_diagram_readings_feed_the_gate(self):
        module = self.gate()
        for name in ("ch1-test.md", "ch2-test.md"):
            self.append_to_chapter(
                name,
                "\n**图 1-1: 模块分层与依赖方向**\n\n```text\nA -> B\n```\n",
            )
        report = module.measure()
        self.assertEqual(report["per_file"]["ch1-test.md"]["diagrams"], 2)
        self.assertGreater(report["per_file"]["ch1-test.md"]["title_chars"], 0)
        quality = module._config.POLICY.setdefault("quality", {})
        saved = {key: quality.get(key) for key in ("min_diagrams_per_chapter", "max_title_chars")}
        try:
            quality["min_diagrams_per_chapter"] = 99
            quality["max_title_chars"] = 1
            problems = " ".join(module.failures(report))
        finally:
            for key, value in saved.items():
                if value is None:
                    quality.pop(key, None)
                else:
                    quality[key] = value
        self.assertIn("chapter_diagrams", problems)
        self.assertIn("chapter_title_chars", problems)

    def test_coordinate_density_and_bare_diagram_readings_feed_the_gate(self):
        module = self.gate()
        body = "\n".join(
            [
                "## 1.1 机制",
                "",
                "正文先引 `Engine.java:1` 说明入口。",
                "再引 `Engine.java:2` 说明落点。",
                "",
                "```text",
                "┌────┐  ┌────┐",
                "│ A  │  │ B  │",
                "└────┘  └────┘",
                "```",
                "",
            ]
        )
        self.append_to_chapter("ch1-test.md", "\n" + body)
        report = module.measure()
        row = report["per_file"]["ch1-test.md"]
        self.assertGreaterEqual(row["max_section_coords"], 2)
        self.assertGreaterEqual(row["bare_diagrams"], 1)
        quality = module._config.POLICY.setdefault("quality", {})
        saved = {
            key: quality.get(key)
            for key in ("max_coordinates_per_prose_section", "max_bare_diagrams")
        }
        try:
            quality["max_coordinates_per_prose_section"] = 1
            quality["max_bare_diagrams"] = 0
            problems = " ".join(module.failures(report))
        finally:
            for key, value in saved.items():
                if value is None:
                    quality.pop(key, None)
                else:
                    quality[key] = value
        self.assertIn("section_coordinate_density", problems)
        self.assertIn("bare_diagrams", problems)


class LadderDeclarationTest(FixtureCase):
    """The four-layer ladder is the book's table of contents, not the toolchain's.

    A book declares its own layer headings in `book.toml [chapters] ladder`; declaring none
    means the gate does not judge it, and the report says `n/a` instead of `0/4`.
    """

    def declare_ladder(self, *names: str) -> None:
        path = os.path.join(self.root, "data", "book", "book.toml")
        text = self.read(path)
        listing = ", ".join(f'"{name}"' for name in names)
        marker = "[chapters]\n"
        self.assertIn(marker, text, "fixture book.toml lost its [chapters] table")
        self.write(
            os.path.join("data", "book", "book.toml"),
            text.replace(marker, marker + f"ladder = [{listing}]\n", 1),
        )

    def append_to_chapter(self, name: str, text: str) -> None:
        with open(os.path.join(self.root, "data", "manuscript", name), "a", encoding="utf-8") as fh:
            fh.write(text)

    def test_a_book_that_declares_no_ladder_is_not_judged_on_one(self):
        self.declare_ladder()
        module = self.module("book_quality")
        self.assertEqual(module.ladder_names(), ())
        problems = " ".join(module.failures(module.measure()))
        self.assertNotIn("chapter_ladder", problems)

    def test_the_report_writes_na_rather_than_a_zero_reading(self):
        self.declare_ladder()
        module = self.module("book_quality")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            module.main([])
        self.assertIn("阶梯 0/n/a", buffer.getvalue())

    def test_the_declared_names_are_what_the_gate_asks_each_chapter_for(self):
        self.declare_ladder("骨架", "入口")
        module = self.module("book_quality")
        self.assertEqual(module.ladder_names(), ("骨架", "入口"))
        problems = " ".join(module.failures(module.measure()))
        self.assertIn("chapter_ladder", problems)

    def test_a_chapter_carrying_every_declared_layer_passes(self):
        self.declare_ladder("骨架", "入口")
        for name in ("ch1-test.md", "ch2-test.md"):
            self.append_to_chapter(
                name, "## 1.8 骨架\n\n详见第2章。\n\n## 1.9 入口\n\n详见第2章。\n"
            )
        module = self.module("book_quality")
        self.assertNotIn("chapter_ladder", " ".join(module.failures(module.measure())))


class LongLineThresholdTest(FixtureCase):
    """The length that makes a line overlong is configured, not compiled in."""

    def set_toolchain(self, key: str, value: int) -> None:
        """Write one number into the fixture book's `[toolchain]`."""
        rel = os.path.join("data", "config", "base.json")
        payload = json.loads(self.read(os.path.join(self.root, rel)))
        payload["toolchain"][key] = value
        self.write(rel, json.dumps(payload, ensure_ascii=False))

    def test_the_reading_moves_when_the_configured_length_moves(self):
        module = self.module("book_quality")
        self.assertEqual(module.long_line_chars(), module.LONG_LINE_CHARS)
        self.assertEqual(module.measure()["totals"]["long_lines"], 0)

        self.set_toolchain("long_line_chars", 5)
        module = self.module("book_quality")
        totals = module.measure()["totals"]
        self.assertEqual(totals["long_line_chars"], 5)
        self.assertGreater(totals["long_lines"], 0)

    def test_the_report_names_the_number_that_counted_and_says_if_it_is_the_default(self):
        module = self.module("book_quality")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            module.main([])
        self.assertIn(f"超长行 > {module.LONG_LINE_CHARS} 字（默认值）", buffer.getvalue())

        self.set_toolchain("long_line_chars", 40)
        module = self.module("book_quality")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            module.main([])
        self.assertIn("超长行 > 40 字，", buffer.getvalue())


class SentencePoolTest(FixtureCase):
    """What the average sentence length is measured over: layout is not writing."""

    def append_to_chapter(self, name: str, text: str) -> None:
        with open(os.path.join(self.root, "data", "manuscript", name), "a", encoding="utf-8") as fh:
            fh.write(text)

    def sentences(self) -> int:
        module = self.module("book_quality")
        return module.measure()["totals"]["sentences"]

    def test_a_drawing_outside_a_fence_is_not_a_sentence(self):
        before = self.sentences()
        self.append_to_chapter(
            "ch1-test.md",
            "\n"
            "    树高度 ─▶ 4 ┤ ╱╲╱╲ 尺寸 16/48/128 的曲线，3 ┤ ╱ ╲ ╱ ╲\n"
            "    keysPerPage=16: log_16(1,000,000) + 1 ≈ 6\n"
            "\n"
            "**图 1-2: 树高度与数据量的关系**\n",
        )
        self.assertEqual(self.sentences(), before)

    def test_a_prose_paragraph_does_add_a_sentence(self):
        before = self.sentences()
        self.append_to_chapter("ch1-test.md", "\n这一段是真散文，应当被数成一句。\n")
        self.assertEqual(self.sentences(), before + 1)


class MergedProseDuplicateTest(FixtureCase):
    """The duplicate-sentence ceiling reads the merged document as well as the chapters.

    The chapter reading counts a sentence repeated across files, so the header a generated
    block writes again for every figure inside one file counts for nothing there — while
    the reader of the merged document meets every copy of it.
    """

    REPEATED = (
        "这一段说明文字在合并稿里被重复写了好几遍，它代表生成块逐图重复的那行表头与说明。",
        "这一句同样在合并稿里反复出现，读者翻过两页就会看到字面完全一样的句子。",
        "第三句也是重复的候选，它足够长，所以去重之后仍然算得上一句可比较的话。",
    )
    DISTINCT = (
        "第一句只出现一次，它是合并稿里正常的一段叙述，没有第二处副本。",
        "第二句也只出现一次，讲的是另一件事，与前后两句都不构成重复。",
        "第三句把话题换到别处，读者从头读到尾只会在这里见到它，别处没有。",
    )

    def write_merged(self, *sentences: str) -> None:
        """Materialise the merged document the build would write."""
        self.write(os.path.join("dist", "test-book.md"), "\n\n".join(sentences) + "\n")

    def problems(self) -> list[str]:
        module = self.module("book_quality")
        return module.failures(module.measure())

    def reported(self, name: str, problems: list[str]) -> list[str]:
        """The findings the check of that name wrote: the name up to its colon."""
        return [p for p in problems if p.split(":", 1)[0] == name]

    def test_a_merged_document_past_the_ceiling_fails_and_names_the_merged_document(self):
        self.write_merged(*self.REPEATED, *self.REPEATED)
        problems = self.problems()
        failed = self.reported("merged_duplicate_ratio", problems)
        self.assertTrue(failed, problems)
        self.assertIn("合并稿", failed[0])

    def test_both_readings_are_green_when_neither_place_repeats(self):
        self.write_merged(*self.DISTINCT)
        problems = self.problems()
        self.assertEqual(self.reported("merged_duplicate_ratio", problems), [])
        self.assertEqual(self.reported("duplicate_ratio", problems), [])

    def test_a_merged_document_that_was_not_built_is_skipped_and_the_report_says_so(self):
        self.assertFalse(os.path.exists(self.dist("test-book.md")))
        self.assertEqual(self.reported("merged_duplicate_ratio", self.problems()), [])
        module = self.module("book_quality")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            module.main([])
        self.assertIn("重复句（合并稿）：test-book.md 未生成，跳过", buffer.getvalue())


class ExerciseFloorTest(FixtureCase):
    """One floor: the exercise count is judged by [thresholds], not a second copy."""

    def test_the_floor_comes_from_the_thresholds_table(self):
        module = self.module("book_quality")
        floor = int(module._config.THRESHOLDS.get("exercises_min_per_chapter", 3))
        # the fixture declares 0, and its chapters carry no exercises
        self.assertEqual(floor, 0)

    def test_a_second_floor_under_quality_is_not_consulted(self):
        module = self.module("book_quality")
        self.assertNotIn("min_exercises_per_chapter", module._config.POLICY.get("quality") or {})


class ChapterLinesBandTest(FixtureCase):
    """A chapter's length band is the book's declaration; the policy value is only what a
    book that declares none falls back to, and the report has to say which judged it.

    The unit is non-blank lines per **file**: one file often holds two chapters, so a band
    stated in chapters would be a band nobody can check.
    """

    def declare_band(self, floor: int, ceiling: int) -> None:
        self.append_book_toml(f"[quality]\nchapter_lines = [{floor}, {ceiling}]")

    def body_lines(self) -> list[int]:
        """Non-blank lines of each body chapter — the band's own unit."""
        per_file = self.module("book_quality").measure()["per_file"]
        return [v["lines"] for name, v in per_file.items() if name.startswith("ch")]

    def test_a_chapter_inside_the_declared_band_passes(self):
        floor, ceiling = min(self.body_lines()), max(self.body_lines())
        self.declare_band(floor, ceiling)
        module = self.module("book_quality")
        self.assertEqual(module.chapter_lines_band(), (floor, ceiling, True))
        self.assertNotIn("chapter_length", " ".join(module.failures(module.measure())))

    def test_a_chapter_past_the_declared_ceiling_fails(self):
        floor, ceiling = min(self.body_lines()), max(self.body_lines())
        self.declare_band(floor, ceiling - 1)
        module = self.module("book_quality")
        self.assertIn("chapter_length", " ".join(module.failures(module.measure())))

    def test_a_book_that_declares_no_band_gets_the_default_and_says_so(self):
        module = self.module("book_quality")
        quality = module._config.POLICY["quality"]
        self.assertEqual(
            module.chapter_lines_band(),
            (quality["min_chapter_lines"], quality["max_chapter_lines"], False),
        )
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            module.main([])
        self.assertIn("（默认值：书未声明 chapter_lines）", buffer.getvalue())


class ChapterGrowthRatchetTest(FixtureCase):
    """Growth the band cannot see: the baseline records today's count per file and only
    growth past `max_chapter_growth_pct` past it is a finding."""

    def record(self) -> None:
        """Record today's counts through the gate's own writer."""
        module = self.module("book_quality")
        module.record_growth_baseline(module.measure())

    def recorded(self) -> dict:
        path = self.module("book_quality")._baseline.path_for("chapter-lines")
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)

    def write_recorded(self, counts: dict) -> None:
        payload = {**self.recorded(), "files": counts}
        path = self.module("book_quality")._baseline.path_for("chapter-lines")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)

    def test_the_limit_is_the_configured_percentage(self):
        module = self.module("book_quality")
        quality = module._config.POLICY["quality"]
        self.assertNotIn("max_chapter_growth_pct", quality)
        self.assertEqual(module.growth_limit_pct(), 10.0)

    def test_a_file_at_its_recorded_count_passes(self):
        self.record()
        module = self.module("book_quality")
        self.assertNotIn("chapter_growth", " ".join(module.failures(module.measure())))

    def test_a_file_past_its_recorded_count_plus_the_limit_fails(self):
        self.record()
        counts = dict(self.recorded()["files"])
        grown = next(iter(counts))
        # 20% over the recorded count, past the configured 10%
        counts[grown] = int(counts[grown] / 1.2)
        self.write_recorded(counts)
        module = self.module("book_quality")
        problems = " ".join(module.failures(module.measure()))
        self.assertIn("chapter_growth", problems)
        self.assertIn(grown, problems)

    def test_shape_thresholds_are_enforced_only_when_declared(self):
        module = self.module("book_quality")
        quality = module._config.POLICY.setdefault("quality", {})
        keys = (
            "max_level2_per_chapter",
            "min_level3_per_chapter",
            "min_fences_per_chapter",
            "max_table_rows_per_chapter",
        )
        saved = {key: quality.get(key) for key in keys}
        try:
            quality.update(
                {
                    "max_level2_per_chapter": 0.1,
                    "min_level3_per_chapter": 99,
                    "min_fences_per_chapter": 99,
                    "max_table_rows_per_chapter": 0.1,
                }
            )
            problems = " ".join(module.failures(module.measure()))
            for label in ("shape_level2", "shape_level3", "shape_fences", "shape_table_rows"):
                self.assertIn(label, problems)
        finally:
            for key, value in saved.items():
                if value is None:
                    quality.pop(key, None)
                else:
                    quality[key] = value

    def test_mechanism_chain_lines_counts_ordered_arrows_outside_layout(self):
        module = _fixture.load_module(self.root, "book_quality")
        text = (
            "## 1.1 机制\n\n`Commit` → `Tx.check` → `freelist.count` 形成提交链。\n"
            "`A` → `B`\n"
            "| `A` | -> | -> |\n"
            "```text\n`A` -> `B` -> `C`\n```\n"
        )
        self.assertEqual(module._mechanism_chain_lines(text), 1)

    def test_duplicate_fences_counts_excess_identical_fences(self):
        module = _fixture.load_module(self.root, "book_quality")
        block = "```go\nfunc OpenDatabaseFile() error { return nil }\n```\n"
        self.assertEqual(module._duplicate_fences(block + "\n" + block), 1)
        self.assertEqual(module._duplicate_fences(block), 0)


class MechanismDepthGateTest(FixtureCase):
    """Core mechanism methods need step prose, not just names or call-chain tables."""

    def write_outline(self) -> None:
        self.write(
            os.path.join("data", "state", "outline.json"),
            json.dumps(
                {
                    "chapters": [
                        {
                            "file": "ch1-test.md",
                            "packages": {
                                "pkg": {
                                    "key_classes": [
                                        {
                                            "name": "Tx",
                                            "kind": "type",
                                            "api": ["Commit", "Run"],
                                            "api_lines": {"Commit": 10, "Run": 20},
                                        }
                                    ],
                                    "paths": [
                                        {
                                            "entry": "Tx.Commit",
                                            "entry_rel": "tx.go",
                                            "entry_line": 10,
                                            "sink": "Tx.write",
                                            "sink_rel": "tx.go",
                                            "sink_line": 30,
                                            "hops": 1,
                                            "steps": [
                                                {
                                                    "call": "Tx.write",
                                                    "rel": "tx.go",
                                                    "line": 12,
                                                }
                                            ],
                                        }
                                    ],
                                }
                            },
                        }
                    ]
                }
            ),
        )

    def append(self, text: str) -> None:
        with open(
            os.path.join(self.root, "data", "manuscript", "ch1-test.md"),
            "a",
            encoding="utf-8",
        ) as fh:
            fh.write(text)

    def problems(self) -> list[str]:
        module = self.module("book_quality")
        quality = module._config.POLICY.setdefault("quality", {})
        saved = quality.get("min_mechanism_depth_pct")
        try:
            quality["min_mechanism_depth_pct"] = 80
            return module.failures(module.measure())
        finally:
            if saved is None:
                quality.pop("min_mechanism_depth_pct", None)
            else:
                quality["min_mechanism_depth_pct"] = saved

    def test_names_in_tables_or_call_chains_do_not_count_as_depth(self) -> None:
        self.write_outline()
        self.append("\n| `Tx.Commit` | `Tx.write` |\n| --- | --- |\n\n`Tx.Commit` → `Tx.write`\n")
        problems = " ".join(self.problems())
        self.assertIn("mechanism_depth", problems)

    def test_step_prose_with_state_and_branch_actions_passes(self) -> None:
        self.write_outline()
        self.append("\n`Tx.Commit` 先写入状态并回滚失败分支，再调用 `Tx.write` 写入状态并刷新。\n")
        problems = " ".join(self.problems())
        self.assertNotIn("mechanism_depth", problems)


class ReaderSurfaceGateTest(FixtureCase):
    """The reader view carries no internal markers and no cross-chapter template lines."""

    def test_reader_view_markers_fail_and_clean_view_passes(self) -> None:
        self.write(
            os.path.join("dist", "test-book.md"),
            "# 测试之书\n\n<!-- generated:paths -->\n正文。\n<!-- 围栏 ch1:1-2 -->\n",
        )
        module = self.module("book_quality")
        report = module.measure()
        self.assertEqual(report["reader_view"]["count"], 2)
        problems = module.failures(report)
        self.assertIn("reader_view_markers", " ".join(problems))
        self.write(os.path.join("dist", "test-book.md"), "# 测试之书\n\n正文。\n")
        module = self.module("book_quality")
        problems = module.failures(module.measure())
        self.assertNotIn("reader_view_markers", " ".join(problems))

    def test_cross_chapter_template_lines_and_ratio_fail(self) -> None:
        repeated = "\n本章覆盖 1 个包、240 行实现，主干为示例包，这是逐章复制的模板句。\n"
        for name in ("ch1-test.md", "ch2-test.md"):
            with open(
                os.path.join(self.root, "data", "manuscript", name),
                "a",
                encoding="utf-8",
            ) as fh:
                fh.write(repeated)
        module = self.module("book_quality")
        report = module.measure()
        self.assertGreaterEqual(report["totals"]["cross_chapter_template_lines"], 1)
        self.assertGreater(report["totals"]["template_line_ratio"], 0.0)
        problems = " ".join(module.failures(report))
        self.assertIn("cross_chapter_template_lines", problems)
        quality = module._config.POLICY.setdefault("quality", {})
        saved = quality.get("max_template_line_ratio")
        try:
            quality["max_template_line_ratio"] = 0.0
            self.assertIn("template_line_ratio", " ".join(module.failures(module.measure())))
        finally:
            if saved is None:
                quality.pop("max_template_line_ratio", None)
            else:
                quality["max_template_line_ratio"] = saved


if __name__ == "__main__":
    unittest.main()
