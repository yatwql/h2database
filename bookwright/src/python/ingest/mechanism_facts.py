#!/usr/bin/env python3
"""Complete mechanism facts for drafting prompts and deterministic evidence tables.

`mechanism_dossier` discovers mechanisms and splits method bodies into main and
conditional calls; this module turns that analysis into the facts a model needs to
rewrite a mechanism narrative without truncation: state assignments with their full
right-hand side, complete conditions and branches, failure/recovery calls, the ordered
persistence/verification/cleanup steps, declaration coordinates and one set of counts.
Every name comes from the represented source; the verb vocabularies below are generic
ranking/classification hints, never a statement about one repository.
"""

from __future__ import annotations

from collections.abc import Mapping

from ingest import mechanism_dossier

PERSIST_VERBS = frozenset(
    {
        "append",
        "commit",
        "compact",
        "flush",
        "insert",
        "mmap",
        "persist",
        "put",
        "replace",
        "save",
        "spill",
        "store",
        "sync",
        "update",
        "write",
    }
)
VERIFY_VERBS = frozenset(
    {
        "assert",
        "audit",
        "check",
        "checksum",
        "compare",
        "crc",
        "ensure",
        "hash",
        "sum",
        "validate",
        "verify",
    }
)
CLEANUP_VERBS = frozenset(
    {
        "abort",
        "cleanup",
        "clear",
        "close",
        "discard",
        "evict",
        "free",
        "reclaim",
        "release",
        "remove",
        "reset",
        "rollback",
        "truncate",
        "unlock",
    }
)


def _norm_rel(value: object) -> str:
    return str(value or "").replace("\\", "/")


def selected_unit_files(
    pkgs_sorted: list, selectors: list[str] | tuple[str, ...]
) -> set[str] | None:
    """Files of the chapter's selected units when any selector splits a package by unit."""
    if not any("@" in str(selector) for selector in selectors):
        return None
    wanted: dict[str, set[str]] = {}
    whole: set[str] = set()
    for selector in selectors or []:
        text = str(selector)
        if "@" in text:
            pkg_name, unit_name = text.split("@", 1)
            if pkg_name and unit_name:
                wanted.setdefault(pkg_name, set()).add(unit_name)
        elif text:
            whole.add(text)
    files: set[str] = set()
    for pkg, info in pkgs_sorted or []:
        name_text = str(pkg)
        names = wanted.get(name_text)
        keep_all = name_text in whole or (names is None and name_text not in wanted)
        for key in ("key_classes", "unit_surface", "api_surface"):
            for unit in info.get(key) or []:
                if not isinstance(unit, Mapping):
                    continue
                name = str(unit.get("name") or "")
                if not keep_all and names is not None and name not in names:
                    continue
                rel = _norm_rel(unit.get("rel") or unit.get("file"))
                if rel:
                    files.update((rel, rel.rsplit("/", 1)[-1]))
        if keep_all:
            for rel in info.get("selected_files") or []:
                rel_text = _norm_rel(rel)
                if rel_text:
                    files.update((rel_text, rel_text.rsplit("/", 1)[-1]))
            for rel in info.get("file_lines") or {}:
                rel_text = _norm_rel(rel)
                if rel_text:
                    files.update((rel_text, rel_text.rsplit("/", 1)[-1]))
    return files or None


def _int(value: object, default: int = 0) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return default


def _clean(value: object) -> str:
    return " ".join(str(value or "").split())


def _anchor_of(row: Mapping, fallback: str = "") -> str:
    return _clean(row.get("anchor") or fallback)


def _verb_kind(call: object) -> str:
    parts = set(mechanism_dossier.mechanism_name_parts(call))
    if parts & PERSIST_VERBS:
        return "持久化"
    if parts & VERIFY_VERBS:
        return "校验"
    if parts & CLEANUP_VERBS:
        return "清理"
    return "主干"


def _analysis(item: Mapping) -> dict:
    cached = item.get("body_analysis")
    if isinstance(cached, Mapping) and cached:
        return dict(cached)
    body = str(item.get("entry_body") or "")
    anchor = str(item.get("entry_anchor") or "")
    if body:
        return mechanism_dossier.analyze_body(body, anchor, limit=10)
    return {}


def _short_name(label: str) -> str:
    return label.rsplit(".", 1)[-1].lower()


