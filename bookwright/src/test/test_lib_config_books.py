#!/usr/bin/env python3
"""The configuration is one object per book, not one process-wide singleton.

These cases are the contract the multi-book layout relies on: two books in the
same process never see each other's paths, and the module-level helpers follow
whichever book is active for the duration of a ``with use(...)`` block.
"""

from __future__ import annotations

import importlib
import json
import os
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()
_config = importlib.import_module("lib._config")


def make_book(root: str, title: str, merged: str, state: str) -> None:
    """Write the smallest book that Config can load."""
    book_dir = os.path.join(root, "data", "book")
    os.makedirs(book_dir, exist_ok=True)
    os.makedirs(os.path.join(root, "data", "config"), exist_ok=True)
    with open(os.path.join(book_dir, "book.toml"), "w", encoding="utf-8") as fh:
        fh.write(f'''[book]
title = "{title}"
version = "1.0"
merged_name = "{merged}"

[paths]
manuscript = "data/manuscript"
dist = "dist"
docs = "docs"
tmp = "data/tmp"
state = "{state}"

[chapters]
files = ["ch1.md"]

[chapters.packages]
"ch1.md" = ["org.example"]
''')
    with open(os.path.join(root, "data", "config", "base.json"), "w", encoding="utf-8") as fh:
        json.dump(
            {
                "paths": {},
                "sources": {
                    "src_main": "src-tree",
                    "languages": ["java"],
                    "suffixes": {"java": ".java"},
                },
            },
            fh,
        )
    with open(os.path.join(root, "data", "config", "style.json"), "w", encoding="utf-8") as fh:
        json.dump({"thresholds": {}}, fh)


class TwoBooksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.one = os.path.join(self.tmp, "one")
        self.two = os.path.join(self.tmp, "two")
        for root, title, merged, state in (
            (self.one, "第一本", "alpha", "data/state"),
            (self.two, "第二本", "beta", "data/state-b"),
        ):
            make_book(root, title, merged, state)

    def test_book_local_style_and_base_override_the_tree_policy(self):
        local = os.path.join(self.one, "data", "book", "config")
        os.makedirs(local, exist_ok=True)
        with open(os.path.join(local, "style.json"), "w", encoding="utf-8") as fh:
            json.dump({"thresholds": {"glossary_min_entries": 7}}, fh)
        with open(os.path.join(local, "base.json"), "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "paths": {},
                    "sources": {"src_main": "src-tree", "languages": ["java"], "suffixes": {}},
                },
                fh,
            )
        config = _config.Config(self.one)
        self.assertEqual(config.config_path("style.json"), os.path.join(local, "style.json"))
        self.assertEqual(config.config_path("base.json"), os.path.join(local, "base.json"))
        self.assertEqual(config.thresholds.get("glossary_min_entries"), 7)
        self.assertEqual(
            config.config_path("llm_provider.json"),
            os.path.join(self.one, "data", "config", "llm_provider.json"),
        )

    def test_two_books_keep_their_own_values(self):
        first, second = _config.Config(self.one), _config.Config(self.two)
        self.assertEqual(first.title, "第一本")
        self.assertEqual(second.title, "第二本")
        self.assertEqual(first.state_dir(), os.path.join(self.one, "data", "state"))
        self.assertEqual(second.state_dir(), os.path.join(self.two, "data/state-b"))
        self.assertTrue(first.merged_md().endswith("alpha.md"))
        self.assertTrue(second.merged_md().endswith("beta.md"))

    def test_a_book_reads_only_its_own_files(self):
        first = _config.Config(self.one)
        self.assertEqual(first.chapter_names(), ["ch1.md"])
        self.assertEqual(
            first.manuscript("ch1.md"), os.path.join(self.one, "data", "manuscript", "ch1.md")
        )
        self.assertEqual(first.chapter_packages(), {"ch1.md": ["org.example"]})

    def test_module_helpers_follow_the_active_book(self):
        second = _config.Config(self.two)
        with _config.use(second) as active:
            self.assertIs(active, second)
            self.assertEqual(_config.BOOK_ROOT, self.two)
            self.assertEqual(_config.TITLE, "第二本")
            self.assertEqual(
                _config.state_path("outline.json"),
                os.path.join(self.two, "data/state-b", "outline.json"),
            )
            self.assertEqual(_config.chapter_names(), ["ch1.md"])
        self.assertEqual(_config.BOOK_ROOT, _config.current().root)
        self.assertNotEqual(_config.BOOK_ROOT, self.two)

    def test_the_previous_book_returns_even_when_the_block_raises(self):
        before = _config.current()
        with self.assertRaises(RuntimeError), _config.use(_config.Config(self.two)):
            raise RuntimeError("boom")
        self.assertIs(_config.current(), before)

    def test_nested_blocks_restore_in_order(self):
        one, two = _config.Config(self.one), _config.Config(self.two)
        with _config.use(one):
            with _config.use(two):
                self.assertEqual(_config.TITLE, "第二本")
            self.assertEqual(_config.TITLE, "第一本")

    def test_an_unknown_module_attribute_still_fails(self):
        name = "NO_SUCH_SETTING"
        self.assertNotIn(name, dir(_config))
        with self.assertRaises(AttributeError):
            getattr(_config, name)

    def test_a_missing_book_file_is_a_config_error(self):
        with self.assertRaises(_config.ConfigError):
            _config.Config(os.path.join(self.tmp, "nowhere"))

    def test_an_explicit_book_beats_the_environment(self):
        with _config.use(_config.Config(self.one)):
            os.environ["BOOK_ROOT"] = self.two
            try:
                self.assertEqual(_config.resolve_book_root(self.one), self.one)
                self.assertEqual(_config.resolve_book_root(None), os.path.abspath(self.two))
            finally:
                os.environ.pop("BOOK_ROOT", None)

    def test_looking_up_finds_the_nearest_book(self):
        nested = os.path.join(self.one, "data", "manuscript", "ch1")
        os.makedirs(nested, exist_ok=True)
        self.assertEqual(_config.find_book_root(nested), self.one)

    def test_where_there_is_no_book_the_lookup_returns_nothing(self):
        self.assertEqual(_config.find_book_root(self.tmp), "")

    def test_candidates_include_the_active_book_and_its_siblings(self):
        roots = _config.candidate_books(self.one, start=self.tmp)
        self.assertEqual(roots[0], self.one)
        self.assertIn(os.path.abspath(self.two), roots)

    def test_an_explicit_library_replaces_the_active_books_parent(self):
        elsewhere = os.path.join(self.tmp, "elsewhere")
        third = os.path.join(elsewhere, "three")
        make_book(third, "第三本", "gamma", "data/state")
        roots = _config.candidate_books(self.one, start=self.tmp, library=elsewhere)
        self.assertEqual(roots, [self.one, os.path.abspath(third)])

    def test_a_library_that_cannot_be_listed_still_yields_itself(self):
        self.assertEqual(_config.books_in(os.path.join(self.tmp, "nope")), [])
        self.assertEqual(_config.books_in(self.one), [self.one])

    def test_an_invalid_policy_file_names_the_file(self):
        path = os.path.join(self.one, "data", "config", "broken.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{broken")
        with self.assertRaises(_config.ConfigError) as caught:
            _config._read_policy(path)
        self.assertIn("invalid JSON", str(caught.exception))

    def test_without_split_policies_the_legacy_file_is_used(self):
        legacy = os.path.join(self.tmp, "config.json")
        with open(legacy, "w", encoding="utf-8") as fh:
            json.dump({"thresholds": {"custom": 1}}, fh)
        merged = _config._merge_policy({}, {}, legacy)
        self.assertEqual(merged["thresholds"]["custom"], 1)

    def test_toolchain_budgets_are_reachable_as_thresholds(self):
        merged = _config._merge_policy({"toolchain": {"coverage_fail_under": 88}}, {}, "")
        self.assertEqual(merged["thresholds"]["coverage_fail_under"], 88)

    def test_candidates_survive_a_parent_that_cannot_be_listed(self):
        with mock.patch.object(_config.os, "listdir", side_effect=OSError("denied")):
            roots = _config.candidate_books(self.one)
        self.assertIn(self.one, roots)

    def test_a_path_that_escapes_the_book_root_is_refused(self):
        book = os.path.join(self.one, "data", "book", "book.toml")
        text = pathlib.Path(book).read_text(encoding="utf-8")
        pathlib.Path(book).write_text(
            text.replace('manuscript = "data/manuscript"', 'manuscript = "../outside"'),
            encoding="utf-8",
        )
        with self.assertRaises(_config.ConfigError):
            _config.Config(self.one)

    def declare_editions(self, root: str, editions: str, default: str = "") -> None:
        """Add an [editions] table to a fixture book."""
        path = os.path.join(root, "data", "book", "book.toml")
        text = pathlib.Path(path).read_text(encoding="utf-8")
        block = editions if not default else f'default_edition = "{default}"\n{editions}'
        pathlib.Path(path).write_text(text + "\n" + block, encoding="utf-8")

    def test_a_book_without_editions_keeps_todays_layout(self):
        cfg = _config.Config(self.one)
        self.assertEqual(cfg.edition, "")
        self.assertTrue(cfg.manuscript_dir.endswith(os.path.join("data", "manuscript")))
        self.assertTrue(cfg.state_dir().endswith(os.path.join("data", "state")))
        self.assertTrue(cfg.merged_md().endswith("alpha.md"))

    def test_a_single_edition_is_selected_implicitly(self):
        self.declare_editions(self.one, '[editions]\nmain = "主版本"\n')
        cfg = _config.Config(self.one)
        self.assertEqual(cfg.edition, "main")
        self.assertTrue(cfg.manuscript_dir.endswith(os.path.join("manuscript", "main")))
        self.assertTrue(cfg.state_dir().endswith(os.path.join("state", "main")))
        self.assertTrue(cfg.baseline_dir().endswith(os.path.join("baselines", "main")))
        self.assertTrue(cfg.merged_md().endswith("alpha-main.md"))

    def test_several_editions_require_a_default(self):
        self.declare_editions(self.one, '[editions]\nmain = "主版本"\nabridged = "删节版"\n')
        with self.assertRaises(_config.ConfigError):
            _config.Config(self.one)
        self.assertEqual(_config.Config(self.one, "abridged").edition, "abridged")

    def test_an_undeclared_edition_is_refused(self):
        self.declare_editions(self.one, '[editions]\nmain = "主版本"\n')
        with self.assertRaises(_config.ConfigError):
            _config.Config(self.one, "nope")

    def test_the_environment_selects_the_edition(self):
        self.declare_editions(self.one, '[editions]\nmain = "主版本"\n')
        os.environ["BOOK_EDITION"] = "main"
        try:
            self.assertEqual(_config.Config(self.one).edition, "main")
        finally:
            os.environ.pop("BOOK_EDITION", None)

    def declare_sources(self, root: str, block: str) -> None:
        """Replace [sources] in the fixture base.json."""
        path = os.path.join(root, "data", "config", "base.json")
        payload = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        payload["sources"] = json.loads(block)
        pathlib.Path(path).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    def test_a_single_source_tree_is_labelled_main(self):
        cfg = _config.Config(self.one)
        self.assertEqual([root["label"] for root in cfg.source_roots()], ["main"])
        self.assertTrue(cfg.source_tree("src_main").endswith("src-tree"))

    def test_several_roots_are_listed_and_looked_up_by_label(self):
        self.declare_sources(
            self.one,
            json.dumps({"roots": [{"label": "h2", "path": "a"}, {"label": "client", "path": "b"}]}),
        )
        cfg = _config.Config(self.one)
        self.assertEqual([root["label"] for root in cfg.source_roots()], ["h2", "client"])
        self.assertTrue(cfg.source_tree("src_main").endswith("a"))
        self.assertTrue(cfg.source_tree("client").endswith("b"))

    def test_a_duplicate_root_label_is_refused(self):
        self.declare_sources(
            self.one,
            json.dumps({"roots": [{"label": "h2", "path": "a"}, {"label": "h2", "path": "b"}]}),
        )
        with self.assertRaises(_config.ConfigError):
            _config.Config(self.one).source_roots()

    def test_a_root_without_a_path_is_refused(self):
        self.declare_sources(self.one, json.dumps({"roots": [{"label": "h2"}]}))
        with self.assertRaises(_config.ConfigError):
            _config.Config(self.one).source_roots()

    def test_library_paths_follow_the_active_book(self):
        baseline = importlib.import_module("lib._baseline")
        llm = importlib.import_module("lib._llm")
        # the modules resolve the active book per call, so the case rebinds the process
        # instead of reaching into a private copy the module no longer holds
        config = importlib.import_module("lib._config")
        # no `current()` here: this case must not depend on whichever book the previous
        # case left bound, and that book's directory may already be gone
        instead = None
        try:
            config.reset(config.Config(self.two))
            for getter in (baseline.baseline_dir, llm.provider_path, llm.settings_path):
                self.assertTrue(getter().startswith(self.two), getter.__name__)
        finally:
            config.reset(instead)

    def test_the_library_defaults_to_the_parent_directory(self):
        self.assertEqual(_config.Config(self.one).library_dir(), self.tmp)

    def test_a_declared_library_changes_the_candidates(self):
        library = os.path.join(self.tmp, "library")
        os.makedirs(library, exist_ok=True)
        for name in ("left", "right"):
            make_book(os.path.join(library, name), name, name, "data/state")
        book = os.path.join(library, "left")
        path = os.path.join(book, "data", "book", "book.toml")
        text = pathlib.Path(path).read_text(encoding="utf-8")
        pathlib.Path(path).write_text(
            text.replace("[paths]", '[paths]\nlibrary = ".."'), encoding="utf-8"
        )
        self.assertEqual(_config.Config(book).library_dir(), library)
        roots = _config.candidate_books(book, start=self.tmp)
        self.assertEqual(sorted(os.path.basename(root) for root in roots), ["left", "right"])

    def enable_defaults(self, root: str) -> None:
        path = os.path.join(root, "data", "book", "book.toml")
        text = pathlib.Path(path).read_text(encoding="utf-8")
        pathlib.Path(path).write_text(
            text.replace("[book]", "[book]\ndefaults = true", 1), encoding="utf-8"
        )

    def test_a_book_without_the_flag_keeps_an_empty_policy(self):
        os.remove(os.path.join(self.one, "data", "config", "base.json"))
        cfg = _config.Config(self.one)
        self.assertFalse(cfg.use_defaults)
        self.assertEqual(cfg.policy.get("thresholds"), {})
        self.assertEqual(cfg.language().get("sections") or {}, {})

    def test_a_book_that_opts_in_gets_the_packaged_defaults(self):
        os.remove(os.path.join(self.one, "data", "config", "base.json"))
        self.enable_defaults(self.one)
        cfg = _config.Config(self.one)
        self.assertTrue(cfg.use_defaults)
        self.assertTrue(cfg.policy.get("sources"))
        self.assertTrue(cfg.language().get("sections"))

    def test_the_books_own_values_win_over_the_defaults(self):
        self.enable_defaults(self.one)
        path = os.path.join(self.one, "data", "config", "style.json")
        pathlib.Path(path).write_text(
            json.dumps({"thresholds": {"exercises_min": 3}}), encoding="utf-8"
        )
        cfg = _config.Config(self.one)
        self.assertEqual(cfg.thresholds.get("exercises_min"), 3)
        self.assertTrue(len(cfg.thresholds) > 1)  # the rest still comes from defaults

    def test_the_default_book_matches_its_module_attributes(self):
        active = _config.current()
        self.assertEqual(_config.BOOK_ROOT, active.root)
        self.assertEqual(_config.MANUSCRIPT_DIR, active.manuscript_dir)
        self.assertEqual(_config.THRESHOLDS, active.thresholds)
        self.assertEqual(_config.chapter_names(), active.chapter_names())

    def test_the_packaged_defaults_declare_only_the_paths_the_reader_uses(self):
        """`base.json [paths]` names the tree's two store locations and nothing else.

        `snapshots` is the frozen-history store and `books` is where a container keeps
        its books; state and baseline directories are `book.toml [paths]` keys, and
        shipping copies of them here made it look like either file could own them.
        """
        with open(_config.default_path("base.json"), encoding="utf-8") as fh:
            packaged = json.load(fh)
        self.assertEqual(list(packaged["paths"]), ["snapshots", "books"])

    def test_the_packaged_defaults_carry_no_book_vocabulary(self):
        """A packaged default is a general value; a book's terms live in the book's files.

        The words come from the book's own `[toolchain] book_vocabulary`, the list the
        architecture gate also uses, so this case names no book either. The source
        prefix is the case that made it explicit: a default carrying one book's package
        name is read by every book that opts into the defaults.
        """
        words: list[str] = []
        for root in _config.candidate_books():
            try:
                words += [str(word) for word in _config.Config(root).book_vocabulary]
            except _config.ConfigError:
                continue
        words = sorted(set(words))
        self.assertTrue(words)
        offenders: list[str] = []
        for folder, _dirs, files in os.walk(_config.default_path("")):
            for name in files:
                text = pathlib.Path(folder, name).read_text(encoding="utf-8")
                offenders += [f"{name}: {word}" for word in words if word in text]
        self.assertEqual(offenders, [])
        with open(_config.default_path("base.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["sources"]["package_prefix"], "")


class ConfigFallbackTest(unittest.TestCase):
    """The paths a book takes when its files are missing, odd or unwritable."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def config(self):
        return _config.Config(self.root)

    def test_an_unwritable_cache_falls_back_to_scratch(self):
        book = self.config()
        with mock.patch.object(_config.os, "makedirs", side_effect=OSError("read-only")):
            self.assertEqual(book.cache_dir(), book.tmp_dir())

    def test_a_missing_template_file_falls_back_to_the_style_policy(self):
        style = pathlib.Path(self.root, "data", "config", "style.json")
        payload = json.loads(style.read_text(encoding="utf-8"))
        payload["generation"]["templates"] = {"map_intro": "来自样式表的旧书模板 {x}"}
        style.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.remove(os.path.join(self.root, "data", "templates", "templates.toml"))
        self.assertEqual(self.config().templates(), {"map_intro": "来自样式表的旧书模板 {x}"})

    def test_defaults_without_a_shipped_template_file_fall_back_to_the_style_policy(self):
        book_toml = pathlib.Path(self.root, "data", "book", "book.toml")
        text = book_toml.read_text(encoding="utf-8")
        self.assertIn("[book]", text)
        book_toml.write_text(text.replace("[book]", "[book]\ndefaults = true", 1), encoding="utf-8")
        style = pathlib.Path(self.root, "data", "config", "style.json")
        payload = json.loads(style.read_text(encoding="utf-8"))
        payload["generation"]["templates"] = {"map_intro": "来自样式表的旧书模板 {x}"}
        style.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.remove(os.path.join(self.root, "data", "templates", "templates.toml"))
        # opting into defaults with nothing shipped to merge leaves nothing to
        # return, so the plain read falls through to the legacy style table
        absent = pathlib.Path(self.tmp.name, "no-shipped-templates.json")
        with mock.patch.object(_config, "default_path", return_value=str(absent)):
            self.assertEqual(self.config().templates(), {"map_intro": "来自样式表的旧书模板 {x}"})

    def test_a_broken_template_file_is_a_config_error(self):
        path = pathlib.Path(self.root, "data", "templates", "templates.toml")
        path.write_text("not = [valid", encoding="utf-8")
        with self.assertRaises(_config.ConfigError):
            self.config().templates()

    def test_an_empty_glob_pattern_lists_nothing(self):
        book = self.config()
        with mock.patch.object(book, "chapters_spec", return_value={}):
            self.assertEqual(book._glob_matter("front_matter"), [])

    def test_a_source_root_that_is_not_an_object_is_a_config_error(self):
        path = pathlib.Path(self.root, "data", "config", "base.json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload.setdefault("sources", {})["roots"] = ["not-an-object"]
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        with self.assertRaises(_config.ConfigError):
            self.config().source_roots()


class ContainerTest(unittest.TestCase):
    """One tree, several books: `data/books/<name>/`, policy shared by the tree.

    The tree is a container when it holds `data/books/<name>/` directories that are
    books. Which book runs is a selection: one book is taken as the answer, several
    are refused until `--book`/`BOOK_ROOT` names one — a gate must not depend on
    which book happened to sort first.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.tree = os.path.join(self.tmp, "tree")
        os.makedirs(os.path.join(self.tree, "data", "config"))
        with open(
            os.path.join(self.tree, "data", "config", "base.json"), "w", encoding="utf-8"
        ) as fh:
            json.dump(
                {"paths": {}, "sources": {"languages": ["java"], "suffixes": {"java": ".java"}}}, fh
            )
        with open(
            os.path.join(self.tree, "data", "config", "style.json"), "w", encoding="utf-8"
        ) as fh:
            json.dump({"thresholds": {"index_total_min": 7}}, fh)

    def container_book(self, name: str, extra: str = "") -> str:
        """A book in the container layout: `data/books/<name>/book/book.toml`."""
        root = os.path.join(self.tree, "data", "books", name)
        os.makedirs(os.path.join(root, "book"), exist_ok=True)
        os.makedirs(os.path.join(root, "manuscript"), exist_ok=True)
        with open(os.path.join(root, "book", "book.toml"), "w", encoding="utf-8") as fh:
            fh.write(f'''[book]
title = "{name}"
version = "1.0"
merged_name = "{name}"

[paths]
book = "book"
manuscript = "manuscript"
dist = "dist"
docs = "docs"
tmp = "tmp"
state = "state"

[chapters]
files = ["ch1.md"]

[chapters.packages]
"ch1.md" = ["org.example"]
''')
        if extra:
            with open(os.path.join(root, "book", "book.toml"), "a", encoding="utf-8") as fh:
                fh.write("\n" + extra.strip("\n") + "\n")
        return root

    def test_a_single_book_in_the_container_is_the_book(self):
        root = self.container_book("solo")
        self.assertEqual(_config.container_books(self.tree), [root])
        self.assertEqual(_config.unique_book(self.tree), root)
        self.assertEqual(_config.discover_root(self.tree), root)

    def test_two_books_are_refused_by_name_rather_than_guessed(self):
        self.container_book("alpha")
        self.container_book("beta")
        with self.assertRaises(_config.ConfigError) as caught:
            _config.unique_book(self.tree)
        message = str(caught.exception)
        self.assertIn("alpha", message)
        self.assertIn("beta", message)
        self.assertIn("--book", message)

    def test_a_named_book_is_found_by_its_container_name(self):
        alpha = self.container_book("alpha")
        self.container_book("beta")
        self.assertEqual(_config.resolve_book_root("alpha", start=self.tree), alpha)

    def test_an_unknown_name_names_what_does_exist(self):
        self.container_book("alpha")
        with self.assertRaises(_config.ConfigError) as caught:
            _config.resolve_book_root("gamma", start=self.tree)
        self.assertIn("alpha", str(caught.exception))

    def test_the_policy_comes_from_the_tree_and_the_paths_from_the_book(self):
        root = self.container_book("alpha")
        config = _config.Config(root)
        self.assertEqual(config.tree_root, self.tree)
        self.assertTrue(config.config_path("base.json").startswith(self.tree))
        self.assertEqual(config.manuscript_dir, os.path.join(root, "manuscript"))
        self.assertEqual(config.thresholds.get("index_total_min"), 7)

    def test_an_ancestor_that_is_a_container_is_found_from_below(self):
        root = self.container_book("alpha")
        deep = os.path.join(root, "manuscript")
        self.assertEqual(_config.discover_root(deep), root)

    # ---- facts one book states and its neighbour must not inherit ---------
    def test_two_books_keep_their_own_forbidden_words(self):
        alpha = self.container_book(
            "alpha", '[toolchain]\nbook_vocabulary = ["Alpha 内建类型", "AlphaStore"]'
        )
        beta = self.container_book("beta", '[toolchain]\nbook_vocabulary = ["Beta 内建类型"]')
        self.assertEqual(_config.Config(alpha).book_vocabulary, ("Alpha 内建类型", "AlphaStore"))
        self.assertEqual(_config.Config(beta).book_vocabulary, ("Beta 内建类型",))

    def test_a_book_without_a_vocabulary_reads_the_tree_default(self):
        path = pathlib.Path(self.tree, "data", "config", "base.json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["toolchain"] = {"book_vocabulary": ["树级词"]}
        path.write_text(json.dumps(payload), encoding="utf-8")
        root = self.container_book("alpha")
        self.assertEqual(_config.Config(root).book_vocabulary, ("树级词",))

    def test_a_book_states_what_it_digests_and_the_tree_supplies_the_rest(self):
        alpha = self.container_book(
            "alpha", '[sources]\npackage_prefix = "com.alpha"\nlanguages = []'
        )
        beta = self.container_book("beta")
        first, second = _config.Config(alpha), _config.Config(beta)
        self.assertEqual(first.sources["package_prefix"], "com.alpha")
        self.assertEqual(first.source_languages(), [])
        self.assertNotIn("package_prefix", second.sources)
        self.assertEqual(second.source_languages(), ["java"])

    def test_the_pickers_see_the_container_books(self):
        alpha = self.container_book("alpha")
        self.container_book("beta")
        listed = _config.candidate_books(alpha, start=self.tree)
        self.assertIn(alpha, listed)
        self.assertIn(os.path.join(self.tree, "data", "books", "beta"), listed)

    def test_remembered_book_is_the_default_and_isolation_holds(self):
        from lib import _books

        alpha = self.container_book(
            "alpha", '[sources]\npackage_prefix = "com.alpha"\nlanguages = []'
        )
        beta = self.container_book("beta", '[toolchain]\nbook_vocabulary = ["Beta 专属"]')
        _books.remember_active_book(self.tree, beta)
        try:
            self.assertEqual(_config.discover_root(self.tree), beta)
            self.assertEqual(
                _config.Config(_config.discover_root(self.tree)).book_vocabulary, ("Beta 专属",)
            )
            self.assertEqual(_config.Config(alpha).sources["package_prefix"], "com.alpha")
            self.assertNotIn("package_prefix", _config.Config(beta).sources)
            _books.remember_active_book(self.tree, alpha)
            self.assertEqual(_config.discover_root(self.tree), alpha)
        finally:
            active = os.path.join(self.tree, "data", "books", ".active")
            if os.path.exists(active):
                os.remove(active)

    def test_two_books_keep_their_state_and_artifact_paths_apart(self):
        alpha = self.container_book("alpha")
        beta = self.container_book("beta")
        first, second = _config.Config(alpha), _config.Config(beta)
        for key in ("state", "cache", "tmp", "srcref"):
            self.assertNotEqual(
                getattr(first, f"{key}_dir")(), getattr(second, f"{key}_dir")(), key
            )
        self.assertNotEqual(first.manuscript_dir, second.manuscript_dir)
        self.assertNotEqual(first.dist_dir, second.dist_dir)
        self.assertTrue(first.state_dir().startswith(alpha))
        self.assertTrue(second.state_dir().startswith(beta))

    def test_a_new_book_is_created_inside_the_container(self):
        """`bookctl new` from a container adds a sibling book, not a nested tree."""
        from core import scaffold

        self.container_book("alpha")
        active = os.path.join(self.tree, "data", "books", "alpha")
        with mock.patch.dict(os.environ, {"BOOK_ROOT": active}):
            target, created = scaffold.create_book(
                "beta", "", os.path.join(self.tree, "data", "books")
            )
        self.assertEqual(target, os.path.join(self.tree, "data", "books", "beta"))
        self.assertTrue(os.path.isfile(os.path.join(target, "meta", "book.toml")), created)
        config = _config.Config(target)
        self.assertEqual(config.tree_root, self.tree)
        self.assertEqual(config.book_dir(), os.path.join(target, "meta"))

    def test_create_book_defaults_to_the_library_not_the_active_book(self):
        from core import scaffold

        library = os.path.join(self.tree, "data", "books")
        with mock.patch.object(scaffold, "default_library_dir", return_value=library):
            target, created = scaffold.create_book("BoltDB 源代码分析", "", source_lang="go")
        self.assertEqual(target, os.path.join(library, "boltdb-源代码分析"))
        self.assertTrue(os.path.isfile(os.path.join(target, "meta", "book.toml")), created)
        text = (pathlib.Path(target) / "meta" / "book.toml").read_text(encoding="utf-8")
        self.assertIn('languages = ["go"]', text)
        self.assertIn('srcref = "srcref"', text)
        self.assertEqual(_config.Config(target).srcref_dir(), os.path.join(target, "srcref"))


if __name__ == "__main__":
    unittest.main()
