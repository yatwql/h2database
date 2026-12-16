#!/usr/bin/env python3
"""The pre-push hint: mixed pushes name splittable domains and their narrow tiers."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

PUSH_HINT = __import__("lib._push_hint", fromlist=["x"])

TOOLCHAIN_ROOT = os.path.dirname(os.path.dirname(_fixture.TOOLS_DIR))
REPO_ROOT = os.path.dirname(TOOLCHAIN_ROOT)


def sample_domain_of(path: str) -> str:
    """Classify the sample paths the way the live table does."""
    if path.startswith("bookwright/docs/"):
        return "docs"
    if path.startswith("bookwright/src/test/"):
        return "tests"
    if path.startswith("bookwright/data/config/"):
        return "config"
    if path.startswith("bookwright/src/python/"):
        return "code"
    if path.startswith("bookwright/books/"):
        return "manuscript"
    return "infra"


class RunnerImportTest(unittest.TestCase):
    def test_runner_imports_check_runner_for_its_domain_table(self):
        self.assertTrue(hasattr(PUSH_HINT.runner(), "domain_of"))


class HintTextTest(unittest.TestCase):
    """What the mixed-push hint says, and when it stays silent."""

    def test_a_mixed_push_names_the_domains_and_their_narrow_tiers(self):
        text = PUSH_HINT.hint(
            ["bookwright/docs/manuals/how-to-use.md", "bookwright/src/python/make.py"],
            sample_domain_of,
        )
        self.assertIn("工具链文档", text)
        self.assertIn("--mode docs", text)
        self.assertIn("工具链代码", text)
        self.assertIn("--mode p0", text)
        self.assertIn("p1", text)
        self.assertIn("--estimate", text)
        self.assertLess(text.index("--mode docs"), text.index("--mode p0"))

    def test_every_splittable_domain_appears_with_its_tier(self):
        paths = [
            "bookwright/docs/a.md",
            "bookwright/books/book-a/manuscript/ch1.md",
            "bookwright/data/config/base.json",
            "bookwright/src/test/test_a.py",
            "bookwright/src/python/make.py",
        ]
        text = PUSH_HINT.hint(paths, sample_domain_of)
        for domain, (label, mode) in PUSH_HINT.DOMAIN_TIERS.items():
            with self.subTest(domain=domain):
                self.assertIn(label, text)
                self.assertIn(domain, text)
                self.assertIn(f"--mode {mode}", text)

    def test_a_single_domain_push_prints_no_hint(self):
        for path in (
            "bookwright/docs/a.md",
            "bookwright/books/book-a/manuscript/ch1.md",
            "bookwright/data/config/base.json",
            "bookwright/src/test/test_a.py",
            "bookwright/src/python/make.py",
        ):
            with self.subTest(path=path):
                self.assertEqual(PUSH_HINT.hint([path], sample_domain_of), "")

    def test_infrastructure_only_prints_no_hint(self):
        self.assertEqual(PUSH_HINT.hint([".github/workflows/bookwright.yml"], sample_domain_of), "")
        self.assertEqual(
            PUSH_HINT.hint([".github/workflows/x.yml", "pyproject.toml"], sample_domain_of), ""
        )

    def test_one_narrow_domain_with_infrastructure_is_not_splittable(self):
        paths = [".github/workflows/bookwright.yml", "bookwright/docs/a.md"]
        self.assertEqual(PUSH_HINT.hint(paths, sample_domain_of), "")

    def test_an_empty_push_prints_no_hint(self):
        self.assertEqual(PUSH_HINT.hint([], sample_domain_of), "")


class HintMainTest(unittest.TestCase):
    """The hook entry point prints only when `pushed_files` is mixed."""

    def run_main(self, paths):
        fake = mock.Mock()
        fake.domain_of.side_effect = sample_domain_of
        out = io.StringIO()
        with (
            mock.patch.object(PUSH_HINT, "pushed_files", return_value=list(paths)),
            mock.patch.object(PUSH_HINT, "runner", return_value=fake),
            redirect_stdout(out),
        ):
            code = PUSH_HINT.main()
        return code, out.getvalue()

    def test_mixed_push_prints_the_hint_and_succeeds(self):
        code, out = self.run_main(["bookwright/docs/a.md", "bookwright/src/python/make.py"])
        self.assertEqual(code, 0)
        self.assertIn("--mode docs", out)
        self.assertIn("--mode p0", out)

    def test_single_domain_push_prints_nothing_and_succeeds(self):
        code, out = self.run_main(["bookwright/docs/a.md"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")

    def test_infrastructure_push_prints_nothing_and_succeeds(self):
        code, out = self.run_main([".github/workflows/bookwright.yml"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")


class TierPinningTest(unittest.TestCase):
    """The hint's tier table must match the classification `--mode auto` runs."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.runner = _fixture.load_module(self.root, "check_runner")
        self.hint = _fixture.load_module(self.root, "_push_hint", "lib")

    def fragment(self, domain: str) -> str:
        for prefix, name in self.runner.domain_rows():
            if name == domain:
                return prefix + "x.md"
        raise AssertionError(f"no prefix for {domain}")

    def pick(self, path: str) -> str:
        with (
            mock.patch.object(self.runner, "pushed_files", return_value=[path]),
            mock.patch.object(self.runner, "changed_files", return_value=[]),
        ):
            return self.runner.auto_mode()

    def test_each_domain_names_the_tier_auto_mode_picks(self):
        for domain, (_label, mode) in self.hint.DOMAIN_TIERS.items():
            with self.subTest(domain=domain):
                path = self.fragment(domain)
                self.assertEqual(self.runner.domain_of(path), domain)
                self.assertEqual(self.pick(path), mode)


class HookWiringTest(unittest.TestCase):
    """The pre-push hook runs the hint before the runner, not instead of it."""

    def test_pre_push_invokes_the_hint_before_auto_mode(self):
        path = os.path.join(REPO_ROOT, ".githooks", "pre-push")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("_push_hint.py", text)
        self.assertIn("--mode auto", text)
        self.assertLess(
            text.index("_push_hint.py"), text.index('exec "$PYTHON" "$RUNNER" --mode auto')
        )


if __name__ == "__main__":
    unittest.main()
