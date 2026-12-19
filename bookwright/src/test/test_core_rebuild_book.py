#!/usr/bin/env python3
"""Rebuild the current book from packaged defaults: preserved identity and rollback."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import tomllib
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

REPO = "https://github.com/example/demo.git"
SRC_MAIN = "srcref/example__demo"
LANGUAGES = ["go"]


def _patch_book(root: str, repo: str, src_main: str, languages: list[str], title: str) -> None:
    path = os.path.join(root, "data", "book", "book.toml")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    text = re.sub(r'^title = "[^"]*"', f'title = "{title}"', text, count=1, flags=re.M)
    text = text.replace(
        '[paths]\nmanuscript = "data/manuscript"',
        '[paths]\nmanuscript = "data/manuscript"\nsrcref = "srcref"\nstate = "data/state"',
    )
    lines = ["[sources]"]
    if repo:
        lines.append(f'repo = "{repo}"')
    lines.append(f'src_main = "{src_main}"')
    lines.append(f"languages = {json.dumps(languages)}")
    text = re.sub(
        r"\[sources\]\nroot = \"\.\./h2/src/main\"\n",
        "\n".join(lines) + "\n",
        text,
    )
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _source_config(root: str) -> dict:
    with open(os.path.join(root, "data", "book", "book.toml"), "rb") as fh:
        return tomllib.load(fh)


class RebuildBookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        _patch_book(self.root, REPO, SRC_MAIN, LANGUAGES, "旧书名")
        self.clone = os.path.join(self.root, "srcref", "example__demo")
        os.makedirs(self.clone, exist_ok=True)
        with open(os.path.join(self.clone, "marker.txt"), "w", encoding="utf-8") as fh:
            fh.write("clone-content")
        self.custom = os.path.join(self.root, "custom.txt")
        with open(self.custom, "w", encoding="utf-8") as fh:
            fh.write("stale")
        with open(os.path.join(self.root, "data", "manuscript", "custom.md"), "w") as fh:
            fh.write("stale chapter")
        with open(os.path.join(self.root, "data", "book", "custom.toml"), "w") as fh:
            fh.write("stale config")
        os.makedirs(os.path.join(self.root, "data", "state"), exist_ok=True)
        with open(
            os.path.join(self.root, "data", "state", "source-inventory.json"),
            "w",
            encoding="utf-8",
        ) as fh:
            fh.write("{}")
        self.mod = _fixture.load_module(self.root, "rebuild_book", sub="core")

    def test_refuses_without_force_and_keeps_the_book(self):
        with self.assertRaises(self.mod.RebuildError) as caught:
            self.mod.rebuild_book(self.root)
        self.assertIn("force", str(caught.exception))
        self.assertTrue(os.path.isfile(self.custom))

    def test_rebuild_preserves_identity_sources_languages_and_clone(self):
        summary = self.mod.rebuild_book(self.root, force=True)
        self.assertEqual(summary["title"], "旧书名")
        self.assertEqual(summary["slug"], os.path.basename(self.root))
        self.assertEqual(summary["repo"], REPO)
        self.assertEqual(summary["src_main"], SRC_MAIN)
        self.assertEqual(summary["languages"], LANGUAGES)

        book = _source_config(self.root)
        self.assertEqual(book["book"]["title"], "旧书名")
        self.assertEqual(book["book"]["version"], "0.1")
        self.assertEqual(book["sources"]["repo"], REPO)
        self.assertEqual(book["sources"]["src_main"], SRC_MAIN)
        self.assertEqual(book["sources"]["languages"], LANGUAGES)
        self.assertEqual(book["chapters"]["files"], ["cover.md", "ch1-topic.md"])
        self.assertEqual(
            book["toolchain"]["template_version"],
            self.mod._config.template_version(),
        )
        with open(os.path.join(self.clone, "marker.txt"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "clone-content")

    def test_rebuild_refreshes_config_templates_language_baselines_and_manuscript(self):
        self.mod.rebuild_book(self.root, force=True)
        self.assertFalse(os.path.exists(self.custom))
        self.assertFalse(os.path.exists(os.path.join(self.root, "data", "manuscript", "custom.md")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "data", "book", "custom.toml")))
        self.assertFalse(
            os.path.exists(os.path.join(self.root, "data", "state", "source-inventory.json"))
        )
        self.assertFalse(os.path.exists(os.path.join(self.root, "state", "source-inventory.json")))
        with open(
            os.path.join(self.root, "data", "manuscript", "ch1-topic.md"), encoding="utf-8"
        ) as fh:
            self.assertIn("scaffold:placeholder", fh.read())
        with open(
            os.path.join(self.root, "data", "templates", "templates.toml"), encoding="utf-8"
        ) as fh:
            packaged = open(
                self.mod._config.default_path("templates.toml"), encoding="utf-8"
            ).read()
            self.assertEqual(fh.read(), packaged)
        with open(os.path.join(self.root, "data", "language", "zh.json"), encoding="utf-8") as fh:
            language = json.load(fh)
        self.assertEqual(language["code"], "zh")
        baselines = os.path.join(self.root, "baselines")
        self.assertTrue(os.path.isfile(os.path.join(baselines, "captions.json")))
        self.assertNotIn("custom.json", os.listdir(baselines))

    def test_the_rebuilt_book_is_a_fresh_placeholder_with_no_inventory(self):
        self.mod.rebuild_book(self.root, force=True)
        actions = _fixture.load_module(self.root, "actions")
        self.assertTrue(actions._fresh_placeholder_book())

    def test_a_local_source_path_is_preserved_without_repo(self):
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        text = re.sub(
            r"\[sources\]\n.*\Z",
            '[sources]\nsrc_main = "../local/src"\nlanguages = ["python"]\n',
            text,
            flags=re.S,
        )
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        summary = self.mod.rebuild_book(self.root, force=True)
        self.assertEqual(summary["repo"], "")
        self.assertEqual(summary["src_main"], "../local/src")
        self.assertEqual(summary["languages"], ["python"])
        book = _source_config(self.root)
        self.assertEqual(book["sources"]["src_main"], "../local/src")
        self.assertNotIn("repo", book["sources"])
        self.assertEqual(book["sources"]["languages"], ["python"])

    def test_a_failed_rebuild_restores_the_previous_book_and_clone(self):
        old_book = open(
            os.path.join(self.root, "data", "book", "book.toml"), encoding="utf-8"
        ).read()

        def broken(target, *args, **kwargs):
            os.makedirs(os.path.join(target, "data", "manuscript"), exist_ok=True)
            with open(os.path.join(target, "data", "manuscript", "partial.md"), "w") as fh:
                fh.write("partial")
            raise RuntimeError("boom")

        with mock.patch.object(self.mod.scaffold, "scaffold", side_effect=broken):
            with self.assertRaises(RuntimeError):
                self.mod.rebuild_book(self.root, force=True)
        self.assertEqual(
            open(os.path.join(self.root, "data", "book", "book.toml"), encoding="utf-8").read(),
            old_book,
        )
        self.assertTrue(os.path.isfile(self.custom))
        self.assertFalse(
            os.path.exists(os.path.join(self.root, "data", "manuscript", "partial.md"))
        )
        with open(os.path.join(self.clone, "marker.txt"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "clone-content")
        self.assertTrue(
            os.path.isfile(os.path.join(self.root, "data", "state", "source-inventory.json"))
        )

    def test_refuses_to_rebuild_another_book(self):
        other_tmp = tempfile.TemporaryDirectory()
        self.addCleanup(other_tmp.cleanup)
        other = _fixture.build_book(other_tmp.name)
        marker = os.path.join(other, "other.txt")
        with open(marker, "w") as fh:
            fh.write("keep")
        with self.assertRaises(self.mod.RebuildError) as caught:
            self.mod.rebuild_book(other, force=True)
        self.assertIn("当前", str(caught.exception))
        self.assertTrue(os.path.isfile(marker))

    def test_action_refuses_without_force_and_runs_with_it(self):
        actions = _fixture.load_module(self.root, "actions")
        code, text = actions.run("rebuild-book", book=self.root)
        self.assertEqual(code, 2)
        self.assertIn("force", text)
        self.assertTrue(os.path.isfile(self.custom))
        code, text = actions.run("rebuild-book", book=self.root, force=True)
        self.assertEqual(code, 0, text)
        self.assertIn("已重建", text)
        self.assertIn("1-1", text)
        self.assertIn("analyze-llm", text)

    def test_repeating_the_rebuild_keeps_the_same_identity_and_clone(self):
        first = self.mod.rebuild_book(self.root, force=True)
        with open(os.path.join(self.root, "second.txt"), "w") as fh:
            fh.write("stale")
        second = self.mod.rebuild_book(self.root, force=True)
        self.assertEqual(first["title"], second["title"])
        self.assertEqual(first["repo"], second["repo"])
        self.assertEqual(first["src_main"], second["src_main"])
        self.assertEqual(first["languages"], second["languages"])
        self.assertTrue(os.path.isfile(os.path.join(self.clone, "marker.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "second.txt")))


class ContainerRebuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tree = os.path.join(self.tmp.name, "tree")
        os.makedirs(os.path.join(self.tree, "data", "config"))
        os.makedirs(os.path.join(self.tree, "data", "language"))
        os.makedirs(os.path.join(self.tree, "docs"))
        os.makedirs(os.path.join(self.tree, "books"))
        base = {
            "paths": {"books": "books"},
            "sources": {"suffixes": {"go": ".go"}},
            "baselines": {},
            "toolchain": {},
            "logging": {"level": "INFO"},
        }
        with open(os.path.join(self.tree, "data", "config", "base.json"), "w") as fh:
            json.dump(base, fh)
        with open(os.path.join(self.tree, "data", "config", "style.json"), "w") as fh:
            json.dump({"thresholds": {}, "limits": {}}, fh)
        with open(os.path.join(self.tree, "data", "language", "zh.json"), "w") as fh:
            json.dump({"code": "zh", "sections": {}}, fh)
        self.root = os.path.join(self.tree, "books", "sample-book")
        os.makedirs(os.path.join(self.root, "meta", "config"))
        os.makedirs(os.path.join(self.root, "meta", "templates"))
        os.makedirs(os.path.join(self.root, "manuscript"))
        with open(os.path.join(self.root, "meta", "book.toml"), "w", encoding="utf-8") as fh:
            fh.write(
                '[book]\ntitle = "样本书"\nversion = "1.2"\nmerged_name = "sample-book"\n'
                '[paths]\nmanuscript = "manuscript"\ndist = "dist"\nbook = "meta"\n'
                'state = "state"\ntmp = "tmp"\ncache = "cache"\nsrcref = "srcref"\n'
                'baselines = "baselines"\ntemplates = "meta/templates"\n'
                'docs = "../../docs"\nlibrary = ".."\n'
                '[chapters]\nfiles = ["cover.md", "ch-old.md"]\n'
                '[sources]\nrepo = "https://github.com/example/demo.git"\n'
                'src_main = "srcref/example__demo"\nlanguages = ["go"]\npackage_prefix = "x"\n'
            )
        with open(os.path.join(self.root, "meta", "config", "base.json"), "w") as fh:
            json.dump({"custom": True}, fh)
        with open(os.path.join(self.root, "meta", "config", "style.json"), "w") as fh:
            json.dump({"custom": True}, fh)
        with open(os.path.join(self.root, "meta", "templates", "templates.toml"), "w") as fh:
            fh.write("custom = true\n")
        with open(os.path.join(self.root, "manuscript", "ch-old.md"), "w") as fh:
            fh.write("# old\n")
        os.makedirs(os.path.join(self.root, "state"))
        with open(os.path.join(self.root, "state", "source-inventory.json"), "w") as fh:
            fh.write("{}")
        clone = os.path.join(self.root, "srcref", "example__demo")
        os.makedirs(clone)
        with open(os.path.join(clone, "marker.txt"), "w") as fh:
            fh.write("clone")
        with open(os.path.join(self.root, "stale.txt"), "w") as fh:
            fh.write("stale")
        with open(os.path.join(self.tree, "books", ".active"), "w") as fh:
            fh.write("sample-book\n")
        with open(os.path.join(self.tree, "data", "config", "base.json"), encoding="utf-8") as fh:
            self.tree_base = fh.read()
        self.mod = _fixture.load_module(self.root, "rebuild_book", sub="core")

    def test_container_rebuild_keeps_title_source_clone_and_active_marker(self):
        summary = self.mod.rebuild_book(self.root, force=True)
        self.assertEqual(summary["title"], "样本书")
        self.assertEqual(summary["repo"], REPO)
        self.assertEqual(summary["src_main"], SRC_MAIN)
        self.assertEqual(summary["languages"], LANGUAGES)
        book = _source_config_container(self.root)
        self.assertEqual(book["book"]["version"], "0.1")
        self.assertEqual(book["sources"]["repo"], REPO)
        self.assertEqual(book["sources"]["src_main"], SRC_MAIN)
        self.assertEqual(book["sources"]["languages"], LANGUAGES)
        self.assertEqual(book["sources"]["package_prefix"], "")
        self.assertTrue(
            os.path.isfile(os.path.join(self.root, "srcref", "example__demo", "marker.txt"))
        )
        self.assertFalse(os.path.exists(os.path.join(self.root, "stale.txt")))
        with open(os.path.join(self.tree, "books", ".active"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "sample-book\n")
        with open(os.path.join(self.tree, "data", "config", "base.json"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), self.tree_base)
        with open(os.path.join(self.tree, "data", "language", "zh.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["code"], "zh")


def _source_config_container(root: str) -> dict:
    with open(os.path.join(root, "meta", "book.toml"), "rb") as fh:
        return tomllib.load(fh)


if __name__ == "__main__":
    unittest.main()
