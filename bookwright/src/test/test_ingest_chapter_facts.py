#!/usr/bin/env python3
"""Chapter unit roster: one canonical set drives tables, counts, index and glossary."""

from __future__ import annotations

import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

from ingest import (  # noqa: E402
    api_sections,
    chapter_facts,
    chapter_map,
    chapter_model,
    map_tables,
    outline,
)


def _unit(name: str, kind: str, lines: int, *, public: bool = True) -> dict:
    return {
        "name": name,
        "kind": kind,
        "lines": lines,
        "public": public,
        "summary": f"{name} summary",
        "public_methods": 1 if public else 0,
        "rel": f"pkg/{name}.java",
        "line": 10,
        "api": ["run"] if public else [],
        "api_lines": {"run": 10} if public else {},
    }


def _package(types: int = 10, constants: int = 1) -> dict:
    classes = [_unit(f"Type{index:02d}", "type", 100 - index) for index in range(types)]
    classes += [_unit(f"Const{index:02d}", "const", 2) for index in range(constants)]
    return {
        "lines": 400,
        "files": len(classes),
        "summary": "pkg",
        "depends_on": {},
        "paths": [],
        "failures": [],
        "invariants": [],
        "rationales": [],
        "classes": classes,
    }


class ChapterFactsTest(unittest.TestCase):
    def test_outline_keeps_full_roster_beside_the_compact_key_classes(self):
        resolved, missing = outline._resolve_chapter(["pkg"], {"pkg": _package()})
        self.assertEqual(missing, [])
        entry = resolved["pkg"]
        self.assertEqual(len(entry["key_classes"]), 8)
        self.assertEqual(len(entry["chapter_units"]), 11)

    def test_roster_prefers_chapter_units_and_reports_total_counts(self):
        entry = {
            "lines": 400,
            "files": 11,
            "key_classes": [_unit("Type00", "type", 100)],
            "chapter_units": _package()["classes"],
        }
        facts = chapter_facts.package_facts(entry, limit=6)
        self.assertEqual(facts["counts"]["types"], 10)
        self.assertEqual(facts["counts"]["constants"], 1)
        self.assertEqual(facts["counts"]["all"], 11)
        self.assertEqual(len(facts["shown"]), 6)
        self.assertEqual(len(facts["remainder"]), 5)

    def test_map_tables_counts_and_api_classification_share_the_roster(self):
        entry = {
            "lines": 400,
            "files": 11,
            "key_classes": [_unit("Type00", "type", 100)],
            "chapter_units": _package()["classes"],
        }
        selections = map_tables.select_packages([("pkg", entry)], max_classes=6, max_rows=20)
        _pkg, _info, shown, types, functions, constants, remainder, counts = selections[0]
        self.assertEqual(len(shown), 6)
        self.assertEqual(len(remainder), 5)
        self.assertEqual((counts["types"], counts["functions"], counts["constants"]), (10, 0, 1))
        rows = api_sections._classification_rows([("pkg", entry)])
        self.assertEqual(rows, [["`pkg`", "10", "0", "1", "11"]])

    def test_type_block_names_units_hidden_by_the_display_cap(self):
        entry = {
            "lines": 400,
            "files": 11,
            "key_classes": [_unit("Type00", "type", 100)],
            "chapter_units": _package()["classes"],
        }

        class Mod:
            MAX_TABLE_ROWS = 20

            @staticmethod
            def _generation() -> dict:
                return {"max_classes_per_package": 6}

            @staticmethod
            def _gen(key, lines):
                return list(lines)

            @staticmethod
            def _table(headers, body):
                return ["| " + " | ".join(headers) + " |"]

        selections = map_tables.select_packages([("pkg", entry)], max_classes=6, max_rows=20)
        text = "\n".join(chapter_map._type_blocks(5, 7, selections, Mod))
        for name in ("Type06", "Type09", "Const00"):
            self.assertIn(name, text)
        self.assertIn("共记录 11 个单元", text)


