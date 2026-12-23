#!/usr/bin/env python3
"""Multi-hop mechanism paths, domain chapter grouping and generated-text integrity."""

from __future__ import annotations

import importlib
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

languages = importlib.import_module("ingest.languages")
chapter_plan = importlib.import_module("ingest.chapter_plan")
architecture = importlib.import_module("ingest.architecture")
design_fallbacks = importlib.import_module("ingest.design_fallbacks")
reference_brief = importlib.import_module("ingest.reference_brief")
design_sections = importlib.import_module("ingest.design_sections")
mechanism_dossier = importlib.import_module("ingest.mechanism_dossier")
api_sections = importlib.import_module("ingest.api_sections")
_syntax = importlib.import_module("ingest.languages._syntax")
outline = importlib.import_module("ingest.outline")
source_model = importlib.import_module("ingest.source_model")
source_coverage = importlib.import_module("audit.source_coverage")
book_benchmark = importlib.import_module("core.book_benchmark")
contract = importlib.import_module("lib._llm_contract")


def _write(root: str, rel: str, body: str) -> None:
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body)


def _bolt_shaped_tree(root: str) -> None:
    """A small multi-file Go package shaped like a storage engine, plus cmd and tests."""
    _write(
        root,
        "db.go",
        'package bolt\n\nimport (\n\t"bytes"\n\t"errors"\n\t"fmt"\n\t"io"\n\t"log"\n\t"os"\n\t"runtime"\n\t"sort"\n\t"strings"\n\t"sync"\n\t"syscall"\n\t"time"\n\t"unsafe"\n)\n\n'
        "type DB struct {\n\tfreelist *freelist\n\tpath string\n}\n\n"
        "type meta struct{ txid int }\n\n"
        "type Stats struct{ PageCount int }\n\n"
        "func Open(path string) *DB { db := &DB{}; db.meta(); return db }\n\n"
        "func (db *DB) meta() *meta { return &meta{} }\n\n"
        "func (db *DB) page(id int) *page { return &page{} }\n",
    )
    _write(
        root,
        "freelist.go",
        "package bolt\n\n"
        "type freelist struct{ ids []int }\n\n"
        "func (f *freelist) allocate() int { f.reindex(); return 1 }\n\n"
        "func (f *freelist) reindex() {}\n\n"
        "func (f *freelist) free() { f.allocate() }\n",
    )
    _write(
        root,
        "page.go",
        "package bolt\n\n"
        "type page struct{ id int }\n\n"
        "type leafPageElement struct{ pos int }\n\n"
        "func (p *page) node() *node { return &node{} }\n",
    )
    _write(
        root,
        "node.go",
        "package bolt\n\n"
        "type node struct{ bucket *Bucket }\n\n"
        "func (n *node) spill() error { n.split(); return nil }\n\n"
        "func (n *node) split() { n.splitTwo() }\n\n"
        "func (n *node) splitTwo() {}\n\n"
        "func (n *node) rebalance() { n.split() }\n",
    )
    _write(
        root,
        "bucket.go",
        "package bolt\n\n"
        "type Bucket struct{ tx *Tx }\n\n"
        "type BucketStats struct{ KeyN int }\n\n"
        "func (b *Bucket) spill() error { n := &node{bucket: b}; return n.spill() }\n\n"
        "func (b *Bucket) rebalance() { n := &node{}; n.rebalance() }\n\n"
        "func (s *BucketStats) Add(other BucketStats) {}\n",
    )
    _write(
        root,
        "tx.go",
        "package bolt\n\n"
        "type Tx struct {\n\tdb *DB\n\troot *Bucket\n\tstats TxStats\n}\n\n"
        "type TxStats struct{ SpillTime int }\n\n"
        "func (tx *Tx) Commit() error {\n\ttx.write()\n\ttx.root.spill()\n\ttx.root.rebalance()\n\treturn nil\n}\n\n"
        "func (tx *Tx) write() error {\n\ttx.root.spill()\n\ttx.db.freelist.free()\n\ttx.db.freelist.allocate()\n\treturn nil\n}\n",
    )
    _write(
        root,
        "cursor.go",
        "package bolt\n\n"
        "type Cursor struct{ tx *Tx }\n\n"
        "func (c *Cursor) seek() { c.keyValue() }\n\n"
        "func (c *Cursor) keyValue() {}\n",
    )
    _write(
        root,
        "db_test.go",
        'package bolt\n\nimport "testing"\n\nfunc TestOpen(t *testing.T) { Open("x") }\n',
    )
    _write(
        root,
        "cmd/bolt/main.go",
        'package main\n\nimport (\n\t"fmt"\n\t"os"\n\t"flag"\n\t"io"\n\t"strings"\n\t"strconv"\n\t"time"\n\t"bytes"\n\t"errors"\n\t"encoding/binary"\n\t"github.com/acme/bolt"\n)\n\n'
        "type PageCommand struct{}\n\n"
        "func (c *PageCommand) Run() { fmt.Println(os.Args) }\n",
    )
    _write(
        root,
        "cmd/bolt/main_test.go",
        'package main\n\nimport "testing"\n\nfunc TestRun(t *testing.T) {}\n',
    )


class MultiHopMechanismTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        _bolt_shaped_tree(self.tmp.name)
        self.analyzer = languages.get("go")
        self.inventory = self.analyzer.analyze(self.tmp.name)

    def test_full_external_dependency_map_and_test_totals_are_consistent(self) -> None:
        bolt = self.inventory["packages"]["bolt"]
        self.assertGreater(len(bolt["depends_on"]), 8)
        self.assertIn("unsafe", bolt["depends_on"])
        self.assertNotIn("testing", bolt["depends_on"])
        self.assertEqual(self.inventory["test_totals"]["files"], 2)
        self.assertGreater(self.inventory["test_totals"]["lines"], 0)
        stats = source_model.inventory_stats(self.inventory)
        self.assertEqual((stats["packages"], stats["files"]), (2, 8))
        self.assertEqual(stats["test_files"], 2)

    def test_private_methods_and_cross_file_fields_resolve_multi_hop_paths(self) -> None:
        bolt = self.inventory["packages"]["bolt"]
        rows = bolt["paths"]
        self.assertTrue(rows)
        self.assertEqual([row for row in rows if row["broken_at"]], [])
        commit = [row for row in rows if row["entry"] == "Commit"]
        self.assertTrue(any(row["hops"] >= 2 for row in commit), commit)
        names = {row["entry"] for row in rows} | {row["sink"].split(".")[-1] for row in rows}
        for mechanism in ("Commit", "spill", "rebalance", "split", "allocate", "free", "seek"):
            self.assertIn(mechanism, names)
        self.assertTrue({"node.split", "node.splitTwo"} & {row["sink"] for row in rows})
        seek = [row for row in rows if row["entry"] == "seek"]
        self.assertTrue(seek)
        self.assertTrue(all(row["hops"] >= 1 for row in seek))
        mechanism = source_coverage._mechanism_summary(self.inventory)
        self.assertEqual(mechanism["broken"], 0)
        self.assertGreater(mechanism["multi_hop"], 0)
        self.assertEqual(mechanism["resolved_ratio"], 1.0)
        summary = book_benchmark._coverage_summary(
            {"status": "ok", "summary": {}, "counts": {}, "mechanism": mechanism}
        )
        self.assertEqual(summary["mechanism"]["paths"], mechanism["paths"])

    def test_entry_call_order_is_ordered_deduped_and_source_bounded(self) -> None:
        text = "func (tx *Tx) Commit() {\n\ttx.root.rebalance()\n\ttx.root.spill()\n\ttx.root.rebalance()\n}"
        self.assertEqual(
            mechanism_dossier.call_order(text, limit=5), ["tx.root.rebalance", "tx.root.spill"]
        )
        self.assertEqual(mechanism_dossier.call_order(""), [])

    def test_conditional_and_failure_branches_are_not_linear_main_calls(self) -> None:
        text = (
            "func (tx *Tx) Commit() {\n"
            "  tx.root.rebalance()\n"
            "  if err := tx.root.spill(); err != nil { tx.rollback(); return err }\n"
            "  if tx.db.StrictMode { tx.Check() }\n"
            "  tx.write()\n"
            "}\n"
        )
        plan = mechanism_dossier.call_plan(text, limit=8)
        self.assertEqual(plan["main"], ["tx.root.rebalance", "tx.root.spill", "tx.write"])
        self.assertIn("tx.rollback", plan["conditional"])
        self.assertIn("tx.Check", plan["conditional"])
        self.assertNotIn("tx.rollback", plan["main"])

    def test_domain_chapters_group_mechanisms_not_type_sizes(self) -> None:
        packages = {
            "bolt": self.inventory["packages"]["bolt"],
            "cmd/bolt": self.inventory["packages"]["cmd/bolt"],
        }
        plan = chapter_plan._deterministic_plan(packages)
        groups = [{selector.split("@", 1)[-1] for selector in item["packages"]} for item in plan]
        node_chapter = next(group for group in groups if "node" in group)
        self.assertIn("page", node_chapter)
        tx_chapter = next(group for group in groups if "Tx" in group)
        self.assertIn("TxStats", tx_chapter)
        db_chapter = next(group for group in groups if "DB" in group)
        self.assertIn("freelist", db_chapter)
        for item in plan:
            self.assertNotIn("类型群", item["title"])
            self.assertNotIn("主导的类型群", item["title"])
        bolt_titles = [item["title"] for item in plan if item["packages"][0].startswith("bolt@")]
        self.assertTrue(bolt_titles)
        self.assertTrue(all(len(title) <= 32 for title in bolt_titles))
        self.assertFalse(any("协作的" in title for title in bolt_titles))

    def test_split_package_ownership_lists_every_owning_chapter(self) -> None:
        mapping = {
            "ch-1-bolt-db.md": ["bolt@DB", "bolt@Open"],
            "ch-2-bolt-tx.md": ["bolt@Tx", "bolt@TxStats"],
            "ch-3-bolt-node.md": ["bolt@node", "bolt@page"],
        }
        numbering = {
            "ch-1-bolt-db.md": [1],
            "ch-2-bolt-tx.md": [2],
            "ch-3-bolt-node.md": [3],
        }
        owners = outline._chapter_owners(mapping, numbering, self.inventory["packages"])
        self.assertEqual(owners[("bolt", "DB")], [1])
        overview = {
            "units": [
                {"package": "bolt", "name": "Tx"},
            ],
            "paths": [
                {"package": "bolt", "entry": "Tx.Commit", "sink": "DB.Open"},
            ],
        }
        outline._annotate_overview(overview, owners)
        self.assertEqual(overview["units"][0]["chapters"], [2])
        from ingest import chapter_sections

        with (
            mock.patch.object(chapter_sections._config, "chapter_packages", return_value=mapping),
            mock.patch.object(
                chapter_sections._config,
                "chapter_titles",
                return_value={name: [f"章{index}"] for index, name in enumerate(mapping, 1)},
            ),
            mock.patch.object(
                chapter_sections._config, "chapter_numbering", return_value=numbering
            ),
        ):
            block = "\n".join(chapter_sections.cross_index_block(1, ["bolt"], 9))
        self.assertIn("第1章", block)
        self.assertIn("第2章", block)
        self.assertIn("第3章", block)


