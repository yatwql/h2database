#!/usr/bin/env python3
"""Narrative and diagram plans derived from source facts (no model calls).

The generator's model for a chapter is not a package table: it is a short title, an
ordered mechanism story and structured diagrams whose nodes/edges carry source anchors.
This module reuses the existing inventory/outline facts and `mechanism_dossier`; it only
reshapes them into `NarrativePlan` and `DiagramSpec` dicts so renderers and templates can
stop assembling prose directly from package statistics.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from ingest import chapter_facts, mechanism_body, mechanism_dossier, outline, source_model
from ingest.narrative_layers import (
    _anchor,
    _in_scope,
    _layers_diagram,
    _path_anchor,
    _scope_files,
    _tpl,
)
from ingest.narrative_structure import (
    MAX_FLOW_CALLS,
    MAX_MECHANISMS,
    _int,
    _method_excerpt,
    _normalise_path,
    _structure_diagram,
)


def _chain_anchor_map(item: Mapping, entry: str) -> dict[str, str]:
    """Call name -> call-site anchor from dossier chains; entry lines never backfill."""
    anchors: dict[str, str] = {}
    for chain in mechanism_dossier.chains_of(item):
        for index, step in enumerate(chain):
            call = str(step.get("call") or "")
            anchor = str(step.get("call_anchor") or step.get("anchor") or "")
            if not call or not anchor:
                continue
            if index == 0 and call == entry:
                continue
            if call not in anchors and anchor != str(item.get("entry_anchor") or ""):
                anchors[call] = anchor
            short = call.rsplit(".", 1)[-1]
            if short and short not in anchors and anchor != str(item.get("entry_anchor") or ""):
                anchors[short] = anchor
    return anchors


def _anchor_coord(anchor: object) -> tuple[str, int]:
    """Split a `rel:line` source anchor into its file and positive line number."""
    rel, sep, raw = str(anchor or "").rpartition(":")
    if sep and raw.isdigit():
        return rel, int(raw)
    return "", 0


def _row_source_line(row: Mapping, anchor: str, entry_anchor: str) -> tuple[str, int]:
    """Absolute source coordinate of one analysis row, derived from its body offset."""
    rel, line = _anchor_coord(anchor)
    if line:
        return rel, line
    entry_rel, entry_line = _anchor_coord(entry_anchor)
    raw_line = row.get("line")
    if not entry_line or raw_line is None:
        return "", 0
    try:
        return entry_rel, entry_line + int(raw_line)
    except (TypeError, ValueError):
        return "", 0


def _flow_step_anchor(
    row: Mapping, call: str, chain_anchors: Mapping[str, str], entry_anchor: str
) -> str:
    anchor = str(row.get("anchor") or "")
    if anchor:
        return anchor
    rel, line = _row_source_line(row, "", entry_anchor)
    if line:
        return f"{rel}:{line}"
    fallback = chain_anchors.get(call) or chain_anchors.get(call.rsplit(".", 1)[-1]) or ""
    return "" if fallback == entry_anchor else fallback


_BRANCH_SCOPES = {
    "entry-guard": "入口拦截",
    "failure-branch": "主干失败分支",
    "panic-branch": "主干 panic 出口",
    "condition-branch": "主干条件步骤",
}


def _branch_category(entry_guard: bool, site: Mapping) -> str:
    """Classify a branch by its recorded failure evidence, not by enclosing block."""
    if entry_guard:
        return "entry-guard"
    effect = " ".join(str(site.get("returns") or "").split()).rstrip(";")
    if site.get("panic") or re.match(r"^(?:panic|raise|throw)\b", effect.lower()):
        return "panic-branch"
    if effect or site.get("failure"):
        return "failure-branch"
    return "condition-branch"


def _branch_main_span(
    main_steps: list[tuple[str, int, int]],
    branch_anchor: str,
    entry_anchor: str,
    site_line: int,
) -> tuple[int, int, bool]:
    """Nearest main steps before/after a branch and whether its line sits strictly between."""
    rel, line = _anchor_coord(branch_anchor)
    if not line and site_line > 0:
        entry_rel, entry_line = _anchor_coord(entry_anchor)
        if entry_line:
            rel, line = entry_rel, entry_line + site_line
    if not line:
        return 0, 0, False
    before = before_line = after = after_line = 0
    for step_rel, step_line, step_no in main_steps:
        if step_line <= 0:
            continue
        if rel and step_rel and rel != step_rel:
            continue
        if step_line <= line:
            if step_no > before:
                before, before_line = step_no, step_line
        elif not after or step_no < after:
            after, after_line = step_no, step_line
    between = bool(before and after and before_line < line < after_line)
    return before, after, between


def _branch_main_step(
    main_steps: list[tuple[str, int, int]],
    branch_anchor: str,
    entry_anchor: str,
    site_line: int,
) -> int:
    """Main step whose source line is the latest at or before a branch's line."""
    return _branch_main_span(main_steps, branch_anchor, entry_anchor, site_line)[0]


