#!/usr/bin/env python3
"""Identity facts: the tokens a page may use instead of copying a version by hand."""

from __future__ import annotations

import importlib
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


class FactsTest(unittest.TestCase):
    def setUp(self):
        self.facts = importlib.import_module("lib._facts")

    def test_a_token_becomes_the_configured_value(self):
        filled = self.facts.fill(
            "H2 {{source_version}} · v{{book_version}}",
            {"source_version": "2.5.259-SNAPSHOT", "book_version": "6.6"},
        )
        self.assertEqual(filled, "H2 2.5.259-SNAPSHOT · v6.6")

    def test_an_unknown_token_stays_visible(self):
        # blanking it would hide the mistake; leaving it makes the gate report it
        self.assertEqual(self.facts.fill("{{nope}}", {}), "{{nope}}")

    def test_a_known_token_without_a_value_stays_visible(self):
        self.assertEqual(self.facts.fill("{{book_date}}", {"book_date": ""}), "{{book_date}}")

    def test_remaining_lists_each_token_once(self):
        self.assertEqual(self.facts.remaining("{{a}} {{b}} {{a}}"), ["a", "b"])

    def test_the_facts_read_the_configuration_and_the_digest(self):
        with mock.patch.object(self.facts._config, "VERSION", "9.9"), \
                mock.patch.object(self.facts._source_state, "source_version",
                                  return_value="1.2.3-SNAPSHOT"), \
                mock.patch.object(self.facts._config, "book_updated", return_value="2026-01-01"):
            facts = self.facts.version_facts()
        self.assertEqual(facts["book_version"], "9.9")
        self.assertEqual(facts["book_date"], "2026-01-01")
        self.assertEqual(facts["source_version"], "1.2.3-SNAPSHOT")


if __name__ == "__main__":
    unittest.main()
