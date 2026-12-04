#!/usr/bin/env python3
"""Every environment variable the code reads is registered in the docs.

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
READ_RE = re.compile(r"os\.environ(?:\.get)?[\[(][^A-Za-z]*([A-Z][A-Z0-9_]{2,})")
DOC_RE = re.compile(r"([A-Z][A-Z0-9_]{2,})")


# The toolchain's own switches, by prefix. Locale and terminal variables (LANG,
# NO_COLOR, LOCALAPPDATA …) are read too, and they belong to the environment rather
# than to this configuration surface — listing them here would be noise, not a contract.
OWNED_PREFIXES = ("BOOK_", "BOOKS_", "EPUBCHECK_")


def owned(names) -> set[str]:
    return {name for name in names if name.startswith(OWNED_PREFIXES)}


def variables() -> set[str]:
    """The toolchain's own switches, as the sources read them."""
    used: set[str] = set()
    for path in glob.glob(os.path.join(TOOLS, "**", "*.py"), recursive=True):
        with open(path, encoding="utf-8") as handle:
            used |= owned(READ_RE.findall(handle.read()))
    return used


class EnvRegistryTest(unittest.TestCase):
    def test_every_variable_the_code_reads_is_documented(self):
        used = variables()
        with open(REGISTRY, encoding="utf-8") as handle:
            documented = owned(DOC_RE.findall(handle.read()))
        self.assertTrue(used, "the scan found no variables; the pattern went stale")
        self.assertEqual(sorted(used - documented), [])

    def test_the_weld_cache_switch_is_read_by_name(self):
        # it was read through a module constant, which this prefix scan cannot resolve:
        # the switch was documented, but nothing kept the documentation true
        self.assertIn("BOOK_WELD_CACHE", variables())


if __name__ == "__main__":
    unittest.main()
