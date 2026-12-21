#!/usr/bin/env python3
"""Cross-section consistency gate: stats, boundaries, ownership, glossary and index."""

from __future__ import annotations

import json
import os
import unittest

from _cases import Base

TAGS = ("layer:audit", "tier:fast")


def _unit(name: str, lines: int, api: list[str], *, public: bool = True) -> dict:
    return {
        "name": name,
        "kind": "type",
        "public": public,
        "lines": lines,
        "file": f"{name}.go",
        "rel": f"{name}.go",
        "line": 1,
        "summary": f"{name} summary.",
        "api": api,
        "api_lines": {member: index + 1 for index, member in enumerate(api)},
        "public_methods": len(api),
    }


def _inventory() -> dict:
    return {
        "root": "src",
        "language": "go",
        "totals": {"packages": 2, "files": 5, "lines": 300},
        "test_totals": {"files": 1, "lines": 40},
        "packages": {
            "bolt": {
                "path": ".",
                "files": 4,
                "lines": 240,
                "depends_on": {"fmt": 2, "os": 1, "unsafe": 1},
                "classes": [
                    _unit("DB", 60, ["Open", "Close"]),
                    _unit("Node", 40, ["Split", "Spill"]),
                    _unit("helper", 20, ["do"], public=False),
                ],
            },
            "cmd/bolt": {
                "path": "cmd/bolt",
                "files": 1,
                "lines": 60,
                "depends_on": {"github.com/acme/bolt": 1, "fmt": 1},
                "classes": [_unit("Main", 60, ["Run"])],
            },
        },
    }


def _overview() -> dict:
    return {
        "package_count": 2,
        "total_files": 5,
        "total_lines": 300,
        "packages": {
            "bolt": {
                "files": 4,
                "lines": 240,
                "internal_depends_on": {},
                "external_depends_on": {"fmt": 2, "os": 1, "unsafe": 1},
            },
            "cmd/bolt": {
                "files": 1,
                "lines": 60,
                "internal_depends_on": {"bolt": 1},
                "external_depends_on": {"fmt": 1},
            },
        },
    }


def _chapter_1(external: int = 3) -> str:
    return f"""# 第1章 示例

## 1.1 模块版图

本章覆盖 1 个包、240 行实现。

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `bolt` | 4 | 240 | core |

## 1.2 核心类型

| 类型 | 行数 | 公开方法 | 职责 |
| --- | --- | --- | --- |
| `DB` | 60 | 2 | db |
| `Node` | 40 | 2 | node |
| `helper` | 20 | 0 | internal |

## 1.3 关键 API 与源码坐标

### 1.3.5 调用路径

- `Open` → `DB.Open`，1 跳

## 1.4 本章小结

项目内依赖 0 个，标准库/第三方导入 {external} 个。详见 §1.2 与 §1.3.5。
"""


def _chapter_2() -> str:
    return """# 第2章 入口

## 2.1 模块版图

| 包 | 文件数 | 行数 | 职责 |
| --- | --- | --- | --- |
| `cmd/bolt` | 1 | 60 | cli |

## 2.2 核心类型

| 函数 | 行数 | 公开入口 | 职责 |
| --- | --- | --- | --- |
| `Main` | 60 | 1 | main |

## 2.3 跨章索引

| 包 | 主责章节 |
| --- | --- |
| `bolt` | 第1章《示例》 |
"""


