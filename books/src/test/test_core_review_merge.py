#!/usr/bin/env python3
"""Merging a review with the gates: what both sides flag is the must-fix list."""

from __future__ import annotations

import glob
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

CHAPTER = """# 第1章 测试章节

> **本章导读**: 这是一个测试章节。

## 1.1 小节

正文一段。这是全书唯一一处直接写死阈值的地方，没有给出坐标。

正文引用 `MVStore.java:10` 与 `MVStore.bumpChunk()`。

## 1.2 小节

这一段的论述从背景直接跳到结论，中间没有交代前提。

## 1.9 本章小结

小结。
"""

# What the review says about its own section: one finding whose quote is in the chapter,
# one that quotes a sentence nobody wrote.
IN_LEAD = {
    "section": "1.1 小节",
    "quote": "正文一段。",
    "reason": "断言没有解释，读者不知道阈值从哪来",
    "evidence": "可补一句源码坐标",
}
SYNTHETIC = {
    "section": "1.2 小节",
    "quote": "这一段的论述从背景直接跳到结论",
    "reason": "缺少前提",
    "evidence": "先交代触发条件",
}
STALE = {
    "section": "1.2 小节",
    "quote": "这句话正文里早就没有了。",
    "reason": "过期的引用",
    "evidence": "",
}

# One file, two H1 chapters: `--chapter <file>` names the first of them, and the gates
# report lines against the whole file.
TWO_CHAPTERS = """# 第1章 测试章节

## 1.1 小节

第一节的正文，只说第一个 H1 里的事。

## 1.9 本章小结

第一节的小结。

# 第2章 测试章节

## 2.1 小节

第二节的正文，只说第二个 H1 里的事。

## 2.9 本章小结

第二节的小结。
"""


def claims_json(*lines: int) -> dict:
    """A `claims.py --json` payload, in the shape the gate actually prints."""
    return {
        "counts": {"files": {"ch1-test.md": len(lines)}, "total": len(lines)},
        "regressions": [],
        "findings": {
            "ch1-test.md": [{"line": line, "text": f"第 {line} 行的强断言"} for line in lines]
        },
    }


def depth_json(*lines: int) -> dict:
    """A `content_depth.py --json` payload, in the shape the gate actually prints."""
    return {
        "count": len(lines),
        "by_kind": {"EXCERPT": len(lines)},
        "new": 0,
        "stale": [],
        "findings": [
            {
                "file": "ch1-test.md",
                "line": line,
                "kind": "EXCERPT",
                "detail": f"第 {line} 行的摘录漂移",
            }
            for line in lines
        ],
    }


class MergeCase(unittest.TestCase):
    """One fixture book whose `ch1-test.md` holds `TEXT`, and a gate pair to mock.

    A file may hold more than one H1, so `TEXT` is what a case varies: the chapter the
    merge measures is the property under test, not a detail of the fixture.
    """

    TEXT = CHAPTER
    TITLE = "第1章 测试章节"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(
            self.tmp.name,
            extra={
                "data/manuscript/ch1-test.md": self.TEXT,
            },
        )
        self.mod = _fixture.load_module(self.root, "review_merge")
        self.manuscript = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        self.commands: list[list[str]] = []

    # -- helpers ---------------------------------------------------------
    def line_of(self, needle: str) -> int:
        """1-based line of the first line of the chapter that contains `needle`."""
        for number, line in enumerate(self.TEXT.splitlines(), 1):
            if needle in line:
                return number
        raise AssertionError(needle)

    def write_review(
        self,
        findings: list[dict],
        *,
        name: str = "ch1-test.json",
        file: str = "ch1-test.md",
        chapter: str | None = None,
    ) -> str:
        path = os.path.join(self.root, "data", "tmp", "llm", "review", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload = {
            "file": file,
            "chapter": chapter or self.TITLE,
            "section": chapter or self.TITLE,
            "findings": findings,
        }
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        return path

    def merge(
        self, *args: str, claims: dict | None = None, depth: dict | None = None
    ) -> tuple[int, str]:
        payloads = {
            "claims.py": claims if claims is not None else claims_json(),
            "content_depth.py": depth if depth is not None else depth_json(),
        }

        def fake_run(command, **_kwargs):
            self.commands.append(list(command))
            script = next((part for part in command if part.endswith(".py")), "")
            body = payloads.get(os.path.basename(script), {})
            return mock.Mock(stdout=json.dumps(body, ensure_ascii=False))

        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod.subprocess, "run", side_effect=fake_run),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def reports(self) -> list[str]:
        """Every merge report in the scratch folder, in name order."""
        folder = os.path.join(self.root, "data", "tmp", "llm", "review")
        return sorted(glob.glob(os.path.join(folder, "*.merged.json")))

    def merged(self) -> dict:
        paths = self.reports()
        self.assertEqual(len(paths), 1, paths)
        with open(paths[0], encoding="utf-8") as fh:
            return json.load(fh)

    def report_at(self, name: str) -> dict:
        """The report one run wrote, for a case that plants other reports too."""
        path = os.path.join(self.root, "data", "tmp", "llm", "review", name)
        self.assertTrue(os.path.isfile(path), path)
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)

    def status_of(self, report: dict, section: str) -> str:
        for item in report["sections"]:
            if item["section"] == section:
                return item["status"]
        raise AssertionError(f"{section} is not in {report['sections']}")


