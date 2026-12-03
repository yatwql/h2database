#!/usr/bin/env python3
"""Every `BOOK_*` environment variable the code reads is registered in the docs.

An environment variable is a second way into the configuration, and the registry that
gates the config keys (`config_schema`) knows nothing about it. Two switches added for a
release decision were documented nowhere for a while; this keeps the next one from
following them.
"""

from __future__ import annotations

import glob
import os
import re
import unittest

TAGS = ("layer:infra", "tier:fast")

BOOK_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.join(BOOK_ROOT, "src", "python")
REGISTRY = os.path.join(BOOK_ROOT, "docs", "managements", "technical.md")

# `os.environ.get(NAME` / `os.environ[NAME` with any quoting between: the quote
# characters themselves are what a pattern written through a shell heredoc keeps
# mangling, so the pattern steps over them instead of naming them.
READ_RE = re.compile(r"os\.environ(?:\.get)?[\[(][^A-Za-z]*(BOOK_[A-Z_]+)")
DOC_RE = re.compile(r"(BOOK_[A-Z_]+)")


class EnvRegistryTest(unittest.TestCase):
    def test_every_variable_the_code_reads_is_documented(self):
        used: set[str] = set()
        for path in glob.glob(os.path.join(TOOLS, "**", "*.py"), recursive=True):
            with open(path, encoding="utf-8") as handle:
                used.update(READ_RE.findall(handle.read()))
        with open(REGISTRY, encoding="utf-8") as handle:
            documented = set(DOC_RE.findall(handle.read()))
        self.assertTrue(used, "the scan found no variables; the pattern went stale")
        self.assertEqual(sorted(used - documented), [])


if __name__ == "__main__":
    unittest.main()
