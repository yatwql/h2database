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

import re
from collections.abc import Mapping, Sequence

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


IMPLEMENTATION_CLEANUP_VERBS = CLEANUP_VERBS - frozenset({"free", "remove"})


def _step_kind(call: object) -> str:
    """Kind for a main-sequence call: resource release inside the algorithm is a step."""
    parts = set(mechanism_dossier.mechanism_name_parts(call))
    if parts & PERSIST_VERBS:
        return "持久化"
    if parts & VERIFY_VERBS:
        return "校验"
    if parts & IMPLEMENTATION_CLEANUP_VERBS:
        return "清理"
    return "主干"


def _analysis(item: Mapping) -> dict:
    cached = item.get("body_analysis")
    if isinstance(cached, Mapping) and cached:
        return dict(cached)
    body = str(item.get("entry_body") or "")
    anchor = str(item.get("entry_anchor") or "")
    if body:
        return mechanism_dossier.analyze_body(body, anchor, limit=10, change_limit=32)
    return {}


def _call_label(row: Mapping) -> str:
    """Callee in code style plus its argument text when the source call carries arguments."""
    call = _clean(row.get("call"))
    if not call:
        return ""
    expression = _clean(row.get("expression"))
    if expression.startswith(call):
        suffix = expression[len(call) :].strip()
        if suffix.startswith("(") and suffix.endswith(")") and suffix != "()":
            return f"`{call}`{suffix}"
    return f"`{call}`"


def _mechanism_rows(evidence: Mapping) -> list[tuple[str, dict]]:
    """Mechanism rows for the fact table: dossiers first, then core mechanisms.

    A core mechanism repeats a dossier row only when it is the same declaration
    (same anchor) or the same fully qualified symbol. Matching on the bare method
    name dropped distinct methods such as `Main.Run` when one dossier was labelled
    `Run`, removing their branch rows while their cost lines stayed in prose.
    """
    rows: list[tuple[str, dict]] = []
    anchors: set[str] = set()
    labels: set[str] = set()
    for item in evidence.get("mechanisms") or []:
        if isinstance(item, Mapping):
            label = str(item.get("entry") or "")
            rows.append((label, dict(item)))
            anchor = _clean(item.get("entry_anchor") or item.get("anchor"))
            if anchor:
                anchors.add(anchor)
            if label:
                labels.add(label)
    for item in evidence.get("core_mechanisms") or []:
        if isinstance(item, Mapping):
            label = str(item.get("symbol") or item.get("method") or "")
            anchor = _clean(item.get("anchor") or item.get("entry_anchor"))
            if not label:
                continue
            if label in labels or (anchor and anchor in anchors):
                continue
            rows.append((label, dict(item)))
            labels.add(label)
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
    omitted = _int(analysis.get("changes_omitted"))
    total = _int(analysis.get("changes_total"), len(out))
    if omitted > 0 and out:
        out.append(f"{label}: 另有 {omitted} 项状态写入未列出（共 {total} 项）")
    return out


def branch_count(analysis: Mapping) -> int:
    """Distinct condition branch sites; callback/nested calls without a condition are not branches."""
    sites, _nested = mechanism_dossier.branch_sites(analysis)
    return len(sites)


def _branch_lines(label: str, analysis: Mapping) -> list[str]:
    sites, nested = mechanism_dossier.branch_sites(analysis)
    out: list[str] = []
    for row in sites:
        condition = _clean(row.get("condition"))
        anchor = _anchor_of(row)
        line = f"{label}: 条件 `{condition}`"
        if anchor:
            line += f"（{anchor}）"
        details = []
        for call_row in row.get("calls") or []:
            if not isinstance(call_row, Mapping):
                continue
            call = _clean(call_row.get("call"))
            if not call:
                continue
            call_anchor = _anchor_of(call_row)
            details.append(_call_label(call_row) + (f"（{call_anchor}）" if call_anchor else ""))
        if details:
            line += "；成立时调用 " + "、".join(details)
        out.append(line)
    for row in nested:
        call = _clean(row.get("call"))
        if not call:
            continue
        anchor = _anchor_of(row)
        out.append(f"{label}: 嵌套块内调用 `{call}`" + (f"（{anchor}）" if anchor else ""))
    return out


