#!/usr/bin/env python3
"""Chapter author seam: build a chapter's fact constraints, validate drafts and fall back.

The context is derived read-only from the outline and the same source evidence the
chapter renderer uses (`RepoModel` units, call paths, dossiers, invariants, failures and
source excerpts). A structured chapter draft carries an outline, 2-3 main mechanisms,
natural paragraphs with grounded fact references, trade-offs and questions.

Validation is deterministic: unknown source coordinates, invented numbers, foreign
symbols, ungrounded references, empty outline sections, duplicate paragraphs, stacked
tables/lists and missing trade-off or question fields are rejected. `fallback_draft`
returns a safe deterministic structured draft that passes the same validation, so a
rejected model reply never blocks the workflow or writes the manuscript.

Usage:
  python ingest/chapter_author.py --chapter <chapter file> --json
  python ingest/chapter_author.py --context <context json> --validate [--draft <json>] --json

Exit codes: 0 context emitted or draft accepted, 1 draft rejected, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import chapter_model, longform_evidence
from ingest.chapter_author_context import (
    _brief,
    _chapter_sources,
    _collect_anchors,
    _collect_numbers,
    _collect_symbols,
    _coordinate_ownership_problems,
    _depth_coverage_floor,
    _evidence_for,
    _file_lines_map,
    _int,
    _mechanism_candidates,
    _mechanism_demand,
    _normalise_path,
    _prompt_facts,
    _suffixes,
    _unique,
)
from ingest.chapter_author_fallback import (
    MECHANISM_MAX,
    MECHANISM_MIN,
    PARAGRAPH_MIN,
    SCHEMA,
    fallback_draft,
)
from ingest.chapter_author_prose import (
    _draft_prose,
    _prompt_helper_methods,
    _prose_pieces,
    _prose_shape_problems,
    _repeated_coordinate_problems,
    _tradeoff_shape_problems,
)
from ingest.chapter_author_render import render_chapter_draft, render_hybrid_chapter
from lib import _errors, _fsutil, _llm_contract, _mdutil, _prose_rules, write_checks

OUTLINE_MIN = 2
PARAGRAPH_MAX = 1200


def normalize_draft(raw: object) -> object:
    """Accept minor shape variation before validation (strings in list slots)."""
    if not isinstance(raw, dict):
        return raw
    draft = dict(raw)
    if isinstance(draft.get("outline"), list):
        outline_rows = []
        for item in draft["outline"]:
            if isinstance(item, str):
                outline_rows.append({"heading": item.strip()})
            elif isinstance(item, dict):
                outline_rows.append(dict(item))
        draft["outline"] = outline_rows
    defaults = {
        "main_mechanisms": "entry",
        "paragraphs": "text",
        "tradeoffs": "choice",
        "questions": "question",
    }
    for key, field in defaults.items():
        rows = draft.get(key)
        if not isinstance(rows, list):
            continue
        cleaned = []
        for item in rows:
            if isinstance(item, str):
                cleaned.append({field: item})
            elif isinstance(item, dict):
                cleaned.append(dict(item))
        draft[key] = cleaned
    if isinstance(draft.get("figure_notes"), dict):
        draft["figure_notes"] = [
            {"kind": kind, **value} if isinstance(value, dict) else {"kind": kind, "lead": value}
            for kind, value in draft["figure_notes"].items()
        ]
    if isinstance(draft.get("exercises"), list):
        draft["exercises"] = [
            {"prompt": item} if isinstance(item, str) else item for item in draft["exercises"]
        ]
    return draft


def _excerpt_method_ranges(prompt_facts: object) -> list[dict]:
    if not isinstance(prompt_facts, dict):
        return []
    try:
        rows = json.loads(str(prompt_facts.get("source_excerpts") or "[]"))
    except (ValueError, TypeError):
        return []
    if not isinstance(rows, list):
        return []
    entries: list[dict] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = str(row.get("method") or "").strip()
        code = str(row.get("code") or "")
        match = re.search(r"//\s*(\S+):(\d+)-(\d+)", code)
        if not name or not match:
            continue
        rel = _normalise_path(match.group(1))
        start, end = int(match.group(2)), int(match.group(3))
        if not rel or start <= 0 or end < start:
            continue
        declaration: int | None = None
        anchor = str(row.get("anchor") or "").strip()
        arel, sep, aline = anchor.rpartition(":")
        if sep and aline.isdigit() and _normalise_path(arel) == rel:
            declaration = int(aline)
        entries.append(
            {"name": name, "rel": rel, "start": start, "end": end, "declaration": declaration}
        )
    return entries


def _all_method_ranges(context: dict, file_lines: dict[str, int]) -> list[dict]:
    entries = _excerpt_method_ranges(context.get("prompt_facts"))
    seen = {(entry["name"], entry["rel"], entry["start"]) for entry in entries}
    packages = context.get("packages") or {}
    if not isinstance(packages, dict):
        return entries
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for unit in info.get("key_classes") or info.get("classes") or []:
            if not isinstance(unit, dict):
                continue
            rel = _normalise_path(unit.get("rel") or unit.get("file") or "")
            method_lines = unit.get("method_lines") or {}
            if not rel or not isinstance(method_lines, dict):
                continue
            points = sorted(
                (_int(line), str(name))
                for name, line in method_lines.items()
                if str(name) and _int(line) > 0
            )
            limit = file_lines.get(rel) or file_lines.get(os.path.basename(rel)) or 0
            for position, (line, name) in enumerate(points):
                end = points[position + 1][0] - 1 if position + 1 < len(points) else limit
                if end < line:
                    end = line
                key = (name, rel, line)
                if key in seen:
                    continue
                seen.add(key)
                entries.append(
                    {"name": name, "rel": rel, "start": line, "end": end, "declaration": line}
                )
    return entries


def _state(context: dict) -> dict:
    index: set[str] = set()
    for anchor in context.get("constraints", {}).get("anchors") or []:
        rel, sep, line = str(anchor).rpartition(":")
        if not sep or not line.isdigit():
            continue
        rel = _normalise_path(rel)
        index.add(f"{rel}:{int(line)}")
        index.add(f"{os.path.basename(rel)}:{int(line)}")
    for span in context.get("constraints", {}).get("excerpt_ranges") or []:
        if not isinstance(span, (list, tuple)) or len(span) != 3:
            continue
        rel = _normalise_path(span[0])
        start, end = _int(span[1]), _int(span[2])
        if not rel or start <= 0 or end < start:
            continue
        for number in range(start, end + 1):
            index.add(f"{rel}:{number}")
            index.add(f"{os.path.basename(rel)}:{number}")
    file_lines: dict[str, int] = {}
    for key, value in (context.get("constraints", {}).get("file_lines") or {}).items():
        rel = _normalise_path(key)
        number = _int(value)
        if rel and number > 0:
            file_lines[rel] = max(file_lines.get(rel, 0), number)
            base = os.path.basename(rel)
            file_lines[base] = max(file_lines.get(base, 0), number)
    return {
        "index": index,
        "file_lines": file_lines,
        "suffixes": tuple(context.get("constraints", {}).get("suffixes") or ()),
        "symbols": set(context.get("constraints", {}).get("symbols") or []),
        "excerpt_methods": _all_method_ranges(context, file_lines),
        "deterministic": False,
    }


def _anchor_ok(path: object, line: int, index: set[str]) -> bool:
    rel = _normalise_path(path)
    return f"{rel}:{line}" in index or f"{os.path.basename(rel)}:{line}" in index


def _anchor_problems(anchor: object, state: dict) -> list[str]:
    value = str(anchor or "").strip()
    if not value:
        return []
    rel, sep, line = value.rpartition(":")
    if not sep or not line.isdigit():
        return [f"unknown source coordinate: {value}"]
    if not _anchor_ok(rel, int(line), state["index"]):
        return [f"unknown source coordinate: {value}"]
    return []


def _coordinate_problems(text: str, state: dict) -> list[str]:
    if not state["suffixes"]:
        return []
    regex = _mdutil.source_span_re(state["suffixes"])
    problems: list[str] = []
    for match in regex.finditer(text):
        start = _int(match.group("start"))
        path = match.group("path")
        if not path or start <= 0:
            continue
        if not _anchor_ok(path, start, state["index"]):
            problems.append(f"unknown source coordinate: {match.group(0)}")
            continue
        end = match.groupdict().get("end")
        if not end:
            continue
        end_line = _int(end)
        if end_line < start:
            problems.append(f"invalid source coordinate range: {match.group(0)}")
        elif not _anchor_ok(path, end_line, state["index"]):
            rel = _normalise_path(path)
            limit = state["file_lines"].get(rel) or state["file_lines"].get(os.path.basename(rel))
            if not limit or end_line > limit:
                problems.append(f"source coordinate out of range: {match.group(0)}")
    return _unique(problems)


def _number_problems(text: str, context: dict, state: dict) -> list[str]:
    scanned = text
    if state["suffixes"]:
        scanned = _mdutil.source_span_re(state["suffixes"]).sub(" ", scanned)
        scanned = _mdutil.source_ref_re(state["suffixes"]).sub(" ", scanned)
    known = {str(number) for number in (context.get("constraints", {}).get("numbers") or [])}
    excerpts = str((context.get("contract_facts") or {}).get("excerpts") or "")
    known.update(_llm_contract.DIGITS_RE.findall(excerpts))
    invented = sorted(set(_llm_contract.DIGITS_RE.findall(scanned)) - known)
    return [f"numbers absent from the facts: {', '.join(invented)}"] if invented else []


def _text_problems(text: str, context: dict, state: dict) -> list[str]:
    contract = context.get("contract_facts") or {}
    problems: list[str] = []
    problems += _coordinate_problems(text, state)
    problems += _coordinate_ownership_problems(text, state)
    problems += _number_problems(text, context, state)
    problems += _llm_contract._boilerplate_problems(text)
    problems += _llm_contract._claim_problems(text, contract)
    if not _llm_contract.balanced_text(text):
        problems.append("unbalanced brackets or code spans (truncated fragment)")
    if _prose_rules.unclosed_quote(text):
        problems.append("unbalanced quotation marks (truncated quote)")
    for item in _prose_rules.placeholder_fragments(text):
        problems.append(f"contains cross-chapter/glossary placeholder: {item}")
    for item in _prose_rules.internal_jargon_fragments(text):
        problems.append(f"internal generator jargon: {item}")
    problems += _prose_rules.count_conflicts(text, contract.get("counts"))
    excerpts = str(contract.get("excerpts") or "")
    norm_excerpts = " ".join(excerpts.split())
    unknown = [
        token
        for token in _llm_contract._unknown_identifiers(text, contract)
        if " ".join(str(token).split()) not in norm_excerpts
    ]
    if unknown:
        problems.append("identifiers absent from facts/excerpts: " + ", ".join(unknown[:5]))
    return _unique(problems)


def _contains_reference(text: str, context: dict) -> bool:
    return _llm_contract._cites_any(text, context.get("contract_facts") or {})


def _fact_ref_problems(refs: object, context: dict, state: dict) -> list[str]:
    if not isinstance(refs, list) or not refs:
        return ["missing grounded fact_refs"]
    problems: list[str] = []
    regex = _mdutil.source_span_re(state["suffixes"]) if state["suffixes"] else None
    for ref in refs:
        if isinstance(ref, dict):
            value = str(ref.get("value") or ref.get("symbol") or ref.get("anchor") or "").strip()
        else:
            value = str(ref or "").strip()
        if not value:
            problems.append("empty fact ref")
            continue
        looks_coordinate = bool(regex and regex.search(value))
        if looks_coordinate:
            problems += _anchor_problems(value, state)
        elif value in state["symbols"] or _grounded_symbol(value, context):
            continue
        else:
            problems.append(f"unknown symbol reference: {value}")
    return _unique(problems)


def _grounded_symbol(value: str, context: dict) -> bool:
    text = str(value or "").strip()
    if not text or not all(char.isalnum() or char in "_." for char in text):
        return False
    excerpts = str((context.get("contract_facts") or {}).get("excerpts") or "")
    return bool(re.search(rf"(?<![A-Za-z0-9_]){re.escape(text)}(?![A-Za-z0-9_])", excerpts))


def _paragraph_shape_problems(text: str, context: dict) -> list[str]:
    limits = context.get("constraints", {}).get("paragraph") or {}
    low = _int(limits.get("min_chars"), PARAGRAPH_MIN)
    high = _int(limits.get("max_chars"), PARAGRAPH_MAX)
    body = text.strip()
    problems: list[str] = []
    if len(body) < low:
        problems.append(f"shorter than {low} characters")
    if len(body) > high:
        problems.append(f"longer than {high} characters")
    if "\n\n" in body:
        problems.append("more than one paragraph")
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("#", "```", "|")) or _mdutil.LIST_ITEM_PREFIX_RE.match(line):
            problems.append("contains heading, table, code fence or list marker")
            break
    stripped_end = body.rstrip("`\"'）)】」』》 ")
    if stripped_end and stripped_end[-1] not in _llm_contract.SENTENCE_ENDS:
        problems.append("does not end at a sentence boundary")
    problems += _llm_contract._fragment_problems(body)
    return problems


def _check_header(draft: dict, context: dict) -> list[str]:
    problems: list[str] = []
    if draft.get("schema") != SCHEMA:
        problems.append(f"schema must be {SCHEMA}")
    chapter = draft.get("chapter")
    expected = context.get("chapter") or {}
    if not isinstance(chapter, dict):
        problems.append("missing chapter header")
        return problems
    if str(chapter.get("file") or "") != str(expected.get("file") or ""):
        problems.append(
            f"chapter file mismatch: expected {expected.get('file')!r}, got {chapter.get('file')!r}"
        )
    number = chapter.get("number")
    if number is not None and _int(number) != _int(expected.get("number")):
        problems.append(f"chapter number mismatch: expected {expected.get('number')!r}")
    return problems


def _check_outline(draft: dict, context: dict) -> tuple[list[str], list[str]]:
    rows = draft.get("outline")
    if not isinstance(rows, list) or not rows:
        return [], ["outline must be a non-empty list"]
    headings: list[str] = []
    problems: list[str] = []
    for item in rows:
        if not isinstance(item, dict):
            problems.append("outline item must be an object")
            continue
        heading = str(item.get("heading") or "").strip()
        if not heading:
            problems.append("outline item missing heading")
            continue
        if heading in headings:
            problems.append(f"duplicate outline heading: {heading}")
        if "purpose" in item and not isinstance(item.get("purpose"), str):
            problems.append("outline purpose must be a string")
        headings.append(heading)
    low = _int(context.get("constraints", {}).get("outline", {}).get("min_sections"), OUTLINE_MIN)
    if len(headings) < low:
        problems.append(f"outline needs at least {low} sections, got {len(headings)}")
    return headings, problems


def _check_mechanisms(draft: dict, context: dict, state: dict) -> list[str]:
    rows = draft.get("main_mechanisms")
    if not isinstance(rows, list):
        return ["main_mechanisms must be a list"]
    limits = context.get("constraints", {}).get("mechanisms") or {}
    low = _int(limits.get("min"), MECHANISM_MIN)
    high = _int(limits.get("max"), MECHANISM_MAX)
    problems: list[str] = []
    if not low <= len(rows) <= high:
        problems.append(f"main_mechanisms must contain between {low} and {high} entries")
    seen: set[str] = set()
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            problems.append(f"main mechanism {index} must be an object")
            continue
        entry = str(row.get("entry") or row.get("symbol") or row.get("name") or "").strip()
        anchor = str(row.get("anchor") or "").strip()
        why = str(row.get("why") or "").strip()
        if not entry:
            problems.append(f"main mechanism {index} missing entry")
        elif entry in seen:
            problems.append(f"duplicate main mechanism: {entry}")
        else:
            seen.add(entry)
            if entry not in state["symbols"] and not _contains_reference(entry, context):
                problems.append(f"main mechanism {index} entry not in facts: {entry}")
        if not anchor:
            problems.append(f"main mechanism {index} missing anchor")
        else:
            problems += _anchor_problems(anchor, state)
        if not why:
            problems.append(f"main mechanism {index} missing why")
        else:
            problems += [
                f"main mechanism {index}: {item}" for item in _text_problems(why, context, state)
            ]
    return _unique(problems)


def _check_paragraphs(draft: dict, context: dict, headings: list[str], state: dict) -> list[str]:
    rows = draft.get("paragraphs")
    if not isinstance(rows, list) or not rows:
        return ["paragraphs must be a non-empty list"]
    problems: list[str] = []
    covered: set[str] = set()
    seen: set[str] = set()
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            problems.append(f"paragraph {index} must be an object")
            continue
        section = str(row.get("section") or "").strip()
        text = str(row.get("text") or "").strip()
        if section not in headings:
            problems.append(f"paragraph {index} references unknown outline section: {section!r}")
        else:
            covered.add(section)
        if not text:
            problems.append(f"paragraph {index} has empty text")
            continue
        detail = _text_problems(text, context, state)
        detail += _paragraph_shape_problems(text, context)
        if not _contains_reference(text, context):
            detail.append("carries none of the allowed symbols or source coordinates")
        detail += _fact_ref_problems(row.get("fact_refs"), context, state)
        problems += [f"paragraph {index}: {item}" for item in _unique(detail)]
        key = " ".join(text.split())
        if key in seen:
            problems.append(f"paragraph {index} duplicates an earlier paragraph")
        seen.add(key)
    for heading in headings:
        if heading not in covered:
            problems.append(f"empty outline section: {heading}")
    return problems


def _check_tradeoffs(draft: dict, context: dict, state: dict) -> list[str]:
    rows = draft.get("tradeoffs")
    if not isinstance(rows, list) or not rows:
        return ["tradeoffs must be a non-empty list"]
    problems: list[str] = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            problems.append(f"tradeoff {index} must be an object")
            continue
        fields = ("constraint", "choice", "cost")
        missing = [key for key in fields if not str(row.get(key) or "").strip()]
        if missing:
            problems.append(f"tradeoff {index} missing {', '.join(missing)}")
        text = "；".join(str(row.get(key) or "").strip() for key in fields)
        if text:
            problems += [
                f"tradeoff {index}: {item}" for item in _text_problems(text, context, state)
            ]
        problems += [
            f"tradeoff {index}: {item}"
            for item in _fact_ref_problems(row.get("fact_refs"), context, state)
        ]
    return _unique(problems)


def _check_front(draft: dict, context: dict, state: dict) -> list[str]:
    problems: list[str] = []
    guide = draft.get("guide")
    if guide is not None:
        if not isinstance(guide, str) or not guide.strip():
            problems.append("guide must be a non-empty string")
        else:
            problems += [f"guide: {item}" for item in _text_problems(guide.strip(), context, state)]
    summary = draft.get("summary")
    if summary is not None:
        if not isinstance(summary, str) or not summary.strip():
            problems.append("summary must be a non-empty string")
        else:
            problems += [
                f"summary: {item}" for item in _text_problems(summary.strip(), context, state)
            ]
    goals = draft.get("goals")
    if goals is not None:
        if not isinstance(goals, list) or not goals:
            problems.append("goals must be a non-empty list")
        else:
            for index, goal in enumerate(goals, start=1):
                if not isinstance(goal, str) or not goal.strip():
                    problems.append(f"goal {index} must be a non-empty string")
                    continue
                problems += [
                    f"goal {index}: {item}" for item in _text_problems(goal.strip(), context, state)
                ]
    return problems


def _check_questions(draft: dict, context: dict, state: dict) -> list[str]:
    rows = draft.get("questions")
    if not isinstance(rows, list) or not rows:
        return ["questions must be a non-empty list"]
    problems: list[str] = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            problems.append(f"question {index} must be an object")
            continue
        missing = [key for key in ("question", "answer") if not str(row.get(key) or "").strip()]
        if missing:
            problems.append(f"question {index} missing {', '.join(missing)}")
        text = "；".join(str(row.get(key) or "").strip() for key in ("question", "answer"))
        if text:
            problems += [
                f"question {index}: {item}" for item in _text_problems(text, context, state)
            ]
        problems += [
            f"question {index}: {item}"
            for item in _fact_ref_problems(row.get("fact_refs"), context, state)
        ]
    return _unique(problems)


def _check_mechanism_evidence(draft: dict, context: dict) -> list[str]:
    """Reject drafts whose prose never explains a demanded method with concrete evidence."""
    demand = (context.get("constraints") or {}).get("mechanism_demand") or {}
    entries = [str(item) for item in demand.get("entries") or [] if str(item).strip()]
    core = [str(item) for item in demand.get("core_methods") or [] if str(item).strip()]
    if not entries and not core:
        return []
    prose = _draft_prose(draft)
    problems: list[str] = []
    constraints = context.get("constraints") or {}
    entry_floor = float(constraints.get("min_entry_coverage", 0.5) or 0.5)
    depth_floor = float(constraints.get("min_depth_coverage", 0.5) or 0.5)

    def mentioned(name: str) -> bool:
        return bool(re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", prose))

    if entries:
        missing = [name for name in entries if not mentioned(name)]
        if len(missing) > len(entries) * (1.0 - entry_floor) + 1e-9:
            problems.append("mechanism entries not explained in prose: " + ", ".join(missing))
    if core:
        missing = [name for name in core if not mentioned(name)]
        if len(missing) > len(core) * (1.0 - depth_floor) + 1e-9:
            problems.append("core methods not explained in prose: " + ", ".join(missing))
        elif not draft.get("deterministic"):
            details = write_checks.mechanism_depth_details(prose, core)
            covered = len(details["covered"])
            if covered / max(1, len(core)) < depth_floor - 1e-9:
                problems.append(
                    f"core mechanism depth coverage {covered}/{len(core)} below {depth_floor:.0%}: "
                    + ", ".join(details["missing"])
                )
    helpers = _prompt_helper_methods(context)
    if helpers:
        missing = [name for name in helpers if not mentioned(name)]
        if len(missing) > len(helpers) * (1.0 - depth_floor) + 1e-9:
            problems.append(
                "mechanism helper methods not explained in prose: " + ", ".join(missing)
            )
    return problems


FIGURE_KINDS = {"architecture", "data-model", "call-flow", "data_model", "call_flow"}
_FIELD_COUNT_RE = re.compile(r"(?:\d+|[一二两三四五六七八九十百]+)\s*个字段")
_UNIT_COUNT_RE = re.compile(r"公开单元|公开入口|包内类型|个单元")
_SYNC_CONDITION_RE = re.compile(r"fdatasync")
_SYNC_IMPLICIT_RE = re.compile(r"按条件|条件(?:决定)?是否|同样按条件")


def _flow_step_order(context: dict) -> tuple[dict[int, str], list[tuple[str, int, str]]]:
    """Main-step labels and branch positions from the chapter's planned flow diagram."""
    from ingest import narrative_plan  # noqa: PLC0415

    packages = context.get("packages") or {}
    if not isinstance(packages, dict) or not packages:
        return {}, []
    facts = context.get("facts") or {}
    try:
        plan = narrative_plan.build_narrative_plan(
            packages,
            paths=facts.get("paths") or None,
            invariants=facts.get("invariants") or None,
            failures=facts.get("failures") or None,
            max_mechanisms=1,
        )
    except Exception:
        return {}, []
    diagram = next((row for row in plan.get("diagrams") or [] if row.get("kind") == "flow"), None)
    if not isinstance(diagram, dict):
        return {}, []
    steps: dict[int, str] = {}
    for node in diagram.get("nodes") or []:
        if not isinstance(node, dict) or node.get("kind") != "main":
            continue
        match = re.search(r"第\s*(\d+)\s*步", str(node.get("detail") or ""))
        if match and node.get("label"):
            steps[int(match.group(1))] = str(node["label"])
    branches: list[tuple[str, int, str]] = []
    for node in diagram.get("nodes") or []:
        if not isinstance(node, dict) or node.get("kind") != "conditional":
            continue
        detail = str(node.get("detail") or "")
        match = re.search(r"位于主干第\s*(\d+)\s*步与第\s*(\d+)\s*步之间", detail)
        if match and node.get("label"):
            branches.append((str(node["label"]), int(match.group(2)), detail))
    return steps, branches


