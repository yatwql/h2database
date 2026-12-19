#!/usr/bin/env python3
"""The baseline inventory: what each accepted-state file records, and what is stale.

The command exists because the directory had grown eleven files in three shapes; these
cases pin the three things that make it useful — every shape is counted correctly, an
unclaimed or empty file is called out, and the command never writes anything.
"""

import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

from _cases import FixtureCase

TAGS = ("layer:manuscript", "tier:fast")


class BaselineInventoryTest(FixtureCase):
    def baselines(self) -> str:
        folder = os.path.join(self.root, "data", "baselines")
        os.makedirs(folder, exist_ok=True)
        return folder

    def put(self, name, payload):
        with open(os.path.join(self.baselines(), name), "w", encoding="utf-8") as fh:
            json.dump(payload, fh)

    def trim(self, module, known):
        """The module seeing a two-row registry and no fallback table.

        The fixture book records only the baselines a case writes, so the real 27-row
        registry would report every other file as missing; the fallback table is
        emptied too because its fixture rows name files this book does not keep.
        """
        return mock.patch.multiple(
            module,
            KNOWN=known,
            configured_files=lambda: {},
        )

    def test_each_shape_is_counted_the_way_it_is_stored(self):
        self.put("captions.json", {"updated": "2026-01-01", "accepted": ["a", "b"]})
        self.put("coverage.json", {"files": {"x.py": 100.0}})
        self.put(
            "perf.json",
            {"review": {"at": "2026-01-02T10:00:00"}, "steps": {"tests": 70.0}},
        )
        module = self.module("baselines")
        rows = {row["file"]: row for row in module.rows()}
        self.assertEqual(rows["captions.json"]["count"], 2)
        self.assertEqual(rows["coverage.json"]["count"], 1)
        self.assertEqual(rows["perf.json"]["count"], 1)
        self.assertEqual(rows["perf.json"]["updated"], "2026-01-02")

    def test_a_volume_ledger_is_counted_from_its_nested_files(self):
        # the counts shape is not always flat: a volume ledger keys its rows by
        # manuscript file one level down, and reading only the top level reported a
        # full ledger as empty
        self.put(
            "content-volume.json",
            {"kind": "counts", "manuscript": {"files": {"a.md": {}, "b.md": {}}}},
        )
        rows = {row["file"]: row for row in self.module("baselines").rows()}
        self.assertEqual(rows["content-volume.json"]["count"], 2)

    def test_a_clean_ratchet_is_not_reported_as_an_empty_file(self):
        # these three are meant to be empty: the file exists so the gate can prove it
        # was measured, and "delete it" would throw that away
        module = self.module("baselines")
        for name in sorted(module.EMPTY_IS_CLEAN):
            self.put(name, {"kind": "accepted", "accepted": []})
        found = module.problems(module.rows())
        for name in sorted(module.EMPTY_IS_CLEAN):
            self.assertFalse([line for line in found if line.startswith(name)], found)

    def test_a_scaffold_seed_marked_seeded_is_not_reported_empty(self):
        self.put("captions.json", {"kind": "accepted", "accepted": [], "seeded": True})
        module = self.module("baselines")
        rows = module.rows()
        self.assertTrue(rows[0]["seeded"])
        self.assertFalse(any(p.startswith("captions.json") for p in module.problems(rows)))

    def test_an_emptied_acceptance_list_is_still_reported(self):
        # the exemption is by file, not by shape: an empty acceptance list elsewhere is
        # a baseline nobody has filled in
        self.put("captions.json", {"kind": "accepted", "accepted": []})
        found = self.module("baselines").problems(self.module("baselines").rows())
        self.assertTrue([line for line in found if line.startswith("captions.json")], found)

    def test_a_reader_side_ratchet_is_counted_by_chapter(self):
        self.put("comprehension.json", {"kind": "records", "chapters": {"第1章": {}, "第2章": {}}})
        module = self.module("baselines")
        rows = {row["file"]: row for row in module.rows()}
        self.assertEqual(rows["comprehension.json"]["count"], 2)
        self.assertEqual(rows["comprehension.json"]["shape"], "records")

    def test_the_two_new_baselines_have_an_owner(self):
        self.put("claims.json", {"accepted": []})
        self.put("comprehension.json", {"kind": "records", "chapters": {"第1章": {}}})
        module = self.module("baselines")
        rows = {row["file"]: row for row in module.rows()}
        self.assertEqual(rows["claims.json"]["owner"], "audit/claims.py")
        self.assertEqual(rows["comprehension.json"]["owner"], "audit/comprehension.py")

    def test_an_unregistered_file_is_reported_not_hidden(self):
        self.put("mystery.json", {"accepted": ["x"]})
        module = self.module("baselines")
        rows = module.rows()
        self.assertEqual(rows[0]["shape"], "unknown")
        self.assertTrue(any("no gate claims it" in problem for problem in module.problems(rows)))

    def test_an_empty_baseline_is_reported(self):
        self.put("captions.json", {"accepted": []})
        module = self.module("baselines")
        self.assertTrue(any("empty" in problem for problem in module.problems(module.rows())))

    def test_check_exits_non_zero_only_when_something_is_wrong(self):
        module = self.module("baselines")
        known = {"captions.json": ("audit/captions.py", "图注质量存量")}
        with self.trim(module, known):
            self.put("captions.json", {"accepted": ["a"]})
            with redirect_stdout(io.StringIO()):
                self.assertEqual(module.main([]), 0)
                self.assertEqual(module.main(["--check"]), 0)
            self.put("captions.json", {"accepted": []})
            with redirect_stdout(io.StringIO()):
                self.assertEqual(module.main(["--check"]), 1)

    def test_json_mode_emits_the_same_rows(self):
        self.put("coverage.json", {"files": {"x.py": 100.0}})
        module = self.module("baselines")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(module.main(["--json"]), 0)
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["baselines"][0]["file"], "coverage.json")

    def test_an_empty_directory_says_so(self):
        module = self.module("baselines")
        self.assertEqual(module.rows(), [])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(module.main([]), 0)
        self.assertIn("no baselines", buffer.getvalue())

    def test_a_records_shape_with_no_section_counts_zero(self):
        module = self.module("baselines")
        self.assertEqual(module._count({"chapters": []}, "records"), 0)

    def test_a_legacy_row_names_the_old_filename(self):
        found = self.module("baselines").problems([{"file": "v1.json", "legacy": True}])
        self.assertIn("old filename", found[0])

    def test_a_row_with_its_own_problem_is_named(self):
        found = self.module("baselines").problems(
            [{"file": "x.json", "legacy": False, "problem": "bad json"}]
        )
        self.assertEqual(found, ["x.json: bad json"])

    def test_a_broken_file_is_named_with_its_error(self):
        with open(os.path.join(self.baselines(), "coverage.json"), "w", encoding="utf-8") as fh:
            fh.write("{ not json")
        module = self.module("baselines")
        rows = module.rows()
        self.assertIn("无法读取", rows[0]["problem"])

    def test_two_files_claiming_one_reading_are_reported(self):
        # the ambiguity this assertion exists for: two files both saying `readability`,
        # so a diff or a reviewer cannot tell which measurement moved
        self.put("readability.json", {"gate": "readability", "kind": "counts", "files": {"a": 1}})
        self.put("box-alignment.json", {"gate": "readability", "kind": "counts", "files": {"a": 1}})
        module = self.module("baselines")
        found = module.reading_problems(module.rows())
        self.assertEqual(len(found), 1)
        self.assertIn("box-alignment.json", found[0])
        self.assertIn("readability.json", found[0])
        self.assertIn("gate.reading", found[0])

    def test_a_row_with_its_own_problem_is_not_checked_for_a_duplicate_reading(self):
        module = self.module("baselines")
        rows = [
            {"file": "x.json", "problem": "bad json"},
            {"file": "a.json", "gate": "g"},
            {"file": "b.json", "gate": "g"},
        ]
        found = module.reading_problems(rows)
        self.assertEqual(len(found), 1)
        self.assertIn("b.json", found[0])
        self.assertNotIn("x.json", found[0])

    def test_the_two_readings_of_one_gate_are_told_apart(self):
        self.put(
            "readability.json",
            {"gate": "readability.warnings", "kind": "counts", "files": {"a": 1}},
        )
        self.put(
            "box-alignment.json",
            {"gate": "readability.edge_alignment", "kind": "counts", "files": {"a": 1}},
        )
        module = self.module("baselines")
        self.assertEqual(module.reading_problems(module.rows()), [])

    def test_a_registered_reader_that_is_gone_is_reported(self):
        module = self.module("baselines")
        with mock.patch.dict(
            module.KNOWN, {"ghost.json": ("audit/nowhere.py", "未实现")}, clear=True
        ):
            found = module.reader_problems()
        self.assertEqual(len(found), 1)
        self.assertIn("不存在", found[0])
        self.assertIn("audit/nowhere.py", found[0])

    def test_a_reader_that_never_names_the_file_is_reported(self):
        # the row's sentence about what a file records is not evidence that any code
        # reads it: the named module has to name this baseline somewhere
        module = self.module("baselines")
        known = {"ghost.json": ("audit/balance.py", "一个没人的账本")}
        with mock.patch.dict(module.KNOWN, known, clear=True):
            found = module.reader_problems()
        self.assertEqual(len(found), 1)
        self.assertIn("并不读它", found[0])

    def test_a_reader_source_that_cannot_be_read_is_reported(self):
        module = self.module("baselines")
        with mock.patch.dict(
            module.KNOWN, {"captions.json": ("audit/captions.py", "图注")}, clear=True
        ):
            with mock.patch.object(module, "reader_path", return_value="/x/captions.py"):
                with mock.patch.object(module._fsutil, "read_text", side_effect=OSError("denied")):
                    found = module.reader_problems()
        self.assertEqual(len(found), 1)
        self.assertIn("读不出", found[0])

    def test_a_reader_that_names_its_file_passes(self):
        module = self.module("baselines")
        with mock.patch.dict(
            module.KNOWN, {"captions.json": ("audit/captions.py", "图注")}, clear=True
        ):
            self.assertEqual(module.reader_problems(), [])

    def test_a_file_outside_the_registry_is_reported(self):
        self.put("mystery.json", {"accepted": ["x"]})
        module = self.module("baselines")
        with mock.patch.dict(module.KNOWN, {}, clear=True):
            found = module.catalog_problems(self.baselines())
        self.assertEqual(len(found), 1)
        self.assertIn("mystery.json", found[0])
        self.assertIn("没登记", found[0])

    def test_a_registered_file_that_is_gone_is_reported(self):
        module = self.module("baselines")
        known = {"captions.json": ("audit/captions.py", "图注")}
        with mock.patch.dict(module.KNOWN, known, clear=True):
            found = module.catalog_problems(self.baselines())
        self.assertEqual(len(found), 1)
        self.assertIn("没有这个文件", found[0])

    def test_a_missing_baseline_directory_has_no_unregistered_files(self):
        module = self.module("baselines")
        known = {}
        with mock.patch.dict(module.KNOWN, known, clear=True):
            found = module.catalog_problems(os.path.join(self.root, "data", "absence"))
        self.assertEqual(found, [])

    def test_a_legacy_registry_name_needs_no_file(self):
        # an old filename was renamed; the row stays so a reader knows what it was
        module = self.module("baselines")
        known = {"old-baseline.json": ("audit/captions.py", "旧名")}
        with mock.patch.dict(module.KNOWN, known, clear=True):
            self.assertEqual(module.catalog_problems(self.baselines()), [])

    def test_a_fallback_entry_pointing_at_no_file_is_reported(self):
        module = self.module("baselines")
        with mock.patch.object(module, "configured_files", lambda: {"ghost": "ghost.json"}):
            found = module.fallback_problems(self.baselines())
        self.assertEqual(len(found), 1)
        self.assertIn("base.json [baselines].ghost", found[0])
        self.assertIn("ghost.json", found[0])

    def test_a_fallback_metadata_key_is_skipped(self):
        module = self.module("baselines")
        with mock.patch.object(module, "configured_files", lambda: {"_comment": "note"}):
            self.assertEqual(module.fallback_problems(self.baselines()), [])

    def test_a_fallback_entry_naming_a_file_that_exists_passes(self):
        self.put("ghost.json", {"accepted": ["x"]})
        module = self.module("baselines")
        with mock.patch.object(module, "configured_files", lambda: {"ghost": "ghost.json"}):
            self.assertEqual(module.fallback_problems(self.baselines()), [])

    def test_the_overlap_report_names_both_files_and_directions(self):
        text = "\n".join(self.module("baselines").overlap_lines())
        self.assertIn("content-volume.json", text)
        self.assertIn("stability.json", text)
        self.assertIn("下限", text)
        self.assertIn("容差带", text)
        self.assertIn("不合并", text)

    def test_a_file_that_records_no_gate_is_not_a_duplicate(self):
        # nothing to collide with: whether a file should name a gate at all is a
        # different question from whether one reading is claimed twice
        self.put("captions.json", {"accepted": ["a"]})
        self.put("claims.json", {"accepted": ["a"]})
        module = self.module("baselines")
        self.assertEqual(module.reading_problems(module.rows()), [])

    def test_the_overlap_report_never_fails_the_check(self):
        # redundant recordings stay visible; the check still passes, because each
        # ratchet answers a question the other cannot
        module = self.module("baselines")
        known = {
            "content-volume.json": ("audit/content_volume.py", "篇幅下限"),
            "stability.json": ("audit/stability.py", "产物形状容差带"),
        }
        self.put(
            "content-volume.json",
            {"gate": "content_volume", "manuscript": {"files": {"a.md": {}}}},
        )
        self.put(
            "stability.json",
            {"gate": "stability", "artifacts": {"pdf": {"pages": 1}}},
        )
        buffer = io.StringIO()
        with self.trim(module, known), redirect_stdout(buffer):
            self.assertEqual(module.main(["--check"]), 0)
        self.assertIn("OVERLAP", buffer.getvalue())


