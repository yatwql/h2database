#!/usr/bin/env python3
"""One book's three declarations: its chapters, its template sentences, its figures.

Each of the three is content, so the only authority on it is this book's configuration
and manuscript: the cases bind a fixture book that declares them, then check that the
one rule reading all three turns them into findings, and that the two placeholders it
asks for instead are not findings.

Reading is tested separately from judging: a book that declares nothing, or one whose
manuscript is gone, answers empty instead of raising — a gate that cannot read a
declaration must not take the whole run down with it.
"""

from __future__ import annotations

import importlib
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

# 模板句与词表是书的配置，不是工具链的知识：夹具用中性的说法，真实书自己声明。
PHRASE = "速览框"
VOCABULARY = ("Store", "存储引擎")

_BOOK_TOML_PATH = "data/book/book.toml"
DECLARED_TOML = (
    _fixture.BOOK_TOML
    + f'\n[figures]\ntemplate_phrases = ["{PHRASE}"]\n'
    + "\n[toolchain]\nbook_vocabulary = ["
    + ", ".join(f'"{word}"' for word in VOCABULARY)
    + "]\n"
)
# 只留封面：书声明得少，但仍然是这本书，读出来的答案应是空的而不是异常。
BARE_TOML = _fixture.BOOK_TOML.replace('    "ch1-test.md",\n    "ch2-test.md",\n', "")

# 三行各写一个这本书的声明：章节名、模板句、手稿里真有的图号。
HARDCODED = 'path = "ch2-test.md"\n' + f'label = "{PHRASE}"\n' + "见 图 2-1 的连接方式\n"
# 这个判据自己要求的两个占位符：形状相同，但不是这本书的任何一个声明。
PLACEHOLDERS = 'path = "ch1-topic.md"\n' + 'caption = "图 X-Y"\n'


class BookDeclarationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        previous_env = os.environ.get("BOOK_ROOT")
        config = importlib.import_module("lib._config")
        previous_cfg = config.current()
        self.root = _fixture.build_book(self.tmp.name, extra={_BOOK_TOML_PATH: DECLARED_TOML})
        self.mod = self.bind(self.root)
        # 夹具的配置进了进程：先把它按原样换回来，再让临时目录被删掉
        self.addCleanup(importlib.import_module("lib._config").reset, previous_cfg)
        if previous_env is None:
            self.addCleanup(os.environ.pop, "BOOK_ROOT", None)
        else:
            self.addCleanup(os.environ.__setitem__, "BOOK_ROOT", previous_env)

    def bind(self, root: str):
        """Point the process at ``root`` and hand back the module that reads it."""
        _fixture.refresh_config(root)
        return importlib.reload(importlib.import_module("lib._bookdecl"))

    def test_a_chapter_a_template_sentence_and_a_figure_are_each_a_problem(self):
        problems = self.mod.book_declaration_problems("src/example.py", HARDCODED)
        self.assertEqual(len(problems), 3, problems)
        self.assertIn(
            'src/example.py:1: hardcodes a chapter of this book ("ch2-test.md")', problems[0]
        )
        self.assertIn("[figures] template_phrases", problems[1])
        self.assertIn("src/example.py:3: hardcodes a figure number of this book", problems[2])

    def test_the_placeholders_the_rule_names_are_not_problems(self):
        self.assertEqual(self.mod.book_declaration_problems("src/example.py", PLACEHOLDERS), [])

    def test_the_checker_itself_never_finds_its_own_placeholders(self):
        self.assertEqual(
            self.mod.book_declaration_problems("src/check.py", HARDCODED, is_self=True), []
        )

    def test_chapters_and_template_sentences_are_read_from_the_declaration(self):
        # 封面是脚手架给每本书的约定，不是这本书的内容，所以它不在章节里
        self.assertEqual(self.mod.chapter_stems(), ("ch1-test", "ch2-test"))
        self.assertEqual(self.mod.template_phrases(), (PHRASE,))

    def test_a_book_that_declares_nothing_yields_empty_tuples(self):
        bare_root = _fixture.build_book(
            os.path.join(self.tmp.name, "bare"), extra={_BOOK_TOML_PATH: BARE_TOML}
        )
        bare = self.bind(bare_root)
        self.assertEqual(bare.chapter_stems(), ())
        self.assertEqual(bare.template_phrases(), ())
        # 完全没有 book.toml：读不到配置，也要答"这本书没有声明"而不是把运行打断
        nowhere = self.bind(os.path.join(self.tmp.name, "nowhere"))
        self.assertEqual(nowhere.chapter_stems(), ())
        self.assertEqual(nowhere.template_phrases(), ())

    def test_figure_numbers_are_read_from_the_manuscript_captions(self):
        manuscript = os.path.join(self.root, "data", "manuscript")
        self.assertEqual(self.mod.manuscript_figure_ids(manuscript), frozenset({"1-1", "2-1"}))

    def test_a_missing_manuscript_declares_no_figures(self):
        self.assertEqual(
            self.mod.manuscript_figure_ids(os.path.join(self.tmp.name, "gone")), frozenset()
        )

    def test_a_cjk_term_matches_inside_prose_and_a_latin_one_keeps_its_boundaries(self):
        cjk = self.mod.vocabulary_pattern("存储引擎")
        self.assertTrue(cjk.search("数据库存储引擎的实现"))
        latin = self.mod.vocabulary_pattern("Store")
        self.assertTrue(latin.search("Store 类负责写入"))
        self.assertIsNone(latin.search("StoreHouse"))
        self.assertIsNone(latin.search("MVStore"))

    def test_the_vocabulary_is_the_books_own_list(self):
        self.assertEqual(self.mod.book_vocabulary(), VOCABULARY)


if __name__ == "__main__":
    unittest.main()
