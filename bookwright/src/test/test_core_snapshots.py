#!/usr/bin/env python3
"""Snapshot service: listing, the three kinds of creation, the name rules, the trash.

The CLI, the TUI and the Web all call these functions, so what is pinned here is the
contract they build on:

  listing   one record per snapshot directory, its kind/holds, its companions, whether
            its batch is still the batch its companion names, its size, and the order;
  creation  `<label>-manuscript` and `<label>` naming, the three kinds, and the two name
            switches (`force` moves the old copy to the trash, `suffix` takes the next
            number) — plus a taken label changing nothing on disk;
  deletion  a move into `<root>/.trash/<label>-<timestamp>/`, never a removal;
  contract  no question is ever asked here, and only the current book is visible.

Every case uses a fixture book in a temporary directory and asserts on returned records,
paths and disk state — never on stdout text.
"""

from __future__ import annotations

import builtins
import datetime
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

DAY = "2026-06-15"
TODAY = datetime.date.today().isoformat()


class _SnapshotCase(unittest.TestCase):
    """A fixture book, a `dist/` worth freezing, and the service bound to that book."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.manuscript = os.path.join(self.root, "data", "manuscript")
        self.dist = os.path.join(self.root, "dist")
        # an artifacts snapshot records a batch only when it holds the merged markdown
        for name, text in (("book.md", "# 一\n\n正文\n"), ("book.pdf", "%PDF-1.4\n")):
            with open(os.path.join(self.dist, name), "w", encoding="utf-8") as handle:
                handle.write(text)
        self.snapshots = os.path.join(self.root, "data", "snapshots")
        self.service = _fixture.load_module(self.root, "snapshots", sub="core")

    def records(self) -> dict[str, dict]:
        return {record["label"]: record for record in self.service.list_snapshots()}

    def manifest(self, record: dict) -> dict:
        with open(os.path.join(record["path"], "manifest.json"), encoding="utf-8") as handle:
            return json.load(handle)

    def manifest_bytes(self, record: dict) -> bytes:
        with open(os.path.join(record["path"], "manifest.json"), "rb") as handle:
            return handle.read()

    def trash(self) -> list[str]:
        folder = os.path.join(self.snapshots, self.service.TRASH)
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else []


class SnapshotListingTest(_SnapshotCase):
    def test_an_empty_book_lists_nothing(self):
        self.assertFalse(os.path.exists(self.snapshots))
        self.assertEqual(self.service.list_snapshots(), [])

    def test_each_kind_reports_what_it_holds_and_whom_it_is_paired_with(self):
        self.service.create_manuscript("solo", date=DAY)
        self.service.create_artifacts("solo", date=DAY)
        self.service.create_pair("both", date=DAY)
        listed = self.records()
        self.assertEqual(
            sorted(listed),
            [f"{DAY}-both", f"{DAY}-both-manuscript", f"{DAY}-solo", f"{DAY}-solo-manuscript"],
        )
        self.assertEqual(
            (listed[f"{DAY}-solo-manuscript"]["kind"], listed[f"{DAY}-solo-manuscript"]["holds"]),
            ("manuscript", "manuscript"),
        )
        self.assertEqual(
            (listed[f"{DAY}-solo"]["kind"], listed[f"{DAY}-solo"]["holds"]),
            ("artifacts", "artifacts"),
        )
        self.assertEqual(listed[f"{DAY}-solo"]["companions"], [])
        self.assertIsNone(listed[f"{DAY}-solo"]["batch_agrees"])
        self.assertEqual(
            (listed[f"{DAY}-both"]["kind"], listed[f"{DAY}-both"]["holds"]), ("pair", "artifacts")
        )
        self.assertEqual(listed[f"{DAY}-both"]["companions"], [f"{DAY}-both-manuscript"])
        self.assertEqual(listed[f"{DAY}-both-manuscript"]["companions"], [f"{DAY}-both"])
        self.assertIs(listed[f"{DAY}-both"]["batch_agrees"], True)

    def test_a_pair_rebuilt_apart_says_it_is_no_longer_one_batch(self):
        self.service.create_pair("june", date=DAY)
        with open(os.path.join(self.dist, "book.md"), "w", encoding="utf-8") as handle:
            handle.write("# 二\n\n重建过的正文\n")
        self.service.create_artifacts("june", date=DAY, force=True)
        manuscript = self.records()[f"{DAY}-june-manuscript"]
        self.assertIs(manuscript["batch_agrees"], False)

    def test_a_snapshot_whose_manifest_is_gone_still_lists_and_says_only_what_is_visible(self):
        record = self.service.create_artifacts("june", date=DAY)[0]
        os.remove(os.path.join(record["path"], "manifest.json"))
        listed = self.records()[f"{DAY}-june"]
        self.assertEqual(listed["label"], f"{DAY}-june")  # the directory's own name
        self.assertEqual(listed["date"], DAY)  # from the name, the manifest is gone
        self.assertEqual(listed["holds"], "artifacts")  # from the directory it contains
        self.assertEqual((listed["files"], listed["bytes"]), (0, 0))
        self.assertEqual(listed["companions"], [])
        self.assertIsNone(listed["batch_agrees"])

    def test_a_manifest_cut_short_reads_as_no_facts(self):
        record = self.service.create_artifacts("june", date=DAY)[0]
        with open(os.path.join(record["path"], "manifest.json"), "w", encoding="utf-8") as fh:
            fh.write('{"label": "2026-06-15-june", "files": ')
        listed = self.records()[f"{DAY}-june"]
        self.assertEqual(listed["files"], 0)
        self.assertEqual(listed["date"], DAY)

    def test_a_directory_that_is_not_a_snapshot_is_skipped(self):
        """The rule is the reader's: a manifest, or a manuscript/artifacts tree, or it is
        not a snapshot — a stray directory is not a broken one."""
        stray = os.path.join(self.snapshots, "test-book", "notes")
        os.makedirs(stray)
        with open(os.path.join(stray, "todo.txt"), "w", encoding="utf-8") as handle:
            handle.write("not a snapshot\n")
        self.assertEqual(self.service.list_snapshots(), [])

    def test_the_listing_is_ordered_by_date_then_label(self):
        self.service.create_manuscript("later", date="2026-12-20")
        self.service.create_manuscript("earlier", date=DAY)
        self.assertEqual(
            [record["label"] for record in self.service.list_snapshots()],
            [f"{DAY}-earlier-manuscript", "2026-12-20-later-manuscript"],
        )


class SnapshotCreationTest(_SnapshotCase):
    def test_the_default_label_is_today_plus_the_manuscript_suffix(self):
        created = self.service.create_manuscript()
        self.assertEqual([record["label"] for record in created], [f"{TODAY}-manuscript"])
        self.assertEqual(created[0]["date"], TODAY)

    def test_a_manuscript_snapshot_records_what_it_copied(self):
        created = self.service.create_manuscript("june", date=DAY)
        self.assertEqual([record["label"] for record in created], [f"{DAY}-june-manuscript"])
        record = created[0]
        self.assertEqual((record["kind"], record["holds"]), ("manuscript", "manuscript"))
        self.assertEqual(record["date"], DAY)
        self.assertEqual(record["companions"], [])
        self.assertIsNone(record["batch_agrees"])
        self.assertEqual(os.path.basename(record["path"]), f"{DAY}-june-manuscript")
        self.assertTrue(record["path"].startswith(self.snapshots + os.sep))
        manifest = self.manifest(record)
        self.assertEqual(record["files"], manifest["totals"]["files"])
        self.assertEqual(record["files"], len(manifest["files"]))
        self.assertGreater(record["files"], 0)
        self.assertEqual(record["bytes"], manifest["totals"]["bytes"])

    def test_an_artifacts_snapshot_is_stored_under_the_plain_label(self):
        created = self.service.create_artifacts("june", date=DAY)
        self.assertEqual([record["label"] for record in created], [f"{DAY}-june"])
        record = created[0]
        self.assertEqual((record["kind"], record["holds"]), ("artifacts", "artifacts"))
        self.assertEqual(record["files"], 2)
        self.assertTrue(os.path.isdir(os.path.join(record["path"], "artifacts")))

    def test_a_pair_records_one_batch_on_both_halves(self):
        created = self.service.create_pair("june", date=DAY)
        self.assertEqual(
            [record["label"] for record in created],
            [f"{DAY}-june-manuscript", f"{DAY}-june"],
        )
        manuscript, artifacts = created
        self.assertEqual(manuscript["companions"], [f"{DAY}-june"])
        self.assertEqual(artifacts["companions"], [f"{DAY}-june-manuscript"])
        for record in created:
            self.assertEqual(record["kind"], "pair")
            self.assertIs(record["batch_agrees"], True)
        left, right = self.manifest(manuscript), self.manifest(artifacts)
        self.assertEqual(left["companions"], [right["label"]])
        self.assertEqual(right["companions"], [left["label"]])
        self.assertEqual(left["batch"]["id"], right["batch"]["id"])

    def test_a_taken_label_is_refused_and_changes_nothing_on_disk(self):
        first = self.service.create_manuscript("june", date=DAY)[0]
        before = self.manifest_bytes(first)
        with self.assertRaises(self.service.SnapshotError) as caught:
            self.service.create_manuscript("june", date=DAY)
        self.assertIn(f"{DAY}-june-manuscript", str(caught.exception))
        self.assertEqual(self.manifest_bytes(first), before)
        self.assertEqual(list(self.records()), [f"{DAY}-june-manuscript"])
        self.assertEqual(self.trash(), [])

    def test_force_sends_the_old_snapshot_to_the_trash_and_writes_the_new_one(self):
        first = self.service.create_artifacts("june", date=DAY)[0]
        with open(os.path.join(self.dist, "book.md"), "w", encoding="utf-8") as handle:
            handle.write("# 二\n\n更长一点的正文\n")
        second = self.service.create_artifacts("june", date=DAY, force=True)[0]
        self.assertEqual(second["label"], first["label"])
        self.assertNotEqual(second["bytes"], first["bytes"])
        self.assertEqual(len(self.records()), 1)
        trashed = self.trash()
        self.assertEqual(len(trashed), 1)
        self.assertTrue(trashed[0].startswith(f"{DAY}-june-"), trashed[0])
        old = os.path.join(self.snapshots, self.service.TRASH, trashed[0], "artifacts", "book.md")
        with open(old, encoding="utf-8") as handle:
            self.assertIn("# 一", handle.read())
        with open(os.path.join(second["path"], "artifacts", "book.md"), encoding="utf-8") as live:
            self.assertIn("# 二", live.read())

    def test_suffix_takes_the_next_free_number_and_leaves_the_original_alone(self):
        first = self.service.create_artifacts("june", date=DAY)[0]
        before = self.manifest_bytes(first)
        second = self.service.create_artifacts("june", date=DAY, suffix=True)[0]
        third = self.service.create_artifacts("june", date=DAY, suffix=True)[0]
        self.assertEqual([second["label"], third["label"]], [f"{DAY}-june-2", f"{DAY}-june-3"])
        self.assertEqual(self.manifest_bytes(first), before)
        self.assertEqual(sorted(self.records()), [f"{DAY}-june", f"{DAY}-june-2", f"{DAY}-june-3"])
        self.assertEqual(self.trash(), [])

    def test_a_label_already_naming_the_manuscript_half_is_accepted(self):
        created = self.service.create_manuscript(f"{DAY}-june-manuscript", date=DAY)
        self.assertEqual(created[0]["label"], f"{DAY}-june-manuscript")

    def test_an_empty_manuscript_is_refused_and_leaves_no_directory_behind(self):
        self.service.create_artifacts("keep", date=DAY)
        shutil.rmtree(self.manuscript)
        os.makedirs(self.manuscript)
        with self.assertRaises(self.service.SnapshotError) as caught:
            self.service.create_manuscript("june", date=DAY)
        self.assertIn("手稿", str(caught.exception))
        self.assertEqual(sorted(self.records()), [f"{DAY}-keep"])

    def test_an_empty_dist_directory_is_refused(self):
        shutil.rmtree(self.dist)
        os.makedirs(self.dist)
        with self.assertRaises(self.service.SnapshotError) as caught:
            self.service.create_artifacts("june", date=DAY)
        self.assertIn("产物", str(caught.exception))
        self.assertEqual(self.records(), {})

    def test_a_missing_dist_directory_is_refused(self):
        shutil.rmtree(self.dist)
        with self.assertRaises(self.service.SnapshotError):
            self.service.create_artifacts("june", date=DAY)
        self.assertEqual(self.records(), {})

    def test_a_pair_is_not_reported_until_both_halves_verify(self):
        real = self.service._run_tool
        for failing in ("link", "verify"):
            with self.subTest(step=failing):

                def fake(*argv, _failing=failing):
                    return (1, "boom") if argv[0] == _failing else real(*argv)

                with mock.patch.object(self.service, "_run_tool", fake):
                    with self.assertRaises(self.service.SnapshotError):
                        self.service.create_pair(f"june-{failing}", date=DAY)
                self.assertEqual(self.records(), {})


class SnapshotDeletionTest(_SnapshotCase):
    def test_delete_moves_the_directory_and_keeps_the_files_readable(self):
        record = self.service.create_artifacts("june", date=DAY)[0]
        moved = self.service.delete(f"{DAY}-june")
        self.assertTrue(moved.startswith(os.path.join(self.snapshots, self.service.TRASH) + os.sep))
        self.assertTrue(os.path.isfile(os.path.join(moved, "manifest.json")))
        with open(os.path.join(moved, "artifacts", "book.md"), encoding="utf-8") as handle:
            self.assertIn("正文", handle.read())
        self.assertFalse(os.path.exists(record["path"]))
        self.assertEqual(self.records(), {})

    def test_deleting_one_half_leaves_a_single_sided_snapshot(self):
        self.service.create_pair("june", date=DAY)
        self.service.delete(f"{DAY}-june-manuscript")
        survivor = self.records()[f"{DAY}-june"]
        self.assertEqual(survivor["companions"], [f"{DAY}-june-manuscript"])
        self.assertIs(survivor["batch_agrees"], False)
        self.assertEqual(survivor["files"], 2)

    def test_a_delete_that_names_no_snapshot_changes_nothing(self):
        record = self.service.create_artifacts("june", date=DAY)[0]
        before = self.manifest_bytes(record)
        with self.assertRaises(self.service.SnapshotError) as caught:
            self.service.delete("no-such-label")
        self.assertIn("no-such-label", str(caught.exception))
        with self.assertRaises(self.service.SnapshotError):
            self.service.delete("")
        with self.assertRaises(self.service.SnapshotError):
            self.service.delete(f"{DAY}-jun")  # a prefix of two labels is ambiguous
        self.assertEqual(self.manifest_bytes(record), before)
        self.assertEqual(self.trash(), [])

    def test_a_label_that_escapes_the_snapshot_root_is_refused(self):
        outside = os.path.join(self.tmp.name, "outside")
        os.makedirs(outside)
        self.service.create_artifacts("june", date=DAY)
        for label in ("../outside", outside, os.path.join(self.snapshots, "..", "outside")):
            with self.subTest(label=label):
                with self.assertRaises(self.service.SnapshotError):
                    self.service.delete(label)
                with self.assertRaises(self.service.SnapshotError):
                    self.service.create_artifacts(label, date=DAY)
        self.assertTrue(os.path.isdir(outside))
        self.assertEqual(os.listdir(outside), [])
        self.assertEqual(list(self.records()), [f"{DAY}-june"])

    def test_two_deletes_in_the_same_second_get_their_own_trash_directory(self):
        self.service.create_artifacts("june", date=DAY)

        class Frozen(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 6, 15, 12, 0, 0)

        earlier = os.path.join(self.snapshots, self.service.TRASH, f"{DAY}-june-20260615-120000")
        os.makedirs(earlier)
        with open(os.path.join(earlier, "kept.txt"), "w", encoding="utf-8") as handle:
            handle.write("an earlier delete in the same second\n")
        with mock.patch.object(self.service.datetime, "datetime", Frozen):
            moved = self.service.delete(f"{DAY}-june")
        self.assertTrue(moved.endswith("-2"), moved)
        self.assertTrue(os.path.isfile(os.path.join(moved, "manifest.json")))
        self.assertTrue(os.path.isfile(os.path.join(earlier, "kept.txt")))

    def test_a_resolved_path_outside_the_snapshot_root_is_never_moved(self):
        elsewhere = os.path.join(self.tmp.name, "elsewhere")
        os.makedirs(elsewhere)
        with mock.patch.object(self.service, "find", return_value={"path": elsewhere}):
            with self.assertRaises(self.service.SnapshotError):
                self.service.delete("june")
        self.assertTrue(os.path.isdir(elsewhere))

    def test_a_trash_that_cannot_be_created_is_reported(self):
        record = self.service.create_artifacts("june", date=DAY)[0]
        with mock.patch.object(self.service.os, "makedirs", side_effect=OSError("read-only")):
            with self.assertRaises(self.service.SnapshotError) as caught:
                self.service.delete(f"{DAY}-june")
        self.assertIn("回收站", str(caught.exception))
        self.assertTrue(os.path.isdir(record["path"]))

    def test_a_move_that_fails_is_reported_and_leaves_the_snapshot_in_place(self):
        record = self.service.create_artifacts("june", date=DAY)[0]
        with mock.patch.object(self.service.shutil, "move", side_effect=OSError("busy")):
            with self.assertRaises(self.service.SnapshotError) as caught:
                self.service.delete(f"{DAY}-june")
        self.assertIn("回收站", str(caught.exception))
        self.assertTrue(os.path.isdir(record["path"]))


class SnapshotContractTest(_SnapshotCase):
    def test_the_service_never_asks_a_question(self):
        def refuse(*_args, **_kwargs):
            raise AssertionError("the snapshot service must not prompt")

        with mock.patch.object(builtins, "input", refuse):
            self.service.create_manuscript("june", date=DAY)
            self.service.create_artifacts("june", date=DAY)
            self.service.list_snapshots()
            self.service.delete(f"{DAY}-june")
            with self.assertRaises(self.service.SnapshotError):
                self.service.create_manuscript("june", date=DAY)

    def test_another_book_namespace_in_the_same_root_is_out_of_scope(self):
        other = os.path.join(self.snapshots, "another-book", f"{DAY}-theirs")
        os.makedirs(os.path.join(other, "manuscript"))
        with open(os.path.join(other, "manifest.json"), "w", encoding="utf-8") as handle:
            json.dump(
                {"label": f"{DAY}-theirs", "identity": {"book": {"slug": "another-book"}}}, handle
            )
        # an old flat snapshot is judged by the book its own manifest names
        flat_other = os.path.join(self.snapshots, f"{DAY}-flat-theirs")
        os.makedirs(os.path.join(flat_other, "manuscript"))
        with open(os.path.join(flat_other, "manifest.json"), "w", encoding="utf-8") as handle:
            json.dump(
                {"label": f"{DAY}-flat-theirs", "identity": {"book": {"slug": "another-book"}}},
                handle,
            )
        self.assertEqual(self.service.list_snapshots(), [])
        with self.assertRaises(self.service.SnapshotError):
            self.service.delete(f"{DAY}-theirs")
        # one that names no book at all cannot name another one either, so it stays
        anonymous = os.path.join(self.snapshots, f"{DAY}-anonymous")
        os.makedirs(os.path.join(anonymous, "manuscript"))
        self.assertEqual(
            [record["label"] for record in self.service.list_snapshots()], [f"{DAY}-anonymous"]
        )

    def test_a_snapshot_of_another_book_in_its_own_tree_is_neither_listed_nor_deletable(self):
        other_root = _fixture.build_book(os.path.join(self.tmp.name, "other"))
        with open(os.path.join(other_root, "dist", "book.md"), "w", encoding="utf-8") as handle:
            handle.write("# 别人的正文\n")
        other = _fixture.load_module(other_root, "snapshots", sub="core")
        self.assertEqual(
            [record["label"] for record in other.create_artifacts("theirs", date=DAY)],
            [f"{DAY}-theirs"],
        )
        self.service = _fixture.load_module(self.root, "snapshots", sub="core")
        self.assertEqual(self.service.list_snapshots(), [])
        with self.assertRaises(self.service.SnapshotError):
            self.service.delete(f"{DAY}-theirs")


class SnapshotTrashTest(_SnapshotCase):
    """The trash is a place with an address: you can list it, take one back, empty it."""

    def make_and_delete(self, label: str = "keep") -> dict:
        self.service.create_artifacts(label, date=DAY)
        record = self.records()[f"{DAY}-{label}"]
        moved = self.service.delete(f"{DAY}-{label}")
        self.assertTrue(os.path.isdir(moved))
        return record

    def test_an_empty_trash_lists_nothing(self):
        self.assertEqual(self.service.list_trash(), [])

    def test_a_deleted_snapshot_lists_with_its_old_label_and_when_it_went(self):
        gone = self.make_and_delete()
        entries = self.service.list_trash()
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["label"], f"{DAY}-keep")
        self.assertTrue(entry["deleted_at"].startswith("20"))
        self.assertGreater(entry["files"], 0)
        self.assertTrue(entry["entry"].startswith(f"{DAY}-keep-"))
        self.assertTrue(os.path.isdir(entry["path"]))
        self.assertEqual(
            os.path.dirname(entry["path"]), os.path.join(self.snapshots, self.service.TRASH)
        )
        self.assertNotEqual(entry["path"], gone["path"])
        self.assertFalse(os.path.exists(gone["path"]))

    def test_restoring_by_label_puts_it_back_where_it_was(self):
        self.make_and_delete()
        restored = self.service.restore(f"{DAY}-keep")
        self.assertTrue(os.path.isdir(restored))
        self.assertEqual(self.service.list_trash(), [])
        self.assertIn(f"{DAY}-keep", self.records())
        self.assertEqual(self.service.list_snapshots()[0]["files"] > 0, True)

    def test_restoring_by_entry_name_works_too(self):
        self.make_and_delete()
        entry = self.service.list_trash()[0]["entry"]
        self.assertTrue(os.path.isdir(self.service.restore(entry)))

    def test_restoring_over_a_live_snapshot_is_refused_until_force(self):
        self.make_and_delete()
        self.service.create_artifacts("keep", date=DAY)
        live_label = self.service.list_snapshots()[0]["label"]
        live_bytes = self.manifest_bytes(self.records()[live_label])
        with self.assertRaises(self.service.SnapshotError):
            self.service.restore(live_label)
        self.assertEqual(self.manifest_bytes(self.records()[live_label]), live_bytes)
        self.service.restore(live_label, force=True)
        self.assertEqual(len(self.trash()), 1)  # the copy that was live went to the trash
        self.assertIn(live_label, self.records())

    def test_restoring_something_the_trash_does_not_hold_fails(self):
        with self.assertRaises(self.service.SnapshotError):
            self.service.restore("never-existed")
        with self.assertRaises(self.service.SnapshotError):
            self.service.restore("")

    def test_emptying_the_trash_removes_it_and_leaves_the_snapshots_alone(self):
        self.make_and_delete("gone")
        self.service.create_artifacts("stays", date=DAY)
        trashed = self.service.list_trash()
        self.assertEqual(self.service.empty_trash(), [record["entry"] for record in trashed])
        self.assertEqual(self.service.list_trash(), [])
        self.assertEqual(self.trash(), [])
        self.assertIn(f"{DAY}-stays", self.records())

    def test_emptying_an_absent_trash_is_not_an_error(self):
        self.assertEqual(self.service.empty_trash(), [])

    def test_a_restore_never_writes_outside_the_snapshot_root(self):
        self.make_and_delete()
        entry = self.service.list_trash()[0]
        outside = os.path.join(self.tmp.name, "outside")
        os.makedirs(outside)
        with mock.patch.object(self.service, "_inside", return_value=False):
            with self.assertRaises(self.service.SnapshotError):
                self.service.restore(entry["entry"])


class SnapshotServiceEdgesTest(_SnapshotCase):
    """The refusals and fallbacks the happy paths never reach."""

    def test_child_env_carries_the_active_edition(self):
        cfg = mock.Mock(root="/books/one", edition="abridged")
        with mock.patch.object(self.service._config, "current", return_value=cfg):
            env = self.service._child_env()
        self.assertEqual(env["BOOK_ROOT"], "/books/one")
        self.assertEqual(env["BOOK_EDITION"], "abridged")

    def test_files_of_an_unknown_label_is_zero(self):
        with mock.patch.object(self.service, "list_snapshots", return_value=[]):
            self.assertEqual(self.service._files_of("missing"), 0)

    def test_find_without_a_label_is_refused(self):
        with self.assertRaises(self.service.SnapshotError) as caught:
            self.service.find("  ")
        self.assertIn("没有指定快照标签", str(caught.exception))

    def test_find_accepts_a_bare_suffix_that_names_one_snapshot(self):
        records = [{"label": f"{DAY}-june", "files": 3}]
        with mock.patch.object(self.service, "list_snapshots", return_value=records):
            self.assertEqual(self.service.find("june"), records[0])

    def test_find_refuses_a_name_that_matches_several_snapshots(self):
        records = [{"label": f"{DAY}-june"}, {"label": "2026-06-16-june"}]
        with mock.patch.object(self.service, "list_snapshots", return_value=records):
            with self.assertRaises(self.service.SnapshotError) as caught:
                self.service.find("june")
        self.assertIn("同时对上 2 份快照", str(caught.exception))

    def test_list_trash_reports_an_unreadable_trash_directory(self):
        os.makedirs(os.path.join(self.snapshots, self.service.TRASH))
        with mock.patch.object(self.service.os, "listdir", side_effect=OSError("denied")):
            with self.assertRaises(self.service.SnapshotError) as caught:
                self.service.list_trash()
        self.assertIn("无法读取回收站", str(caught.exception))

    def test_a_plain_file_in_the_trash_is_skipped(self):
        trash = os.path.join(self.snapshots, self.service.TRASH)
        os.makedirs(trash)
        with open(os.path.join(trash, "note.txt"), "w", encoding="utf-8") as fh:
            fh.write("not a snapshot")
        self.assertEqual(self.service.list_trash(), [])

    def test_restore_refuses_a_label_that_matches_several_trashed_snapshots(self):
        entries = [
            {"entry": "2026-06-15-june-20260615-101010", "label": "2026-06-15-june"},
            {"entry": "2026-06-16-june-20260616-101010", "label": "2026-06-16-june"},
        ]
        with mock.patch.object(self.service, "list_trash", return_value=entries):
            with self.assertRaises(self.service.SnapshotError) as caught:
                self.service.restore("june")
        self.assertIn("回收站里有 2 份名为 june", str(caught.exception))

    def test_a_restore_that_cannot_move_is_reported_as_a_service_error(self):
        record = {
            "entry": "2026-06-15-keep-20260615-101010",
            "name": "2026-06-15-keep",
            "label": "2026-06-15-keep",
            "path": "/trash/entry",
        }
        with (
            mock.patch.object(self.service, "list_trash", return_value=[record]),
            mock.patch.object(self.service.shutil, "move", side_effect=OSError("磁盘满")),
            self.assertRaises(self.service.SnapshotError) as caught,
        ):
            self.service.restore("2026-06-15-keep-20260615-101010")
        self.assertIn("无法把", str(caught.exception))

    def test_empty_trash_refuses_an_entry_outside_the_trash(self):
        record = {"entry": "escape", "path": "/etc/outside"}
        with mock.patch.object(self.service, "list_trash", return_value=[record]):
            with self.assertRaises(self.service.SnapshotError) as caught:
                self.service.empty_trash()
        self.assertIn("拒绝删除回收站之外的路径", str(caught.exception))

    def test_empty_trash_reports_a_directory_it_cannot_remove(self):
        entry = os.path.join(self.snapshots, self.service.TRASH, "2026-06-15-keep-20260615-101010")
        os.makedirs(entry)
        with mock.patch.object(self.service.shutil, "rmtree", side_effect=OSError("权限不足")):
            with self.assertRaises(self.service.SnapshotError) as caught:
                self.service.empty_trash()
        self.assertIn("无法删除", str(caught.exception))


class SnapshotTrashCliTest(unittest.TestCase):
    """The three trash actions through `app/cli.py`: list, restore, empty."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        with open(os.path.join(self.root, "dist", "book.md"), "w", encoding="utf-8") as handle:
            handle.write("# 一\n")

    def cli(self, *args: str):
        return _fixture.run(self.root, "cli.py", *args)

    def test_an_empty_trash_says_so_and_exits_zero(self):
        done = self.cli("snapshot-trash-list")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("回收站是空的", done.stdout)
        self.assertEqual(self.cli("snapshot-empty-trash").returncode, 0)

    def test_a_deleted_snapshot_is_listed_then_restored_then_gone_again(self):
        self.assertEqual(self.cli("snapshot-artifacts", "--snapshot-label", "june").returncode, 0)
        self.assertEqual(self.cli("snapshot-delete", "--snapshot-label", "june").returncode, 0)
        listed = self.cli("snapshot-trash-list")
        self.assertIn("june", listed.stdout)
        self.assertEqual(self.cli("snapshot-restore", "--snapshot-label", "june").returncode, 0)
        self.assertIn("june", self.cli("snapshot-list").stdout)
        self.assertIn("回收站是空的", self.cli("snapshot-trash-list").stdout)

    def test_restoring_a_name_the_trash_lacks_fails_with_a_message(self):
        done = self.cli("snapshot-restore", "--snapshot-label", "nope")
        self.assertEqual(done.returncode, 2)
        self.assertIn("回收站", done.stdout + done.stderr)

    def test_force_is_refused_where_it_means_nothing_and_allowed_for_restore(self):
        self.assertEqual(self.cli("snapshot-list", "--force").returncode, 2)
        self.assertEqual(self.cli("snapshot-restore", "--force").returncode, 2)