def _mechanism_rows(evidence: Mapping) -> list[tuple[str, dict]]:
    rows: list[tuple[str, dict]] = []
    anchors: set[str] = set()
    names: set[str] = set()
    for item in evidence.get("mechanisms") or []:
        if isinstance(item, Mapping):
            label = str(item.get("entry") or "")
            rows.append((label, dict(item)))
            anchor = _clean(item.get("entry_anchor") or item.get("anchor"))
            if anchor:
                anchors.add(anchor)
            if label:
                names.add(_short_name(label))
    for item in evidence.get("core_mechanisms") or []:
        if isinstance(item, Mapping):
            label = str(item.get("symbol") or item.get("method") or "")
            anchor = _clean(item.get("anchor") or item.get("entry_anchor"))
            if not label:
                continue
            if (anchor and anchor in anchors) or _short_name(label) in names:
                continue
            rows.append((label, dict(item)))
            names.add(_short_name(label))
            if anchor:
                anchors.add(anchor)
    return rows


def _change_rows(analysis: Mapping) -> list[Mapping]:
    rows = [row for row in analysis.get("changes") or [] if isinstance(row, Mapping)]
    assigned = {
        (_clean(row.get("target")), _int(row.get("line")))
        for row in rows
        if not _clean(row.get("operator")).endswith("()")
    }
    return [
        row
        for row in rows
        if not (
            _clean(row.get("operator")).endswith("()")
            and (_clean(row.get("target")), _int(row.get("line"))) in assigned
        )
    ]


def _changes(label: str, analysis: Mapping) -> list[str]:
    out: list[str] = []
    for row in _change_rows(analysis):
        target = _clean(row.get("target"))
        operator = _clean(row.get("operator"))
        value = _clean(row.get("value"))
        if not target or not operator:
            continue
        assignment = f"{target} {operator}" + (f" {value}" if value else "")
        anchor = _anchor_of(row)
        out.append(f"{label}: `{assignment}`" + (f"（{anchor}）" if anchor else ""))
    return out


def _branch_lines(label: str, analysis: Mapping) -> list[str]:
    out: list[str] = []
    for row in analysis.get("conditions") or []:
        if not isinstance(row, Mapping):
            continue
        condition = _clean(row.get("condition"))
        if not condition:
            continue
        anchor = _anchor_of(row)
        out.append(f"{label}: 条件 `{condition}`" + (f"（{anchor}）" if anchor else ""))
    for row in analysis.get("conditional") or []:
        if not isinstance(row, Mapping):
            continue
        call = _clean(row.get("call"))
        if not call:
            continue
        condition = _clean(row.get("condition"))
        anchor = _anchor_of(row)
        prefix = f"条件 `{condition}` 成立时调用 `{call}`" if condition else f"分支调用 `{call}`"
        out.append(f"{label}: {prefix}" + (f"（{anchor}）" if anchor else ""))
    return out


def _failure_lines(label: str, analysis: Mapping) -> list[str]:
    out: list[str] = []
    for row in analysis.get("errors") or []:
        if not isinstance(row, Mapping):
            continue
        text = _clean(row.get("text"))
        if text:
            anchor = _anchor_of(row)
            out.append(f"{label}: 失败返回 `{text}`" + (f"（{anchor}）" if anchor else ""))
    return out


def _evidence_failure_lines(evidence: Mapping) -> list[str]:
    out: list[str] = []
    for row in evidence.get("failures") or []:
        if not isinstance(row, Mapping):
            continue
        reason = _clean(row.get("reason") or row.get("text") or row.get("type"))
        anchor = _clean(row.get("anchor") or "")
        if reason:
            out.append(f"失败入口: {reason}" + (f"（{anchor}）" if anchor else ""))
    return out


def _recovery_lines(label: str, analysis: Mapping) -> list[str]:
    out: list[str] = []
    for row in analysis.get("conditional") or []:
        if not isinstance(row, Mapping):
            continue
        call = _clean(row.get("call"))
        if not call or not (set(mechanism_dossier.mechanism_name_parts(call)) & CLEANUP_VERBS):
            continue
        condition = _clean(row.get("condition"))
        anchor = _anchor_of(row)
        prefix = f"条件 `{condition}` 下调用 `{call}`" if condition else f"分支调用 `{call}`"
        out.append(f"{label}: 恢复/清理 {prefix}" + (f"（{anchor}）" if anchor else ""))
    return out