def _branch_order_problems(draft: dict, context: dict, state: dict) -> list[str]:
    """Reject prose placing a positioned branch after a main step it precedes."""
    if state.get("deterministic"):
        return []
    steps, branches = _flow_step_order(context)
    if not steps or not branches:
        return []
    last_step = max(steps)
    pieces = _prose_pieces(draft)
    problems: list[str] = []
    for label, before_step, detail in branches:
        short = label.rsplit(".", 1)[-1]
        names = {label, short} - {""}
        later_steps = [
            steps[number].rsplit(".", 1)[-1]
            for number in range(before_step, last_step + 1)
            if number in steps and steps[number].rsplit(".", 1)[-1]
        ]
        if not names or not later_steps:
            continue
        branch_alt = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
        for text in pieces:
            for sentence in re.split(r"[。！？!?；;]+", text):
                if not any(name in sentence for name in names):
                    continue
                wrong = False
                for step_short in later_steps:
                    step = re.escape(step_short)
                    if re.search(
                        rf"{step}[^。；]{{0,24}}?(?:之后|以后|写完|完成后|已(?:经)?执行)",
                        sentence,
                    ) or re.search(
                        rf"(?:{branch_alt})[^。；]{{0,30}}?{step}[^。；]{{0,6}}?"
                        r"(?:之后|以后)",
                        sentence,
                    ):
                        wrong = True
                        break
                if wrong:
                    problems.append(
                        "branch order contradicts source order: "
                        f"{short} precedes step {before_step} ({detail}); "
                        "do not place it after a later main step"
                    )
                    break
    return _unique(problems)