def _failure_lines(label: str, analysis: Mapping) -> list[str]:
    out: list[str] = []
    for row in analysis.get("errors") or []:
        if not isinstance(row, Mapping):
            continue
        text = _clean(row.get("text"))
        if text:
            anchor = _anchor_of(row)
            kind = "断言" if text.lstrip().lower().startswith(("_assert", "assert")) else "失败返回"
            out.append(f"{label}: {kind} `{text}`" + (f"（{anchor}）" if anchor else ""))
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
    seen: set[tuple[str, str]] = set()
    recovery_anchors = {
        str(entry.get("anchor") or "")
        for row in analysis.get("errors") or []
        if isinstance(row, Mapping)
        for entry in row.get("recovery") or []
        if isinstance(entry, Mapping) and str(entry.get("anchor") or "")
    }
    for row in analysis.get("conditional") or []:
        if not isinstance(row, Mapping) or row.get("loop"):
            continue
        call = _clean(row.get("call"))
        if not call or not (set(mechanism_dossier.mechanism_name_parts(call)) & CLEANUP_VERBS):
            continue
        anchor = _anchor_of(row)
        if anchor in recovery_anchors:
            # A failure row carries the nested condition that actually gates this call;
            # the conditional row only knows the surrounding outer condition.
            continue
        condition = _clean(row.get("condition"))
        if (call, anchor) in seen:
            continue
        seen.add((call, anchor))
        call_text = _call_label(row)
        prefix = f"条件 `{condition}` 下调用 {call_text}" if condition else f"分支调用 {call_text}"
        out.append(f"{label}: 恢复/清理 {prefix}" + (f"（{anchor}）" if anchor else ""))
    for row in analysis.get("errors") or []:
        if not isinstance(row, Mapping):
            continue
        condition = _clean(row.get("condition"))
        for recovery in row.get("recovery") or []:
            if not isinstance(recovery, Mapping):
                continue
            call = _clean(recovery.get("call"))
            if not call or not (set(mechanism_dossier.mechanism_name_parts(call)) & CLEANUP_VERBS):
                continue
            anchor = _clean(recovery.get("anchor")) or _anchor_of(row)
            if (call, anchor) in seen:
                continue
            seen.add((call, anchor))
            call_text = _call_label(recovery)
            prefix = (
                f"条件 `{condition}` 下调用 {call_text}"
                if condition
                else f"失败分支调用 {call_text}"
            )
            out.append(f"{label}: 恢复/清理 {prefix}" + (f"（{anchor}）" if anchor else ""))
    return out


def _loop_lines(label: str, analysis: Mapping) -> list[str]:
    out: list[str] = []
    for row in analysis.get("loops") or []:
        if not isinstance(row, Mapping):
            continue
        text = _clean(row.get("condition") or row.get("text"))
        if not text:
            continue
        anchor = _anchor_of(row)
        out.append(f"{label}: 循环 `{text}`" + (f"（{anchor}）" if anchor else ""))
    return out


def _ordered_steps(analysis: Mapping) -> list[str]:
    events: list[tuple[int, int, int, str]] = []
    for order, row in enumerate(analysis.get("main") or []):
        if not isinstance(row, Mapping):
            continue
        call = _clean(row.get("call"))
        if not call:
            continue
        anchor = _anchor_of(row)
        line = _int(row.get("line"))
        if row.get("argument"):
            kind = "实参求值"
            priority = 0
        else:
            kind = _step_kind(call)
            priority = 1
        events.append(
            (
                line,
                priority,
                order,
                f"[{kind}] {_call_label(row)}" + (f"（{anchor}）" if anchor else ""),
            )
        )
    for order, row in enumerate(_change_rows(analysis)):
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
                2,
                order,
                f"[状态写入] `{assignment}`" + (f"（{anchor}）" if anchor else ""),
            )
        )
    events.sort(key=lambda item: (item[0], item[1], item[2]))
    return [item[3] for item in events]


def _normalise_fields(model: Mapping, fallback_anchor: str = "") -> list[dict]:
    rows: list[dict] = []
    for raw in model.get("fields") or []:
        if not isinstance(raw, Mapping):
            continue
        name = _clean(raw.get("name"))
        if not name:
            continue
        rows.append(
            {
                "name": name,
                "type": _clean(raw.get("type")),
                "comment": _clean(raw.get("comment")),
                "anchor": _clean(raw.get("anchor") or fallback_anchor),
            }
        )
    return rows


def data_model_rows(evidence: Mapping) -> list[dict]:
    """Type field models with field names, types, comments and declaration coordinates."""
    raw_models = evidence.get("data_models")
    candidates: list[Mapping] = []
    if isinstance(raw_models, list):
        candidates.extend(item for item in raw_models if isinstance(item, Mapping))
    if not candidates:
        candidates.extend(
            item
            for item in (evidence.get("units") or [])
            if isinstance(item, Mapping) and item.get("fields")
        )
    rows: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for model in candidates:
        name = _clean(model.get("name"))
        anchor = _clean(model.get("declaration_anchor") or model.get("anchor"))
        fields = _normalise_fields(model)
        if not name or not fields:
            continue
        key = (name, anchor)
        if key in seen:
            continue
        seen.add(key)
        rows.append(
            {
                "name": name,
                "package": _clean(model.get("package")),
                "anchor": anchor,
                "fields": fields,
            }
        )
    return rows