def _state_tree(root: str) -> None:
    """A generic storage-state fixture: private helpers, transitions, invariant, failure."""
    _write(
        root,
        "ledger.go",
        "package demo\n\n"
        "// pending must always be cleared before release.\n"
        "type Ledger struct{ pending []int }\n\n"
        "func NewLedger() *Ledger {\n"
        "\tvar l = &Ledger{}\n"
        "\tl.release()\n"
        "\treturn l\n"
        "}\n\n"
        "func (l *Ledger) release() {\n"
        '\tif len(l.pending) > 8 { panic("pending overflow") }\n'
        "\tl.pending = nil\n"
        "\tl.reindex()\n"
        "}\n\n"
        "func (l *Ledger) rollback() {\n"
        "\tl.pending = nil\n"
        "\tl.reindex()\n"
        "}\n\n"
        "func (l *Ledger) reindex() { l.scan() }\n\n"
        "func (l *Ledger) scan() {}\n",
    )


class MechanismDossierTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        _state_tree(self.tmp.name)
        self.inventory = languages.get("go").analyze(self.tmp.name)

    def test_dossier_carries_state_changes_from_entry_body(self) -> None:
        package = self.inventory["packages"]["demo"]
        body = (
            "func Entry() {\n"
            "  if l.pending == nil { return }\n"
            "  l.pending = nil\n"
            "  l.reindex()\n"
            "}\n"
        )
        dossiers = mechanism_dossier.build_mechanisms(
            package["paths"],
            package["invariants"],
            package["failures"],
            excerpt_fn=lambda _call, _anchor: body,
        )
        item = dossiers[0]
        self.assertIn(
            ("l.pending", "="), [(c["target"], c["operator"]) for c in item["state_changes"]]
        )
        self.assertIn("字段/状态写入", mechanism_dossier.format_mechanisms([item]))

    def test_private_multihop_chains_become_mechanism_dossiers(self) -> None:
        package = self.inventory["packages"]["demo"]
        rows = package["paths"]
        self.assertTrue(rows)
        self.assertEqual([row for row in rows if row["broken_at"]], [])
        starts = [row for row in rows if row["entry"] == "NewLedger"]
        self.assertTrue(starts)
        self.assertTrue(any(len(row.get("steps") or []) >= 2 for row in starts), starts)
        evidence = design_sections.chapter_evidence({"demo": package}, [("demo", package)], {})
        mechanisms = evidence["mechanisms"]
        self.assertTrue(mechanisms)
        dossier = next(
            item
            for item in mechanisms
            if any(entry["name"] == "NewLedger" for entry in item["entries"])
        )
        flow_calls = [step["call"] for step in dossier["flow"]]
        self.assertIn("NewLedger", flow_calls)
        self.assertTrue(any("Ledger." in call for call in flow_calls), flow_calls)
        self.assertGreaterEqual(len(flow_calls), 3)
        self.assertTrue(dossier["sinks"])
        self.assertTrue(dossier["invariants"])
        self.assertTrue(dossier["failures"])
        message = mechanism_dossier.format_mechanisms(mechanisms)
        self.assertIn("NewLedger", message)
        self.assertIn("Ledger.release", message)
        fallback = design_fallbacks.flows_fallback(evidence)
        self.assertIn("机制", fallback)
        self.assertIn("Ledger", fallback)
        self.assertNotIn("…", fallback)
        self.assertNotIn("唯一", fallback)

    def test_mechanism_overview_does_not_call_a_branch_chain_the_main_chain(self) -> None:
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 2,
            "flow": [
                {"call": "Commit", "anchor": "tx.go:144"},
                {"call": "Tx.Check", "anchor": "tx.go:377"},
            ],
            "entry_body": (
                "func (tx *Tx) Commit() {\n  tx.write()\n  if tx.db.StrictMode { tx.Check() }\n}\n"
            ),
            "sinks": [],
        }
        text = reference_brief._mechanism_paragraph(item)
        self.assertNotIn("主调用链为", text)
        self.assertIn("可证主干", text)
        self.assertIn("条件/失败分支", text)

    def test_architecture_figure_can_omit_already_shown_external_dependencies(self) -> None:
        info = {
            "lines": 40,
            "files": 1,
            "summary": "pkg",
            "depends_on": {"fmt": 3},
            "key_classes": [
                {
                    "name": "Thing",
                    "kind": "type",
                    "lines": 10,
                    "public_methods": 1,
                    "line": 3,
                    "rel": "thing.go",
                    "summary": "thing",
                }
            ],
            "paths": [],
        }
        with_external = "\n".join(architecture.architecture_figure({"pkg": info}, width=80).ascii)
        without_external = "\n".join(
            architecture.architecture_figure({"pkg": info}, width=80, include_external=False).ascii
        )
        self.assertNotIn("外部依赖（pkg", without_external)
        self.assertIn("外部依赖（pkg", with_external)

    def test_dossier_excerpts_are_complete_and_attached_to_the_mechanism(self) -> None:
        package = self.inventory["packages"]["demo"]
        dossier = mechanism_dossier.build_mechanisms(
            package["paths"],
            package["invariants"],
            package["failures"],
            excerpt_fn=lambda call, anchor: f"func {call}() {{\n}}",
        )
        self.assertTrue(dossier)
        excerpts = dossier[0]["excerpts"]
        self.assertTrue(excerpts)
        self.assertTrue(all(row["text"].startswith("func ") for row in excerpts))
        self.assertTrue(all(row["anchor"] for row in excerpts))

    def test_source_fact_clipping_stays_on_complete_words_and_sentences(self) -> None:
        text = "the bucket must fill to 50% but it can be useful to increase this amount"
        clipped = _syntax.clip_text(text, 60)
        self.assertTrue(clipped)
        self.assertIn(clipped.split()[-1], text.split())
        self.assertLessEqual(len(clipped), 60)
        mdutil = importlib.import_module("lib._mdutil")
        sentence = "Nodes split at appropriate sizes. The first node stays."
        self.assertEqual(mdutil.clip_complete(sentence, 40), "Nodes split at appropriate sizes.")

    def test_type_table_is_ordered_by_lines_descending(self) -> None:
        _fixture.ensure_tools_path()
        previous = _fixture._active_config()
        previous_root = os.environ.get("BOOK_ROOT")
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixture.build_book(tmp)
            chapters = _fixture.load_module(root, "chapters")
            body = chapters.chapter_body
            packages = {
                "org.example": {
                    "lines": 200,
                    "files": 2,
                    "summary": "示例包",
                    "depends_on": {},
                    "key_classes": [
                        {
                            "name": "Small",
                            "lines": 10,
                            "kind": "type",
                            "public_methods": 0,
                            "summary": "s",
                            "rel": "a.go",
                            "api": [],
                            "api_lines": {},
                        },
                        {
                            "name": "Big",
                            "lines": 90,
                            "kind": "type",
                            "public_methods": 0,
                            "summary": "b",
                            "rel": "b.go",
                            "api": [],
                            "api_lines": {},
                        },
                        {
                            "name": "Middle",
                            "lines": 30,
                            "kind": "type",
                            "public_methods": 0,
                            "summary": "m",
                            "rel": "m.go",
                            "api": [],
                            "api_lines": {},
                        },
                    ],
                }
            }
            ordered = [("org.example", packages["org.example"])]
            ctx = body._chapter_context(1, packages, ordered, 200)
            with mock.patch.object(
                body, "_generation", return_value={"max_classes_per_package": 3}
            ):
                lines = body._map_sections(1, packages, ctx)
            _fixture._restore_config(previous)
            if previous_root is None:
                os.environ.pop("BOOK_ROOT", None)
            else:
                os.environ["BOOK_ROOT"] = previous_root
            names = []
            for line in lines:
                cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
                if len(cells) >= 2 and cells[0].strip("`") in {"Big", "Middle", "Small"}:
                    names.append(cells[0].strip("`"))
            self.assertEqual(names, ["Big", "Middle", "Small"])

    def test_per_class_guide_orders_by_scale(self) -> None:
        packages = [
            (
                "demo",
                {
                    "key_classes": [
                        {"name": "Small", "lines": 8, "kind": "type"},
                        {"name": "Big", "lines": 90, "kind": "type"},
                        {"name": "Middle", "lines": 30, "kind": "function"},
                    ]
                },
            )
        ]
        names = [row["name"] for _pkg, row in api_sections._guide_entries(packages)]
        self.assertEqual(names, ["Big", "Middle", "Small"])