def _check_figure_notes(draft: dict, context: dict, state: dict) -> list[str]:
    rows = draft.get("figure_notes")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return ["figure_notes must be a list"]
    problems: list[str] = []
    seen: set[str] = set()
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            problems.append(f"figure note {index} must be an object")
            continue
        kind = str(row.get("kind") or "").strip()
        if kind not in FIGURE_KINDS:
            problems.append(f"figure note {index} has unknown kind: {kind!r}")
        elif kind in seen:
            problems.append(f"duplicate figure note kind: {kind}")
        else:
            seen.add(kind)
        texts = 0
        for key in ("title", "caption", "lead"):
            if key not in row:
                continue
            value = str(row.get(key) or "").strip()
            if not value:
                problems.append(f"figure note {index} {key} must be non-empty")
                continue
            texts += 1
            problems += [
                f"figure note {index} {key}: {item}"
                for item in _text_problems(value, context, state)
            ]
            if kind.replace("_", "-") == "data-model" and _FIELD_COUNT_RE.search(value):
                problems.append(
                    f"figure note {index} {key}: data-model figure only draws reference "
                    "fields; do not claim a total field count"
                )
            if kind.replace("_", "-") == "architecture" and _UNIT_COUNT_RE.search(value):
                problems.append(
                    f"figure note {index} {key}: system map only shows file-level "
                    "collaboration; do not claim unit or public-entry counts"
                )
        if not texts:
            problems.append(f"figure note {index} needs title, caption or lead")
    return _unique(problems)