def _path_sink_call_anchor(row: Mapping) -> str:
    """Call-site coordinate of the last recorded hop into a path's sink."""
    steps = [step for step in (row.get("steps") or []) if isinstance(step, Mapping)]
    if not steps:
        return ""
    return _path_anchor(steps[-1], "anchor")


def _assertion_guard_nodes(entry_body: str, entry_anchor: str, first_main_line: int) -> list[dict]:
    """Leading assert/panic-style guards as entry-branch nodes (not main calls)."""
    guards: list[dict] = []
    for index, line in enumerate(str(entry_body or "").splitlines()):
        if first_main_line and index >= first_main_line:
            continue
        match = re.match(r"^\s*(?:_assert|assert)\s*\(\s*(.+?)\s*,\s*[\"']([^\"']+)[\"']", line)
        if not match:
            match = re.match(r"^\s*assert\s+(.+?)\s*,\s*[\"']([^\"']+)[\"']", line)
        if not match:
            continue
        condition = " ".join(str(match.group(1)).split())
        message = str(match.group(2)).strip()
        anchor = mechanism_body.offset_anchor(entry_anchor, index)
        if not condition or not anchor:
            continue
        guards.append(
            {
                "id": f"call:conditional:assert:{len(guards) + 1}:{condition}",
                "label": condition,
                "kind": "conditional",
                "group": "入口拦截",
                "category": "entry-guard",
                "detail": f"入口拦截断言：{condition}（{message}）",
                "anchor": anchor,
            }
        )
    return guards