def field_type_counts(fields: Sequence[Mapping]) -> list[tuple[str, int]]:
    """Declared field types with their field counts, ordered by count then type."""
    counts: dict[str, int] = {}
    for field in fields:
        if not isinstance(field, Mapping):
            continue
        type_name = _clean(field.get("type")) or "未标注类型"
        counts[type_name] = counts.get(type_name, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def data_model_lines(evidence: Mapping) -> list[str]:
    """One compact fact string per type field model, including field coordinates."""
    out: list[str] = []
    for model in data_model_rows(evidence):
        parts: list[str] = []
        for field in model["fields"]:
            label = f"`{field['name']}`"
            if field["type"]:
                label += f": {field['type']}"
            details = [field["anchor"]] if field["anchor"] else []
            if field["comment"]:
                details.append(field["comment"])
            if details:
                label += "（" + "，".join(details) + "）"
            parts.append(label)
        type_counts = field_type_counts(model["fields"])
        if len(type_counts) > 1:
            parts.append(
                "类型分布 "
                + "、".join(f"{type_name} {count} 项" for type_name, count in type_counts)
            )
        head = f"`{model['name']}`"
        if model["anchor"]:
            head += f"（`{model['anchor']}`）"
        out.append(head + " 字段：" + "；".join(parts))
    return out


def _signature(item: Mapping) -> str:
    analysis = _analysis(item)
    return _clean(analysis.get("signature"))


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
            signature = _signature(item)
            suffix = f"：`{signature}`" if signature else ""
            out.append(f"机制入口 `{entry}` 声明于 `{anchor}`{suffix}")
    for item in evidence.get("core_mechanisms") or []:
        if not isinstance(item, Mapping):
            continue
        symbol = _clean(item.get("symbol") or item.get("method"))
        anchor = _clean(item.get("anchor"))
        if symbol and anchor:
            signature = _signature(item)
            suffix = f"：`{signature}`" if signature else ""
            out.append(f"核心机制 `{symbol}` 声明于 `{anchor}`{suffix}")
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


def inbound_call_site(row: Mapping) -> str:
    """The call-site coordinate of an inbound path's last resolved step."""
    steps = [step for step in row.get("steps") or [] if isinstance(step, Mapping)]
    for step in reversed(steps):
        anchor = _clean(step.get("anchor") or step.get("call_anchor"))
        if anchor and ":" in anchor:
            return anchor
    return ""


def _inbound_fact(row: Mapping) -> str:
    site = inbound_call_site(row)
    where = f"，调用点 `{site}`" if site else ""
    return (
        f"`{row.get('entry')}`（`{row.get('entry_anchor')}`）→ `{row.get('sink')}`"
        f"（`{row.get('sink_anchor')}`{where}，{_int(row.get('hops'))} 跳，跨单元被调）"
    )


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
    declarations = [*_declarations(evidence), *data_model_lines(evidence)]
    inbound = [
        _inbound_fact(row)
        for row in evidence.get("inbound_paths") or []
        if isinstance(row, Mapping)
    ]
    payload = {
        "state_changes": "；".join(state) or "无",
        "branches": "；".join(branches) or "无",
        "failure_recovery": "；".join([*failures, *recovery]) or "无",
        "persistence_order": "；".join(order) or "无",
        "declarations": "；".join(declarations) or "无",
        "data_models": "；".join(data_model_lines(evidence)) or "无",
        "counts": counts_text(evidence),
        "inbound": "；".join(inbound) or "无",
    }
    corpus = "\n".join(
        [
            *payload.values(),
            "、".join(str(item) for item in (evidence.get("symbols") or [])),
            "、".join(str(item) for item in (evidence.get("anchors") or [])),
        ]
    )
    aligned = [token for token in required_facts(evidence) if token in corpus]
    payload["required_facts"] = "、".join(aligned)
    return payload


_COORD_TAIL_RE = re.compile(r"（([^（）]*:\d+)）$")


def _merge_same_action(items: list[str]) -> list[str]:
    """Collapse repeats of one action at several coordinates into one item.

    `失败返回 return err（tx.go:165）` repeated at six lines becomes one row listing six
    coordinates, so a fact table stays a summary instead of a line-by-line dump.
    """
    order: list[str] = []
    anchors: dict[str, list[str]] = {}
    for item in items:
        match = _COORD_TAIL_RE.search(item)
        base = item[: match.start()] if match else item
        if base not in anchors:
            anchors[base] = []
            order.append(base)
        if match:
            anchors[base].append(match.group(1))
    out: list[str] = []
    for base in order:
        coords = list(dict.fromkeys(anchors[base]))
        if coords:
            out.append(f"{base}（{'、'.join(coords)}）")
        else:
            out.append(base)
    return out


_FACT_LINE_BREAK = "<br>"
_RECOVERY_PREFIX_RE = re.compile(r"^条件 `([^`]*)` 下调用")


def _table_item(label: str, kind: str, text: str) -> str:
    """One fact line for a table cell without the row's repeated label or kind."""
    prefix = f"{label}: "
    if prefix and text.startswith(prefix):
        text = text[len(prefix) :]
    if kind == "循环" and text.startswith("循环 "):
        text = text[len("循环 ") :]
    if kind == "恢复/清理" and text.startswith("恢复/清理 "):
        text = text[len("恢复/清理 ") :]
    return text


def _recovery_table_item(text: str) -> str:
    """Recovery line for a merged cell without the branch-counting `条件 ` syntax.

    `chapter_defects.branch_count_mismatches` counts every "条件 `" in a cell that
    also holds a 条件分支 block, so recovery conditions use their own wording.
    """
    text = _RECOVERY_PREFIX_RE.sub(r"当 `\1` 成立时，调用", text)
    return re.sub(r"分支调用(?= `)", "分支内调用", text)


def _section_lines(label: str, kind: str, values: list[str]) -> list[str]:
    items: list[str] = []
    for value in values:
        text = _table_item(label, kind, value)
        if kind == "恢复/清理":
            text = _recovery_table_item(text)
        if text:
            items.append(text)
    return list(dict.fromkeys(items))


def _mechanism_fact_cell(label: str, analysis: Mapping) -> tuple[str, str] | None:
    """First kind and cell detail; each fact entry sits on its own `<br>` line."""
    sections = (
        ("条件分支", _branch_lines(label, analysis)),
        ("循环", _loop_lines(label, analysis)),
        ("失败路径", _failure_lines(label, analysis)),
        ("恢复/清理", _recovery_lines(label, analysis)),
        ("源码顺序", _ordered_steps(analysis)),
    )
    blocks: list[tuple[str, str]] = []
    for kind, values in sections:
        if kind not in ("源码顺序", "条件分支"):
            # Conditions are counted per occurrence by chapter_defects; merging repeats
            # of one condition would make the cell disagree with the cost line's total.
            values = _merge_same_action(values)
        items = _section_lines(label, kind, values)
        if not items:
            continue
        if kind == "源码顺序":
            body = f" →{_FACT_LINE_BREAK}".join(items)
        else:
            body = _FACT_LINE_BREAK.join(f"{item}；" for item in items)
        blocks.append((kind, body))
    if not blocks:
        return None
    first_kind, first_body = blocks[0]
    detail = _FACT_LINE_BREAK + first_body
    for kind, body in blocks[1:]:
        detail += _FACT_LINE_BREAK + f"{kind}：{_FACT_LINE_BREAK}{body}"
    return first_kind, detail


def core_evidence_rows(evidence: Mapping) -> list[tuple[str, str, str, str]]:
    """(mechanism, anchor, first fact kind, detailed cell) rows, one per mechanism.

    Keeping one row per mechanism avoids splitting a mechanism across table chunks
    (which repeats the table header) and every long cell breaks each entry onto its
    own Markdown line.
    """
    rows: list[tuple[str, str, str, str]] = []
    for label, item in _mechanism_rows(evidence):
        analysis = _analysis(item)
        anchor = _clean(item.get("entry_anchor") or item.get("anchor"))
        cell = _mechanism_fact_cell(label, analysis)
        if cell is None:
            continue
        kind, detail = cell
        rows.append((label, anchor, kind, detail))
    return rows


def core_evidence_lines(evidence: Mapping) -> list[str]:
    """Fact-table bullets for the core mechanism evidence appendix (no step narrative)."""
    grouped: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for label, anchor, kind, detail in core_evidence_rows(evidence):
        grouped.setdefault((label, anchor), []).append((kind, detail))
    lines: list[str] = []
    for (label, anchor), sections in grouped.items():
        header = f"- `{label}`（`{anchor}`）" if anchor else f"- `{label}`"
        bits = [f"{kind}：{detail}" for kind, detail in sections]
        lines.append(header + " " + "。".join(bits) + "。")
    return lines
