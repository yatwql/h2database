#!/usr/bin/env python3
"""Shared lexical helpers for the language analyzers, tested in isolation."""

from __future__ import annotations

import importlib
import os
import re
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

    def test_rule_text_keeps_an_abbreviation_inside_parentheses_balanced(self):
        comments = [
            (12, "The value must encode into a map (i.e. it must be", False),
            (13, "a struct or map).", False),
        ]
        rows = _syntax.rule_rows(comments)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["line"], 12)
        self.assertIn("(i.e. it must be a struct or map).", rows[0]["text"])
        self.assertEqual(rows[0]["text"].count("("), rows[0]["text"].count(")"))

    def test_long_rule_clip_drops_a_stray_closing_paren_but_keeps_the_rule(self):
        sentence = (
            "The kernel refuses to execute the binary when the capability can't be granted "
            "(for example, in containers run with a dropped capability set, or units with an "
            "empty CapabilityBoundingSet), even if the server never binds a privileged port."
        )
        rows = _syntax.rule_rows([(40, sentence, False)])
        self.assertEqual(len(rows), 1)
        self.assertIn("never", rows[0]["text"])
        self.assertEqual(rows[0]["text"].count("("), rows[0]["text"].count(")"))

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
        line_directive = "//line demo.go:12\n// Real doc.\ntype T struct{}\n"
        _code, comments = _syntax.scan(line_directive)
        self.assertEqual(_syntax.doc_before(line_directive, comments, 3), "Real doc.")
        rust = "/// A widget.\npub struct Widget;\n"
        _code, comments = _syntax.scan(rust)
        self.assertEqual(_syntax.doc_before(rust, comments, 2, doc_markers="/!"), "A widget.")

    def test_a_prose_line_starting_with_line_is_not_a_compiler_directive(self):
        text = (
            "// Parse reads the next token if it is on the same\n"
            "// line and if it is a block opening (unquoted;\n"
            "// quoted is regular). Ends here.\n"
            "type T struct{}\n"
        )
        _code, comments = _syntax.scan(text)
        self.assertEqual(
            _syntax.doc_before(text, comments, 4),
            "Parse reads the next token if it is on the same line and if it is a "
            "block opening (unquoted; quoted is regular). Ends here.",
        )

    def test_comment_lines_covers_block_comments_to_their_end(self):
        text = "a\n/* two\nlines */\nb\n"
        _code, comments = _syntax.scan(text)
        self.assertEqual(_syntax.comment_lines(text, comments), {2, 3})


class DocBlockSpecTest(unittest.TestCase):
    """The doc-block base is driven by an adapter's DocSpec, not a language name."""

    def setUp(self):
        self.spec = _syntax.DocSpec(
            block_re=re.compile(r"/\*\*(.*?)\*/", re.S),
            inline_tag_re=re.compile(r"\{@[\w-]+\s+([^}]*)\}"),
            named_tags=("@param",),
        )

    def test_file_doc_picks_the_block_the_adapter_names(self):
        text = "/** first */\n/** second */\nclass A {}\n/** after */\n"
        self.assertEqual(_syntax.file_doc(text, self.spec, module_doc=True), " first ")
        before_type = text.index("class A")
        self.assertEqual(_syntax.file_doc(text, self.spec, before_type), " second ")
        self.assertEqual(_syntax.file_doc(text, self.spec), " after ")
        self.assertEqual(_syntax.file_doc("class A {}", self.spec), "")

    def test_doc_block_text_reduces_configured_tags_and_anchors_lines(self):
        text = "/**\n * Keep the row.\n * {@code null} must never pass.\n */"
        spans = [(0, len(text))]
        first, words = _syntax.doc_block_text(text, spans, self.spec)
        self.assertEqual(first, 1)
        self.assertEqual(words, "Keep the row. null must never pass.")
        self.assertEqual(
            _syntax.doc_block_lines(text, spans, self.spec),
            [(2, "Keep the row."), (3, "null must never pass.")],
        )

    def test_block_tag_line_keeps_the_member_only_for_configured_tags(self):
        self.assertEqual(
            _syntax.tag_line("@param data the row", ("@param",)), "@param data: the row"
        )
        self.assertEqual(_syntax.tag_line("@note keep this"), "@note: keep this")
        self.assertEqual(_syntax.tag_line("@note"), "@note")

    def test_another_languages_line_comment_spelling_uses_the_same_block_grouping(self):
        spec = _syntax.DocSpec(
            block_re=re.compile(r"/\*\*([\s\S]*?)\*/"),
            line_comment="##",
        )
        text = "## first line\n## second line\ntype Row\n"
        spans = [(0, len("## first line")), (14, 14 + len("## second line"))]
        first, parts = _syntax.doc_block_parts(text, spans, spec)
        self.assertEqual(first, 1)
        self.assertEqual(parts, ["first line", "second line"])


class FailureSpecTest(unittest.TestCase):
    """Failure rows and reasons are configured per language by FailureSpec."""

    def test_a_language_plugs_in_its_own_failure_patterns_and_mode(self):
        spec = _syntax.FailureSpec(
            throw_re=re.compile(r"\braise\s+([A-Z]\w*)"),
            throws_re=re.compile(r"\braises\s+([A-Z]\w*(?:\s*;\s*[A-Z]\w*)*)"),
            reason_rules=(
                _syntax.ReasonRule(re.compile(r"code=([A-Z_]+)")),
                _syntax.ReasonRule(re.compile(r"\.(\w+)\s*\("), after_throw=True),
                _syntax.ReasonRule(re.compile(r'"((?:[^"\\]|\\.)*)"'), clip=13),
            ),
            throw_mode="raise",
            throws_mode="throws",
            throws_separator=";",
        )
        code_lines = [
            (4, 'raise ValueError(code=BAD_ROW, "message")'),
            (8, 'raise OSError.get("x")'),
            (12, 'raise Error("hello world this is long")'),
            (14, "def f() raises One; Two"),
        ]
        spoken = [
            (4, 'raise ValueError(code=BAD_ROW, "message")'),
            (8, 'raise OSError.get("x")'),
            (12, 'raise Error("hello world this is long")'),
        ]
        rows = _syntax.failure_rows(code_lines, spoken, "pkg/mod.py", spec)
        self.assertEqual(
            rows[0],
            {
                "type": "ValueError",
                "mode": "raise",
                "reason": "BAD_ROW",
                "rel": "pkg/mod.py",
                "line": 4,
            },
        )
        self.assertEqual(rows[1]["reason"], "get")
        self.assertEqual(rows[2]["reason"], "hello world…")
        self.assertEqual(
            [(row["type"], row["mode"], row["reason"]) for row in rows[3:]],
            [("One", "throws", ""), ("Two", "throws", "")],
        )

    def test_a_failure_without_a_configured_reason_rule_keeps_an_empty_reason(self):
        spec = _syntax.FailureSpec(throw_re=re.compile(r"\bthrow\s+([A-Z]\w*)"))
        rows = _syntax.failure_rows([(2, "throw Oops()")], None, "a.py", spec)
        self.assertEqual(
            rows,
            [{"type": "Oops", "mode": "throw", "reason": "", "rel": "a.py", "line": 2}],
        )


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
