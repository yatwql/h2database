#!/usr/bin/env python3
"""The inventory merge and the docs-archive CLI: the two paths nothing drove."""

from __future__ import annotations

import datetime
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

RELEASED_CHANGELOG = """# 变更日志
> 版本：v0.1
---

## [0.1] - 2026-01-01

### 变更
- 第一件事
"""
LIVE_CHANGELOG = """# 变更日志
> 版本：v0.2
---

## [0.2] - 开发中（未发布）

### 变更
- 下一件事
"""


def inventory(label_of_root: str, packages: dict, languages=("java",)) -> dict:
    totals = {"packages": len(packages), "files": 0, "lines": 0}
    for info in packages.values():
        totals["files"] += info.get("files", 0)
        totals["lines"] += info.get("lines", 0)
    return {
        "root": label_of_root,
        "languages": list(languages),
        "totals": totals,
        "by_language": {},
        "packages": packages,
    }


class MergeRootsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.digest = _fixture.load_module(self.root, "digest")

    def test_two_trees_keep_both_packages_under_their_label(self):
        merged = self.digest.merge_roots(
            [
                ("main", inventory("main", {"org.a": {"files": 2, "lines": 10}})),
                (
                    "test",
                    inventory(
                        "test", {"org.a": {"files": 1, "lines": 5}}, languages=("java", "python")
                    ),
                ),
            ]
        )
        self.assertEqual(sorted(merged["packages"]), ["main:org.a", "test:org.a"])
        self.assertEqual(merged["packages"]["test:org.a"]["root"], "test")
        self.assertEqual(merged["totals"]["files"], 3)
        self.assertEqual(merged["totals"]["lines"], 15)
        self.assertEqual(merged["languages"], ["java", "python"])
        self.assertEqual(sorted(merged["roots"]), ["main", "test"])
        self.assertEqual(merged["by_root"]["test"]["lines"], 5)

    def test_main_merges_when_the_policy_declares_two_roots(self):
        calls = []

        def fake_digest(root, language=None):
            calls.append(root)
            return inventory(root, {f"org.{os.path.basename(root)}": {"files": 1, "lines": 1}})

        def fake_roots():
            return [{"label": "main", "path": "src/main"}, {"label": "test", "path": "src/test"}]

        book = unittest.mock.MagicMock()
        book.source_roots.return_value = fake_roots()
        # the stand-in book answers for the roots; the state paths still have to be
        # real, because the digest reports what moved since the previous inventory
        book.state_path.side_effect = lambda name: os.path.join(self.root, "data", "state", name)

        buffer = io.StringIO()
        with (
            unittest.mock.patch.object(self.digest, "digest", side_effect=fake_digest),
            unittest.mock.patch.object(
                self.digest._config, "source_tree", side_effect=lambda label: f"/src/{label}"
            ),
            unittest.mock.patch.object(self.digest._config, "current", return_value=book),
            redirect_stdout(buffer),
        ):
            code = self.digest.main(["--out", os.path.join(self.root, "inv.json")])
        self.assertEqual(code, 0, buffer.getvalue()[-400:])
        self.assertEqual(len(calls), 2)
        with open(os.path.join(self.root, "inv.json"), encoding="utf-8") as fh:
            written = json.load(fh)
        self.assertEqual(sorted(written["packages"]), ["main:org.main", "test:org.test"])

    def test_json_mode_prints_only_the_summary(self):
        buffer = io.StringIO()
        with (
            unittest.mock.patch.object(self.digest, "digest", return_value=inventory("main", {})),
            redirect_stdout(buffer),
        ):
            code = self.digest.main(["--json", "--root", "/src/main"])
        self.assertEqual(code, 0)
        payload = json.loads(buffer.getvalue())
        self.assertEqual(sorted(payload), ["by_language", "languages", "root", "totals"])


class DocsArchiveCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.archive = _fixture.load_module(self.root, "docs_archive")
        self.docs = os.path.join(self.root, "docs")
        os.makedirs(os.path.join(self.docs, "managements"), exist_ok=True)

    def write_ledgers(self, changelog: str) -> None:
        for name, text in (
            ("changelog", changelog),
            ("plan", "# 实施与维护计划\n\n## 概述\n\n在办 0 项。\n"),
            ("review-findings", "# 自我审查问题记录\n\n## 当前待处理问题\n"),
        ):
            with open(
                os.path.join(self.docs, "managements", f"{name}.md"), "w", encoding="utf-8"
            ) as fh:
                fh.write(text)

    def test_dry_run_describes_the_moves_without_writing(self):
        self.write_ledgers(RELEASED_CHANGELOG)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.archive.main(
                ["--version", "0.1", "--dry-run", "--date", "2026-01-01", "--docs", self.docs]
            )
        self.assertEqual(code, 0, buffer.getvalue()[-400:])
        self.assertIn("would ", buffer.getvalue())
        self.assertFalse(os.path.isdir(os.path.join(self.docs, "archive", "v0.1")))

    def test_an_unknown_version_is_reported_and_nothing_moves(self):
        self.write_ledgers(LIVE_CHANGELOG)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.archive.main(["--version", "9.9", "--docs", self.docs])
        self.assertEqual(code, 2)
        self.assertIn("error:", buffer.getvalue())

    def test_a_missing_docs_tree_is_an_error_not_a_traceback(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.archive.main(
                ["--version", "0.1", "--docs", os.path.join(self.root, "nope")]
            )
        self.assertEqual(code, 2)
        self.assertIn("error:", buffer.getvalue())


JAVA_WIDGET = """package org.example;

/**
 * A tiny widget with a name.
 */
public class Widget {
    public String describe() {
        return "widget";
    }
}
"""

JAVA_ENGINE = """package org.example.core;

/**
 * The engine that drives the widget.
 */
public class Engine {
    public int run() {
        return 1;
    }
}
"""


class SourceDigestTest(unittest.TestCase):
    """What the digest read, not the version it was told: plain directory, no git."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.tree = os.path.join(self.tmp.name, "src-tree")
        for rel, text in (
            ("org/example/Widget.java", JAVA_WIDGET),
            ("org/example/core/Engine.java", JAVA_ENGINE),
        ):
            self.rewrite(rel, text)
        self.declare(version="2.5.259-SNAPSHOT")
        self.digest = _fixture.load_module(self.root, "digest")
        self.state = _fixture.load_module(self.root, "_source_state")

    def declare(self, **sources) -> None:
        """Point the book at this tree before the modules read the policy."""
        path = os.path.join(self.root, "data", "config", "base.json")
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        payload["sources"].update({"src_main": self.tree, **sources})
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

    def rewrite(self, rel: str, text: str) -> None:
        path = os.path.join(self.tree, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def identity(self) -> str:
        return self.digest.digest(self.tree)["source_digest"]

    def test_one_changed_file_changes_the_digest(self):
        # a plain directory: no repository to believe, the bytes are the identity
        self.assertFalse(os.path.isdir(os.path.join(self.tree, ".git")))
        first = self.identity()
        self.assertRegex(first, r"^[0-9a-f]{8}$")
        self.rewrite("org/example/Widget.java", JAVA_WIDGET.replace('"widget"', '"gadget"'))
        self.assertNotEqual(first, self.identity())

    def test_two_runs_without_an_edit_agree_even_when_the_mtimes_move(self):
        first = self.identity()
        for base, _dirs, files in os.walk(self.tree):
            for name in files:
                os.utime(os.path.join(base, name), (1_000_000, 1_000_000))
        self.assertEqual(first, self.identity())

    def test_the_rows_are_sorted_not_taken_in_the_order_they_come(self):
        module = _fixture.load_module(self.root, "_source_digest")
        paths = [
            os.path.join(base, name) for base, _dirs, files in os.walk(self.tree) for name in files
        ]
        self.assertEqual(
            module.tree_digest(self.tree, paths),
            module.tree_digest(self.tree, list(reversed(paths))),
        )

    def test_a_plain_tree_carries_no_activity(self):
        inventory = self.digest.digest(self.tree)
        self.assertNotIn("activity", inventory["packages"]["org.example"])

    def test_digest_attaches_activity_only_when_collected(self):
        activity = {"org.example": {"commits": 3, "last_change": "2026-01-01"}}
        with unittest.mock.patch.object(self.digest, "collect_activity", return_value=activity):
            inventory = self.digest.digest(self.tree)
        self.assertEqual(inventory["packages"]["org.example"]["activity"], activity["org.example"])
        self.assertNotIn("activity", inventory["packages"]["org.example.core"])

    def test_a_tree_with_nothing_read_is_not_given_an_identity(self):
        module = _fixture.load_module(self.root, "_source_digest")
        self.assertEqual(module.tree_digest(self.tree, []), "")
        # a file the walk listed but the read failed on was not read
        self.assertEqual(
            module.tree_digest(self.tree, [os.path.join(self.tree, "org/gone.java")]), ""
        )

    def test_a_declared_version_that_never_moves_still_reports_the_tree_as_moved(self):
        current = os.path.join(self.root, "data", "state", "source-inventory.json")
        previous = os.path.join(self.root, "data", "state", "source-inventory.prev.json")
        os.makedirs(os.path.dirname(current), exist_ok=True)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.digest.main(["--root", self.tree, "--out", current]), 0)
        with open(current, encoding="utf-8") as fh:
            before = json.load(fh)
        self.assertEqual(before["source_version"], "2.5.259-SNAPSHOT")
        self.assertRegex(before["updated_at"], r"^\d{4}-\d{2}-\d{2}$")
        self.rewrite("org/example/Widget.java", JAVA_WIDGET.replace('"widget"', '"gadget"'))
        with redirect_stdout(buffer):
            self.assertEqual(self.digest.main(["--root", self.tree, "--out", current]), 0)
        with open(current, encoding="utf-8") as fh:
            after = json.load(fh)
        # the declaration and every total the older comparison reads stay put
        self.assertEqual(after["source_version"], before["source_version"])
        self.assertEqual(after["totals"], before["totals"])
        self.assertNotEqual(after["source_digest"], before["source_digest"])
        line, changed = self.state.change_line(current, previous)
        self.assertTrue(changed)
        self.assertIn(before["source_digest"], line)
        self.assertIn(after["source_digest"], line)


class ActivityTest(unittest.TestCase):
    """Git activity parsing: longest package prefix, bounded history, safe fallback."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(os.path.join(self.tmp.name, "book"))
        self.digest = _fixture.load_module(self.root, "digest")

    def test_injected_log_maps_changed_files_to_longest_package_prefix(self):
        packages = {
            "root": {"path": "."},
            "root_test": {"path": "."},
            "cmd/tool": {"path": "cmd/tool"},
        }
        calls: list[list[str]] = []

        def runner(args: list[str]) -> str:
            calls.append(args)
            return "\x1f1700000000\nroot.go\ncmd/tool/main.go\n\x1f1700086400\nroot.go\n"

        tree = os.path.join(self.tmp.name, "tree")
        activity = self.digest.collect_activity(tree, packages, runner=runner)
        self.assertEqual(list(activity), ["cmd/tool", "root", "root_test"])
        self.assertEqual(activity["cmd/tool"]["commits"], 1)
        self.assertEqual(activity["root"]["commits"], 2)
        self.assertEqual(activity["root_test"]["commits"], 2)
        expected = datetime.datetime.fromtimestamp(1700086400, datetime.UTC).date().isoformat()
        self.assertEqual(activity["root"]["last_change"], expected)
        self.assertIn("git", calls[0])
        self.assertIn(os.path.abspath(tree), calls[0])

    def test_a_directory_outside_any_repository_has_no_activity(self):
        plain = os.path.join(self.tmp.name, "plain")
        os.makedirs(plain)
        self.assertEqual(
            self.digest.collect_activity(plain, {"pkg": {"path": "."}}),
            {},
        )

    @unittest.skipUnless(shutil.which("git"), "git executable not available")
    def test_a_temporary_git_repository_yields_counts_and_last_change(self):
        repo = os.path.join(self.tmp.name, "repo")
        os.makedirs(os.path.join(repo, "pkg"))
        os.makedirs(os.path.join(repo, "other"))
        for rel in ("pkg/a.txt", "other/b.txt"):
            with open(os.path.join(repo, rel), "w", encoding="utf-8") as fh:
                fh.write("first\n")

        def git(*args: str, date: str) -> None:
            env = {
                **os.environ,
                "GIT_AUTHOR_DATE": date,
                "GIT_COMMITTER_DATE": date,
            }
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@example.com",
                    "-C",
                    repo,
                    *args,
                ],
                check=True,
                capture_output=True,
                env=env,
            )

        git("init", "-q", date="2024-01-02T03:04:05+00:00")
        git("add", "-A", date="2024-01-02T03:04:05+00:00")
        git("commit", "-q", "-m", "first", date="2024-01-02T03:04:05+00:00")
        with open(os.path.join(repo, "pkg", "a.txt"), "w", encoding="utf-8") as fh:
            fh.write("second\n")
        git("add", "-A", date="2024-02-03T04:05:06+00:00")
        git("commit", "-q", "-m", "second", date="2024-02-03T04:05:06+00:00")

        packages = {"pkg": {"path": "pkg"}, "other": {"path": "other"}}
        activity = self.digest.collect_activity(repo, packages)
        self.assertEqual(
            activity,
            {
                "other": {"commits": 1, "last_change": "2024-01-02"},
                "pkg": {"commits": 2, "last_change": "2024-02-03"},
            },
        )


class WordUnionTest(unittest.TestCase):
    """The union of several word lists, in order and without repeats."""

    def test_a_word_repeated_across_lists_is_kept_once(self):
        mod = _fixture.load_module(_fixture.build_book(tempfile.mkdtemp()), "digest")
        self.assertEqual(
            mod._words((["always", "must"], ["must", "never"])), ["always", "must", "never"]
        )


if __name__ == "__main__":
    unittest.main()
