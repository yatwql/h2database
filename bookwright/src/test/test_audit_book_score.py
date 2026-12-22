#!/usr/bin/env python3
"""Book quality score: deterministic 0-100 readings from reports and manuscript."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


def _unit(name: str, package_rel: str, api: list[str]) -> dict:
    return {
        "name": name,
        "kind": "type",
        "public": True,
        "lines": 40,
        "file": f"{name}.java",
        "rel": f"{package_rel}/{name}.java",
        "api": api,
        "api_lines": {item: index + 1 for index, item in enumerate(api)},
        "summary": f"{name} summary.",
    }


def _inventory(package_count: int = 2) -> dict:
    packages: dict = {}
    for index in range(package_count):
        if index == 0:
            package, rel, name = "org.example", "org/example", "Widget"
        elif index == 1:
            package, rel, name = "org.example.core", "org/example/core", "Widget1"
        else:
            package, rel, name = f"org.example.p{index}", f"org/example/p{index}", f"Widget{index}"
        api = ["render", "reset"] if index == 0 else ["run"]
        packages[package] = {
            "path": rel,
            "lines": 80 + index * 10,
            "files": 1,
            "summary": f"{package} module.",
            "classes": [_unit(name, rel, api)],
        }
    return {"packages": packages}


def _book_toml(entries: list[tuple[str, str]], *, floor: int = 10) -> str:
    base = _fixture.BOOK_TOML
    head = base[: base.index("[chapters]")]
    tail = base[base.index("[sections]") :]
    lines = ["[chapters]"]
    if not entries:
        lines += ["files = []", ""]
    else:
        lines.append("files = [")
        lines.append('    "cover.md",')
        for chapter, _package in entries:
            lines.append(f'    "{chapter}.md",')
        lines += ["]", 'front_glob = "front/*.md"', 'back_glob = "back/*.md"', ""]
        lines.append("[chapters.titles]")
        for chapter, package in entries:
            lines.append(f'"{chapter}.md" = ["包 {package}"]')
        lines += ["", "[chapters.numbering]"]
        for number, (chapter, _package) in enumerate(entries, start=1):
            lines.append(f'"{chapter}.md" = [{number}]')
        lines += ["", "[chapters.coverage]"]
        for number, (chapter, _package) in enumerate(entries, start=1):
            lines.append(f'"{chapter}.md" = [{number}]')
        lines += ["", "[chapters.packages]"]
        for chapter, package in entries:
            lines.append(f'"{chapter}.md" = ["{package}"]')
        lines.append("")
    blocks = head.rstrip("\n") + "\n" + "\n".join(lines) + "\n" + tail
    return blocks + f"\n[quality]\nchapter_lines = [{floor}, 500]\n"


def _manuscript(
    entries: list[tuple[str, str]],
    inventory: dict,
    *,
    missing_evidence: set[int] | None = None,
    named_title: bool = True,
    crossrefs: bool = True,
    dangling: bool = False,
    placeholder: bool = False,
    contamination: bool = False,
    min_lines: int = 12,
) -> dict[str, str]:
    missing_evidence = missing_evidence or set()
    packages = inventory["packages"]
    titles = {
        index + 1: (f"包 {package}" if named_title else f"测试章节{index + 1}")
        for index, (_chapter, package) in enumerate(entries)
    }
    files = {"data/manuscript/cover.md": _fixture.COVER_MD}
    for index, (chapter, package) in enumerate(entries):
        number = index + 1
        lines = [f"# 第{number}章 {titles[number]}", "", f"## {number}.1 小节", ""]
        info = packages[package]
        unit = info["classes"][0]
        if index not in missing_evidence:
            calls = "、".join(f"`{unit['name']}.{name}()`" for name in unit["api"])
            lines.append(
                f"包 `{package}` 的类型 `{unit['name']}` 提供 {calls}，见 `{unit['rel']}:1`。"
            )
        else:
            lines.append("本章没有给出包名、类型名或 API 名称。")
        if crossrefs and len(entries) > 1:
            target = number % len(entries) + 1
            lines.append(f"详见第{target}章《{titles[target]}》。")
        elif dangling:
            if index == len(entries) - 1:
                lines.append("详见第99章《不存在》。")
        if placeholder and index == 0:
            lines += ["", "```text", "┌────────┐", "│ 关注对象 │", "└────────┘", "```"]
        if contamination and index == 0:
            lines.append("另见 `org/example/Widget_test.java:3`。")
        while len([line for line in lines if line.strip()]) < min_lines:
            lines.append(f"正文补足第{len(lines)}行，继续说明本章内容。")
        files[f"data/manuscript/{chapter}.md"] = "\n".join(lines) + "\n"
    return files


class BookScoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(_fixture.drop_stale_book_env)

    def build(
        self,
        name: str,
        entries: list[tuple[str, str]],
        inventory: dict | None,
        manuscript: dict[str, str],
    ) -> str:
        files = {
            "data/book/book.toml": _book_toml(entries),
            **manuscript,
        }
        if inventory is not None:
            files["data/state/source-inventory.json"] = json.dumps(
                inventory, ensure_ascii=False, indent=2
            )
        root = os.path.join(self.tmp.name, name)
        return _fixture.build_book(root, extra=files)

    def run_json(self, root: str) -> tuple[int, dict]:
        code, out = _fixture.run_inproc(root, "audit/book_score.py", "--json")
        return code, json.loads(out)

    def test_complete_book_scores_high_with_all_components(self):
        entries = [("ch1", "org.example"), ("ch2", "org.example.core")]
        inventory = _inventory(2)
        root = self.build(
            "high",
            entries,
            inventory,
            _manuscript(entries, inventory),
        )
        code, payload = self.run_json(root)
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["status"], "ok")
        self.assertGreaterEqual(payload["score"], 99.0, payload)
        self.assertTrue(payload["components"]["coverage"]["available"])
        self.assertEqual(payload["components"]["coverage"]["missing"], 0)
        self.assertEqual(payload["components"]["placeholders"]["count"], 0)
        self.assertEqual(payload["components"]["contamination"]["count"], 0)
        self.assertEqual(payload["components"]["crossrefs"]["errors"], [])
        self.assertEqual(payload["findings"], [])

    def test_short_book_with_gaps_scores_low(self):
        entries = [("ch1", "org.example"), ("ch2", "org.example.core")]
        inventory = _inventory(2)
        root = self.build(
            "low",
            entries,
            inventory,
            _manuscript(
                entries,
                inventory,
                missing_evidence={0, 1},
                named_title=False,
                crossrefs=False,
                dangling=True,
                placeholder=True,
                contamination=True,
                min_lines=3,
            ),
        )
        code, payload = self.run_json(root)
        self.assertEqual(code, 0, payload)
        self.assertLess(payload["score"], 40.0, payload)
        self.assertGreater(payload["components"]["coverage"]["missing"], 0)
        self.assertGreater(payload["components"]["placeholders"]["count"], 0)
        self.assertGreater(payload["components"]["contamination"]["count"], 0)
        self.assertFalse(payload["components"]["crossrefs"]["errors"] == [])
        self.assertTrue(payload["findings"])

    def test_score_is_deterministic_across_runs_and_text_output(self):
        entries = [("ch1", "org.example"), ("ch2", "org.example.core")]
        inventory = _inventory(2)
        root = self.build(
            "deterministic",
            entries,
            inventory,
            _manuscript(entries, inventory),
        )
        first_code, first = self.run_json(root)
        second_code, second = self.run_json(root)
        self.assertEqual((first_code, second_code), (0, 0))
        self.assertEqual(first, second)
        text_code, text = _fixture.run_inproc(root, "audit/book_score.py")
        self.assertEqual(text_code, 0)
        self.assertIn("书籍质量评分", text)
        self.assertIn(f"{first['score']:.1f}", text)

    def test_contamination_ignores_common_auxiliary_words_but_flags_qualified_packages(self):
        root = self.build("contam", [], None, {})
        module = _fixture.load_module(root, "book_score")
        text = "见 https://docs.python.org 与 default 行为，另见 `tests.foo` 包。"
        packages = {
            "docs": {"path": "docs", "classes": []},
            "default": {"path": "src/test/java", "classes": []},
            "tests.foo": {"path": "tests/foo", "classes": []},
            "com.example": {"path": "test-shrinker/src/main/java/com/example", "classes": []},
        }
        findings = module._test_contamination(text, packages)
        self.assertNotIn("docs", findings)
        self.assertNotIn("default", findings)
        self.assertNotIn("com.example", findings)
        self.assertIn("tests.foo", findings)

    def test_a_production_unit_named_test_star_is_not_contamination(self):
        root = self.build("test-name", [], None, {})
        module = _fixture.load_module(root, "book_score")
        packages = {
            "src.pkg": {
                "path": "src/pkg",
                "classes": [
                    {
                        "name": "test_function_count",
                        "kind": "function",
                        "public": True,
                        "file": "tools.py",
                        "rel": "src/pkg/tools.py",
                        "api": ["test_function_count"],
                        "api_lines": {"test_function_count": 4},
                    }
                ],
            },
            "src.test": {"path": "src/test", "classes": []},
        }
        findings = module._test_contamination(
            "见 `test_function_count()` 与 `tests.foo`，另见 `src.test`。", packages
        )
        self.assertNotIn("test_function_count", findings)
        self.assertIn("src.test", findings)

    def test_a_production_module_named_test_star_is_not_contamination(self):
        root = self.build("test-module", [], None, {})
        module = _fixture.load_module(root, "book_score")
        packages = {
            "src.pkg": {
                "path": "src/pkg",
                "classes": [
                    {
                        "name": "run",
                        "kind": "function",
                        "public": True,
                        "file": "test_runner.py",
                        "rel": "src/pkg/test_runner.py",
                        "api": ["run"],
                        "api_lines": {"run": 4},
                    }
                ],
            }
        }
        text = (
            "`src/pkg/test_runner.py:4` 与 `test_runner` 是生产模块；"
            "另见 `tests/leak.py`。\n"
            "```python\n# 摘录里的路径：src/test/tools/\n```\n"
        )
        findings = module._test_contamination(text, packages)
        self.assertNotIn("test_runner", findings)
        self.assertNotIn("test_runner.py", findings)
        self.assertNotIn("src/pkg/test_runner.py", findings)
        self.assertNotIn("src/test/tools/", findings)
        self.assertIn("tests/leak.py", findings)

    def test_contamination_ignores_sql_table_access_comments(self):
        root = self.build("sql-table", [], None, {})
        module = _fixture.load_module(root, "book_score")
        findings = module._test_contamination(
            "-- /* public.test.tableScan */\n-- /* public.test.idx_name */\n另见 `foo.test.ts`。",
            {},
        )
        self.assertNotIn("public.test.tableScan", findings)
        self.assertNotIn("public.test.idx", findings)
        self.assertIn("foo.test.ts", findings)

    def test_no_inventory_is_graceful(self):
        entries = [("ch1", "org.example"), ("ch2", "org.example.core")]
        inventory = _inventory(2)
        root = self.build(
            "no-inventory",
            entries,
            None,
            _manuscript(entries, inventory),
        )
        code, payload = self.run_json(root)
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["status"], "ok")
        self.assertFalse(payload["components"]["coverage"]["available"])
        self.assertLessEqual(payload["score"], 60.0)
        self.assertTrue(any("inventory" in line for line in payload["findings"]))

    def test_no_manuscript_is_graceful(self):
        root = self.build("no-manuscript", [], None, {})
        code, payload = self.run_json(root)
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["status"], "no-manuscript")
        self.assertEqual(payload["score"], 0.0)

    def test_small_and_large_repo_shapes_keep_ordering_deterministic(self):
        small_entries = [("ch1", "org.example"), ("ch2", "org.example.core")]
        small_inventory = _inventory(2)
        small_root = self.build(
            "small",
            small_entries,
            small_inventory,
            _manuscript(small_entries, small_inventory),
        )
        _, small = self.run_json(small_root)

        large_entries = [
            (f"ch{index + 1}", package)
            for index, package in enumerate(
                [
                    "org.example",
                    "org.example.core",
                    *[f"org.example.p{index}" for index in range(2, 5)],
                ]
            )
        ]
        large_inventory = _inventory(5)
        large_root = self.build(
            "large",
            large_entries,
            large_inventory,
            _manuscript(large_entries, large_inventory),
        )
        _, large = self.run_json(large_root)

        self.assertEqual(small["score"], large["score"])
        self.assertGreaterEqual(small["score"], 99.0)
        self.assertGreater(
            large["components"]["coverage"]["total"],
            small["components"]["coverage"]["total"],
        )

        incomplete_root = self.build(
            "large-incomplete",
            large_entries,
            large_inventory,
            _manuscript(large_entries, large_inventory, missing_evidence={4}),
        )
        _, incomplete = self.run_json(incomplete_root)
        self.assertLess(incomplete["score"], small["score"])
        self.assertGreater(incomplete["components"]["coverage"]["missing"], 0)


if __name__ == "__main__":
    unittest.main()