def _flow_diagram(item: Mapping | None) -> dict | None:
    if not item:
        return None
    entry = str(item.get("entry") or "")
    entry_anchor = str(item.get("entry_anchor") or "")
    if not entry:
        return None
    entry_body = str(item.get("entry_body") or "")
    analysis = item.get("body_analysis")
    if not isinstance(analysis, Mapping) or not analysis:
        analysis = mechanism_dossier.analyze_body(
            entry_body, entry_anchor, limit=MAX_FLOW_CALLS * 2
        )
    chain_anchors = _chain_anchor_map(item, entry)
    main_rows = [dict(row) for row in (analysis.get("main") or []) if isinstance(row, Mapping)]
    # Without a resolved body analysis, do not turn a path sample into a linear main
    # sequence: chain rows carry no branch context and may end at a declaration anchor.
    main_rows = [row for row in main_rows if row.get("call")][: MAX_FLOW_CALLS * 2]
    first_main_line = min(
        (int(row.get("line") or 0) for row in main_rows if row.get("line")), default=0
    )
    assertion_guards = _assertion_guard_nodes(entry_body, entry_anchor, first_main_line)
    branch_nodes, _nested = mechanism_dossier.branch_sites(analysis)
    nodes: list[dict] = [
        {
            "id": f"call:{entry}",
            "label": entry,
            "kind": "entry",
            "group": "入口",
            "detail": "入口方法",
            "anchor": entry_anchor,
        }
    ]
    edges: list[dict] = []
    nodes.extend(assertion_guards)
    if not main_rows and not branch_nodes:
        # No body excerpt: draw only the chapter's recorded path samples (entry -> sink),
        # never an invented linear main sequence from chain rows.
        sample_rows = [dict(row) for row in (item.get("paths") or []) if isinstance(row, Mapping)]
        own = [row for row in sample_rows if str(row.get("entry") or "") == entry]
        picked = own or sample_rows
        seen_nodes: set[tuple[str, str]] = set()
        for row in picked[:MAX_FLOW_CALLS]:
            sink = str(row.get("sink") or "").strip()
            if not sink:
                continue
            sink_anchor = _path_anchor(row, "sink_anchor") or _anchor(
                row.get("sink_rel"), row.get("sink_line")
            )
            site_anchor = _path_sink_call_anchor(row) or sink_anchor
            hops = _int(row.get("hops"))
            key = (sink, sink_anchor)
            if key in seen_nodes:
                continue
            seen_nodes.add(key)
            index = len(edges) + 1
            node_id = f"call:path:{index}:{sink}"
            label = f"{hops} 跳路径" if hops else "路径样本"
            detail = f"第 {index} 条路径" + (f" · {hops} 跳" if hops else "")
            nodes.append(
                {
                    "id": node_id,
                    "label": sink,
                    "kind": "path",
                    "group": "可证路径",
                    "detail": detail,
                    "anchor": site_anchor,
                }
            )
            edges.append(
                {
                    "from": f"call:{entry}",
                    "to": node_id,
                    "kind": "path",
                    "label": label,
                    "anchor": site_anchor,
                }
            )
    previous = f"call:{entry}"
    step_no = 0
    main_index = 0
    cursor = 0
    pending_arguments: list[dict] = []
    main_steps: list[tuple[str, int, int]] = []
    while cursor < len(main_rows):
        row = main_rows[cursor]
        if row.get("argument"):
            pending_arguments.append(row)
            cursor += 1
            continue
        row_line = row.get("line")
        arguments = [
            arg for arg in pending_arguments if row_line is None or arg.get("line") == row_line
        ]
        pending_arguments = []
        follow = cursor + 1
        while (
            follow < len(main_rows)
            and main_rows[follow].get("argument")
            and (row_line is None or main_rows[follow].get("line") == row_line)
        ):
            arguments.append(main_rows[follow])
            follow += 1
        cursor = follow
        call = str(row.get("call") or "")
        anchor = _flow_step_anchor(row, call, chain_anchors, entry_anchor)
        step_no += 1
        main_index += 1
        step_rel, step_line = _row_source_line(row, anchor, entry_anchor)
        main_steps.append((step_rel, step_line, step_no))
        node_id = f"call:main:{main_index}:{call}"
        # Argument evaluation is a note on its call step: Go evaluates arguments
        # before entering the call, but it is never a numbered main-path step.
        call_expression = str(row.get("expression") or call)
        for note_index, arg in enumerate(arguments, start=1):
            arg_call = str(arg.get("call") or "")
            arg_anchor = _flow_step_anchor(arg, arg_call, chain_anchors, entry_anchor)
            arg_node: dict = {
                "id": f"call:argument:{main_index}:{note_index}:{arg_call}",
                "label": arg_call,
                "kind": "argument",
                "group": "步骤注记",
                "detail": "实参求值",
                "anchor": arg_anchor,
                "for": node_id,
            }
            arg_expression = str(arg.get("expression") or "")
            if arg_expression and arg_expression != arg_call:
                arg_node["expression"] = arg_expression
            nodes.append(arg_node)
        main_node: dict = {
            "id": node_id,
            "label": call,
            "kind": "main",
            "group": "可证主干",
            "detail": f"第 {step_no} 步",
            "anchor": anchor,
        }
        if call_expression and call_expression != call:
            main_node["expression"] = call_expression
        nodes.append(main_node)
        edges.append(
            {
                "from": previous,
                "to": node_id,
                "kind": "main",
                "label": "顺序调用",
                "anchor": anchor,
            }
        )
        previous = node_id
    change_rows = [dict(row) for row in (analysis.get("changes") or []) if isinstance(row, Mapping)]
    boundary_lines = [line for _rel, line, _step in main_steps if line > 0] + [
        _row_source_line(site, str(site.get("anchor") or ""), entry_anchor)[1]
        for site in branch_nodes
        if isinstance(site, Mapping)
    ]

    def _branch_changes(site_line: int) -> list[str]:
        if site_line <= 0:
            return []
        later = [line for line in boundary_lines if line > site_line]
        boundary = min(later) if later else site_line + 4
        texts: list[str] = []
        for row in change_rows:
            line = _int(row.get("line"))
            if line < site_line or line >= boundary:
                continue
            target = str(row.get("target") or "").strip()
            operator = str(row.get("operator") or "").strip()
            value = str(row.get("value") or "").strip()
            if not target or not operator:
                continue
            if operator in ("++", "--"):
                text = f"{target}{operator}"
            elif value:
                text = f"{target} {operator} {value}"
            else:
                text = f"{target} {operator}"
            if text not in texts:
                texts.append(text)
        return texts[:2]

    resolved_branches: list[dict] = []
    for index, site in enumerate(branch_nodes, start=1):
        condition = " ".join(str(site.get("condition") or "").split())
        calls = [
            dict(call_row)
            for call_row in (site.get("calls") or [])
            if isinstance(call_row, Mapping) and str(call_row.get("call") or "")
        ]
        first_call = calls[0] if calls else {}
        label = str(first_call.get("call") or condition or "分支")
        # The branch belongs to its condition header when the gated call sits on that
        # line or the next; a call deeper in the body keeps its own call-site anchor.
        cond_anchor = str(site.get("anchor") or "")
        call_anchor = str(first_call.get("anchor") or "")
        if cond_anchor and call_anchor:
            cond_line = _anchor_coord(cond_anchor)[1]
            call_line = _anchor_coord(call_anchor)[1]
            # A call on its own line (the line after the `if`) is cited at the call line:
            # the condition line is the gate, the call line is where the call happens.
            anchor = cond_anchor if call_line == cond_line else call_anchor
        else:
            anchor = cond_anchor or call_anchor
        site_line = _int(site.get("line"))
        entry_guard = bool(first_main_line and site_line and site_line < first_main_line)
        category = _branch_category(entry_guard, site)
        scope = _BRANCH_SCOPES[category]
        local_condition = category == "condition-branch" and not entry_guard and not calls
        if condition:
            detail = f"{scope}：{condition}"
        else:
            detail = scope
        other_calls = [row for row in calls if str(row.get("call") or "") != label]
        if other_calls:
            detail += "；另调用 " + "、".join(
                f"`{row['call']}`（{row.get('anchor') or anchor}）" for row in other_calls
            )
        elif local_condition:
            changes = _branch_changes(site_line)
            if changes:
                detail += "；分支体 " + "、".join(changes)
        elif not calls and not entry_guard:
            detail = f"{scope}（无调用）" + (f"：{condition}" if condition else "")
        resolved_branches.append(
            {
                "index": index,
                "label": label,
                "anchor": anchor,
                "site_line": site_line,
                "entry_guard": entry_guard,
                "category": category,
                "scope": scope,
                "local_condition": local_condition,
                "detail": detail,
            }
        )
    condition_anchors = [
        branch
        for branch in resolved_branches
        if branch["category"] == "condition-branch" and not branch["entry_guard"]
    ]
    for branch in resolved_branches:
        index = branch["index"]
        label = branch["label"]
        anchor = branch["anchor"]
        category = branch["category"]
        scope = branch["scope"]
        detail = branch["detail"]
        site_line = branch["site_line"]
        entry_guard = branch["entry_guard"]
        local_condition = bool(branch.get("local_condition"))
        main_step, next_step, strictly_between = (
            (0, 0, False)
            if entry_guard
            else _branch_main_span(main_steps, anchor, entry_anchor, site_line)
        )
        b_rel, b_line = _anchor_coord(anchor)
        if not b_line and site_line > 0:
            entry_rel, entry_line = _anchor_coord(entry_anchor)
            if entry_line:
                b_rel, b_line = entry_rel, entry_line + site_line
        owner = {}
        if category in ("failure-branch", "panic-branch") and not entry_guard and b_line:
            candidates = []
            for condition_branch in condition_anchors:
                if condition_branch is branch:
                    continue
                c_rel, c_line = _anchor_coord(condition_branch["anchor"])
                if not c_line or (b_rel and c_rel and c_rel != b_rel):
                    continue
                if c_line >= b_line:
                    continue
                crossed = any(
                    c_line < step_line <= b_line
                    and (not b_rel or not step_rel or step_rel == b_rel)
                    and (not c_rel or not step_rel or step_rel == c_rel)
                    for step_rel, step_line, _step_no in main_steps
                )
                if not crossed:
                    candidates.append((c_line, condition_branch))
            if candidates:
                owner = max(candidates, key=lambda item: item[0])[1]
        if owner:
            detail += f"；对应主干条件分支 `{owner['label']}`（{owner['anchor']}）"
        elif main_step and local_condition:
            detail += f"；主干第 {main_step} 步之后执行（不改变主干顺序）"
        elif main_step:
            if category == "condition-branch" and next_step and strictly_between:
                detail += f"；位于主干第 {main_step} 步与第 {next_step} 步之间"
            else:
                detail += f"；对应主干第 {main_step} 步"
        elif local_condition:
            detail += "（不改变主干顺序）"
        node_id = f"call:conditional:{index}:{label}"
        branch_node: dict = {
            "id": node_id,
            "label": label,
            "kind": "conditional",
            "group": scope,
            "category": category,
            "detail": detail,
            "anchor": anchor,
        }
        if main_step and not owner:
            branch_node["main_step"] = main_step
        nodes.append(branch_node)
        edges.append(
            {
                "from": f"call:{entry}",
                "to": node_id,
                "kind": "conditional",
                "label": "条件/失败分支",
                "anchor": anchor,
            }
        )
    loop_calls = [
        dict(row)
        for row in (analysis.get("conditional") or [])
        if isinstance(row, Mapping) and row.get("loop") and str(row.get("call") or "")
    ]
    for index, row in enumerate(loop_calls, start=1):
        call = str(row.get("call") or "")
        anchor = _flow_step_anchor(row, call, chain_anchors, entry_anchor)
        node_id = f"call:loop:{index}:{call}"
        nodes.append(
            {
                "id": node_id,
                "label": call,
                "kind": "loop",
                "group": "循环",
                "detail": "循环内调用",
                "anchor": anchor,
            }
        )
        edges.append(
            {
                "from": f"call:{entry}",
                "to": node_id,
                "kind": "loop",
                "label": "循环内调用",
                "anchor": anchor,
            }
        )
    branch_count = len(branch_nodes)
    branch_counts: dict[str, int] = {}
    for node in nodes:
        if node.get("kind") == "conditional":
            key = str(node.get("category") or "condition-branch")
            branch_counts[key] = branch_counts.get(key, 0) + 1
    return {
        "kind": "flow",
        "title": _tpl("diagram_flow_title", "{entry} 主路径与条件分支", entry=entry),
        "caption": _tpl(
            "diagram_flow_caption",
            "梳理{entry} 主路径与条件分支",
            entry=entry,
        ),
        "nodes": nodes,
        "edges": edges,
        "legend": ["入口节点", "顺序实线为可证主干", "分支线为条件或失败路径"],
        "step_count": step_no,
        "branch_count": branch_count,
        "branch_counts": branch_counts,
        "loop_count": len(loop_calls),
        "path_count": len(edges) if not main_rows and not branch_nodes and not loop_calls else 0,
        "sample_path_count": len([e for e in edges if e.get("kind") == "path"]),
        "evidence": sorted({node["anchor"] for node in nodes if node["anchor"]}),
    }