def _sync_condition_problems(draft: dict, state: dict) -> list[str]:
    """Require the concrete NoSync/IgnoreNoSync condition whenever fdatasync is mentioned."""
    if state.get("deterministic"):
        return []
    problems: list[str] = []
    for text in _prose_pieces(draft):
        for sentence in re.split(r"[。！？!?；;]+", text):
            if not _SYNC_CONDITION_RE.search(sentence):
                continue
            if not _SYNC_IMPLICIT_RE.search(sentence):
                continue
            if "NoSync" in sentence and "IgnoreNoSync" in sentence:
                continue
            problems.append(
                "fdatasync condition must name both NoSync and IgnoreNoSync "
                "(the source checks !NoSync || IgnoreNoSync)"
            )
    return _unique(problems)


def _check_exercises(draft: dict, context: dict, state: dict) -> list[str]:
    rows = draft.get("exercises")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return ["exercises must be a list"]
    problems: list[str] = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            problems.append(f"exercise {index} must be an object")
            continue
        prompt = str(row.get("prompt") or "").strip()
        if not prompt:
            problems.append(f"exercise {index} missing prompt")
        for key in ("prompt", "hint", "review"):
            value = str(row.get(key) or "").strip()
            if not value:
                continue
            problems += [
                f"exercise {index} {key}: {item}" for item in _text_problems(value, context, state)
            ]
    return _unique(problems)