class GeneratedTextIntegrityTest(unittest.TestCase):
    def test_llm_contract_rejects_boilerplate_absolute_claims_and_fragments(self) -> None:
        facts = {"symbols": "Engine.start", "anchors": "Engine.go:8", "excerpts": "func start() {}"}
        boiler = "本章的组件共同构成职责边界，Engine.start 与 Engine.go:8 说明协作。"
        self.assertTrue(
            any("boilerplate" in p for p in contract.check("architecture", boiler, facts))
        )
        absolute = "Engine.start 是唯一公开入口，见 Engine.go:8 与全局入口说明。"
        self.assertTrue(
            any("absolute/ranking" in p for p in contract.check("architecture", absolute, facts))
        )
        invented_dotted = "Engine.start 调用 Stats.Sub，坐标 Engine.go:8，说明撤销统计。"
        self.assertTrue(
            any("Stats.Sub" in p for p in contract.check("architecture", invented_dotted, facts))
        )
        fragment = "Engine.start 说明在这里：为什么："
        self.assertTrue(
            any("half-written" in p for p in contract.check("architecture", fragment, facts))
        )

    def test_fallbacks_have_no_generic_fillers_or_truncation_marks(self) -> None:
        evidence = {
            "packages": [
                {
                    "name": "bolt",
                    "role_label": "基础层",
                    "fan_in": 1,
                    "internal_dependencies": 0,
                    "external_dependencies": 16,
                    "lines": 400,
                    "files": 4,
                }
            ],
            "units": [
                {
                    "name": "Tx",
                    "package": "bolt",
                    "kind": "type",
                    "lines": 200,
                    "public_api": 19,
                    "call_degree": 4,
                    "symbol": "Tx.Commit",
                    "anchor": "tx.go:20",
                    "declaration_anchor": "tx.go:10",
                    "anchors": ["tx.go:20"],
                    "summary": "Tx represents a transaction on the database.",
                    "api": ["Commit", "Rollback"],
                }
            ],
            "paths": [
                {
                    "entry": "Commit",
                    "entry_anchor": "tx.go:10",
                    "sink": "freelist.allocate",
                    "sink_anchor": "freelist.go:8",
                    "hops": 3,
                }
            ],
            "path_count": 12,
            "dependencies": [],
            "dependency_counts": {"internal": 0, "external": 16, "total": 16},
            "invariants": [],
            "failures": [],
        }
        texts = [
            design_fallbacks.synthesis_fallback(evidence),
            design_fallbacks.flows_fallback(evidence),
            design_fallbacks.tradeoffs_fallback(evidence),
        ]
        for text in texts:
            self.assertNotIn("…", text)
            for phrase in (
                "共同构成",
                "职责摘要与接口是理解",
                "设计取舍与风险集中在",
                "流程约束与失败点落在",
                "权衡集中在约束与失败处理",
            ):
                self.assertNotIn(phrase, text)
        self.assertIn("freelist.allocate", texts[1])

    def test_figures_and_api_sections_remove_truncation_placeholders(self) -> None:
        packages = {
            "bolt": {
                "lines": 400,
                "files": 2,
                "depends_on": {f"pkg{i}": i for i in range(1, 9)},
                "key_classes": [
                    {
                        "name": f"VeryLongTypeName{i}",
                        "kind": "type",
                        "lines": 100 - i,
                        "public_methods": 1,
                        "rel": f"pkg{i}go.go",
                        "file": f"pkg{i}go.go",
                        "api": ["Run"],
                        "api_lines": {"Run": 1},
                    }
                    for i in range(1, 5)
                ],
                "paths": [],
            }
        }
        for fig in architecture.figures(packages, width=60).values():
            joined = "\n".join(fig.ascii)
            self.assertNotIn("…", joined)
            self.assertNotIn("其余", joined)
        api_text = "\n".join(
            api_sections.api_section(
                2,
                {
                    "facts": {"take": 4},
                    "pkgs_sorted": list(packages.items()),
                },
                tpl=lambda _k, fallback, **kw: fallback.format(**kw),
                table=lambda headers, rows: [",".join(headers)],
                mark=lambda _name, lines: lines,
                dep_count=lambda _info: 0,
                max_rows=20,
            )
        )
        self.assertNotIn("§2 的候选单元表", api_text)
        self.assertIn("§2.2 的候选单元表", api_text)
        self.assertIn("§2.3.3", api_text)

    def test_state_changes_extract_dotted_and_indexed_writes(self):
        text = (
            "func (tx *Tx) Commit() {\n"
            "  if tx.pending == nil { return }\n"
            "  tx.pending = append(tx.pending, 1)\n"
            "  tx.pages[0] = page\n"
            "  c->count += 1\n"
            "  tx.count++\n"
            "  local := 2\n"
            "  delete(tx.index, key)\n"
            "}\n"
        )
        changes = mechanism_dossier.state_changes(text)
        pairs = [(row["target"], row["operator"]) for row in changes]
        self.assertIn(("tx.pending", "="), pairs)
        self.assertIn(("tx.pages[0]", "="), pairs)
        self.assertIn(("c->count", "+="), pairs)
        self.assertIn(("tx.count", "++"), pairs)
        self.assertIn(("tx.index", "delete()"), pairs)
        self.assertNotIn("local", [target for target, _op in pairs])
        self.assertNotIn(("tx.pending", "=="), pairs)


