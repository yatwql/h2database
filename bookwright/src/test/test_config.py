#!/usr/bin/env python3
"""Tests for the book's single source of truth (books/<书标识>/meta/book.toml + _config)."""

import importlib
import os
import sys
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
    for _sub in ("lib", "audit", "manuscript", "render", "ingest"):
        _path = os.path.join(TOOLS_DIR, _sub)
        if _path not in sys.path:
            sys.path.insert(0, _path)

_config = importlib.import_module("lib._config")

# The four classes below read the book in this checkout rather than a fixture book; a
# fixture carries two chapters and no front/back matter, glossary or index, so what they
# add is that a real manuscript's chapter list, globs and matter files actually resolve.
# A checkout without that manuscript has nothing for them to check.
REAL_BOOK = os.path.isdir(_config.MANUSCRIPT_DIR)


@unittest.skipUnless(REAL_BOOK, "the checkout has no manuscript to check")
class TestConfigStructure(unittest.TestCase):
    def test_config_file_exists(self):
        self.assertTrue(os.path.isfile(_config.CONFIG_PATH), _config.CONFIG_PATH)

    def test_book_metadata(self):
        self.assertTrue(_config.TITLE)
        self.assertTrue(_config.VERSION)
        self.assertTrue(_config.MERGED_NAME)

    def test_the_versioned_directories_exist(self):
        """The manuscript and the book's identity are in the repository.

        `dist/` is not: it is generated, gitignored, and absent from a fresh clone —
        asserting its existence made this case fail on every CI run and pass on every
        machine that had built once.
        """
        self.assertTrue(os.path.isdir(_config.MANUSCRIPT_DIR), _config.MANUSCRIPT_DIR)
        self.assertTrue(os.path.isdir(_config.current().book_dir()), _config.current().book_dir())


@unittest.skipUnless(REAL_BOOK, "the checkout has no manuscript to check")
class TestChapters(unittest.TestCase):
    def test_no_missing_chapter_files(self):
        missing = _config.missing_files()
        self.assertEqual(missing, [], f"book.toml lists non-existent files: {missing}")

    def test_no_duplicate_chapters(self):
        names = _config.chapter_names()
        self.assertEqual(len(names), len(set(names)), "duplicate chapter entries")

    def test_cover_is_first(self):
        self.assertEqual(_config.chapter_names()[0], "cover.md")

    def test_every_chapter_is_markdown(self):
        for path in _config.chapter_files():
            self.assertTrue(path.endswith(".md"), path)

    def test_front_and_back_matter_present(self):
        self.assertTrue(_config.front_matter(), "front_glob matched nothing")
        self.assertTrue(_config.back_matter(), "back_glob matched nothing")

    def test_all_manuscript_files_order(self):
        files = _config.all_manuscript_files()
        front = _config.front_matter()
        back = _config.back_matter()
        self.assertEqual(files[: len(front)], front)
        self.assertEqual(files[-len(back) :], back)

    def test_glossary_and_index_resolve(self):
        self.assertTrue(os.path.isfile(_config.glossary_path()))
        self.assertTrue(os.path.isfile(_config.index_path()))


@unittest.skipUnless(REAL_BOOK, "the checkout has no manuscript to check")
class TestArtifacts(unittest.TestCase):
    def test_artifacts_live_in_dist(self):
        for path in (
            _config.merged_md(),
            _config.merged_html(),
            _config.merged_pdf(),
            _config.merged_epub(),
            _config.merged_print_pdf(),
        ):
            self.assertEqual(os.path.dirname(path), _config.DIST_DIR, path)

    def test_artifact_names_share_prefix(self):
        for path in (_config.merged_html(), _config.merged_pdf(), _config.merged_epub()):
            self.assertTrue(os.path.basename(path).startswith(_config.MERGED_NAME))


@unittest.skipUnless(REAL_BOOK, "the checkout has no manuscript to check")
class TestThresholds(unittest.TestCase):
    def test_thresholds_positive(self):
        for key in (
            "ascii_max_cols",
            "pdf_max_mb",
            "epub_max_mb",
            "exercises_min_per_chapter",
            "exercises_min_total",
            "index_main_min",
            "index_sub_min",
            "index_see_also_min",
        ):
            self.assertGreater(_config.THRESHOLDS[key], 0, key)

    def test_caption_presets_sane(self):
        presets = _config.CAPTIONS["presets"]
        for name in ("strict", "normal", "loose"):
            preset = presets[name]
            self.assertLess(preset["min_chars"], preset["max_chars"], name)

    def test_caption_vocabulary_present(self):
        self.assertTrue(_config.CAPTIONS["leading_verbs"])
        self.assertTrue(_config.CAPTIONS["vague_trailing"])

    def test_policy_sources_and_baselines(self):
        self.assertTrue(os.path.isdir(_config.source_tree("src_main")))
        self.assertTrue(_config.baseline_path("ascii").endswith(".json"))

    def test_required_sections_declared(self):
        self.assertIn("本章小结", _config.REQUIRED_SECTIONS)
        self.assertIn("延伸思考", _config.REQUIRED_SECTIONS)


class RequiredSectionsTest(unittest.TestCase):
    """`[sections].per_chapter` names keys; the language pack supplies the names."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def config(self):
        return _fixture.load_module(self.root, "_config").current()

    def rewrite_pack(self, sections: dict) -> None:
        import json

        path = os.path.join(self.root, "data", "language", "zh.json")
        with open(path, encoding="utf-8") as fh:
            pack = json.load(fh)
        pack["sections"] = sections
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(pack, fh, ensure_ascii=False)

    def test_keys_resolve_to_the_pack_names(self):
        self.assertEqual(self.config().required_sections(), ["本章小结", "延伸思考"])

    def test_renaming_in_the_pack_changes_what_the_gate_expects(self):
        self.rewrite_pack({"summary": "本章回顾", "exercises": "拓展思考"})
        self.assertEqual(self.config().required_sections(), ["本章回顾", "拓展思考"])

    def test_an_unknown_key_is_a_configuration_error_naming_the_usable_ones(self):
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        text = text.replace(
            'per_chapter = ["summary", "exercises"]', 'per_chapter = ["summary", "no_such_stage"]'
        )
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        module = _fixture.load_module(self.root, "_config")
        with self.assertRaises(module.ConfigError) as caught:
            module.current().required_sections()
        self.assertIn("no_such_stage", str(caught.exception))
        self.assertIn("summary", str(caught.exception))


class FingerprintTest(unittest.TestCase):
    """The fingerprint of the policy files in force."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def test_a_policy_file_that_cannot_be_read_is_hashed_as_missing(self):
        config = _config.Config(self.root)
        os.remove(config.config_path("base.json"))
        self.assertEqual(len(config.fingerprint()), 12)

    def test_a_repeated_unknown_section_key_is_named_once(self):
        config = _config.Config(self.root)
        with (
            mock.patch.object(config, "sections", {"per_chapter": ["nope", "nope"]}),
            mock.patch.object(
                config, "language", return_value={"sections": {"summary": "本章小结"}}
            ),
        ):
            with self.assertRaises(_config.ConfigError) as caught:
                config.required_sections()
        self.assertIn("['nope']", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
