#!/usr/bin/env python3
"""Versioned template sync for existing books: conservative merge, dry run, force."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


def _digest_tree(root: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for base, _dirs, names in os.walk(root):
        for name in sorted(names):
            path = os.path.join(base, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            found[rel] = _fixture.digest(path)
    return found


class TemplateSyncBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.sync = _fixture.load_module(self.root, "template_sync", sub="core")

    def path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    def read_json(self, path: str) -> dict:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)

    def write_json(self, path: str, payload: dict) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

    def make_outdated(self) -> dict:
        """Mutate the fixture book into an older book with book-specific values."""
        base_path = self.path("data", "config", "base.json")
        base = self.read_json(base_path)
        base["sources"]["src_main"] = "../custom/src"
        base["paths"] = {"snapshots": "custom/snapshots"}
        base["logging"] = {"level": "DEBUG"}
        base["toolchain"]["pdf_shrink"] = False
        base["toolchain"].pop("code_share_max_pct", None)
        base["toolchain"]["book_extra"] = "keep"
        self.write_json(base_path, base)

        style_path = self.path("data", "config", "style.json")
        style = self.read_json(style_path)
        style["thresholds"]["exercises_min_per_chapter"] = 0
        style["thresholds"]["custom_knob"] = 7
        style["style_rules"] = {"terminology": [["A", "B"]], "custom_rule": True}
        style.pop("prose", None)
        style["limits"] = {"sources": {"limit": 500, "warn": 300}}
        self.write_json(style_path, style)

        templates_path = self.path("data", "templates", "templates.toml")
        with open(templates_path, "w", encoding="utf-8") as fh:
            fh.write(
                '# book template comment\nmap_intro = "自定义开场白"\n'
                'types_intro = "自定义类型说明"\n'
            )
        language_path = self.path("data", "language", "zh.json")
        language = self.read_json(language_path)
        language["sections"]["summary"] = "自定义小结"
        language["terms"]["custom_term"] = "保留"
        self.write_json(language_path, language)

        baselines_dir = self.path("data", "baselines")
        os.makedirs(baselines_dir, exist_ok=True)
        with open(os.path.join(baselines_dir, "captions.json"), "w", encoding="utf-8") as fh:
            json.dump({"schema": 1, "accepted": ["book-owned"], "custom": True}, fh)

        book_path = self.path("data", "book", "book.toml")
        with open(book_path, "a", encoding="utf-8") as fh:
            fh.write("\n[toolchain]\n# keep this comment\nbook_vocabulary = []\n")
        return {"book": book_path, "base": base_path, "style": style_path}


class TemplateSyncTest(TemplateSyncBase):
    def test_outdated_book_gets_defaults_and_preserves_book_values(self):
        paths = self.make_outdated()
        before_book = _fixture.digest(paths["book"])
        before_chapter = _fixture.digest(self.path("data", "manuscript", "ch1-test.md"))
        summary = self.sync.sync_book(self.root)

        self.assertTrue(summary["outdated"])
        self.assertFalse(summary["up_to_date"])
        self.assertEqual(summary["template_version"]["before"], 0)
        self.assertEqual(summary["template_version"]["after"], self.sync.TEMPLATE_VERSION)
        self.assertTrue(summary["template_version"]["updated"])
        self.assertIn("data/config/base.json", summary["written"])
        self.assertIn("data/book/book.toml", summary["written"])

        base = self.read_json(paths["base"])
        self.assertIn("code_share_max_pct", base["toolchain"])
        self.assertEqual(base["toolchain"]["pdf_shrink"], False)
        self.assertEqual(base["toolchain"]["coverage_fail_under"], 0)
        self.assertEqual(base["toolchain"]["book_extra"], "keep")
        self.assertEqual(base["sources"]["src_main"], "../custom/src")
        self.assertEqual(base["paths"]["snapshots"], "custom/snapshots")
        self.assertEqual(base["paths"]["books"], "books")
        self.assertEqual(base["logging"]["level"], "DEBUG")
        self.assertEqual(base["logging"]["retention_days"], 14)
        self.assertIn("package_prefix", base["sources"])
        self.assertEqual(base["sources"]["package_prefix"], "org.h2")
        self.assertIn("toolchain.coverage_fail_under", summary["changed_defaults"]["base"])

        style = self.read_json(paths["style"])
        self.assertEqual(style["thresholds"]["exercises_min_per_chapter"], 0)
        self.assertEqual(style["thresholds"]["custom_knob"], 7)
        self.assertIn("exercises_min_total", style["thresholds"])
        self.assertEqual(style["style_rules"]["terminology"], [["A", "B"]])
        self.assertTrue(style["style_rules"]["custom_rule"])
        self.assertEqual(style["limits"]["sources"], {"limit": 500, "warn": 300})
        self.assertIn("prose", style)
        self.assertIn("evidence", style)
        self.assertIn("thresholds.exercises_min_per_chapter", summary["changed_defaults"]["style"])

        with open(self.path("data", "templates", "templates.toml"), encoding="utf-8") as fh:
            template_text = fh.read()
        templates = tomllib.loads(template_text)
        self.assertEqual(templates["map_intro"], "自定义开场白")
        self.assertIn("api_intro", templates)
        self.assertIn("tokens", templates)
        self.assertIn("goals_package", templates)
        self.assertIn("# book template comment", template_text)
        self.assertIn("map_intro", summary["changed_defaults"]["templates"])

        language = self.read_json(self.path("data", "language", "zh.json"))
        self.assertEqual(language["sections"]["summary"], "自定义小结")
        self.assertEqual(language["terms"]["custom_term"], "保留")
        self.assertIn("pitfalls", language["sections"])
        self.assertIn("punctuation", language)
        self.assertIn("sections.summary", summary["changed_defaults"]["language"])

        created = {os.path.basename(name) for name in summary["additions"]["baselines"]}
        manifest = self.sync._load_baseline_manifest()
        expected = {seed["file"] for seed in manifest["seeds"]} - {"captions.json"}
        self.assertEqual(created, expected)
        for seed in manifest["seeds"]:
            self.assertTrue(os.path.isfile(self.path("data", "baselines", seed["file"])))
        captions = self.read_json(self.path("data", "baselines", "captions.json"))
        self.assertEqual(captions, {"schema": 1, "accepted": ["book-owned"], "custom": True})

        with open(paths["book"], encoding="utf-8") as fh:
            book_text = fh.read()
        book = tomllib.loads(book_text)
        self.assertEqual(book["toolchain"]["template_version"], self.sync.TEMPLATE_VERSION)
        self.assertEqual(book["toolchain"]["book_vocabulary"], [])
        self.assertIn("# keep this comment", book_text)
        self.assertIn('root = "../h2/src/main"', book_text)
        self.assertIn("ch1-test.md", book["chapters"]["files"])
        self.assertNotEqual(before_book, _fixture.digest(paths["book"]))
        self.assertEqual(
            before_chapter, _fixture.digest(self.path("data", "manuscript", "ch1-test.md"))
        )

    def test_sync_adds_the_architecture_overview_prompt_and_depth_default(self):
        self.make_outdated()
        self.sync.sync_book(self.root)
        templates = tomllib.loads(
            open(self.path("data", "templates", "templates.toml"), encoding="utf-8").read()
        )
        for key in (
            "overview_intro",
            "overview_architecture_intro",
            "overview_data_model_intro",
            "overview_flow_intro",
            "flows_intro",
            "tradeoffs_intro",
        ):
            self.assertIn(key, templates)
        language = self.read_json(self.path("data", "language", "zh.json"))
        self.assertIn("architecture", language["prompts"])
        self.assertIn("flows", language["prompts"])
        self.assertIn("tradeoffs", language["prompts"])
        self.assertIn("字数按任务契约", language["prompts"]["section"])
        self.assertNotIn("300-1200", language["prompts"]["section"])
        style = self.read_json(self.path("data", "config", "style.json"))
        self.assertEqual(style["generation"]["max_walkthrough_units"], 6)
        self.assertEqual(style["generation"]["max_flow_paths"], 8)
        self.assertEqual(style["generation"]["max_classes_per_package"], 4)
        self.assertEqual(self.sync.TEMPLATE_VERSION, 12)
        self.assertIn("包间依赖或文件间协作方向", templates["architecture_intro"])

    def test_second_sync_is_a_no_op(self):
        self.make_outdated()
        self.sync.sync_book(self.root)
        first = _digest_tree(self.root)
        second = self.sync.sync_book(self.root)
        self.assertFalse(second["outdated"])
        self.assertTrue(second["up_to_date"])
        self.assertEqual(second["changes"], [])
        self.assertEqual(second["written"], [])
        self.assertEqual(first, _digest_tree(self.root))

    def test_check_and_dry_run_write_nothing(self):
        self.make_outdated()
        before = _digest_tree(self.root)
        check = self.sync.sync_book(self.root, check=True)
        self.assertTrue(check["dry_run"])
        self.assertTrue(check["outdated"])
        self.assertEqual(check["written"], [])
        self.assertEqual(before, _digest_tree(self.root))

        code, out = _fixture.run_inproc(self.root, "core/template_sync.py", "--check", "--json")
        self.assertEqual(code, 1, out[-300:])
        payload = json.loads(out)
        self.assertTrue(payload["dry_run"])
        self.assertTrue(payload["outdated"])
        self.assertEqual(before, _digest_tree(self.root))

        code, out = _fixture.run_inproc(self.root, "core/template_sync.py", "--dry-run")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("dry-run", out)
        self.assertIn("status: outdated", out)
        self.assertEqual(before, _digest_tree(self.root))

        self.sync.sync_book(self.root)
        code, out = _fixture.run_inproc(self.root, "core/template_sync.py", "--check")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("up to date", out)

    def test_force_overwrites_default_managed_keys_without_deleting_book_data(self):
        self.make_outdated()
        self.sync.sync_book(self.root)
        templates_path = self.path("data", "templates", "templates.toml")
        languages_path = self.path("data", "language", "zh.json")
        templates = tomllib.loads(open(templates_path, encoding="utf-8").read())
        templates["map_intro"] = "should be overwritten"
        templates["book_only"] = "keep this"
        with open(templates_path, "w", encoding="utf-8") as fh:
            fh.write(self.sync._render_toml(templates))
        language = self.read_json(languages_path)
        language["sections"]["summary"] = "should be overwritten"
        language["book_extra"] = "keep"
        self.write_json(languages_path, language)
        base_before = self.read_json(self.path("data", "config", "base.json"))
        style_before = self.read_json(self.path("data", "config", "style.json"))
        baseline_before = self.read_json(self.path("data", "baselines", "captions.json"))
        book_before = open(self.path("data", "book", "book.toml"), encoding="utf-8").read()
        chapter_before = _fixture.digest(self.path("data", "manuscript", "ch2-test.md"))

        summary = self.sync.sync_book(self.root, force=True)
        self.assertTrue(summary["force"])
        self.assertIn("map_intro", summary["overwritten"]["templates"])
        self.assertIn("sections.summary", summary["overwritten"]["language"])
        default_templates = tomllib.loads(
            open(self.sync._config.default_path("templates.toml"), encoding="utf-8").read()
        )
        default_language = self.read_json(self.sync._config.default_path("language", "zh.json"))
        merged_templates = tomllib.loads(open(templates_path, encoding="utf-8").read())
        self.assertEqual(merged_templates["map_intro"], default_templates["map_intro"])
        self.assertEqual(merged_templates["book_only"], "keep this")
        merged_language = self.read_json(languages_path)
        self.assertEqual(
            merged_language["sections"]["summary"], default_language["sections"]["summary"]
        )
        self.assertEqual(merged_language["book_extra"], "keep")
        self.assertEqual(self.read_json(self.path("data", "config", "base.json")), base_before)
        self.assertEqual(self.read_json(self.path("data", "config", "style.json")), style_before)
        self.assertEqual(
            self.read_json(self.path("data", "baselines", "captions.json")), baseline_before
        )
        self.assertEqual(
            open(self.path("data", "book", "book.toml"), encoding="utf-8").read(), book_before
        )
        self.assertEqual(
            chapter_before, _fixture.digest(self.path("data", "manuscript", "ch2-test.md"))
        )

    def test_missing_config_files_are_seeded_from_packaged_defaults(self):
        for rel in (
            ("data", "config", "base.json"),
            ("data", "config", "style.json"),
            ("data", "templates", "templates.toml"),
            ("data", "language", "zh.json"),
        ):
            os.remove(self.path(*rel))
        summary = self.sync.sync_book(self.root)
        self.assertTrue(summary["outdated"])
        self.assertIn("data/config/base.json", summary["additions"]["files"])
        self.assertIn("data/config/style.json", summary["additions"]["files"])
        self.assertIn("data/templates/templates.toml", summary["additions"]["files"])
        self.assertIn("data/language/zh.json", summary["additions"]["files"])
        base = self.read_json(self.path("data", "config", "base.json"))
        self.assertIn("suffixes", base["sources"])
        style = self.read_json(self.path("data", "config", "style.json"))
        self.assertIn("prose", style)
        self.assertIn(
            "api_intro",
            tomllib.loads(
                open(self.path("data", "templates", "templates.toml"), encoding="utf-8").read()
            ),
        )
        self.assertIn("sections", self.read_json(self.path("data", "language", "zh.json")))

    def test_malformed_config_errors_without_writing(self):
        self.make_outdated()
        base_path = self.path("data", "config", "base.json")
        with open(base_path, "w", encoding="utf-8") as fh:
            fh.write("{broken")
        corrupted = _digest_tree(self.root)
        with self.assertRaises(self.sync.TemplateSyncError) as caught:
            self.sync.sync_book(self.root)
        self.assertIn("invalid JSON", str(caught.exception))
        self.assertEqual(corrupted, _digest_tree(self.root))
        with open(self.path("data", "book", "book.toml"), encoding="utf-8") as fh:
            self.assertNotIn("template_version", fh.read())

    def test_malformed_templates_or_book_refuse_cleanly(self):
        for rel, text, needle in (
            ("data/templates/templates.toml", "not = [valid\n", "invalid TOML"),
            ("data/config/style.json", "{bad", "invalid JSON"),
            ("data/book/book.toml", "[book\ntitle = 1\n", "invalid TOML"),
        ):
            with self.subTest(rel=rel):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                root = _fixture.build_book(tmp.name)
                with open(os.path.join(root, *rel.split("/")), "w", encoding="utf-8") as fh:
                    fh.write(text)
                before = _digest_tree(root)
                sync = _fixture.load_module(root, "template_sync", sub="core")
                with self.assertRaises(sync.TemplateSyncError) as caught:
                    sync.sync_book(root)
                self.assertIn(needle, str(caught.exception))
                self.assertEqual(before, _digest_tree(root))

    def test_a_non_book_directory_is_refused(self):
        empty = os.path.join(self.tmp.name, "empty")
        os.makedirs(empty)
        with self.assertRaises(self.sync.TemplateSyncError) as caught:
            self.sync.sync_book(empty)
        self.assertIn("not a book", str(caught.exception))

    def test_module_cli_reports_error_json(self):
        broken = os.path.join(self.tmp.name, "broken-book")
        _fixture.build_book(broken)
        with open(
            os.path.join(broken, "data", "config", "style.json"), "w", encoding="utf-8"
        ) as fh:
            fh.write("{bad")
        code, out = _fixture.run_inproc(broken, "core/template_sync.py", "--json")
        self.assertEqual(code, 2)
        self.assertIn("invalid JSON", json.loads(out)["error"])


class LegacyDeepDiveSyncTest(TemplateSyncBase):
    def test_old_deep_dive_fixed_section_ref_migrates_to_role_ref(self):
        templates_path = self.path("data", "templates", "templates.toml")
        with open(templates_path, "w", encoding="utf-8") as fh:
            fh.write(
                'map_intro = "自定义开场白"\n'
                'types_intro = "自定义类型说明"\n'
                'deep_dive = ["- 入口坐标见 §{num}.3（第{num}章）。"]\n'
            )
        self.sync.sync_book(self.root)
        with open(templates_path, encoding="utf-8") as fh:
            templates = tomllib.loads(fh.read())
        line = templates["deep_dive"][0]
        self.assertIn("{api_ref}", line)
        self.assertNotIn("§{num}.3", line)


class ContainerLayoutSyncTest(TemplateSyncBase):
    def test_container_book_syncs_into_meta_dirs_and_shared_language_dir(self):
        tree = os.path.join(self.tmp.name, "tree")
        os.makedirs(os.path.join(tree, "data", "config"))
        os.makedirs(os.path.join(tree, "data", "language"))
        os.makedirs(os.path.join(tree, "docs"))
        target = os.path.join(tree, "data", "books", "sample-book")
        os.makedirs(os.path.join(target, "meta"))
        with open(os.path.join(target, "meta", "book.toml"), "w", encoding="utf-8") as fh:
            fh.write(
                '[book]\ntitle = "Sample"\n[paths]\nmanuscript = "manuscript"\n'
                'docs = "../../../docs"\nbook = "meta"\ntemplates = "meta/templates"\n'
                'baselines = "baselines"\ndist = "dist"\n'
            )
        sync = _fixture.load_module(target, "template_sync", sub="core")
        summary = sync.sync_book(target)
        self.assertIn("meta/config/base.json", summary["written"])
        self.assertIn("meta/config/style.json", summary["written"])
        self.assertIn("meta/templates/templates.toml", summary["written"])
        self.assertIn("data/language/zh.json", summary["written"])
        self.assertTrue(os.path.isfile(os.path.join(target, "meta", "config", "base.json")))
        self.assertTrue(os.path.isfile(os.path.join(target, "meta", "config", "style.json")))
        self.assertTrue(os.path.isfile(os.path.join(target, "meta", "templates", "templates.toml")))
        self.assertTrue(os.path.isfile(os.path.join(tree, "data", "language", "zh.json")))
        self.assertTrue(os.path.isfile(os.path.join(target, "baselines", "captions.json")))
        with open(os.path.join(target, "meta", "book.toml"), encoding="utf-8") as fh:
            book = tomllib.loads(fh.read())
        self.assertEqual(book["toolchain"]["template_version"], sync.TEMPLATE_VERSION)


class TemplateSyncScaffoldTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.scaffold = _fixture.load_module(self.root, "scaffold")
        self.target = os.path.join(self.tmp.name, "fresh-book")
        self.scaffold.scaffold(self.target, "新书", "zh", False)

    def test_new_book_records_current_template_version(self):
        sync = _fixture.load_module(self.target, "template_sync", sub="core")
        with open(os.path.join(self.target, "data", "book", "book.toml"), encoding="utf-8") as fh:
            book = tomllib.loads(fh.read())
        self.assertEqual(book["toolchain"]["template_version"], sync.TEMPLATE_VERSION)
        self.assertGreaterEqual(sync.TEMPLATE_VERSION, 1)

    def test_new_book_passes_config_style_baselines_and_crossrefs(self):
        code, out = _fixture.run_inproc(self.target, "audit/config_schema.py")
        self.assertEqual(code, 0, out[-500:])
        code, out = _fixture.run_inproc(self.target, "audit/style_schema.py")
        self.assertEqual(code, 0, out[-500:])
        code, out = _fixture.run_inproc(self.target, "manuscript/baselines.py", "--check")
        self.assertEqual(code, 0, out[-500:])
        code, out = _fixture.run_inproc(self.target, "audit/crossrefs.py")
        self.assertEqual(code, 0, out[-500:])


class TemplateSyncActionTest(TemplateSyncBase):
    def test_action_dispatch_passes_force_and_returns_summary(self):
        self.make_outdated()
        actions = _fixture.load_module(self.root, "actions")
        with mock.patch.object(
            actions.template_sync, "action", return_value=(0, "summary\n")
        ) as handler:
            code, text = actions.run("sync-templates", force=True)
        self.assertEqual((code, text), (0, "summary\n"))
        self.assertTrue(handler.call_args.kwargs.get("force"))
        self.assertFalse(handler.call_args.kwargs.get("check"))

    def test_action_runs_against_the_selected_book(self):
        self.make_outdated()
        actions = _fixture.load_module(self.root, "actions")
        code, text = actions.run("sync-templates", book=self.root)
        self.assertEqual(code, 0, text[-500:])
        self.assertIn("template_version", text)
        with open(self.path("data", "book", "book.toml"), encoding="utf-8") as fh:
            book = tomllib.loads(fh.read())
        self.assertEqual(book["toolchain"]["template_version"], self.sync.TEMPLATE_VERSION)

    def test_action_reports_sync_error_as_code_two(self):
        actions = _fixture.load_module(self.root, "actions")
        error = actions.template_sync.TemplateSyncError("bad config")
        with mock.patch.object(actions.template_sync, "sync_book", side_effect=error):
            code, text = actions.run("sync-templates")
        self.assertEqual(code, 2)
        self.assertIn("error: bad config", text)

    def test_cli_reports_malformed_config_as_code_two(self):
        broken = os.path.join(self.tmp.name, "broken-book")
        _fixture.build_book(broken)
        with open(
            os.path.join(broken, "data", "config", "style.json"), "w", encoding="utf-8"
        ) as fh:
            fh.write("{bad")
        cli = _fixture.load_module(broken, "cli")
        buffer = io.StringIO()
        with redirect_stderr(buffer):
            code = cli.main(["sync-templates", "--book", broken])
        self.assertEqual(code, 2)
        self.assertIn("invalid JSON", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
