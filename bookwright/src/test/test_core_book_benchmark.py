#!/usr/bin/env python3
"""Book-quality benchmark protocol: metrics, exit codes, gaps and graceful degradation."""

from __future__ import annotations

import json
import os
import tempfile
import types
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

GATE_NAMES = {
    "crossrefs",
    "figure_facts",
    "diagrams",
    "placeholders",
    "baselines",
    "config_schema",
    "style_schema",
    "book_score",
    "source_coverage",
    "source_refs",
    "book_consistency",
    "longform_rounds",
}


def _write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


class BookBenchmarkTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(_fixture.drop_stale_book_env)
        self.root = _fixture.build_book(os.path.join(self.tmp.name, "fixture"))

    def _run(self, root: str, *args: str) -> tuple[int, str, dict]:
        out = os.path.join(self.tmp.name, f"report-{len(os.listdir(self.tmp.name))}.json")
        code, text = _fixture.run_inproc(
            root, "core/book_benchmark.py", "--book", root, "--out", out, *args
        )
        payload: dict = {}
        if os.path.isfile(out):
            with open(out, encoding="utf-8") as handle:
                payload = json.load(handle)
        return code, text, payload

    def _scaffold(self, name: str = "fresh", *, source: bool = True) -> str:
        scaffold = _fixture.load_module(self.root, "scaffold")
        target = os.path.join(self.tmp.name, name)
        scaffold.scaffold(target, "新书", "zh", False)
        if source:
            src = os.path.join(self.tmp.name, "src")
            _write(
                os.path.join(src, "Main.java"),
                "package org.example;\npublic class Main { public void run() {} }\n",
            )
            scaffold.set_source(target, src)
            scaffold.set_languages(target, ["java"])
        return target

    def test_metrics_gates_llm_and_longform_are_collected(self):
        state = os.path.join(self.root, "data", "state")
        _write(
            os.path.join(state, "llm-usage.jsonl"),
            "\n".join(
                json.dumps(row)
                for row in (
                    {
                        "scenario": "chapter-draft",
                        "model": "demo-model",
                        "prompt_tokens": 100,
                        "completion_tokens": 40,
                        "cost": 0.01,
                        "cost_display": 0.07,
                        "display_currency": "CNY",
                    },
                    {
                        "scenario": "summary",
                        "model": "demo-model",
                        "prompt_tokens": 50,
                        "completion_tokens": 10,
                        "cost_display": 0.03,
                        "display_currency": "CNY",
                    },
                )
            )
            + "\n",
        )
        _write(os.path.join(state, "llm-ledger.jsonl"), '{"accepted": true}\n')
        _write(
            os.path.join(state, "longform-report.json"),
            json.dumps(
                {
                    "counts": {
                        "tasks": 2,
                        "calls": 5,
                        "draft_calls": 2,
                        "review_calls": 3,
                        "accepted_drafts": 2,
                        "rejected_drafts": 0,
                        "findings": 3,
                        "errors": 0,
                    },
                    "errors": [],
                }
            ),
        )
        before = _fixture.digest(os.path.join(self.root, "data", "book", "book.toml"))
        code, text, payload = self._run(self.root)
        self.assertEqual(code, 1, text)
        self.assertIn("书质量基准", text)
        self.assertIsNotNone(payload)
        self.assertEqual(payload["outcome"], "failed")
        self.assertEqual(set(payload["gates"]), GATE_NAMES)
        metrics = payload["metrics"]
        self.assertEqual(metrics["chapters"]["declared"], 2)
        self.assertEqual(metrics["chapters"]["present"], 2)
        self.assertEqual(len(metrics["chapters"]["rows"]), 2)
        self.assertEqual(metrics["counts"]["chapters"], 2)
        self.assertEqual(metrics["counts"]["sections"], 8)
        self.assertIn("level2", metrics["counts"])
        self.assertIn("level3", metrics["counts"])
        self.assertIn("fences", metrics["counts"])
        shape = metrics["shape"]
        self.assertEqual(shape["chapters"], 2)
        self.assertGreater(shape["nonblank_per_chapter"], 0)
        self.assertEqual(shape["level2_per_chapter"], round(metrics["counts"]["level2"] / 2, 2))
        self.assertIn("fences_per_chapter", shape)
        self.assertIn("level3_per_chapter", shape)
        self.assertIn("table_rows_per_chapter", shape)
        self.assertEqual(metrics["counts"]["figures"], 2)
        self.assertEqual(metrics["counts"]["tables"], 0)
        self.assertGreater(metrics["lines"]["nonblank"], 0)
        self.assertGreater(metrics["lines"]["average_nonblank_per_chapter"], 0)
        self.assertIn("components", metrics["score"])
        self.assertEqual(metrics["coverage"]["status"], "no-inventory")
        self.assertIsNone(metrics["coverage"]["percent"])
        self.assertEqual(metrics["llm"]["rows"], 2)
        self.assertEqual(metrics["llm"]["ledger_rows"], 1)
        self.assertEqual(metrics["llm"]["tokens"], 200)
        self.assertAlmostEqual(metrics["llm"]["cost"], 0.1, places=6)
        self.assertEqual(metrics["llm"]["currency"], "CNY")
        self.assertEqual(metrics["llm"]["scenarios"], {"chapter-draft": 1, "summary": 1})
        self.assertTrue(metrics["longform"]["available"])
        self.assertEqual(metrics["longform"]["counts"]["findings"], 3)
        self.assertTrue(metrics["quality"]["available"])
        self.assertIn("duplicate_ratio", metrics["quality"]["totals"])
        self.assertIn("long_lines", metrics["quality"]["totals"])
        self.assertIn("avg_sentence_chars", metrics["quality"]["totals"])
        self.assertIn("exercises", metrics["quality"]["totals"])
        self.assertIn("coords", metrics["quality"]["totals"])
        readings = metrics["quality"]["readings"]
        for key in ("readability", "terms", "exercises", "chapter_length", "coords"):
            self.assertIn(key, readings)
        self.assertIn("per_chapter", readings)
        self.assertEqual(
            set(readings["per_chapter"]), {"ch1-test.md", "ch2-test.md"}, readings["per_chapter"]
        )
        self.assertIn("min", readings["terms"])
        self.assertIn("min", readings["exercises"])
        self.assertIn("min", readings["chapter_length"])
        self.assertIn("max", readings["chapter_length"])
        self.assertIn("min", readings["coords"])
        self.assertIn("avg_sentence_chars", readings["readability"])
        quality_problems = metrics["quality"]["problems"]
        self.assertTrue(quality_problems, "the fixture book has no glossary terms")
        for problem in quality_problems:
            self.assertIn(f"quality: {problem}", payload["gaps"])
        self.assertTrue(payload["gates"]["longform_rounds"]["ok"])
        self.assertTrue(payload["gates"]["book_score"]["ok"])
        self.assertGreater(payload["protocol"]["gate_timeout_s"], 0)
        self.assertEqual(
            payload["gates"]["book_score"]["limit_s"], payload["protocol"]["gate_timeout_s"]
        )
        self.assertTrue(payload["protocol"]["package_prefix"])
        self.assertFalse(payload["gates"]["config_schema"]["ok"])
        self.assertIn("config_schema", {item["gate"] for item in payload["failures"]})
        self.assertTrue(any("coverage" in line for line in payload["gaps"]))
        self.assertGreater(payload["runtime"]["gates_s"], 0)
        self.assertEqual(
            before, _fixture.digest(os.path.join(self.root, "data", "book", "book.toml"))
        )

    def test_longform_gate_rejects_zero_accepted_or_zero_review_report(self):
        state = os.path.join(self.root, "data", "state")
        _write(
            os.path.join(state, "longform-report.json"),
            json.dumps(
                {
                    "counts": {
                        "tasks": 6,
                        "calls": 0,
                        "draft_calls": 0,
                        "review_calls": 0,
                        "accepted_drafts": 0,
                        "rejected_drafts": 6,
                        "findings": 0,
                        "errors": 0,
                    },
                    "errors": [],
                }
            ),
        )
        code, text, payload = self._run(self.root)
        self.assertEqual(code, 1, text)
        gate = payload["gates"]["longform_rounds"]
        self.assertFalse(gate["ok"])
        self.assertTrue(gate["available"])
        self.assertIn("accepted=0", gate["summary"])
        self.assertIn("no accepted drafts", gate["summary"])
        self.assertIn("no review calls", gate["summary"])
        self.assertIn("longform_rounds", {item["gate"] for item in payload["failures"]})
        self.assertTrue(any("gate longform_rounds failed" in gap for gap in payload["gaps"]))
        self.assertIn(
            "longform: no model calls; no accepted drafts; no review calls", payload["gaps"]
        )

    def test_llm_metrics_classifies_rejected_draft_rows_and_legacy_entries(self):
        state = os.path.join(self.root, "data", "state")
        _write(
            os.path.join(state, "llm-ledger.jsonl"),
            "\n".join(
                json.dumps(row)
                for row in (
                    {"task": "section", "prompt": "p1", "accepted": False},
                    {"task": "section", "prompt": "p2", "accepted": False, "repair_of": "p1"},
                    {"task": "flows", "prompt": "p3", "accepted": False},
                    {
                        "task": "review_technical",
                        "prompt": "p4",
                        "accepted": False,
                        "kind": "review",
                    },
                    {"task": "section", "prompt": "p5", "accepted": False, "kind": "draft"},
                )
            )
            + "\n",
        )
        _code, _text, payload = self._run(self.root)
        llm = payload["metrics"]["llm"]
        self.assertEqual(llm["ledger_rows"], 5)
        self.assertEqual(llm["rejected"], 5)
        self.assertEqual(llm["rejected_drafts"], 3)
        self.assertEqual(llm["rejected_reviews"], 1)

    def test_clean_scaffold_book_exits_zero_and_is_deterministic(self):
        target = self._scaffold("clean")
        code, first, payload = self._run(target, "--json")
        self.assertEqual(code, 0, first[-800:])
        self.assertEqual(payload["outcome"], "ok")
        self.assertEqual(payload["failures"], [])
        self.assertTrue(
            all(
                gate["ok"] is True or name == "longform_rounds"
                for name, gate in payload["gates"].items()
            )
        )
        self.assertIsNone(payload["gates"]["longform_rounds"]["ok"])
        for name, gate in payload["gates"].items():
            self.assertNotIn("payload_error", gate, name)
        printed = json.loads(first)
        self.assertEqual(printed["metrics"], payload["metrics"])
        self.assertEqual(payload["protocol"]["mode"], "none")
        self.assertEqual(payload["book"]["languages"], ["java"])
        _code2, _second, again = self._run(target)
        self.assertEqual(again["metrics"], payload["metrics"])
        self.assertEqual(again["gates"].keys(), payload["gates"].keys())

    def test_missing_artifacts_and_longform_are_graceful(self):
        for name in ("ch1-test.md", "ch2-test.md"):
            path = os.path.join(self.root, "data", "manuscript", name)
            if os.path.isfile(path):
                os.remove(path)
        code, text, payload = self._run(self.root)
        self.assertEqual(code, 1, text)
        self.assertIsNotNone(payload)
        metrics = payload["metrics"]
        self.assertEqual(metrics["chapters"]["present"], 0)
        self.assertEqual(metrics["chapters"]["missing"], ["ch1-test.md", "ch2-test.md"])
        self.assertEqual(metrics["lines"]["total"], 0)
        self.assertEqual(metrics["lines"]["average_nonblank_per_chapter"], 0.0)
        self.assertEqual(metrics["score"]["status"], "no-manuscript")
        self.assertEqual(metrics["llm"]["rows"], 0)
        self.assertEqual(metrics["llm"]["tokens"], 0)
        self.assertEqual(metrics["llm"]["cost"], 0.0)
        self.assertFalse(metrics["longform"]["available"])
        self.assertIsNone(payload["gates"]["longform_rounds"]["ok"])
        self.assertIn("manuscript", {item["gate"] for item in payload["failures"]})
        self.assertIn("no manuscript chapters present", payload["gaps"][0])

    def test_book_without_source_repo_degrades_gracefully(self):
        target = self._scaffold("no-source", source=False)
        code, text, payload = self._run(target)
        self.assertEqual(code, 1, text)
        self.assertIsNotNone(payload)
        self.assertTrue(payload["metrics"]["chapters"]["present"])
        self.assertIn("figure_facts", {item["gate"] for item in payload["failures"]})
        self.assertTrue(payload["gaps"])
        self.assertNotIn("Traceback", text)

    def test_usage_and_environment_errors_exit_two_without_report(self):
        missing_out = os.path.join(self.tmp.name, "missing.json")
        code, text = _fixture.run_inproc(
            self.root,
            "core/book_benchmark.py",
            "--book",
            os.path.join(self.tmp.name, "does-not-exist"),
            "--out",
            missing_out,
        )
        self.assertEqual(code, 2)
        self.assertIn("error:", text)
        self.assertNotIn("Traceback", text)
        self.assertFalse(os.path.exists(missing_out))
        code, text = _fixture.run_inproc(
            self.root,
            "core/book_benchmark.py",
            "--book",
            self.root,
            "--generate",
            "deterministic",
            "--out",
            missing_out,
        )
        self.assertEqual(code, 2)
        self.assertIn("--allow-write", text)
        code, text = _fixture.run_inproc(self.root, "core/book_benchmark.py", "--scaffold")
        self.assertEqual(code, 2)
        self.assertIn("--source", text)
        code, text = _fixture.run_inproc(
            self.root,
            "core/book_benchmark.py",
            "--scaffold",
            "--source",
            os.path.join(self.tmp.name, "no-such-source"),
            "--work-root",
            os.path.join(self.tmp.name, "books"),
        )
        self.assertEqual(code, 2)
        self.assertIn("source tree not found", text)

    def test_gate_failure_drives_exit_code_and_failure_list(self):
        target = self._scaffold("gate-fail")
        book_toml = os.path.join(target, "data", "book", "book.toml")
        with open(book_toml, encoding="utf-8") as handle:
            text = handle.read()
        _write(book_toml, text.replace("[paths]\n", '[paths]\nunknown_path = "x"\n', 1))
        code, output, payload = self._run(target)
        self.assertEqual(code, 1, output)
        self.assertEqual(payload["outcome"], "failed")
        self.assertFalse(payload["gates"]["config_schema"]["ok"])
        self.assertIn("config_schema", {item["gate"] for item in payload["failures"]})
        self.assertTrue(any("gate config_schema failed" in gap for gap in payload["gaps"]))

    def test_scaffold_work_root_failure_exits_two_without_traceback(self):
        src = os.path.join(self.tmp.name, "blocked-src")
        _write(os.path.join(src, "Main.java"), "class Main {}\n")
        work_root = os.path.join(self.tmp.name, "blocked-root")
        _write(work_root, "not a directory\n")
        code, text = _fixture.run_inproc(
            self.root,
            "core/book_benchmark.py",
            "--scaffold",
            "--source",
            src,
            "--work-root",
            work_root,
        )
        self.assertEqual(code, 2, text)
        self.assertIn("cannot create work root", text)
        self.assertNotIn("Traceback", text)

    def test_scaffold_invalid_target_cleanup_keeps_tool_error(self):
        base_path = os.path.join(self.root, "data", "config", "base.json")
        with open(base_path, encoding="utf-8") as handle:
            base = json.load(handle)
        base.setdefault("paths", {})["books"] = "volumes"
        _write(base_path, json.dumps(base, ensure_ascii=False, indent=2))
        module = _fixture.load_module(self.root, "book_benchmark", sub="core")
        src = os.path.join(self.tmp.name, "cleanup-src")
        _write(os.path.join(src, "Main.java"), "class Main {}\n")
        work_root = os.path.join(self.root, "volumes")
        target = os.path.join(work_root, "broken")
        args = types.SimpleNamespace(
            source=src,
            work_root=work_root,
            slug="broken",
            language="",
            title="",
            package_prefix="",
        )
        with self.assertRaises(module._errors.ToolError) as caught:
            module._scaffold_book(args)
        self.assertEqual(caught.exception.exit_code, 2)
        self.assertIn(f"target {target} is not a book container", caught.exception.message)
        self.assertFalse(os.path.exists(target))

    def test_scaffold_and_deterministic_generation_run_end_to_end(self):
        src = os.path.join(self.tmp.name, "gen-src")
        _write(
            os.path.join(src, "Main.java"),
            "package org.example;\npublic class Main { public void run() {} }\n",
        )
        out = os.path.join(self.tmp.name, "generated.json")
        book_before = _fixture.digest(os.path.join(self.root, "data", "book", "book.toml"))
        code, text = _fixture.run_inproc(
            self.root,
            "core/book_benchmark.py",
            "--scaffold",
            "--source",
            src,
            "--slug",
            "demo",
            "--package-prefix",
            "org.example",
            "--gate-timeout",
            "30",
            "--work-root",
            os.path.join(self.tmp.name, "books"),
            "--generate",
            "deterministic",
            "--out",
            out,
        )
        self.assertIn(code, (0, 1), text)
        self.assertTrue(os.path.isfile(out), text)
        with open(out, encoding="utf-8") as handle:
            payload = json.load(handle)
        steps = [item["step"] for item in payload["protocol"]["preparation"]]
        self.assertEqual(steps, ["scaffold", "analyze-deterministic"])
        self.assertTrue(all(item["ok"] for item in payload["protocol"]["preparation"]))
        self.assertEqual(payload["protocol"]["preparation"][1].get("prose_llm"), "disabled")
        self.assertEqual(payload["metrics"]["llm"]["rows"], 0)
        book = os.path.join(self.tmp.name, "books", "demo", "data", "book", "book.toml")
        with open(book, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("ingest_prose = true", text)
        self.assertIn('package_prefix = "org.example"', text)
        self.assertEqual(payload["protocol"]["package_prefix"], "org.example")
        self.assertEqual(payload["protocol"]["gate_timeout_s"], 30.0)
        self.assertEqual(payload["gates"]["book_score"]["limit_s"], 30.0)
        self.assertEqual(payload["metrics"]["chapters"]["present"], 1)
        self.assertGreater(payload["metrics"]["lines"]["nonblank"], 0)
        quality = payload["metrics"]["quality"]
        self.assertGreaterEqual(quality["totals"]["narrative_ratio"], 0.45)
        self.assertGreaterEqual(quality["totals"]["mechanism_sections"], 4)
        self.assertLessEqual(quality["totals"]["duplicate_ratio"], 5.0)
        self.assertTrue(
            all(
                "duplicate" not in problem and "avg_sentence" not in problem
                for problem in quality.get("problems", [])
            )
        )
        self.assertTrue(payload["gates"]["book_consistency"]["ok"])
        self.assertTrue(payload["gates"]["source_refs"]["ok"])
        self.assertEqual(payload["book"]["languages"], ["java"])
        self.assertEqual(
            book_before, _fixture.digest(os.path.join(self.root, "data", "book", "book.toml"))
        )

    def test_a_json_gate_that_prints_text_is_a_visible_failure(self):
        module = _fixture.load_module(self.root, "book_benchmark", sub="core")
        gate, payload = module._parse_gate("placeholders", ("--json",), 0, "text fallback", "", 0.1)
        self.assertFalse(gate["ok"])
        self.assertIsNone(payload)
        self.assertIn("invalid JSON", gate["payload_error"])
        self.assertIn("invalid JSON", gate["summary"])
        self.assertEqual(gate["findings"], [gate["payload_error"]])

    def test_rebuild_preserves_book_settings(self):
        module = _fixture.load_module(self.root, "book_benchmark", sub="core")
        args = module._parser().parse_args(["--book", self.root, "--rebuild"])
        book_toml = os.path.join(self.root, "data", "book", "book.toml")
        style = os.path.join(self.root, "data", "config", "style.json")
        before = (_fixture.digest(book_toml), _fixture.digest(style))

        def fake_prep(_step, _command, root):
            with open(os.path.join(root, "data", "book", "book.toml"), "w", encoding="utf-8") as fh:
                fh.write("reset")
            with open(os.path.join(root, "data", "config", "style.json"), "w", encoding="utf-8") as fh:
                fh.write("{}")
            os.makedirs(os.path.join(root, "baselines"), exist_ok=True)
            with open(os.path.join(root, "baselines", "stability.json"), "w", encoding="utf-8") as fh:
                fh.write("{}")
            return {"step": "rebuild", "ok": True, "exit_code": 0, "summary": "ok"}

        with mock.patch.object(module, "_prep_step", side_effect=fake_prep):
            module._prepare(args, self.root, [])
        self.assertEqual((_fixture.digest(book_toml), _fixture.digest(style)), before)
        self.assertFalse(os.path.exists(os.path.join(self.root, "baselines", "stability.json")))

    def test_chapter_flag_scopes_preparation_and_validates_the_name(self):
        module = _fixture.load_module(self.root, "book_benchmark", sub="core")
        args = module._parser().parse_args(
            ["--book", self.root, "--chapter", "ch2-test.md", "--generate", "deterministic"]
        )
        captured: list[list[str]] = []

        def fake_prep(step, command, _root):
            captured.append(list(command))
            return {"step": step, "ok": True, "exit_code": 0, "summary": "ok"}

        with mock.patch.object(module, "_prep_step", side_effect=fake_prep):
            module._prepare(args, self.root, [])
        self.assertEqual(len(captured), 1)
        self.assertIn("--chapter", captured[0])
        self.assertIn("ch2-test.md", captured[0])
        out = os.path.join(self.tmp.name, "scoped.json")
        code, text = _fixture.run_inproc(
            self.root,
            "core/book_benchmark.py",
            "--book",
            self.root,
            "--chapter",
            "nope.md",
            "--out",
            out,
        )
        self.assertEqual(code, 2)
        self.assertIn("unknown chapter", text)
        self.assertFalse(os.path.exists(out))
        code, text = _fixture.run_inproc(
            self.root,
            "core/book_benchmark.py",
            "--book",
            self.root,
            "--chapter",
            "ch2-test.md",
            "--out",
            out,
        )
        self.assertIn(code, (0, 1), text)
        with open(out, encoding="utf-8") as handle:
            payload = json.load(handle)
        self.assertEqual(payload["protocol"]["chapter"], "ch2-test.md")

    def test_language_detection_orders_by_file_count(self):
        module = _fixture.load_module(self.root, "book_benchmark", sub="core")
        source = os.path.join(self.tmp.name, "mixed")
        _write(os.path.join(source, "a.py"), "x = 1\n")
        _write(os.path.join(source, "b.go"), "package b\n")
        _write(os.path.join(source, "c.go"), "package c\n")
        self.assertEqual(module.detect_languages(source), ["go", "python"])

    def test_language_detection_ignores_virtualenvs_and_build_copies(self):
        module = _fixture.load_module(self.root, "book_benchmark", sub="core")
        source = os.path.join(self.tmp.name, "mixed-artifacts")
        _write(os.path.join(source, "a.py"), "x = 1\n")
        for index in range(4):
            _write(
                os.path.join(source, ".venv", "lib", f"dep{index}.go"),
                "package dep\n",
            )
        _write(os.path.join(source, "build", "copy.go"), "package copy\n")
        self.assertEqual(module.detect_languages(source), ["python"])


if __name__ == "__main__":
    unittest.main()
