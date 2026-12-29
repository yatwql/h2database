#!/usr/bin/env python3
"""Golden lock and contract checks for every language analyzer's inventory.

Each fixture tree has its whole inventory stored under
``fixtures/golden/<lang>-inventory.json``; an adapter change that alters any
package, unit, dependency, failure, invariant or call row must update that file
in the same change, so a refactor cannot silently change another language's
output. ``java-rules`` is the Java fixture that carries throws, asserts, rule
comments and a cross-class call, so the Java golden locks the three fact kinds
the other languages are being prepared to extract.

The remaining checks hold the inventory *shape* steady across languages: totals,
required fields, row schemas, coordinate paths, line bounds, determinism and the
boundary between adapters (no adapter parses another language's files).
"""

from __future__ import annotations

import ast
import importlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

TAGS = ("layer:ingest", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
sys.path.insert(0, os.path.join(TOOLS_DIR, "lib"))

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures")
GOLDEN = os.path.join(FIXTURES, "golden")
LANGS_DIR = os.path.join(TOOLS_DIR, "ingest", "languages")

languages = importlib.import_module("ingest.languages")
_syntax = importlib.import_module("ingest.languages._syntax")
_config = importlib.import_module("lib._config")
UNIT_KEYS = {
    "name",
    "file",
    "rel",
    "lines",
    "public",
    "kind",
    "summary",
    "public_methods",
    "api",
    "api_lines",
}
FAILURE_KEYS = set(_syntax.FAILURE_KEYS)
INVARIANT_KEYS = set(_syntax.INVARIANT_KEYS)
PATH_KEYS = {
    "entry",
    "entry_rel",
    "entry_line",
    "sink",
    "sink_rel",
    "sink_line",
    "hops",
    "steps",
    "broken_at",
}


def _canonical(inventory: dict) -> str:
    return json.dumps(inventory, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def _cases() -> list[tuple[str, str, str, str]]:
    """(golden name, language, fixture dir, relative fixture dir)."""
    out = []
    for name in sorted(languages.ANALYZERS):
        out.append((name, name, f"mini-{name}", os.path.join(FIXTURES, f"mini-{name}")))
    out.append(("java-rules", "java", "java-rules", os.path.join(FIXTURES, "java-rules")))
    out.append(("java-edge", "java", "java-edge", os.path.join(FIXTURES, "java-edge")))
    out.append(("doc-present", "java", "doc-present", os.path.join(FIXTURES, "doc-present")))
    out.append(("doc-missing", "java", "doc-missing", os.path.join(FIXTURES, "doc-missing")))
    return out


class LanguageInventoryGoldenTest(unittest.TestCase):
    def analyze(self, language: str, directory: str) -> dict:
        # No chdir here: the digest reads no config lazily under a temporary cwd, and
        # the inventory itself is cwd-independent after the path normalization. Pin the
        # package prefix to the fixtures' own namespace so an active book's `[sources]`
        # cannot change the golden output.
        with mock.patch.dict(_config.SOURCES, {"package_prefix": "org.example"}):
            inventory = languages.get(language).analyze(directory)
        inventory.pop("root", None)
        return inventory

    def load_golden(self, name: str) -> dict:
        with open(os.path.join(GOLDEN, f"{name}-inventory.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def test_every_registered_language_has_a_golden(self):
        stored = sorted(
            name[: -len("-inventory.json")]
            for name in os.listdir(GOLDEN)
            if name.endswith("-inventory.json")
        )
        expected = sorted(
            [*languages.ANALYZERS, "java-rules", "java-edge", "doc-present", "doc-missing"]
        )
        self.assertEqual(stored, expected)

    def test_golden_directory_has_only_inventory_files(self):
        self.assertTrue(all(name.endswith(".json") for name in os.listdir(GOLDEN)))

    def test_golden_files_are_canonical_json(self):
        for name in sorted(os.listdir(GOLDEN)):
            with self.subTest(golden=name):
                with open(os.path.join(GOLDEN, name), encoding="utf-8") as fh:
                    text = fh.read()
                self.assertEqual(_canonical(json.loads(text)), text)

    def test_each_analyzer_matches_its_golden_inventory(self):
        for name, language, _label, directory in _cases():
            with self.subTest(golden=name):
                expected = _canonical(self.load_golden(name))
                got = _canonical(self.analyze(language, directory))
                self.assertEqual(
                    got,
                    expected,
                    f"{name} 的 inventory 与 golden 不一致：改了输出就在同一改动里重记 "
                    f"fixtures/golden/{name}-inventory.json",
                )

    def test_java_rules_golden_locks_all_three_fact_kinds(self):
        package = self.load_golden("java-rules")["packages"]["org.example"]
        self.assertTrue(package["failures"], "throw 站点的 golden 不能为空")
        self.assertTrue(package["invariants"], "assert / 规则注释的 golden 不能为空")
        self.assertTrue(package["paths"], "跨类调用链的 golden 不能为空")
        self.assertEqual(package["failures"][0]["type"], "IllegalStateException")
        self.assertNotIn(
            "commented out",
            json.dumps(package["failures"], ensure_ascii=False),
            "注释里的 throw 不得被读成失败站点",
        )
        self.assertTrue(
            any(row["kind"] == "assert" for row in package["invariants"]),
            "assert 必须进 invariants",
        )
        self.assertTrue(
            any(row["kind"] == "comment" for row in package["invariants"]),
            "规则注释必须进 invariants",
        )

    def test_analysis_is_deterministic(self):
        for name, language, _label, directory in _cases():
            with self.subTest(golden=name):
                self.assertEqual(
                    _canonical(self.analyze(language, directory)),
                    _canonical(self.analyze(language, directory)),
                )

    def test_inventory_does_not_depend_on_the_passed_path_form(self):
        for name, language, _label, directory in _cases():
            with self.subTest(golden=name):
                relative = os.path.relpath(directory, os.getcwd())
                self.assertEqual(
                    _canonical(self.analyze(language, directory)),
                    _canonical(self.analyze(language, relative)),
                )

    def test_no_absolute_paths_leak_into_inventories(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                text = _canonical(self.load_golden(name))
                self.assertNotIn(FIXTURES, text)
                self.assertNotIn("/home/", text)
                self.assertNotIn(":\\", text)

    def test_totals_match_package_sums(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                inventory = self.load_golden(name)
                packages = inventory["packages"].values()
                totals = inventory["totals"]
                self.assertEqual(totals["packages"], len(inventory["packages"]))
                self.assertEqual(totals["files"], sum(p["files"] for p in packages))
                self.assertEqual(totals["lines"], sum(p["lines"] for p in packages))

    def test_units_have_required_fields(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for unit in package["classes"]:
                        self.assertTrue(
                            UNIT_KEYS <= set(unit), f"{name}: 单元缺字段 {UNIT_KEYS - set(unit)}"
                        )

    def test_failure_rows_carry_the_documented_keys(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for row in package["failures"]:
                        self.assertEqual(set(row), FAILURE_KEYS)
                        self.assertIn(row["mode"], _syntax.FAILURE_MODES)

    def test_invariant_rows_carry_the_documented_keys(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for row in package["invariants"]:
                        self.assertEqual(set(row), INVARIANT_KEYS)
                        self.assertIn(row["kind"], _syntax.INVARIANT_KINDS)

    def test_call_paths_carry_the_documented_keys(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for row in package["paths"]:
                        self.assertEqual(set(row), PATH_KEYS)

    def test_every_language_records_all_fact_lists(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for key in ("failures", "invariants", "paths"):
                        self.assertIsInstance(package[key], list)

    def test_coordinate_paths_are_relative_and_normalized(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for row in [*package["failures"], *package["invariants"], *package["paths"]]:
                        for key in ("rel", "entry_rel", "sink_rel"):
                            value = row.get(key)
                            if not value:
                                continue
                            self.assertFalse(os.path.isabs(value), f"{name}: {value}")
                            self.assertNotIn("\\", value)
                            self.assertNotIn("..", value.split("/"))

    def test_line_numbers_are_within_their_files(self):
        for name, _language, _label, directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for row in [*package["failures"], *package["invariants"], *package["paths"]]:
                        for rel_key, line_key in (("rel", "line"), ("entry_rel", "entry_line")):
                            rel = row.get(rel_key)
                            if not rel:
                                continue
                            target = os.path.join(directory, rel)
                            with open(target, encoding="utf-8") as fh:
                                count = fh.read().count("\n") + 1
                            self.assertLessEqual(row[line_key], count, f"{name}: {rel}")

    def test_adapters_do_not_import_each_other(self):
        for language in languages.ANALYZERS:
            path = os.path.join(LANGS_DIR, f"{language}.py")
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules = [node.module]
                else:
                    continue
                for module in modules:
                    internal = module.rsplit(".", 1)[-1].startswith("_")
                    self.assertFalse(
                        module.startswith("ingest.languages.")
                        and module != f"ingest.languages.{language}"
                        and not internal,
                        f"{language}.py 跨语言复用了解析: {module}",
                    )

    def test_suffixes_agree_with_base_config(self):
        base_path = os.path.join(TOOLS_DIR, "..", "..", "data", "config", "base.json")
        with open(base_path, encoding="utf-8") as fh:
            declared = json.load(fh)["sources"]["suffixes"]
        for language, analyzer in sorted(languages.ANALYZERS.items()):
            with self.subTest(language=language):
                self.assertIn(language, declared)
                self.assertIn(declared[language], analyzer.suffixes)

    def test_no_suffix_is_claimed_by_two_languages(self):
        owners: dict[str, str] = {}
        for language, analyzer in sorted(languages.ANALYZERS.items()):
            for suffix in analyzer.suffixes:
                self.assertNotIn(
                    suffix, owners, f"{suffix} 同时被 {owners.get(suffix)} 与 {language} 认领"
                )
                owners[suffix] = language

    def test_every_fixture_directory_is_covered_by_a_golden(self):
        known = {case[2] for case in _cases()}
        for name in sorted(os.listdir(FIXTURES)):
            if name == "golden":
                continue
            self.assertIn(name, known, f"夹具 {name} 没有对应的黄金锁")

    def test_golden_metadata_matches_its_language(self):
        for name, language, _label, _directory in _cases():
            with self.subTest(golden=name):
                golden = self.load_golden(name)
                self.assertEqual(golden["language"], language)
                self.assertEqual(set(golden["totals"]), {"packages", "files", "lines"})
                if golden["packages"]:
                    self.assertTrue(
                        any(package["classes"] for package in golden["packages"].values()),
                        f"{name}: 非空夹具应有至少一个单元",
                    )

    def test_package_paths_are_relative_and_normalized(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    value = package["path"]
                    self.assertFalse(os.path.isabs(value), f"{name}: {value}")
                    self.assertNotIn("\\", value)
                    self.assertNotIn("..", value.split("/"))

    def test_unit_paths_and_line_bounds_are_consistent(self):
        for name, _language, _label, directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for unit in package["classes"]:
                        self.assertFalse(os.path.isabs(unit["rel"]), f"{name}: {unit['rel']}")
                        self.assertNotIn("\\", unit["rel"])
                        target = os.path.join(directory, unit["rel"])
                        self.assertTrue(os.path.isfile(target), f"{name}: {unit['rel']}")
                        with open(target, encoding="utf-8") as fh:
                            count = fh.read().count("\n") + 1
                        self.assertGreater(unit["lines"], 0)
                        self.assertLessEqual(unit["lines"], count, f"{name}: {unit['rel']}")

    def test_dependency_counts_are_positive_integers(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for target, count in package["depends_on"].items():
                        self.assertIsInstance(target, str)
                        self.assertIsInstance(count, int)
                        self.assertGreater(count, 0)

    def test_public_api_never_exceeds_the_public_method_count(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for unit in package["classes"]:
                        self.assertLessEqual(len(unit["api"]), unit["public_methods"])

    def test_a_relative_fixture_path_digests_the_same_as_an_absolute_one(self):
        for name, language, _label, directory in _cases():
            with self.subTest(golden=name):
                relative = os.path.relpath(directory, os.getcwd())
                self.assertEqual(
                    _canonical(self.analyze(language, relative)),
                    _canonical(self.load_golden(name)),
                )

    def test_units_carry_valid_kinds_and_unique_names(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    names = [unit["name"] for unit in package["classes"]]
                    self.assertEqual(len(names), len(set(names)), f"{name}: 单元名重复")
                    for unit in package["classes"]:
                        self.assertIsInstance(unit["public"], bool)
                        self.assertIsInstance(unit["kind"], str)
                        self.assertTrue(unit["kind"])
                        self.assertIsInstance(unit["summary"], str)

    def test_unit_api_lines_are_public_and_alpha_sorted(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for unit in package["classes"]:
                        self.assertEqual(unit["api"], sorted(set(unit["api"])))
                        self.assertLessEqual(
                            set(unit["api_lines"]), set(unit["api"]), f"{name}: {unit['name']}"
                        )

    def test_rows_are_in_source_order(self):
        for name, _language, _label, _directory in _cases():
            with self.subTest(golden=name):
                for package in self.load_golden(name)["packages"].values():
                    for field in ("failures", "invariants"):
                        by_file: dict[str, list[int]] = {}
                        for row in package[field]:
                            by_file.setdefault(row["rel"], []).append(row["line"])
                        for rel, lines in by_file.items():
                            self.assertEqual(lines, sorted(lines), f"{name}: {field} 在 {rel} 乱序")
                    paths = package["paths"]
                    self.assertEqual(
                        paths,
                        sorted(
                            paths, key=lambda row: (-row["hops"], row["entry"], row["entry_line"])
                        ),
                        f"{name}: paths 排序不稳定",
                    )

    def test_each_language_records_its_own_fact_kinds(self):
        expected_failures = {
            "c": "error",
            "go": "panic",
            "java-rules": "throw",
            "java-edge": "throw",
            "kotlin": "throw",
            "python": "raise",
            "rust": "panic",
        }
        expected_paths = {"c", "java-edge", "java-rules", "kotlin", "python", "rust"}
        for case in sorted({case[0] for case in _cases()}):
            if case not in expected_failures:
                continue
            with self.subTest(case=case):
                golden = self.load_golden(case)
                failures = [r for p in golden["packages"].values() for r in p["failures"]]
                invariants = [r for p in golden["packages"].values() for r in p["invariants"]]
                paths = [r for p in golden["packages"].values() for r in p["paths"]]
                self.assertTrue(failures, f"{case}: 应有失败事实")
                self.assertIn(expected_failures[case], {row["mode"] for row in failures})
                self.assertTrue(invariants, f"{case}: 应有不变量事实")
                self.assertIn("comment", {row["kind"] for row in invariants})
                self.assertEqual(bool(paths), case in expected_paths, f"{case}: paths 有无不符")

    def test_all_analyzers_expose_the_same_top_level_keys(self):
        key_sets = {}
        for name, language, _label, directory in _cases():
            with self.subTest(golden=name):
                keys = set(self.analyze(language, directory))
                self.assertIn("invariant_words", keys, f"{name}: 缺 invariant_words")
                key_sets.setdefault(frozenset(keys), []).append(name)
        self.assertEqual(len(key_sets), 1, f"各语言顶层键不一致: {key_sets}")

    def test_totals_match_the_files_and_lines_on_disk(self):
        for name, language, _label, directory in _cases():
            with self.subTest(golden=name):
                suffixes = languages.get(language).suffixes
                files = 0
                lines = 0
                for dirpath, _dirs, names in os.walk(directory):
                    for filename in names:
                        if filename.endswith(suffixes):
                            files += 1
                            with open(os.path.join(dirpath, filename), encoding="utf-8") as fh:
                                lines += max(1, len(fh.read().splitlines()))
                totals = self.load_golden(name)["totals"]
                self.assertEqual(totals["files"], files, name)
                self.assertEqual(totals["lines"], lines, name)

    def test_an_empty_source_file_digests_without_raising(self):
        for language, analyzer_cls in sorted(languages.ANALYZERS.items()):
            with self.subTest(language=language):
                analyzer = languages.get(language)
                scratch = tempfile.TemporaryDirectory()
                self.addCleanup(scratch.cleanup)
                suffix = analyzer_cls.suffixes[0]
                with open(os.path.join(scratch.name, f"empty{suffix}"), "w", encoding="utf-8"):
                    pass
                inventory = analyzer.analyze(scratch.name)
                self.assertEqual(inventory["totals"]["files"], 1)
                self.assertEqual(inventory["totals"]["lines"], 1)

    def test_crlf_and_lf_files_report_the_same_line_count(self):
        for language, analyzer_cls in sorted(languages.ANALYZERS.items()):
            with self.subTest(language=language):
                analyzer = languages.get(language)
                counts = []
                for newline in ("\n", "\r\n"):
                    scratch = tempfile.TemporaryDirectory()
                    self.addCleanup(scratch.cleanup)
                    path = os.path.join(scratch.name, f"f{analyzer_cls.suffixes[0]}")
                    with open(path, "w", encoding="utf-8", newline="") as fh:
                        fh.write(newline.join(["first", "second", "third"]))
                    inventory = analyzer.analyze(scratch.name)
                    counts.append(inventory["totals"]["lines"])
                self.assertEqual(counts[0], counts[1], language)

    def test_an_empty_tree_digests_to_zero_totals(self):
        # A scratch directory outside the fixtures tree: no fixture is read or written.
        empty_dir = os.path.join(HERE, "..", "__empty_tree__")
        os.makedirs(empty_dir, exist_ok=True)
        self.addCleanup(os.rmdir, empty_dir)
        for language in sorted(languages.ANALYZERS):
            with self.subTest(language=language):
                inventory = languages.get(language).analyze(empty_dir)
                self.assertEqual(inventory["totals"], {"packages": 0, "files": 0, "lines": 0})
                self.assertEqual(inventory["packages"], {})


if __name__ == "__main__":
    unittest.main()
