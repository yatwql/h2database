#!/usr/bin/env python3
"""Unit tests for the helper functions behind the audits.

These target the pure logic (counting, parsing, clustering, PDF checks) that the
end-to-end tests exercise only indirectly.
"""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture
from _cases import FixtureCase

TAGS = ("layer:audit", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
    for _sub in ("lib", "audit", "manuscript", "render", "ingest"):
        _path = os.path.join(TOOLS_DIR, _sub)
        if _path not in sys.path:
            sys.path.insert(0, _path)


class TestSourceFreshnessHelpers(FixtureCase):
    def test_resolve_and_verify(self):
        sfc = self.module("source_refs")
        with tempfile.TemporaryDirectory() as tmp:
            java = os.path.join(tmp, "MVStore.java")
            with open(java, "w", encoding="utf-8") as fh:
                fh.write("class MVStore {\n  void open() {}\n}\n")
            index = {"MVStore": [java]}
            ref = sfc.Reference("ch1.md", 3, "MVStore", 2)
            resolved = sfc.resolve_references([ref], index)
            self.assertEqual(resolved[0].status, "FOUND")
            checks = sfc.verify_line_numbers(resolved)
            self.assertEqual(checks[0].status, "OK")

    def test_verify_line_numbers_flags_offset(self):
        sfc = self.module("source_refs")
        with tempfile.TemporaryDirectory() as tmp:
            java = os.path.join(tmp, "A.java")
            with open(java, "w", encoding="utf-8") as fh:
                fh.write("class A {}\n")
            index = {"A": [java]}
            resolved = sfc.resolve_references([sfc.Reference("ch.md", 1, "A", 99)], index)
            checks = sfc.verify_line_numbers(resolved)
            self.assertEqual(checks[0].status, "OFFSET")

    def test_missing_class_reported(self):
        sfc = self.module("source_refs")
        resolved = sfc.resolve_references([sfc.Reference("ch.md", 1, "NoSuchClass", 1)], {})
        self.assertEqual(resolved[0].status, "MISSING")

    def test_ambiguous_class_reported(self):
        sfc = self.module("source_refs")
        resolved = sfc.resolve_references(
            [sfc.Reference("ch.md", 1, "Dup", 1)], {"Dup": ["a.java", "b.java"]}
        )
        self.assertEqual(resolved[0].status, "AMBIGUOUS")

    def test_claim_key_is_stable(self):
        sfc = self.module("source_refs")
        a = sfc._claim_key("ch1.md", "MVMap", "open")
        b = sfc._claim_key("ch1.md", "MVMap", "open")
        self.assertEqual(a, b)
        self.assertNotEqual(a, sfc._claim_key("ch2.md", "MVMap", "open"))


class PrefixFallbackTest(unittest.TestCase):
    """An unconfigured package prefix is named as unknown, not left empty."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.build_book(tempfile.mkdtemp()), "source_refs")

    def test_a_missing_prefix_reads_as_unknown(self):
        with mock.patch.dict(self.mod._config.SOURCES, {}, clear=True):
            self.assertEqual(self.mod.package_prefix(), "unknown")

    def test_a_configured_prefix_is_returned(self):
        with mock.patch.dict(self.mod._config.SOURCES, {"package_prefix": "org.x"}):
            self.assertEqual(self.mod.package_prefix(), "org.x")


class SourceFreshnessErrorPaths(FixtureCase):
    """The paths a clean source tree never reaches: unreadable files, bad state."""

    def sfc(self):
        return self.module("source_refs")

    def test_the_project_version_comes_from_the_books_source_resolver(self):
        sfc = self.sfc()
        versioned = mock.Mock()
        versioned.source_version.return_value = "2.3.232"
        with mock.patch.object(sfc._config, "current", return_value=versioned):
            self.assertEqual(sfc.get_project_version(), "2.3.232")
        missing = mock.Mock()
        missing.source_version.return_value = "unknown"
        with mock.patch.object(sfc._config, "current", return_value=missing):
            self.assertEqual(sfc.get_project_version(), "unknown")
        with mock.patch.object(
            sfc._config, "current", side_effect=sfc._config.ConfigError("no source")
        ):
            self.assertEqual(sfc.get_project_version(), "unknown")

    def test_an_unreadable_inventory_reads_as_empty(self):
        sfc = self.sfc()
        broken = self.write("state/source-inventory.json", "{not json")
        with mock.patch.object(sfc._config, "state_path", lambda name: broken):
            self.assertEqual(sfc._preferred_paths(), {})

    def test_an_inventory_class_without_a_rel_path_is_not_preferred(self):
        sfc = self.sfc()
        inventory = self.write(
            "state/source-inventory.json",
            json.dumps(
                {
                    "packages": {
                        "p": {
                            "classes": [
                                {"name": "NoRel"},
                                {"name": "Gone", "rel": "a/Gone.java"},
                            ]
                        }
                    }
                }
            ),
        )
        with mock.patch.object(sfc._config, "state_path", lambda name: inventory):
            self.assertEqual(sfc._preferred_paths(), {"Gone": "a/Gone.java"})

    def test_a_non_source_file_in_the_tree_gets_no_index_entry(self):
        sfc = self.sfc()
        self.write("src/Widget.java", "class Widget {}\n")
        self.write("src/README.md", "docs\n")
        index = sfc.build_class_index(os.path.join(self.tmp.name, "src"))
        self.assertEqual(list(index), ["Widget"])

    def test_a_claim_in_a_missing_chapter_is_skipped(self):
        sfc = self.sfc()
        self.assertEqual(sfc.extract_symbol_claims(["nope.md"], docs_dir=self.tmp.name), [])

    def test_a_claim_against_an_unreadable_class_file_is_not_an_error(self):
        sfc = self.sfc()
        claim = sfc.SymbolClaim("ch1.md", 1, "Gone", "open")
        missing = os.path.join(self.tmp.name, "gone", "Gone.java")
        self.assertEqual(sfc.verify_symbol_claims([claim], {"Gone": [missing]}), [])

    def test_a_member_reference_is_checked_against_the_class_body(self):
        # `Class.member` without parentheses is a field or a constant; nothing checked
        # that shape, so a renamed constant could sit in the text forever
        sfc = self.sfc()
        body = self.write("src/Constants.java", "class Constants {\n    static int LIMIT = 2;\n}\n")
        index = {"Constants": [body]}
        stale = sfc.MemberClaim("ch1.md", 1, "Constants", "TIMEOUT")
        fresh = sfc.MemberClaim("ch1.md", 2, "Constants", "LIMIT")
        self.assertEqual(
            [claim.member for claim, _rel in sfc.verify_member_claims([stale, fresh], index)],
            ["TIMEOUT"],
        )

    def test_a_member_of_an_unknown_class_is_skipped(self):
        sfc = self.sfc()
        claim = sfc.MemberClaim("ch1.md", 1, "ZoneId", "systemDefault")
        self.assertEqual(sfc.verify_member_claims([claim], {}), [])

    def test_an_unreadable_file_raises_with_a_note(self):
        sfc = self.sfc()
        with self.assertRaises(OSError) as raised:
            sfc._count_file_lines(os.path.join(self.tmp.name, "missing.java"))
        self.assertTrue(getattr(raised.exception, "__notes__", []))

    def test_line_verification_skips_the_candidates_it_cannot_read(self):
        sfc = self.sfc()
        good = self.write("A.java", "class A {}\n\n")
        index = {"A": [os.path.join(self.tmp.name, "missing.java"), good]}
        resolved = sfc.resolve_references([sfc.Reference("ch.md", 1, "A", 2)], index)
        self.assertEqual(sfc.verify_line_numbers(resolved)[0].status, "OK")

    def test_line_verification_reports_an_unreadable_file(self):
        sfc = self.sfc()
        index = {"A": [os.path.join(self.tmp.name, "missing.java")]}
        resolved = sfc.resolve_references([sfc.Reference("ch.md", 1, "A", 1)], index)
        self.assertEqual(sfc.verify_line_numbers(resolved)[0].status, "ERROR")

    def test_ambiguous_classes_are_listed_in_the_report(self):
        sfc = self.sfc()
        index = {
            "Dup": [
                os.path.join(self.tmp.name, "a", "Dup.java"),
                os.path.join(self.tmp.name, "b", "Dup.java"),
            ]
        }
        resolved = sfc.resolve_references([sfc.Reference("ch.md", 1, "Dup", 1)], index)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            sfc._print_ambiguous(sfc.verify_line_numbers(resolved), index)
        self.assertIn("AMBIGUOUS class names", buffer.getvalue())

    def test_the_baseline_is_written_and_reported(self):
        sfc = self.sfc()
        buffer = io.StringIO()
        with mock.patch.object(sfc, "save_baseline") as saved, redirect_stdout(buffer):
            self.assertEqual(sfc._record_baseline("base.json", [], "2.3"), 0)
        saved.assert_called_once()
        self.assertIn("baseline updated", buffer.getvalue())

    def test_new_and_known_drift_are_printed_with_hints(self):
        sfc = self.sfc()
        claim = sfc.SymbolClaim("ch1.md", 3, "MVMap", "open")
        args = mock.Mock(suggest=True)
        buffer = io.StringIO()
        with (
            mock.patch.object(sfc, "suggest_renames", return_value=["openMap"]),
            redirect_stdout(buffer),
        ):
            sfc._print_drift(
                [(claim, "MVMap.java")],
                [(claim, "MVMap.java")],
                [(claim, "MVMap.java")],
                args,
                {"MVMap": ["MVMap.java"]},
            )
        text = buffer.getvalue()
        self.assertIn("NEW", text)
        self.assertIn("openMap", text)
        self.assertIn("known", text)
        self.assertIn("refresh baseline", text)

    def test_main_separates_the_baseline_modes_from_the_report(self):
        sfc = self.sfc()
        claim = sfc.SymbolClaim("ch1.md", 3, "MVMap", "open")
        scan = mock.patch.object(sfc, "_scan", return_value=([], [(claim, "MVMap.java")], []))
        index = mock.patch.object(sfc, "_index_or_skip", return_value={"MVMap": ["MVMap.java"]})
        saved = mock.patch.object(sfc, "save_baseline")
        for patcher in (scan, index, saved):
            patcher.start()
            self.addCleanup(patcher.stop)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(sfc.main(["--update-baseline"]), 0)
            self.assertEqual(sfc.main(["--prune"]), 0)
            self.assertEqual(sfc.main([]), 1)
        with (
            mock.patch.object(sfc, "_index_or_skip", side_effect=RuntimeError("boom")),
            redirect_stdout(io.StringIO()),
            mock.patch("sys.stderr", new=io.StringIO()),
        ):
            self.assertEqual(sfc.main([]), 1)


class MemberClaimCoverageTest(unittest.TestCase):
    """The member half of the symbol check, and the classes it must not judge."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "source_refs")

    def test_a_class_with_two_files_is_not_judged(self):
        claim = self.mod.SymbolClaim("ch1.md", 1, "Dup", "run")
        self.assertEqual(
            self.mod.verify_symbol_claims([claim], {"Dup": ["a/Dup.java", "b/Dup.java"]}), []
        )

    def test_member_claims_are_read_from_prose_not_from_fences(self):
        path = os.path.join(self.tmp.name, "ch1.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("`Widget.limit` 是上限。\n\n```java\n`Widget.other`\n```\n")
        names = [
            (c.class_name, c.member)
            for c in self.mod.extract_member_claims(["ch1.md"], docs_dir=self.tmp.name)
        ]
        self.assertEqual(names, [("Widget", "limit")])

    def test_an_unreadable_class_file_is_skipped(self):
        claim = self.mod.MemberClaim("ch1.md", 1, "Gone", "limit")
        missing = os.path.join(self.tmp.name, "gone", "Gone.java")
        self.assertEqual(self.mod.verify_member_claims([claim], {"Gone": [missing]}), [])


class MissingChapterClaimTest(unittest.TestCase):
    """A chapter name that is not on disk contributes no member claims."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "source_refs")

    def test_a_missing_chapter_is_skipped(self):
        self.assertEqual(self.mod.extract_member_claims(["nope.md"], docs_dir=self.tmp.name), [])


class ArtifactClassIndexTest(unittest.TestCase):
    """Dependency/build trees never enter the source-ref class index."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "source")
        os.makedirs(os.path.join(self.root, ".venv", "lib", "python3.13", "site-packages", "PIL"))
        with open(
            os.path.join(
                self.root, ".venv", "lib", "python3.13", "site-packages", "PIL", "Image.py"
            ),
            "w",
            encoding="utf-8",
        ) as fh:
            fh.write("class Image:\n    pass\n")
        for rel in (
            "src/Widget.java",
            "build/lib/src/Widget.java",
            "node_modules/dep/Widget.java",
        ):
            path = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("class Widget {}\n")
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "source_refs")
        with mock.patch.object(self.mod, "suffixes", return_value=[".py", ".java"]):
            self.index = self.mod.build_class_index(self.root)

    def test_virtualenvs_and_build_copies_are_not_indexed(self):
        self.assertEqual(list(self.index), ["Widget"])
        self.assertEqual(self.index["Widget"], [os.path.join(self.root, "src", "Widget.java")])

    def test_a_claim_against_a_pruned_dependency_class_is_not_a_failure(self):
        claim = self.mod.SymbolClaim("ch1.md", 1, "Image", "open")
        self.assertEqual(self.mod.verify_symbol_claims([claim], self.index), [])


class JavaMemberClaimResolutionTest(unittest.TestCase):
    """Overloaded/static members resolve against the named class's declarations."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = os.path.join(self.tmp.name, "src")
        os.makedirs(self.src, exist_ok=True)
        path = os.path.join(self.src, "Set.java")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "public class Set {\n"
                "    public static final int UNBOUNDED = 1;\n"
                "    public static void open() {}\n"
                "    public void open(int value) {}\n"
                "}\n"
            )
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "source_refs")
        self.index = {"Set": [path]}

    def test_overloaded_and_static_symbols_resolve(self):
        fresh = self.mod.SymbolClaim("ch1.md", 1, "Set", "open")
        stale = self.mod.SymbolClaim("ch1.md", 2, "Set", "remove")
        broken = self.mod.verify_symbol_claims([fresh, stale], self.index)
        self.assertEqual([claim.method for claim, _rel in broken], ["remove"])

    def test_static_field_claims_resolve_while_absent_members_fail(self):
        fresh = self.mod.MemberClaim("ch1.md", 1, "Set", "UNBOUNDED")
        stale = self.mod.MemberClaim("ch1.md", 2, "Set", "MISSING")
        broken = self.mod.verify_member_claims([fresh, stale], self.index)
        self.assertEqual([claim.member for claim, _rel in broken], ["MISSING"])

    def test_java_enum_values_and_record_accessors_are_implicit_members(self):
        enum_path = os.path.join(self.src, "CompressionType.java")
        with open(enum_path, "w", encoding="utf-8") as fh:
            fh.write("public enum CompressionType {\n    NONE,\n    GZIP\n}\n")
        record_path = os.path.join(self.src, "Point.java")
        with open(record_path, "w", encoding="utf-8") as fh:
            fh.write("public record Point(int x, int y) {}\n")
        index = {"CompressionType": [enum_path], "Point": [record_path]}
        claims = [
            self.mod.SymbolClaim("ch1.md", 1, "CompressionType", "values"),
            self.mod.SymbolClaim("ch1.md", 2, "CompressionType", "stream"),
            self.mod.SymbolClaim("ch1.md", 3, "Point", "x"),
            self.mod.SymbolClaim("ch1.md", 4, "Point", "z"),
        ]
        broken = self.mod.verify_symbol_claims(claims, index)
        self.assertEqual(
            [(claim.class_name, claim.method) for claim, _rel in broken],
            [("CompressionType", "stream"), ("Point", "z")],
        )


class PythonClassMemberIndexTest(unittest.TestCase):
    """Python class names resolve to their file and members are judged per class."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = os.path.join(self.tmp.name, "src")
        os.makedirs(self.src, exist_ok=True)
        self.path = os.path.join(self.src, "widget.py")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(
                "class Widget:\n"
                "    LIMIT = 2\n"
                "    def __init__(self):\n"
                "        self.state = 1\n"
                "    def run(self):\n"
                "        return 1\n\n"
                "class Other:\n"
                "    def other(self):\n"
                "        return 2\n"
            )
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "source_refs")
        with mock.patch.object(self.mod, "suffixes", return_value=[".py"]):
            self.index = self.mod.build_class_index(self.src)

    def test_the_index_carries_python_class_names_and_file_stems(self):
        self.assertEqual(self.index["Widget"], [self.path])
        self.assertEqual(self.index["Other"], [self.path])
        self.assertEqual(self.index["widget"], [self.path])

    def test_symbol_claims_check_the_named_class_members(self):
        good = self.mod.SymbolClaim("ch1.md", 1, "Widget", "run")
        other = self.mod.SymbolClaim("ch1.md", 2, "Widget", "other")
        broken = self.mod.verify_symbol_claims([good, other], self.index)
        self.assertEqual([claim.method for claim, _rel in broken], ["other"])

    def test_member_claims_include_attributes_and_methods_of_the_class(self):
        claims = [
            self.mod.MemberClaim("ch1.md", 1, "Widget", "LIMIT"),
            self.mod.MemberClaim("ch1.md", 2, "Widget", "state"),
            self.mod.MemberClaim("ch1.md", 3, "Widget", "other"),
        ]
        broken = self.mod.verify_member_claims(claims, self.index)
        self.assertEqual([claim.member for claim, _rel in broken], ["other"])

    def test_member_claims_ignore_python_file_suffixes(self):
        chapter = os.path.join(self.tmp.name, "ch1.md")
        with open(chapter, "w", encoding="utf-8") as fh:
            fh.write("`Widget.py` 是文件名。\n")
        with mock.patch.object(self.mod, "suffixes", return_value=[".py"]):
            self.assertEqual(self.mod.extract_member_claims(["ch1.md"], docs_dir=self.tmp.name), [])

    def test_member_drift_uses_the_member_key(self):
        claim = self.mod.MemberClaim("ch1.md", 3, "Widget", "missing")
        full = self.mod.MemberClaim("ch1.md", 3, "Widget", "missing")
        baseline = {"accepted": [self.mod._claim_key(full.doc_file, full.class_name, full.member)]}
        new, known = self.mod.split_drift([(claim, "widget.py")], baseline)
        self.assertEqual((len(new), len(known)), (0, 1))


if __name__ == "__main__":
    unittest.main()