class JavaInterfaceFactTest(unittest.TestCase):
    def test_java_interface_implementations_are_inferred_from_clauses(self):
        with tempfile.TemporaryDirectory() as root:
            _write(
                root,
                "pkg/Store.java",
                "package demo;\npublic interface Store { void put(String k); String get(String k); }\n",
            )
            _write(
                root,
                "pkg/MemoryStore.java",
                "package demo;\npublic class MemoryStore implements Store {\n"
                "  public void put(String k) {}\n  public String get(String k) { return k; }\n}\n",
            )
            package = languages.get("java").analyze(root)["packages"]["demo"]
        self.assertEqual(
            package["interface_impls"],
            [
                {
                    "interface": "Store",
                    "methods": ["get", "put"],
                    "implementers": ["MemoryStore"],
                }
            ],
        )


class PythonInterfaceFactTest(unittest.TestCase):
    def test_python_protocol_implementations_are_inferred_from_methods(self):
        with tempfile.TemporaryDirectory() as root:
            _write(
                root,
                "pkg/store.py",
                "from typing import Protocol\n\nclass Store(Protocol):\n"
                "    def put(self, k): ...\n    def get(self, k): ...\n\n"
                "class MemoryStore:\n    def put(self, k): pass\n    def get(self, k): return k\n"
                "class Partial:\n    def get(self, k): return k\n",
            )
            package = languages.get("python").analyze(root)["packages"]["pkg"]
        self.assertEqual(
            package["interface_impls"],
            [
                {
                    "interface": "Store",
                    "methods": ["get", "put"],
                    "implementers": ["MemoryStore"],
                }
            ],
        )


class RustInterfaceFactTest(unittest.TestCase):
    def test_rust_trait_implementations_are_inferred_from_impl_blocks(self):
        with tempfile.TemporaryDirectory() as root:
            _write(
                root,
                "src/store.rs",
                "pub trait Store {\n    fn put(&self);\n    fn get(&self);\n}\n"
                "pub struct MemoryStore;\n"
                "impl Store for MemoryStore {\n    fn put(&self) {}\n    fn get(&self) {}\n}\n",
            )
            package = languages.get("rust").analyze(root)["packages"]["src"]
        self.assertEqual(
            package["interface_impls"],
            [
                {
                    "interface": "Store",
                    "methods": ["get", "put"],
                    "implementers": ["MemoryStore"],
                }
            ],
        )


class CCallPathTest(unittest.TestCase):
    def test_c_function_calls_resolve_to_readable_paths(self):
        with tempfile.TemporaryDirectory() as root:
            _write(
                root,
                "flow/flow.c",
                "static int leaf(int x) { return x + 1; }\n"
                "int middle(int x) { return leaf(x); }\n"
                "int top(int x) { return middle(x); }\n",
            )
            package = languages.get("c").analyze(root)["packages"]["flow"]
        paths = package["paths"]
        self.assertTrue(paths)
        by_entry = {row["entry"]: row for row in paths}
        self.assertEqual(by_entry["top"]["sink"], "leaf")
        self.assertGreaterEqual(by_entry["top"]["hops"], 2)
        self.assertIn("middle", [step["call"] for step in by_entry["top"]["steps"]])


