#!/usr/bin/env python3
"""Deterministic delegation/observation facts and public-method prompt summaries."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

from ingest import design_behavior, design_sections, design_walkthrough, source_model  # noqa: E402
from lib import _prose_format, content_defects  # noqa: E402

TX_SOURCE = """package demo

type Tx struct {
\tdb *DB
\troot Bucket
\tstats Stats
\twritable bool
\tmeta *meta
}

// ID returns the transaction id.
func (tx *Tx) ID() int {
\treturn int(tx.meta.txid)
}

// DB returns the database reference.
func (tx *Tx) DB() *DB {
\treturn tx.db
}

// Size returns current database size in bytes.
func (tx *Tx) Size() int64 {
\treturn int64(tx.meta.pgid)
}

// Writable returns whether the transaction can write.
func (tx *Tx) Writable() bool {
\treturn tx.writable
}

// Stats retrieves a copy of the transaction statistics.
func (tx *Tx) Stats() Stats {
\treturn tx.stats
}

// Cursor creates a cursor associated with the root bucket.
// All items in the cursor will return a nil value because all root bucket keys point to buckets.
// The cursor is only valid as long as the transaction is open.
// Do not use a cursor after the transaction is closed.
func (tx *Tx) Cursor() *Cursor {
\treturn tx.root.Cursor()
}

// Bucket retrieves a bucket by name.
func (tx *Tx) Bucket(name string) *Bucket {
\treturn tx.root.Bucket(name)
}

// CreateBucket creates a new bucket.
func (tx *Tx) CreateBucket(name string) (*Bucket, error) {
\treturn tx.root.CreateBucket(name)
}

// CreateBucketIfNotExists creates a new bucket if missing.
func (tx *Tx) CreateBucketIfNotExists(name string) (*Bucket, error) {
\treturn tx.root.CreateBucketIfNotExists(name)
}

// DeleteBucket deletes a bucket.
func (tx *Tx) DeleteBucket(name string) error {
\treturn tx.root.DeleteBucket(name)
}

// ForEach executes a function for each bucket in the root.
func (tx *Tx) ForEach(fn func(string, *Bucket) error) error {
\treturn tx.root.ForEach(func(k string, v []byte) error {
\t\tif err := fn(k, tx.root.Bucket(k)); err != nil {
\t\t\treturn err
\t\t}
\t\treturn nil
\t})
}

// Rollback closes the transaction and ignores all previous updates.
func (tx *Tx) Rollback() error {
\ttx.rollback()
\treturn nil
}

// WriteTo writes the entire database to a writer.
func (tx *Tx) WriteTo(w *Writer) (int64, error) {
\tw.Write(nil)
\treturn 0, nil
}

// Page returns page information for a given page number.
// This is only safe for concurrent use when used by a writable transaction.
func (tx *Tx) Page(id int) (*PageInfo, error) {
\tif tx.db == nil {
\t\treturn nil, ErrTxClosed
\t} else if pgid(id) >= tx.meta.pgid {
\t\treturn nil, nil
\t}
\tp := tx.db.page(pgid(id))
\treturn &PageInfo{ID: id, Count: int(p.count)}, nil
}
"""

BUCKET_SOURCE = """package demo

type Bucket struct {
\ttx *Tx
}

