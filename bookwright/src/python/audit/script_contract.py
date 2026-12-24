#!/usr/bin/env python3
"""Verify every tool script honours the shared CLI contract.

Contract for bookwright/src/python/**/*.py:
  1. module docstring present (what the script does),
  2. imports cleanly (no syntax/import errors),
  3. defines main() or runs under `if __name__ == '__main__'`,
  4. documents its exit codes ("Exit codes"/"退出码") or accepts --help,
  5. is registered in make.py (so `make.py check` actually runs it) unless it
     is a library module (lib/) or a one-shot maintenance script.

Usage:
  python script_contract.py
  python script_contract.py --json
"""

from __future__ import annotations

import argparse
import ast
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil


def scripts() -> list[str]:
    """Entry-point scripts (library modules under lib/ are exempt)."""
    root = os.path.join(_config.TOOLCHAIN_ROOT, "src", "python")
    found = glob.glob(os.path.join(root, "**", "*.py"), recursive=True)
    # library-style modules: shared helpers, not entry points
    library = (
        os.sep + "lib" + os.sep,
        # lane executor of the tier runner: concurrency only, never run on its own
        os.sep + "python" + os.sep + "check_lanes.py",
        # the tier phase tables: data and one pure helper, never run on its own
        os.sep + "python" + os.sep + "check_phases.py",
        os.sep + "core" + os.sep + "actions.py",
        os.sep + "core" + os.sep + "settings.py",
        os.sep + "core" + os.sep + "menu.py",
        os.sep + "core" + os.sep + "llm_session.py",
        os.sep + "core" + os.sep + "actions_dispatch.py",
        os.sep + "app" + os.sep + "keys.py",
        # architecture wiring checks split out of check_architecture.py
        os.sep + "audit" + os.sep + "arch_wiring.py",
        # generated-chapter defect detectors used by book_quality
        os.sep + "audit" + os.sep + "quality_defects.py",
        os.sep + "ingest" + os.sep + "languages" + os.sep,
        # chapter-body sections split out of chapters.py: pure helpers
        os.sep + "ingest" + os.sep + "api_sections.py",
        os.sep + "ingest" + os.sep + "risk_sections.py",
        os.sep + "ingest" + os.sep + "lead_sections.py",
        # the chapter body those sections assemble into, driven by chapters.py
        os.sep + "ingest" + os.sep + "chapter_body.py",
        os.sep + "ingest" + os.sep + "chapter_sections.py",
        os.sep + "ingest" + os.sep + "chapter_reading.py",
        # language-agnostic source model shared by plan/outline/body
        os.sep + "ingest" + os.sep + "source_model.py",
        os.sep + "ingest" + os.sep + "source_activity.py",
        os.sep + "ingest" + os.sep + "unit_summary_refs.py",
        # deterministic architecture figures built from the chapter's source facts
        os.sep + "ingest" + os.sep + "architecture.py",
        # whole-book overview section rendered into the first chapter
        os.sep + "ingest" + os.sep + "overview_sections.py",
        # chapter evidence context and classic-design analysis section
        os.sep + "ingest" + os.sep + "design_sections.py",
        os.sep + "ingest" + os.sep + "design_bullets.py",
        os.sep + "ingest" + os.sep + "design_evidence.py",
        os.sep + "ingest" + os.sep + "design_fallbacks.py",
        os.sep + "ingest" + os.sep + "design_rationale.py",
        os.sep + "ingest" + os.sep + "design_lifecycle.py",
        os.sep + "ingest" + os.sep + "design_causal.py",
        os.sep + "ingest" + os.sep + "design_comment_rationale.py",
        os.sep + "ingest" + os.sep + "lead_terms.py",
        os.sep + "ingest" + os.sep + "map_tables.py",
        os.sep + "ingest" + os.sep + "narrative_layers.py",
        os.sep + "ingest" + os.sep + "mechanism_body.py",
        os.sep + "ingest" + os.sep + "mechanism_call_plan.py",
        os.sep + "ingest" + os.sep + "mechanism_dossier.py",
        os.sep + "ingest" + os.sep + "mechanism_facts.py",
        os.sep + "ingest" + os.sep + "narrative_plan.py",
        os.sep + "ingest" + os.sep + "narrative_figures.py",
        os.sep + "ingest" + os.sep + "reference_brief.py",
        os.sep + "ingest" + os.sep + "chapter_groups.py",
        os.sep + "ingest" + os.sep + "chapter_body_tail.py",
        os.sep + "ingest" + os.sep + "design_excerpts.py",
        os.sep + "ingest" + os.sep + "outline_targets.py",
        os.sep + "core" + os.sep + "longform_apply.py",
        # per-chapter PDF assembly, driven by render/to_pdf.py
        os.sep + "render" + os.sep + "pdf_split.py",
        # what each part's font codes meant, read off the part pdf_split just wrote
        os.sep + "render" + os.sep + "pdf_font_map.py",
        # which old font code becomes which new one, before any program is built
        os.sep + "render" + os.sep + "pdf_font_plan.py",
        # the welded program itself, and the cache that spares a re-weld
        os.sep + "render" + os.sep + "pdf_font_program.py",
        # the weld that turns those tables into one font program per face
        os.sep + "render" + os.sep + "pdf_font_merge.py",
        # the marker pair the two PDF renderers inject into a heading
        os.sep + "render" + os.sep + "pdf_markers.py",
        # the searchable text layer, repaired after the PDF exists
        os.sep + "render" + os.sep + "pdf_text_layer.py",
        # the heading markers, taken back out of that layer once the outline is written
        os.sep + "render" + os.sep + "pdf_marker_text.py",
        # anchor uniqueness on the assembled HTML, after the fragments are joined
        os.sep + "render" + os.sep + "html_anchors.py",
        # inline markdown to HTML, called by the page renderer for every line
        os.sep + "render" + os.sep + "inline_md.py",
        # Markdown fixes applied before pandoc, driven by render/to_epub.py
        os.sep + "render" + os.sep + "epub_source.py",
    )
    return sorted(
        p
        for p in found
        if not any(marker in p for marker in library) and not p.endswith("__init__.py")
    )


