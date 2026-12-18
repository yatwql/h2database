#!/usr/bin/env python3
"""release.py: the four subcommands, the dirty-tree refusal, the manifest."""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:infra", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "release")

    def run_main(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = self.mod.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def publish_args(self, **overrides) -> argparse.Namespace:
        base = {"title": "", "allow_dirty": False}
        base.update(overrides)
        return argparse.Namespace(**base)

    def build_artifacts(self, *omit: str) -> None:
        """Put the delivered files in `dist/`: a manifest records what shipped."""
        dist = self.mod._config.DIST_DIR
        os.makedirs(dist, exist_ok=True)
        for name in self.mod.artifacts():
            if name in omit:
                continue
            with open(os.path.join(dist, name), "wb") as fh:
                fh.write(b"%PDF-1.4")

    # -- git helpers -----------------------------------------------------
    def test_a_missing_git_reports_nothing_instead_of_raising(self):
        with mock.patch.object(self.mod.subprocess, "run", side_effect=OSError("no git")):
            self.assertEqual(self.mod.git("status"), "")
        with mock.patch.object(self.mod.subprocess, "run", side_effect=OSError("no git")):
            self.assertFalse(self.mod.tree_is_dirty())

    def test_a_failing_git_command_is_empty(self):
        done = subprocess.CompletedProcess(["git"], 1, stdout="x", stderr="")
        with mock.patch.object(self.mod.subprocess, "run", return_value=done):
            self.assertEqual(self.mod.git("status"), "")

    def test_a_dirty_tree_is_detected(self):
        done = subprocess.CompletedProcess(["git"], 0, stdout=" M bookwright/x\n", stderr="")
        with mock.patch.object(self.mod.subprocess, "run", return_value=done):
            self.assertTrue(self.mod.tree_is_dirty())

    # -- manifest --------------------------------------------------------
    def test_the_manifest_records_every_built_artifact(self):
        self.build_artifacts()
        payload = self.mod.write_manifest("测试发布")
        with open(payload, encoding="utf-8") as fh:
            manifest = json.load(fh)
        self.assertEqual(manifest["title"], "测试发布")
        self.assertIn("context", manifest)
        self.assertEqual(manifest["release_version"], manifest["context"]["tool"])
        self.assertEqual(sorted(manifest["artifacts"]), sorted(self.mod.artifacts()))

    def test_the_manifest_hashes_the_artifacts_that_were_built(self):
        self.build_artifacts()
        built = self.mod.artifacts()[0]
        with open(self.mod.write_manifest(), encoding="utf-8") as fh:
            manifest = json.load(fh)
        self.assertEqual(manifest["artifacts"][built]["bytes"], 8)
        self.assertEqual(len(manifest["artifacts"][built]["sha256"]), 64)

    def test_the_manifest_skips_an_empty_artifact(self):
        self.build_artifacts()
        empty = self.mod.artifacts()[0]
        with open(os.path.join(self.mod._config.DIST_DIR, empty), "wb"):
            pass
        with open(self.mod.write_manifest(), encoding="utf-8") as fh:
            manifest = json.load(fh)
        self.assertNotIn(empty, manifest["artifacts"])

    def test_an_empty_declared_version_is_refused(self):
        with mock.patch.object(self.mod._config, "versions", return_value={"tool": ""}):
            with self.assertRaises(self.mod._errors.ToolError):
                self.mod.declared_version()

    def test_a_branch_that_cannot_be_read_is_empty(self):
        with mock.patch.object(self.mod, "git", side_effect=self.mod._errors.ToolError("no git")):
            self.assertEqual(self.mod.current_branch(), "")

    def test_changelog_section_reads_the_changelog(self):
        folder = os.path.join(self.mod._config.DOCS_DIR, "managements")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "changelog.md")
        self.assertFalse(self.mod.changelog_section("0.9"))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("## [0.9]\n")
        self.assertTrue(self.mod.changelog_section("0.9"))
        self.assertFalse(self.mod.changelog_section("1.0"))

    def test_archive_release_runs_the_archive_script(self):
        done = subprocess.CompletedProcess(args=[], returncode=3)
        with mock.patch.object(self.mod.subprocess, "run", return_value=done) as run:
            self.assertEqual(self.mod.archive_release("0.9"), 3)
        argv = run.call_args.args[0]
        self.assertTrue(argv[1].endswith("docs_archive.py"))
        self.assertEqual(argv[2:], ["--version", "0.9"])

    def test_publish_refuses_a_version_that_breaks_the_naming_rule(self):
        with (
            mock.patch.object(self.mod, "tree_is_dirty", return_value=False),
            mock.patch.object(self.mod, "current_branch", return_value="master"),
            mock.patch.object(self.mod, "declared_version", return_value="0.9-dev"),
        ):
            code, _out, err = self.run_main("publish")
        self.assertEqual(code, 2)
        self.assertIn("master", err)

    def test_the_manifest_refuses_a_missing_artifact(self):
        gone = self.mod.artifacts()[-1]
        self.build_artifacts(gone)
        with self.assertRaises(self.mod._errors.ToolError) as caught:
            self.mod.write_manifest("t")
        # a precondition, not a step failure: nothing was recorded
        self.assertEqual(caught.exception.exit_code, 2)
        self.assertIn(gone, caught.exception.message)
        self.assertFalse(os.path.isfile(self.mod.manifest_path()))

    # -- commands --------------------------------------------------------
    def test_the_record_is_named_after_the_toolchain_and_nothing_else(self):
        """A general toolchain must not borrow the book's version for its own release.

        The book and the source are inputs it happens to be pointed at; changing either
        cannot change what version of the toolchain shipped.
        """
        versions = self.mod._config.versions()
        self.assertEqual(self.mod.release_version(), str(versions["tool"]))
        name = os.path.basename(self.mod.manifest_path())
        self.assertEqual(name, f"release-{versions['tool']}.json")
        doc_version = str(versions["doc"])
        self.assertNotRegex(name, rf"(?<!\d){re.escape(doc_version)}(?!\d)")

    def test_the_book_version_is_context_not_identity(self):
        self.build_artifacts()
        self.mod.write_manifest("t")
        with open(self.mod.manifest_path(), encoding="utf-8") as handle:
            payload = json.load(handle)
        self.assertEqual(payload["release_version"], self.mod._config.versions()["tool"])
        self.assertNotIn("versions", payload)  # the flat block that mixed the three
        self.assertEqual(payload["context"]["doc"], self.mod._config.versions()["doc"])

    def test_status_lists_versions_and_artifacts(self):
        code, out, _err = self.run_main("status")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("versions :", out)
        self.assertIn("dist     :", out)

    def test_gate_delegates_to_the_p2_runner(self):
        with mock.patch.object(self.mod, "run_runner", return_value=0) as runner:
            code, _out, _err = self.run_main("gate")
        self.assertEqual(code, 0)
        runner.assert_called_once_with("p2")

    def test_run_runner_spawns_the_check_runner_and_returns_its_code(self):
        done = subprocess.CompletedProcess(args=[], returncode=7)
        with mock.patch.object(self.mod.subprocess, "run", return_value=done) as run:
            code = self.mod.run_runner("p2")
        self.assertEqual(code, 7)
        argv = run.call_args.args[0]
        self.assertTrue(argv[1].endswith("check_runner.py"), argv)
        self.assertEqual(argv[2:], ["--mode", "p2"])

    def test_the_release_script_reports_through_the_error_wrapper(self):
        code, out = _fixture.run_inproc(self.root, "release.py", "status")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("versions :", out)

    def test_manifest_rewrites_the_file(self):
        self.build_artifacts()
        code, out, _err = self.run_main("manifest")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("manifest :", out)

    def test_publish_refuses_a_dirty_tree(self):
        with mock.patch.object(self.mod, "tree_is_dirty", return_value=True):
            code, _out, err = self.run_main("publish")
        self.assertEqual(code, 2)
        self.assertIn("working tree is dirty", err)

    def test_publish_stops_when_the_gate_fails(self):
        with (
            mock.patch.object(self.mod, "tree_is_dirty", return_value=False),
            mock.patch.object(self.mod, "run_runner", return_value=1),
        ):
            code, _out, err = self.run_main("publish")
        self.assertEqual(code, 1)
        self.assertIn("release gate failed", err)

    def test_publish_writes_the_manifest_and_names_the_next_step(self):
        self.build_artifacts()
        with (
            mock.patch.object(self.mod, "tree_is_dirty", return_value=False),
            mock.patch.object(self.mod, "run_runner", return_value=0),
            mock.patch.object(self.mod, "changelog_section", return_value=True),
            mock.patch.object(self.mod, "archive_release", return_value=0),
        ):
            code, out, _err = self.run_main("publish", "--title", "定版")
        self.assertEqual(code, 0, out[-400:])
        self.assertIn("manifest :", out)
        self.assertIn("git tag -a", out)

    def test_publish_refuses_a_release_whose_artifact_is_missing(self):
        gone = self.mod.artifacts()[-1]
        self.build_artifacts(gone)
        with (
            mock.patch.object(self.mod, "tree_is_dirty", return_value=False),
            mock.patch.object(self.mod, "run_runner", return_value=0),
            mock.patch.object(self.mod, "changelog_section", return_value=True),
        ):
            with self.assertRaises(self.mod._errors.ToolError) as caught:
                self.run_main("publish", "--title", "定版")
        self.assertEqual(caught.exception.exit_code, 2)
        self.assertIn(gone, caught.exception.message)
        self.assertFalse(os.path.isfile(self.mod.manifest_path()))

    def test_publish_may_run_from_a_dirty_tree_when_asked(self):
        self.build_artifacts()
        with (
            mock.patch.object(self.mod, "tree_is_dirty", return_value=True),
            mock.patch.object(self.mod, "run_runner", return_value=0),
            mock.patch.object(self.mod, "changelog_section", return_value=True),
            mock.patch.object(self.mod, "archive_release", return_value=0),
        ):
            code, out, _err = self.run_main("publish", "--allow-dirty")
        self.assertEqual(code, 0, out[-400:])


