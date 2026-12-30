#!/usr/bin/env python3
"""Causal sentences for deterministic mechanism and design narratives.

Every sentence is derived from a dossier fact: recovery calls in a failure branch or
an invariant attached to the same files; never invent a reason the source does not show.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from ingest import mechanism_dossier
from ingest.design_choice import (
    _design_choice_paragraph,
    _early_branch_details,
    _has_cleanup_call,
    _is_undo_call,
    _returns_error_value,
    _states_precondition,
    lock_release_motivation,
)
from ingest.design_lifecycle import close_lifecycle_notes, lifecycle_and_read_path_notes
from ingest.languages import _syntax
from lib import _mdutil


def _analysis(item: Mapping) -> dict:
    analysis = item.get("body_analysis")
    if isinstance(analysis, Mapping) and analysis:
        return dict(analysis)
    anchor = str(item.get("entry_anchor") or item.get("anchor") or item.get("entry") or "")
    return mechanism_dossier.analyze_body(
        str(item.get("entry_body") or item.get("body") or ""),
        anchor,
        limit=10,
        change_limit=32,
    )


def failure_motivation(item: Mapping) -> str:
    """Why a failure branch cleans up before returning, from its recovery calls."""
    rows = [
        row
        for row in (_analysis(item).get("errors") or [])
        if isinstance(row, Mapping)
        and row.get("recovery")
        and _returns_error_value(row)
        and _has_cleanup_call(row)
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


def _evidence_analyses(evidence: Mapping) -> list[tuple[str, Mapping, Mapping]]:
    rows: list[tuple[str, Mapping, Mapping]] = []
    seen: set[str] = set()
    for group in ("core_mechanisms", "source_notes", "mechanisms"):
        for row in evidence.get(group) or []:
            if not isinstance(row, Mapping):
                continue
            name = str(
                row.get("symbol") or row.get("call") or row.get("method") or row.get("entry") or ""
            )
            if not name or name in seen:
                continue
            analysis = row.get("body_analysis")
            if not isinstance(analysis, Mapping) or not analysis:
                analysis = _analysis(row)
            if not analysis:
                continue
            seen.add(name)
            rows.append((name, row, analysis))
    return rows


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
        anchor = str(row.get("note_anchor") or row.get("anchor") or "")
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
                details = _early_branch_details(analysis, early)
                if details:
                    bits.append("再检查 " + "；".join(details[:2]))
                else:
                    conds = list(
                        dict.fromkeys(
                            " ".join(str(row.get("condition") or "").split()) for row in early
                        )
                    )
                    cond_text = "、".join(f"`{cond}`" for cond in conds[:2])
                    where = _anchors(early, key="condition")
                    bits.append(f"再检查 {cond_text}（{where or '入口坐标'}）")
            sentences.append(f"{head}" + "，".join(bits) + "，入口判断在主干之前。")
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
    recovery = [row for row in errors if row.get("recovery") and _returns_error_value(row)]
    if not any(_has_cleanup_call(row) for row in recovery):
        recovery = []
    panics = [
        row for row in errors if str(row.get("text") or "").lstrip().lower().startswith("panic")
    ]
    choice_bits: list[str] = []
    coordinates: list[str] = []
    has_undo = False
    if early or asserts:
        parts: list[str] = []
        if asserts:
            assert_text = _assert_text(asserts)
            if assert_text:
                parts.append(f"先以断言 {assert_text} 直接拒绝无效调用")
                coordinates.extend(str(row.get("anchor") or "") for row in asserts)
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
                f"{'再' if parts else '先'}以 {cond_text or '入口条件'}"
                f"（{where or '入口坐标'}）直接拒绝无效调用"
            )
            coordinates.extend(
                str(row.get("condition_anchor") or row.get("anchor") or "") for row in early
            )
        choice_bits.append("，".join(parts) + "，把校验放在首个状态写入之前，避免先改状态再失败")
    elif conditions and changes:
        first = conditions[0]
        first_main_line = min(
            (int(row.get("line") or 0) for row in main if row.get("call")),
            default=10**9,
        )
        if first_main_line >= 10**9 or int(first.get("line") or 0) < first_main_line:
            condition = " ".join(str(first.get("condition") or "").split())
            choice_bits.append(
                f"把条件 `{condition}`（{first.get('anchor') or '入口坐标'}）作为进入主干前的边界检查"
            )
            coordinates.append(str(first.get("anchor") or ""))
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
            choice_bits.append(lead + "，用一次回滚换取调用方不必处理半完成状态")
        else:
            choice_bits.append(lead)
        coordinates.extend(
            _recovery_anchor(row) or str(row.get("anchor") or "") for row in recovery
        )
    if panics:
        where = _anchors(panics)
        tail = "，这类失败不再走回滚路径" if has_undo else ""
        choice_bits.append(
            f"另有 {len(panics)} 处以 panic 终止流程（{where or 'panic 坐标'}）{tail}"
        )
        coordinates.extend(str(row.get("anchor") or "") for row in panics)
    if main and not choice_bits and (changes or recovery):
        last = main[-1]
        where = f"（{last['anchor']}）" if last.get("anchor") else ""
        choice_bits.append(f"主干以 `{last.get('call')}`{where} 收束，把收束步骤放在所有写入之后")
        coordinates.append(str(last.get("anchor") or ""))
    if not choice_bits:
        return ""
    if has_undo:
        problem = "写路径中途失败会留下半完成状态，调用方不应接手脏状态"
        invariant = "失败返回前先回滚本步写入，事务结果只保留完整提交或完整回滚"
        consequence = "若失败分支不先回滚，返回错误后仍会留下半完成状态供后续读写使用"
    elif recovery:
        problem = "失败分支在返回错误前需要完成必要的清理动作"
        invariant = "错误返回前先执行清理调用，再返回错误"
        consequence = "若跳过这些清理调用，返回错误后资源或临时状态会残留"
    elif early or asserts:
        problem = "调用前置条件不满足时需要让失败发生在状态改变之前"
        invariant = "所有入口校验都在首个状态写入之前完成"
        consequence = "若先改状态再失败，调用方会面对无法收束的中间状态"
    elif panics:
        problem = "一致性校验失败时需要立即终止流程"
        invariant = "panic 直接终止提交流程"
        consequence = "若继续执行，可能基于不一致状态落盘"
    else:
        boundary = any("作为进入主干前的边界检查" in bit for bit in choice_bits)
        problem = (
            "入口边界条件决定调用是否进入主干写入或收束流程"
            if boundary
            else "主干收束步骤必须位于所有状态写入之后"
        )
        invariant = (
            "边界条件先于主干写入判断，命中时直接返回、不进入主路径" if boundary else "收束调用位于所有写入之后"
        )
        consequence = (
            "若缺少边界判断，本应提前返回的调用会继续写入或收束"
            if boundary
            else "若提前执行收束调用，写入尚未完成即被释放"
        )
    return _design_choice_paragraph(
        lead=f"`{entry}` ",
        problem=problem,
        choice="；".join(choice_bits),
        invariant=invariant,
        consequence=consequence,
        coordinates=coordinates,
    )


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
    raw = _syntax.first_sentence(str(text or ""))
    if not raw:
        return ""
    return _mdutil.clip_complete(raw, 220)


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
    phases = _unique_sync_phases(found)
    if len(phases) >= 2:
        order = " → ".join(f"`{row['main_call']}`" for row in phases)
    else:
        order = f"`{phases[0]['main_call']}`"
    sentences: list[str] = [f"持久化边界：`{entry}` 的主干写盘阶段依次为 {order}。"]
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
    used_rows: set[tuple] = set()
    for name, _anchor in unique_fields:
        if len(name) < 3:
            continue
        matched = []
        for row in asserts:
            key = (str(row.get("rel") or ""), row.get("line"), str(row.get("reason") or ""))
            if key in used_rows:
                continue
            if re.search(rf"\b{re.escape(name)}\b", str(row.get("reason") or "")):
                matched.append(row)
                used_rows.add(key)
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
        more = " 等" if len(matched) > len(examples[:3]) else ""
        sentences.append(
            f"失败入口的 {len(matched)} 条断言围绕字段 `{name}`："
            + "、".join(examples[:3])
            + more
            + "，在调用入口处直接以断言拒绝。"
        )
    return "".join(sentences)


def _initialization_match(
    evidence: Mapping, copy_note_re: re.Pattern
) -> tuple[Mapping, Mapping, Mapping, str, str] | None:
    targets = [
        *(row for row in evidence.get("core_mechanisms") or [] if isinstance(row, Mapping)),
        *(row for row in evidence.get("mechanisms") or [] if isinstance(row, Mapping)),
        *(row for row in evidence.get("source_notes") or [] if isinstance(row, Mapping)),
    ]
    for target in targets:
        analysis = target.get("body_analysis")
        if not isinstance(analysis, Mapping) or not analysis:
            analysis = _analysis(target)
        for row in _rows(analysis, "main") + _rows(analysis, "conditional"):
            note = str(row.get("note") or "")
            call = str(row.get("call") or "")
            if call and copy_note_re.search(note):
                return target, analysis, row, call, note
    return None


def _initialization_branch(analysis: Mapping, choice: str, coordinates: list[str]) -> str:
    branches = _rows(analysis, "conditional")
    if not branches:
        return choice
    condition = " ".join(str(branches[0].get("condition") or "").split())
    call_branch = str(branches[0].get("call") or "")
    call_branch_anchor = str(branches[0].get("anchor") or "")
    cond_anchor = ""
    for site in _rows(analysis, "conditions"):
        if " ".join(str(site.get("condition") or "").split()) == condition:
            cond_anchor = str(site.get("anchor") or "")
            break
    if not condition or not call_branch:
        return choice
    coordinates.extend([cond_anchor, call_branch_anchor])
    return (
        choice
        + f"；条件 `{condition}`"
        + (f"（`{cond_anchor}`）" if cond_anchor else "")
        + f"成立时才进入 `{call_branch}`"
        + (f"（`{call_branch_anchor}`）" if call_branch_anchor else "")
    )


def initialization_motivation(evidence: Mapping) -> str:
    """A constructor/init step that copies mutable state into a private view."""
    copy_note_re = re.compile(
        r"\b(?:copy|clone|snapshot)\b.{0,120}"
        r"\b(?:changed|mutat|writer|reader|affect|snapshot|isola)\b"
        r"|changed by|writer.{0,40}(?:modif|affect)|复制.{0,60}(?:写者|修改|影响|读取|隔离)",
        re.I,
    )
    found = _initialization_match(evidence, copy_note_re)
    if found is None:
        return ""
    target, analysis, row, call, note = found
    entry = str(
        target.get("symbol")
        or target.get("method")
        or target.get("entry")
        or target.get("call")
        or ""
    )
    entry_anchor = str(
        target.get("anchor") or target.get("entry_anchor") or analysis.get("source_anchor") or ""
    )
    call_anchor = str(row.get("anchor") or "")
    note_anchor = str(row.get("note_anchor") or "")
    quote = _first_sentence(note)
    choice = (
        f"`{entry}` 在 `{call}`"
        + (f"（`{call_anchor}`）" if call_anchor else "")
        + f"处复制状态（注释「{quote}」"
        + (f"，`{note_anchor}`" if note_anchor else "")
        + "）"
    )
    coordinates = [call_anchor, note_anchor, entry_anchor]
    choice = _initialization_branch(analysis, choice, coordinates)
    return _design_choice_paragraph(
        lead="初始化边界：",
        problem="写者会继续修改其持有的可变状态，而已经打开的事务需要固定在打开时的快照上",
        choice=choice,
        invariant=(
            "复制出的副本让不同事务各自持有独立视图，写者之后的修改不会改动已打开事务看到的状态，"
            "已读事务的视图不受写者修改影响"
        ),
        consequence=(
            "若多个事务共享同一可变对象，写者后续修改会直接改写已打开事务看到的内容，"
            "快照隔离与已读事务的稳定性被破坏"
        ),
        coordinates=coordinates,
    )


_FACT_SECTIONS = {
    "write_order": ("tradeoffs", 1),
    "meta_rotation": ("tradeoffs", 1),
    "initialization": ("tradeoffs", 1),
    "failure_rollback": ("tradeoffs", 1),
    "callback": ("tradeoffs", 1),
    "lock_contract": ("tradeoffs", 1),
}
_FACT_ORDER = (
    "write_order",
    "meta_rotation",
    "initialization",
    "failure_rollback",
    "callback",
    "lock_contract",
)


def _design_fact_paragraphs(evidence: Mapping) -> dict[str, str]:
    from ingest import design_causal  # noqa: PLC0415 - avoids an import cycle

    candidates = [
        *(row for row in evidence.get("mechanisms") or [] if isinstance(row, Mapping)),
        *(row for row in evidence.get("core_mechanisms") or [] if isinstance(row, Mapping)),
    ]
    facts: dict[str, str] = {}
    for item in candidates:
        order = design_causal.commit_order_reason(item)
        if order:
            facts["write_order"] = order
            break
    rotation = design_causal.meta_page_rotation_note(evidence)
    if rotation:
        facts["meta_rotation"] = rotation
    initialization = initialization_motivation(evidence)
    if initialization:
        facts["initialization"] = initialization
    for item in candidates:
        tradeoff = tradeoff_motivation(item)
        if tradeoff:
            facts["failure_rollback"] = tradeoff
            break
    callback = design_causal.close_callback_note(evidence)
    if callback:
        facts["callback"] = callback
    lock = lock_release_motivation(evidence)
    if lock:
        facts["lock_contract"] = lock
    return facts


def _coords_in(text: str) -> list[str]:
    coords: list[str] = []
    for match in _mdutil.SOURCE_CITATION_RE.finditer(str(text or "")):
        value = match.group(0)
        if value not in coords:
            coords.append(value)
    return coords


def _chapter_section_ref(evidence: Mapping, role: str, sub: int = 1) -> str:
    try:
        chapter = int(evidence.get("chapter") or 0)
    except (TypeError, ValueError):
        chapter = 0
    if chapter <= 0:
        return ""
    from ingest import reference_brief  # noqa: PLC0415 - avoids an import cycle

    return f"{reference_brief.section_ref(role, chapter)}.{sub}"


def cross_section_fact_sources(evidence: Mapping) -> dict[str, dict]:
    """Single-source table: where each cross-section fact is expanded and what to cite."""
    table: dict[str, dict] = {}
    for key, paragraph in _design_fact_paragraphs(evidence).items():
        role, sub = _FACT_SECTIONS.get(key, ("tradeoffs", 1))
        table[key] = {
            "section": _chapter_section_ref(evidence, role, sub),
            "coords": _coords_in(paragraph),
        }
    refs = evidence.get("appendix_refs")
    appendix = refs if isinstance(refs, Mapping) else {}
    invariants = [row for row in evidence.get("invariants") or [] if isinstance(row, Mapping)]
    if invariants:
        table["invariant"] = {
            "section": _chapter_section_ref(evidence, "design", 1),
            "table": str(
                appendix.get("invariant_table") or _chapter_section_ref(evidence, "api_coords", 6)
            ),
            "coords": [str(row.get("anchor") or "") for row in invariants if row.get("anchor")],
            "count": len(invariants),
        }
    failures = [row for row in evidence.get("failures") or [] if isinstance(row, Mapping)]
    if failures:
        table["failure"] = {
            "section": _chapter_section_ref(evidence, "design", 1),
            "table": str(
                appendix.get("failure_table") or _chapter_section_ref(evidence, "api_coords", 4)
            ),
            "coords": [str(row.get("anchor") or "") for row in failures if row.get("anchor")],
            "count": len(failures),
        }
    return table


def fact_pointer(
    evidence: Mapping,
    key: str,
    *,
    with_table: bool = False,
    coords_limit: int = 3,
) -> str:
    """One-sentence pointer to a fact already expanded in its main section."""
    row = cross_section_fact_sources(evidence).get(key)
    if not row:
        return ""
    refs = [value for value in (row.get("section"),) if value]
    if with_table and row.get("table"):
        refs.append(str(row["table"]))
    coords = [value for value in (row.get("coords") or []) if value][:coords_limit]
    where = " 与 ".join(refs)
    tail = "、".join(f"`{value}`" for value in coords)
    if where and tail:
        return f"见 {where}（坐标 {tail}）"
    if where:
        return f"见 {where}"
    if tail:
        return f"坐标 {tail}"
    return ""


def design_choice_paragraphs(evidence: Mapping) -> list[str]:
    """The source-structure design paragraphs framed as problem/choice/invariant/consequence/coords."""
    facts = _design_fact_paragraphs(evidence)
    return [facts[key] for key in _FACT_ORDER if key in facts]


def mechanism_design_notes(evidence: Mapping) -> list[str]:
    """Source-grounded design paragraphs for the trade-off section."""
    from ingest import design_causal  # noqa: PLC0415 - avoids an import cycle

    facts = _design_fact_paragraphs(evidence)
    notes: list[str] = []
    if "write_order" in facts:
        notes.append(facts["write_order"])
    mechanisms = [row for row in evidence.get("mechanisms") or [] if isinstance(row, Mapping)]
    candidates = [
        *mechanisms,
        *(row for row in evidence.get("core_mechanisms") or [] if isinstance(row, Mapping)),
    ]
    top = mechanisms[0] if mechanisms else (candidates[0] if candidates else None)
    if top is not None:
        persistence = persistence_motivation(evidence, top)
        if persistence:
            notes.append(persistence)
    if "meta_rotation" in facts:
        notes.append(facts["meta_rotation"])
    contract = design_causal.concurrency_contract_note(evidence)
    if contract:
        notes.append(contract)
    if "failure_rollback" in facts:
        notes.append(facts["failure_rollback"])
    if "callback" in facts:
        notes.append(facts["callback"])
    assertion = assertion_field_motivation(evidence)
    if assertion:
        notes.append(assertion)
    if "initialization" in facts:
        notes.append(facts["initialization"])
    lifecycle_notes = [
        *close_lifecycle_notes(evidence),
        *lifecycle_and_read_path_notes(evidence),
    ]
    if "lock_contract" in facts:
        lifecycle_notes = [note for note in lifecycle_notes if not note.startswith("锁契约：")]
        notes.append(facts["lock_contract"])
    notes.extend(lifecycle_notes)
    return notes
