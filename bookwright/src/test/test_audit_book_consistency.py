#!/usr/bin/env python3
"""Cross-section consistency gate: stats, boundaries, ownership, glossary and index."""

from __future__ import annotations

import importlib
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

    def test_truncated_prose_ending_on_an_operator_fails(self) -> None:
        self.setup_clean()
        text = _chapter_1() + "\n\n校验在 (p.flags & branchPageFlag) !\n"
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        self.assertIn("truncated-prose", codes)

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

    def _source_book(self, files: dict[str, str]) -> None:
        inventory_path = os.path.join(self.root, "data", "state", "source-inventory.json")
        inventory = _inventory()
        if os.path.isfile(inventory_path):
            with open(inventory_path, encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                inventory = loaded
        root = os.path.join(self.root, "srcdemo")
        for rel, text in files.items():
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        inventory["root"] = root
        self.put("data/state/source-inventory.json", json.dumps(inventory))

    @staticmethod
    def _diagram(lead: str, caption: str, block: str) -> str:
        return f"\n\n{lead}\n\n**图 1-9: {caption}**\n\n<!-- generated:diagram -->\n```text\n<!-- 围栏 ch1:1-9 -->\n{block}\n```\n<!-- /generated -->\n"

    def test_fake_self_declaration_method_and_truncated_labels_fail(self) -> None:
        self.setup_clean()
        self._source_book({"demo.go": "package demo\n\nfunc Run() {}\n"})
        block = (
            "核心类型与协作关系：\n"
            "demo（2）\n"
            "┌────────────┐  ┌────────────┐\n"
            "│ Bucket.Bucket() │  │ Engine     │\n"
            "│ demo.go:1  │  │ demo.go:1  │\n"
            "└────────────┘  └────────────┘\n"
            "│ PageCommand.PrintFreelist( │\n"
            "  Stats ──调用──▶ DB\n"
            "  Bucket ──声明──▶ Bucket.Bucket()\n"
            "  Engine ──调用──▶ DB（missing.go:10）"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-9 所示，2 个核心类型按调用协作关系排列。",
            "梳理核心类型与协作关系",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        for expected in (
            "diagram-declaration-edge",
            "diagram-self-edge",
            "diagram-edge-unanchored",
            "diagram-method-node",
            "diagram-label-truncated",
            "diagram-coordinate-missing",
        ):
            self.assertIn(expected, codes)

    def test_diagram_count_zero_edge_and_declaration_step_anchor_fail(self) -> None:
        self.setup_clean()
        self._source_book({"demo.go": "func (tx *Tx) Commit() {\n  tx.write()\n}\n"})
        structure = self._diagram(
            "如图 1-8 所示，3 个核心类型按调用协作关系排列。",
            "梳理核心类型与协作关系",
            "核心类型与协作关系：\n┌────┐  ┌────┐\n│ A  │  │ B  │\n└────┘  └────┘",
        )
        flow = self._diagram(
            "如图 1-7 所示，10 条关键调用路径按起止顺序列出。",
            "梳理 Commit 主路径与条件分支",
            "Commit 主路径与条件分支：\n"
            "入口：Commit（demo.go:1）\n"
            "  ▼ [第 1 步] tx.write（demo.go:1）",
        )
        self.put("data/manuscript/ch1-test.md", _chapter_1() + structure + flow)
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        self.assertIn("diagram-count-mismatch", codes)
        self.assertIn("diagram-no-edges", codes)
        self.assertIn("diagram-anchor-declaration", codes)

    def test_flow_path_sample_count_matches_its_stated_total(self) -> None:
        self.setup_clean()
        self._source_book({"demo.go": "func Commit() {\n  foo()\n  bar()\n}\n"})
        flow = self._diagram(
            "如图 1-7 所示，2 条关键调用路径按起止顺序列出。",
            "梳理 Commit 主路径与条件分支",
            "Commit 主路径与条件分支：\n"
            "入口：Commit（demo.go:1）\n"
            "路径样本（入口 → 落点）：\n"
            "  ▼ [第 1 条路径 · 1 跳] foo（demo.go:2）\n"
            "  ▼ [第 2 条路径 · 1 跳] bar（demo.go:3）",
        )
        self.put("data/manuscript/ch1-test.md", _chapter_1() + flow)
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])

    def test_duplicate_diagram_blocks_fail(self) -> None:
        self.setup_clean()
        block = self._diagram(
            "如图 1-6 所示，1 个源码包按职责分层。",
            "标注模块分层与依赖方向",
            "模块分层与依赖方向：\n"
            "demo（1）\n"
            "┌────────────┐\n"
            "│ demo       │\n"
            "└────────────┘\n"
            "  demo ──1──▶ other",
        )
        self.put("data/manuscript/ch1-test.md", _chapter_1() + block + block)
        code, report = self.report()
        self.assertEqual(code, 1)
        self.assertIn("diagram-duplicate", {item["code"] for item in report["violations"]})

    def test_rendered_cross_file_call_edge_passes_call_site_claim_check(self) -> None:
        self.setup_clean()
        inventory = _inventory()
        inventory["packages"]["bolt"]["classes"] = [
            {**_unit("DB", 60, ["Open", "Close"]), "rel": "db.go", "file": "db.go", "line": 1},
            {
                **_unit("Node", 40, ["Split", "Spill"]),
                "rel": "node.go",
                "file": "node.go",
                "line": 1,
            },
        ]
        self.put("data/state/source-inventory.json", json.dumps(inventory))
        self._source_book(
            {
                "db.go": "func (d *DB) Run() {\n  n.Flush()\n}\n",
                "node.go": "func (n *Node) Flush() {}\n",
            }
        )
        narrative_plan = importlib.import_module("ingest.narrative_plan")
        narrative_figures = importlib.import_module("ingest.narrative_figures")
        packages = {
            "bolt": {
                "path": ".",
                "lines": 100,
                "files": 2,
                "key_classes": [
                    {
                        "name": "DB",
                        "kind": "type",
                        "line": 1,
                        "rel": "db.go",
                        "lines": 50,
                        "api": ["Run"],
                        "api_lines": {"Run": 1},
                        "importance": 2.0,
                    },
                    {
                        "name": "Node",
                        "kind": "type",
                        "line": 1,
                        "rel": "node.go",
                        "lines": 50,
                        "api": ["Flush"],
                        "api_lines": {"Flush": 1},
                        "importance": 1.0,
                    },
                ],
                "paths": [
                    {
                        "entry": "DB.Run",
                        "entry_rel": "db.go",
                        "entry_line": 1,
                        "sink": "Node.Flush",
                        "sink_rel": "node.go",
                        "sink_line": 1,
                        "hops": 1,
                        "steps": [{"call": "Node.Flush", "rel": "db.go", "line": 2}],
                    }
                ],
            }
        }
        plan = narrative_plan.build_narrative_plan(packages)
        structure = next(row for row in plan["diagrams"] if row["kind"] == "structure")
        fig = narrative_figures._render_structure(structure, 90)
        block = "\n".join(fig.ascii)
        text = _chapter_1() + self._diagram(
            "如图 1-9 所示，2 个核心类型按调用协作关系排列。",
            "梳理核心类型与协作关系",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn(
            "diagram-coordinate-symbol", {item["code"] for item in report["violations"]}
        )

    def test_generated_structure_card_wrong_file_fails_and_correct_passes(self) -> None:
        self.setup_clean()
        inventory = _inventory()
        inventory["packages"]["bolt"]["classes"] = [
            {**_unit("DB", 60, ["Open", "Close"]), "rel": "db.go", "file": "db.go", "line": 1},
            {
                **_unit("Node", 40, ["Split", "Spill"]),
                "rel": "node.go",
                "file": "node.go",
                "line": 1,
            },
        ]
        self.put("data/state/source-inventory.json", json.dumps(inventory))
        self._source_book(
            {
                "db.go": "func (d *DB) Run() {\n  n.Flush()\n}\n",
                "node.go": "func (n *Node) Flush() {}\n",
            }
        )
        narrative_plan = importlib.import_module("ingest.narrative_plan")
        narrative_figures = importlib.import_module("ingest.narrative_figures")
        packages = {
            "bolt": {
                "path": ".",
                "lines": 100,
                "files": 2,
                "key_classes": [
                    {
                        "name": "DB",
                        "kind": "type",
                        "line": 1,
                        "rel": "db.go",
                        "lines": 50,
                        "api": ["Run"],
                        "api_lines": {"Run": 1},
                        "importance": 2.0,
                    },
                    {
                        "name": "Node",
                        "kind": "type",
                        "line": 1,
                        "rel": "node.go",
                        "lines": 50,
                        "api": ["Flush"],
                        "api_lines": {"Flush": 1},
                        "importance": 1.0,
                    },
                ],
                "paths": [],
            }
        }
        plan = narrative_plan.build_narrative_plan(packages)
        structure = next(row for row in plan["diagrams"] if row["kind"] == "structure")
        fig = narrative_figures._render_structure(structure, 90)
        block = "\n".join(fig.ascii)
        self.assertIn("db.go:1", block)
        correct = _chapter_1() + self._diagram(
            "如图 1-9 所示，2 个核心类型按调用协作关系排列。",
            "梳理核心类型与协作关系",
            block,
        )
        self.put("data/manuscript/ch1-test.md", correct)
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        wrong = correct.replace("db.go:1", "node.go:1")
        self.put("data/manuscript/ch1-test.md", wrong)
        code, report = self.report()
        self.assertEqual(code, 1)
        messages = [
            item["message"]
            for item in report["violations"]
            if item["code"] == "diagram-coordinate-symbol"
        ]
        self.assertTrue(any("DB" in message for message in messages), messages)

    def test_overview_layers_child_parent_package_edge_is_not_a_self_edge(self) -> None:
        self.setup_clean()
        block = (
            "模块分层（依赖方向：入口 → 核心 → 基础）：\n"
            "入口层（2）\n"
            "┌──────────────────┐  ┌──────────────────┐\n"
            "│ ingest.languages │  │ ingest           │\n"
            "└──────────────────┘  └──────────────────┘\n"
            "项目内包依赖（箭头指向被依赖方，数字为引用次数）：\n"
            "  ingest.languages ──1──▶ ingest\n"
            "<!-- 示意：模块分层与包依赖关系（由源码清单生成，示意画法） -->"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-4 所示，全书的 2 个源码包按入口、核心与基础分层。",
            "展示模块分层与包依赖关系",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        codes = {item["code"] for item in report["violations"]}
        self.assertNotIn("diagram-self-edge", codes)
        self.assertEqual(code, 0, report["violations"])

    def test_dotted_subpackage_dependency_is_not_a_self_edge(self) -> None:
        self.setup_clean()
        block = (
            "模块分层与依赖方向：\n"
            "核心层（2）\n"
            "┌──────────────────┐  ┌──────────────────┐\n"
            "│ org.example.core │  │ org.example      │\n"
            "└──────────────────┘  └──────────────────┘\n"
            "  org.example.core ──4──▶ org.example"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-8 所示，2 个源码包按职责分层。",
            "标注模块分层与依赖方向",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        codes = {item["code"] for item in report["violations"]}
        self.assertNotIn("diagram-self-edge", codes)
        self.assertEqual(code, 0, report["violations"])

    def test_single_package_system_map_child_package_edge_is_not_a_self_edge(self) -> None:
        self.setup_clean()
        block = (
            "系统地图与协作边界：\n"
            "核心层 · 包 ingest（2 文件 · 100 行）\n"
            "  ┌──────────┐\n"
            "  │ file.py  │\n"
            "  └──────────┘\n"
            "章外依赖 · 包 ingest.languages（章外）（项目内包，被 `ingest` 依赖）\n"
            "项目内包依赖（箭头指向被依赖方，数字为引用次数）：\n"
            "  ingest ──2──▶ ingest.languages（章外）\n"
            "  ingest.languages（章外） ──入向──▶ ingest"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-8 所示，本章 1 个源码包按职责分层。",
            "标注系统位置、协作方向与依赖边界",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        codes = {item["code"] for item in report["violations"]}
        self.assertNotIn("diagram-self-edge", codes)
        self.assertEqual(code, 0, report["violations"])

    def test_wrapped_branch_call_uses_the_token_at_its_anchor(self) -> None:
        self.setup_clean()
        self._source_book(
            {"app/web.py": "def do_GET():\n    if path in ('/', '/x'):\n        pass\n"}
        )
        block = (
            "Handler.do_GET 主路径与条件分支：\n"
            "入口：Handler.do_GET（app/web.py:1）\n"
            "  ├─ [仅条件或失败路径进入：self.path in (, )；调用 `in`、\n"
            "`_config.app_title`、`self._send`] in（app/web.py:2）"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-9 所示，调用路径按起止顺序列出。",
            "梳理 Handler.do_GET 主路径与条件分支",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertNotIn(
            "diagram-coordinate-symbol", {item["code"] for item in report["violations"]}
        )
        self.assertEqual(code, 0, report["violations"])

    def test_dotted_package_layers_edge_labels_are_not_call_symbol_claims(self) -> None:
        self.setup_clean()
        self._source_book({"demo.go": "package demo\n"})
        block = (
            "模块分层与依赖方向：\n"
            "核心层（2）\n"
            "┌──────────────────┐  ┌──────────────────┐\n"
            "│ org.example.core │  │ org.example      │\n"
            "└──────────────────┘  └──────────────────┘\n"
            "  org.example.core ──4──▶ org.example（demo.go:1）"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-8 所示，2 个源码包按职责分层。",
            "标注模块分层与依赖方向",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn(
            "diagram-coordinate-symbol", {item["code"] for item in report["violations"]}
        )

    def test_evidence_reference_rows_are_not_declaration_symbol_claims(self) -> None:
        self.setup_clean()
        self._source_book({"demo.go": "package demo\n", "node.go": "package node\n"})
        block = (
            "模块分层与依赖方向：\n"
            "核心层（2）\n"
            "┌──────────────────┐  ┌──────────────────┐\n"
            "│ org.example.core │  │ org.example      │\n"
            "└──────────────────┘  └──────────────────┘\n"
            "  org.example.core ──4──▶ org.example（demo.go:1）\n"
            "源码参考：demo.go:1、node.go:1"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-8 所示，2 个源码包按职责分层。",
            "标注模块分层与依赖方向",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn(
            "diagram-coordinate-symbol", {item["code"] for item in report["violations"]}
        )

    def test_member_self_edge_without_parentheses_fails(self) -> None:
        self.setup_clean()
        self._source_book({"demo.go": "package demo\n"})
        block = (
            "核心类型与协作关系：\n"
            "demo（2）\n"
            "┌────────────┐  ┌────────────┐\n"
            "│ Bucket     │  │ Engine     │\n"
            "└────────────┘  └────────────┘\n"
            "  Bucket ──调用──▶ Bucket.flush（demo.go:1）"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-9 所示，2 个核心类型按调用协作关系排列。",
            "梳理核心类型与协作关系",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 1)
        self.assertIn("diagram-self-edge", {item["code"] for item in report["violations"]})

    def test_legacy_honest_empty_structure_note_is_not_zero_edge(self) -> None:
        self.setup_clean()
        block = (
            "核心类型与调用协作（前 2 个单元）：\n"
            "demo（2）\n"
            "┌──────┐  ┌──────┐\n"
            "│ DB   │  │ Node │\n"
            "└──────┘  └──────┘\n"
            "类型协作（箭头指向被调用方，数字为调用路径条数）：\n"
            "（所选单元之间未记录直接调用边；跨单元路径见调用路径图表）"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-9 所示，2 个核心类型按调用协作关系排列。",
            "梳理核心类型与协作关系",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        _code, report = self.report()
        self.assertNotIn("diagram-no-edges", {item["code"] for item in report["violations"]})

    def test_truncated_sentence_fragment_fails(self) -> None:
        self.setup_clean()
        self.put(
            "data/manuscript/ch1-test.md",
            _chapter_1().replace("## 1.4 本章小结", "## 1.4 本章小结\n\n得到 p."),
        )
        code, report = self.report()
        self.assertEqual(code, 1)
        self.assertIn("truncated-sentence", {item["code"] for item in report["violations"]})

    def test_short_sentence_starting_with_wei_is_not_truncated(self) -> None:
        self.setup_clean()
        self.put(
            "data/manuscript/ch1-test.md",
            _chapter_1().replace(
                "## 1.4 本章小结",
                "## 1.4 本章小结\n\n为空则返回 ErrPathRequired。",
            ),
        )
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn("truncated-sentence", {item["code"] for item in report["violations"]})

    def test_complete_sentence_ending_with_return_false_is_not_truncated(self) -> None:
        self.setup_clean()
        self.put(
            "data/manuscript/ch1-test.md",
            _chapter_1().replace(
                "## 1.4 本章小结",
                "## 1.4 本章小结\n\n检查修改标记是否频繁变化或缓存是否返回 false。",
            ),
        )
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn("truncated-sentence", {item["code"] for item in report["violations"]})

    def test_wrapped_parenthesis_and_inline_code_are_not_unbalanced(self) -> None:
        self.setup_clean()
        self.put(
            "data/manuscript/ch1-test.md",
            _chapter_1().replace(
                "## 1.4 本章小结",
                "## 1.4 本章小结\n\n接口（例如 `Page.read(` 与 TCP、PG）在本章列出。\n"
                "说明续行（第一行\n第二行）。",
            ),
        )
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn("unbalanced-delimiter", {item["code"] for item in report["violations"]})

    def test_source_model_and_claims_share_public_api_count(self) -> None:
        import _fixture

        _fixture.ensure_tools_path()
        claims = importlib.import_module("lib.book_claims")
        source_model = importlib.import_module("ingest.source_model")
        coverage = importlib.import_module("audit.source_coverage")
        unit = _unit("pgids", 10, ["Len", "Less", "Swap"], public=False)
        self.assertEqual(claims.public_api_count(unit), 3)
        self.assertEqual(source_model.public_api_count(unit), 3)
        self.assertEqual(coverage._public_api_count(unit), 3)

    def test_mechanism_path_count_conflicts_and_outline_total_mismatch_fail(self) -> None:
        self.setup_clean()
        outline = {
            "chapters": [
                {
                    "file": "ch1-test.md",
                    "packages": {"bolt": {"paths": [{"entry": "Commit"}, {"entry": "Open"}]}},
                },
                {"file": "ch2-test.md", "packages": {"cmd/bolt": {"paths": [{"entry": "Main"}]}}},
            ]
        }
        self.put("data/state/outline.json", json.dumps(outline))
        ch1 = _chapter_1().replace(
            "## 1.4 本章小结",
            "## 1.4 本章小结\n\n机制 `Commit`（`tx.go:144`）记录 46 条可解析路径。"
            "清单共记录 3 条可解析调用路径。",
        )
        ch2 = _chapter_2() + "\n机制 `Commit`（`tx.go:144`）记录 48 条可解析路径。\n"
        self.put("data/manuscript/ch1-test.md", ch1)
        self.put("data/manuscript/ch2-test.md", ch2)
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        self.assertIn("path-count-conflict", codes)
        self.assertIn("path-count-mismatch", codes)

    def test_generated_mechanism_group_and_entry_path_counts_do_not_conflict(self) -> None:
        self.setup_clean()
        generated = (
            "机制 `Commit`（`tx.go:144`）记录 5 条可解析路径；同族机制分步："
            "`Commit` 覆盖 2 条路径、2 跳；`Commit.write` 覆盖 3 条路径、2 跳。"
        )
        self.put(
            "data/manuscript/ch1-test.md",
            _chapter_1().replace("## 1.4 本章小结", "## 1.4 本章小结\n\n" + generated),
        )
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn("path-count-conflict", {item["code"] for item in report["violations"]})

    def test_capital_sentence_boundary_is_not_broken_token_space(self) -> None:
        self.setup_clean()
        self.put(
            "data/manuscript/ch1-test.md",
            _chapter_1().replace(
                "## 1.4 本章小结",
                "## 1.4 本章小结\n\nCall Close(). Then return.",
            ),
        )
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn("broken-token-space", {item["code"] for item in report["violations"]})

    def test_private_type_exported_methods_and_prose_public_count_fail(self) -> None:
        self.setup_clean()
        inventory = _inventory()
        inventory["packages"]["bolt"]["classes"].append(
            _unit("pgids", 10, ["Len", "Less", "Swap"], public=False)
        )
        self.put("data/state/source-inventory.json", json.dumps(inventory))
        text = (
            _chapter_1()
            .replace(
                "| `helper` | 20 | 0 | internal |",
                "| `helper` | 20 | 0 | internal |\n| `pgids` | 10 | 0 | ids |",
            )
            .replace(
                "## 1.4 本章小结",
                "## 1.4 本章小结\n\n`pgids` 的公开入口为 0 个。",
            )
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 1)
        messages = [
            item["message"] for item in report["violations"] if item["code"] == "unit-public-count"
        ]
        self.assertTrue(any("pgids" in message for message in messages), messages)

    def test_wrapped_public_count_keeps_its_unit_and_ignores_file_tokens(self) -> None:
        self.setup_clean()
        inventory = _inventory()
        inventory["packages"]["bolt"]["classes"].append(_unit("bucket", 4, [], public=False))
        self.put("data/state/source-inventory.json", json.dumps(inventory))
        text = _chapter_1().replace(
            "## 1.4 本章小结",
            "## 1.4 本章小结\n\nDB（DB.go:1）以 60 行、\n2 个公开入口承载状态。"
            "bucket（bucket.go:1）以 4 行承载磁盘表示，公开入口为 0 个。",
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn("unit-public-count", {item["code"] for item in report["violations"]})

    def test_list_aggregate_public_counts_are_not_attributed_to_a_previous_unit(self) -> None:
        self.setup_clean()
        inventory = _inventory()
        inventory["packages"]["bolt"]["classes"].extend(
            [
                _unit("batch", 50, [], public=False),
                {
                    **_unit(
                        "BenchResults",
                        32,
                        [
                            "ReadOpDuration",
                            "ReadOpsPerSecond",
                            "WriteOpDuration",
                            "WriteOpsPerSecond",
                        ],
                    ),
                    "file": "main.go",
                    "rel": "main.go",
                },
            ]
        )
        self.put("data/state/source-inventory.json", json.dumps(inventory))
        text = _chapter_1().replace(
            "## 1.4 本章小结",
            "## 1.4 本章小结\n\n"
            "- **batch**（第1章）：第1章涉及的类型 `batch`。50 行、0 个公开入口。\n"
            "- **bolt**（第1章）：第 1、2 章主责源码包。清单列出 11 个公开单元、58 个公开入口。\n"
            "- **BenchResults**（第2章）：第2章涉及的类型 `BenchResults`。32 行、4 个公开入口。\n"
            "\n本章范围内共 32 个公开入口，分布在 14 个类型或函数中。",
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn("unit-public-count", {item["code"] for item in report["violations"]})

    def test_cross_chapter_ownership_claim_fails_against_declared_unit_owner(self) -> None:
        self.setup_clean()
        outline = {
            "chapters": [
                {
                    "file": "ch1-test.md",
                    "packages": {"bolt": {"key_classes": [{"name": "DB"}]}},
                },
                {
                    "file": "ch2-test.md",
                    "packages": {"cmd/bolt": {"key_classes": [{"name": "page"}]}},
                },
            ]
        }
        self.put("data/state/outline.json", json.dumps(outline))
        text = _chapter_1().replace(
            "## 1.4 本章小结",
            "## 1.4 本章小结\n\n落点 `DB.page`（第2章）与 `page`（第2章）。",
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 1)
        ownership = [
            item["message"] for item in report["violations"] if item["code"] == "ownership-mismatch"
        ]
        self.assertTrue(any("DB.page" in message for message in ownership), ownership)

    def test_self_reference_broken_space_delimiter_and_zero_count_question_fail(self) -> None:
        self.setup_clean()
        text = _chapter_1().replace(
            "## 1.4 本章小结",
            "## 1.4 本章小结\n\n`NewMain` 是 `NewMain` 的公开入口。\n"
            "见 `db.meta(). freelist`。\n"
            "半句（未闭合。\n"
            "失败入口 0 个、不变量 0 条，请各举一例。",
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 1)
        codes = {item["code"] for item in report["violations"]}
        for expected in (
            "self-reference",
            "broken-token-space",
            "unbalanced-delimiter",
            "impossible-exercise",
        ):
            self.assertIn(expected, codes)

    def test_diagram_step_symbol_and_type_coordinate_mismatch_fail(self) -> None:
        self.setup_clean()
        inventory = _inventory()
        inventory["packages"]["bolt"]["classes"].append(
            {**_unit("DB", 60, ["Open"]), "rel": "db.go", "file": "db.go"}
        )
        self.put("data/state/source-inventory.json", json.dumps(inventory))
        self._source_book({"demo.go": "package demo\n\nfunc Stats() {}\n"})
        block = (
            "Commit 主路径与条件分支：\n"
            "入口：Commit（demo.go:1）\n"
            "  ▼ [第 1 步] s.Add（demo.go:1）\n"
            "  ▼ [第 2 步] DB.page（demo.go:1）"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-9 所示，1 条关键调用路径按起止顺序列出。",
            "梳理 Commit 主路径与条件分支",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 1)
        messages = [
            item["message"]
            for item in report["violations"]
            if item["code"] == "diagram-coordinate-symbol"
        ]
        self.assertTrue(any("Add" in message for message in messages), messages)
        self.assertTrue(any("DB.page" in message for message in messages), messages)

    def test_member_name_ending_in_owner_name_is_not_a_self_reference(self) -> None:
        self.setup_clean()
        text = _chapter_1().replace(
            "## 1.4 本章小结",
            "## 1.4 本章小结\n\n`Node.Split` 是 `Node` 的公开入口，定义于 `Node.go:2`。",
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertEqual(code, 0, report["violations"])
        self.assertNotIn("self-reference", {item["code"] for item in report["violations"]})

    def test_total_path_sentence_after_semicolon_is_not_a_mechanism_path_claim(self) -> None:
        book_claims = importlib.import_module("lib.book_claims")
        rows = [
            (
                "ch1-test.md",
                1,
                "关键流程从 `run`（`a.go:1`）经 1 跳到 `deserialize`（`b.rs:27`）；"
                "清单共记录 31 条可解析调用路径。",
            ),
            (
                "ch2-test.md",
                2,
                "关键流程从 `get`（`b.go:2`）经 1 跳到 `deserialize`（`b.rs:27`）；"
                "清单共记录 10 条可解析调用路径。",
            ),
        ]
        claims = book_claims._chapter_path_counts(rows)
        keys = [
            key for key, _name, _count, _line in [row for rows_ in claims.values() for row in rows_]
        ]
        self.assertFalse(any(key.startswith("deserialize@") for key in keys), keys)

    def test_bare_entry_symbol_at_its_own_method_is_not_a_type_file_mismatch(self) -> None:
        self.setup_clean()
        inventory = _inventory()
        inventory["packages"]["bolt"]["classes"].append(
            {**_unit("Stats", 10, ["Add"]), "rel": "db.go", "file": "db.go"}
        )
        self.put("data/state/source-inventory.json", json.dumps(inventory))
        self._source_book(
            {
                "bucket.go": (
                    "package demo\n\n"
                    "func (b *Bucket) Stats() {\n  b.Add()\n}\n"
                    "func (b *Bucket) Add() {}\n"
                ),
                "db.go": "package demo\n\ntype Stats struct{}\n",
            }
        )
        block = (
            "Stats 主路径与条件分支：\n"
            "入口：Stats（bucket.go:3）\n"
            "  ▼ [第 1 步] Bucket.Add（bucket.go:4）"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-9 所示，1 条关键调用路径按起止顺序列出。",
            "梳理 Stats 主路径与条件分支",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        code, report = self.report()
        self.assertNotIn(
            "diagram-coordinate-symbol", {item["code"] for item in report["violations"]}
        )

    def test_field_type_and_method_suffix_are_not_explicit_type_claims(self) -> None:
        self.setup_clean()
        inventory = _inventory()
        inventory["packages"]["bolt"]["classes"].extend(
            [
                {**_unit("Duration", 10, []), "rel": "caddy.go", "file": "caddy.go"},
                {**_unit("Validate", 10, []), "rel": "caddy.go", "file": "caddy.go"},
                {**_unit("Server", 60, ["ReadTimeout"]), "rel": "server.go", "file": "server.go"},
                {**_unit("MatchVars", 20, ["Validate"]), "rel": "vars.go", "file": "vars.go"},
            ]
        )
        self.put("data/state/source-inventory.json", json.dumps(inventory))
        self._source_book(
            {
                "caddy.go": "package demo\n\ntype Duration int64\n\nfunc Validate() {}\n",
                "server.go": (
                    "package demo\n\ntype Server struct {\n  ReadTimeout caddy.Duration\n}\n"
                ),
                "vars.go": (
                    "package demo\n\nfunc (m *MatchVars) Validate() error { return nil }\n"
                ),
            }
        )
        block = (
            "核心类型与协作关系：\n"
            "包 bolt（1）\n"
            "┌──────────────┐\n"
            "│ Server       │\n"
            "│ server.go:1  │\n"
            "└──────────────┘\n"
            "字段引用类型：ReadTimeout: caddy.Duration（server.go:4）\n"
            "`MatchVars.Validate()` — `vars.go:3`"
        )
        text = _chapter_1() + self._diagram(
            "如图 1-9 所示，1 个核心类型按字段协作关系排列。",
            "梳理核心类型与协作关系",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        _code, report = self.report()
        messages = [
            item["message"]
            for item in report["violations"]
            if item["code"] == "diagram-coordinate-symbol"
        ]
        self.assertEqual(messages, [])

    def test_owner_type_attached_to_member_symbol_still_requires_its_source_file(self) -> None:
        self.setup_clean()
        self._source_book(
            {
                "db.go": "package demo\n\ntype DB struct{}\n",
                "node.go": "package demo\n\nfunc (n *Node) page() {}\n",
            }
        )
        block = "核心类型与协作关系：\n`DB.page()` — `node.go:3`"
        text = _chapter_1() + self._diagram(
            "如图 1-9 所示，1 个核心类型按协作关系排列。",
            "梳理核心类型与协作关系",
            block,
        )
        self.put("data/manuscript/ch1-test.md", text)
        _code, report = self.report()
        messages = [
            item["message"]
            for item in report["violations"]
            if item["code"] == "diagram-coordinate-symbol"
        ]
        self.assertTrue(any("不在类型 DB" in message for message in messages), messages)

    def test_no_inventory_skips_cleanly(self) -> None:
        code, report = self.report()
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "no-inventory")


class GeneratedStructureDefectsTest(unittest.TestCase):
    def test_placeholder_empty_section_and_duplicate_table_are_flagged(self):
        mod = importlib.import_module("audit.book_consistency")
        violations: list[dict] = []
        mod._check_generated_fragments("{{book_date}}\n\n## 1.1 空节\n", "ch1.md", violations)
        mod._check_duplicate_tables(
            "| a | b |\n| - | - |\n| 1 | 2 |\n\n| a | b |\n| - | - |\n| 1 | 2 |\n",
            "ch1.md",
            violations,
        )
        mod._check_generated_fragments(
            "受管标记：字段 `bucket`（`bucket.go:37`）\n\n| a | b |\n| - | - |\n| 1 | 2 | 3 |\n",
            "ch1.md",
            violations,
        )
        codes = {item["code"] for item in violations}
        self.assertIn("unreplaced-placeholder", codes)
        self.assertIn("empty-section", codes)
        self.assertIn("duplicate-table", codes)
        self.assertIn("template-slot-mismatch", codes)
        self.assertIn("ragged-table", codes)


if __name__ == "__main__":
    unittest.main()