class MechanismStepNarrativeTest(unittest.TestCase):
    def test_rule_comments_do_not_promote_a_previous_paragraph(self):
        rows = _syntax.rule_rows(
            [
                (442, "Begin starts a new transaction.", False),
                (443, "", False),
                (444, "IMPORTANT: You must close read-only transactions after use.", False),
            ],
            _syntax.INVARIANT_WORDS,
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["line"], 444)
        self.assertTrue(rows[0]["text"].startswith("IMPORTANT: You must close"))
        self.assertNotIn("Begin starts", rows[0]["text"])

    def test_body_steps_carry_input_state_branch_and_cost(self):
        body = (
            "func (l *Ledger) release() error {\n"
            "  if l.pending == nil { return nil }\n"
            "  l.pending = nil\n"
            "  if err := l.flush(); err != nil { l.rollback(); return err }\n"
            "  return nil\n"
            "}\n"
        )
        analysis = mechanism_dossier.analyze_body(body, "ledger.go:10", limit=8)
        self.assertIn("l.pending", [row["target"] for row in analysis["changes"]])
        self.assertTrue(any(row["call"] == "l.flush" for row in analysis["main"]))
        self.assertTrue(any(row["call"] == "l.rollback" for row in analysis["conditional"]))
        paragraph = design_fallbacks.body_step_paragraph(
            analysis, label="Ledger.release", anchor="ledger.go:10", sinks="`Ledger.flush`"
        )
        for marker in ("输入侧", "状态变化写入", "条件", "落点", "代价"):
            self.assertIn(marker, paragraph)
        self.assertIn("ledger.go:13", paragraph)
        self.assertTrue(paragraph.endswith("。"))

    def test_core_mechanism_targets_cover_commit_and_rollback_entries(self):
        packages = [
            (
                "demo",
                {
                    "lines": 200,
                    "files": 1,
                    "key_classes": [
                        {
                            "name": "Ledger",
                            "kind": "type",
                            "lines": 120,
                            "importance": 3.0,
                            "rel": "ledger.go",
                            "api": ["Commit", "Rollback"],
                            "api_lines": {"Commit": 10, "Rollback": 40},
                        }
                    ],
                    "paths": [
                        {
                            "entry": "Commit",
                            "entry_rel": "ledger.go",
                            "entry_line": 10,
                            "sink": "Ledger.write",
                            "sink_rel": "ledger.go",
                            "sink_line": 30,
                            "hops": 1,
                            "steps": [{"call": "Ledger.write", "rel": "ledger.go", "line": 12}],
                            "broken_at": "",
                        },
                        {
                            "entry": "Rollback",
                            "entry_rel": "ledger.go",
                            "entry_line": 40,
                            "sink": "Ledger.release",
                            "sink_rel": "ledger.go",
                            "sink_line": 60,
                            "hops": 1,
                            "steps": [{"call": "Ledger.release", "rel": "ledger.go", "line": 42}],
                            "broken_at": "",
                        },
                    ],
                },
            )
        ]
        bodies = {
            "Ledger.Commit": ("func (l *Ledger) Commit() {\n  l.pending = nil\n  l.write()\n}\n"),
            "Ledger.Rollback": (
                "func (l *Ledger) Rollback() {\n  l.pending = nil\n  if l.err { l.release() }\n}\n"
            ),
        }
        targets = design_sections.core_mechanism_targets(
            packages,
            limit=6,
            excerpt_fn=lambda call, _anchor: bodies.get(call, ""),
        )
        symbols = [row["symbol"] for row in targets]
        self.assertIn("Ledger.Commit", symbols)
        self.assertIn("Ledger.Rollback", symbols)
        paragraphs = design_fallbacks.core_mechanism_paragraphs(
            {"core_mechanisms": targets}, limit=6
        )
        joined = "\n".join(paragraphs)
        self.assertIn("Ledger.Commit", joined)
        self.assertIn("Ledger.Rollback", joined)
        self.assertIn("状态变化写入", joined)
        commit = next(row for row in targets if row["symbol"] == "Ledger.Commit")
        rollback = next(row for row in targets if row["symbol"] == "Ledger.Rollback")
        self.assertEqual([step["call"] for step in commit["chain"]], ["Ledger.write"])
        self.assertEqual([step["call"] for step in rollback["chain"]], ["Ledger.release"])

    def test_core_mechanism_targets_cover_the_quality_demand_methods(self):
        write_checks = importlib.import_module("lib.write_checks")
        info = {
            "lines": 120,
            "files": 2,
            "key_classes": [
                {
                    "name": "Ledger",
                    "kind": "type",
                    "lines": 80,
                    "importance": 2.0,
                    "rel": "ledger.go",
                    "api": ["IsReadOnly", "Sub"],
                    "api_lines": {"IsReadOnly": 10, "Sub": 20},
                },
                {
                    "name": "Node",
                    "kind": "type",
                    "lines": 40,
                    "importance": 1.0,
                    "rel": "node.go",
                    "api": ["validate", "write"],
                    "api_lines": {"validate": 5, "write": 15},
                },
            ],
            "paths": [],
        }
        packages = [("demo", info)]
        demand = write_checks.core_method_demand({"demo": info})
        self.assertTrue(demand)
        targets = design_sections.core_mechanism_targets(
            packages, limit=len(demand), excerpt_fn=lambda _call, _anchor: ""
        )
        covered = {row["method"] for row in targets}
        for method in demand:
            self.assertIn(method, covered)

    def test_core_mechanism_targets_include_type_without_verb_named_methods(self):
        packages = [
            (
                "demo",
                {
                    "lines": 80,
                    "files": 1,
                    "key_classes": [
                        {
                            "name": "Widget",
                            "kind": "type",
                            "lines": 50,
                            "importance": 2.0,
                            "rel": "widget.go",
                            "api": ["render"],
                            "api_lines": {"render": 5},
                        }
                    ],
                    "paths": [],
                },
            )
        ]
        targets = design_sections.core_mechanism_targets(
            packages, limit=6, excerpt_fn=lambda _call, _anchor: ""
        )
        self.assertTrue(
            any(row["owner"] == "Widget" and row["method"] == "render" for row in targets)
        )

    def test_state_changes_exclude_equality_and_bare_local_calls(self):
        self.assertEqual(
            mechanism_dossier.state_changes("func f() { if tx.pending == nil { return } }"),
            [],
        )
        self.assertEqual(
            mechanism_dossier.state_changes("func f() { if tx.pending != nil { close(ch) } }"),
            [],
        )
        self.assertEqual(
            mechanism_dossier.state_changes("func f() { tx.pending = nil }"),
            [{"target": "tx.pending", "operator": "="}],
        )

    def test_call_plan_classifies_python_if_else(self):
        body = (
            "def commit(self):\n"
            "    self.write()\n"
            "    if self.failed:\n"
            "        self.rollback()\n"
            "    else:\n"
            "        self.finish()\n"
        )
        plan = mechanism_dossier.call_plan(body, limit=8)
        self.assertEqual(plan["main"], ["self.write"])
        self.assertIn("self.rollback", plan["conditional"])
        self.assertIn("self.finish", plan["conditional"])
        self.assertNotIn("self.rollback", plan["main"])
        self.assertNotIn("self.finish", plan["main"])

    def test_call_plan_handles_allman_multiline_signature_and_else(self):
        go_body = (
            "func (t *Tx) Commit(\n"
            "    force bool,\n"
            ") {\n"
            "  t.write()\n"
            "  if force {\n"
            "    t.rollback()\n"
            "  } else {\n"
            "    t.flush()\n"
            "  }\n"
            "}\n"
        )
        go_plan = mechanism_dossier.call_plan(go_body, limit=8)
        self.assertEqual(go_plan["main"], ["t.write"])
        self.assertIn("t.rollback", go_plan["conditional"])
        self.assertIn("t.flush", go_plan["conditional"])
        c_body = "int top(int x)\n{\n  return obj.middle(x);\n}\n"
        self.assertEqual(mechanism_dossier.call_plan(c_body, limit=8)["main"], ["obj.middle"])

    def test_call_plan_keeps_multiline_go_condition_calls_conditional(self):
        body = (
            "func (t *Tx) Commit() {\n"
            "  t.prepare()\n"
            "  if err != nil &&\n"
            "      t.dirty() {\n"
            "    t.write()\n"
            "  }\n"
            "  t.finish()\n"
            "}\n"
        )
        steps = mechanism_dossier.call_plan_steps(body, limit=8)
        main = [row["call"] for row in steps["main"]]
        conditional = [row["call"] for row in steps["conditional"]]
        self.assertEqual(main, ["t.prepare", "t.finish"])
        self.assertIn("t.dirty", conditional)
        self.assertIn("t.write", conditional)
        self.assertNotIn("t.dirty", main)
        condition = next(
            row["condition"] for row in steps["conditional"] if row["call"] == "t.write"
        )
        self.assertEqual(condition, "err != nil && t.dirty()")

    def test_call_plan_keeps_c_unbraced_if_else_from_capturing_following_calls(self):
        body = (
            "int handle(int x)\n"
            "{\n"
            "  obj.prepare(x);\n"
            "  if (x < 0) return -1;\n"
            "  else return 0;\n"
            "  obj.finish(x);\n"
            "}\n"
        )
        steps = mechanism_dossier.call_plan_steps(body, limit=8)
        main = [row["call"] for row in steps["main"]]
        self.assertEqual(main, ["obj.prepare", "obj.finish"])

    def test_path_steps_use_call_site_lines_not_declaration_lines(self):
        with tempfile.TemporaryDirectory() as root:
            _write(
                root,
                "flow/flow.c",
                "static int leaf(int x) { return x + 1; }\n"
                "int middle(int x) { return leaf(x); }\n"
                "int top(int x) { return middle(x); }\n",
            )
            package = languages.get("c").analyze(root)["packages"]["flow"]
        top = next(row for row in package["paths"] if row["entry"] == "top")
        self.assertTrue(top["steps"])
        step = top["steps"][0]
        self.assertEqual(step["line"], 3)
        self.assertEqual(top["steps"][1]["line"], 2)
        self.assertEqual(top["sink_line"], 1)


