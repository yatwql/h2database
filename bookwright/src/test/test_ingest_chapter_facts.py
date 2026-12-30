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

    def test_model_is_json_serializable(self):
        import json

        model = chapter_model.build_chapter_model({"pkg": _package()})
        self.assertEqual(json.loads(json.dumps(model))["counts"]["all_units"], 11)


if __name__ == "__main__":
    unittest.main()