class DevSuffixTest(unittest.TestCase):
    """The release naming rule is enforced by the publish script, not only by a document."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp()), "release")

    def tmp(self):
        import tempfile

        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        return holder.name

    def test_dev_must_carry_the_suffix(self):
        self.assertEqual(len(self.mod.version_problems("dev", "0.8")), 1)
        self.assertEqual(self.mod.version_problems("dev", "0.8-dev"), [])

    def test_master_must_not_carry_the_suffix(self):
        self.assertEqual(len(self.mod.version_problems("master", "0.8-dev")), 1)
        self.assertEqual(self.mod.version_problems("master", "0.8"), [])

    def test_any_other_branch_is_not_judged(self):
        self.assertEqual(self.mod.version_problems("", "0.8"), [])
        self.assertEqual(self.mod.version_problems("feature/x", "0.8-dev"), [])

    def test_the_release_name_is_the_declared_version(self):
        # the suffix is removed by the release commit, not by the script: a manifest
        # records what its tree says
        with mock.patch.object(self.mod, "declared_version", lambda: "0.9-dev"):
            self.assertEqual(self.mod.release_version(), "0.9-dev")


class PublishArchiveTest(unittest.TestCase):
    """publish files the release away; a manual step would be a skipped step."""

    def setUp(self):
        import argparse
        import tempfile

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(root, "release")
        self.args = argparse.Namespace(title="t", allow_dirty=True)

    def test_a_missing_changelog_section_stops_publish_before_anything_is_written(self):
        with (
            mock.patch.object(self.mod, "declared_version", lambda: "9.9"),
            mock.patch.object(self.mod, "current_branch", lambda: "master"),
            mock.patch.object(self.mod, "changelog_section", lambda _v: False),
            mock.patch.object(self.mod, "run_runner", lambda _m: 0),
        ):
            self.assertEqual(self.mod.cmd_publish(self.args), 2)

    def test_a_failed_archive_withholds_the_tag_hint(self):
        import contextlib
        import io

        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "declared_version", lambda: "9.9"),
            mock.patch.object(self.mod, "current_branch", lambda: "master"),
            mock.patch.object(self.mod, "changelog_section", lambda _v: True),
            mock.patch.object(self.mod, "run_runner", lambda _m: 0),
            mock.patch.object(self.mod, "write_manifest", lambda _t: "m.json"),
            mock.patch.object(self.mod, "archive_release", lambda _v: 1),
            contextlib.redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.cmd_publish(self.args), 1)
        self.assertNotIn("git tag", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
