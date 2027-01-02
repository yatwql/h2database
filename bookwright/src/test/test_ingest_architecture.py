#!/usr/bin/env python3
"""Generated architecture views: layers, call paths, core-type collaboration, width."""

from __future__ import annotations

import inspect
import re
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

from ingest import architecture, narrative_figures, narrative_plan  # noqa: E402
from lib import _asciilayout, _mdfigures, _mdutil  # noqa: E402


def unit(name: str, lines: int, methods: int = 1, rel: str = "", kind: str = "type") -> dict:
    return {
        "name": name,
        "kind": kind,
        "lines": lines,
        "public_methods": methods,
        "rel": rel or f"src/{name.lower()}.py",
        "api": ["run"],
        "api_lines": {"run": 1},
    }


def multi_packages() -> dict:
    return {
        "pkg.api": {
            "lines": 120,
            "files": 2,
            "summary": "api",
            "depends_on": {"pkg.core": 3, "os": 2},
            "key_classes": [unit("Command", 30, 2, "api/command.py")],
            "paths": [
                {
                    "entry": "Command.run",
                    "entry_rel": "api/command.py",
                    "entry_line": 3,
                    "sink": "Engine.start",
                    "sink_rel": "core/engine.py",
                    "sink_line": 8,
                    "hops": 2,
                },
                {
                    "entry": "TestCommand.test",
                    "entry_rel": "api/command_test.py",
                    "entry_line": 4,
                    "sink": "Engine.start",
                    "sink_rel": "core/engine.py",
                    "sink_line": 8,
                    "hops": 1,
                },
                {
                    "entry": "Command.broken",
                    "entry_rel": "api/command.py",
                    "entry_line": 9,
                    "sink": "Engine.start",
                    "sink_rel": "core/engine.py",
                    "sink_line": 8,
                    "hops": 1,
                    "broken_at": "Engine.missing",
                },
            ],
        },
        "pkg.core": {
            "lines": 400,
            "files": 4,
            "summary": "core",
            "depends_on": {"pkg.util": 5, "json": 1},
            "key_classes": [
                unit("Engine", 180, 4, "core/engine.py"),
                unit("Job", 60, 1, "core/job.py"),
            ],
            "paths": [
                {
                    "entry": "Engine.start",
                    "entry_rel": "core/engine.py",
                    "entry_line": 8,
                    "sink": "Job.run",
                    "sink_rel": "core/job.py",
                    "sink_line": 4,
                    "hops": 1,
                }
            ],
        },
        "pkg.util": {
            "lines": 80,
            "files": 1,
            "summary": "util",
            "depends_on": {},
            "key_classes": [unit("Helper", 80, 1, "util/helper.py")],
            "paths": [],
        },
    }


class ArchitectureFigureTest(unittest.TestCase):
    def test_multi_package_gets_layered_boxes_and_dependency_arrows(self):
        fig = architecture.architecture_figure(multi_packages(), width=100)
        text = "\n".join(fig.ascii)
        self.assertTrue(fig.has_data)
        self.assertEqual(fig.kind, "architecture")
        for marker in ("pkg.api", "pkg.core", "pkg.util", "入口层", "核心层", "基础层"):
            self.assertIn(marker, text)
        self.assertIn("──5──▶", text)
        self.assertIn("pkg.api ──3──▶ pkg.core", text)
        self.assertIn("┌", text)
        self.assertIn("└", text)
        self.assertIn("读图", text)
        self.assertTrue(fig.source_note.startswith("<!-- 示意："))
        self.assertIn("源码清单", fig.source_note)
        self.assertTrue(fig.caption.startswith("展示"))

    def test_single_package_gets_unit_groups_and_external_dependency_boxes(self):
        packages = {
            "pkg.only": {
                "lines": 837,
                "files": 26,
                "depends_on": {"os": 6, "fmt": 10},
                "key_classes": [
                    unit("DB", 570, 25, "db.go"),
                    unit("meta", 45, 4, "db.go"),
                    unit("Batch", 50, 2, "batch.go"),
                ],
            }
        }
        fig = architecture.architecture_figure(packages, width=100)
        text = "\n".join(fig.ascii)
        self.assertTrue(fig.has_data)
        self.assertIn("内部单元分组", text)
        self.assertIn("db.go", text)
        self.assertIn("DB、meta", text)
        self.assertIn("外部依赖", text)
        self.assertIn("fmt", text)
        self.assertIn("引用 10 次", text)
        self.assertIn("pkg.only ──10──▶ fmt", text)
        self.assertIn("展示内部单元分组与外部依赖", fig.caption)

    def test_single_package_figure_draws_inbound_dependency_arrow(self):
        packages = {
            "pkg.only": {
                "lines": 80,
                "files": 1,
                "reverse_dependencies": ["cmd/tool"],
                "key_classes": [unit("Thing", 20, 1, "thing.py")],
            }
        }
        fig = architecture.architecture_figure(packages, width=100)
        text = "\n".join(fig.ascii)
        self.assertIn("cmd/tool ──入向──▶ pkg.only", text)
        self.assertIn("项目内入向依赖", text)
        self.assertGreaterEqual(fig.stats["edges"], 1)

    def test_call_flow_keeps_production_representative_paths_with_coordinates(self):
        fig = architecture.call_flow_figure(multi_packages(), width=100)
        text = "\n".join(fig.ascii)
        self.assertTrue(fig.has_data)
        self.assertIn("Command.run", text)
        self.assertIn("Engine.start", text)
        self.assertIn("api/command.py:3", text)
        self.assertIn("2跳", text)
        self.assertIn("Engine.start", text)
        self.assertNotIn("TestCommand", text)
        self.assertNotIn("Command.broken", text)
        self.assertIn("读图", text)

    def test_data_model_ranks_substantive_types_and_shows_call_edges(self):
        packages = multi_packages()
        packages["pkg.api"]["key_classes"].append(
            {"name": "Const", "kind": "const", "lines": 999, "rel": "api/consts.py"}
        )
        fig = architecture.data_model_figure(packages, width=100)
        text = "\n".join(fig.ascii)
        self.assertTrue(fig.has_data)
        self.assertIn("Engine", text)
        self.assertIn("Job", text)
        self.assertIn("Command", text)
        self.assertIn("Engine ──1──▶ Job", text)
        self.assertNotIn("Const", text)
        self.assertIn("核心类型", text)
        self.assertIn("调用协作", text)