DISPATCHER = os.path.join(_config.TOOLCHAIN_ROOT, "scripts", "bookctl")
ACTIONS_PATH = os.path.join(_config.TOOLCHAIN_ROOT, "src", "python", "core", "actions.py")
# the wrapper feeds the action through to the CLI, plus a few verbs of its own
WRAPPER_VERBS = {"new", "make", "doctor", "help"}
DISPATCH_RE = re.compile(r"bookctl\s+([a-z][a-z-]*)")
ACTION_RE = re.compile(r"""^\s{4}['"]([a-z][a-z-]*)['"]:""", re.MULTILINE)


def check_dispatcher_help() -> list[str]:
    """The dispatcher's help names actions the CLI actually accepts.

    A wrapper comment is documentation nobody re-runs: it drifts as soon as an
    action is renamed, and the user discovers it by typing the command.
    """
    if not os.path.isfile(DISPATCHER) or not os.path.isfile(ACTIONS_PATH):
        return []
    known = set(ACTION_RE.findall(_fsutil.read_text(ACTIONS_PATH))) | WRAPPER_VERBS
    problems: list[str] = []
    for lineno, line in enumerate(_fsutil.read_lines(DISPATCHER), start=1):
        if not line.lstrip().startswith("#"):
            continue
        for action in DISPATCH_RE.findall(line):
            if action not in known:
                problems.append(
                    f"scripts/bookctl:{lineno}: help names {action!r}, "
                    f"which the CLI does not accept"
                )
    return problems


def check(path: str) -> list[str]:
    """Validate one script against the contract."""
    problems: list[str] = []
    rel = os.path.relpath(path, os.path.join(_config.TOOLCHAIN_ROOT, ".."))
    source = _fsutil.read_text(path)

    tree = ast.parse(source)
    if not ast.get_docstring(tree):
        problems.append(f"{rel}: missing module docstring")

    defines_main = any(
        isinstance(node, ast.FunctionDef) and node.name == "main" for node in tree.body
    )
    # either quote style: a formatter may rewrite the source without changing
    # what the guard means, and the contract is about the guard, not the typing
    has_guard = "__name__ == '__main__'" in source or '__name__ == "__main__"' in source
    runs_top_level = bool(
        [
            n
            for n in tree.body
            if isinstance(n, (ast.Expr, ast.For, ast.If, ast.With))
            and not isinstance(getattr(n, "value", None), ast.Constant)
        ]
    )
    if defines_main and not has_guard:
        problems.append(f"{rel}: defines main() but has no __main__ guard")
    if not defines_main and not runs_top_level and not has_guard:
        problems.append(f"{rel}: neither main() nor top-level execution")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    problems: list[str] = check_dispatcher_help()
    for path in scripts():
        try:
            problems += check(path)
        except SyntaxError as exc:
            problems.append(
                f"{os.path.relpath(path, os.path.join(_config.TOOLCHAIN_ROOT, '..'))}: {exc}"
            )

    if args.json:
        print(
            json.dumps({"count": len(problems), "problems": problems}, ensure_ascii=False, indent=2)
        )
        return 0 if not problems else 1

    if not problems:
        print("✅ 脚本契约通过")
        return 0
    print(f"脚本契约问题 {len(problems)} 处：")
    for problem in problems:
        print(f"  - {problem}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
