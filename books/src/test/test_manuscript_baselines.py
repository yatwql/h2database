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
        self.put("captions.json", {"accepted": ["a"]})
        module = self.module("baselines")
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


if __name__ == "__main__":
    unittest.main()