class DependencyResolutionTest(unittest.TestCase):
    def test_full_module_import_resolves_to_package_key_and_test_packages_stay_out(self):
        packages = {
            "bolt": {
                "path": ".",
                "lines": 120,
                "depends_on": {"github.com/acme/bolt/cmd/tool": 2, "fmt": 1},
                "key_classes": [unit("DB", 80, 2, "db.go")],
            },
            "cmd/tool": {
                "path": "cmd/tool",
                "lines": 30,
                "depends_on": {"github.com/acme/bolt": 3},
                "key_classes": [unit("Main", 20, 1, "main.go")],
            },
            "bolt_test": {
                "path": ".",
                "lines": 10,
                "depends_on": {"github.com/acme/bolt": 1, "testing": 1},
                "key_classes": [],
            },
        }
        fig = architecture.architecture_figure(packages, width=100)
        text = "\n".join(fig.ascii)
        self.assertIn("bolt ──2──▶ cmd/tool", text)
        self.assertIn("cmd/tool ──3──▶ bolt", text)
        self.assertNotIn("bolt_test", text)


class EmptyAndTinyTest(unittest.TestCase):
    def test_empty_packages_return_safe_figures(self):
        for fn, expected in (
            (architecture.architecture_figure, "没有可分析的源码包"),
            (architecture.call_flow_figure, "未记录到可解析的生产调用路径"),
            (architecture.data_model_figure, "未记录到类型单元"),
        ):
            fig = fn({}, width=80)
            self.assertFalse(fig.has_data)
            self.assertIn(expected, "\n".join(fig.ascii))
            self.assertTrue(fig.caption.startswith("展示"))
            self.assertTrue(fig.source_note.startswith("<!-- 示意："))

    def test_a_tiny_package_still_renders_a_diagram(self):
        tiny = {"pkg.tiny": {"lines": 1, "files": 1}}
        arch = architecture.architecture_figure(tiny, width=80)
        self.assertTrue(arch.has_data)
        self.assertIn("pkg.tiny", "\n".join(arch.ascii))
        self.assertIn("未记录到可列出的类型单元", "\n".join(arch.ascii))
        self.assertIn("未记录到外部依赖", "\n".join(arch.ascii))
        self.assertFalse(architecture.call_flow_figure(tiny).has_data)
        self.assertFalse(architecture.data_model_figure(tiny).has_data)

    def test_unreadable_package_values_do_not_crash(self):
        fig = architecture.architecture_figure({"pkg": None, "other": 7}, width=60)
        self.assertTrue(fig.has_data)
        self.assertIn("pkg", "\n".join(fig.ascii))


