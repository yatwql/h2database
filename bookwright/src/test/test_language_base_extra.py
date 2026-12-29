#!/usr/bin/env python3
"""Edge cases for the shared language base and its lexical helpers."""

from __future__ import annotations

import importlib
import os
import sys
import unittest

TAGS = ("layer:ingest", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

_base = importlib.import_module("ingest.languages._base")
_syntax = importlib.import_module("ingest.languages._syntax")


def _unit(name: str, rel: str, line: int, method: str = "run") -> object:
    return _base.Unit(
        name=name,
        file=os.path.basename(rel),
        lines=line + 5,
        public=True,
        kind="type",
        api=[method],
        api_lines={method: line},
        rel=rel,
    )


def _row(entry: str, entry_line: int, call: str, line: int, rel: str) -> dict:
    return {
        "entry": entry,
        "entry_line": entry_line,
        "call": call,
        "line": line,
        "rel": rel,
    }


def _module(package: str, units: list[object], calls: list[dict]) -> object:
    return _base.Module(package=package, path=package, units=units, calls=calls)


class CallPathExtraTest(unittest.TestCase):
    def test_a_direct_self_call_is_not_reported_as_a_chain(self):
        modules = {
            "a": _module(
                "a",
                [_unit("A", "a/A.java", 3)],
                [_row("run", 3, "A.run", 4, "a/A.java")],
            )
        }
        self.assertEqual(_base.resolve_paths(modules, "a"), [])

    def test_a_cycle_stops_once_every_method_has_been_seen(self):
        rel = "a/Cycle.java"
        modules = {
            "a": _module(
                "a",
                [_unit("A", rel, 3), _unit("B", rel, 13, "step")],
                [
                    _row("run", 3, "B.step", 4, rel),
                    _row("step", 13, "A.run", 14, rel),
                ],
            )
        }
        rows = _base.resolve_paths(modules, "a", hops=5)
        self.assertEqual({row["hops"] for row in rows}, {2})
        self.assertEqual({row["sink"] for row in rows}, {"A.run", "B.step"})

    def test_a_bare_unknown_call_is_named_as_the_source_wrote_it(self):
        modules = {
            "a": _module(
                "a",
                [_unit("A", "a/A.java", 3)],
                [_row("run", 3, "orphan", 4, "a/A.java")],
            )
        }
        rows = _base.resolve_paths(modules, "a")
        self.assertEqual(rows[0]["broken_at"], "orphan")
        self.assertEqual(rows[0]["sink"], "orphan")

    def test_following_a_method_uses_its_earliest_call_row(self):
        rel = "a/Flow.java"
        modules = {
            "a": _module(
                "a",
                [
                    _unit("X", rel, 3),
                    _unit("A", rel, 10, "foo"),
                    _unit("B", rel, 20, "one"),
                    _unit("C", rel, 30, "two"),
                ],
                [
                    _row("run", 3, "A.foo", 4, rel),
                    _row("foo", 10, "B.one", 20, rel),
                    _row("foo", 10, "C.two", 5, rel),
                ],
            )
        }
        rows = _base.resolve_paths(modules, "a")
        entry = next(row for row in rows if row["entry_line"] == 3)
        self.assertEqual((entry["sink"], entry["hops"]), ("C.two", 2))

    def test_call_rows_are_matched_to_the_declaration_line_not_only_the_name(self):
        rel = "a/Same.java"
        modules = {
            "a": _module(
                "a",
                [
                    _unit("X", rel, 3),
                    _unit("Y", rel, 10),
                    _unit("Z", rel, 30, "finish"),
                ],
                [
                    _row("run", 3, "Y.run", 4, rel),
                    _row("run", 10, "Z.finish", 11, rel),
                ],
            )
        }
        rows = _base.resolve_paths(modules, "a")
        entry = next(row for row in rows if row["entry_line"] == 3)
        self.assertEqual((entry["sink"], entry["hops"]), ("Z.finish", 2))

    def test_duplicate_method_in_another_package_prefers_the_caller_package(self):
        modules = {
            "bolt": _module(
                "bolt",
                [
                    _unit("node", "node.go", 161),
                    _unit("page", "page.go", 30, "leafPageElement"),
                ],
                [_row("read", 161, "page.leafPageElement", 10, "node.go")],
            ),
            "cmd/bolt": _module(
                "cmd/bolt",
                [_unit("page", "cmd/bolt/main.go", 1494, "leafPageElement")],
                [],
            ),
        }
        rows = _base.resolve_paths(modules, "bolt")
        self.assertEqual(rows[0]["sink_rel"], "page.go")


class CoordinatePathExtraTest(unittest.TestCase):
    def test_a_dotdot_prefixed_directory_inside_the_root_stays_relative(self):
        self.assertEqual(
            _base.coordinate_path("/work/src", "/work/src/..hidden/a.py"),
            "..hidden/a.py",
        )


class FirstSentenceExtraTest(unittest.TestCase):
    def test_cjk_full_stop_ends_the_sentence(self):
        self.assertEqual(_base.first_sentence("Widget 是句柄。它关闭资源。"), "Widget 是句柄。")

    def test_a_closing_quote_or_bracket_stays_with_its_sentence(self):
        self.assertEqual(_base.first_sentence('Returns "yes." Then stops.'), 'Returns "yes."')
        self.assertEqual(_base.first_sentence("See (below.) Next one."), "See (below.)")

    def test_a_dotted_initialism_does_not_end_the_sentence(self):
        self.assertEqual(
            _base.first_sentence("e.g. this works. Next sentence."),
            "e.g. this works.",
        )

    def test_an_abbreviation_dot_inside_parentheses_does_not_end_the_sentence(self):
        text = "A glossary candidate (vs. heading/noise) for terms. Next sentence."
        self.assertEqual(
            _base.first_sentence(text),
            "A glossary candidate (vs. heading/noise) for terms.",
        )

    def test_a_non_positive_limit_returns_nothing(self):
        self.assertEqual(_base.first_sentence("Hello world.", 0), "")
        self.assertEqual(_base.first_sentence("Hello world.", -4), "")


class LexicalExtraTest(unittest.TestCase):
    def test_two_backslashes_before_a_newline_do_not_continue_a_comment(self):
        text = "// note \\\\\nint x = 1;\n"
        code, comments = _syntax.scan(text, _syntax.LexicalSpec(line_continuation=True))
        self.assertIn("int x = 1;", code)
        self.assertEqual(len(comments), 1)

    def test_an_escaped_newline_in_a_non_continued_string_does_not_swallow_code(self):
        text = 'const s = "abc\\\npanic("x")\n'
        code, _comments = _syntax.scan(
            text, _syntax.LexicalSpec(strings=('"', "'"), multiline=("`",))
        )
        self.assertIn("panic(", code)
        self.assertEqual(code.count("\n"), text.count("\n"))

    def test_a_stack_overwriting_literal_hook_cannot_stall_the_scan(self):
        text = 'x = "a" // tail\n'
        code, comments = _syntax.scan(text, _syntax.LexicalSpec(literal_end=lambda _text, _i: 0))
        self.assertEqual([row[1] for row in comments], ["tail"])
        self.assertIn("x =", code)

    def test_continuation_line_comments_cover_and_document_their_span(self):
        text = "// keep going \\\nstill a rule\nint x;\n"
        _code, comments = _syntax.scan(text, _syntax.LexicalSpec(line_continuation=True))
        self.assertEqual(_syntax.comment_lines(text, comments), {1, 2})
        self.assertEqual(_syntax.doc_before(text, comments, 3), "keep going still a rule")

    def test_a_continued_rule_line_merges_with_the_next_comment_line(self):
        text = "// Widget must live \\\nhere\n// always\ndone\n"
        _code, comments = _syntax.scan(text, _syntax.LexicalSpec(line_continuation=True))
        self.assertEqual(
            _syntax.rule_rows(comments),
            [{"line": 3, "text": "Widget must live here always"}],
        )

    def test_nested_block_comments_span_every_line_they_cover(self):
        text = "/* outer /* inner\nstill inner */ outer\n*/\nfun f() = 1\n"
        _code, comments = _syntax.scan(
            text, _syntax.LexicalSpec(strings=('"',), nested_block_comments=True)
        )
        self.assertEqual(_syntax.comment_lines(text, comments), {1, 2, 3})
        self.assertEqual(
            _syntax.doc_before(text, comments, 4), "outer /* inner still inner */ outer"
        )

    def test_block_comments_sharing_a_start_line_keep_their_own_ends(self):
        text = "/* a */ /* b\nc */\nint x;\n"
        _code, comments = _syntax.scan(text)
        self.assertEqual(_syntax.comment_lines(text, comments), {1, 2})
        self.assertEqual(_syntax.doc_before(text, comments, 3), "b c")

    def test_first_quoted_keeps_escaped_quotes_inside_the_literal(self):
        self.assertEqual(
            _syntax.first_quoted('throw new Error("a \\"b\\" c");'),
            'a \\"b\\" c',
        )


class RationaleSpecTest(unittest.TestCase):
    """The adapter declares its rationale lexical spec; the base does not branch on names."""

    def test_the_adapter_attribute_wins_over_its_name(self):
        spec = _syntax.LexicalSpec(line_comment="#", block_start="", block_end="", strings=("'",))

        class Adapter(_base.Analyzer):
            name = "python"
            lexical_spec = spec

        self.assertIs(Adapter().rationale_spec(), spec)

        class Default(_base.Analyzer):
            name = "java"

        self.assertEqual(Default().rationale_spec(), _syntax.LexicalSpec(strings=('"', "'")))

    def test_every_registered_adapter_declares_its_own_spec(self):
        languages = importlib.import_module("ingest.languages")
        for name in sorted(languages.ANALYZERS):
            with self.subTest(language=name):
                self.assertIsNotNone(languages.ANALYZERS[name].lexical_spec)


class UnitApiCountTest(unittest.TestCase):
    def test_every_public_entry_and_line_survives_serialisation(self):
        names = [f"method{index:02d}" for index in range(30)]
        unit = _base.Unit(
            name="Wide",
            file="wide.py",
            lines=40,
            public=True,
            kind="type",
            api=list(reversed(names)),
            api_lines={name: index + 2 for index, name in enumerate(names)},
        )
        payload = unit.as_dict()
        self.assertEqual(payload["api"], names)
        self.assertEqual(len(payload["api_lines"]), 30)
        self.assertEqual(payload["public_methods"], 30)
        self.assertEqual(payload["public_methods"], len(payload["api"]))


if __name__ == "__main__":
    unittest.main()