def _ordered_steps(analysis: Mapping) -> list[str]:
    events: list[tuple[int, int, str]] = []
    for row in analysis.get("main") or []:
        if not isinstance(row, Mapping):
            continue
        call = _clean(row.get("call"))
        if not call:
            continue
        anchor = _anchor_of(row)
        line = _int(row.get("line"))
        events.append(
            (
                line,
                0,
                f"[{_verb_kind(call)}] `{call}`" + (f"（{anchor}）" if anchor else ""),
            )
        )
    for row in _change_rows(analysis):
        target = _clean(row.get("target"))
        operator = _clean(row.get("operator"))
        value = _clean(row.get("value"))
        if not target or not operator:
            continue
        anchor = _anchor_of(row)
        line = _int(row.get("line"))
        assignment = f"{target} {operator}" + (f" {value}" if value else "")
        events.append(
            (
                line,
                1,
                f"[状态写入] `{assignment}`" + (f"（{anchor}）" if anchor else ""),
            )
        )
    events.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in events]


def _declarations(evidence: Mapping) -> list[str]:
    out: list[str] = []
    for unit in evidence.get("units") or []:
        if not isinstance(unit, Mapping):
            continue
        name = _clean(unit.get("name"))
        anchor = _clean(unit.get("declaration_anchor") or unit.get("anchor"))
        package = _clean(unit.get("package"))
        if name and anchor:
            label = f"`{name}`（`{package}`）" if package else f"`{name}`"
            out.append(f"{label} 声明于 `{anchor}`")
    for item in evidence.get("mechanisms") or []:
        if not isinstance(item, Mapping):
            continue
        entry = _clean(item.get("entry"))
        anchor = _clean(item.get("entry_anchor"))
        if entry and anchor:
            out.append(f"机制入口 `{entry}` 声明于 `{anchor}`")
    for item in evidence.get("core_mechanisms") or []:
        if not isinstance(item, Mapping):
            continue
        symbol = _clean(item.get("symbol") or item.get("method"))
        anchor = _clean(item.get("anchor"))
        if symbol and anchor:
            out.append(f"核心机制 `{symbol}` 声明于 `{anchor}`")
    seen: set[str] = set()
    unique: list[str] = []
    for row in out:
        if row not in seen:
            seen.add(row)
            unique.append(row)
    return unique


def counts(evidence: Mapping) -> dict[str, int]:
    """The single source of chapter counts shared by prompts, tables and contracts."""
    deps = evidence.get("dependency_counts") or {}
    return {
        "packages": len(evidence.get("packages") or []),
        "units": len(evidence.get("units") or []),
        "paths": _int(evidence.get("path_count"), len(evidence.get("paths") or [])),
        "mechanisms": _int(evidence.get("mechanism_count"), len(evidence.get("mechanisms") or [])),
        "invariants": _int(evidence.get("invariant_count"), len(evidence.get("invariants") or [])),
        "failures": _int(evidence.get("failure_count"), len(evidence.get("failures") or [])),
        "dependencies": _int(deps.get("total"), 0),
        "dependencies_internal": _int(deps.get("internal"), 0),
        "dependencies_external": _int(deps.get("external"), 0),
        "inbound_paths": len(evidence.get("inbound_paths") or []),
    }


def counts_text(evidence: Mapping) -> str:
    return "；".join(f"{key}={value}" for key, value in counts(evidence).items())


def _analysis_facts(evidence: Mapping) -> list[str]:
    kinds: list[str] = []
    for _label, item in _mechanism_rows(evidence):
        analysis = _analysis(item)
        has_body_facts = bool(
            analysis.get("changes")
            or analysis.get("conditional")
            or analysis.get("conditions")
            or analysis.get("main")
            or analysis.get("errors")
        )
        if not has_body_facts:
            continue
        for row in analysis.get("changes") or []:
            if isinstance(row, Mapping) and row.get("target"):
                kinds.append("state")
        if analysis.get("conditional") or analysis.get("conditions"):
            kinds.append("branch")
        if analysis.get("errors"):
            kinds.append("failure")
        if any(
            isinstance(row, Mapping)
            and set(mechanism_dossier.mechanism_name_parts(row.get("call") or "")) & CLEANUP_VERBS
            for row in analysis.get("conditional") or []
        ):
            kinds.append("recovery")
        if analysis.get("main"):
            kinds.append("order")
    return kinds