def validate_chapter_draft(draft: object, context: dict) -> list[str]:
    """Deterministic contract violations; empty means the structured draft is usable."""
    normalized = normalize_draft(draft)
    if not isinstance(normalized, dict):
        return ["draft is not a JSON object"]
    state = _state(context)
    state["deterministic"] = bool(normalized.get("deterministic"))
    problems = _check_header(normalized, context)
    problems += _check_front(normalized, context, state)
    headings, outline_problems = _check_outline(normalized, context)
    problems += outline_problems
    problems += _check_mechanisms(normalized, context, state)
    problems += _check_paragraphs(normalized, context, headings, state)
    problems += _check_tradeoffs(normalized, context, state)
    problems += _tradeoff_shape_problems(normalized, state)
    problems += _check_questions(normalized, context, state)
    problems += _check_figure_notes(normalized, context, state)
    problems += _check_exercises(normalized, context, state)
    problems += _repeated_coordinate_problems(normalized, state)
    problems += _check_mechanism_evidence(normalized, context)
    problems += _branch_order_problems(normalized, context, state)
    problems += _sync_condition_problems(normalized, state)
    problems += _prose_shape_problems(normalized)
    return _unique(problems)


def validation_report(draft: object, context: dict) -> dict:
    problems = validate_chapter_draft(draft, context)
    return {"ok": not problems, "problems": problems}