class DeterminismAndWidthTest(unittest.TestCase):
    def test_repeated_and_reordered_inputs_render_identically(self):
        packages = multi_packages()
        reversed_packages = dict(reversed(list(packages.items())))
        for name in ("architecture", "data-model", "call-flow"):
            first = architecture.figures(packages, width=100)[name]
            second = architecture.figures(reversed_packages, width=100)[name]
            self.assertEqual(first.ascii, second.ascii, name)
            self.assertEqual(first.source_note, second.source_note, name)
        shuffled = multi_packages()
        shuffled["pkg.api"]["paths"] = list(reversed(shuffled["pkg.api"]["paths"]))
        self.assertEqual(
            architecture.call_flow_figure(packages, width=100).ascii,
            architecture.call_flow_figure(shuffled, width=100).ascii,
        )

    def test_a_long_row_never_splits_a_coordinate_or_inline_code_token(self):
        text = (
            "  ├─ [仅条件或失败路径进入：row in reversed(rows)] _mdfigures.omission_rows"
            "（manuscript/figure_provenance.py:463）"
        )
        inline = "- **调用主线**：`apply`（第2章）→ `SourceDeclarations.of_book`（第2章）"
        for width in (60, 80, 100):
            lines = _asciilayout._wrap(text, width)
            self.assertTrue(
                any("manuscript/figure_provenance.py:463" in line for line in lines), lines
            )
            self.assertTrue(all(_mdutil.display_width(line) <= width for line in lines), lines)
            inline_lines = _asciilayout._wrap(inline, width)
            self.assertTrue(any("`SourceDeclarations.of_book`" in line for line in inline_lines))

    def test_adjacent_protected_tokens_wider_than_the_row_still_wrap(self):
        # Their union is wider than the row: merging them into one span used to make
        # `_wrap` break before `start` without moving it, looping forever.
        self.assertEqual(_asciilayout._wrap("`foo`Bar", 6), ["`foo`", "Bar"])
        self.assertEqual(_asciilayout._wrap("foo()bar()", 6), ["foo()", "bar()"])
        for text in ("`foo`Bar", "foo()bar()"):
            lines = _asciilayout._wrap(text, 6)
            self.assertEqual("".join(lines), text)
            self.assertTrue(all(_mdutil.display_width(line) <= 6 for line in lines), lines)

    def test_every_line_stays_inside_the_display_column_budget(self):
        long_name = "pkg." + "很长的模块名称" * 6
        packages = {
            long_name: {
                "lines": 12345,
                "files": 7,
                "depends_on": {"pkg." + "依赖目标" * 8: 12},
                "key_classes": [unit("很长的类型名称" * 6, 900, 9, "长目录/" + "文件" * 8 + ".py")],
                "paths": [
                    {
                        "entry": "很长的入口" * 8,
                        "entry_rel": "长目录/" + "文件" * 8 + ".py",
                        "entry_line": 12,
                        "sink": "很长的落点" * 8,
                        "sink_rel": "长目录/" + "文件" * 8 + ".py",
                        "sink_line": 34,
                        "hops": 3,
                    }
                ],
            },
            "pkg.second": {
                "lines": 40,
                "files": 1,
                "depends_on": {"pkg.first": 2},
                "key_classes": [unit("Second", 20)],
            },
        }
        for width in (40, 60, 100):
            for fig in architecture.figures(packages, width=width).values():
                for line in (*fig.ascii, fig.source_note):
                    self.assertLessEqual(_mdutil.display_width(line), width, (width, repr(line)))

    def test_block_lines_are_figure_and_fact_gate_shaped(self):
        fig = architecture.architecture_figure(multi_packages(), width=100)
        lines = architecture.block_lines(fig, chapter=2, number=3, lead="如图 2-3 所示，看图。")
        joined = "\n".join(lines)
        self.assertTrue(lines[0].startswith("如图 2-3 所示"))
        self.assertIn("**图 2-3: 展示模块分层与包依赖关系**", joined)
        self.assertIn("```text", joined)
        self.assertIn("<!-- 围栏 ch2:2-3 -->", joined)
        caption = re.compile(r"^\*\*图 (?P<id>[0-9A-Z]+-\d+):\s*(?P<title>.+?)\*\*$")
        match = caption.match(lines[2])
        self.assertIsNotNone(match)
        if match is None:
            self.fail("caption does not match the figure shape")
        self.assertEqual(match.group("id"), "2-3")
        body = lines[lines.index("```text") + 1 : -1]
        self.assertIsNotNone(_mdfigures.conceptual_row(body))

    def test_default_lead_carries_the_figure_citation(self):
        fig = architecture.data_model_figure(multi_packages(), width=100)
        lines = architecture.block_lines(fig, chapter=1, number=2)
        self.assertTrue(lines[0].startswith("如图 1-2 所示"))

    def test_function_names_say_what_each_view_is(self):
        self.assertTrue(callable(architecture.architecture_figure))
        self.assertTrue(callable(architecture.call_flow_figure))
        self.assertTrue(callable(architecture.data_model_figure))
        self.assertEqual(
            list(architecture.figures(multi_packages())),
            ["architecture", "data-model", "call-flow"],
        )


