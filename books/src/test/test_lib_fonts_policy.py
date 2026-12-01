#!/usr/bin/env python3
"""The font policy: built-in defaults, host scan, configuration, and the print rule."""

from __future__ import annotations

import importlib
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


class PrintEmbeddableTest(unittest.TestCase):
    def setUp(self):
        self.fonts = importlib.import_module("lib.fonts")

    def test_a_true_type_family_can_be_embedded(self):
        # DejaVu ships as single-face TrueType everywhere this suite runs; when a host
        # lacks it the case is meaningless rather than failing
        if not self.fonts.index().get("DejaVu Sans"):
            self.skipTest("DejaVu Sans is not installed")
        self.assertTrue(self.fonts.is_print_embeddable("DejaVu Sans"))

    def test_a_collection_or_cff_family_cannot(self):
        entries = self.fonts.index().get("Noto Sans CJK SC") or []
        if not entries or not all(entry["collection"] for entry in entries):
            self.skipTest("no collection-only CJK family installed")
        self.assertFalse(self.fonts.is_print_embeddable("Noto Sans CJK SC"))

    def test_an_unknown_family_cannot(self):
        self.assertFalse(self.fonts.is_print_embeddable("No Such Family"))

    def test_the_print_stack_names_only_embeddable_families(self):
        stack = self.fonts.print_stack()
        for name in ("Noto Sans CJK SC", "Source Han Sans SC"):
            if self.fonts.index().get(name) and not self.fonts.is_print_embeddable(name):
                self.assertNotIn(f'"{name}"', stack.split(", sans-serif")[0] or "")

    def test_a_configured_family_is_judged_by_the_same_rule(self):
        candidates = ("DejaVu Sans", "Noto Sans CJK SC")
        stack = self.fonts.print_stack(candidates, "sans-serif")
        if self.fonts.index().get("Noto Sans CJK SC") and not self.fonts.is_print_embeddable(
            "Noto Sans CJK SC"
        ):
            self.assertNotIn("Noto Sans CJK SC", stack)


class PolicyDefaultsTest(unittest.TestCase):
    def setUp(self):
        self.fonts = importlib.import_module("lib.fonts")

    def test_the_defaults_are_book_agnostic(self):
        # no book name, no repository name: the built-in list is a typographic opinion
        for name in self.fonts.DEFAULT_SANS + self.fonts.DEFAULT_MONO:
            self.assertNotIn("h2", name.lower())

    def test_a_portable_stack_is_declared_not_resolved(self):
        stack = self.fonts.portable_stack("sans")
        self.assertTrue(stack.endswith("sans-serif"))
        self.assertIn("Noto Sans CJK SC", stack)


class AdvanceProbeTest(unittest.TestCase):
    """The geometric counterpart of measuring a rendered page: the faces' own advances."""

    def setUp(self):
        self.fonts = importlib.import_module("lib.fonts")

    def test_a_sample_measures_the_same_twice(self):
        sample = "这是一个样本句子，含 English 与 code_123。"
        first = self.fonts.mean_advance_em(tuple(self.fonts.DEFAULT_SANS), sample)
        if not first:
            self.skipTest("no installed face can be measured on this host")
        second = self.fonts.mean_advance_em(tuple(self.fonts.DEFAULT_SANS), sample)
        self.assertEqual(first, second)
        self.assertGreater(first, 0.3)
        self.assertLess(first, 1.5)

    def test_nothing_installed_measures_nothing(self):
        self.assertEqual(self.fonts.mean_advance_em(("No Such Family",), "abc"), 0.0)

    def test_an_empty_sample_has_no_advance(self):
        self.assertEqual(self.fonts.mean_advance_em(tuple(self.fonts.DEFAULT_SANS), ""), 0.0)


class StylesheetRolesTest(unittest.TestCase):
    """The four font roles are bound in one place, so print cannot name a missing var."""

    def setUp(self):
        self.shell = importlib.import_module("html_shell")

    def test_every_role_is_defined(self):
        css = self.shell.style()
        for role in ("--font-sans", "--font-mono", "--font-print-sans", "--font-print-mono"):
            self.assertIn(f"{role}:", css)

    def test_the_print_rule_uses_the_print_roles(self):
        css = self.shell.style()
        self.assertIn("var(--font-print-sans)", css)
        self.assertIn("var(--font-print-mono)", css)


class PrintFaceRuleTest(unittest.TestCase):
    """The face, not the file suffix, decides whether a family can be embedded."""

    def setUp(self):
        self.fonts = importlib.import_module("lib.fonts")

    def _with_entry(self, face):
        entry = [{"collection": False, "path": "/fonts/custom.otf"}]
        return (
            mock.patch.object(self.fonts, "index", return_value={"Custom": entry}),
            mock.patch.object(self.fonts, "_open_face", return_value=face),
        )

    def test_an_outline_face_is_embeddable_whatever_the_suffix(self):
        index_patch, face_patch = self._with_entry({"glyf": object()})
        with index_patch, face_patch:
            self.assertTrue(self.fonts.is_print_embeddable("Custom"))

    def test_a_face_without_true_type_outlines_is_not(self):
        index_patch, face_patch = self._with_entry({"CFF ": object()})
        with index_patch, face_patch:
            self.assertFalse(self.fonts.is_print_embeddable("Custom"))

    def test_a_stack_with_nothing_embeddable_still_names_the_candidates(self):
        with mock.patch.object(self.fonts, "is_print_embeddable", return_value=False):
            stack = self.fonts.print_stack(("Imaginary Sans",), "sans-serif")
        self.assertIn("Imaginary Sans", stack)


if __name__ == "__main__":
    unittest.main()