func (b *Bucket) Cursor() *Cursor { return nil }
func (b *Bucket) Bucket(name string) *Bucket { return nil }
func (b *Bucket) CreateBucket(name string) (*Bucket, error) { return nil, nil }
func (b *Bucket) CreateBucketIfNotExists(name string) (*Bucket, error) { return nil, nil }
func (b *Bucket) DeleteBucket(name string) error { return nil }
func (b *Bucket) ForEach(fn func(string, *Bucket) error) error { return nil }
"""

TX_API = [
    "Bucket",
    "CreateBucket",
    "CreateBucketIfNotExists",
    "Cursor",
    "DB",
    "DeleteBucket",
    "ForEach",
    "ID",
    "Page",
    "Rollback",
    "Size",
    "Stats",
    "Writable",
    "WriteTo",
]


def _line_of(text: str, marker: str) -> int:
    for index, line in enumerate(text.splitlines(), 1):
        if marker in line:
            return index
    raise AssertionError(marker)


class DelegationObservationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        for name, text in (("tx.go", TX_SOURCE), ("bucket.go", BUCKET_SOURCE)):
            with open(os.path.join(self.root, name), "w", encoding="utf-8") as handle:
                handle.write(text)
        self.tx = self._tx_unit()
        self.bucket = self._bucket_unit()
        self.info = {
            "path": self.root,
            "file_lines": {"tx.go": len(TX_SOURCE.splitlines())},
            "key_classes": [self.tx, self.bucket],
            "classes": [self.tx, self.bucket],
        }
        self.locate = mock.patch.object(
            design_sections._excerpt, "locate", side_effect=self._locate
        )
        self.locate.start()
        self.addCleanup(self.locate.stop)

    def _locate(self, name: str, root: str | None = None) -> str:
        candidate = os.path.join(self.root, os.path.basename(name))
        if os.path.isfile(candidate):
            return candidate
        raise FileNotFoundError(name)

    def _api_lines(self, text: str, methods: list[str]) -> dict[str, int]:
        lines = {}
        for method in methods:
            marker = f") {method}("
            lines[method] = _line_of(text, marker)
        return lines

    def _summaries(self, text: str, methods: list[str]) -> dict[str, str]:
        lines = text.splitlines()
        result = {}
        for method in methods:
            line_no = self._api_lines(text, [method])[method]
            summary = ""
            index = line_no - 2
            while index >= 0 and lines[index].strip().startswith("//"):
                summary = lines[index].strip().lstrip("/").strip() + (
                    " " + summary if summary else ""
                )
                index -= 1
            result[method] = summary.split(".")[0] + "." if summary else ""
        return result

    def _tx_unit(self) -> dict:
        api_lines = self._api_lines(TX_SOURCE, TX_API)
        return {
            "name": "Tx",
            "kind": "type",
            "rel": "tx.go",
            "line": _line_of(TX_SOURCE, "type Tx struct"),
            "lines": len(TX_SOURCE.splitlines()),
            "summary": "Tx represents a transaction.",
            "api": TX_API,
            "api_lines": api_lines,
            "api_summaries": self._summaries(TX_SOURCE, TX_API),
            "fields": [
                {"name": "db", "type": "*DB", "comment": "", "line": 4},
                {"name": "root", "type": "Bucket", "comment": "", "line": 5},
                {"name": "stats", "type": "Stats", "comment": "", "line": 6},
                {"name": "writable", "type": "bool", "comment": "", "line": 7},
                {"name": "meta", "type": "*meta", "comment": "", "line": 8},
            ],
        }

    def _bucket_unit(self) -> dict:
        methods = [
            "Cursor",
            "Bucket",
            "CreateBucket",
            "CreateBucketIfNotExists",
            "DeleteBucket",
            "ForEach",
        ]
        return {
            "name": "Bucket",
            "kind": "type",
            "rel": "bucket.go",
            "line": _line_of(BUCKET_SOURCE, "type Bucket struct"),
            "lines": len(BUCKET_SOURCE.splitlines()),
            "summary": "Bucket represents a bucket.",
            "api": methods,
            "api_lines": self._api_lines(BUCKET_SOURCE, methods),
        }

    def test_duplicate_public_entry_signature_is_coordinate_scoped(self):
        text = design_behavior.entry_behavior_paragraph(self.tx, self.info)
        self.assertIn("参数 `name`，返回 `*Bucket`、`error`", text)
        self.assertIn("参数 `name`，返回 `*Bucket`、`error`（`tx.go:55`）", text)
        normalized = _prose_format.split_sentences(text)
        self.assertEqual(content_defects.repeated_fact_sentences(normalized), 0)

    def test_delegation_and_observation_paragraph_is_source_grounded(self):
        text = design_sections.delegation_observation_paragraph(self.tx, self.info)
        self.assertTrue(text.startswith("委托入口与只读观测："), text)
        for method in (
            "Bucket",
            "CreateBucket",
            "CreateBucketIfNotExists",
            "DeleteBucket",
            "ForEach",
            "Cursor",
        ):
            self.assertIn(f"`{method}`", text)
        for method in ("ID", "DB", "Size", "Writable", "Stats", "Page"):
            self.assertIn(f"`Tx.{method}`", text)
        self.assertIn("`tx.root.*`", text)
        self.assertIn("落地 `bucket.go`", text)
        self.assertIn("`Bucket.Bucket`（`bucket.go:8`）", text)
        self.assertIn("tx.go:36-39", text)
        self.assertIn("All items in the cursor will return a nil value", text)
        self.assertIn("`Page`（`tx.go:86-91`）", text)
        self.assertIn("ErrTxClosed", text)
        self.assertIn("pgid(id) >= tx.meta.pgid", text)
        self.assertIn("返回 `nil, nil`", text)
        self.assertIn("Page returns page information for a given page number.", text)
        self.assertNotIn("BoltDB", text)

    def test_truncated_panic_statement_is_balanced_in_the_failure_boundary(self):
        effect = design_walkthrough._failure_effect(
            'panic(fmt.Sprintf("deleted more than stored: %#v (usage: %d)",'
        )
        self.assertIn("deleted more than stored", effect)
        self.assertEqual(effect.count("("), effect.count(")"))

    def test_behavior_comment_boundary_keeps_its_source_quote_and_coordinate(self):
        text = design_behavior.entry_behavior_paragraph(self.tx, self.info)
        line = _line_of(TX_SOURCE, "This is only safe for concurrent use")
        self.assertIn(
            f"注释边界「This is only safe for concurrent use when used by a writable transaction."
            f"」（`tx.go:{line}`）",
            text,
        )

    def test_walkthrough_paragraphs_append_the_surface_paragraph(self):
        packages = [("demo", self.info)]
        rows = design_sections.walkthrough_paragraphs(
            3,
            packages,
            enabled=True,
            prose_fn=lambda *args, **kwargs: "模型精读段落",
            excerpt_fn=lambda unit: "func (tx *Tx) Cursor() *Cursor { return nil }",
            limit=6,
        )
        self.assertEqual(rows[0], "模型精读段落")
        self.assertTrue(rows[1].startswith("委托入口与只读观测："), rows[1])

    def test_deterministic_walkthroughs_include_the_surface_paragraph(self):
        packages = [("demo", self.info)]
        rows = design_sections.deterministic_walkthroughs(3, packages, limit=6)
        self.assertTrue(any(row.startswith("委托入口与只读观测：") for row in rows), rows)


class PromptMethodSummaryTest(unittest.TestCase):
    def test_prompt_facts_carry_public_method_comments_with_coordinates(self):
        unit = {
            "name": "Tx",
            "kind": "type",
            "rel": "tx.go",
            "line": 3,
            "lines": 30,
            "api": ["Rollback", "WriteTo"],
            "api_lines": {"Rollback": 24, "WriteTo": 29},
            "api_summaries": {
                "Rollback": "Rollback closes the transaction and ignores all previous updates.",
                "WriteTo": "WriteTo writes the entire database to a writer.",
            },
        }
        evidence = {"units": [source_model.evidence_for_unit(unit, package="demo")]}
        facts = design_sections._prompt_facts({}, evidence)
        self.assertIn("`Tx.Rollback` @ tx.go:24：Rollback closes the transaction", facts["units"])
        self.assertIn("`Tx.WriteTo` @ tx.go:29：WriteTo writes the entire database", facts["units"])


CORE_TX_SOURCE = """package demo