class GenericSourceTest(unittest.TestCase):
    def test_the_module_names_no_book_or_repository(self):
        source = inspect.getsource(architecture)
        banned = re.compile(r"\b(?:boltdb|bolt|h2|bookwright|org\.example)\b", re.IGNORECASE)
        self.assertIsNone(banned.search(source))

    def test_diagram_text_uses_only_input_identifiers(self):
        fig = architecture.architecture_figure(multi_packages(), width=100)
        text = "\n".join(fig.ascii)
        for name in ("pkg.api", "pkg.core", "pkg.util"):
            self.assertIn(name, text)
        self.assertNotIn("org.example", text)
        self.assertNotIn("ComExample", text)


def overview() -> dict:
    packages = multi_packages()
    packages["pkg.api"].update({"role": "entry", "importance": 5.0, "fan_in": 0})
    packages["pkg.core"].update({"role": "core", "importance": 9.0, "fan_in": 1})
    packages["pkg.util"].update({"role": "foundation", "importance": 7.0, "fan_in": 1})
    return {
        "packages": packages,
        "package_count": 3,
        "total_lines": 600,
        "total_files": 7,
        "units": [
            {
                "package": "pkg.core",
                "name": "Engine",
                "kind": "type",
                "lines": 180,
                "public_methods": 4,
                "summary": "core engine",
                "rel": "core/engine.py",
                "api": ["start"],
                "api_lines": {"start": 8},
                "importance": 12.0,
            },
            {
                "package": "pkg.api",
                "name": "Command",
                "kind": "type",
                "lines": 30,
                "public_methods": 2,
                "summary": "command",
                "rel": "api/command.py",
                "api": ["run"],
                "api_lines": {"run": 3},
                "importance": 8.0,
            },
        ],
        "paths": [
            {
                "package": "pkg.api",
                "entry": "Command.run",
                "entry_rel": "api/command.py",
                "entry_line": 3,
                "sink": "Engine.start",
                "sink_rel": "core/engine.py",
                "sink_line": 8,
                "hops": 2,
            }
        ],
        "failure_count": 3,
        "invariant_count": 2,
        "failure_modes": {"panic": 2, "throw": 1},
        "invariant_kinds": {"assert": 1, "comment": 1},
        "failure_examples": [{"rel": "core/engine.py", "line": 20}],
        "invariant_examples": [{"rel": "core/engine.py", "line": 22}],
    }


