#!/usr/bin/env python3
"""Offline seven-dimension proxy score, report writing and the paid-rerun gate."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

CH1 = """# 第1章 示例总览

> **本章导读**: 本章说明示例包的输入处理。

## 1.1 模块版图

包 `org.example` 有类型 `Widget`。
入口见 `Widget.java:1`。

## 1.2 核心类型

类型 `Widget` 把输入转为输出。
重置入口保留状态。
详见第2章《核心模块》。

## 1.3 关键 API 与源码坐标

`Widget.render()` 见 `Widget.java:1`。
`Widget.reset()` 见 `Widget.java:2`。
实现还见 `Widget.java:3` 与 `Widget.java:4`。

**图 1-1: 展示 Widget 的处理路径**

```text
┌────┐
│Widget│
└────┘
```

## 1.4 阅读路径

先读本章。
再读第2章《核心模块》。
"""

CH2 = """# 第2章 核心模块

## 2.1 模块版图

包 `org.example.core` 有类型 `Widget1`。
入口见 `Widget1.java:1`。
详见第1章《示例总览》。

## 2.2 核心类型

类型 `Widget1` 承接输入。
结果在下一节说明。

## 2.3 关键 API 与源码坐标

`Widget1.run()` 见 `Widget1.java:1`。
其入口见 `Widget1.java:2`。
实现还见 `Widget1.java:3` 与 `Widget1.java:4`。

**图 2-1: 展示 Widget1 的运行过程**

```text
┌────┐
│Widget1│
└────┘
```

## 2.4 阅读路径

