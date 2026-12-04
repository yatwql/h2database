#!/usr/bin/env python3
"""Every document gate reads the document tree from `[paths] docs`.

A configuration key has one reader only while the readers ask it: the doc gates used to
re-spell `docs/`, so a book that named its tree anything else was judged against a
directory nobody wrote. Each case moves the fixture book's tree and asks one gate where
it looks — a gate that spells the directory itself answers with the old path.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest

import _fixture

TAGS = ("layer:infra", "tier:fast")

_fixture.ensure_tools_path()

TREE = "documentation"


class DocsRootContractTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        shutil.move(os.path.join(self.root, "docs"), os.path.join(self.root, TREE))
        self.point_docs_at(TREE)
        self.docs = os.path.join(self.root, TREE)

    def point_docs_at(self, name: str) -> None:
        """Name another directory in the fixture book's `[paths] docs`."""
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text.replace('docs = "docs"', f'docs = "{name}"'))

    def load(self, name: str):
        return _fixture.load_module(self.root, name)

    def docs_with(self, root: str, sub: str, name: str) -> str:
        """Write a markdown file into one book's document tree and return its path."""
        path = os.path.join(root, sub, "managements", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(f"# {name}\n")
        return path

    def test_the_document_set_follows_the_book_in_force(self):
        """`doc_files()` answers for the active book, not for the book that imported it.

        The doc gates import this module once and keep calling it while a fixture book or
        the TUI switches the book underneath them; a binding resolved at import time goes
        on reading a tree that may no longer exist.
        """
        first = self.docs_with(self.root, TREE, "only-the-first.md")
        docs = self.load("_docfiles")  # imported while the first book is in force
        self.assertIn(os.path.realpath(first), [os.path.realpath(p) for p in docs.doc_files()])

        second = _fixture.build_book(os.path.join(self.tmp.name, "second"))
        elsewhere = self.docs_with(second, "docs", "only-the-second.md")
        # Loading a module for another book rebinds `lib._config` — the fixture drops the
        # cached module instead of mutating it, which is what a book switch does.
        self.load_module_for(second)
        seen = [os.path.realpath(p) for p in docs.doc_files()]
        self.assertIn(os.path.realpath(elsewhere), seen)
        self.assertNotIn(os.path.realpath(first), seen)

    def load_module_for(self, root: str) -> None:
        """Switch the process to another fixture book, as a fixture case or the TUI does."""
        _fixture.load_module(root, "requirement_trace")

    def test_the_requirement_trace_reads_the_configured_tree(self):
        trace = self.load("requirement_trace")
        self.assertEqual(
            os.path.realpath(trace.managements_dir()),
            os.path.realpath(os.path.join(self.docs, "managements")),
        )

    def test_the_archive_gate_reads_the_configured_tree(self):
        archive = self.load("doc_archive")
        self.assertEqual(
            os.path.realpath(archive.archive_root()),
            os.path.realpath(os.path.join(self.docs, "archive")),
        )

    def test_the_version_gate_reads_the_configured_tree(self):
        versions = self.load("version_consistency")
        path = os.path.join(self.docs, "managements", "moved.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("> 版本：0.5\n")
        self.assertIn(
            os.path.realpath(path),
            [os.path.realpath(p) for p in versions.management_docs()],
        )

    def test_the_growth_ledger_is_named_under_the_configured_tree(self):
        ledger = self.load("_file_length").ledger_rel()
        self.assertEqual(ledger, os.path.join(TREE, "managements", "review-findings.md"))

    def test_the_manual_is_read_where_the_configuration_puts_it(self):
        manual = os.path.join(self.docs, "manuals", "how-to-config.md")
        os.makedirs(os.path.dirname(manual), exist_ok=True)
        with open(manual, "w", encoding="utf-8") as handle:
            handle.write("# 配置\n\nlayout_body_px\n")
        details = [item["detail"] for item in self.load("doc_drift").check_layout_keys()]
        # a manual nobody found explains nothing, and the check would say nothing either
        self.assertTrue(details, "the manual was not read")
        self.assertFalse(any("'layout_body_px'" in detail for detail in details), details)


if __name__ == "__main__":
    unittest.main()