class OverviewFigureTest(unittest.TestCase):
    def test_overview_figures_draw_the_whole_book(self):
        views = architecture.overview_figures(overview(), width=100)
        self.assertEqual(list(views), ["architecture", "data-model", "call-flow"])
        for fig in views.values():
            self.assertTrue(fig.has_data)
            self.assertIn("源码清单", "\n".join(fig.ascii))
        arch = "\n".join(views["architecture"].ascii)
        self.assertIn("pkg.api", arch)
        self.assertIn("pkg.api ──3──▶ pkg.core", arch)
        flow = "\n".join(views["call-flow"].ascii)
        self.assertIn("Command.run", flow)
        self.assertIn("core/engine.py:8", flow)

    def test_single_package_overview_shows_unit_groups_and_external_dependencies(self):
        single = {
            "packages": {
                "pkg.only": {
                    "lines": 300,
                    "files": 4,
                    "summary": "only",
                    "depends_on": {"os": 4, "fmt": 2},
                    "key_classes": [
                        unit("DB", 200, 4, "db.py"),
                        unit("Batch", 50, 1, "db.py"),
                    ],
                }
            },
            "package_count": 1,
            "total_lines": 300,
            "total_files": 4,
        }
        fig = architecture.overview_figures(single, width=100)["architecture"]
        text = "\n".join(fig.ascii)
        self.assertTrue(fig.has_data)
        self.assertIn("内部单元分组", text)
        self.assertIn("db.py", text)
        self.assertIn("外部依赖", text)
        self.assertIn("pkg.only ──4──▶ os", text)

    def test_empty_overview_figures_and_highlights_are_safe(self):
        views = architecture.overview_figures({}, width=80)
        for fig in views.values():
            self.assertFalse(fig.has_data)
        highlights = architecture.highlights_lines({}, width=80)
        self.assertEqual(len(highlights), 1)
        self.assertIn("暂无可汇总", highlights[0])

    def test_highlights_name_central_packages_types_and_risk_themes(self):
        lines = architecture.highlights_lines(overview(), width=140)
        text = "\n".join(lines)
        self.assertIn("核心包", text)
        self.assertIn("pkg.core", text)
        self.assertIn("核心类型", text)
        self.assertIn("Engine", text)
        self.assertIn("core/engine.py:8", text)
        self.assertIn("调用主线", text)
        self.assertIn("Command.run", text)
        self.assertIn("不变量主题", text)
        self.assertIn("assert 1 条", text)
        self.assertIn("core/engine.py:22", text)
        self.assertIn("失败入口主题", text)
        self.assertIn("panic 2 条", text)
        self.assertIn("core/engine.py:20", text)

    def test_highlights_prefer_the_unit_declaration_line_anchor(self):
        data = overview()
        data["units"][0]["line"] = 5
        lines = architecture.highlights_lines(data, width=140)
        type_line = next(line for line in lines if "**核心类型**" in line and "Engine" in line)
        self.assertIn("core/engine.py:5", type_line)
        self.assertNotIn("core/engine.py:8", type_line)

    def test_highlights_stay_inside_the_display_width_budget(self):
        long = overview()
        long["packages"] = {
            "pkg." + "超长名字" * 8: {
                "lines": 123456,
                "files": 12,
                "summary": "很长摘要" * 8,
                "depends_on": {},
                "role": "core",
                "importance": 99.0,
            }
        }
        long["units"] = [
            {
                "package": "pkg." + "超长名字" * 8,
                "name": "超长类型名称" * 6,
                "kind": "type",
                "lines": 9000,
                "public_methods": 9,
                "rel": "长目录/" + "文件" * 8 + ".py",
                "api": ["run"],
                "api_lines": {"run": 12},
            }
        ]
        long["paths"] = [
            {
                "entry": "超长入口" * 8,
                "entry_rel": "长目录/" + "文件" * 8 + ".py",
                "entry_line": 3,
                "sink": "超长落点" * 8,
                "sink_rel": "长目录/" + "文件" * 8 + ".py",
                "sink_line": 9,
                "hops": 2,
            }
        ]
        for width in (40, 60, 100):
            for line in architecture.highlights_lines(long, width=width):
                self.assertLessEqual(_mdutil.display_width(line), width, repr(line))

    def test_highlights_are_deterministic_under_reordering(self):
        data = overview()
        reversed_units = list(reversed(data["units"]))
        swapped = {**data, "units": reversed_units}
        self.assertEqual(
            architecture.highlights_lines(data, width=100),
            architecture.highlights_lines(swapped, width=100),
        )

    def test_overview_blocks_are_caption_and_provenance_shaped(self):
        fig = architecture.overview_figures(overview(), width=100)["architecture"]
        lines = architecture.block_lines(fig, chapter=1, number=4, namespace="ch1")
        self.assertIn("**图 1-4: 展示模块分层与包依赖关系**", "\n".join(lines))
        self.assertIn("<!-- 围栏 ch1:1-4 -->", "\n".join(lines))
        self.assertIn("<!-- 示意：", "\n".join(lines))

    def test_flow_separates_entry_guard_from_main_branch(self):
        item = {
            "entry": "Tx.Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [],
            "entry_body": (
                "func (tx *Tx) Commit() {\n"
                '  _assert(!tx.managed, "managed tx commit not allowed")\n'
                "  if tx.db == nil {\n    return\n  }\n"
                "  tx.write()\n"
                "  if tx.failed { tx.rollback() }\n"
                "}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        guards = [n for n in diagram["nodes"] if n.get("category") == "entry-guard"]
        branches = [n for n in diagram["nodes"] if n.get("category") == "condition-branch"]
        self.assertTrue(guards, diagram["nodes"])
        self.assertTrue(any(n.get("anchor") == "tx.go:145" for n in guards), guards)
        self.assertTrue(branches, diagram["nodes"])
        fig = narrative_figures._render_flow(diagram, 90)
        text = "\n".join(fig.ascii)
        self.assertIn("入口拦截（主干之前）", text)
        self.assertIn("入口拦截断言：!tx.managed", text)
        self.assertIn("主干条件步骤（位于主干，条件执行）", text)
        self.assertNotIn("主干失败分支（离开主干）", text)


if __name__ == "__main__":
    unittest.main()