type CoreTx struct {
\tdb *DB
}

func (tx *CoreTx) Commit() error {
\ttx.root.rebalance()
\ttx.root.spill()
\ttx.write()
\treturn nil
}

func (tx *CoreTx) WriteTo(w *Writer) error {
\tw.Write(nil)
\treturn nil
}
"""


class CoreEntryWalkthroughTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        with open(os.path.join(self.root, "coretx.go"), "w", encoding="utf-8") as handle:
            handle.write(CORE_TX_SOURCE)
        commit_line = _line_of(CORE_TX_SOURCE, ") Commit(")
        write_line = _line_of(CORE_TX_SOURCE, ") WriteTo(")
        self.unit = {
            "name": "CoreTx",
            "kind": "type",
            "rel": "coretx.go",
            "line": _line_of(CORE_TX_SOURCE, "type CoreTx struct"),
            "lines": len(CORE_TX_SOURCE.splitlines()),
            "summary": "CoreTx represents a core transaction.",
            "api": ["Commit", "WriteTo"],
            "api_lines": {"Commit": commit_line, "WriteTo": write_line},
            "fields": [{"name": "db", "type": "*DB", "line": 4}],
        }
        self.info = {
            "path": self.root,
            "file_lines": {"coretx.go": len(CORE_TX_SOURCE.splitlines())},
            "key_classes": [self.unit],
            "classes": [self.unit],
            "paths": [
                {
                    "entry": "Commit",
                    "entry_rel": "coretx.go",
                    "entry_line": commit_line,
                    "sink": "tx.write",
                    "sink_rel": "coretx.go",
                    "sink_line": _line_of(CORE_TX_SOURCE, "tx.write()"),
                    "hops": 1,
                    "steps": [
                        {
                            "call": "tx.root.rebalance",
                            "rel": "coretx.go",
                            "line": _line_of(CORE_TX_SOURCE, "tx.root.rebalance()"),
                        }
                    ],
                }
            ],
            "invariants": [],
            "failures": [],
        }
        self.locate = mock.patch.object(
            design_sections._excerpt,
            "locate",
            side_effect=lambda name, root=None: os.path.join(self.root, os.path.basename(name)),
        )
        self.locate.start()
        self.addCleanup(self.locate.stop)

    def test_deterministic_walkthrough_points_to_flow_section_and_diagram(self):
        rows = design_sections.deterministic_walkthroughs(3, [("demo", self.info)], limit=6)
        text = "\n".join(rows)
        self.assertIn("核心入口 `Commit` 的步骤链与条件分支已在 §3.5.2 展开（如图 3-3 所示）", text)
        self.assertNotIn("§3.3.1 展开", text)
        self.assertNotIn("tx.root.rebalance", text)

    def test_llm_walkthrough_drops_core_entry_excerpt_and_keeps_pointer(self):
        captured: dict = {}

        def fake_prose(kind, fallback, **facts):
            captured.update(facts)
            return "模型精读段"

        rows = design_sections.walkthrough_paragraphs(
            3,
            [("demo", self.info)],
            enabled=True,
            prose_fn=fake_prose,
            excerpt_fn=design_sections.source_excerpt,
            limit=6,
        )
        self.assertNotIn("tx.root.rebalance", captured.get("excerpt", ""))
        self.assertIn("w.Write", captured.get("excerpt", ""))
        self.assertIn("§3.5.2 展开（如图 3-3 所示）", rows[0])


if __name__ == "__main__":
    unittest.main()