def _mechanism_plan(item: Mapping) -> dict:
    entry = str(item.get("entry") or "")
    plan = mechanism_dossier.call_plan(str(item.get("entry_body") or ""), limit=MAX_FLOW_CALLS)
    sinks = [
        {"name": str(row.get("name") or ""), "anchor": str(row.get("anchor") or "")}
        for row in (item.get("sinks") or [])
        if isinstance(row, Mapping) and row.get("name")
    ]
    invariants = [
        {"text": str(row.get("text") or ""), "anchor": str(row.get("anchor") or "")}
        for row in (item.get("invariants") or [])
        if isinstance(row, Mapping)
    ]
    failures = [
        {
            "type": str(row.get("type") or row.get("kind") or ""),
            "reason": str(row.get("reason") or row.get("text") or ""),
            "anchor": str(row.get("anchor") or ""),
        }
        for row in (item.get("failures") or [])
        if isinstance(row, Mapping)
    ]
    return {
        "name": entry,
        "title": f"{entry} 机制",
        "entry": entry,
        "entry_anchor": str(item.get("entry_anchor") or ""),
        "path_count": _int(item.get("path_count")),
        "main_calls": list(plan.get("main") or []),
        "conditional_calls": list(plan.get("conditional") or []),
        "state_effects": [row["name"] for row in sinks],
        "state_changes": mechanism_dossier.state_changes(
            str(item.get("entry_body") or ""), limit=32
        ),
        "body_analysis": item.get("body_analysis")
        or mechanism_dossier.analyze_body(
            str(item.get("entry_body") or ""),
            str(item.get("entry_anchor") or ""),
            limit=MAX_FLOW_CALLS * 2,
            change_limit=32,
        ),
        "sinks": sinks,
        "paths": [dict(row) for row in (item.get("paths") or []) if isinstance(row, Mapping)],
        "invariants": invariants,
        "failures": failures,
    }


