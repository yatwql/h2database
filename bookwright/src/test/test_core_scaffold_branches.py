#!/usr/bin/env python3
"""scaffolding a new book: the refusals, the source line, the book it creates."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


class ScaffoldBranchesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "scaffold")

    def config_file(self, name: str, text: str) -> None:
        with open(os.path.join(self.root, "data", "config", name), "w", encoding="utf-8") as fh:
            fh.write(text)

    def target(self, name: str = "new-book") -> str:
        return os.path.join(self.tmp.name, name)

    def packaged(self, name: str, text: str) -> str:
        """Write a packaged default and return a `default_path` that finds it."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        target = os.path.join(folder.name, *name.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(text)
        return target

    def only_packaged(self, name: str, text: str):
        """A `default_path` that serves one file and the real ones for the rest."""
        broken = self.packaged(name, text)
        real = self.mod._config.default_path

        def resolve(*parts: str) -> str:
            return broken if os.path.join(*parts) == name else real(*parts)

        return mock.patch.object(self.mod._config, "default_path", side_effect=resolve)

    def test_a_broken_packaged_language_pack_is_refused_by_name(self):
        with (
            self.only_packaged("language/zh.json", "{broken"),
            self.assertRaises(SystemExit) as caught,
        ):
            self.mod.scaffold(self.target(), "新书", "zh", False)
        self.assertIn("invalid language pack", str(caught.exception))

    def test_a_broken_packaged_base_config_is_refused_by_name(self):
        with (
            self.only_packaged("base.json", "{broken"),
            self.assertRaises(SystemExit) as caught,
        ):
            self.mod.scaffold(self.target(), "新书", "zh", False)
        self.assertIn("invalid base config", str(caught.exception))

    def test_a_broken_packaged_style_config_is_refused_by_name(self):
        with (
            self.only_packaged("style.json", "{broken"),
            self.assertRaises(SystemExit) as caught,
        ):
            self.mod.scaffold(self.target(), "新书", "zh", False)
        self.assertIn("invalid style config", str(caught.exception))

    def test_an_unreadable_manuscript_directory_is_refused(self):
        with (
            mock.patch.object(self.mod.os, "listdir", side_effect=OSError("denied")),
            self.assertRaises(SystemExit) as caught,
        ):
            self.mod.scaffold(self.target(), "新书", "zh", True)
        self.assertIn("cannot list", str(caught.exception))

    def test_scaffolding_writes_the_five_document_side_files(self):
        created = self.mod.scaffold(self.target(), "新书", "zh", False)
        for rel in (
            "data/book/book.toml",
            "data/templates/templates.toml",
            "data/language/zh.json",
            "data/config/base.json",
            "data/config/style.json",
        ):
            with self.subTest(rel=rel):
                self.assertIn(rel, created)
                self.assertTrue(os.path.isfile(os.path.join(self.target(), rel)))

    def test_the_book_gets_its_own_content_process_note(self):
        """The order a book is edited in belongs to the book, not to the toolchain's docs."""
        created = self.mod.scaffold(self.target(), "新书", "zh", False)
        rel = "data/book/content-process.md"
        self.assertIn(rel, created)
        text = open(os.path.join(self.target(), rel), encoding="utf-8").read()
        self.assertIn("check-content-edit", text)
        self.assertIn("judgement_map", text)

    def test_scaffolding_twice_keeps_the_first_copy(self):
        self.mod.scaffold(self.target(), "新书", "zh", False)
        panic = os.path.join(self.target(), "data", "book", "book.toml")
        with open(panic, encoding="utf-8") as fh:
            before = fh.read()
        created = self.mod.scaffold(self.target(), "另一本书", "zh", False)
        self.assertEqual(created, [])
        with open(panic, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), before)

    def test_a_missing_packaged_language_pack_falls_back_to_the_tree_copy(self):
        tree = os.path.join(self.tmp.name, "pack-tree")
        pack = os.path.join(tree, "data", "language", "zh.json")
        os.makedirs(os.path.dirname(pack), exist_ok=True)
        with open(pack, "w", encoding="utf-8") as fh:
            json.dump({"sections": {"summary": "小结"}}, fh, ensure_ascii=False)
        missing = os.path.join(tree, "packaged", "zh.json")
        with (
            mock.patch.object(self.mod._config, "default_path", return_value=missing),
            mock.patch.object(
                self.mod, "policy_dir", return_value=os.path.join(tree, "data", "config")
            ),
        ):
            produced = self.mod._language_pack("en")
        self.assertEqual(produced["code"], "en")
        self.assertEqual(produced["sections"], {"summary": "小结"})

    def test_a_book_inside_the_container_keeps_its_own_policy_and_templates(self):
        tree = os.path.join(self.tmp.name, "container")
        os.makedirs(os.path.join(tree, "data", "config"))
        target = os.path.join(tree, "data", "books", "new-book")
        rel = self.mod.rel_paths(target)
        self.assertEqual(rel["book"], "meta")
        self.assertEqual(rel["manuscript"], "manuscript")
        self.assertEqual(rel["templates"], os.path.join("meta", "templates"))
        self.assertEqual(rel["config"], os.path.join("meta", "config"))
        self.assertEqual(rel["language"], os.path.join("..", "..", "..", "data", "language"))
        self.assertEqual(rel["docs"], os.path.join("..", "..", "..", "docs"))
        self.assertEqual(rel["library"], "..")

    def test_policy_dir_is_the_directory_holding_the_config_file(self):
        with mock.patch.object(
            self.mod._config, "config_path", return_value="/tree/data/config/base.json"
        ):
            self.assertEqual(self.mod.policy_dir(), "/tree/data/config")

    def test_policy_dir_answers_without_parsing_a_broken_config(self):
        broken = self.mod._config.ConfigError("bad policy")
        with (
            mock.patch.object(self.mod._config, "config_path", side_effect=broken),
            mock.patch.object(self.mod._config, "resolve_book_root", return_value="/tree/books/x"),
            mock.patch.object(self.mod._config, "tree_root_of", return_value="/tree"),
        ):
            self.assertEqual(self.mod.policy_dir(), os.path.join("/tree", "data", "config"))

    def test_template_source_falls_back_to_the_tree_when_packaged_is_absent(self):
        tree = os.path.join(self.tmp.name, "tpl-tree")
        candidate = os.path.join(tree, "data", "templates", "templates.toml")
        os.makedirs(os.path.dirname(candidate), exist_ok=True)
        with open(candidate, "w", encoding="utf-8") as fh:
            fh.write("tree copy")
        missing = os.path.join(tree, "packaged", "templates.toml")
        with (
            mock.patch.object(self.mod._config, "default_path", return_value=missing),
            mock.patch.object(
                self.mod, "policy_dir", return_value=os.path.join(tree, "data", "config")
            ),
        ):
            self.assertEqual(self.mod.template_source(), candidate)

    def test_template_source_returns_the_packaged_path_when_the_tree_has_none(self):
        tree = os.path.join(self.tmp.name, "empty-tpl-tree")
        missing = os.path.join(tree, "packaged", "templates.toml")
        with (
            mock.patch.object(self.mod._config, "default_path", return_value=missing),
            mock.patch.object(
                self.mod, "policy_dir", return_value=os.path.join(tree, "data", "config")
            ),
        ):
            self.assertEqual(self.mod.template_source(), missing)

    def test_an_english_style_with_captions_clears_the_chinese_phrase_lists(self):
        with open(self.mod._config.default_path("style.json"), encoding="utf-8") as fh:
            style = json.load(fh)
        style["captions"] = {
            "leading_verbs": ["甲"],
            "vague_trailing": ["乙"],
            "keep": "值",
        }
        with self.only_packaged("style.json", json.dumps(style, ensure_ascii=False)):
            produced = self.mod.style_for("en")
        self.assertEqual(
            produced["captions"],
            {"leading_verbs": [], "vague_trailing": [], "keep": "值"},
        )

    def test_a_non_table_section_in_the_style_template_is_left_alone(self):
        with open(self.mod._config.default_path("style.json"), encoding="utf-8") as fh:
            style = json.load(fh)
        style["limits"] = "keep-me"
        with self.only_packaged("style.json", json.dumps(style, ensure_ascii=False)):
            produced = self.mod.style_for("zh")
        self.assertEqual(produced["limits"], "keep-me")
        self.assertEqual(produced["thresholds"], {})

    def test_copy_manuscript_copies_the_active_chapters(self):
        target = self.target("copied")
        created = self.mod.scaffold(target, "新书", "zh", True)
        self.assertIn("data/manuscript/ch1-test.md", created)
        self.assertTrue(os.path.isfile(os.path.join(target, "data", "manuscript", "ch1-test.md")))

    def test_with_source_line_appends_the_table_when_the_file_has_none(self):
        text = self.mod._with_source_line(
            '[book]\ntitle = "旧书"\n', "src_main", 'src_main = "src"'
        )
        self.assertTrue(text.endswith('[sources]\nsrc_main = "src"\n'))
        self.assertIn("[book]", text)

    def test_a_book_in_a_repository_finds_the_shared_workflow_directory(self):
        repo = os.path.join(self.tmp.name, "repo")
        book = os.path.join(repo, "books", "sample")
        os.makedirs(os.path.join(repo, ".github", "workflows"))
        expected = os.path.join(repo, ".github", "workflows", "book-sample-content.yml")
        self.assertEqual(self.mod.content_workflow_path(book), expected)

    def test_write_content_workflow_creates_the_book_job_once(self):
        repo = os.path.join(self.tmp.name, "wf-repo")
        os.makedirs(os.path.join(repo, ".github", "workflows"))
        book = os.path.join(repo, "books", "sample")
        path = self.mod.write_content_workflow(book)
        expected = os.path.join(repo, ".github", "workflows", "book-sample-content.yml")
        self.assertEqual(path, expected)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("name: Book content (sample)", text)
        self.assertEqual(self.mod.write_content_workflow(book), "")

    def test_create_book_appends_the_content_workflow_when_the_repo_has_one(self):
        repo = os.path.join(self.tmp.name, "cb-repo")
        os.makedirs(os.path.join(repo, ".github", "workflows"))
        base = os.path.join(repo, "books")
        _root, created = self.mod.create_book("Workflow Book", base_dir=base)
        workflow = os.path.join(repo, ".github", "workflows", "book-workflow-book-content.yml")
        self.assertIn(workflow, created)
        self.assertTrue(os.path.isfile(workflow))

    def test_a_repository_is_recorded_as_repo_and_a_directory_as_src_main(self):
        book = self.target("target")
        self.mod.scaffold(book, "新书", "zh", False)
        self.assertIn("repo =", self.mod.set_source(book, "https://example.com/x.git"))
        self.assertIn("src_main =", self.mod.set_source(book, "h2/src/main"))
        self.assertEqual(self.mod.set_source(book, "   "), "")
        with open(os.path.join(book, "data", "book", "book.toml"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("https://example.com/x.git", text)
        self.assertIn("src_main", text)

    def test_create_book_lays_out_a_book_the_tools_can_read(self):
        base = os.path.join(self.tmp.name, "library")
        root, created = self.mod.create_book("My New Book", "h2/src/main", base_dir=base)
        self.assertTrue(os.path.isdir(root), created)
        self.assertTrue(os.path.isfile(os.path.join(root, "data", "book", "book.toml")))
        self.assertTrue(any("book.toml" in name for name in created))
        with open(os.path.join(root, "data", "book", "book.toml"), encoding="utf-8") as fh:
            book = fh.read()
        self.assertIn('srcref = "srcref"', book)
        self.assertIn('state = "state"', book)
        self.assertIn('cache = "cache"', book)
        self.assertIn('baselines = "baselines"', book)
        for folder in ("baselines", "state", "tmp", "cache", "dist", "srcref"):
            self.assertTrue(os.path.isdir(os.path.join(root, folder)), folder)

    def test_a_book_scaffolded_before_the_toolchain_table_uses_the_tree_default(self):
        """A book with no `[toolchain] book_vocabulary` is not broken: the tree states it."""
        older = self.target("older-book")
        legacy = self.mod.book_toml_template().split("[toolchain]")[0]
        with mock.patch.object(self.mod, "BOOK_TOML_TEMPLATE", legacy):
            self.mod.scaffold(older, "旧书", "zh", False)
        path = os.path.join(older, "data", "config", "base.json")
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        payload["toolchain"] = {**(payload.get("toolchain") or {}), "book_vocabulary": ["旧书词"]}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        with open(os.path.join(older, "data", "book", "book.toml"), encoding="utf-8") as fh:
            self.assertNotIn("book_vocabulary", fh.read())
        self.assertEqual(self.mod._config.Config(older).book_vocabulary, ("旧书词",))

    def test_bad_input_reports_plainly_and_leaves_no_half_book(self):
        base = os.path.join(self.tmp.name, "library")
        with self.assertRaises(ValueError) as caught:
            self.mod.create_book("bad\udcff", base_dir=base)
        self.assertIn("无法识别", str(caught.exception))
        self.assertFalse(os.path.exists(os.path.join(base, "bad-udcff")))
        existing = os.path.join(base, "taken")
        os.makedirs(existing)
        with self.assertRaises(ValueError) as caught:
            self.mod.create_book("taken", base_dir=base)
        self.assertIn("目录已存在", str(caught.exception))

    def test_the_entry_point_creates_a_book_and_says_what_is_next(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main([self.target("cli-book"), "--title", "命令行新书"])
        out = buffer.getvalue()
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("created", out)
        self.assertIn("bookctl analyze", out)

    def test_the_entry_point_reports_a_directory_that_already_holds_a_book(self):
        target = self.target("twice")
        self.mod.main([target])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main([target])
        self.assertEqual(code, 0)
        self.assertIn("nothing created", buffer.getvalue())

    def test_an_english_style_without_captions_gains_none(self):
        """The packaged style is the starting point now, so patch that, not the book."""
        with open(self.mod._config.default_path("style.json"), encoding="utf-8") as fh:
            style = json.load(fh)
        style.pop("captions", None)
        with self.only_packaged("style.json", json.dumps(style, ensure_ascii=False)):
            produced = self.mod.style_for("en")
        self.assertNotIn("captions", produced)
        self.assertEqual(produced["style_rules"]["terminology"], [])

    def test_a_book_created_without_a_source_records_none(self):
        base = os.path.join(self.tmp.name, "bare-library")
        root, created = self.mod.create_book("Bare Book", base_dir=base)
        self.assertFalse([name for name in created if "=" in name], created)
        with open(os.path.join(root, "data", "book", "book.toml"), encoding="utf-8") as fh:
            self.assertIn('src_main = ""', fh.read())

    def test_the_script_entry_point_scaffolds_a_book(self):
        target = self.target("script-book")
        code, out = _fixture.run_inproc(self.root, "scaffold.py", target, "--title", "脚本新书")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("created", out)
        self.assertTrue(os.path.isfile(os.path.join(target, "data", "book", "book.toml")))


class BookPickTest(unittest.TestCase):
    """Core book choice: discovery, name resolution and remembered selection."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.choice = _fixture.load_module(self.root, "book_choice")
        self.tree = os.path.join(self.tmp.name, "tree")
        cfg = os.path.join(self.tree, "data", "config")
        os.makedirs(cfg)
        with open(os.path.join(cfg, "base.json"), "w", encoding="utf-8") as fh:
            fh.write('{"paths": {"books": "books"}}')
        for name, title in (("alpha", "Alpha"), ("beta", "Beta")):
            meta = os.path.join(self.tree, "books", name, "meta")
            os.makedirs(meta)
            with open(os.path.join(meta, "book.toml"), "w", encoding="utf-8") as fh:
                fh.write(f'[book]\ntitle = "{title}"\n')

    def test_books_resolve_by_name_title_and_path_and_remember_selection(self):
        roots = [entry["root"] for entry in self.choice.entries(self.tree)]
        self.assertEqual([os.path.basename(r) for r in roots], ["alpha", "beta"])
        self.assertEqual(
            self.choice.resolve("beta", self.tree), os.path.join(self.tree, "books", "beta")
        )
        self.assertEqual(
            self.choice.resolve("Beta", self.tree), os.path.join(self.tree, "books", "beta")
        )
        self.assertEqual(self.choice.resolve(roots[0], self.tree), roots[0])
        self.choice.remember(roots[1], self.tree)
        self.assertEqual(self.choice.active(self.tree), roots[1])
        self.assertEqual(self.choice.missing(self.tree), [])

    def test_missing_is_reported_until_a_book_is_remembered(self):
        self.assertEqual(len(self.choice.missing(self.tree)), 2)
        os.remove(os.path.join(self.tree, "books", "alpha", "meta", "book.toml"))
        self.assertEqual(self.choice.missing(self.tree), [])


class NewBookDefaultsTest(unittest.TestCase):
    """A scaffolded book starts with a cover table and the language pack's prompts."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "scaffold")
        self.book, _created = self.mod.create_book(
            "示例新书", base_dir=os.path.join(self.tmp.name, "library")
        )

    def read(self, *parts: str) -> str:
        with open(os.path.join(self.book, *parts), encoding="utf-8") as fh:
            return fh.read()

    def test_the_cover_carries_the_source_info_table(self):
        cover = self.read("data", "manuscript", "cover.md")
        self.assertIn("## 源代码信息", cover)
        self.assertIn("| 源码版本 | {{source_version}} |", cover)
        self.assertIn("| 源文件数 | {{source_files}} |", cover)

    def test_the_book_names_the_rows_cover_stats_writes(self):
        book = self.read("data", "book", "book.toml")
        self.assertIn("[cover]", book)
        self.assertIn('version_row = "源码版本"', book)
        self.assertIn("[chapters.blurbs]", book)

    def test_no_source_is_recorded_yet_but_the_cover_still_builds(self):
        book = self.read("data", "book", "book.toml")
        self.assertIn("[sources]", book)
        self.assertIn('src_main = ""', book)
        code, out = _fixture.run_inproc(self.book, "manuscript/cover.py")
        self.assertEqual(code, 0, out[-300:])
        # nothing measured yet: the placeholder must survive instead of a zero
        self.assertIn("{{source_version}}", self.read("data", "manuscript", "cover.md"))

    def test_the_llm_prompts_come_from_the_language_pack(self):
        book = self.read("data", "book", "book.toml")
        self.assertNotIn("[llm.prompts]", book)  # unset means "use the pack", by design
        import importlib

        prompt = importlib.import_module("lib._llm_prompts")
        previous = importlib.import_module("lib._config").current()
        previous_root = os.environ.get("BOOK_ROOT")
        try:
            _fixture.refresh_config(self.book)
            text = prompt.render("lead", {"pkgs": 1, "lines": 2, "title": "t"})
            self.assertIn("本章导读", text)
        finally:
            importlib.import_module("lib._config").reset(previous)
            if previous_root is None:
                os.environ.pop("BOOK_ROOT", None)
            else:
                os.environ["BOOK_ROOT"] = previous_root


class DefaultPackageTest(unittest.TestCase):
    """New books come from the consolidated default package, never a specific book."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "scaffold")
        self.defaults = self.mod._config.default_path("")

    def test_new_books_inherit_the_architecture_overview_and_depth_defaults(self):
        target = os.path.join(self.tmp.name, "architecture-defaults")
        self.mod.scaffold(target, "新书", "zh", False)
        with open(os.path.join(target, "data", "book", "book.toml"), encoding="utf-8") as fh:
            book = fh.read()
        self.assertIn("[llm_tasks.tasks.architecture]", book)
        self.assertIn("max_chars = 1200", book)
        self.assertIn("[llm_tasks.tasks.flows]", book)
        self.assertIn("[llm_tasks.tasks.tradeoffs]", book)
        self.assertIn("max_chars = 4000", book)
        with open(os.path.join(target, "data", "config", "style.json"), encoding="utf-8") as fh:
            style = json.load(fh)
        self.assertEqual(style["generation"]["max_classes_per_package"], 6)
        self.assertEqual(style["generation"]["max_walkthrough_units"], 6)
        self.assertEqual(style["generation"]["max_flow_paths"], 8)
        with open(os.path.join(target, "data", "language", "zh.json"), encoding="utf-8") as fh:
            language = json.load(fh)
        self.assertIn("architecture", language["prompts"])
        self.assertIn("flows", language["prompts"])
        self.assertIn("tradeoffs", language["prompts"])
        self.assertIn("字数按任务契约", language["prompts"]["section"])
        self.assertNotIn("300-1200", language["prompts"]["section"])
        self.assertIn("架构叙事", language["prompts"]["plan"])
        with open(
            os.path.join(target, "data", "templates", "templates.toml"), encoding="utf-8"
        ) as fh:
            templates = fh.read()
        for key in (
            "overview_intro",
            "overview_architecture_intro",
            "overview_data_model_intro",
            "overview_flow_intro",
            "flows_intro",
            "tradeoffs_intro",
        ):
            self.assertIn(key, templates)
        self.assertIn("longform_review = true", book)
        self.assertIn("longform_rounds = 1", book)
        self.assertIn("template_version = 12", book)
        self.assertIn("包间依赖或文件间协作方向", templates)

    def test_the_packaged_default_package_is_complete(self):
        for name in (
            "base.json",
            "style.json",
            "templates.toml",
            "book.toml.tmpl",
            "config-schema.json",
            "baselines/manifest.json",
            "language/zh.json",
        ):
            with self.subTest(name=name):
                self.assertTrue(os.path.isfile(os.path.join(self.defaults, name)))
        with open(os.path.join(self.defaults, "book.toml.tmpl"), encoding="utf-8") as fh:
            template = fh.read()
        self.assertIn("{title}", template)
        self.assertIn("[sources]", template)
        self.assertNotIn('tools = "src/python"', template)

    def test_a_new_book_gets_its_baseline_seeds_without_book_specific_data(self):
        target = os.path.join(self.tmp.name, "seeded")
        created = self.mod.scaffold(target, "新书", "zh", False)
        manifest = self.mod.baseline_manifest()
        self.assertTrue(manifest["seeds"])
        self.assertEqual(manifest["schema"], 1)
        for seed in manifest["seeds"]:
            rel = f"baselines/{seed['file']}"
            self.assertIn(rel, created)
            with open(os.path.join(target, rel), encoding="utf-8") as fh:
                payload = json.load(fh)
            self.assertEqual(payload["schema"], 1)
            self.assertEqual(payload["gate"], seed["gate"])
            self.assertEqual(payload["kind"], seed["kind"])
            self.assertEqual(payload["keyed_by"], seed["keyed_by"])
            for key, value in seed["data"].items():
                self.assertEqual(payload[key], value)
                self.assertIn(payload[key], ({}, [], ""))

    def test_the_seed_manifest_covers_every_required_baseline_file(self):
        import importlib

        baselines = importlib.import_module("manuscript.baselines")
        required = {
            name
            for name in baselines.KNOWN
            if not baselines._is_legacy(name) and name not in baselines.EMPTY_OR_ABSENT
        }
        seed_names = {seed["file"] for seed in self.mod.baseline_seeds()}
        self.assertEqual(required - seed_names, set())

    def test_a_scaffolded_book_passes_the_baselines_check(self):
        target = os.path.join(self.tmp.name, "baselines-clean")
        self.mod.scaffold(target, "新书", "zh", False)
        code, out = _fixture.run_inproc(target, "manuscript/baselines.py", "--check")
        self.assertEqual(code, 0, out[-500:])

    def test_the_book_template_is_read_lazily_not_at_import(self):
        missing = os.path.join(self.tmp.name, "missing-book.tmpl")
        with (
            mock.patch.object(self.mod, "BOOK_TOML_TEMPLATE", None),
            mock.patch.object(self.mod._config, "default_path", return_value=missing),
            self.assertRaises(SystemExit) as caught,
        ):
            self.mod.book_toml_template()
        self.assertIn("cannot read book template", str(caught.exception))

    def test_the_book_template_is_read_from_the_default_package(self):
        target = os.path.join(self.tmp.name, "templated")
        self.mod.scaffold(target, "新书", "zh", False)
        with open(os.path.join(target, "data", "book", "book.toml"), encoding="utf-8") as fh:
            book = fh.read()
        expected = os.path.join(self.defaults, "book.toml.tmpl")
        with open(expected, encoding="utf-8") as fh:
            template = fh.read()
        self.assertIn('title = "新书"', book)
        self.assertIn("[chapters.titles]", book)
        self.assertIn("book_vocabulary = []", template)

    def test_a_broken_baseline_manifest_is_refused_by_name(self):
        with (
            self.only_packaged("baselines/manifest.json", "{broken"),
            self.assertRaises(SystemExit) as caught,
        ):
            self.mod.scaffold(os.path.join(self.tmp.name, "badseed"), "新书", "zh", False)
        self.assertIn("invalid baseline manifest", str(caught.exception))

    def only_packaged(self, name: str, text: str):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        target = os.path.join(folder.name, *name.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(text)
        real = self.mod._config.default_path

        def resolve(*parts: str) -> str:
            return target if os.path.join(*parts) == name else real(*parts)

        return mock.patch.object(self.mod._config, "default_path", side_effect=resolve)

    def test_a_scaffolded_book_passes_the_config_and_style_schema_gates(self):
        target = os.path.join(self.tmp.name, "schema-clean")
        self.mod.scaffold(target, "新书", "zh", False)
        for script in ("audit/config_schema.py", "audit/style_schema.py"):
            code, out = _fixture.run_inproc(target, script)
            self.assertEqual(code, 0, f"{script}: {out[-400:]}")
        # Prove each gate read the scaffolded book, not the tree default: one
        # unregistered key in that book must turn the gate red.
        base_path = os.path.join(target, "data", "config", "base.json")
        with open(base_path, encoding="utf-8") as fh:
            base = json.load(fh)
        base["unregistered_probe"] = True
        with open(base_path, "w", encoding="utf-8") as fh:
            json.dump(base, fh, ensure_ascii=False)
        code, out = _fixture.run_inproc(target, "audit/config_schema.py")
        self.assertEqual(code, 1, out[-400:])
        self.assertIn("unregistered_probe", out)
        base.pop("unregistered_probe")
        with open(base_path, "w", encoding="utf-8") as fh:
            json.dump(base, fh, ensure_ascii=False)
        style_path = os.path.join(target, "data", "config", "style.json")
        with open(style_path, encoding="utf-8") as fh:
            style = json.load(fh)
        style["unregistered_probe"] = True
        with open(style_path, "w", encoding="utf-8") as fh:
            json.dump(style, fh, ensure_ascii=False)
        code, out = _fixture.run_inproc(target, "audit/style_schema.py")
        self.assertEqual(code, 1, out[-400:])
        self.assertIn("unregistered_probe", out)


class StaleBookCleanupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tree = os.path.join(self.tmp.name, "tree")
        os.makedirs(os.path.join(self.tree, ".github", "workflows"))
        self.books = os.path.join(self.tree, "data", "books")
        os.makedirs(self.books)
        import importlib

        self.choice = importlib.import_module("core.book_choice")

    def add_book(self, name: str) -> None:
        meta = os.path.join(self.books, name, "meta")
        os.makedirs(meta, exist_ok=True)
        with open(os.path.join(meta, "book.toml"), "w", encoding="utf-8") as fh:
            fh.write(f'[book]\ntitle = "{name}"\n')

    def test_stale_workflows_are_removed_and_live_ones_kept(self):
        self.add_book("live")
        workflows = os.path.join(self.tree, ".github", "workflows")
        ghost = os.path.join(workflows, "book-ghost-content.yml")
        live = os.path.join(workflows, "book-live-content.yml")
        other = os.path.join(workflows, "bookwright.yml")
        for path in (ghost, live, other):
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("name: x\n")
        notes = self.choice.cleanup_stale(self.tree)
        self.assertFalse(os.path.exists(ghost))
        self.assertTrue(os.path.exists(live))
        self.assertTrue(os.path.exists(other))
        self.assertTrue(any("已删除遗留书级 CI" in note for note in notes))

    def test_stale_active_is_removed_when_several_books_exist(self):
        self.add_book("one")
        self.add_book("two")
        marker = os.path.join(self.books, ".active")
        with open(marker, "w", encoding="utf-8") as fh:
            fh.write("ghost\n")
        notes = self.choice.cleanup_stale(self.tree)
        self.assertFalse(os.path.exists(marker))
        self.assertTrue(any("已移除失效选书记录" in note for note in notes))

    def test_stale_active_is_repaired_when_only_one_book_exists(self):
        self.add_book("only")
        marker = os.path.join(self.books, ".active")
        with open(marker, "w", encoding="utf-8") as fh:
            fh.write("ghost\n")
        notes = self.choice.cleanup_stale(self.tree)
        with open(marker, encoding="utf-8") as fh:
            self.assertEqual(fh.read().strip(), "only")
        self.assertTrue(any("已修正选书记录" in note for note in notes))

    def test_notice_is_written_to_the_supplied_stream(self):
        self.add_book("one")
        marker = os.path.join(self.books, ".active")
        with open(marker, "w", encoding="utf-8") as fh:
            fh.write("ghost\n")
        output = io.StringIO()
        self.choice.cleanup_stale(self.tree, out=output)
        self.assertIn("清理遗留：已修正选书记录", output.getvalue())

    def test_nested_tree_does_not_adopt_the_enclosing_tree_workflows(self):
        outer = os.path.join(self.tmp.name, "outer")
        workflows = os.path.join(outer, ".github", "workflows")
        os.makedirs(workflows)
        os.makedirs(os.path.join(outer, "data", "config"))
        outer_live = os.path.join(workflows, "book-outer-content.yml")
        with open(outer_live, "w", encoding="utf-8") as fh:
            fh.write("name: outer\n")
        nested = os.path.join(outer, "data", "tmp", "isolated")
        meta = os.path.join(nested, "books", "inner", "meta")
        os.makedirs(meta)
        os.makedirs(os.path.join(nested, "data", "config"))
        with open(os.path.join(meta, "book.toml"), "w", encoding="utf-8") as fh:
            fh.write('[book]\ntitle = "inner"\n')
        notes = self.choice.cleanup_stale(nested)
        self.assertTrue(os.path.exists(outer_live))
        self.assertEqual(notes, [])

    def test_a_tree_inside_its_own_repository_uses_the_parent_workflow_dir(self):
        repo = os.path.join(self.tmp.name, "repo")
        workflows = os.path.join(repo, ".github", "workflows")
        os.makedirs(workflows)
        tree = os.path.join(repo, "toolchain")
        os.makedirs(os.path.join(tree, "data", "config"))
        meta = os.path.join(tree, "data", "books", "live", "meta")
        os.makedirs(meta)
        with open(os.path.join(meta, "book.toml"), "w", encoding="utf-8") as fh:
            fh.write('[book]\ntitle = "live"\n')
        live = os.path.join(workflows, "book-live-content.yml")
        ghost = os.path.join(workflows, "book-ghost-content.yml")
        for path in (live, ghost):
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("name: x\n")
        notes = self.choice.cleanup_stale(tree)
        self.assertTrue(os.path.exists(live))
        self.assertFalse(os.path.exists(ghost))
        self.assertTrue(any("已删除遗留书级 CI" in note for note in notes))


if __name__ == "__main__":
    unittest.main()
