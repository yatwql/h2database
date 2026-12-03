#!/usr/bin/env python3
"""version_consistency: the name and version rules that only fire on drift."""

from __future__ import annotations

import importlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


class VersionConsistencyRulesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "version_consistency")

    def write(self, rel: str, text: str) -> str:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def title(self) -> str:
        return self.mod._config.current().title or "测试之书"

    def test_a_document_without_the_software_name_is_reported(self):
        self.write("docs/managements/plan.md", "# 计划\n\n> 版本：v0.1\n\n没有称号。\n")
        problems = self.mod.software_problems()
        self.assertTrue(any("plan.md" in problem for problem in problems), problems)

    def test_a_document_that_names_one_book_is_reported(self):
        title = self.title()
        self.write("docs/managements/plan.md", f"# 计划\n\n> 版本：v0.1\n\n这本书叫《{title}》。\n")
        problems = self.mod.title_problems()
        self.assertTrue(any("plan.md" in problem for problem in problems), problems)

    def test_a_readme_that_names_one_book_is_reported(self):
        title = self.title()
        self.write("README.md", f"# README\n\n本仓构建《{title}》。\n")
        problems = self.mod.title_problems()
        self.assertTrue(any("README.md" in problem for problem in problems), problems)

    def test_a_cover_whose_version_disagrees_is_reported(self):
        self.write("data/manuscript/cover.md", f"# {self.title()}\n\n版本 v9.9 · 2026-01-01\n")
        problems = self.mod.cover_problems()
        self.assertTrue(any("v9.9" in problem for problem in problems), problems)

    def test_an_artifact_text_is_none_when_it_cannot_be_read(self):
        broken = os.path.join(self.root, "dist", "broken.pdf")
        os.makedirs(os.path.dirname(broken), exist_ok=True)
        with open(broken, "wb") as fh:
            fh.write(b"not a pdf")
        self.assertIsNone(self.mod.artifact_text(broken))

    def test_html_text_is_read_directly(self):
        path = self.write("dist/test-book.html", "<p>正文</p>")
        self.assertIn("正文", self.mod.artifact_text(path) or "")

    def test_json_mode_reports_every_section(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(["--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 0 if not payload["problems"] else 1)
        for key in ("versions", "problems", "warnings"):
            self.assertIn(key, payload)


class VersionConsistencyExtraBranchesTest(unittest.TestCase):
    """The name rules that fire on source files, display fields and artifacts."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "version_consistency")

    def write(self, rel: str, text: str) -> str:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def app_names(self) -> tuple[str, str]:
        version = importlib.import_module("lib._version")
        return version.APP_NAME, version.APP_NAME_ZH

    def test_a_source_file_that_spells_the_software_name_is_reported(self):
        name, chinese = self.app_names()
        self.write("docs/managements/plan.md", f"# 计划\n\n{name} 与 {chinese}\n")
        self.write("src/python/bad.py", f"LABEL = {name!r}\n")
        problems = self.mod.software_problems()
        self.assertTrue(any("bad.py" in problem for problem in problems), problems)

    def test_a_path_prefix_is_a_location_not_the_software_name(self):
        name, chinese = self.app_names()
        self.write("docs/managements/plan.md", f"# 计划\n\n{name} 与 {chinese}\n")
        self.write("src/python/paths.py", f'"""Reads ``{name}/data/book/book.toml``."""\n')
        problems = self.mod.software_problems()
        self.assertEqual([p for p in problems if p.startswith("src/python")], [])

    def test_the_version_module_may_spell_the_name_and_a_clean_file_stays_quiet(self):
        name, chinese = self.app_names()
        self.write("docs/managements/plan.md", f"# 计划\n\n{name} 与 {chinese}\n")
        self.write("src/python/lib/_version.py", f"APP_NAME = {name!r}\n")
        self.write("src/python/clean.py", "VALUE = 1\n")
        self.write("src/python/bad.py", f"LABEL = {name!r}\n")
        problems = self.mod.software_problems()
        self.assertEqual(
            [problem for problem in problems if problem.startswith("src/python")],
            ["src/python/bad.py: spells the software name; read it from lib._version instead"],
        )

    def test_book_name_problems_without_a_cover_or_an_artifact_has_nothing_to_read(self):
        absent = os.path.join(self.tmp.name, "absent")
        with (
            mock.patch.object(
                self.mod._config, "manuscript", lambda name: os.path.join(absent, name)
            ),
            mock.patch.object(
                self.mod._config, "merged_html", lambda: os.path.join(absent, "b.html")
            ),
            mock.patch.object(
                self.mod._config, "merged_epub", lambda: os.path.join(absent, "b.epub")
            ),
            mock.patch.object(
                self.mod._config, "merged_pdf", lambda: os.path.join(absent, "b.pdf")
            ),
        ):
            self.assertEqual(self.mod.book_name_problems(), [])

    def test_a_display_field_that_drops_the_title_is_reported(self):
        with mock.patch.object(self.mod._config, "project", return_value="另一个书名"):
            problems = self.mod.title_problems()
        self.assertTrue(any("another" in p or "另一个书名" in p for p in problems), problems)

    def test_a_book_without_a_cover_has_nothing_to_check(self):
        with mock.patch.object(
            self.mod._config,
            "manuscript",
            lambda name: os.path.join(self.tmp.name, "missing", name),
        ):
            self.assertEqual(self.mod.cover_problems(), [])

    def test_a_cover_without_a_version_line_is_skipped(self):
        self.write("data/manuscript/cover.md", "# 测试之书\n\n正文\n")
        self.assertEqual(self.mod.cover_problems(), [])

    def test_a_pdf_artifact_is_read_through_the_pdf_reader(self):
        page = mock.Mock()
        page.extract_text.return_value = "封面"
        reader = mock.Mock()
        reader.pages = [page]
        fake = mock.Mock()
        fake.PdfReader.return_value = reader
        path = os.path.join(self.root, "dist", "test-book.pdf")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "wb").close()
        with mock.patch.dict(sys.modules, {"pypdf": fake}):
            self.assertEqual(self.mod.artifact_text(path), "封面")

    def test_a_cover_that_spells_the_software_name_is_reported(self):
        name, _chinese = self.app_names()
        self.write("data/manuscript/cover.md", f"# 测试之书\n\n{name}\n")
        problems = self.mod.book_name_problems()
        self.assertTrue(any("cover.md" in problem for problem in problems), problems)

    def test_an_unreadable_artifact_is_skipped(self):
        path = self.write("dist/test-book.html", "<p>正文</p>")
        with mock.patch.object(self.mod, "artifact_text", return_value=None):
            with mock.patch.object(self.mod._config, "merged_html", lambda: path):
                self.assertEqual(self.mod.book_name_problems(), [])

    def test_an_artifact_is_not_scanned_a_second_time(self):
        # the manuscript is the source of that sentence; scanning rendered text again
        # only re-reported the same credit
        name, _chinese = self.app_names()
        path = self.write("dist/test-book.html", f"<p>{name}</p>")
        with mock.patch.object(self.mod._config, "merged_html", lambda: path):
            self.assertEqual(self.mod.book_name_problems(), [])

    def test_a_credit_in_the_acknowledgements_is_allowed(self):
        name, _chinese = self.app_names()
        chapter = self.write(
            "data/manuscript/ch1-test.md",
            f"# 第1章 测试\n\n正文。\n\n## 致谢\n\n本书由 {name} 产出。\n",
        )
        with mock.patch.object(
            self.mod._config, "MANUSCRIPT_DIR", os.path.dirname(chapter)
        ):
            self.assertEqual(self.mod.book_name_problems(), [])

    def test_the_same_name_outside_the_acknowledgements_is_reported(self):
        name, _chinese = self.app_names()
        chapter = self.write(
            "data/manuscript/ch1-test.md",
            f"# 第1章 测试\n\n本书由 {name} 产出。\n",
        )
        with mock.patch.object(
            self.mod._config, "MANUSCRIPT_DIR", os.path.dirname(chapter)
        ):
            problems = self.mod.book_name_problems()
        self.assertTrue(any("outside 致谢" in problem for problem in problems), problems)


class AcknowledgementScopeTest(unittest.TestCase):
    """The credit is allowed inside 致谢 and only there, including a section after it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "version_consistency")

    def chapter(self, body: str) -> str:
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_a_section_after_the_credit_returns_to_scope(self):
        from lib._version import APP_NAME as name
        path = self.chapter(
            f"# 第1章\n\n## 致谢\n\n本书由 {name} 产出。\n\n## 延伸阅读\n\n再看 {name}。\n"
        )
        with mock.patch.object(self.mod._config, "MANUSCRIPT_DIR", os.path.dirname(path)):
            problems = self.mod.book_name_problems()
        self.assertTrue(any("outside 致谢" in p for p in problems), problems)

    def test_a_credit_at_the_end_of_the_file_is_allowed(self):
        from lib._version import APP_NAME as name
        path = self.chapter(f"# 第1章\n\n## 致谢\n\n本书由 {name} 产出。\n")
        with mock.patch.object(self.mod._config, "MANUSCRIPT_DIR", os.path.dirname(path)):
            self.assertEqual(self.mod.book_name_problems(), [])


class SourceTableAndFrontMatterTest(unittest.TestCase):
    """The cover table's inputs, and the front matter that has no pages."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "version_consistency")

    def test_a_row_without_a_label_is_absent(self):
        self.assertEqual(self.mod._table_row("| 源码版本 | 1.0 |", ""), "")

    def test_a_missing_inventory_leaves_the_version_row_alone(self):
        text = "| 源码版本 | 1.0 |\n"
        with (
            mock.patch.object(
                self.mod._config, "book_section", return_value={"version_row": "源码版本"}
            ),
            mock.patch.object(
                self.mod._config, "state_path", return_value=os.path.join(self.root, "absent.json")
            ),
            mock.patch.object(self.mod._source_state, "source_version", return_value=""),
        ):
            self.assertEqual(self.mod.source_info_problems(text, "cover.md"), [])

    def test_an_unreadable_inventory_is_skipped(self):
        path = os.path.join(self.root, "broken.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        with (
            mock.patch.object(
                self.mod._config, "book_section", return_value={"lines_row": "源码行数"}
            ),
            mock.patch.object(self.mod._config, "state_path", return_value=path),
            mock.patch.object(self.mod._source_state, "source_version", return_value=""),
        ):
            self.assertEqual(self.mod.source_info_problems("| 源码行数 | 1 行 |", "cover.md"), [])

    def test_without_a_front_matter_directory_there_is_nothing_to_check(self):
        with mock.patch.object(
            self.mod._config, "MANUSCRIPT_DIR", os.path.join(self.root, "nowhere")
        ):
            self.assertEqual(self.mod.identity_page_problems(), [])

    def test_a_directory_named_like_a_page_is_skipped(self):
        os.makedirs(os.path.join(self.root, "data", "manuscript", "front", "page.md"))
        self.assertEqual(self.mod.identity_page_problems(), [])


if __name__ == "__main__":
    unittest.main()