class ChapterModelTest(unittest.TestCase):
    def test_model_counts_file_groups_and_public_entries_share_one_source(self):
        package = _package()
        package["api_surface"] = [{"unit": "Type00", "api": "run", "rel": "pkg/Type00.java"}]
        model = chapter_model.build_chapter_model(
            {"pkg": package}, chapter_file="ch1.md", title="示例"
        )
        self.assertEqual(model["counts"]["all_units"], 11)
        self.assertEqual(model["counts"]["core_units"], 10)
        self.assertEqual(model["counts"]["constants"], 1)
        self.assertEqual(model["counts"]["public_entries"], 1)
        self.assertEqual(model["main_unit"]["name"], "Type00")
        grouped = sum(row["units"] for row in model["files"])
        self.assertEqual(grouped, model["counts"]["all_units"])
        self.assertEqual(sum(row["public_entries"] for row in model["files"]), 1)

    def test_file_detail_and_summary_count_public_entries_from_the_shared_surface(self):
        tx = {
            **_unit("Tx", "type", 80),
            "rel": "pkg/tx.go",
            "api": ["Commit", "Rollback", "Check"],
            "api_lines": {"Commit": 10, "Rollback": 40, "Check": 60},
            "public_methods": 3,
        }
        stats = {
            **_unit("TxStats", "type", 15),
            "rel": "pkg/tx.go",
            "api": ["Add"],
            "api_lines": {"Add": 90},
        }
        txid = {
            **_unit("txid", "type", 1, public=False),
            "rel": "pkg/tx.go",
        }
        package = {
            "lines": 100,
            "files": 1,
            "file_lines": {"pkg/tx.go": 100},
            "classes": [tx, stats, txid],
            "api_surface": [
                {"unit": "Tx", "api": "Commit", "rel": "pkg/tx.go"},
                {"unit": "Tx", "api": "Commit", "rel": "pkg/tx.go"},
                {"unit": "Tx", "api": "Rollback", "rel": "pkg/tx.go"},
                {"unit": "TxStats", "api": "Add", "rel": "pkg/tx.go"},
            ],
        }
        model = chapter_model.build_chapter_model({"bolt": package})
        group = model["files"][0]
        self.assertEqual(group["label"], "tx.go")
        self.assertEqual(group["public_entries"], 3)
        self.assertIn("2 个公开单元（Tx 2、TxStats 1）+ 1 个包内类型 txid", group["summary"])
        self.assertIn("文件 100 行", group["summary"])
        self.assertIn("公开入口合计 3 个", group["summary"])
        self.assertEqual(
            [(item["name"], item["public_entries"]) for item in group["items"]],
            [("Tx", 2), ("TxStats", 1), ("txid", 0)],
        )
        self.assertIn("2 公开入口", group["items"][0]["detail"])
        self.assertEqual(model["counts"]["public_entries"], group["public_entries"])
        self.assertEqual(model["main_unit"]["public_entries"], 2)

    def test_fallback_file_summary_equals_displayed_unit_entries(self):
        package = _package(types=2, constants=1)
        model = chapter_model.build_chapter_model({"pkg": package})
        const_group = next(row for row in model["files"] if row["label"] == "Const00.java")
        self.assertEqual(const_group["items"][0]["public_entries"], 1)
        self.assertEqual(const_group["public_entries"], 1)
        self.assertIn("公开入口合计 1 个", const_group["summary"])
        self.assertIn("文件 ", const_group["summary"])
        self.assertIn("1 公开入口", const_group["items"][0]["detail"])
        self.assertEqual(model["counts"]["public_entries"], 3)
        self.assertEqual(sum(row["public_entries"] for row in model["files"]), 3)

    def test_model_is_json_serializable(self):
        import json

        model = chapter_model.build_chapter_model({"pkg": _package()})
        self.assertEqual(json.loads(json.dumps(model))["counts"]["all_units"], 11)


if __name__ == "__main__":
    unittest.main()
