#!/usr/bin/env python3
"""Shared lexical helpers for the language analyzers, tested in isolation."""

from __future__ import annotations

import importlib
import os
import sys
import unittest

TAGS = ("layer:ingest", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

_syntax = importlib.import_module("ingest.languages._syntax")


class LexicalScanTest(unittest.TestCase):
    def test_comments_and_strings_are_blanked_and_line_numbers_stay(self):
        text = 'int a = 1; // 注释\nchar *s = "throw x";\n/* block\ncomment */\nint b = 2;\n'
        code, comments = _syntax.scan(text, _syntax.LexicalSpec(strings=('"', "'")))
        self.assertEqual([row[0] for row in comments], [1, 3])
        self.assertEqual(comments[0][1], "注释")
        self.assertTrue(comments[1][2])
        self.assertNotIn("throw", code)
        self.assertEqual(code.count("\n"), text.count("\n"))
        self.assertIn("int b = 2;", code)

    def test_multiline_and_custom_literals_are_handled(self):
        text = 'package p\nval s = """abc // not comment"""\nval t = `x`\n// real comment\nfun f() = 1\n'
        code, comments = _syntax.scan(
            text, _syntax.LexicalSpec(strings=('"',), multiline=('"""', "`"))
        )
        self.assertEqual([row[1] for row in comments], ["real comment"])
        self.assertIn("fun f() = 1", code)

    def test_literal_end_hook_can_claim_a_language_specific_literal(self):
        def hook(text: str, i: int) -> int | None:
            if text.startswith("R#", i):
                end = text.find("#", i + 2)
                return len(text) if end < 0 else end + 1
            return None

        code, _comments = _syntax.scan(
            'let s = R#"panic!"#;\npanic!("x");\n',
            _syntax.LexicalSpec(strings=('"',), literal_end=hook),
        )
        self.assertEqual(code.count("panic!"), 1)
        self.assertIn("panic!", code)

    def test_nested_block_comments_keep_the_code_after_them(self):
        text = "fun f() = 1 /* outer /* inner */ still outer */\nfun g() = 2\n"
        code, comments = _syntax.scan(
            text, _syntax.LexicalSpec(strings=('"',), nested_block_comments=True)
        )
        self.assertEqual(len(comments), 1)
        self.assertIn("fun f() = 1", code)
        self.assertIn("fun g() = 2", code)

    def test_line_continuation_extends_a_line_comment_over_the_next_line(self):
        text = "// keep going \\\nstill a comment\nint x = 1;\n"
        code, comments = _syntax.scan(text, _syntax.LexicalSpec(line_continuation=True))
        self.assertEqual(len(comments), 1)
        self.assertIn("int x = 1;", code)
        self.assertNotIn("comment", code)


class RuleRowsTest(unittest.TestCase):
    def test_consecutive_line_comments_merge_into_one_rule_row(self):
        comments = [(1, "Widget must never", False), (2, "be nil", False), (4, "plain note", False)]
        rows = _syntax.rule_rows(comments)
        self.assertEqual(rows, [{"line": 1, "text": "Widget must never be nil"}])

    def test_block_comment_rows_carry_their_own_line_and_words_drive_the_filter(self):
        comments = [(3, "This must hold", True), (8, "just a note", True)]
        rows = _syntax.rule_rows(comments, ("must",))
        self.assertEqual(rows, [{"line": 3, "text": "This must hold"}])
        self.assertTrue(_syntax.states_rule("必须保持", ("必须",)))
        self.assertFalse(_syntax.states_rule("普通注释", ("必须",)))

    def test_first_quoted_returns_an_empty_string_when_nothing_is_quoted(self):
        self.assertEqual(_syntax.first_quoted('throw new Error("boom: x");'), "boom: x")
        self.assertEqual(_syntax.first_quoted("no literal here"), "")

    def test_rule_row_anchors_to_the_line_carrying_the_rule_word(self):
        comments = [
            (238, "Rollback closes the transaction. Read-only", False),
            (239, "transactions must be rolled back and not committed.", False),
        ]
        rows = _syntax.rule_rows(comments)
        self.assertEqual(
            rows,
            [
                {
                    "line": 239,
                    "text": "Read-only transactions must be rolled back and not committed.",
                }
            ],
        )

    def test_rationale_rows_keep_source_reasons_and_dotted_identifiers(self):
        comments = [
            (10, "Free the old pages. This will overestimate", False),
            (11, "the size but not underestimate it (which would be bad).", False),
            (14, "Set the flag to syscall.O_DIRECT to avoid trashing the cache.", False),
        ]
        rows = _syntax.rationale_rows(comments, "tx.go")
        self.assertTrue(any("overestimate" in row["text"] for row in rows))
        self.assertTrue(any("syscall.O_DIRECT" in row["text"] for row in rows))
        self.assertTrue(all(row["rel"] == "tx.go" and row["line"] > 0 for row in rows))


class DocBeforeTest(unittest.TestCase):
    def test_line_comment_block_above_a_declaration_is_its_doc(self):
        text = "// Package p does things.\npackage p\n\n// DB must close.\ntype DB struct{}\n"
        _code, comments = _syntax.scan(text)
        self.assertEqual(_syntax.doc_before(text, comments, 2), "Package p does things.")
        self.assertEqual(_syntax.doc_before(text, comments, 5), "DB must close.")
        self.assertEqual(_syntax.doc_before(text, comments, 4), "")

    def test_block_comment_ending_above_a_declaration_is_its_doc(self):
        text = "/*\nPackage p stores rows.\n\nMore.\n*/\npackage p\n"
        _code, comments = _syntax.scan(text, _syntax.LexicalSpec())
        self.assertEqual(_syntax.doc_before(text, comments, 6), "Package p stores rows. More.")

    def test_directive_lines_are_skipped_and_rust_markers_are_stripped(self):
        text = "//go:build linux\n// Package p.\npackage p\n"
        _code, comments = _syntax.scan(text)
        self.assertEqual(_syntax.doc_before(text, comments, 3), "Package p.")
        rust = "/// A widget.\npub struct Widget;\n"
        _code, comments = _syntax.scan(rust)
        self.assertEqual(_syntax.doc_before(rust, comments, 2, doc_markers="/!"), "A widget.")

    def test_comment_lines_covers_block_comments_to_their_end(self):
        text = "a\n/* two\nlines */\nb\n"
        _code, comments = _syntax.scan(text)
        self.assertEqual(_syntax.comment_lines(text, comments), {2, 3})


class LanguageLexicalBoundaryTest(unittest.TestCase):
    def test_python_rule_comments_ignore_hash_inside_strings(self):
        py = importlib.import_module("ingest.languages.python")
        text = 'DOC = """\n# must not count\n"""\n# Engine must stay closed.\nVALUE = 1\n'
        rows = py._rule_comments(text)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["line"], 4)
        self.assertIn("must stay closed", rows[0]["text"])

    def test_rust_raw_strings_and_attributes_keep_boundaries(self):
        rust = importlib.import_module("ingest.languages.rust")
        text = 'let raw = r##"// not comment"##;\n// Real rule.\n#[derive(Debug)]\n#[cfg(feature = "x")]\n/// Docs.\npub struct X;\n'
        code, comments = _syntax.scan(text, rust._SPEC)
        self.assertNotIn("not comment", code)
        self.assertIn("Real rule.", [row[1] for row in comments])
        self.assertEqual(rust._item_doc(text, comments, 6, ""), "Docs.")


if __name__ == "__main__":
    unittest.main()