class BookConsistencyTest(Base):
    def put(self, rel: str, text: str) -> None:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def report(self) -> tuple[int, dict]:
        code, out = self.run_script("audit/book_consistency.py", "--json")
        self.assertIn(code, (0, 1), out)
        return code, json.loads(out)

    def setup_clean(self) -> None:
        self.put("data/state/source-inventory.json", json.dumps(_inventory()))
        self.put("data/state/outline.json", json.dumps({"overview": _overview()}))
        self.put("data/manuscript/ch1-test.md", _chapter_1())
        self.put("data/manuscript/ch2-test.md", _chapter_2())
        self.put(
            "data/manuscript/back/glossary.md",
            "# 术语表\n\n- **DB**：第1章涉及的类型 `DB`，公开入口 2 个。\n",
        )
        self.put("data/manuscript/back/index.md", "# 索引\n\n- DB —— §1.2\n")
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        text = text.replace('"org.example"', '"bolt"').replace('"org.example.core"', '"cmd/bolt"')
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def test_consistent_book_passes(self) -> None:
        self.setup_clean()
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertEqual(report["counts"]["violations"], 0)

    def test_external_dependency_prose_contradiction_fails(self) -> None:
        self.setup_clean()
        self.put("data/manuscript/ch1-test.md", _chapter_1(external=8))
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        self.assertIn("dependency-prose", codes)

    def test_overview_dependency_count_and_unit_public_count_are_checked(self) -> None:
        self.setup_clean()
        overview = _overview()
        overview["packages"]["bolt"]["external_depends_on"] = {"fmt": 2}
        self.put("data/state/outline.json", json.dumps({"overview": overview}))
        text = _chapter_1().replace("| `helper` | 20 | 0 |", "| `helper` | 20 | 1 |")
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        self.assertIn("dependency-count", codes)
        self.assertIn("unit-public-count", codes)

    def test_section_ref_duplicate_index_glossary_count_and_path_contradiction_fail(self) -> None:
        self.setup_clean()
        text = (
            _chapter_1()
            .replace("§1.2", "§9.9")
            .replace("### 1.3.5 调用路径", "### 1.3.5 调用路径\n\n本章源码清单未记录生产调用路径。")
        )
        self.put("data/manuscript/ch1-test.md", text)
        self.put(
            "data/manuscript/back/glossary.md",
            "# 术语表\n\n- **DB**：第1章涉及的类型 `DB`，公开入口 9 个。\n",
        )
        self.put("data/manuscript/back/index.md", "- DB —— §1.2\n- DB —— §1.2\n")
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        for expected in (
            "section-ref",
            "index-duplicate",
            "glossary-count",
            "path-contradiction",
        ):
            self.assertIn(expected, codes)

    def test_boilerplate_and_fragment_detectors_fail_generated_prose(self) -> None:
        self.setup_clean()
        text = _chapter_1()
        text = text.replace(
            "## 1.4 本章小结", "## 1.4 本章小结\n\n这些包共同构成职责边界。\n\n1.\n\n**为什么**："
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        self.assertIn("boilerplate-prose", codes)
        self.assertIn("empty-item", codes)
        self.assertIn("half-explanation", codes)

    def test_a_wrapped_continuation_after_why_label_is_not_a_half_explanation(self) -> None:
        self.setup_clean()
        text = _chapter_1().replace(
            "## 1.4 本章小结",
            "## 1.4 本章小结\n\n- **误区**（第1章）：示例。\n  **为什么**：\n  后续正文在同一段落继续说明。",
        )
        self.put("data/manuscript/ch1-test.md", text)
        _code, report = self.report()
        self.assertNotIn("half-explanation", {item["code"] for item in report["violations"]})

    def test_quoted_source_section_refs_do_not_fail_section_ref(self) -> None:
        self.setup_clean()
        text = _chapter_1().replace(
            "## 1.4 本章小结",
            "## 1.4 本章小结\n\n"
            "默认档见 `batch.py:37` 的注释「并发档位：默认档由实测决定（见 technical §9）」。\n\n"
            "| 类型 | 内容 | 源码坐标 |\n"
            "| --- | --- | --- |\n"
            "| 注释 | `并发档位：默认档由实测决定（见 technical §9）` | `batch.py:37` |",
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn("section-ref", {item["code"] for item in report["violations"]})

    def test_normal_common_phrase_is_not_boilerplate_but_empty_label_and_placeholder_fail(
        self,
    ) -> None:
        self.setup_clean()
        text = _chapter_1().replace(
            "## 1.4 本章小结", "## 1.4 本章小结\n\n这些包共同构成对外契约。"
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        bad = text.replace(
            "## 1.4 本章小结",
            "## 1.4 本章小结\n\n**依赖协作关系**\n\n\n**流程约束与失败点**\n\n**x**",
        ).replace(
            "详见 §1.2 与 §1.3.5。",
            "详见 §1.2 与 §1.3.5；职责：—。\n\nOpen 任一环节失败都走 db.close() 回滚。",
        )
        self.put("data/manuscript/ch1-test.md", bad)
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        self.assertIn("empty-heading", codes)
        self.assertIn("placeholder-dash", codes)
        self.assertIn("unproven-cleanup-claim", codes)
        self.assertNotIn("boilerplate-prose", codes)

    def test_unsorted_unit_table_and_largest_type_claim_fail(self) -> None:
        self.setup_clean()
        text = (
            _chapter_1()
            .replace(
                "| `DB` | 60 | 2 | db |\n| `Node` | 40 | 2 | node |",
                "| `Node` | 40 | 2 | node |\n| `DB` | 60 | 2 | db |",
            )
            .replace(
                "项目内依赖 0 个",
                "最大类型 `Node`；项目内依赖 0 个",
            )
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        self.assertIn("table-order", codes)
        self.assertIn("fact-claim", codes)

    def test_no_inventory_skips_cleanly(self) -> None:
        code, report = self.report()
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "no-inventory")


if __name__ == "__main__":
    unittest.main()
