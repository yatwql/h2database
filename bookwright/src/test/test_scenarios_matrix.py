#!/usr/bin/env python3
"""Scenario matrix: the same pipeline under combinations of inputs.

unittest has no markers, so each dimension is a subTest with labelled kwargs —
a failure names the exact combination (`newline='crlf' chapter_layout='single'`).
"""

from __future__ import annotations

import itertools
import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("scenario:matrix", "layer:infra", "tier:fast")

_fixture.ensure_tools_path()

from ingest import languages  # noqa: E402

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


class ScenarioMatrixTest(unittest.TestCase):
    """newline × chapter layout × style strictness, all four combinations."""

    def build(self, newline: str, layout: str, style: str) -> str:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        extra = {}
        if layout == "single":
            extra["data/book/book.toml"] = (
                _fixture.BOOK_TOML.replace('"ch2-test.md",\n', "")
                .replace('"ch2-test.md" = ["核心模块"]\n', "")
                .replace('"ch2-test.md" = [2]\n', "")
                .replace('"ch2-test.md" = ["org.example.core"]\n', "")
                .replace('"ch2-test.md" = ["第2章 测试章节"]\n', "")
            )
        root = _fixture.build_book(tmp.name, extra=extra)
        if newline == "crlf":
            for name in ("cover.md", "ch1-test.md", "ch2-test.md"):
                path = os.path.join(root, "data", "manuscript", name)
                if not os.path.isfile(path):
                    continue
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
                with open(path, "w", encoding="utf-8", newline="\r\n") as fh:
                    fh.write(text)
        if style == "strict":
            path = os.path.join(root, "data", "config", "style.json")
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            data.setdefault("captions", {}).setdefault("presets", {})["strict"] = {
                "min_chars": 20,
                "max_chars": 24,
                "fail_at": 0,
            }
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False)
        return root

    def test_build_pipeline_under_every_combination(self):
        for newline, layout, style in itertools.product(
            ("lf", "crlf"), ("two-chapter", "single"), ("normal", "strict")
        ):
            with self.subTest(newline=newline, layout=layout, style=style):
                root = self.build(newline, layout, style)
                code, out = _fixture.run_inproc(root, "merge.py")
                self.assertEqual(code, 0, out[-400:])
                merged = os.path.join(root, "dist", "test-book.md")
                self.assertTrue(os.path.isfile(merged))
                with open(merged, "rb") as fh:
                    raw = fh.read()
                self.assertIn("# 第1章".encode(), raw)
                # read as bytes: text mode translates the very line ending under test, so
                # a CRLF that leaked into the merged document could never be seen there
                self.assertNotIn(b"\r\n", raw, "the merged document kept a CRLF")
                sample = os.path.join(root, "data", "manuscript", "ch1-test.md")
                with open(sample, "rb") as fh:
                    chapter = fh.read()
                if newline == "crlf":
                    # the arm only proves anything if the source really was CRLF
                    self.assertIn(b"\r\n", chapter, "the crlf arm wrote no CRLF")
                else:
                    self.assertNotIn(b"\r", chapter, "the lf arm wrote a CRLF")

    def test_structure_gate_is_scenario_stable(self):
        for newline, layout in itertools.product(("lf", "crlf"), ("two-chapter", "single")):
            with self.subTest(newline=newline, layout=layout):
                root = self.build(newline, layout, "normal")
                code, out = _fixture.run_inproc(root, "structure.py")
                self.assertEqual(code, 1, out[-400:])
                self.assertIn("FAIL:", out)
                self.assertNotIn("Traceback", out)


class LanguageMatrixTest(unittest.TestCase):
    """digest → outline runs for every analysed language, not just Java."""

    def configure(self, root: str, language: str, fixture: str) -> None:
        path = os.path.join(root, "data", "config", "base.json")
        with open(path, encoding="utf-8") as fh:
            base = json.load(fh)
        base["sources"]["src_main"] = os.path.join(FIXTURES, fixture)
        base["sources"]["languages"] = [language]
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(base, fh, ensure_ascii=False, indent=2)

    def _registered_cases(self):
        """(language, fixture dir name, a package key from its golden) from the registry."""
        cases = []
        for language in sorted(languages.ANALYZERS):
            fixture = f"mini-{language}"
            golden = os.path.join(FIXTURES, "golden", f"{language}-inventory.json")
            with open(golden, encoding="utf-8") as fh:
                packages = json.load(fh)["packages"]
            package = max(packages, key=lambda key: (len(packages[key]["classes"]), key))
            cases.append((language, fixture, package))
        return cases

    def test_each_language_fixture_digests(self):
        for language, fixture, package in self._registered_cases():
            with self.subTest(language=language):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                root = _fixture.build_book(tmp.name)
                self.configure(root, language, fixture)
                code, out = _fixture.run_inproc(root, "digest.py")
                self.assertEqual(code, 0, out[-400:])
                with open(
                    os.path.join(root, "data", "state", "source-inventory.json"), encoding="utf-8"
                ) as fh:
                    inventory = json.load(fh)
                # the two assertions below depend on the parameter: a loop that ignored
                # it would digest the same tree three times and still pass
                self.assertEqual(inventory["languages"], [language])
                self.assertIn(package, inventory["packages"])


if __name__ == "__main__":
    unittest.main()