# ---- deterministic fallback ------------------------------------------------


def _excerpt_ranges(prompt_facts: dict) -> list[list[object]]:
    ranges: list[list[object]] = []
    try:
        for row in json.loads(str(prompt_facts.get("source_excerpts") or "[]")):
            match = re.search(r"//\s*(\S+):(\d+)-(\d+)", str(row.get("code") or ""))
            if not match:
                continue
            rel, start, end = match.group(1), int(match.group(2)), int(match.group(3))
            ranges.append([_normalise_path(rel), start, end])
    except (ValueError, TypeError):
        return []
    return ranges


def _context_constraints(
    anchors: list[str],
    symbols: list[str],
    numbers: list[int],
    file_lines: dict,
    demand: dict,
    excerpt_ranges: list[list[object]],
) -> dict:
    return {
        "anchors": anchors,
        "symbols": symbols,
        "numbers": numbers,
        "suffixes": list(_suffixes()),
        "file_lines": file_lines,
        "mechanisms": {"min": MECHANISM_MIN, "max": MECHANISM_MAX},
        "outline": {"min_sections": OUTLINE_MIN},
        "paragraph": {"min_chars": PARAGRAPH_MIN, "max_chars": PARAGRAPH_MAX},
        "tradeoffs": {"min_items": 1},
        "questions": {"min_items": 1},
        "mechanism_demand": demand,
        "min_entry_coverage": 0.5,
        "min_depth_coverage": _depth_coverage_floor(),
        "excerpt_ranges": excerpt_ranges,
    }


