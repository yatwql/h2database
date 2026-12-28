#!/usr/bin/env python3
"""Build the bounded evidence context for longform drafting and review.

The longform orchestration in `core/longform_rounds.py` is a core-layer script and may
not import ingest modules directly; this helper is the seam (same pattern as
`core/review_merge.py` calling audit gates): it reads the current outline (or builds it
read-only from the inventory), narrows the chapter to its evidence context through
`ingest/design_sections.py`, and emits the prompts' facts, deterministic fallbacks and
allowed symbols/anchors as one JSON payload.

Usage:
  python ingest/longform_evidence.py --chapter ch1-topic.md [--json]

Exit codes: 0 context emitted, 2 usage error (missing chapter, no outline/inventory,
invalid outline).
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import design_sections, outline, source_model
from lib import _config, _errors, _fsutil, _mdutil

SECTION_TITLES = {
    "architecture": "经典设计与风险要点",
    "flows": "关键流程与协作机制",
    "tradeoffs": "经典设计与权衡",
}
SECTION_TASK_LIMIT = 2
FALLBACKS = {
    "architecture": design_sections.synthesis_fallback,
    "flows": design_sections.flows_fallback,
    "tradeoffs": design_sections.tradeoffs_fallback,
}
ANCHOR_SENTINEL = "无源码坐标"
MECHANISM_ROW_KEYS = ("entries", "sinks", "excerpts")
MECHANISM_CONSTRAINT_KEYS = ("invariants", "failures")


def _clip(value: object, limit: int = 80) -> str:
    return _mdutil.clip_complete(value, limit)


def _add_unique(items: list[str], value: object) -> None:
    text = str(value or "").strip()
    if text and text != ANCHOR_SENTINEL and text not in items:
        items.append(text)


def _dict_rows(rows: object) -> list[dict]:
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _mechanism_steps(mechanism: dict) -> list[dict]:
    """Every step row in a dossier's flow and chains, in document order."""
    steps = [row for key in ("flow", "steps") for row in _dict_rows(mechanism.get(key))]
    for chain in mechanism.get("chains") or []:
        steps.extend(_dict_rows(chain))
    return steps


def _mechanism_terms(mechanisms: list[object]) -> tuple[list[str], list[str]]:
    """Anchors and symbols every mechanism dossier names, in first-seen order."""
    anchors: list[str] = []
    symbols: list[str] = []
    for mechanism in _dict_rows(list(mechanisms)):
        _add_unique(symbols, mechanism.get("entry"))
        _add_unique(anchors, mechanism.get("entry_anchor"))
        for name in mechanism.get("entry_names") or []:
            _add_unique(symbols, name)
        for step in _mechanism_steps(mechanism):
            _add_unique(symbols, step.get("call"))
            _add_unique(anchors, step.get("anchor"))
            _add_unique(anchors, step.get("call_anchor"))
        for key in MECHANISM_ROW_KEYS:
            for row in _dict_rows(mechanism.get(key)):
                _add_unique(symbols, row.get("name") or row.get("call"))
                _add_unique(anchors, row.get("anchor"))
        for key in MECHANISM_CONSTRAINT_KEYS:
            for row in _dict_rows(mechanism.get(key)):
                _add_unique(anchors, row.get("anchor"))
    return anchors, symbols


def _ranked_packages(packages: dict) -> list[tuple[str, dict]]:
    order = {
        node["name"]: float(node["importance"])
        for node in source_model.chapter_candidates(packages)
    }
    return sorted(
        packages.items(),
        key=lambda kv: (-order.get(kv[0], 0.0), -int(kv[1].get("lines") or 0), kv[0]),
    )


def _load_outline() -> dict:
    path = outline.outline_path()
    if os.path.isfile(path):
        try:
            data = json.loads(_fsutil.read_text(path))
        except json.JSONDecodeError as exc:
            raise _errors.ToolError(f"error: invalid outline {path}: {exc}", 2) from exc
        if isinstance(data, dict) and isinstance(data.get("chapters"), list):
            return data
        raise _errors.ToolError(f"error: invalid outline {path}: missing chapters", 2)
    if os.path.isfile(outline.inventory_path()):
        try:
            return outline.build_outline()
        except Exception as exc:
            raise _errors.ToolError(f"error: cannot build outline: {exc}", 2) from exc
    raise _errors.ToolError(
        "error: no outline or source inventory; run digest.py and outline.py first", 2
    )


def _chapter_entry(data: dict, chapter_file: str) -> dict:
    wanted = os.path.basename(str(chapter_file or ""))
    for entry in data.get("chapters") or []:
        if not isinstance(entry, dict):
            continue
        if entry.get("file") == wanted or os.path.basename(str(entry.get("file"))) == wanted:
            return entry
    raise _errors.ToolError(f"error: chapter {wanted!r} is not in the outline", 2)


def _chapter_meta(file_name: str) -> tuple[int, str]:
    numbers = _config.chapter_numbering().get(file_name) or [1]
    titles = _config.chapter_titles().get(file_name) or [file_name]
    try:
        number = int(numbers[0])
    except (TypeError, ValueError, IndexError):
        number = 1
    title = str(titles[0]) if titles else file_name
    return number, title