def _flow_from_core_targets(packages: Mapping[str, Mapping]) -> dict | None:
    """Fallback flow diagram from the chapter's core mechanism body analyses.

    Chapters whose language adapter records no resolved call paths (or only broken
    ones) still have method bodies: a core mechanism target's main/conditional calls
    give a source-anchored entry flow instead of an empty figure.
    """
    if not packages:
        return None
    ordered = sorted(
        packages.items(),
        key=lambda item: (-_int((item[1] or {}).get("lines")), str(item[0])),
    )
    try:
        targets = outline.core_mechanism_targets(ordered, limit=6, excerpt_fn=_method_excerpt)
    except (KeyError, TypeError, ValueError):
        return None
    for target in targets:
        analysis = target.get("body_analysis") or {}
        if not isinstance(analysis, Mapping) or not (
            analysis.get("main") or analysis.get("conditional")
        ):
            continue
        item = {
            "entry": str(target.get("symbol") or target.get("method") or ""),
            "entry_anchor": str(target.get("anchor") or ""),
            "path_count": _int(target.get("paths")),
            "chains": [],
            "paths": [],
            "body_analysis": dict(analysis),
        }
        diagram = _flow_diagram(item)
        if diagram and diagram.get("edges"):
            return diagram
    return None


def _path_key(row: Mapping) -> tuple:
    """Identity of one call path, used to drop the explicit copy of a package row."""
    normal = _normalise_path(row)
    return (
        str(normal.get("entry_rel") or normal.get("entry_file") or ""),
        str(normal.get("entry") or ""),
        str(normal.get("entry_anchor") or ""),
        str(normal.get("sink_rel") or normal.get("sink_file") or ""),
        str(normal.get("sink") or ""),
        str(normal.get("sink_anchor") or ""),
        _int(normal.get("hops")),
    )