class ReviewMergeTest(MergeCase):
    """One H1 chapter: the caller names the file, the review names the chapter."""

    # -- classification --------------------------------------------------
    def test_a_section_flagged_by_both_sides_is_the_intersection(self):
        self.write_review([IN_LEAD])
        code, out = self.merge(
            "--chapter", "ch1-test.md", claims=claims_json(self.line_of("正文引用"))
        )
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report["counts"]["intersection"], 1)
        self.assertEqual(self.status_of(report, "1.1 小节"), "intersection")
        row = next(item for item in report["sections"] if item["section"] == "1.1 小节")
        self.assertEqual(row["script"][0]["gate"], "claims")
        self.assertEqual(row["model"][0]["quote"], IN_LEAD["quote"])

    def test_a_section_only_the_review_names_is_advisory(self):
        self.write_review([SYNTHETIC])
        code, out = self.merge("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report["counts"], {"intersection": 0, "model_only": 1, "script_only": 0})
        self.assertEqual(self.status_of(report, "1.2 小节"), "model_only")

    def test_a_section_only_the_gates_name_is_advisory(self):
        self.write_review([])
        code, out = self.merge("--chapter", "ch1-test.md", depth=depth_json(self.line_of("小结。")))
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report["counts"]["script_only"], 1)
        self.assertEqual(self.status_of(report, "1.9 本章小结"), "script_only")
        self.assertEqual(report["sections"][0]["script"][0]["kind"], "EXCERPT")

    def test_a_section_named_in_prose_still_joins_the_gates(self):
        """The fuzzy match alone decides must-fix: a paraphrased title must still join."""
        self.write_review([{**IN_LEAD, "section": "1.1 小节里的阈值"}])
        code, out = self.merge(
            "--chapter", "ch1-test.md", claims=claims_json(self.line_of("正文引用"))
        )
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual([row["section"] for row in report["sections"]], ["1.1 小节"])
        self.assertEqual(report["sections"][0]["status"], "intersection")

    def test_a_gate_line_is_mapped_to_the_section_above_it(self):
        self.write_review([])
        code, out = self.merge(
            "--chapter", "ch1-test.md", claims=claims_json(self.line_of("这一段的论述"))
        )
        self.assertEqual(code, 0, out[-300:])
        self.assertEqual(self.status_of(self.merged(), "1.2 小节"), "script_only")

    def test_the_report_lists_the_intersection_first(self):
        self.write_review([SYNTHETIC, IN_LEAD])
        code, out = self.merge(
            "--chapter", "ch1-test.md", claims=claims_json(self.line_of("正文引用"))
        )
        self.assertEqual(code, 0, out[-300:])
        statuses = [row["status"] for row in self.merged()["sections"]]
        self.assertEqual(statuses, ["intersection", "model_only"])
        self.assertLess(out.index("交集"), out.index("仅评审"))

    def test_a_quote_no_longer_in_the_chapter_is_dropped(self):
        self.write_review([IN_LEAD, STALE])
        code, out = self.merge("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report["dropped"], 1)
        self.assertEqual([row["section"] for row in report["sections"]], ["1.1 小节"])

    def test_both_gates_run_as_child_processes_with_json(self):
        self.write_review([IN_LEAD])
        self.merge("--chapter", "ch1-test.md")
        scripts = [os.path.basename(command[1]) for command in self.commands]
        self.assertEqual(scripts, ["claims.py", "content_depth.py"])
        self.assertTrue(all("--json" in command for command in self.commands), self.commands)

    def test_a_gate_that_prints_nothing_is_reported_not_raised(self):
        self.write_review([IN_LEAD])

        def silent_run(command, **_kwargs):
            if command[1].endswith("claims.py"):
                return mock.Mock(stdout="Traceback (most recent call last)")
            body = json.dumps(depth_json(self.line_of("小结。")), ensure_ascii=False)
            return mock.Mock(stdout=body)

        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod.subprocess, "run", side_effect=silent_run),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md"])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        report = self.merged()
        self.assertEqual(report["unavailable"], ["claims"])
        self.assertIn("claims", buffer.getvalue())

    def test_the_real_gates_json_is_what_the_merge_reads(self):
        """The seam is the gates' own output, so run them instead of restating their shapes."""
        gates = ("claims", "content_depth")
        for gate in gates:
            try:
                _fixture.resolve_script(f"{gate}.py")
            except FileNotFoundError:
                self.skipTest(f"{gate}.py is not installed")
        self.write_review([IN_LEAD])
        code, out = _fixture.run_inproc(
            self.root, "core/review_merge.py", "--chapter", "ch1-test.md"
        )
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report["unavailable"], [])
        rows = [row for section in report["sections"] for row in section["script"]]
        self.assertTrue(rows, "the fixture trips neither gate, so the seam is untested")
        self.assertTrue(
            all(section["section"] for section in report["sections"]), report["sections"]
        )
        self.assertEqual(len(rows), sum(self.printed_findings(gate) for gate in gates))

    def printed_findings(self, gate: str) -> int:
        """How many findings `gate --json` really prints for the fixture chapter."""
        payload = json.loads(_fixture.run(self.root, f"{gate}.py", "--json").stdout)
        found = payload["findings"]
        if isinstance(found, dict):
            return len(found.get("ch1-test.md") or [])
        return len([row for row in found if row["file"] == "ch1-test.md"])

    # -- files and safety ------------------------------------------------
    def test_the_manuscript_is_byte_identical_afterwards(self):
        before = _fixture.digest(self.manuscript)
        self.write_review([IN_LEAD])
        code, out = self.merge("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        self.assertEqual(_fixture.digest(self.manuscript), before)

    def test_only_the_merge_report_is_written(self):
        self.write_review([IN_LEAD])
        folder = os.path.join(self.root, "data", "tmp", "llm", "review")
        before = sorted(os.listdir(folder))
        code, out = self.merge("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        self.assertEqual(
            sorted(os.listdir(folder)), sorted([*before, "ch1-test.第1章-测试章节.merged.json"])
        )

    def test_the_newest_review_is_used_and_a_report_is_never_one(self):
        older = self.write_review([STALE], name="ch1-test-old.json")
        newer = self.write_review([IN_LEAD], name="ch1-test-new.json")
        self.write_review([SYNTHETIC], name="ch1-test-z.merged.json")
        os.utime(older, (1_000_000, 1_000_000))
        os.utime(newer, (2_000_000, 2_000_000))
        code, out = self.merge("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        report = self.report_at("ch1-test.第1章-测试章节.merged.json")
        self.assertEqual(report["review"], os.path.relpath(newer, self.root))
        self.assertEqual(report["dropped"], 0)

    def test_json_output_carries_the_counts_and_the_written_path(self):
        self.write_review([IN_LEAD])
        code, out = self.merge(
            "--chapter", "ch1-test.md", "--json", claims=claims_json(self.line_of("正文引用"))
        )
        self.assertEqual(code, 0, out[-300:])
        payload = json.loads(out)
        self.assertEqual(payload["counts"]["intersection"], 1)
        self.assertTrue(os.path.isfile(os.path.join(self.root, payload["output"])))

    # -- usage and unreadable input --------------------------------------
    def test_a_missing_chapter_is_a_usage_error(self):
        code, out = _fixture.run_inproc(
            self.root, "core/review_merge.py", "--chapter", "ch9-missing.md"
        )
        self.assertEqual(code, 2)
        self.assertIn("no manuscript file", out)

    def test_no_target_is_a_usage_error(self):
        code, out = _fixture.run_inproc(self.root, "core/review_merge.py")
        self.assertEqual(code, 2)
        self.assertIn("--chapter", out)

    def test_no_review_file_is_a_usage_error(self):
        code, out = _fixture.run_inproc(
            self.root, "core/review_merge.py", "--chapter", "ch1-test.md"
        )
        self.assertEqual(code, 2)
        self.assertIn("no review of ch1-test", out)

    def test_a_named_review_that_is_missing_is_a_usage_error(self):
        code, out = _fixture.run_inproc(
            self.root,
            "core/review_merge.py",
            "--chapter",
            "ch1-test.md",
            "--review",
            os.path.join(self.root, "nope.json"),
        )
        self.assertEqual(code, 2)
        self.assertIn("no review file", out)

    def test_a_review_of_another_chapter_is_refused(self):
        self.write_review([IN_LEAD], name="ch1-test.json", file="ch2-test.md")
        code, out = _fixture.run_inproc(
            self.root, "core/review_merge.py", "--chapter", "ch1-test.md"
        )
        self.assertEqual(code, 2)
        self.assertIn("reviews ch2-test.md", out)

    def test_a_review_without_findings_is_unreadable(self):
        path = os.path.join(self.root, "data", "tmp", "llm", "review", "ch1-test.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('{"file": "ch1-test.md"}')
        code, out = _fixture.run_inproc(
            self.root, "core/review_merge.py", "--chapter", "ch1-test.md"
        )
        self.assertEqual(code, 1)
        self.assertIn("not a review file", out)

    def test_nothing_readable_exits_one_without_writing(self):
        self.write_review([])

        buffer = io.StringIO()
        with (
            mock.patch.object(
                self.mod.subprocess, "run", return_value=mock.Mock(stdout="not json")
            ),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md", "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(buffer.getvalue())
        self.assertIsNone(payload["sections"])
        self.assertIn("没有可读的输入", payload["reason"])
        self.assertEqual(self.reports(), [])


class SiblingChapterMergeTest(MergeCase):
    """Two H1 chapters in one file: the review says which one was read."""

    TEXT = TWO_CHAPTERS
    FIRST = "第1章 测试章节"
    SECOND = "第2章 测试章节"

    def first_finding(self) -> dict:
        return {
            "section": "1.1 小节",
            "quote": "第一节的正文",
            "reason": "只说第一个 H1 里的事",
            "evidence": "",
        }

    def second_finding(self) -> dict:
        return {
            "section": "2.1 小节",
            "quote": "第二节的正文",
            "reason": "只说第二个 H1 里的事",
            "evidence": "",
        }

    def test_the_merge_measures_the_chapter_the_review_names(self):
        self.write_review([self.first_finding(), self.second_finding()], chapter=self.SECOND)
        code, out = self.merge("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report["chapter"], self.SECOND)
        self.assertEqual([row["section"] for row in report["sections"]], ["2.1 小节"])
        self.assertEqual(report["dropped"], 1)
        self.assertIn(self.SECOND, out)

    def test_each_chapter_of_one_file_gets_its_own_report(self):
        """One report per chapter: keyed on the file alone, the second overwrote the first."""
        first = self.write_review(
            [self.first_finding()], name="ch1-test-first.json", chapter=self.FIRST
        )
        second = self.write_review(
            [self.second_finding()], name="ch1-test-second.json", chapter=self.SECOND
        )
        for review in (first, second):
            code, out = self.merge("--chapter", "ch1-test.md", "--review", review)
            self.assertEqual(code, 0, out[-300:])
        names = [os.path.basename(path) for path in self.reports()]
        self.assertEqual(
            names, ["ch1-test.第1章-测试章节.merged.json", "ch1-test.第2章-测试章节.merged.json"]
        )
        chapters = []
        for path in self.reports():
            with open(path, encoding="utf-8") as fh:
                chapters.append(json.load(fh)["chapter"])
        self.assertEqual(chapters, [self.FIRST, self.SECOND])

    def test_adopting_the_reviewed_chapter_says_so(self):
        """`--chapter` and the review may disagree; the summary names both and who won."""
        self.write_review([self.second_finding()], chapter=self.SECOND)
        code, out = self.merge("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report["chapter"], self.SECOND)
        self.assertEqual(report["requested"], self.FIRST)
        self.assertEqual(report["chapter_source"], "review")
        self.assertIn(f"选章时给出的是《{self.FIRST}》", out)
        self.assertIn(f"评审读的是《{self.SECOND}》", out)

    def test_the_field_reaches_the_json_report_and_the_summary_stays_short(self):
        self.write_review([self.second_finding()], chapter=self.SECOND)
        code, out = self.merge("--chapter", "ch1-test.md", "--json")
        self.assertEqual(code, 0, out[-300:])
        payload = json.loads(out)
        self.assertEqual(payload["chapter_source"], "review")
        self.assertEqual(payload["requested"], self.FIRST)
        self.assertNotIn("选章时给出的是", out)

    def test_a_review_naming_the_picked_chapter_is_not_a_mismatch(self):
        self.write_review([self.first_finding()], chapter=self.FIRST)
        code, out = self.merge("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual((report["chapter"], report["chapter_source"]), (self.FIRST, "requested"))
        self.assertNotIn("按评审声明的章合并", out)

    def test_a_review_naming_a_chapter_this_file_lacks_is_refused(self):
        self.write_review(
            [{"section": "2.1 小节", "quote": "第二节的正文", "reason": "x", "evidence": ""}],
            chapter="第9章 不存在",
        )
        # the refusal is a usage error: the entry point turns ToolError into exit 2
        with self.assertRaises(self.mod._errors.ToolError) as caught:
            self.merge("--chapter", "ch1-test.md")
        self.assertEqual(caught.exception.exit_code, 2)
        self.assertIn("not a chapter of this file", str(caught.exception))

    def test_a_gate_finding_in_the_sibling_chapter_is_elsewhere(self):
        self.write_review([], chapter=self.SECOND)
        code, out = self.merge(
            "--chapter",
            "ch1-test.md",
            claims=claims_json(self.line_of("第一节的正文"), self.line_of("第二节的正文")),
        )
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report["elsewhere"], 1)
        self.assertEqual([row["section"] for row in report["sections"]], ["2.1 小节"])
        self.assertIn("别章", out)


class SemanticReviewAdvisoryTest(unittest.TestCase):
    """The scorecard reads the merge reports, prints them, and is not moved by them."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name, extra={"README.md": "# 测试之书\n"})
        self.card = _fixture.load_module(self.root, "scorecard")
        self.folder = os.path.join(self.root, "data", "tmp", "llm", "review")
        self.path = os.path.join(self.folder, "ch1-test.merged.json")
        os.makedirs(self.folder, exist_ok=True)

    def write_merge(
        self,
        intersection: int,
        model_only: int,
        script_only: int,
        *,
        name: str = "ch1-test.merged.json",
        file: str = "ch1-test.md",
        chapter: str = "第1章 测试章节",
        stamp: float | None = None,
    ) -> str:
        """One merge report under `name`; `stamp` orders reports of one chapter."""
        path = os.path.join(self.folder, name)
        payload = {
            "file": file,
            "chapter": chapter,
            "counts": {
                "intersection": intersection,
                "model_only": model_only,
                "script_only": script_only,
            },
            "sections": [],
            "dropped": 0,
            "elsewhere": 0,
            "unavailable": [],
        }
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        if stamp is not None:
            os.utime(path, (stamp, stamp))
        return path

    def run_card(self) -> tuple[int, dict]:
        buffer = io.StringIO()
        with (
            mock.patch.object(self.card, "_run", return_value=(0, "Ran 250 tests")),
            redirect_stdout(buffer),
        ):
            code = self.card.main(["--json"])
        return code, json.loads(buffer.getvalue())

    def test_the_advisory_counts_appear_and_leave_the_total_alone(self):
        before_code, before = self.run_card()
        self.write_merge(2, 1, 3)
        after_code, after = self.run_card()
        self.assertEqual((before_code, after_code), (0, 0))
        self.assertEqual(before["total"], after["total"])
        self.assertEqual(len(after["dimensions"]), len(self.card.DIMENSIONS))
        advisory = after["advisory"]["semantic_review"]
        self.assertEqual(advisory["counts"], {"intersection": 2, "model_only": 1, "script_only": 3})
        self.assertEqual([row["file"] for row in advisory["chapters"]], ["ch1-test.md"])
        self.assertEqual([row["chapter"] for row in advisory["chapters"]], ["第1章 测试章节"])
        self.assertEqual(
            before["advisory"]["semantic_review"]["counts"],
            {"intersection": 0, "model_only": 0, "script_only": 0},
        )

    def test_two_chapters_of_one_file_are_counted_separately(self):
        self.write_merge(
            1, 0, 0, name="ch1-2.第1章-甲.merged.json", file="ch1-2.md", chapter="第1章 甲"
        )
        self.write_merge(
            0, 2, 3, name="ch1-2.第2章-乙.merged.json", file="ch1-2.md", chapter="第2章 乙"
        )
        advisory = self.card.semantic_review()
        self.assertEqual(len(advisory["chapters"]), 2)
        self.assertEqual(advisory["counts"], {"intersection": 1, "model_only": 2, "script_only": 3})
        self.assertEqual([row["chapter"] for row in advisory["chapters"]], ["第1章 甲", "第2章 乙"])

    def test_a_legacy_report_and_its_replacement_count_once(self):
        """A report keyed on the file name alone sits beside its replacement."""
        legacy = self.write_merge(5, 5, 5, stamp=1_000_000)
        self.write_merge(1, 0, 0, name="ch1-test.第1章-测试章节.merged.json", stamp=2_000_000)
        advisory = self.card.semantic_review()
        self.assertEqual(len(advisory["chapters"]), 1)
        self.assertEqual(advisory["counts"], {"intersection": 1, "model_only": 0, "script_only": 0})
        os.utime(legacy, (3_000_000, 3_000_000))
        advisory = self.card.semantic_review()
        self.assertEqual(len(advisory["chapters"]), 1)
        self.assertEqual(advisory["counts"], {"intersection": 5, "model_only": 5, "script_only": 5})

    def test_the_human_scorecard_prints_the_advisory_line(self):
        self.write_merge(1, 0, 0)
        buffer = io.StringIO()
        with (
            mock.patch.object(self.card, "_run", return_value=(0, "Ran 250 tests")),
            redirect_stdout(buffer),
        ):
            code = self.card.main([])
        self.assertEqual(code, 0)
        self.assertIn("语义评审（非门禁）", buffer.getvalue())
        self.assertIn("交集 1", buffer.getvalue())

    def test_an_unreadable_merge_report_is_ignored(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("not json")
        self.assertEqual(self.card.semantic_review()["chapters"], [])


class MergeHelperEdgesTest(unittest.TestCase):
    """The merge's own helpers: an unnamed chapter, a fallback bound, an unanswered section."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "review_merge")

    def test_a_review_that_names_no_chapter_keeps_the_requested_one(self):
        self.assertEqual(
            self.mod.reviewed_chapter(["# 第1章 测试"], "第1章 测试", {}),
            ("第1章 测试", "requested"),
        )

    def test_an_unknown_chapter_reads_the_whole_file(self):
        lines = ["# 第1章 测试", "", "正文。"]
        self.assertEqual(self.mod.chapter_bounds(lines, "第9章 不存在"), (0, len(lines)))

    def test_a_file_with_no_heading_reads_the_whole_file(self):
        lines = ["## 1.1 小节", "", "正文。"]
        self.assertEqual(self.mod.chapter_bounds(lines, "第1章 测试"), (0, len(lines)))

    def test_an_unnamed_chapter_is_the_whole_file(self):
        lines = ["# 第1章 测试", "", "正文。"]
        self.assertEqual(self.mod.chapter_bounds(lines, ""), (0, len(lines)))

    def test_a_section_no_heading_answers_stays_as_written(self):
        self.assertEqual(self.mod.resolve_section("9.9 不存在", ["1.1 甲"]), "9.9 不存在")

    def test_a_review_file_that_is_not_json_is_refused(self):
        path = os.path.join(self.root, "data", "tmp", "review.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        with self.assertRaises(self.mod._errors.ToolError):
            self.mod.load_review(path, "ch1-test.md")

    def test_a_merge_with_nothing_to_read_is_reported_on_stderr(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = self.mod._unusable(False, "no sections to merge")
        self.assertEqual(code, 1)
        self.assertIn("no sections to merge", err.getvalue())


if __name__ == "__main__":
    unittest.main()
