#!/usr/bin/env python3
"""Causal sentences for deterministic mechanism and design narratives.

Every sentence is derived from a fact already recorded in a mechanism dossier: the
recovery calls in a failure branch, or an invariant attached to the same source files.
The goal is to say why a step exists and what it protects, never to invent a reason the
source does not show.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from ingest import mechanism_dossier

UNDO_CALL_RE = re.compile(r"(?:^|[._])(?:rollback|restore|revert|undo)", re.IGNORECASE)
PRECONDITION_RE = re.compile(
    r"(?:\b(?:before|prior to|prerequisite|requires?|required|only if|only when|unless|"
    r"must first|in order to)\b|之前|以前|前提|仅在|除非|需要先|先.{0,8}再)",
    re.IGNORECASE,
)


def _is_undo_call(name: str) -> bool:
    return bool(UNDO_CALL_RE.search(str(name or "")))


def _states_precondition(text: str) -> bool:
    return bool(PRECONDITION_RE.search(str(text or "")))


def _analysis(item: Mapping) -> dict:
    analysis = item.get("body_analysis")
    if isinstance(analysis, Mapping) and analysis:
        return dict(analysis)
    anchor = str(item.get("entry_anchor") or item.get("entry") or "")
    return mechanism_dossier.analyze_body(
        str(item.get("entry_body") or ""), anchor, limit=10, change_limit=32
    )


def failure_motivation(item: Mapping) -> str:
    """Why a failure branch cleans up before returning, from its recovery calls."""
    rows = [
        row
        for row in (_analysis(item).get("errors") or [])
        if isinstance(row, Mapping) and row.get("recovery")
    ]
    if not rows:
        return ""
    calls: list[str] = []
    for row in rows:
        for entry in row.get("recovery") or []:
            name = str(entry.get("call") or "") if isinstance(entry, Mapping) else str(entry or "")
            if name and name not in calls:
                calls.append(name)
    if not calls:
        return ""
    anchor = _recovery_anchor(rows[0])
    where = f"失败分支 `{anchor}`" if anchor else "失败分支"
    scope = f"（共 {len(rows)} 处）" if len(rows) > 1 else ""
    shown = "、".join(f"`{name}`" for name in calls[:3])
    return f"{where}{scope}在返回前调用 {shown}，先撤销本步写入的状态再返回错误，避免半完成状态残留"


def _rows(analysis: Mapping, key: str) -> list[Mapping]:
    return [row for row in (analysis.get(key) or []) if isinstance(row, Mapping)]


def _condition_anchor(row: Mapping) -> str:
    return str(row.get("condition_anchor") or "")


def _recovery_anchor(row: Mapping) -> str:
    recovery = row.get("recovery") or []
    if isinstance(recovery, Sequence):
        for entry in recovery:
            if isinstance(entry, Mapping) and str(entry.get("anchor") or ""):
                return str(entry["anchor"])
    return ""


def _anchors(rows: Sequence[Mapping], limit: int = 2, *, key: str = "anchor") -> str:
    values: list[str] = []
    for row in rows:
        if key == "condition":
            value = _condition_anchor(row) or str(row.get("anchor") or "")
        elif key == "recovery":
            value = _recovery_anchor(row) or str(row.get("anchor") or "")
        else:
            value = str(row.get("anchor") or "")
        if value:
            values.append(value)
    unique = list(dict.fromkeys(values))
    return "、".join(f"`{value}`" for value in unique[:limit])


def _assert_rows(analysis: Mapping) -> list[Mapping]:
    return [
        row
        for row in _rows(analysis, "errors")
        if str(row.get("text") or "").lstrip().lower().startswith(("_assert", "assert"))
        or "assert" in str(row.get("kind") or row.get("type") or "").lower()
    ]


def _assert_text(rows: Sequence[Mapping], limit: int = 2) -> str:
    parts: list[str] = []
    for row in rows:
        text = " ".join(str(row.get("text") or "").split())
        if not text:
            continue
        anchor = str(row.get("anchor") or "")
        item = f"`{text}`" + (f"（`{anchor}`）" if anchor else "")
        if item not in parts:
            parts.append(item)
    return "、".join(parts[:limit])


def _main_phase_rows(analysis: Mapping) -> list[Mapping]:
    """The single source of main-path phase rows (argument evaluations excluded)."""
    return [
        row
        for row in _rows(analysis, "main")
        if str(row.get("call") or "") and not row.get("argument")
    ]


def _conditional_phase_rows(analysis: Mapping) -> list[Mapping]:
    """Conditional calls that carry a source comment, labelled separately from main."""
    rows = []
    for row in _rows(analysis, "conditional"):
        call = str(row.get("call") or "")
        if not call or row.get("loop") or _is_undo_call(call):
            continue
        if re.match(r"\s*(?:for|while)\b", str(row.get("condition") or "")):
            continue
        if str(row.get("note") or "").strip():
            rows.append(row)
    return rows


def _conditional_phase_sentence(
    rows: Sequence[Mapping], *, brief: bool = False, total: int = 0
) -> str:
    if not rows:
        return ""
    if brief:
        names = "、".join(f"`{str(row.get('call') or '')}`" for row in rows)
        return f"条件调用（仅条件成立时执行）{names} 不计入这 {total} 个阶段。"
    bits: list[str] = []
    for row in rows:
        call = str(row.get("call") or "")
        anchor = str(row.get("anchor") or "")
        condition = " ".join(str(row.get("condition") or "").split())
        where = f"`{anchor}` " if anchor else ""
        gate = f"条件 `{condition}`" if condition else ""
        bits.append(f"`{call}`（{where}{gate}）")
    return "条件阶段（仅条件成立时执行）不计入主干：" + "、".join(bits) + "。"


def _phase_reason_sentence(rows: Sequence[Mapping], limit: int = 8) -> str:
    """Quote the source comments that explain why each phase exists, in order."""
    bits: list[str] = []
    seen_notes: set[str] = set()
    for row in rows:
        call = str(row.get("call") or "")
        note = _first_sentence(row.get("note"))
        if not call or not note or note in seen_notes:
            continue
        seen_notes.add(note)
        anchor = str(row.get("anchor") or "")
        where = f"（`{anchor}`）" if anchor else ""
        bits.append(f"`{call.rsplit('.', 1)[-1]}`{where}「{note}」")
        if len(bits) >= limit:
            break
    if not bits:
        return ""
    return "源码注释给出的阶段理由是：" + "；".join(bits) + "。"


def lifecycle_motivation(
    item: Mapping, *, include_head: bool = True, include_reasons: bool = True
) -> str:
    """How one mechanism moves from entry checks through its main path to cleanup."""
    analysis = _analysis(item)
    entry = str(item.get("entry") or item.get("key") or "")
    anchor = str(item.get("entry_anchor") or item.get("anchor") or "")
    main = _rows(analysis, "main")
    conditions = _rows(analysis, "conditions")
    conditional = _rows(analysis, "conditional")
    changes = _rows(analysis, "changes")
    asserts = _assert_rows(analysis)
    if not (main or conditions or conditional or changes or asserts):
        return ""
    sentences: list[str] = []
    head = f"`{entry}`（`{anchor}`）" if include_head else ""
    if include_head:
        first_main = min((int(row.get("line") or 0) for row in main), default=10**9)
        early = [
            row
            for row in conditions
            if int(row.get("line") or 0) < first_main and str(row.get("condition") or "").strip()
        ]
        early_asserts = [row for row in asserts if int(row.get("line") or 0) < first_main]
        if early or early_asserts:
            bits: list[str] = []
            if early_asserts:
                assert_text = _assert_text(early_asserts)
                if assert_text:
                    bits.append(f"先以断言 {assert_text} 拒绝不合法调用")
            if early:
                conds = list(
                    dict.fromkeys(
                        " ".join(str(row.get("condition") or "").split()) for row in early
                    )
                )
                cond_text = "、".join(f"`{cond}`" for cond in conds[:2])
                where = _anchors(early, key="condition")
                bits.append(f"再检查 {cond_text}（{where or '入口坐标'}），不满足即返回")
            sentences.append(f"{head}" + "，".join(bits) + "，把校验放在主干之前。")
            head = "它随后"
        else:
            head = f"{head}的"
    main_phases = _main_phase_rows(analysis)
    if main_phases:
        names = [f"`{str(row.get('call') or '')}`" for row in main_phases]
        first = names[0]
        last = main_phases[-1]
        last_anchor = f"（{last['anchor']}）" if last.get("anchor") else ""
        sentences.append(
            f"{head}可证主干共 {len(names)} 步，从 {first} 起依次推进，"
            f"末步 `{last.get('call')}`{last_anchor} 为收束调用，位于所有写入之后。"
        )
        if include_reasons:
            reasons = _phase_reason_sentence(
                sorted(main_phases, key=lambda row: _anchor_line(row.get("anchor"))[1])
            )
            if reasons:
                sentences.append(reasons)
            conditional_sentence = _conditional_phase_sentence(
                _conditional_phase_rows(analysis), total=len(main_phases)
            )
            if conditional_sentence:
                sentences.append(conditional_sentence)
    if changes:
        first = changes[0]
        where = f"（{first['anchor']}）" if first.get("anchor") else ""
        sentences.append(
            f"期间写入 `{first.get('target')}` 等 "
            f"{int(analysis.get('changes_total') or len(changes))} 处状态{where}。"
        )
    branches = [row for row in conditional if str(row.get("call") or "").strip()]
    if branches:
        calls: list[str] = []
        for row in branches:
            call = str(row.get("call") or "")
            cond = " ".join(str(row.get("condition") or "").split())
            anchor = f"`{row['anchor']}`" if row.get("anchor") else ""
            if call not in calls:
                detail = f"`{call}`" + (
                    f"（{anchor}，条件 `{cond}`）" if cond else (f"（{anchor}）" if anchor else "")
                )
                calls.append(detail)
        if calls:
            sentences.append(
                "条件/失败分支由 " + "、".join(calls[:2]) + " 等承接，不并入主干序列。"
            )
    return "".join(sentences)


def tradeoff_motivation(item: Mapping) -> str:
    """Why the failure and cleanup order trades complexity for a recoverable state."""
    analysis = _analysis(item)
    entry = str(item.get("entry") or item.get("key") or "")
    anchor = str(item.get("entry_anchor") or item.get("anchor") or "")
    main = _rows(analysis, "main")
    changes = _rows(analysis, "changes")
    conditions = _rows(analysis, "conditions")
    errors = _rows(analysis, "errors")
    first_change = min((int(row.get("line") or 0) for row in changes), default=10**9)
    asserts = [row for row in _assert_rows(analysis) if int(row.get("line") or 0) < first_change]
    early = [
        row
        for row in errors
        if row.get("condition")
        and not row.get("recovery")
        and not str(row.get("text") or "").lstrip().lower().startswith("panic")
        and int(row.get("line") or 0) < first_change
    ]
    recovery = [row for row in errors if row.get("recovery")]
    panics = [
        row for row in errors if str(row.get("text") or "").lstrip().lower().startswith("panic")
    ]
    sentences: list[str] = []
    has_undo = False
    head = f"`{entry}`（`{anchor}`）" if anchor else f"`{entry}`"
    if early or asserts:
        parts: list[str] = []
        if asserts:
            assert_text = _assert_text(asserts)
            if assert_text:
                parts.append(f"先以断言 {assert_text} 直接拒绝无效调用")
        if early:
            conds = list(
                dict.fromkeys(
                    " ".join(str(row.get("condition") or "").split())
                    for row in early
                    if str(row.get("condition") or "").strip()
                )
            )
            cond_text = "、".join(f"`{cond}`" for cond in conds[:2])
            where = _anchors(early, key="condition")
            parts.append(
                f"{'再' if parts else '先'}以 {cond_text or '入口条件'}（{where or '入口坐标'}）直接拒绝无效调用"
            )
        sentences.append(
            f"{head}" + "，".join(parts) + "，把校验放在首个状态写入之前，避免先改状态再失败。"
        )
    elif conditions:
        first = conditions[0]
        condition = " ".join(str(first.get("condition") or "").split())
        sentences.append(
            f"{head}把条件 `{condition}`（{first.get('anchor') or '入口坐标'}）作为进入主干前的边界检查。"
        )
    if recovery:
        calls = list(
            dict.fromkeys(
                str(entry_row.get("call") or "")
                for row in recovery
                for entry_row in (row.get("recovery") or [])
                if isinstance(entry_row, Mapping) and str(entry_row.get("call") or "")
            )
        )
        undo_calls = [call for call in calls if _is_undo_call(call)]
        has_undo = bool(undo_calls)
        call_text = "、".join(f"`{call}`" for call in calls[:3])
        where = _anchors(recovery[:1], key="recovery")
        lead = (
            f"进入写路径后，{len(recovery)} 处失败返回都先调用 {call_text}"
            f"（如 {where or '分支坐标'}）再返回错误"
        )
        if undo_calls and len(undo_calls) == len(calls):
            sentences.append(lead + "，用一次回滚换取调用方不必处理半完成状态。")
        else:
            sentences.append(lead + "。")
    if panics:
        where = _anchors(panics)
        tail = "，这类失败不再走回滚路径。" if has_undo else "。"
        sentences.append(f"另有 {len(panics)} 处以 panic 终止流程（{where or 'panic 坐标'}）{tail}")
    if main and not sentences:
        last = main[-1]
        where = f"（{last['anchor']}）" if last.get("anchor") else ""
        sentences.append(f"主干以 `{last.get('call')}`{where} 收束，把收束步骤放在所有写入之后。")
    if not sentences:
        return ""
    return "".join(sentences)


def invariant_motivation(invariants: list[dict] | None) -> str:
    """Quote a recorded invariant; claim a precondition only when its text states one."""
    for row in invariants or []:
        if not isinstance(row, Mapping):
            continue
        text = " ".join(str(row.get("text") or "").split())
        if not text:
            continue
        anchor = str(row.get("anchor") or row.get("rel") or "")
        where = f"不变量 `{anchor}`" if anchor else "不变量"
        if _states_precondition(text):
            return (
                f"{where}「{text}」说明了前置约束的动机：先满足该条件，再进入后续步骤；"
                "违反它会让后续写入基于不成立的前提。"
            )
        return f"{where}记录为「{text}」。"
    return ""


def _anchor_line(anchor: object) -> tuple[str, int]:
    rel, sep, line = str(anchor or "").rpartition(":")
    if not sep or not line.isdigit():
        return str(anchor or ""), -1
    return rel, int(line)


def _first_sentence(text: object) -> str:
    raw = " ".join(str(text or "").split())
    if not raw:
        return ""
    match = re.match(r"(.+?[。.!?])(?:\s|$)", raw)
    return match.group(1) if match else raw


def _is_sync_call(name: object) -> bool:
    short = str(name or "").rsplit(".", 1)[-1].lower()
    return any(token in short for token in ("sync", "flush", "fsync"))


def _call_parts(name: object) -> set[str]:
    return set(mechanism_dossier.mechanism_name_parts(name))


def sequence_motivation(item: Mapping) -> str:
    """The phases of a mechanism in source order, with the comment explaining each."""
    analysis = _analysis(item)
    entry = str(item.get("entry") or item.get("key") or "")
    anchor = str(item.get("entry_anchor") or item.get("anchor") or "")
    main_rows = _main_phase_rows(analysis)
    if not main_rows:
        return ""
    rows: list[tuple[int, dict]] = []
    seen: set[tuple[str, int]] = set()
    for row in main_rows:
        call = str(row.get("call") or "")
        line = _anchor_line(row.get("anchor"))[1]
        key = (call, line)
        if key in seen:
            continue
        seen.add(key)
        rows.append((line, dict(row)))
    rows.sort(key=lambda item: item[0])
    limited = rows[:12]
    chain = " → ".join(f"`{str(row.get('call') or '')}`" for _line, row in limited)
    scope = f"（共 {len(rows)} 个阶段）"
    sentence = f"机制 `{entry}`（`{anchor}`）按源码顺序的可证主干依次调用：{chain}{scope}。"
    conditional_sentence = _conditional_phase_sentence(
        _conditional_phase_rows(analysis), brief=True, total=len(rows)
    )
    return sentence + conditional_sentence


def _core_target_for_call(core_by_short: Mapping[str, Mapping], call: str) -> Mapping | None:
    """Match a main call to its own core target; `freelist.write` never matches `Tx.write`."""
    parts = [part for part in str(call or "").split(".") if part]
    if not parts:
        return None
    method = parts[-1].lower()
    receiver = parts[-2].lower() if len(parts) >= 2 else ""
    candidates = [
        row
        for row in core_by_short.values()
        if str(row.get("method") or "").lower() == method
        or str(row.get("symbol") or "").rsplit(".", 1)[-1].lower() == method
    ]
    if not candidates:
        return None
    for target in candidates:
        symbol = str(target.get("symbol") or target.get("method") or "")
        tparts = [part for part in symbol.split(".") if part]
        towner = tparts[-2].lower() if len(tparts) >= 2 else ""
        if receiver and towner == receiver:
            return target
    if receiver:
        return None
    # Receiver aliases differ across languages (`self`, `tx`, `s`): a single target
    # with this method name is still the only core body that can own the call.
    return candidates[0] if len(candidates) == 1 else None


def persistence_motivation(evidence: Mapping, item: Mapping) -> str:
    """Where the ordered main phases cross a sync boundary and which condition gates it."""
    core_by_short: dict[str, Mapping] = {}
    for row in evidence.get("core_mechanisms") or []:
        if not isinstance(row, Mapping):
            continue
        symbol = str(row.get("symbol") or row.get("method") or "")
        short = symbol.rsplit(".", 1)[-1].lower()
        if short and short not in core_by_short:
            core_by_short[short] = row
    analysis = _analysis(item)
    main = [
        row
        for row in _rows(analysis, "main")
        if str(row.get("call") or "") and not row.get("argument")
    ]
    found: list[dict] = []
    seen_main: set[str] = set()
    for row in main:
        call = str(row.get("call") or "")
        if call in seen_main:
            continue
        seen_main.add(call)
        target = _core_target_for_call(core_by_short, call)
        if target is None:
            continue
        target_analysis = target.get("body_analysis")
        if not isinstance(target_analysis, Mapping):
            target_analysis = _analysis(target)
        conditions = _rows(target_analysis, "conditions")
        for sync_row in _rows(target_analysis, "conditional"):
            sync_call = str(sync_row.get("call") or "")
            if not _is_sync_call(sync_call):
                continue
            condition = " ".join(str(sync_row.get("condition") or "").split())
            condition_anchor = ""
            if condition:
                eligible = [
                    site
                    for site in conditions
                    if " ".join(str(site.get("condition") or "").split()) == condition
                    and int(site.get("line") or -1) <= int(sync_row.get("line") or -1)
                ]
                if eligible:
                    condition_anchor = str(
                        max(eligible, key=lambda site: int(site.get("line") or -1)).get("anchor")
                        or ""
                    )
            found.append(
                {
                    "main_call": call,
                    "main_anchor": str(row.get("anchor") or ""),
                    "call": sync_call,
                    "call_anchor": str(sync_row.get("anchor") or ""),
                    "condition": condition,
                    "condition_anchor": condition_anchor,
                }
            )
    if not found:
        return ""
    entry = str(item.get("entry") or item.get("key") or "")
    anchor = str(item.get("entry_anchor") or item.get("anchor") or "")
    phases = _unique_sync_phases(found)
    if len(phases) >= 2:
        order = " → ".join(f"`{row['main_call']}`" for row in phases)
    else:
        order = f"`{phases[0]['main_call']}`"
    sentences: list[str] = [f"持久化边界：`{entry}`（`{anchor}`）的主干写盘阶段依次为 {order}。"]
    for row in found:
        item_text = f"`{row['main_call']}`在 `{row['call_anchor']}` 调用 `{row['call']}`"
        if row.get("condition"):
            cond_anchor = f"（`{row['condition_anchor']}`）" if row.get("condition_anchor") else ""
            item_text += f"，受条件 `{row['condition']}`{cond_anchor} 控制"
        sentences.append(item_text + "。")
    main_lines = {}
    for row in main:
        rel, line = _anchor_line(row.get("anchor"))
        if line > 0:
            main_lines.setdefault(str(row.get("call") or ""), line)
    sync_names = [row["main_call"] for row in _unique_sync_phases(found)]
    if len(sync_names) >= 2:
        first_line = main_lines.get(sync_names[0], 0)
        last_line = main_lines.get(sync_names[-1], 0)
        between = [
            row
            for row in _rows(analysis, "conditional")
            if str(row.get("call") or "")
            and set(mechanism_dossier.mechanism_name_parts(row.get("call") or ""))
            & {"check", "validate", "verify", "audit"}
            and first_line < _anchor_line(row.get("anchor"))[1] < last_line
        ]
        for row in between[:1]:
            call = str(row.get("call") or "")
            call_anchor = str(row.get("anchor") or "")
            condition = " ".join(str(row.get("condition") or "").split())
            cond_anchor = ""
            for site in _rows(analysis, "conditions"):
                if " ".join(str(site.get("condition") or "").split()) == condition:
                    cond_anchor = str(site.get("anchor") or "")
            cond_text = (
                f"（条件 `{condition}`" + (f"，`{cond_anchor}`" if cond_anchor else "") + "）"
            )
            sentences.append(
                f"两者之间夹着 `{call}`（`{call_anchor}`）{cond_text if condition else ''}。"
            )
    return "".join(sentences)


def _unique_sync_phases(found: Sequence[Mapping]) -> list[Mapping]:
    rows: list[Mapping] = []
    seen: set[str] = set()
    for row in found:
        name = str(row.get("main_call") or "")
        if name in seen:
            continue
        seen.add(name)
        rows.append(row)
    return rows


def assertion_field_motivation(evidence: Mapping) -> str:
    """Assertion failure entries that name the same state field in their message."""
    asserts = [
        row
        for row in evidence.get("failures") or []
        if isinstance(row, Mapping)
        and (
            "assert" in str(row.get("type") or row.get("mode") or row.get("kind") or "").lower()
            or str(row.get("reason") or "").lstrip().lower().startswith(("_assert", "assert"))
        )
    ]
    if not asserts:
        return ""
    fields: list[tuple[str, str]] = []
    for model in evidence.get("data_models") or []:
        if not isinstance(model, Mapping):
            continue
        for field in model.get("fields") or []:
            if isinstance(field, Mapping) and str(field.get("name") or ""):
                fields.append((str(field["name"]), str(field.get("anchor") or "")))
    for unit in evidence.get("units") or []:
        if not isinstance(unit, Mapping):
            continue
        for field in unit.get("fields") or []:
            if isinstance(field, Mapping) and str(field.get("name") or ""):
                fields.append((str(field["name"]), str(field.get("anchor") or "")))
    unique_fields = list(dict.fromkeys(fields))
    sentences: list[str] = []
    for name, anchor in unique_fields:
        if len(name) < 3:
            continue
        matched = [
            row
            for row in asserts
            if re.search(rf"\b{re.escape(name)}\b", str(row.get("reason") or ""))
        ]
        if not matched:
            continue
        anchors = []
        examples = []
        for row in matched:
            rel = str(row.get("rel") or "")
            line = row.get("line")
            coord = f"{rel}:{line}" if rel and line else ""
            if coord and coord not in anchors:
                anchors.append(coord)
            reason = " ".join(str(row.get("reason") or "").split())
            if reason:
                examples.append(f"`{coord}`「{reason}」" if coord else f"「{reason}」")
        field_anchor = f"（`{anchor}`）" if anchor else ""
        sentences.append(
            f"失败入口的 {len(matched)} 条断言围绕字段 `{name}`{field_anchor}："
            + "、".join(examples[:3])
            + "，在调用入口处直接以断言拒绝。"
        )
    return "".join(sentences)


def close_lifecycle_notes(evidence: Mapping) -> list[str]:
    """Lock release, reference clearing and statistics merge from the cleanup mechanism."""
    chosen: tuple[int, Mapping, Mapping, list[Mapping], list[Mapping], list[Mapping]] | None = None
    for target in evidence.get("core_mechanisms") or []:
        if not isinstance(target, Mapping):
            continue
        analysis = target.get("body_analysis")
        if not isinstance(analysis, Mapping) or not analysis:
            analysis = _analysis(target)
        conditional = _rows(analysis, "conditional")
        locks = [row for row in conditional if _call_parts(row.get("call")) & {"lock", "unlock"}]
        merges = [
            row
            for row in conditional
            if _call_parts(row.get("call")) & {"add", "merge", "accumulate", "sum", "aggregate"}
        ]
        resets = [
            row
            for row in _rows(analysis, "changes")
            if str(row.get("value") or "").strip().lower() in {"nil", "null", "none", "{}"}
        ]
        if not locks or not (merges or resets):
            continue
        score = len(locks) + len(merges) + len(resets)
        if chosen is None or score > chosen[0]:
            chosen = (score, target, analysis, locks, merges, resets)
    if chosen is None:
        return []
    _score, target, analysis, locks, merges, resets = chosen
    entry = str(target.get("symbol") or target.get("method") or "")
    anchor = str(target.get("anchor") or "")
    conditions = _rows(analysis, "conditions")
    condition = " ".join(str(locks[0].get("condition") or "").split())
    cond_anchor = ""
    for site in conditions:
        if " ".join(str(site.get("condition") or "").split()) == condition:
            cond_anchor = str(site.get("anchor") or "")
    key_calls = [*locks, *merges]
    key_calls.sort(key=lambda row: _anchor_line(row.get("anchor"))[1])
    shown_calls = []
    seen_calls: set[str] = set()
    for row in key_calls:
        call = str(row.get("call") or "")
        if call in seen_calls:
            continue
        seen_calls.add(call)
        call_anchor = str(row.get("anchor") or "")
        shown_calls.append(f"`{call}`" + (f"（`{call_anchor}`）" if call_anchor else ""))
    if condition:
        sentences: list[str] = [
            f"收束路径：`{entry}`（`{anchor}`）在条件 `{condition}`"
            + (f"（`{cond_anchor}`）" if cond_anchor else "")
            + "成立时进入。"
        ]
        sentences.append("该分支依次执行 " + "、".join(shown_calls[:5]) + "。")
    else:
        sentences = [
            f"收束路径：`{entry}`（`{anchor}`）依次执行 " + "、".join(shown_calls[:5]) + "。"
        ]
    else_calls = [
        row
        for row in _rows(analysis, "conditional")
        if "else" in str(row.get("condition") or "").lower()
    ]
    other_branch = [
        row
        for row in _rows(analysis, "conditional")
        if row not in key_calls and "else" not in str(row.get("condition") or "").lower()
    ]
    if else_calls:
        call = str(else_calls[0].get("call") or "")
        call_anchor = str(else_calls[0].get("anchor") or "")
        if call:
            sentences.append(
                f"另一分支走 `{call}`" + (f"（`{call_anchor}`）" if call_anchor else "") + "。"
            )
    elif other_branch:
        call = str(other_branch[0].get("call") or "")
        call_anchor = str(other_branch[0].get("anchor") or "")
        if call and call not in seen_calls:
            sentences.append(
                f"该分支还调用 `{call}`" + (f"（`{call_anchor}`）" if call_anchor else "") + "。"
            )
    if resets:
        cleared = list(
            dict.fromkeys(
                f"`{row.get('target')}`"
                + (f"（`{row.get('anchor')}`）" if row.get("anchor") else "")
                for row in resets
            )
        )
        sentences.append("随后清空 " + "、".join(cleared[:4]) + "。")
    paragraphs = ["".join(sentences)]
    if merges:
        merge = merges[0]
        merge_call = str(merge.get("call") or "")
        merge_anchor = str(merge.get("anchor") or "")
        fields = []
        for model in evidence.get("data_models") or []:
            if isinstance(model, Mapping):
                for field in model.get("fields") or []:
                    if isinstance(field, Mapping) and str(field.get("name") or ""):
                        fields.append(str(field["name"]))
        matched = sorted({name for name in fields if len(name) >= 3 and name in merge_call})
        accumulators: list[str] = []
        seen_symbol: set[str] = set()
        for other in evidence.get("core_mechanisms") or []:
            if not isinstance(other, Mapping) or other is target:
                continue
            symbol = str(other.get("symbol") or other.get("method") or "")
            if symbol in seen_symbol:
                continue
            other_analysis = other.get("body_analysis")
            if not isinstance(other_analysis, Mapping) or not other_analysis:
                other_analysis = _analysis(other)
            for row in _rows(other_analysis, "changes"):
                change_target = str(row.get("target") or "")
                segments = set(change_target.replace("[", ".").replace("]", "").split("."))
                if not (segments & set(matched)):
                    continue
                anchor_text = str(row.get("anchor") or "")
                accumulators.append(
                    f"`{symbol}` 的 `{change_target}`"
                    + (f"（`{anchor_text}`）" if anchor_text else "")
                )
                seen_symbol.add(symbol)
                break
            if len(accumulators) >= 2:
                break
        merge_text = f"`{merge_call}`" + (f"（`{merge_anchor}`）" if merge_anchor else "")
        if accumulators:
            paragraphs.append(
                "统计归并："
                + "；".join(accumulators)
                + f" 等累计写入在 `{entry}` 内通过 {merge_text} 合并。"
            )
        else:
            paragraphs.append(f"统计归并：`{entry}` 内调用 {merge_text} 合并累计值。")
    return [paragraph for paragraph in paragraphs if paragraph]


def initialization_motivation(evidence: Mapping) -> str:
    """A constructor/init step that copies mutable state into a private view."""
    for target in evidence.get("core_mechanisms") or []:
        if not isinstance(target, Mapping):
            continue
        analysis = target.get("body_analysis")
        if not isinstance(analysis, Mapping) or not analysis:
            analysis = _analysis(target)
        for row in _rows(analysis, "main") + _rows(analysis, "conditional"):
            note = str(row.get("note") or "")
            if not re.search(r"\bcopy\b.{0,80}\b(?:changed|mutat|writer)\b|changed by", note, re.I):
                continue
            call = str(row.get("call") or "")
            if not call:
                continue
            entry = str(target.get("symbol") or target.get("method") or "")
            anchor = str(target.get("anchor") or "")
            call_anchor = str(row.get("anchor") or "")
            quote = _first_sentence(note)
            text = (
                f"初始化边界：`{entry}`（`{anchor}`）在 `{call}`"
                + (f"（`{call_anchor}`）" if call_anchor else "")
                + f"处复制状态（注释「{quote}」）"
            )
            branches = _rows(analysis, "conditional")
            if branches:
                condition = " ".join(str(branches[0].get("condition") or "").split())
                call_branch = str(branches[0].get("call") or "")
                call_branch_anchor = str(branches[0].get("anchor") or "")
                cond_anchor = ""
                for site in _rows(analysis, "conditions"):
                    if " ".join(str(site.get("condition") or "").split()) == condition:
                        cond_anchor = str(site.get("anchor") or "")
                if condition and call_branch:
                    text += (
                        f"；条件 `{condition}`"
                        + (f"（`{cond_anchor}`）" if cond_anchor else "")
                        + f"成立时才进入 `{call_branch}`"
                        + (f"（`{call_branch_anchor}`）" if call_branch_anchor else "")
                    )
            text += "；复制出的副本让不同事务各自持有独立视图，写者之后的修改不会改动已打开事务看到的状态。"
            return text
    return ""


def mechanism_design_notes(evidence: Mapping) -> list[str]:
    """Source-grounded design paragraphs for the trade-off section."""
    notes: list[str] = []
    mechanisms = [row for row in evidence.get("mechanisms") or [] if isinstance(row, Mapping)]
    if mechanisms:
        top = mechanisms[0]
        sequence = sequence_motivation(top)
        if sequence:
            notes.append(sequence)
        from ingest import design_causal  # noqa: PLC0415 - avoids an import cycle

        order = design_causal.commit_order_reason(top)
        if order:
            notes.append(order)
        persistence = persistence_motivation(evidence, top)
        if persistence:
            notes.append(persistence)
        rotation = design_causal.meta_page_rotation_note(evidence)
        if rotation:
            notes.append(rotation)
        contract = design_causal.concurrency_contract_note(evidence)
        if contract:
            notes.append(contract)
        tradeoff = tradeoff_motivation(top)
        if tradeoff:
            notes.append(tradeoff)
    assertion = assertion_field_motivation(evidence)
    if assertion:
        notes.append(assertion)
    initialization = initialization_motivation(evidence)
    if initialization:
        notes.append(initialization)
    notes.extend(close_lifecycle_notes(evidence))
    return notes