def _collect_chapter_facts(
    clean: Mapping[str, Mapping], paths, invariants, failures
) -> tuple[list[dict], list[dict], list[dict]]:
    collected: dict[tuple, dict] = {}
    for row in paths or []:
        if isinstance(row, Mapping):
            item = _normalise_path(row)
            collected.setdefault(_path_key(item), item)
    all_inv, all_fail = list(invariants or []), list(failures or [])
    for name, info in clean.items():
        scope = _scope_files(info)
        for row in info.get("paths") or []:
            if not isinstance(row, Mapping):
                continue
            entry = row.get("entry_rel") or row.get("entry_file") or ""
            if scope is not None and not _in_scope(entry, scope):
                continue
            item = {**_normalise_path(row), "package": name}
            key = _path_key(item)
            if key in collected:
                collected[key].setdefault("package", name)
            else:
                collected[key] = item
        for row in info.get("invariants") or []:
            if isinstance(row, Mapping) and _in_scope(row.get("rel"), scope):
                all_inv.append(dict(row))
        for row in info.get("failures") or []:
            if isinstance(row, Mapping) and _in_scope(row.get("rel"), scope):
                all_fail.append(dict(row))
    return list(collected.values()), all_inv, all_fail


def _data_models(packages: Mapping[str, Mapping]) -> list[dict]:
    """Type field models carried by the chapter's narrative plan."""
    rows: list[dict] = []
    for package, info in sorted(packages.items()):
        if not isinstance(info, Mapping):
            continue
        for unit in chapter_facts.substantive_rows(info):
            if source_model.unit_kind(unit) not in ("type", "unknown"):
                continue
            evidence = source_model.evidence_for_unit(unit, package=str(package))
            fields = [dict(row) for row in (evidence.get("fields") or []) if row.get("name")]
            if not fields:
                continue
            rows.append(
                {
                    "name": str(evidence.get("name") or ""),
                    "package": str(package),
                    "anchor": str(evidence.get("declaration_anchor") or ""),
                    "fields": fields,
                }
            )
    rows.sort(key=lambda row: (-len(row["fields"]), row["package"], row["name"]))
    return rows