本章读完再回看第1章。
详见第1章《示例总览》的坐标表。
"""

INVENTORY = {
    "packages": {
        "org.example": {
            "path": "org/example",
            "lines": 80,
            "files": 1,
            "classes": [
                {
                    "name": "Widget",
                    "kind": "type",
                    "public": True,
                    "file": "Widget.java",
                    "rel": "org/example/Widget.java",
                    "api": ["render", "reset"],
                    "api_lines": {"render": 1, "reset": 2},
                }
            ],
        },
        "org.example.core": {
            "path": "org/example/core",
            "lines": 90,
            "files": 1,
            "classes": [
                {
                    "name": "Widget1",
                    "kind": "type",
                    "public": True,
                    "file": "Widget1.java",
                    "rel": "org/example/core/Widget1.java",
                    "api": ["run"],
                    "api_lines": {"run": 1},
                }
            ],
        },
    }
}


def _write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


class BookProxyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(_fixture.drop_stale_book_env)
        self.root = os.path.join(self.tmp.name, "clean")
        _fixture.build_book(self.root)
        self._make_clean()

    def _make_clean(self) -> None:
        _write(os.path.join(self.root, "data", "manuscript", "ch1-test.md"), CH1)
        _write(os.path.join(self.root, "data", "manuscript", "ch2-test.md"), CH2)
        _write(os.path.join(self.root, "dist", "test-book.md"), "# 测试之书\n\n正文。\n")
        _write(
            os.path.join(self.root, "data", "state", "source-inventory.json"),
            json.dumps(INVENTORY),
        )

    def _proxy(self) -> tuple[int, dict]:
        code, out = _fixture.run_inproc(self.root, "audit/book_proxy.py", "--json")
        return code, json.loads(out)

    def test_clean_book_passes_with_seven_dimensions_thresholds_and_report_path(self) -> None:
        code, payload = self._proxy()
        self.assertEqual(code, 0, payload.get("missing"))
        self.assertTrue(payload["passed"])
        self.assertEqual(len(payload["dimensions"]), 7)
        self.assertEqual(
            [item["key"] for item in payload["dimensions"]],
            [
                "architecture",
                "coverage",
                "diagrams",
                "traceability",
                "depth",
                "readability",
                "boilerplate",
            ],
        )
        for item in payload["dimensions"]:
            self.assertIn("score", item)
            self.assertIn("threshold", item)
            self.assertIn("reading", item)
            self.assertTrue(item["passed"], item)
        self.assertGreaterEqual(payload["overall"]["score"], 80.0)
        self.assertEqual(payload["overall"]["threshold"], 80.0)
        self.assertEqual(payload["thresholds"]["consistency_violations_max"], 0)
        self.assertTrue(payload["report_path"].endswith("clean-proxy-report.json"))
        self.assertTrue(all(gate["ok"] for gate in payload["offline_gates"].values()))
        self.assertTrue(payload["offline_gates"]["reader_view"]["available"])
        _code2, again = self._proxy()
        self.assertEqual(payload["dimensions"], again["dimensions"])
        self.assertEqual(payload["overall"], again["overall"])

    def test_report_writer_creates_the_declared_report_file(self) -> None:
        out = os.path.join(self.tmp.name, "proxy-report.json")
        code, text = _fixture.run_inproc(self.root, "core/proxy_report.py", "--out", out, "--json")
        self.assertEqual(code, 0, text[-500:])
        self.assertTrue(os.path.isfile(out))
        with open(out, encoding="utf-8") as handle:
            payload = json.load(handle)
        self.assertEqual(payload["report_path"], out)
        self.assertTrue(payload["passed"])
        self.assertEqual(len(payload["dimensions"]), 7)

    def test_report_writer_creates_missing_parent_directories(self) -> None:
        out = os.path.join(self.tmp.name, "missing", "nested", "proxy-report.json")
        code, text = _fixture.run_inproc(self.root, "core/proxy_report.py", "--out", out, "--json")
        self.assertEqual(code, 0, text[-500:])
        self.assertTrue(os.path.isfile(out))

    def test_defects_fail_proxy_and_name_missing_items(self) -> None:
        with open(
            os.path.join(self.root, "data", "manuscript", "ch1-test.md"),
            "a",
            encoding="utf-8",
        ) as handle:
            handle.write("\n机制 `Commit`（`tx.go:144`）记录 46 条可解析路径。\n")
        with open(
            os.path.join(self.root, "data", "manuscript", "ch2-test.md"),
            "a",
            encoding="utf-8",
        ) as handle:
            handle.write("\n机制 `Commit`（`tx.go:144`）记录 48 条可解析路径。\n")
        _write(
            os.path.join(self.root, "dist", "test-book.md"),
            "# 测试之书\n\n<!-- generated:paths -->\n正文。\n",
        )
        code, payload = self._proxy()
        self.assertEqual(code, 1)
        self.assertFalse(payload["passed"])
        self.assertFalse(payload["offline_gates"]["book_consistency"]["ok"])
        self.assertFalse(payload["offline_gates"]["reader_view"]["ok"])
        self.assertIn("path-count-conflict", payload["violation_codes"])
        joined = "\n".join(payload["missing"])
        self.assertIn("book_consistency", joined)
        self.assertIn("reader_view", joined)

    def test_missing_merged_document_is_not_a_clean_reader_view(self) -> None:
        os.remove(os.path.join(self.root, "dist", "test-book.md"))
        code, payload = self._proxy()
        self.assertEqual(code, 1)
        gate = payload["offline_gates"]["reader_view"]
        self.assertFalse(gate["ok"])
        self.assertFalse(gate["available"])
        joined = "\n".join(payload["missing"])
        self.assertIn("reader_view", joined)
        self.assertIn("unavailable", joined)

    def test_paid_gate_refuses_first_run_until_clean_and_round_two_needs_clean_prior(self) -> None:
        self._make_clean()
        with open(
            os.path.join(self.root, "data", "manuscript", "ch1-test.md"),
            "a",
            encoding="utf-8",
        ) as handle:
            handle.write("\n`NewMain` 是 `NewMain` 的公开入口。\n")
        code, out = _fixture.run_inproc(self.root, "audit/paid_gate.py", "--json")
        self.assertEqual(code, 1, out)
        refused = json.loads(out)
        self.assertFalse(refused["allowed"])
        self.assertTrue(refused["missing"])

        self._make_clean()
        code, out = _fixture.run_inproc(self.root, "audit/paid_gate.py", "--json")
        self.assertEqual(code, 0, out)
        allowed = json.loads(out)
        self.assertTrue(allowed["allowed"])
        self.assertIn("report_path", allowed["proxy"])

        code, out = _fixture.run_inproc(self.root, "audit/paid_gate.py", "--round", "2", "--json")
        self.assertEqual(code, 1, out)
        self.assertIn("prior", "\n".join(json.loads(out)["missing"]))

        prior_path = os.path.join(self.tmp.name, "prior.json")
        good_prior = {
            "outcome": "ok",
            "failures": [],
            "gates": {"book_consistency": {"ok": True}},
            "metrics": {
                "longform": {"counts": {"errors": 0, "rejected_drafts": 0}},
                "quality": {"problems": []},
            },
        }
        _write(prior_path, json.dumps(good_prior))
        code, out = _fixture.run_inproc(
            self.root,
            "audit/paid_gate.py",
            "--round",
            "2",
            "--prior",
            prior_path,
            "--json",
        )
        self.assertEqual(code, 0, out)
        self.assertTrue(json.loads(out)["allowed"])

        bad_prior = {
            "outcome": "failed",
            "failures": [{"gate": "book_consistency"}],
            "gates": {"book_consistency": {"ok": False}},
            "metrics": {
                "longform": {"counts": {"errors": 1, "rejected_drafts": 2}},
                "quality": {"problems": ["chapter_ladder: missing"]},
            },
        }
        _write(prior_path, json.dumps(bad_prior))
        code, out = _fixture.run_inproc(
            self.root,
            "audit/paid_gate.py",
            "--round",
            "2",
            "--prior",
            prior_path,
            "--json",
        )
        self.assertEqual(code, 1, out)
        missing = "\n".join(json.loads(out)["missing"])
        self.assertIn("rejected drafts", missing)
        self.assertIn("longform errors", missing)
        self.assertIn("failed gates", missing)

        rejected_prior = json.loads(json.dumps(good_prior))
        rejected_prior["metrics"]["llm"] = {"rejected": 2}
        _write(prior_path, json.dumps(rejected_prior))
        code, out = _fixture.run_inproc(
            self.root, "audit/paid_gate.py", "--round", "2", "--prior", prior_path, "--json"
        )
        self.assertEqual(code, 1, out)
        self.assertIn("llm contract rejections", "\n".join(json.loads(out)["missing"]))

        review_only = json.loads(json.dumps(good_prior))
        review_only["metrics"]["llm"] = {"rejected": 3, "rejected_drafts": 0, "rejected_reviews": 3}
        _write(prior_path, json.dumps(review_only))
        code, out = _fixture.run_inproc(
            self.root, "audit/paid_gate.py", "--round", "2", "--prior", prior_path, "--json"
        )
        self.assertEqual(code, 0, out)
        one_fallback = json.loads(json.dumps(good_prior))
        one_fallback["metrics"]["llm"] = {"rejected": 2, "rejected_drafts": 1, "rejected_reviews": 1}
        _write(prior_path, json.dumps(one_fallback))
        code, out = _fixture.run_inproc(
            self.root, "audit/paid_gate.py", "--round", "2", "--prior", prior_path, "--json"
        )
        self.assertEqual(code, 0, out)
        draft_reject = json.loads(json.dumps(good_prior))
        draft_reject["metrics"]["llm"] = {"rejected": 3, "rejected_drafts": 2, "rejected_reviews": 1}
        _write(prior_path, json.dumps(draft_reject))
        code, out = _fixture.run_inproc(
            self.root, "audit/paid_gate.py", "--round", "2", "--prior", prior_path, "--json"
        )
        self.assertEqual(code, 1, out)

    def test_book_benchmark_refuses_paid_llm_generation_when_offline_gate_fails(self) -> None:
        with open(
            os.path.join(self.root, "data", "manuscript", "ch1-test.md"),
            "a",
            encoding="utf-8",
        ) as handle:
            handle.write("\n`NewMain` 是 `NewMain` 的公开入口。\n")
        out = os.path.join(self.tmp.name, "unused.json")
        code, text = _fixture.run_inproc(
            self.root,
            "core/book_benchmark.py",
            "--book",
            self.root,
            "--generate",
            "llm",
            "--allow-write",
            "--out",
            out,
        )
        self.assertEqual(code, 2, text[-500:])
        self.assertIn("refused by offline gate", text)
        self.assertNotIn("Traceback", text)
        self.assertFalse(os.path.exists(out))
        usage = os.path.join(self.root, "data", "state", "llm-usage.jsonl")
        self.assertFalse(os.path.exists(usage))


if __name__ == "__main__":
    unittest.main()