def required_facts(evidence: Mapping) -> list[str]:
    """Key mechanism tokens a drafted mechanism narrative must carry.

    Only generated when at least one mechanism carries body-level facts; chapters with
    path/unit facts alone keep the existing citation contract and need no extra tokens.
    """
    if not _analysis_facts(evidence):
        return []
    rows = [
        (str(item.get("entry") or ""), dict(item))
        for item in (evidence.get("mechanisms") or [])
        if isinstance(item, Mapping)
    ] or _mechanism_rows(evidence)
    required: list[str] = []
    for label, item in rows[:2]:
        analysis = _analysis(item)
        if not analysis:
            continue
        if label and label not in required:
            required.append(label)
        anchor = _clean(item.get("entry_anchor") or item.get("anchor"))
        if anchor and anchor not in required:
            required.append(anchor)
        for row in _change_rows(analysis):
            target = _clean(row.get("target"))
            if target and target not in required:
                required.append(target)
        for row in analysis.get("conditional") or []:
            if isinstance(row, Mapping) and (
                set(mechanism_dossier.mechanism_name_parts(row.get("call") or ""))
                & (CLEANUP_VERBS | VERIFY_VERBS | PERSIST_VERBS)
            ):
                call = _clean(row.get("call"))
                if call and call not in required:
                    required.append(call)
    return required[:12]


def facts(evidence: Mapping) -> dict[str, str]:
    """Prompt-fact strings for the mechanism tasks and deterministic evidence blocks."""
    state: list[str] = []
    branches: list[str] = []
    failures: list[str] = []
    recovery: list[str] = []
    order: list[str] = []
    for label, item in _mechanism_rows(evidence):
        analysis = _analysis(item)
        state.extend(_changes(label, analysis))
        branches.extend(_branch_lines(label, analysis))
        failures.extend(_failure_lines(label, analysis))
        recovery.extend(_recovery_lines(label, analysis))
        steps = _ordered_steps(analysis)
        if steps:
            order.append(f"{label}: " + " → ".join(steps))
    failures.extend(_evidence_failure_lines(evidence))
    declarations = _declarations(evidence)
    inbound = [
        f"`{row.get('entry')}`（`{row.get('entry_anchor')}`）→ `{row.get('sink')}`"
        f"（`{row.get('sink_anchor')}`，{_int(row.get('hops'))} 跳，跨单元被调）"
        for row in evidence.get("inbound_paths") or []
        if isinstance(row, Mapping)
    ]
    return {
        "state_changes": "；".join(state) or "无",
        "branches": "；".join(branches) or "无",
        "failure_recovery": "；".join([*failures, *recovery]) or "无",
        "persistence_order": "；".join(order) or "无",
        "declarations": "；".join(declarations) or "无",
        "counts": counts_text(evidence),
        "required_facts": "、".join(required_facts(evidence)),
        "inbound": "；".join(inbound) or "无",
    }


def core_evidence_lines(evidence: Mapping) -> list[str]:
    """Fact-table bullets for the core mechanism evidence appendix (no step narrative)."""
    lines: list[str] = []
    for label, item in _mechanism_rows(evidence):
        analysis = _analysis(item)
        anchor = _clean(item.get("entry_anchor") or item.get("anchor"))
        header = f"- `{label}`（`{anchor}`）" if anchor else f"- `{label}`"
        bits: list[str] = []
        changes = _changes(label, analysis)
        if changes:
            bits.append("状态变化：" + "；".join(changes))
        branches = _branch_lines(label, analysis)
        if branches:
            bits.append("条件分支：" + "；".join(branches))
        failures = _failure_lines(label, analysis)
        if failures:
            bits.append("失败路径：" + "；".join(failures))
        recovery = _recovery_lines(label, analysis)
        if recovery:
            bits.append("恢复/清理：" + "；".join(recovery))
        steps = _ordered_steps(analysis)
        if steps:
            bits.append("源码顺序：" + " → ".join(steps))
        if bits:
            lines.append(header + " " + "。".join(bits) + "。")
    return lines