def build_narrative_plan(
    packages: Mapping | None,
    *,
    paths: list[dict] | None = None,
    invariants: list[dict] | None = None,
    failures: list[dict] | None = None,
    title: str = "",
    blurb: str = "",
    max_mechanisms: int = MAX_MECHANISMS,
) -> dict:
    """Build one chapter's narrative/diagram plan from facts; never calls a model."""
    clean = {
        str(name): info for name, info in (packages or {}).items() if isinstance(info, Mapping)
    }
    all_paths, all_invariants, all_failures = _collect_chapter_facts(
        clean, paths, invariants, failures
    )
    preferred = {
        str(api)
        for info in clean.values()
        for cls in chapter_facts.unit_rows(info)
        for api in (cls.get("api") or [])
        if str(api)
    }
    mechanisms = mechanism_dossier.build_mechanisms(
        all_paths,
        all_invariants,
        all_failures,
        limit=max(0, _int(max_mechanisms)),
        excerpt_fn=_method_excerpt,
        preferred=preferred,
    )
    mechanism_plans = [_mechanism_plan(item) for item in mechanisms]
    flow = _flow_diagram(mechanisms[0] if mechanisms else None)
    if flow is None or not flow.get("edges"):
        fallback = _flow_from_core_targets(clean)
        if fallback is not None and fallback.get("edges"):
            flow = fallback
    diagrams = [
        diagram
        for diagram in (
            _layers_diagram(clean, all_paths),
            _structure_diagram(clean, all_paths),
            flow,
        )
        if diagram
    ]
    return {
        "title": str(title).strip(),
        "blurb": str(blurb).strip(),
        "packages": sorted(clean),
        "mechanisms": mechanism_plans,
        "data_models": _data_models(clean),
        "diagrams": diagrams,
        "diagram_kinds": [str(diagram["kind"]) for diagram in diagrams],
        "evidence": sorted(
            {anchor for diagram in diagrams for anchor in (diagram.get("evidence") or []) if anchor}
        ),
    }