class MechanismFactInjectionTest(unittest.TestCase):
    """Mechanism prompts carry complete body facts and the contract enforces coverage."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.chapters = _fixture.load_module(self.root, "chapters")
        self.body = self.chapters.chapter_body
        self.design = self.body.design_sections

    def _packages(self) -> dict:
        return {
            "org.example": {
                "lines": 160,
                "files": 2,
                "summary": "核心引擎",
                "depends_on": {},
                "key_classes": [
                    {
                        "name": "Engine",
                        "kind": "type",
                        "lines": 120,
                        "public_methods": 2,
                        "summary": "核心引擎",
                        "rel": "Engine.java",
                        "line": 10,
                        "api": ["Commit", "Rollback"],
                        "api_lines": {"Commit": 20, "Rollback": 40},
                    },
                    {
                        "name": "Job",
                        "kind": "type",
                        "lines": 30,
                        "public_methods": 1,
                        "summary": "作业",
                        "rel": "Job.java",
                        "line": 5,
                        "api": ["run"],
                        "api_lines": {"run": 7},
                    },
                ],
                "paths": [
                    {
                        "entry": "Engine.Commit",
                        "entry_rel": "Engine.java",
                        "entry_line": 20,
                        "sink": "Engine.release",
                        "sink_rel": "Engine.java",
                        "sink_line": 60,
                        "hops": 2,
                        "steps": [
                            {"call": "Engine.write", "rel": "Engine.java", "line": 22},
                            {"call": "Engine.flush", "rel": "Engine.java", "line": 23},
                        ],
                    }
                ],
                "invariants": [
                    {
                        "kind": "assert",
                        "text": "pending must drain",
                        "rel": "Engine.java",
                        "line": 30,
                    }
                ],
                "failures": [
                    {
                        "type": "panic",
                        "mode": "panic",
                        "reason": "write failed",
                        "rel": "Engine.java",
                        "line": 24,
                    }
                ],
            }
        }

    _BODIES = {
        "Engine.Commit": (
            "func (e *Engine) Commit() error {\n"
            "  e.pending = append(e.pending, 1)\n"
            "  if err := e.write(); err != nil { e.rollback(); return err }\n"
            "  e.flush()\n"
            "  return nil\n"
            "}\n"
        ),
        "Engine.write": "func (e *Engine) write() error { return nil }\n",
        "Engine.flush": "func (e *Engine) flush() error { return nil }\n",
        "Engine.rollback": "func (e *Engine) rollback() { e.pending = nil }\n",
        "Engine.release": "func (e *Engine) release() {}\n",
    }

    def _facts(self) -> tuple[dict, dict]:
        packages = self._packages()
        ordered = [("org.example", packages["org.example"])]
        ctx = self.body._chapter_context(1, packages, ordered, 160)
        ctx["chapter_file"] = "ch1-test.md"
        ctx["chapter_title"] = "核心机制"
        with mock.patch.object(
            self.design,
            "_method_excerpt",
            side_effect=lambda call, _anchor: self._BODIES.get(call, ""),
        ):
            evidence = self.design.chapter_evidence_for(ctx, {}, lambda _unit: "")
        return self.design._prompt_facts(ctx, evidence), evidence

    def test_mechanism_prompt_injects_complete_state_branch_failure_order_and_declarations(self):
        facts, evidence = self._facts()
        self.assertIn("e.pending = append(e.pending, 1)", facts["state_changes"])
        self.assertIn("err != nil", facts["branches"])
        self.assertIn("e.rollback", facts["failure_recovery"])
        self.assertIn("e.flush", facts["persistence_order"])
        self.assertIn("Engine.java:10", facts["declarations"])
        self.assertIn("e.pending", facts["required_facts"])
        self.assertEqual(facts["counts"], design_sections_counts(evidence))
        # The contract rejects a draft that drops a required mechanism fact.
        contract = importlib.import_module("lib._llm_contract")
        draft = (
            "机制 `Engine.Commit`（`Engine.java:20`）把 `e.pending = append(e.pending, 1)` "
            "写入状态字段 e.pending；条件 `err != nil` 成立时调用 `e.write` 并在失败分支"
            "执行 `e.rollback` 恢复；主干按源码顺序执行 `e.flush` 持久化，声明点 `Engine` "
            "位于 `Engine.java:10`。"
        ) * 8
        problems = contract.check("mechanism", draft, facts)
        self.assertFalse([p for p in problems if "required mechanism facts" in p], problems)
        self.assertFalse([p for p in problems if "identifiers absent" in p], problems)
        missing = draft.replace("e.pending", "状态字段")
        problems = contract.check("mechanism", missing, facts)
        self.assertTrue(any("required mechanism facts" in p for p in problems), problems)

    def test_offline_chapter_rebuild_uses_model_mechanism_narrative_without_step_wall(self):
        draft = (
            "机制 `Engine.Commit`（`Engine.java:20`）把 `e.pending = append(e.pending, 1)` "
            "写入状态字段 e.pending；条件 `err != nil` 成立时调用 `e.write` 并在失败分支"
            "执行 `e.rollback` 恢复；主干按源码顺序执行 `e.flush` 持久化，声明点 `Engine` "
            "位于 `Engine.java:10`。"
        ) * 5
        real_prose = self.body.prose
        captured: dict = {}

        def fake_prose(kind, fallback, enabled=None, **facts):
            if kind in ("mechanism", "architecture", "flows", "tradeoffs"):
                if kind == "mechanism":
                    captured.update(facts)
                return real_prose(kind, fallback, enabled=True, **facts)
            return fallback

        with (
            mock.patch.object(self.body, "prose", side_effect=fake_prose),
            mock.patch.object(
                self.design,
                "_method_excerpt",
                side_effect=lambda call, _anchor: self._BODIES.get(call, ""),
            ),
            mock.patch.object(self.design, "source_excerpt", return_value=""),
            mock.patch("lib._llm.complete", return_value=draft),
            mock.patch.dict(
                self.chapters.CHAPTER_SPEC, {"ch1-test.md": [(1, "核心机制")]}, clear=True
            ),
        ):
            text = self.chapters.render_chapter(
                {"file": "ch1-test.md", "source_lines": 160, "packages": self._packages()}
            )
        self.assertIn("e.pending = append(e.pending, 1)", captured["state_changes"])
        overview = text[text.index("机制总览") : text.index("经典设计与风险要点")]
        self.assertIn("机制 Engine.Commit", overview)
        self.assertIn("e.rollback", overview)
        self.assertIn("e.flush", overview)
        self.assertIn("Engine.java:10", overview)
        self.assertNotIn("代价与边界", text)
        self.assertNotIn("详见术语表", text)


def design_sections_counts(evidence: dict) -> str:
    facts = importlib.import_module("ingest.mechanism_facts")
    return facts.counts_text(evidence)


if __name__ == "__main__":
    unittest.main()
