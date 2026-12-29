#!/usr/bin/env python3
"""Mechanism fact edge cases: parsing, deduplication and summary prompt facts."""

from __future__ import annotations

import importlib
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")


def _write_go(root: str, name: str, text: str) -> None:
    with open(os.path.join(root, name), "w", encoding="utf-8") as handle:
        handle.write(text)


def _line_of(text: str, needle: str) -> int:
    for lineno, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return lineno
    raise AssertionError(f"missing fixture line: {needle}")


class MechanismFactEdgeTest(unittest.TestCase):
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
                    }
                ],
                "paths": [],
            }
        }

    _BODIES = {
        "Engine.Commit": (
            "func (e *Engine) Commit() error {\n"
            "  e.pending = append(e.pending, 1)\n"
            "  e.flush()\n"
            "  return nil\n"
            "}\n"
        )
    }

    def test_method_free_call_is_not_reported_as_builtin_state_write(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        text = (
            "func (tx *Tx) Commit() {\n"
            "  tx.db.freelist.free(tx.meta.txid, tx.db.page(tx.meta.freelist))\n"
            "}\n"
        )
        changes = dossier.state_changes(text)
        self.assertNotIn(
            ("tx.meta.txid", "free()"), [(c["target"], c["operator"]) for c in changes]
        )

    def test_state_assignment_with_append_counts_once(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        body = (
            "func (tx *Tx) OnCommit(fn func()) {\n"
            "\ttx.commitHandlers = append(tx.commitHandlers, fn)\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:137")
        self.assertEqual(analysis["changes_total"], 1)
        self.assertEqual(len(analysis["changes"]), 1)
        paragraph = fallbacks.body_step_paragraph(analysis, label="Tx.OnCommit", anchor="tx.go:137")
        self.assertIn("1 写入", paragraph)

    def test_fields_read_exclude_package_qualified_types_and_constants(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        body = (
            "func (tx *Tx) WriteTo(w io.Writer) (int64, error) {\n"
            "  f, err := os.OpenFile(tx.db.path, os.O_RDONLY|tx.WriteFlag, 0)\n"
            "  if err != nil { return 0, err }\n"
            "  defer func() { _ = f.Close() }()\n"
            "  return 0, nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:304")
        fields = analysis["fields_read"]
        self.assertNotIn("io.Writer", fields)
        self.assertNotIn("os.O_RDONLY", fields)
        self.assertIn("tx.db.path", fields)
        self.assertIn("tx.WriteFlag", fields)

    def test_branch_without_call_renders_return_effect(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        defects = importlib.import_module("lib.chapter_defects")
        body = (
            "func (tx *Tx) rollback() error {\n"
            "  if tx.db == nil { return ErrTxClosed }\n"
            "  if tx.writable { tx.db.freelist.rollback(tx.meta.txid) }\n"
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:249")
        paragraph = fallbacks.body_step_paragraph(analysis, label="Tx.rollback", anchor="tx.go:249")
        self.assertIn("ErrTxClosed", paragraph)
        self.assertNotIn("调用 ；", paragraph)
        self.assertEqual(defects.empty_branch_call_sentences(paragraph), 0)

    def test_structure_field_entries_wrap_at_entry_boundary(self):
        figures = importlib.import_module("ingest.narrative_figures")
        lines: list[str] = []
        figures._wrapped_entries(
            lines,
            "字段引用类型",
            ["pages: map[pgid]*page（tx.go:30）", "stats: TxStats（tx.go:31）"],
            24,
        )
        joined = "\n".join(lines)
        self.assertIn("map[pgid]*page", joined)
        self.assertNotIn("map[\n", joined)

    def test_call_plan_marks_argument_calls_and_loop_callback(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        body = (
            "func (tx *Tx) Commit() {\n"
            "  tx.db.freelist.free(tx.meta.txid, tx.db.page(tx.meta.freelist))\n"
            "  for _, fn := range tx.commitHandlers {\n"
            "    fn()\n"
            "  }\n"
            "}\n"
        )
        steps = dossier.call_plan_steps(body, limit=8)
        page = next(row for row in steps["main"] if row["call"] == "tx.db.page")
        self.assertTrue(page.get("argument"))
        loop = next(row for row in steps["conditional"] if row["call"] == "fn")
        self.assertIn("commitHandlers", loop["condition"])

    def test_errors_keep_string_literals_and_exclude_return_nil(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        text = (
            "func (tx *Tx) write() error {\n"
            '  if bad { return fmt.Errorf("bad %d", n) }\n'
            '  panic("boom")\n'
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(text, "tx.go:10")
        texts = [row["text"] for row in analysis["errors"]]
        self.assertTrue(any('fmt.Errorf("bad %d", n)' in line for line in texts), texts)
        self.assertTrue(any('panic("boom")' in line for line in texts), texts)
        self.assertFalse(any(line.strip() == "return nil" for line in texts), texts)

    def test_core_mechanism_rows_deduplicate_call_site_aliases_by_short_name(self):
        facts = importlib.import_module("ingest.mechanism_facts")
        evidence = {
            "mechanisms": [{"entry": "Commit", "entry_anchor": "tx.go:144", "body_analysis": {}}],
            "core_mechanisms": [
                {"symbol": "Tx.Commit", "anchor": "tx.go:144"},
                {"symbol": "tx.write", "anchor": "tx.go:182"},
            ],
        }
        labels = [label for label, _row in facts._mechanism_rows(evidence)]
        self.assertEqual(labels, ["Commit", "tx.write"])

    def test_failure_branches_keep_every_rollback_and_cleanup_anchor(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        body = (
            "func (t *Tx) Commit() error {\n"
            "  if err := t.prepare(); err != nil {\n"
            "    t.rollback()\n"
            "    return err\n"
            "  }\n"
            "  if err := t.write(); err != nil {\n"
            "    t.rollback()\n"
            "    return err\n"
            "  }\n"
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:10")
        recovery = facts._recovery_lines("Commit", analysis)
        self.assertEqual(len(recovery), 2)
        self.assertIn("tx.go:12", recovery[0])
        self.assertIn("tx.go:16", recovery[1])
        self.assertTrue(all("t.rollback" in row for row in recovery))

    def test_capped_state_changes_state_the_omitted_count(self):
        facts = importlib.import_module("ingest.mechanism_facts")
        body = "\n".join(
            ["func (s *S) apply(other S) {"] + [f"  s.f{i} = other.f{i}" for i in range(6)] + ["}"]
        )
        analysis = importlib.import_module("ingest.mechanism_dossier").analyze_body(
            body, "s.go:10", limit=3, change_limit=3
        )
        self.assertEqual(analysis["changes_total"], 6)
        self.assertEqual(analysis["changes_omitted"], 3)
        rows = facts._changes("S.apply", analysis)
        self.assertTrue(any("另有 3 项状态写入未列出" in row for row in rows), rows)

    def test_path_steps_separate_declaration_from_call_site(self):
        languages = importlib.import_module("ingest.languages")
        dossier = importlib.import_module("ingest.mechanism_dossier")
        design = importlib.import_module("ingest.design_sections")
        source = (
            "package demo\n\n"
            "type Store struct{ current int }\n\n"
            "func (s *Store) Cursor() int { return s.current }\n\n"
            "func (s *Store) Spill() int { return s.Cursor() }\n"
        )
        with tempfile.TemporaryDirectory() as root:
            _write_go(root, "store.go", source)
            package = languages.get("go").analyze(root)["packages"]["demo"]
        paths = package["paths"]
        path = next(row for row in paths if row["sink"].endswith("Cursor"))
        step = next(item for item in path["steps"] if item["call"].endswith("Cursor"))
        cursor_line = _line_of(source, "func (s *Store) Cursor() int")
        spill_line = _line_of(source, "func (s *Store) Spill() int")
        call_line = _line_of(source, "return s.Cursor()")
        self.assertEqual((step["decl_rel"], step["decl_line"]), ("store.go", cursor_line))
        self.assertEqual(step["line"], call_line)
        self.assertNotEqual(step["line"], cursor_line)
        normalised = design._evidence_path_steps(path)
        self.assertEqual(normalised[0]["anchor"], f"store.go:{call_line}")
        self.assertEqual(normalised[0]["declaration_anchor"], f"store.go:{cursor_line}")
        dossier_rows = dossier.build_mechanisms(paths, package["invariants"], package["failures"])
        chain_steps = [
            row for item in dossier_rows for chain in dossier.chains_of(item) for row in chain
        ]
        cursor = next(row for row in chain_steps if row["call"].endswith("Cursor"))
        self.assertEqual(cursor["anchor"], f"store.go:{cursor_line}")
        self.assertEqual(cursor.get("call_anchor"), f"store.go:{call_line}")
        self.assertEqual(_line_of(source, "func (s *Store) Spill"), spill_line)

    def test_core_mechanism_rows_drop_stdlib_and_call_site_aliases(self):
        languages = importlib.import_module("ingest.languages")
        outline_targets = importlib.import_module("ingest.outline_targets")
        mechanism_facts = importlib.import_module("ingest.mechanism_facts")
        source = (
            "package demo\n\n"
            "type Tx struct{ slot int }\n\n"
            "func (tx *Tx) Commit() error {\n"
            "  if _, err := f.Seek(0, 0); err != nil {\n"
            "    return err\n"
            "  }\n"
            "  tx.sync()\n"
            "  return nil\n"
            "}\n\n"
            "func (tx *Tx) sync() {\n"
            "  tx.page(0)\n"
            "}\n\n"
            "func (tx *Tx) page(n int) int {\n"
            "  tx.slot = n\n"
            "  return tx.slot\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as root:
            _write_go(root, "demo.go", source)
            package = languages.get("go").analyze(root)["packages"]["demo"]
            info = {**package, "key_classes": package["classes"]}

            def _locate(name, root=None):
                return os.path.join(tmp_dir, name)

            tmp_dir = root
            with mock.patch.object(outline_targets._excerpt, "locate", side_effect=_locate):
                targets = outline_targets.core_mechanism_targets([("demo", info)], limit=10)
        labels = [row["symbol"] for row in targets]
        self.assertNotIn("f.Seek", labels)
        self.assertFalse(any(label.startswith(("tx.", "b.")) for label in labels), labels)
        commit = next(row for row in targets if row["symbol"] == "Tx.Commit")
        sync_step = next(step for step in commit["chain"] if step["call"] == "Tx.sync")
        self.assertEqual(sync_step["anchor"], f"demo.go:{_line_of(source, 'func (tx *Tx) sync()')}")
        self.assertEqual(sync_step["call_anchor"], f"demo.go:{_line_of(source, '  tx.sync()')}")
        if "Tx.page" in labels:
            page = next(row for row in targets if row["symbol"] == "Tx.page")
            self.assertEqual(
                page["anchor"], f"demo.go:{_line_of(source, 'func (tx *Tx) page(n int)')}"
            )
        facts = mechanism_facts.core_evidence_lines({"mechanisms": [], "core_mechanisms": targets})
        joined = "\n".join(facts)
        self.assertNotIn("- `f.Seek`", joined)
        self.assertNotIn("- `tx.page`", joined)
        self.assertIn("- `Tx.Commit`", joined)

    def test_python_callee_owner_comes_from_the_declaration_not_the_call_site(self):
        languages = importlib.import_module("ingest.languages")
        outline_targets = importlib.import_module("ingest.outline_targets")
        source = (
            "def get(key):\n"
            "    return key\n\n"
            "def _helper(value):\n"
            "    return value + 1\n\n"
            "class Engine:\n"
            "    def write(self, value):\n"
            "        if _helper(value):\n"
            "            self._store(value)\n"
            "        if manifest.get(value):\n"
            "            self._store(value)\n\n"
            "    def _store(self, value):\n"
            "        self.value = value\n"
        )
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "engine.py")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(source)
            package = languages.get("python").analyze(root)["packages"]["root"]
            info = {**package, "key_classes": package["classes"]}
            with mock.patch.object(outline_targets._excerpt, "locate", return_value=path):
                targets = outline_targets.core_mechanism_targets([("root", info)], limit=10)
        labels = [row["symbol"] for row in targets]
        self.assertIn("_helper", labels)
        self.assertNotIn("Engine._helper", labels)
        self.assertIn("Engine._store", labels)
        self.assertNotIn("manifest.get", labels)
        self.assertIsNone(outline_targets._method_declaration(info, "manifest.get"))

    def test_type_field_data_model_flows_into_evidence_and_mechanism_facts(self):
        languages = importlib.import_module("ingest.languages")
        design_sections = importlib.import_module("ingest.design_sections")
        design_fallbacks = importlib.import_module("ingest.design_fallbacks")
        mechanism_facts = importlib.import_module("ingest.mechanism_facts")
        narrative_plan = importlib.import_module("ingest.narrative_plan")
        source = (
            "package demo\n\n"
            "// Ledger keeps pending writes.\n"
            "type Ledger struct {\n"
            "  // Mode selects the write mode.\n"
            "  Mode string\n"
            "  Retries int // maximum retry count\n"
            "  Pending []int // queued items\n"
            "  Labels map[string]string\n"
            "  ready bool\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory() as root:
            _write_go(root, "ledger.go", source)
            package = languages.get("go").analyze(root)["packages"]["demo"]
        unit = next(row for row in package["classes"] if row["name"] == "Ledger")
        fields = {row["name"]: row for row in unit["fields"]}
        self.assertEqual(
            (fields["Retries"]["type"], fields["Retries"]["comment"]),
            ("int", "maximum retry count"),
        )
        self.assertEqual(
            (fields["Pending"]["type"], fields["Pending"]["comment"]),
            ("[]int", "queued items"),
        )
        self.assertEqual(fields["Labels"]["type"], "map[string]string")
        self.assertEqual(fields["Mode"]["comment"], "Mode selects the write mode.")
        self.assertEqual(fields["Retries"]["line"], _line_of(source, "Retries int"))
        info = {**package, "key_classes": package["classes"]}
        evidence = design_sections.evidence_context(
            {"demo": info}, [("demo", info)], max_units=4, max_paths=0, max_mechanisms=1
        )
        models = mechanism_facts.data_model_rows(evidence)
        self.assertEqual([row["name"] for row in models], ["Ledger"])
        ledger = models[0]
        self.assertEqual(ledger["anchor"], f"ledger.go:{_line_of(source, 'type Ledger struct')}")
        self.assertEqual(
            {row["name"]: row["anchor"] for row in ledger["fields"]}["Retries"],
            f"ledger.go:{_line_of(source, 'Retries int')}",
        )
        fact = mechanism_facts.facts(evidence)
        self.assertIn("`Retries`: int", fact["data_models"])
        self.assertIn("maximum retry count", fact["data_models"])
        self.assertIn("`Retries`: int", fact["declarations"])
        section = "\n".join(design_fallbacks.core_mechanism_section(1, 1, evidence))
        self.assertIn("Ledger", section)
        self.assertIn("Retries", section)
        self.assertIn("maximum retry count", section)
        self.assertIn("Retries", design_fallbacks.synthesis_fallback(evidence))
        plan = narrative_plan.build_narrative_plan({"demo": info})
        self.assertEqual(plan["data_models"][0]["name"], "Ledger")
        self.assertIn("Retries", [row["name"] for row in plan["data_models"][0]["fields"]])

    def test_summary_prompt_carries_chapter_units_and_foreign_symbols(self):
        packages = self._packages()
        ordered = [("org.example", packages["org.example"])]
        ctx = self.body._chapter_context(1, packages, ordered, 160)
        ctx["chapter_file"] = "ch1-test.md"
        ctx["chapter_title"] = "核心机制"
        captured: dict = {}

        def fake_prose(kind, fallback, enabled=None, **facts):
            if kind == "summary":
                captured.update(facts)
            return fallback

        with (
            mock.patch.object(self.body, "prose", side_effect=fake_prose),
            mock.patch.object(
                self.design,
                "_method_excerpt",
                side_effect=lambda call, _anchor: self._BODIES.get(call, ""),
            ),
        ):
            self.body._summary_sections(1, packages, ctx, 10)
        self.assertEqual(captured["chapter"], "核心机制")
        self.assertIn("Engine", captured["required_facts"])
        self.assertIn("Engine", captured["symbols"])
        self.assertIn("foreign_symbols", captured)

    def test_diverging_paths_from_one_entry_keep_separate_chains(self):
        design_sections = importlib.import_module("ingest.design_sections")
        design_fallbacks = importlib.import_module("ingest.design_fallbacks")
        packages = [
            (
                "demo",
                {
                    "lines": 120,
                    "files": 1,
                    "key_classes": [
                        {
                            "name": "ReadPage",
                            "kind": "type",
                            "lines": 80,
                            "importance": 3.0,
                            "rel": "reader.go",
                            "api": ["ReadPage"],
                            "api_lines": {"ReadPage": 10},
                        }
                    ],
                    "paths": [
                        {
                            "entry": "ReadPage",
                            "entry_rel": "reader.go",
                            "entry_line": 10,
                            "sink": "ReadPageSize",
                            "sink_rel": "reader.go",
                            "sink_line": 20,
                            "hops": 1,
                            "steps": [{"call": "ReadPageSize", "rel": "reader.go", "line": 12}],
                            "broken_at": "",
                        },
                        {
                            "entry": "ReadPage",
                            "entry_rel": "reader.go",
                            "entry_line": 10,
                            "sink": "PageCommand.PrintLeaf",
                            "sink_rel": "reader.go",
                            "sink_line": 30,
                            "hops": 1,
                            "steps": [
                                {"call": "PageCommand.PrintLeaf", "rel": "reader.go", "line": 14}
                            ],
                            "broken_at": "",
                        },
                    ],
                },
            )
        ]
        targets = design_sections.core_mechanism_targets(
            packages, limit=4, excerpt_fn=lambda _call, _anchor: ""
        )
        target = next(row for row in targets if row["method"] == "ReadPage")
        chain_calls = [[step["call"] for step in chain] for chain in target["chains"]]
        self.assertEqual(chain_calls, [["ReadPageSize"], ["PageCommand.PrintLeaf"]])
        paragraphs = design_fallbacks.core_mechanism_paragraphs(
            {"core_mechanisms": targets}, limit=6
        )
        joined = "\n".join(paragraphs)
        self.assertIn("路径 1：`ReadPageSize`", joined)
        self.assertIn("路径 2：`PageCommand.PrintLeaf`", joined)
        self.assertNotIn("接 `PageCommand.PrintLeaf`", joined)


class MechanismRenderingRegressionTest(unittest.TestCase):
    """Source expressions, branch attribution and cleanup render from the record."""

    def test_or_expression_survives_markdown_table_and_defect_check(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        mdutil = importlib.import_module("lib._mdutil")
        defects = importlib.import_module("lib.chapter_defects")
        body = (
            "func (tx *Tx) write() error {\n"
            "  if !tx.db.NoSync || IgnoreNoSync {\n"
            "    if err := fdatasync(tx.db); err != nil { return err }\n"
            "  }\n"
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:10")
        evidence = {
            "mechanisms": [],
            "core_mechanisms": [
                {"symbol": "Tx.write", "anchor": "tx.go:10", "body_analysis": analysis}
            ],
        }
        section = "\n".join(fallbacks.core_mechanism_section(1, 5, evidence))
        row = next(
            line for line in section.splitlines() if line.startswith("|") and "条件 `" in line
        )
        rendered = " | ".join(mdutil.table_cells(row))
        self.assertIn("!tx.db.NoSync || IgnoreNoSync", rendered)
        self.assertNotIn("//", rendered)
        self.assertEqual(defects.mangled_condition_expressions(section), 0)

    def test_guard_condition_does_not_claim_closure_calls(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        body = (
            "func (tx *Tx) checkBucket(b *Bucket) {\n"
            "  if b.root == 0 {\n"
            "    return\n"
            "  }\n"
            "  b.tx.forEachPage(b.root, func(p *page) {\n"
            "    use(p.typ)\n"
            "  })\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:418")
        sites, nested = dossier.branch_sites(analysis)
        self.assertEqual(len(sites), 1)
        self.assertEqual(sites[0]["condition"], "b.root == 0")
        self.assertEqual(sites[0]["calls"], [])
        self.assertTrue(any(row["call"] == "use" for row in nested))
        lines = facts._branch_lines("Tx.checkBucket", analysis)
        guard = next(line for line in lines if "条件 `b.root == 0`" in line)
        self.assertNotIn("成立时调用", guard)
        self.assertTrue(any("嵌套块内调用" in line and "use" in line for line in lines))
        self.assertEqual(facts.branch_count(analysis), 1)

    def test_repeated_recovery_branches_are_kept_with_their_own_conditions(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        body = (
            "func (t *Tx) Commit() error {\n"
            "  if err := t.a(); err != nil {\n"
            "    t.rollback()\n"
            "    return err\n"
            "  }\n"
            "  if err := t.b(); err != nil {\n"
            "    t.rollback()\n"
            "    return err\n"
            "  }\n"
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:10")
        sites, _nested = dossier.branch_sites(analysis)
        self.assertEqual(facts.branch_count(analysis), 2)
        rollbacks = [
            call for site in sites for call in site["calls"] if call["call"] == "t.rollback"
        ]
        self.assertEqual([row["anchor"] for row in rollbacks], ["tx.go:12", "tx.go:16"])
        lines = facts._branch_lines("Commit", analysis)
        self.assertEqual(sum("t.rollback" in line for line in lines), 2)

    def test_defer_call_is_cleanup_and_not_a_main_step(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        body = (
            "func (f *F) Run() error {\n"
            "  f.prepare()\n"
            "  defer func() { _ = f.Close() }()\n"
            "  f.write()\n"
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "f.go:1")
        self.assertEqual([row["call"] for row in analysis["main"]], ["f.prepare", "f.write"])
        self.assertEqual([row["call"] for row in analysis["deferred"]], ["f.Close"])
        paragraph = fallbacks.body_step_paragraph(analysis, label="F.Run", anchor="f.go:1")
        self.assertIn("延迟清理 `f.Close`", paragraph)
        self.assertIn("主干 2 步", paragraph)

    def test_single_path_chain_names_entry_instead_of_path_starts_at_sink(self):
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        paragraphs = fallbacks.core_mechanism_paragraphs(
            {
                "core_mechanisms": [
                    {
                        "symbol": "Tx.write",
                        "anchor": "tx.go:474",
                        "paths": 1,
                        "sinks": ["fdatasync"],
                        "chain": [],
                        "chains": [[{"call": "fdatasync", "anchor": "tx.go:521"}]],
                        "body_analysis": {},
                    }
                ]
            }
        )
        text = "\n".join(paragraphs)
        self.assertIn("解析路径：`Tx.write` → `fdatasync`", text)
        self.assertNotIn("路径起于", text)

    def test_persistence_boundary_attributes_sync_to_the_matching_core_target(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        rationale = importlib.import_module("ingest.design_rationale")
        body = (
            "func (tx *Tx) write() error {\n"
            "  if !tx.db.NoSync || IgnoreNoSync {\n"
            "    if err := fdatasync(tx.db); err != nil { return err }\n"
            "  }\n"
            "  return nil\n"
            "}\n"
        )
        meta = (
            "func (tx *Tx) writeMeta() error {\n"
            "  if !tx.db.NoSync || IgnoreNoSync {\n"
            "    if err := fdatasync(tx.db); err != nil { return err }\n"
            "  }\n"
            "  return nil\n"
            "}\n"
        )
        commit = (
            "func (tx *Tx) Commit() error {\n"
            "  tx.db.freelist.write(nil)\n"
            "  tx.write()\n"
            "  tx.writeMeta()\n"
            "  return nil\n"
            "}\n"
        )
        evidence = {
            "mechanisms": [
                {
                    "entry": "Commit",
                    "entry_anchor": "tx.go:144",
                    "body_analysis": dossier.analyze_body(commit, "tx.go:144"),
                }
            ],
            "core_mechanisms": [
                {
                    "symbol": "Tx.write",
                    "method": "write",
                    "anchor": "tx.go:474",
                    "body_analysis": dossier.analyze_body(body, "tx.go:474"),
                },
                {
                    "symbol": "Tx.writeMeta",
                    "method": "writeMeta",
                    "anchor": "tx.go:547",
                    "body_analysis": dossier.analyze_body(meta, "tx.go:547"),
                },
            ],
        }
        notes = rationale.mechanism_design_notes(evidence)
        persistence = next(note for note in notes if note.startswith("持久化边界"))
        self.assertIn("tx.write", persistence)
        self.assertIn("tx.writeMeta", persistence)
        self.assertIn("fdatasync", persistence)
        self.assertIn("!tx.db.NoSync || IgnoreNoSync", persistence)
        self.assertNotIn("freelist.write", persistence)

    def test_close_lifecycle_and_stats_merge_are_grounded(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        rationale = importlib.import_module("ingest.design_rationale")
        body = (
            "func (tx *Tx) close() {\n"
            "  if tx.writable {\n"
            "    tx.db.rwlock.Unlock()\n"
            "    tx.db.statlock.Lock()\n"
            "    tx.db.stats.TxStats.add(&tx.stats)\n"
            "    tx.db.statlock.Unlock()\n"
            "  } else {\n"
            "    tx.db.removeTx(tx)\n"
            "  }\n"
            "  tx.db = nil\n"
            "}\n"
        )
        evidence = {
            "core_mechanisms": [
                {
                    "symbol": "Tx.close",
                    "anchor": "tx.go:260",
                    "body_analysis": dossier.analyze_body(body, "tx.go:260"),
                }
            ],
            "data_models": [
                {
                    "name": "Tx",
                    "fields": [{"name": "stats", "type": "TxStats", "anchor": "tx.go:31"}],
                }
            ],
        }
        notes = rationale.close_lifecycle_notes(evidence)
        joined = "\n".join(notes)
        for token in (
            "rwlock.Unlock",
            "statlock.Lock",
            "TxStats.add",
            "statlock.Unlock",
            "removeTx",
        ):
            self.assertIn(token, joined)
        self.assertIn("统计归并", joined)
        self.assertIn("清空 `tx.db`", joined)


class MechanismFactContractRegressionTest(unittest.TestCase):
    """RF-469/470: classification, omission, phase labeling and stale-comment checks."""

    def test_type_conversions_and_loop_headers_are_neither_calls_nor_conditions(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        defects = importlib.import_module("lib.chapter_defects")
        body = (
            "func (s *Store) flush() error {\n"
            "  for _, p := range s.pages {\n"
            "    n := int64(len(p.data))\n"
            "    if err := writeAt(unsafe.Pointer(&p), uint32(n)); err != nil { return err }\n"
            "  }\n"
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "store.go:10")
        plan = dossier.call_plan_steps(body, limit=8)
        calls = [
            row["call"] for row in (analysis["main"] + analysis["conditional"]) if row.get("call")
        ]
        for type_name in ("int64", "unsafe.Pointer", "uint32"):
            self.assertNotIn(type_name, calls)
        self.assertTrue(plan["loops"])
        self.assertFalse(
            [row for row in plan["conditions"] if str(row.get("condition", "")).startswith("for ")]
        )
        sites, _nested = dossier.branch_sites(analysis)
        self.assertFalse([site for site in sites if site["condition"].startswith("for ")])
        rows = facts.core_evidence_rows(
            {
                "core_mechanisms": [
                    {"symbol": "Store.flush", "anchor": "store.go:10", "body_analysis": analysis}
                ]
            }
        )
        section = "\n".join(f"{label} {kind} {detail}" for label, _anchor, kind, detail in rows)
        self.assertIn("循环", section)
        self.assertNotIn("条件 `for ", section)
        self.assertNotIn("`int64`", section)
        self.assertEqual(defects.fact_classification_errors(section), 0)
        bad = "| `M` | `a.go:1` | 条件分支：成立时调用 `int64`（a.go:2）；条件 `for _, p := range ps`（a.go:3） |"
        self.assertGreaterEqual(defects.fact_classification_errors(bad), 2)

    def test_truncated_fact_paragraph_marks_omitted_steps_and_writes(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        defects = importlib.import_module("lib.chapter_defects")
        body = (
            "func (s *Store) run() {\n"
            "  s.one()\n  s.two()\n  s.three()\n  s.four()\n  s.five()\n  s.six()\n"
            "  s.a = 1\n  s.b = 2\n  s.c = 3\n  s.d = 4\n  s.e = 5\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "store.go:10", limit=12, change_limit=12)
        paragraph = fallbacks.body_step_paragraph(analysis, label="Store.run", anchor="store.go:10")
        self.assertIn("节选 4/6 步", paragraph)
        self.assertIn("节选 3/5 项写入", paragraph)
        self.assertEqual(defects.truncated_facts_without_omission(paragraph), 0)
        stripped = paragraph.replace("节选 4/6 步", "").replace("节选 3/5 项写入", "")
        self.assertGreaterEqual(defects.truncated_facts_without_omission(stripped), 1)

    def test_truncated_fact_pointers_are_mechanism_specific_and_not_template_repeated(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        body = (
            "func (s *Store) run() {\n"
            "  if s.a { s.x() }\n  if s.b { s.y() }\n  if s.c { s.z() }\n"
            "  s.one()\n  s.two()\n  s.three()\n  s.four()\n  s.five()\n  s.six()\n"
            "  s.a1 = 1\n  s.a2 = 2\n  s.a3 = 3\n  s.a4 = 4\n  s.a5 = 5\n"
            "}\n"
        )
        analyses = [
            ("Store.run", "store.go:10"),
            ("Store.flush", "store.go:30"),
        ]
        paragraphs = [
            fallbacks.body_step_paragraph(
                dossier.analyze_body(body, anchor, limit=12, change_limit=12),
                label=label,
                anchor=anchor,
            )
            for label, anchor in analyses
        ]
        combined = "\n\n".join(paragraphs)
        self.assertNotIn("完整见下表", combined)
        for _label, anchor in analyses:
            self.assertIn(f"核心机制事实表 `{anchor}` 行", combined)
        for paragraph in paragraphs:
            self.assertEqual(paragraph.count("核心机制事实表"), 1)
            self.assertIn("节选 ", paragraph)

    def test_main_step_count_and_phase_count_share_one_source_with_conditional_label(self):
        rationale = importlib.import_module("ingest.design_rationale")
        defects = importlib.import_module("lib.chapter_defects")
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:10",
            "path_count": 1,
            "entry_body": (
                "func (tx *Tx) Commit() error {\n"
                "  tx.prepare()\n"
                "  tx.flush()\n"
                "  // Only when strict mode is enabled.\n"
                "  if tx.strict {\n"
                "    tx.check()\n"
                "  }\n"
                "  tx.close()\n"
                "  return nil\n"
                "}\n"
            ),
            "flow": [],
            "entries": [],
            "sinks": [],
            "invariants": [],
            "failures": [],
        }
        lifecycle = rationale.lifecycle_motivation(item)
        sequence = rationale.sequence_motivation(item)
        self.assertIn("可证主干共 3 步", lifecycle)
        self.assertIn("共 3 个阶段", sequence)
        self.assertIn("条件阶段", lifecycle)
        self.assertIn("tx.check", lifecycle)
        self.assertIn("条件调用", sequence)
        self.assertIn("tx.check", sequence)
        self.assertNotIn("4 个阶段", sequence)
        combined = lifecycle + "\n" + sequence
        self.assertEqual(defects.repeated_pointer_clauses(combined), 0)
        self.assertEqual(defects.phase_flow_conflicts(combined), 0)

    def test_required_facts_align_with_prompt_fact_payload(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        body = (
            "func (tx *Tx) Commit() error {\n"
            "  tx.meta = nil\n"
            "  if err != nil { tx.rollback(); return err }\n"
            "  tx.close()\n"
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:144")
        evidence = {
            "mechanisms": [
                {"entry": "Commit", "entry_anchor": "tx.go:144", "body_analysis": analysis}
            ],
            "symbols": ["Commit"],
            "anchors": ["tx.go:144"],
        }
        payload = facts.facts(evidence)
        required = [item for item in payload["required_facts"].split("、") if item]
        self.assertTrue(required)
        corpus = "\n".join(
            [value for key, value in payload.items() if key != "required_facts"]
            + ["、".join(evidence["symbols"]), "、".join(evidence["anchors"])]
        )
        for token in required:
            self.assertIn(token, corpus)

    def test_argument_calls_and_main_free_keep_separate_labels(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        body = (
            "func (tx *Tx) Commit() error {\n"
            "  tx.db.freelist.free(tx.meta.txid, tx.db.page(tx.meta.freelist))\n"
            "  p, err := tx.allocate((tx.db.freelist.size() / tx.db.pageSize) + 1)\n"
            "  return err\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:144")
        rows = facts.core_evidence_rows(
            {
                "mechanisms": [
                    {"entry": "Commit", "entry_anchor": "tx.go:144", "body_analysis": analysis}
                ]
            }
        )
        order = next(detail for _label, _anchor, _kind, detail in rows if "源码顺序：" in detail)
        self.assertIn("[实参求值] `tx.db.page`", order)
        self.assertIn("[主干] `tx.db.freelist.free`", order)
        self.assertIn("[实参求值] `tx.db.freelist.size`", order)
        self.assertNotIn("[清理] `tx.db.freelist.free`", order)

    def test_mechanism_fact_cells_break_lines_and_keep_one_table_header(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        facts = importlib.import_module("ingest.mechanism_facts")
        defects = importlib.import_module("lib.chapter_defects")
        mdutil = importlib.import_module("lib._mdutil")
        mechanisms = []
        for index in range(12):
            body = (
                f"func (m *M{index}) Run() error {{\n"
                "  if m.ready > 0 {\n"
                "    m.flush()\n"
                "  }\n"
                "  if err != nil {\n"
                "    m.rollback()\n"
                "    return err\n"
                "  }\n"
                "  m.write()\n"
                "  return nil\n"
                "}\n"
            )
            analysis = dossier.analyze_body(body, f"m{index}.go:10")
            mechanisms.append(
                {
                    "entry": f"M{index}.Run",
                    "entry_anchor": f"m{index}.go:10",
                    "body_analysis": analysis,
                }
            )
        evidence = {"mechanisms": mechanisms}
        rows = facts.core_evidence_rows(evidence)
        self.assertEqual(len(rows), len(mechanisms))
        self.assertEqual([row[0] for row in rows], [f"M{i}.Run" for i in range(12)])
        self.assertEqual(len(rows), len(set(rows)))
        first_detail = rows[0][3]
        self.assertIn("<br>", first_detail)
        self.assertGreaterEqual(first_detail.count("<br>"), 4)
        write_checks = fallbacks.write_checks
        with mock.patch.object(write_checks, "table_row_budget", return_value=20):
            section = "\n".join(fallbacks.core_mechanism_section(1, 5, evidence))
        self.assertEqual(section.count("| 机制 | 坐标 | 事实 |"), 1)
        fact_lines = [
            line for line in section.splitlines() if line.startswith("|") and "M0.Run" in line
        ]
        self.assertEqual(len(fact_lines), 1)
        self.assertEqual(len(mdutil.table_cells(fact_lines[0])), 3)
        self.assertEqual(
            defects.branch_count_mismatches(
                "`M0.Run` 代价与边界：主干 1 步、分支 2 个、0 写入、无循环。\n\n" + section
            ),
            0,
        )

    def test_comment_note_anchor_points_at_the_comment_line(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        body = (
            "func (tx *Tx) Commit() error {\n"
            "  // Rebalance nodes which have had deletions.\n"
            "  var start = time.Now()\n"
            "  tx.root.rebalance()\n"
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:150")
        row = next(row for row in analysis["main"] if row.get("call") == "tx.root.rebalance")
        self.assertEqual(row.get("note"), "Rebalance nodes which have had deletions.")
        self.assertEqual(row.get("note_anchor"), "tx.go:151")
        self.assertEqual(row.get("anchor"), "tx.go:153")

    def test_close_lifecycle_keeps_sampling_before_unlock_and_clear(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        rationale = importlib.import_module("ingest.design_rationale")
        body = (
            "func (tx *Tx) close() {\n"
            "  if tx.writable {\n"
            "    free := tx.db.freelist.free_count()\n"
            "    tx.db.rwtx = nil\n"
            "    tx.db.rwlock.Unlock()\n"
            "    tx.db.statlock.Lock()\n"
            "    tx.db.stats.TxStats.add(&tx.stats)\n"
            "    tx.db.statlock.Unlock()\n"
            "  } else {\n"
            "    tx.db.removeTx(tx)\n"
            "  }\n"
            "  tx.db = nil\n"
            "  tx.pages = nil\n"
            "}\n"
        )
        evidence = {
            "core_mechanisms": [
                {
                    "symbol": "Tx.close",
                    "anchor": "tx.go:260",
                    "body_analysis": dossier.analyze_body(body, "tx.go:260"),
                }
            ]
        }
        joined = "\n".join(rationale.close_lifecycle_notes(evidence))
        order = [
            joined.index("free_count"),
            joined.index("tx.db.rwtx = nil"),
            joined.index("rwlock.Unlock"),
            joined.index("statlock.Lock"),
            joined.index("TxStats.add"),
            joined.index("收尾清空 `tx.db`"),
        ]
        self.assertEqual(order, sorted(order))
        self.assertIn("清空", joined)

    def test_lifecycle_notes_explain_managed_cache_and_locks(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        rationale = importlib.import_module("ingest.design_rationale")
        commit = (
            "func (tx *Tx) Commit() error {\n"
            '  _assert(!tx.managed, "managed tx commit not allowed")\n'
            "  return nil\n"
            "}\n"
        )
        page = (
            "func (tx *Tx) page(id pgid) *page {\n"
            "  if tx.pages != nil { return tx.pages[id] }\n"
            "  return tx.db.page(id)\n"
            "}\n"
        )
        close = (
            "func (tx *Tx) close() {\n"
            "  if tx.writable { tx.db.rwlock.Unlock() } else { tx.db.removeTx(tx) }\n"
            "}\n"
        )
        remove = "func (db *DB) removeTx(tx *Tx) {\n  db.mmaplock.RUnlock()\n}\n"
        evidence = {
            "data_models": [
                {
                    "name": "Tx",
                    "fields": [
                        {"name": "managed", "anchor": "tx.go:26"},
                        {"name": "pages", "type": "map[pgid]*page", "anchor": "tx.go:30"},
                    ],
                }
            ],
            "core_mechanisms": [
                {
                    "symbol": "Tx.Commit",
                    "anchor": "tx.go:144",
                    "body_analysis": dossier.analyze_body(commit, "tx.go:144"),
                },
                {
                    "symbol": "Tx.page",
                    "anchor": "tx.go:571",
                    "body_analysis": dossier.analyze_body(page, "tx.go:571"),
                },
                {
                    "symbol": "Tx.close",
                    "anchor": "tx.go:260",
                    "body_analysis": dossier.analyze_body(close, "tx.go:260"),
                },
                {
                    "symbol": "DB.removeTx",
                    "anchor": "db.go:545",
                    "body_analysis": dossier.analyze_body(remove, "db.go:545"),
                },
            ],
        }
        notes = "\n".join(rationale.lifecycle_and_read_path_notes(evidence))
        self.assertIn("受管标记", notes)
        self.assertIn("`managed`", notes)
        self.assertIn("脏页缓存", notes)
        self.assertIn("条件 `tx.pages != nil`", notes)
        self.assertIn("tx.db.page", notes)
        self.assertIn("rwlock.Unlock", notes)
        self.assertIn("mmaplock.RUnlock", notes)

    def test_path_table_marks_intermediate_call_site_not_declaration(self):
        risks = importlib.import_module("ingest.risk_sections")
        rows = risks.path_rows(
            [
                (
                    "bolt",
                    {
                        "paths": [
                            {
                                "entry": "CopyFile",
                                "entry_rel": "tx.go",
                                "entry_line": 355,
                                "sink": "Tx.Size",
                                "sink_rel": "tx.go",
                                "sink_line": 75,
                                "hops": 3,
                                "steps": [
                                    {
                                        "call": "Tx.Copy",
                                        "rel": "tx.go",
                                        "line": 361,
                                        "decl_rel": "tx.go",
                                        "decl_line": 297,
                                    },
                                    {
                                        "call": "Tx.WriteTo",
                                        "rel": "tx.go",
                                        "line": 298,
                                        "decl_rel": "tx.go",
                                        "decl_line": 304,
                                    },
                                ],
                            }
                        ]
                    },
                )
            ]
        )
        self.assertEqual(len(rows), 1)
        self.assertIn("Tx.Copy", rows[0][5])
        self.assertIn("`tx.go:361`", rows[0][5])
        self.assertIn("`tx.go:298`", rows[0][5])
        self.assertNotIn("tx.go:297", rows[0][5])

    def test_stale_only_first_comment_is_reconciled_with_actual_collection(self):
        causal = importlib.import_module("ingest.design_causal")
        producer = (
            "func (tx *Tx) Check() <-chan error {\n"
            "  ch := make(chan error)\n"
            "  go tx.check(ch)\n"
            "  return ch\n"
            "}\n"
        )
        consumer = (
            "func (tx *Tx) Commit() error {\n"
            "  // If strict mode is enabled then perform a consistency check. Only the first consistency error is reported in the panic.\n"
            "  if tx.db.StrictMode {\n"
            "    ch := tx.Check()\n"
            "    var errs []string\n"
            "    for {\n"
            "      err, ok := <-ch\n"
            "      if !ok { break }\n"
            "      errs = append(errs, err.Error())\n"
            "    }\n"
            "    if len(errs) > 0 {\n"
            '      panic("check fail: " + strings.Join(errs, "\\n"))\n'
            "    }\n"
            "  }\n"
            "  return nil\n"
            "}\n"
        )
        evidence = {
            "core_mechanisms": [
                {"symbol": "Tx.Check", "anchor": "tx.go:377", "entry_body": producer}
            ],
            "mechanisms": [
                {"entry": "Commit", "entry_anchor": "tx.go:144", "entry_body": consumer}
            ],
        }
        note = causal.concurrency_contract_note(evidence)
        self.assertIn("注释称只报告首个错误", note)
        self.assertIn("实际实现", note)
        self.assertIn("收集全部错误", note)
        self.assertIn("不一致", note)
        self.assertNotIn("Only the first consistency error is reported", note)


class NestedLoopBranchTest(unittest.TestCase):
    def test_a_condition_inside_a_loop_is_a_branch_site(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        body = (
            "func (tx *Tx) check(ch chan error) {\n"
            "  for _, id := range all {\n"
            "    if freed[id] {\n"
            '      ch <- fmt.Errorf("page %d: already freed", id)\n'
            "    }\n"
            "    freed[id] = true\n"
            "  }\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:10")
        sites, _nested = dossier.branch_sites(analysis)
        self.assertTrue(any(site["condition"] == "freed[id]" for site in sites))
        self.assertEqual(facts.branch_count(analysis), 1)


if __name__ == "__main__":
    unittest.main()
