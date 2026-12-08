#!/usr/bin/env python3
"""Version consistency: doc headers, the merged manifest and unset versions."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


class VersionConsistencyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "version_consistency")

    def doc(self, text: str) -> None:
        # every management document names the software; that is part of what the
        # gate checks, so the fixture carries the line too (names read through the
        # loaded module, which already points at the fixture root)
        names = f"> 软件：{self.mod._config.app_name()} — {self.mod._config.app_name_zh()}\n"
        path = os.path.join(self.root, "docs", "managements", "sample.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(names + text)

    def merged(self, manifest: str) -> None:
        path = os.path.join(self.root, "dist", "test-book.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(manifest + "\n\n# 第1章 测试\n")

    def run_main(self, *args: str):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def test_a_software_version_header_passes(self):
        self.doc(f"> 版本：v{self.mod._config.versions()['tool']}\n")
        code, out = self.run_main()
        self.assertEqual(code, 0, out)

    def test_a_version_other_than_the_software_one_fails(self):
        # the book version (book.toml) also fails here: only the software version
        # from lib/_version.py is allowed in a tool document
        self.doc("> 版本：v9.9\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("software version", out)

    def test_a_missing_header_fails(self):
        self.doc("正文。\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("版本", out)

    def test_a_version_in_a_heading_is_a_second_declaration(self):
        # README's title sat at v0.5 while its header said v0.8-dev: the header is read
        # and compared, a heading is not, so the heading is where the drift hides
        self.doc(f"> 版本：v{self.mod._config.versions()['tool']}\n\n# bookwright v0.5 — 工具\n")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("heading", out)

    def test_a_heading_that_names_no_version_passes(self):
        self.doc(f"> 版本：v{self.mod._config.versions()['tool']}\n\n# bookwright — 工具\n")
        code, out = self.run_main()
        self.assertEqual(code, 0, out)

    def test_the_version_history_may_name_versions_in_its_headings(self):
        # past versions are what a changelog is made of; the rule is about the documents
        # that declare the *current* one
        self.doc(f"> 版本：v{self.mod._config.versions()['tool']}\n")
        names = (
            f"> 软件：{self.mod._config.app_name()} — {self.mod._config.app_name_zh()}\n"
            f"> 版本：v{self.mod._config.versions()['tool']}\n"
        )
        path = os.path.join(self.root, "docs", "managements", "changelog.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(names + "\n## [0.7] — 上一版\n")
        code, out = self.run_main()
        self.assertEqual(code, 0, out)

    def test_a_stale_merged_manifest_fails(self):
        versions = self.mod._config.versions()
        self.merged(
            f"<!-- versions: tool=0.0 source={versions['source']} doc={versions['doc']} -->"
        )
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("manifest", out)

    def test_a_current_merged_manifest_passes(self):
        v = self.mod._config.versions()
        self.merged(f"<!-- versions: tool={v['tool']} source={v['source']} doc={v['doc']} -->")
        code, out = self.run_main()
        self.assertEqual(code, 0, out)

    def test_unset_tool_version_is_a_problem(self):
        with mock.patch.object(
            self.mod._config,
            "versions",
            return_value={"tool": "unknown", "source": "1", "doc": "1"},
        ):
            code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("tool version is not set", out)

    def test_unknown_source_version_is_a_warning(self):
        with mock.patch.object(
            self.mod._config,
            "versions",
            return_value={"tool": "1", "source": "unknown", "doc": "1"},
        ):
            code, out = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("warn", out)

    def test_an_external_source_version_is_only_a_warning(self):
        # the analysed source is an input, not part of this repository
        with mock.patch.object(
            self.mod._config,
            "versions",
            return_value={"tool": "1", "source": "unknown", "doc": "1"},
        ):
            self.merged("<!-- versions: tool=1 source=unknown doc=1 -->")
            code, out = self.run_main()
        self.assertEqual(code, 0, out)
        self.assertIn("source version", out)

    def test_json_output_reports_every_section(self):
        code, out = self.run_main("--json")
        payload = json.loads(out)
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("versions", out)
        for key in ("versions", "problems", "warnings"):
            self.assertIn(key, payload)


class SourceStampTest(unittest.TestCase):
    """The readings say which bytes they were taken against; a miss is reported, not red."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        # a declared version is the item's premise: it stays put while the tree moves
        self.declare("2.5.259-SNAPSHOT")
        self.mod = _fixture.load_module(self.root, "version_consistency")

    def declare(self, version: str) -> None:
        path = os.path.join(self.root, "data", "config", "base.json")
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        payload["sources"]["version"] = version
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

    def inventory(self, payload: dict) -> None:
        path = os.path.join(self.root, "data", "state", "source-inventory.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)

    def merged(self, manifest: str) -> None:
        path = os.path.join(self.root, "dist", "test-book.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(manifest + "\n\n# 第1章 测试\n")

    def run_main(self, *args: str):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def test_an_inventory_without_the_stamp_is_reported_and_does_not_fail(self):
        self.inventory({"source_version": "2.5.259-SNAPSHOT"})
        code, out = self.run_main()
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("缺戳", out)
        self.assertIn("warn", out)
        self.assertIn("三个版本一致", out)

    def test_an_inventory_with_the_stamp_is_not_reported(self):
        self.inventory({"source_version": "2.5.259-SNAPSHOT", "source_digest": "3f9a1c2e"})
        code, out = self.run_main()
        self.assertEqual(code, 0, out[-400:])
        self.assertNotIn("缺戳", out)
        self.assertNotIn("戳不一致", out)

    def test_a_book_with_no_inventory_is_not_missing_a_stamp(self):
        code, out = self.run_main()
        self.assertEqual(code, 0, out[-400:])
        self.assertNotIn("缺戳", out)

    def test_a_reading_taken_from_another_tree_is_reported_not_failed(self):
        self.inventory({"source_version": "2.5.259-SNAPSHOT", "source_digest": "3f9a1c2e"})
        self.merged(
            f"<!-- versions: tool={self.mod._config.versions()['tool']} "
            f"source=2.5.259-SNAPSHOT@8a1b2c3d doc={self.mod._config.versions()['doc']} -->"
        )
        code, out = self.run_main()
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("戳不一致", out)

    def test_a_stamped_reading_of_the_same_tree_passes_silently(self):
        self.inventory({"source_version": "2.5.259-SNAPSHOT", "source_digest": "3f9a1c2e"})
        self.merged(
            f"<!-- versions: tool={self.mod._config.versions()['tool']} "
            f"source=2.5.259-SNAPSHOT@3f9a1c2e doc={self.mod._config.versions()['doc']} -->"
        )
        code, out = self.run_main()
        self.assertEqual(code, 0, out[-400:])
        self.assertNotIn("戳不一致", out)
        self.assertNotIn("manifest", out)


class RenderedCoverTest(unittest.TestCase):
    """The cover names the version by token; the number judged is the rendered one."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "version_consistency")
        self.version = self.mod._config.versions()["doc"]

    def write(self, rel: str, text: str) -> None:
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def test_the_token_is_judged_on_the_rendered_cover_line(self):
        self.write("data/manuscript/cover.md", "# 测试之书\n\n版本 v{{book_version}}\n")
        self.write("dist/test-book.md", f"# 测试之书\n\n版本 v{self.version}\n")
        self.assertEqual(self.mod.cover_problems(), [])

    def test_a_rendered_version_that_disagrees_with_the_config_is_reported(self):
        self.write("data/manuscript/cover.md", "# 测试之书\n\n版本 v{{book_version}}\n")
        self.write("dist/test-book.md", "# 测试之书\n\n版本 v0.0-old\n")
        problems = self.mod.cover_problems()
        self.assertTrue(any("renders" in problem for problem in problems), problems)

    def test_a_rendered_line_that_still_carries_the_token_is_reported(self):
        self.write("data/manuscript/cover.md", "# 测试之书\n\n版本 v{{book_version}}\n")
        self.write("dist/test-book.md", "# 测试之书\n\n版本 v{{book_version}}\n")
        problems = self.mod.cover_problems()
        self.assertTrue(any('no "版本 vX" line' in problem for problem in problems), problems)

    def test_an_unrendered_cover_is_left_to_the_token_gate(self):
        self.write("data/manuscript/cover.md", "# 测试之书\n\n版本 v{{book_version}}\n")
        self.assertEqual(self.mod.cover_problems(), [])


class CoverSourceInfoTest(unittest.TestCase):
    """The cover's source-info table repeats what the digest measured."""

    ROWS = {
        "version_row": "H2 版本",
        "files_row": "源文件数",
        "lines_row": "源码行数",
    }

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "version_consistency")
        # `[cover]` declares the row labels; `[sources]` already exists in the
        # fixture book, so nothing else is appended.
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(
                "\n[cover]\n" + "".join(f'{key} = "{value}"\n' for key, value in self.ROWS.items())
            )
        self.version = self.mod._config.versions()["doc"]
        self.inventory = os.path.join(self.root, "data", "state", "source-inventory.json")
        os.makedirs(os.path.dirname(self.inventory), exist_ok=True)
        with open(self.inventory, "w", encoding="utf-8") as fh:
            json.dump(
                {"source_version": "2.5.259-SNAPSHOT", "totals": {"files": 843, "lines": 232284}},
                fh,
            )

    def cover(self, version="2.5.259-SNAPSHOT", files="843 个 Java 文件", lines="232,284 行"):
        text = (
            f"# 测试之书\n\n> 版本 v{self.version} · 2026-01-01 · 1,000 行\n\n"
            "| 项目 | 数据 |\n|------|------|\n"
            f"| H2 版本 | {version} |\n| 源文件数 | {files} |\n| 源码行数 | {lines} |\n"
        )
        path = os.path.join(self.root, "data", "manuscript", "cover.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def run_main(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main([])
        return code, buffer.getvalue()

    def test_a_cover_that_agrees_with_the_inventory_passes(self):
        self.cover()
        code, out = self.run_main()
        self.assertEqual(code, 0, out)

    def test_a_stale_source_version_fails(self):
        self.cover(version="2.4.249-SNAPSHOT")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("源代码信息", out)

    def test_a_stale_line_count_fails(self):
        self.cover(lines="229,575 行")
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("232,284", out)

    def test_a_cover_without_the_table_is_not_judged(self):
        path = os.path.join(self.root, "data", "manuscript", "cover.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"# 测试之书\n\n> 版本 v{self.version} · 2026-01-01 · 1,000 行\n")
        code, out = self.run_main()
        self.assertEqual(code, 0, out)


class IdentityPageTokensTest(unittest.TestCase):
    """Front matter names no version by hand: the merge fills the tokens."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "version_consistency")
        self.front = os.path.join(self.root, "data", "manuscript", "front", "copyright.md")

    def write(self, text: str) -> None:
        os.makedirs(os.path.dirname(self.front), exist_ok=True)
        with open(self.front, "w", encoding="utf-8") as fh:
            fh.write(text)

    def merged(self, text: str) -> None:
        path = os.path.join(self.root, "dist", "test-book.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def test_tokens_pass(self):
        self.write("本书基于 H2 {{source_version}}，本书版本 v{{book_version}}。\n")
        self.assertEqual(self.mod.identity_page_problems(), [])

    def test_a_hand_written_source_version_fails(self):
        self.write("本书基于 H2 2.4.249-SNAPSHOT。\n")
        problems = self.mod.identity_page_problems()
        self.assertEqual(len(problems), 1)
        self.assertIn("source_version", problems[0])

    def test_a_hand_written_book_version_fails(self):
        self.write("**本书版本**: v5.6 · 2026-06-15\n")
        problems = self.mod.identity_page_problems()
        self.assertTrue(any("book_version" in problem for problem in problems), problems)

    def test_an_unfilled_token_in_the_merged_document_fails(self):
        self.merged("# 第1章\n\n基于 {{source_version}}。\n")
        problems = self.mod.token_problems()
        self.assertEqual(len(problems), 1)
        self.assertIn("source_version", problems[0])

    def test_a_filled_merged_document_passes(self):
        self.merged("# 第1章\n\n基于 2.5.259-SNAPSHOT。\n")
        self.assertEqual(self.mod.token_problems(), [])


class ContentsBlockGateTest(unittest.TestCase):
    """The generated contents block stays in step with the manuscript."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "version_consistency")
        self.preface = os.path.join(self.root, "data", "manuscript", "front", "preface.md")

    def write(self, text: str) -> None:
        os.makedirs(os.path.dirname(self.preface), exist_ok=True)
        with open(self.preface, "w", encoding="utf-8") as fh:
            fh.write(text)

    def test_a_fresh_block_passes(self):
        self.write("# 前言\n\n" + self.mod._facts.contents_block() + "\n")
        self.assertEqual(self.mod.contents_problems(), [])

    def test_a_missing_block_fails(self):
        self.write("# 前言\n\n本书共 2 章。\n")
        problems = self.mod.contents_problems()
        self.assertTrue(any("generated:contents" in problem for problem in problems), problems)

    def test_a_stale_block_fails(self):
        block = self.mod._facts.contents_block().replace("第1章", "第9章")
        self.write("# 前言\n\n" + block + "\n")
        problems = self.mod.contents_problems()
        self.assertTrue(any("重生成" in problem for problem in problems), problems)

    def test_a_numbering_table_that_disagrees_with_the_h1s_fails(self):
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.replace('"ch2-test.md" = [2]', '"ch2-test.md" = [3]'))
        problems = self.mod.contents_problems()
        self.assertTrue(any("numbering" in problem for problem in problems), problems)


class NewBookWithoutSourcesTest(unittest.TestCase):
    """A scaffolded book has no [sources] yet: one finding, not a traceback."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        path = os.path.join(self.root, "data", "config", "base.json")
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        payload.get("sources", {}).pop("src_main", None)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        self.mod = _fixture.load_module(self.root, "version_consistency")

    def test_the_gate_reports_the_missing_source_tree(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main([])
        self.assertEqual(code, 1)
        self.assertIn("[sources] is not configured", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