def build_chapter_context(chapter_file: str) -> dict:
    """Read-only chapter context and constraints derived from the outline and evidence."""
    entry, file_name, packages, cn, title = _chapter_sources(chapter_file)
    pkgs_sorted = longform_evidence._ranked_packages(packages)
    evidence = _evidence_for(packages, pkgs_sorted, file_name, cn, title)
    model = chapter_model.build_chapter_model(packages, chapter_file=file_name, title=title)
    candidates = _mechanism_candidates(evidence)
    anchors = _collect_anchors(evidence, model, packages, entry)
    symbols = _collect_symbols(evidence, model, packages, candidates)
    demand = _mechanism_demand(packages)
    for name in [*demand.get("entries", []), *demand.get("core_methods", [])]:
        if name not in symbols:
            symbols.append(name)
    numbers = _collect_numbers(evidence, model, packages, cn)
    file_lines = _file_lines_map(packages)
    prompt_facts, contract_facts = _prompt_facts(
        evidence, model, cn, title, anchors, symbols, numbers, candidates, file_name, packages
    )
    brief = _brief(evidence, model, packages)
    constraints = _context_constraints(
        anchors, symbols, numbers, file_lines, demand, _excerpt_ranges(prompt_facts)
    )
    context = {
        "schema": SCHEMA,
        "chapter": {"file": file_name, "number": cn, "title": title},
        "model": model,
        "facts": {
            "counts": brief["counts"],
            "packages": brief["packages"],
            "main_unit": model.get("main_unit") or {},
            "units": brief["units"],
            "mechanism_candidates": candidates,
            "mechanisms": brief["mechanisms"],
            "paths": brief["paths"],
            "invariants": brief["invariants"],
            "failures": brief["failures"],
            "rationales": brief["rationales"],
            "dependencies": brief["dependencies"],
            "data_models": brief["data_models"],
        },
        "constraints": constraints,
        "packages": packages,
        "contract_facts": contract_facts,
        "prompt_facts": prompt_facts,
    }
    context["fallback_draft"] = fallback_draft(context)
    return context