def _section_fallback(unit: dict) -> str:
    name = str(unit.get("name") or "单元")
    anchor = str(unit.get("anchor") or unit.get("symbol") or name)
    summary = _clip(unit.get("summary"), 80) or "源码注释未提供职责摘要"
    kind = str(unit.get("kind") or "unit")
    api = int(unit.get("public_api") or 0)
    return (
        f"`{name}`（{kind}，`{anchor}`，{int(unit.get('lines') or 0):,} 行、"
        f"{api} 个公开入口）：{summary}。本节选以 `{anchor}` 起的声明与成员为准。"
    )


def _section_task(ctx: dict, unit: dict) -> dict | None:
    name = str(unit.get("name") or "")
    if not name:
        return None
    symbol = str(unit.get("symbol") or name)
    anchors = [str(item) for item in (unit.get("anchors") or []) if item] or [symbol]
    facts = {
        "chapter": ctx["cn"],
        "cls": name,
        "pkg": str(unit.get("package") or ""),
        "lines": f"{int(unit.get('lines') or 0):,}",
        "methods": int(unit.get("public_api") or 0),
        "summary": _clip(unit.get("summary"), 120) or "无",
        "symbols": symbol,
        "anchors": "、".join(anchors),
        "excerpt": str(unit.get("excerpt") or "（无源码节选）")[:1200],
    }
    return {
        "kind": "section",
        "prompt_kind": "section",
        "section": f"源码精读 · {name}",
        "facts": facts,
        "fallback": _section_fallback(unit),
        "symbols": [symbol],
        "anchors": anchors,
        "grounded": True,
    }


def build_evidence(chapter_file: str) -> dict:
    """The evidence context and draft tasks for one chapter, read-only."""
    entry = _chapter_entry(_load_outline(), chapter_file)
    file_name = str(entry.get("file") or os.path.basename(chapter_file))
    packages = entry.get("packages") or {}
    if not isinstance(packages, dict):
        packages = {}
    pkgs_sorted = _ranked_packages(packages)
    cn, title = _chapter_meta(file_name)
    total_lines = sum(int(info.get("lines") or 0) for info in packages.values())
    ctx = {
        "chapter_file": file_name,
        "chapter_title": title,
        "cn": cn,
        "packages": packages,
        "pkgs_sorted": pkgs_sorted,
        "outline_path_count": outline.chapter_path_total(packages),
        "facts": {"pkgs": len(packages), "lines": f"{total_lines:,}"},
        "total_lines": total_lines,
        "invariant_words": entry.get("invariant_words") or [],
    }
    generation = _config.POLICY.get("generation") or {}
    evidence = design_sections.chapter_evidence_for(ctx, generation, design_sections.source_excerpt)
    facts = design_sections._prompt_facts(ctx, evidence)
    symbols = [str(item) for item in (evidence.get("symbols") or []) if item]
    anchors = [str(item) for item in (evidence.get("anchors") or []) if item]
    # Mechanism dossiers carry real coordinates (intermediate steps, chain rows,
    # sinks, invariants, failures, excerpts) and call names; the prompt cites them,
    # so both the citation contract and the identifier contract must accept them.
    mechanism_anchors, mechanism_symbols = _mechanism_terms(evidence.get("mechanisms") or [])
    for value in mechanism_symbols:
        _add_unique(symbols, value)
    for value in mechanism_anchors:
        _add_unique(anchors, value)
    task_facts = {
        **facts,
        "symbols": "、".join(symbols),
        "anchors": "、".join(anchors),
    }
    grounded = bool(symbols or anchors)
    tasks = [
        {
            "kind": kind,
            "prompt_kind": kind,
            "section": SECTION_TITLES[kind],
            "facts": dict(task_facts),
            "fallback": FALLBACKS[kind](evidence),
            "symbols": symbols,
            "anchors": anchors,
            "grounded": grounded,
        }
        # Only the flows section is model-written; architecture and trade-offs are
        # deterministic in the chapter builder and must not be re-drafted here.
        for kind in ("flows",)
    ]
    for unit in (evidence.get("units") or [])[:SECTION_TASK_LIMIT]:
        task = _section_task(ctx, unit)
        if task is not None:
            tasks.append(task)
    return {
        "schema": 1,
        "chapter": {"file": file_name, "title": title, "number": cn},
        "packages": sorted(str(name) for name in packages),
        "lines": total_lines,
        "evidence": _public_evidence(evidence),
        "tasks": tasks,
    }


def _public_evidence(evidence: dict) -> dict:
    """The subset of the evidence context a report consumer needs to see."""
    payload = {
        key: evidence.get(key) or []
        for key in (
            "packages",
            "paths",
            "inbound_paths",
            "dependencies",
            "invariants",
            "failures",
            "rationales",
            "symbols",
            "anchors",
            "mechanisms",
            "data_models",
        )
    }
    payload["units"] = [
        {
            key: unit.get(key)
            for key in (
                "package",
                "name",
                "kind",
                "lines",
                "public_api",
                "symbol",
                "anchor",
                "summary",
                "fields",
            )
        }
        for unit in evidence.get("units") or []
    ]
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 context emitted, 2 usage error",
    )
    parser.add_argument("--chapter", required=True, help="chapter file name to build evidence for")
    parser.add_argument("--json", action="store_true", help="print JSON (always JSON)")
    args = parser.parse_args(argv)
    payload = build_evidence(args.chapter)
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
