"""An artifact snapshot freezes built files, which are mostly binary."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

_snapshot = __import__("manuscript.snapshot", fromlist=["import_artifacts", "link", "verify"])
import_artifacts = _snapshot.import_artifacts
import_snapshot = _snapshot.import_snapshot
link = _snapshot.link
verify = _snapshot.verify


class ArtifactSnapshotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "book")
        os.makedirs(os.path.join(self.root, "data", "snapshots"))
        os.makedirs(os.path.join(self.root, "data", "config"))
        self.source = os.path.join(self.tmp.name, "edition")
        os.makedirs(self.source)
        # a binary file, because that is what a PDF or an EPUB is
        with open(os.path.join(self.source, "book.pdf"), "wb") as handle:
            handle.write(b"%PDF-1.4\n\xa0\xb1\xb2 binary payload\n")
        with open(os.path.join(self.source, "book.md"), "w", encoding="utf-8") as handle:
            handle.write("# 一\n\n正文\n")
        self._env = os.environ.get("BOOK_ROOT")
        os.environ["BOOK_ROOT"] = self.root
        _snapshot.SNAPSHOT_ROOT = os.path.join(self.root, "data", "snapshots")

    def tearDown(self):
        if self._env is None:
            os.environ.pop("BOOK_ROOT", None)
        else:
            os.environ["BOOK_ROOT"] = self._env

    def test_artifacts_are_frozen_and_verified_by_hash(self):
        self.assertEqual(import_artifacts(self.source, "ref", "2026-06-15"), 0)
        manifest_path = os.path.join(_snapshot.snapshot_dir("2026-06-15", "ref"), "manifest.json")
        with open(manifest_path, encoding="utf-8") as handle:
            manifest = json.load(handle)
        self.assertEqual(manifest["kind"], "artifacts")
        self.assertEqual(sorted(manifest["files"]), ["book.md", "book.pdf"])
        self.assertEqual(verify("2026-06-15-ref"), 0)

    def test_a_changed_artifact_fails_verification(self):
        self.assertEqual(import_artifacts(self.source, "ref2", "2026-06-15"), 0)
        path = os.path.join(_snapshot.snapshot_dir("2026-06-15", "ref2"), "artifacts", "book.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("# 改过\n")
        self.assertEqual(verify("2026-06-15-ref2"), 1)

    def test_an_existing_artifact_snapshot_is_not_overwritten(self):
        self.assertEqual(import_artifacts(self.source, "ref3", "2026-06-15"), 0)
        self.assertEqual(import_artifacts(self.source, "ref3", "2026-06-15"), 2)

    def test_a_missing_source_is_refused(self):
        self.assertEqual(
            import_artifacts(os.path.join(self.tmp.name, "nope"), "ref4", "2026-06-15"), 2
        )

    def test_merged_digest_is_empty_when_the_artifacts_directory_is_missing(self):
        target = os.path.join(self.root, "data", "snapshots", "no-artifacts")
        os.makedirs(target)
        self.assertEqual(_snapshot._merged_digest(target), "")

    def test_merged_digest_ignores_files_that_are_not_markdown(self):
        target = os.path.join(self.root, "data", "snapshots", "binary-only")
        os.makedirs(os.path.join(target, "artifacts"))
        with open(os.path.join(target, "artifacts", "book.pdf"), "wb") as handle:
            handle.write(b"%PDF-1.4")
        self.assertEqual(_snapshot._merged_digest(target), "")

    def test_a_subdirectory_in_the_source_is_not_frozen(self):
        os.makedirs(os.path.join(self.source, "images"))
        self.assertEqual(import_artifacts(self.source, "ref5", "2026-06-15"), 0)
        with open(
            os.path.join(_snapshot.snapshot_dir("2026-06-15", "ref5"), "manifest.json"),
            encoding="utf-8",
        ) as handle:
            manifest = json.load(handle)
        self.assertEqual(sorted(manifest["files"]), ["book.md", "book.pdf"])


class CompanionsTest(unittest.TestCase):
    """Two snapshots of one edition stay two directories, and say so on both sides."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "book")
        os.makedirs(os.path.join(self.root, "data", "snapshots"))
        os.makedirs(os.path.join(self.root, "data", "config"))
        self.source = os.path.join(self.tmp.name, "edition")
        os.makedirs(self.source)
        with open(os.path.join(self.source, "book.md"), "w", encoding="utf-8") as handle:
            handle.write("# 一\n")
        self._env = os.environ.get("BOOK_ROOT")
        os.environ["BOOK_ROOT"] = self.root
        _snapshot.SNAPSHOT_ROOT = os.path.join(self.root, "data", "snapshots")

    def tearDown(self):
        if self._env is None:
            os.environ.pop("BOOK_ROOT", None)
        else:
            os.environ["BOOK_ROOT"] = self._env

    def manifest(self, label: str) -> dict:
        path = os.path.join(_snapshot.snapshot_dir("2026-12-04", label), "manifest.json")
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    def test_link_is_recorded_on_both_sides(self):
        import_artifacts(self.source, "accepted", "2026-12-04")
        import_artifacts(self.source, "manuscript", "2026-12-04")
        self.assertEqual(link("accepted", "manuscript"), 0)
        self.assertEqual(self.manifest("accepted")["companions"], ["manuscript"])
        self.assertEqual(self.manifest("manuscript")["companions"], ["accepted"])
        self.assertEqual(verify("accepted"), 0)
        self.assertEqual(verify("manuscript"), 0)

    def manuscript_snapshot(self, label: str = "manuscript") -> str:
        """A real manuscript snapshot: the pair needs chapters on one side and built files
        on the other, and the batch digest of each is computed from those two shapes."""
        folder = os.path.join(self.tmp.name, "chapters")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "ch1-test.md"), "w", encoding="utf-8") as handle:
            handle.write("# 一\n\n正文。\n")
        self.assertEqual(import_snapshot(folder, label, "2026-12-04"), 0)
        return label

    def test_the_pair_records_one_batch_id_on_both_sides(self):
        # the date in two directory names is not evidence that they came from one build;
        # the batch block is: a manuscript digest and the digest of the merged markdown
        import_artifacts(self.source, "accepted", "2026-12-04")
        self.manuscript_snapshot()
        self.assertEqual(link("accepted", "manuscript"), 0)
        left = self.manifest("accepted")["batch"]
        right = self.manifest("manuscript")["batch"]
        self.assertEqual(left["id"], right["id"])
        self.assertEqual(left["merged_sha256"], right["merged_sha256"])
        self.assertEqual(verify("accepted"), 0)

    def test_a_snapshot_from_another_batch_fails_verification(self):
        import_artifacts(self.source, "accepted", "2026-12-04")
        self.manuscript_snapshot()
        self.assertEqual(link("accepted", "manuscript"), 0)
        path = os.path.join(_snapshot.snapshot_dir("2026-12-04", "manuscript"), "manifest.json")
        with open(path, encoding="utf-8") as handle:
            manifest = json.load(handle)
        manifest["batch"]["id"] = "anotherbatch"
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, ensure_ascii=False)
        self.assertEqual(verify("accepted"), 1)

    def test_an_artifacts_batch_with_a_different_merged_digest_fails_verification(self):
        import_artifacts(self.source, "accepted", "2026-12-04")
        self.manuscript_snapshot()
        self.assertEqual(link("accepted", "manuscript"), 0)
        path = os.path.join(_snapshot.snapshot_dir("2026-12-04", "accepted"), "manifest.json")
        with open(path, encoding="utf-8") as handle:
            manifest = json.load(handle)
        manifest["batch"]["merged_sha256"] = "0" * 64
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, ensure_ascii=False)
        self.assertEqual(verify("accepted"), 1)

    def test_a_manuscript_batch_that_matches_its_files_passes_verification(self):
        import_artifacts(self.source, "accepted", "2026-12-04")
        self.manuscript_snapshot()
        self.assertEqual(link("accepted", "manuscript"), 0)
        self.assertEqual(verify("manuscript"), 0)

    def test_a_manuscript_batch_with_a_different_files_digest_fails_verification(self):
        import_artifacts(self.source, "accepted", "2026-12-04")
        self.manuscript_snapshot()
        self.assertEqual(link("accepted", "manuscript"), 0)
        path = os.path.join(_snapshot.snapshot_dir("2026-12-04", "manuscript"), "manifest.json")
        with open(path, encoding="utf-8") as handle:
            manifest = json.load(handle)
        manifest["batch"]["manuscript_sha256"] = "0" * 64
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, ensure_ascii=False)
        self.assertEqual(verify("manuscript"), 1)

    def test_a_missing_companion_fails_verification(self):
        import_artifacts(self.source, "alone", "2026-12-04")
        path = os.path.join(_snapshot.snapshot_dir("2026-12-04", "alone"), "manifest.json")
        with open(path, encoding="utf-8") as handle:
            manifest = json.load(handle)
        manifest["companions"] = ["gone"]
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, ensure_ascii=False, indent=2, sort_keys=True)
        self.assertEqual(verify("alone"), 1)

    def test_a_one_sided_record_fails_verification(self):
        import_artifacts(self.source, "first", "2026-12-04")
        import_artifacts(self.source, "second", "2026-12-04")
        self.assertEqual(link("first", "second"), 0)
        path = os.path.join(_snapshot.snapshot_dir("2026-12-04", "second"), "manifest.json")
        with open(path, encoding="utf-8") as handle:
            manifest = json.load(handle)
        manifest["companions"] = []
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, ensure_ascii=False, indent=2, sort_keys=True)
        self.assertEqual(verify("first"), 1)

    def test_the_same_label_twice_is_refused(self):
        import_artifacts(self.source, "twin", "2026-12-04")
        self.assertEqual(link("twin", "2026-12-04-twin"), 2)

    def test_an_unknown_label_is_refused_before_anything_is_written(self):
        import_artifacts(self.source, "known", "2026-12-04")
        self.assertEqual(link("known", "no-such-snapshot"), 2)
        self.assertNotIn("companions", self.manifest("known"))

    def test_a_manifest_without_a_label_falls_back_to_its_directory_name(self):
        import_artifacts(self.source, "unlabelled", "2026-12-04")
        path = os.path.join(_snapshot.snapshot_dir("2026-12-04", "unlabelled"), "manifest.json")
        with open(path, encoding="utf-8") as handle:
            manifest = json.load(handle)
        manifest.pop("label")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, ensure_ascii=False, indent=2, sort_keys=True)
        self.assertEqual(_snapshot.label_of(os.path.dirname(path)), "2026-12-04-unlabelled")

    def test_one_snapshot_is_not_a_link(self):
        import_artifacts(self.source, "solo", "2026-12-04")
        self.assertEqual(link("solo"), 2)


if __name__ == "__main__":
    unittest.main()
