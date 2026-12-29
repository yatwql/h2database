#!/usr/bin/env python3
"""Lifecycle, lock and dirty-cache notes derived from the evidence bodies.

Split out of `design_rationale.py` so that module stays within the file-length
budget: every sentence here reads a recorded body analysis (`Tx.init`, `Tx.close`,
`Tx.page`, helper locks) and states only what those bodies show.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from ingest import mechanism_dossier
from lib import _prose_format


def _analysis(item: Mapping) -> dict:
    analysis = item.get("body_analysis")
    if isinstance(analysis, Mapping) and analysis:
        return dict(analysis)
    anchor = str(item.get("entry_anchor") or item.get("entry") or "")
    return mechanism_dossier.analyze_body(
        str(item.get("entry_body") or ""), anchor, limit=10, change_limit=32
    )


def _rows(analysis: Mapping, key: str) -> list[Mapping]:
    return [row for row in (analysis.get(key) or []) if isinstance(row, Mapping)]


def _anchor_line(anchor: object) -> tuple[str, int]:
    rel, sep, line = str(anchor or "").rpartition(":")
    if not sep or not line.isdigit():
        return str(anchor or ""), -1
    return rel, int(line)


def _call_parts(name: object) -> set[str]:
    return set(mechanism_dossier.mechanism_name_parts(name))


def _clean_condition(value: object) -> str:
    return " ".join(str(value or "").split())


def _change_label(row: Mapping) -> str:
    target = str(row.get("target") or "")
    operator = str(row.get("operator") or "")
    value = str(row.get("value") or "")
    return f"{target} {operator}" + (f" {value}" if value else "")


def _grouped_changes(rows: Sequence[Mapping]) -> list[str]:
    """State writes in source order, grouping adjacent same-root writes into one clause."""
    out: list[str] = []
    index = 0
    while index < len(rows):
        row = rows[index]
        target = str(row.get("target") or "")
        root = target.rsplit(".", 1)[0] if "." in target else target
        group = [row]
        cursor = index + 1
        while cursor < len(rows):
            nxt = rows[cursor]
            nxt_target = str(nxt.get("target") or "")
            if (nxt_target.rsplit(".", 1)[0] if "." in nxt_target else nxt_target) != root:
                break
            line_now = _anchor_line(row.get("anchor"))[1]
            line_nxt = _anchor_line(nxt.get("anchor"))[1]
            if line_nxt - line_now > 4:
                break
            group.append(nxt)
            cursor += 1
        if len(group) > 1:
            first_anchor = str(group[0].get("anchor") or "")
            span = f"（`{first_anchor}`）" if first_anchor else ""
            out.append(f"写入 `{group[0].get('target')}` 等 {len(group)} 项状态{span}")
        else:
            anchor = str(row.get("anchor") or "")
            where = f"（`{anchor}`）" if anchor else ""
            out.append(f"置 `{_change_label(row)}`{where}")
        index = cursor
    return out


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
    conditions = _rows(analysis, "conditions")
    condition = _clean_condition(locks[0].get("condition"))
    cond_anchor = ""
    for site in conditions:
        if _clean_condition(site.get("condition")) == condition:
            cond_anchor = str(site.get("anchor") or "")
            break
    else_rows = [
        row
        for row in _rows(analysis, "conditional")
        if "else" in _clean_condition(row.get("condition")).lower()
    ]
    else_line = min(
        (
            _anchor_line(row.get("anchor"))[1]
            for row in else_rows
            if _anchor_line(row.get("anchor"))[1] > 0
        ),
        default=10**9,
    )
    # One ordered event list for the guarded branch: calls and state writes in source order.
    branch_events: list[tuple[int, int, Mapping]] = []
    for order, row in enumerate(_rows(analysis, "conditional")):
        if condition and _clean_condition(row.get("condition")) != condition:
            continue
        line = _anchor_line(row.get("anchor"))[1]
        if line <= 0:
            continue
        branch_events.append((line, order, {**row, "_kind": "call"}))
    changes = _rows(analysis, "changes")
    for order, row in enumerate(changes):
        line = _anchor_line(row.get("anchor"))[1]
        if line <= 0:
            continue
        if line >= else_line:
            continue
        if condition:
            cond_line = cond_anchor and _anchor_line(cond_anchor)[1]
            if cond_line and line <= cond_line:
                continue
        branch_events.append((line, 1000 + order, {**row, "_kind": "change"}))
    branch_events.sort(key=lambda item: (item[0], item[1]))
    shown: list[str] = []
    pending_changes: list[Mapping] = []
    pending_calls: list[Mapping] = []

    def flush_calls() -> None:
        if not pending_calls:
            return
        groups: list[list[Mapping]] = []
        for row in pending_calls:
            call = str(row.get("call") or "")
            parent = call.rsplit(".", 1)[0] if "." in call else call
            if groups:
                prev_call = str(groups[-1][-1].get("call") or "")
                prev_parent = prev_call.rsplit(".", 1)[0] if "." in prev_call else prev_call
                prev_line = _anchor_line(groups[-1][-1].get("anchor"))[1]
                line = _anchor_line(row.get("anchor"))[1]
                if parent == prev_parent and line - prev_line <= 4:
                    groups[-1].append(row)
                    continue
            groups.append([row])
        for group in groups:
            first_call = str(group[0].get("call") or "")
            if len(group) == 1:
                anchor = "" if "statlock" in first_call else str(group[0].get("anchor") or "")
                shown.append("`" + first_call + "`" + (f"（`{anchor}`）" if anchor else ""))
                continue
            labels = [f"`{first_call}`"]
            parent = first_call.rsplit(".", 1)[0] + "." if "." in first_call else ""
            for row in group[1:]:
                call = str(row.get("call") or "")
                labels.append(f"`{call.rsplit('.', 1)[-1]}`")
            first_anchor = str(group[0].get("anchor") or "")
            span = f"（`{first_anchor}`）" if first_anchor else ""
            shown.append("、".join(labels) + span)
        pending_calls.clear()

    for _line, _order, row in branch_events:
        if row.get("_kind") == "change":
            flush_calls()
            pending_changes.append(row)
            continue
        if pending_changes:
            flush_calls()
            shown.extend(_grouped_changes(pending_changes))
            pending_changes = []
        call = str(row.get("call") or "")
        if not call:
            continue
        pending_calls.append(row)
    if pending_changes:
        flush_calls()
        shown.extend(_grouped_changes(pending_changes))
    flush_calls()
    ordered = _prose_format.sentence_join(shown, end="；")
    if condition:
        sentences: list[str] = [
            f"收束路径：`{entry}` 在条件 `{condition}`"
            + (f"（`{cond_anchor}`）" if cond_anchor else "")
            + "成立时按源码顺序执行 "
            + ordered
            + "。"
        ]
    else:
        sentences = [f"收束路径：`{entry}` 按源码顺序执行 " + ordered + "。"]
    if else_rows:
        call = str(else_rows[0].get("call") or "")
        if call:
            sentences.append(f"另一分支走 `{call}`。")
    cleared = [row for row in changes if _anchor_line(row.get("anchor"))[1] >= else_line]
    if not cleared:
        cleared = [row for row in resets if _anchor_line(row.get("anchor"))[1] >= else_line]
    if cleared:
        parts = []
        for row in cleared[:5]:
            target = str(row.get("target") or "")
            value = " ".join(str(row.get("value") or "").split())
            if value and value.lower() not in {"nil", "null", "none", "{}"}:
                parts.append(f"重置 `{target}` 为 `{value}`")
            else:
                parts.append(f"清空 `{target}`")
        first_anchor = str(cleared[0].get("anchor") or "")
        span = f"（`{first_anchor}`）" if first_anchor else ""
        sentences.append("收尾" + "、".join(parts) + span + "。")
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


def lifecycle_and_read_path_notes(evidence: Mapping) -> list[str]:
    """Grounded lifecycle/read-path/protection semantics for the declared state fields."""
    notes: list[str] = []
    models = [row for row in evidence.get("data_models") or [] if isinstance(row, Mapping)]
    fields: list[tuple[str, Mapping]] = []
    for model in models:
        for field in model.get("fields") or []:
            if isinstance(field, Mapping) and str(field.get("name") or ""):
                fields.append((str(field["name"]), field))
    analyses: list[tuple[str, Mapping]] = []
    seen: set[str] = set()
    for group in ("core_mechanisms", "source_notes"):
        for row in evidence.get(group) or []:
            if not isinstance(row, Mapping):
                continue
            name = str(row.get("symbol") or row.get("call") or row.get("method") or "")
            if not name or name in seen:
                continue
            seen.add(name)
            analysis = row.get("body_analysis")
            if not isinstance(analysis, Mapping) or not analysis:
                analysis = _analysis(row)
            if analysis:
                analyses.append((name, analysis))
    # 1) A guard flag asserted at entry (for example managed transactions).
    for field_name, field in fields:
        field_text = " ".join(
            (field_name, str(field.get("type") or ""), str(field.get("comment") or ""))
        ).lower()
        if not any(
            token in field_text
            for token in ("managed", "guard", "writable", "readonly", "closed", "flag")
        ):
            continue
        pattern = re.compile(
            rf"(?<![A-Za-z0-9_])!?[A-Za-z_][A-Za-z0-9_]*\.{re.escape(field_name)}(?![A-Za-z0-9_])"
        )
        matched: list[str] = []
        for name, analysis in analyses:
            for row in analysis.get("errors") or []:
                text = " ".join(str(row.get("text") or "").split())
                if not text or not pattern.search(text):
                    continue
                if name not in matched:
                    matched.append(name)
        if not matched:
            continue
        anchor = str(field.get("anchor") or "")
        where = f"（`{anchor}`）" if anchor else ""
        notes.append(
            f"受管标记：字段 `{field_name}`{where} 在入口断言中被检查，"
            + "、".join(f"`{name}`" for name in matched[:2])
            + " 的断言据此直接拒绝该调用；该标记由外层托管路径设置，事务自身不再执行被禁止的提交或回滚。"
        )
        break
    # 2) The dirty-page cache and the read path that checks it before map/mmap access.
    cache_field: tuple[str, Mapping] | None = None
    for field_name, field in fields:
        declared = str(field.get("type") or "").lower()
        if "map" not in declared and "[]" not in declared:
            continue
        semantics = " ".join(
            (field_name, str(field.get("type") or ""), str(field.get("comment") or ""))
        ).lower()
        if not (
            field_name.lower() in {"pages", "dirtypages", "pagecache"}
            or re.search(r"dirty\s*pages?|脏页", semantics)
        ):
            continue
        cache_field = (field_name, field)
        break
    if cache_field is not None:
        field_name, field = cache_field
        writes: list[str] = []
        for name, analysis in analyses:
            for row in analysis.get("changes") or []:
                target = str(row.get("target") or "")
                if field_name not in target:
                    continue
                anchor = str(row.get("anchor") or "")
                value = str(row.get("value") or "")
                operator = str(row.get("operator") or "")
                text = f"`{target}` {operator}" + (
                    f" `{value}`" if value and " " not in value else (f" {value}" if value else "")
                )
                where = f"（`{anchor}`）" if anchor else ""
                item = f"`{name}` 中写 {text}{where}"
                if item not in writes:
                    writes.append(item)
        read_path = ""
        for name, analysis in analyses:
            conditions = [
                row
                for row in analysis.get("conditions") or []
                if field_name in str(row.get("condition") or "")
            ]
            main = [row for row in analysis.get("main") or [] if str(row.get("call") or "")]
            if not conditions or not main:
                continue
            cond = _clean_condition(conditions[0].get("condition"))
            cond_anchor = str(conditions[0].get("anchor") or "")
            call = str(main[0].get("call") or "")
            call_anchor = str(main[0].get("anchor") or "")
            anchor = str(analysis.get("source_anchor") or "")
            read_path = (
                f"`{name}` 先检查条件 `{cond}`"
                + (f"（`{cond_anchor}`）" if cond_anchor else "")
                + f"，命中缓存直接返回；未命中才调用 `{call}`"
                + (f"（`{call_anchor}`）" if call_anchor else "")
                + " 读取页数据。"
            )
            break
        anchor = str(field.get("anchor") or "")
        where = f"（`{anchor}`）" if anchor else ""
        declared = str(field.get("type") or "").strip()
        comment = " ".join(str(field.get("comment") or "").split())
        duty = comment or "记录本事务分配过的页"
        type_note = f"（`{declared}`）" if declared else ""
        parts = [f"脏页缓存：字段 `{field_name}`{where}{type_note}{duty}"]
        if writes:
            parts.append("，".join(writes[:3]))
        sentence = "；".join(parts) + "。" + read_path
        if sentence.strip():
            notes.append(sentence)
    # 3) Lock release points observed in the selected methods.
    lock_rows: list[tuple[str, Mapping, str]] = []
    for name, analysis in analyses:
        for row in [*(analysis.get("main") or []), *(analysis.get("conditional") or [])]:
            call = str(row.get("call") or "")
            low = call.lower()
            if "unlock" not in low:
                continue
            if not any(token in low for token in ("rwlock", "mmaplock", "rwmutex")):
                continue
            lock_rows.append((name, row, call))
    if lock_rows:
        bits: list[str] = []
        seen_locks: set[str] = set()
        for name, row, call in lock_rows:
            key = f"{name}:{call}"
            if key in seen_locks:
                continue
            seen_locks.add(key)
            anchor = str(row.get("anchor") or "")
            condition = _clean_condition(row.get("condition"))
            cond_text = f"在条件 `{condition}` 下" if condition else ""
            bits.append(
                f"`{name}` {cond_text}调用 `{call}`" + (f"（`{anchor}`）" if anchor else "")
            )
        if bits:
            notes.append(
                "锁契约："
                + "；".join(bits[:3])
                + "。写事务与只读事务分别在关闭路径释放写锁与 mmap 读锁；漏掉收束会让后续写事务或 mmap 重映射被阻塞。"
            )
    return notes
