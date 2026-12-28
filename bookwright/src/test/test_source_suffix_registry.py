#!/usr/bin/env python3
"""The `[sources].suffixes` tables must follow the adapter registry.

`ingest/languages/` is the adapter registry: registering an analyzer there is what
makes a language analysable. Two shipped tables answer the same question — the
packaged default a book may opt into (`lib/_defaults/base.json`) and the one a new
book is scaffolded with (`core/scaffold.py`) — and neither of them can derive the
list: `lib` and `core` may not import `ingest` (technical.md §2.3). So the drift is
caught here: a registered analyzer with a suffix missing from either table fails,
which is the only way the lag becomes red instead of silent.
"""

import json
import os
import sys
import unittest
from unittest import mock

TAGS = ("layer:ingest", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
sys.path.insert(0, os.path.join(TOOLS_DIR, "lib"))

from ingest import languages  # noqa: E402 - the path above makes the toolchain importable
from lib import _config  # noqa: E402


def registry_suffixes() -> dict[str, str]:
    """Language -> the one suffix its config entry names, derived from the registry.

    An analyzer may recognise several suffixes (`kotlin` reads `.kt` and `.kts`); the
    config table names the primary one, which is the first the adapter declares.
    """
    return {name: analyzer.suffixes[0] for name, analyzer in sorted(languages.ANALYZERS.items())}


def packaged_suffixes() -> dict[str, str]:
    """`lib/_defaults/base.json [sources] suffixes` — what an opted-in book inherits."""
    with open(_config.default_path("base.json"), encoding="utf-8") as handle:
        return dict(json.load(handle)["sources"]["suffixes"])


def scaffolded_suffixes() -> dict[str, str]:
    """The suffix table `bookctl new` writes into a fresh book's `base.json`.

    The base config on disk is read from the packaged default rather than from
    whichever book the process happens to be pointed at: the table this test
    compares is the one a *new* book gets, so it must not change with the book
    that is open.
    """
    from core import scaffold

    config = scaffold._config

    def packaged(*parts: str) -> str:
        return config.default_path(*parts)

    # Patch the module object `scaffold` itself resolves, not whatever `lib._config`
    # this test imported: a fixture book leaves the two pointing at different books.
    with mock.patch.object(config, "config_path", packaged):
        return dict(scaffold._base_config()["sources"]["suffixes"])


class SuffixTableTest(unittest.TestCase):
    def test_the_packaged_table_names_exactly_the_registered_analyzers(self):
        self.assertEqual(packaged_suffixes(), registry_suffixes())

    def test_the_scaffolded_table_names_exactly_the_registered_analyzers(self):
        self.assertEqual(scaffolded_suffixes(), registry_suffixes())

    def test_registering_an_adapter_with_a_new_suffix_is_noticed(self):
        """The check has to fail on drift, not on the tree as it happens to be."""

        class CobolAnalyzer:
            suffixes = (".cob", ".cbl")

        drifted = dict(languages.ANALYZERS, cobol=CobolAnalyzer)
        with mock.patch.dict(languages.ANALYZERS, drifted, clear=True):
            expected = registry_suffixes()
        self.assertEqual(expected["cobol"], ".cob")
        self.assertNotEqual(packaged_suffixes(), expected)
        self.assertNotEqual(scaffolded_suffixes(), expected)


if __name__ == "__main__":
    unittest.main()