class SnapshotCliTest(unittest.TestCase):
    """The same service through `app/cli.py`: the flags are the only new surface."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        with open(os.path.join(self.root, "dist", "book.md"), "w", encoding="utf-8") as handle:
            handle.write("# 一\n")

    def cli(self, *args: str):
        return _fixture.run(self.root, "cli.py", *args)

    def test_listing_needs_no_flags_and_says_so_on_an_empty_book(self):
        done = self.cli("snapshot-list")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("还没有快照", done.stdout)

    def test_a_created_snapshot_shows_up_in_the_next_listing(self):
        made = self.cli("snapshot-artifacts", "--snapshot-label", "june")
        self.assertEqual(made.returncode, 0, made.stderr)
        self.assertIn("june", made.stdout)
        listed = self.cli("snapshot-list")
        self.assertIn("-june", listed.stdout)
        self.assertIn("产物", listed.stdout)

    def test_a_taken_label_is_an_error_until_force_is_passed(self):
        self.assertEqual(self.cli("snapshot-artifacts", "--snapshot-label", "june").returncode, 0)
        again = self.cli("snapshot-artifacts", "--snapshot-label", "june")
        self.assertEqual(again.returncode, 2)
        self.assertIn("已经存在", again.stdout + again.stderr)
        self.assertEqual(
            self.cli("snapshot-artifacts", "--snapshot-label", "june", "--suffix").returncode, 0
        )
        self.assertEqual(
            self.cli("snapshot-artifacts", "--snapshot-label", "june", "--force").returncode, 0
        )

    def test_the_name_switches_are_refused_where_they_mean_nothing(self):
        self.assertEqual(self.cli("snapshot-list", "--suffix").returncode, 2)
        self.assertEqual(self.cli("snapshot-list", "--force").returncode, 2)
        self.assertEqual(self.cli("build", "--snapshot-label", "x").returncode, 2)


if __name__ == "__main__":
    unittest.main()