# ---- CLI -------------------------------------------------------------------


def _read_json(path: str) -> object:
    try:
        return json.loads(_fsutil.read_text(path))
    except (OSError, ValueError) as exc:
        raise _errors.ToolError(f"error: cannot read JSON {path}: {exc}", 2) from exc


def _read_draft(draft_path: str | None) -> object:
    if draft_path:
        return _read_json(draft_path)
    raw = sys.stdin.read()
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise _errors.ToolError(f"error: draft on stdin is not valid JSON: {exc}", 2) from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--chapter", help="chapter file name to build context for")
    parser.add_argument("--context", help="context JSON file for validation")
    parser.add_argument("--validate", action="store_true", help="validate a draft JSON")
    parser.add_argument("--draft", help="draft JSON file (default stdin with --validate)")
    parser.add_argument("--fallback", action="store_true", help="print the deterministic draft")
    parser.add_argument("--render", action="store_true", help="print a draft as Markdown")
    parser.add_argument(
        "--render-chapter",
        action="store_true",
        help="print a draft rendered with deterministic figures, tables and exercises",
    )
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.context:
        context = _read_json(args.context)
        if not isinstance(context, dict):
            raise _errors.ToolError("error: context must be a JSON object", 2)
    elif args.chapter:
        context = build_chapter_context(args.chapter)
    else:
        raise _errors.ToolError("error: --chapter or --context is required", 2)
    if args.validate:
        draft = _read_draft(args.draft)
        report = validation_report(draft, context)
        if args.render:
            print(render_chapter_draft(normalize_draft(draft)))  # type: ignore[arg-type]
        else:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1
    if args.render_chapter:
        draft = normalize_draft(_read_draft(args.draft))
        print(render_hybrid_chapter(draft, context))  # type: ignore[arg-type]
        return 0
    if args.render:
        draft = _read_draft(args.draft)
        print(render_chapter_draft(normalize_draft(draft)))  # type: ignore[arg-type]
        return 0
    if args.fallback:
        print(
            json.dumps(
                context.get("fallback_draft") or fallback_draft(context),
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    print(json.dumps(context, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