class MeasureTest(unittest.TestCase):
    """`--measure`: which records predate what they describe, and nothing is written."""

    def rows(self, updated="2026-12-12", stale=None):
        return [
            {
                "file": "a.json",
                "shape": "counts",
                "count": 1,
                "updated": updated,
                "owner": "audit/readability.py",
                "purpose": "p",
                "legacy": False,
                "stale": [] if stale is None else stale,
            }
        ]

    def test_only_the_records_older_than_their_subject_are_named(self):
        import importlib

        mod = importlib.import_module("manuscript.baselines")
        out = mod.measure_note(self.rows(stale=["内容"]))
        self.assertIn("a.json", out)
        self.assertIn("内容", out)

    def test_a_record_written_after_the_change_says_nothing_is_due(self):
        import importlib

        mod = importlib.import_module("manuscript.baselines")
        self.assertIn("没有要重记的", mod.measure_note(self.rows()))

    def test_the_signal_names_content_and_gate_separately(self):
        import importlib

        mod = importlib.import_module("manuscript.baselines")
        with mock.patch.object(mod, "last_change", side_effect=lambda path: "2026-12-20"):
            marks = mod.staleness(self.rows(updated="2026-12-12"))
        self.assertEqual(marks["a.json"], ["内容", "门禁"])

    def test_an_unchanged_subject_leaves_the_record_alone(self):
        import importlib

        mod = importlib.import_module("manuscript.baselines")
        with mock.patch.object(mod, "last_change", return_value="2026-12-01"):
            marks = mod.staleness(self.rows(updated="2026-12-12"))
        self.assertEqual(marks["a.json"], [])

    def test_last_change_reads_the_date_git_reports(self):
        import importlib

        mod = importlib.import_module("manuscript.baselines")
        done = mock.Mock(returncode=0, stdout="2026-01-02\n")
        with mock.patch.object(mod.subprocess, "run", return_value=done):
            self.assertEqual(mod.last_change("a.json"), "2026-01-02")

    def test_last_change_answers_nothing_when_git_fails(self):
        import importlib

        mod = importlib.import_module("manuscript.baselines")
        done = mock.Mock(returncode=1, stdout="2026-01-02\n")
        with mock.patch.object(mod.subprocess, "run", return_value=done):
            self.assertEqual(mod.last_change("a.json"), "")

    def test_last_change_answers_nothing_when_git_cannot_run(self):
        import importlib

        mod = importlib.import_module("manuscript.baselines")
        with mock.patch.object(mod.subprocess, "run", side_effect=OSError("no git")):
            self.assertEqual(mod.last_change("a.json"), "")

    def test_measuring_never_writes(self):
        import importlib

        mod = importlib.import_module("manuscript.baselines")
        with (
            mock.patch.object(mod, "last_change", return_value="2026-12-20"),
            mock.patch.object(mod, "_fsutil", mock.Mock(wraps=mod._fsutil)) as fs,
        ):
            mod.measure_note(self.rows())
        fs.write_text.assert_not_called()


if __name__ == "__main__":
    unittest.main()
