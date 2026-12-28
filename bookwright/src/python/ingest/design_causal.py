#!/usr/bin/env python3
"""Causal design notes grounded in mechanism order, source notes and call contracts.

Split from `design_rationale.py` so each module stays reviewable: these helpers read
mechanism analyses, sibling-file source notes and core mechanism bodies, and explain
commit write order, dual meta-page rotation and channel-returning APIs without inventing
a reason the source does not state.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from ingest.design_rationale import (
    _analysis,
    _anchor_line,
    _design_choice_paragraph,
    _evidence_analyses,
    _first_sentence,
    _rows,
)


def _body_anchor_line(anchor: object, body: object, pattern: str) -> str:
    """Absolute coordinate of the first body line matching ``pattern``."""
    rel, base = _anchor_line(anchor)
    if not rel or base <= 0:
        return ""
    for index, line in enumerate(str(body or "").splitlines()):
        if re.search(pattern, line):
            return f"{rel}:{base + index}"
    return ""


def _comment_claims_first_only(note: str) -> bool:
    text = " ".join(str(note or "").split())
    return bool(re.search(r"\bonly\s+the\s+first\b[^.]*\b(?:error|failure)", text, re.I))


def _collects_all_errors(body: str) -> bool:
    source = str(body or "")
    return bool(
        re.search(r"\bappend\s*\([^)]*errs?\b", source)
        and re.search(r"\b(?:Join|join)\s*\(", source)
    )


def _span_anchor(start: str, end: str) -> str:
    rel_s, sep_s, line_s = str(start or "").rpartition(":")
    rel_e, sep_e, line_e = str(end or "").rpartition(":")
    if sep_s and sep_e and rel_s == rel_e and line_s.isdigit() and line_e.isdigit():
        if line_s != line_e:
            return f"`{rel_s}:{line_s}-{line_e}`"
    return f"`{end}`" if end else ""


def _write_meta_rows(analysis: Mapping) -> tuple[list[Mapping], list[Mapping], str]:
    main = [
        row
        for row in _rows(analysis, "main")
        if str(row.get("call") or "") and not row.get("argument")
    ]
    meta_word = r"meta|metadata|header|superblock"
    writes = [
        row
        for row in main
        if re.search(r"write|store|save|flush|persist", str(row.get("call") or ""), re.I)
        and not re.search(meta_word, str(row.get("call") or ""), re.I)
    ]
    metas = [
        row
        for row in main
        if re.search(
            rf"(?:write|store|save|flush|persist).{{0,24}}(?:{meta_word})"
            rf"|(?:{meta_word}).{{0,24}}(?:write|store|save|flush|persist)",
            str(row.get("call") or ""),
            re.I,
        )
    ]
    return writes, metas, meta_word


def commit_order_reason(item: Mapping) -> str:
    """Why the data-write phase runs before the meta-write phase, from the code order."""
    analysis = _analysis(item)
    writes, metas, meta_word = _write_meta_rows(analysis)
    if not writes or not metas:
        return ""
    write_row, meta_row = writes[-1], metas[0]
    write_line = _anchor_line(write_row.get("anchor"))[1]
    meta_line = _anchor_line(meta_row.get("anchor"))[1]
    if write_line <= 0 or meta_line <= 0 or write_line >= meta_line:
        return ""
    changed: list[str] = []
    coordinates: list[object] = [
        write_row.get("anchor"),
        meta_row.get("anchor"),
    ]
    for row in _rows(analysis, "changes"):
        target = str(row.get("target") or "")
        line = _anchor_line(row.get("anchor"))[1]
        if re.search(meta_word, target, re.I) and 0 < line < write_line:
            anchor = str(row.get("anchor") or "")
            changed.append(f"`{target}`" + (f"（`{anchor}`）" if anchor else ""))
            coordinates.append(anchor)
    write_call = str(write_row.get("call") or "")
    meta_call = str(meta_row.get("call") or "")
    choice = (
        f"`{write_call}`（`{write_row.get('anchor')}`）先于 "
        f"`{meta_call}`（`{meta_row.get('anchor')}`）执行"
    )
    if changed:
        choice += "；写盘前，源码已更新 " + "、".join(changed[:3]) + " 等 meta 字段"
    notes: list[str] = []
    for row in (write_row, meta_row):
        note = _first_sentence(row.get("note"))
        if note:
            notes.append(f"`{str(row.get('call') or '')}` 调用处注释是「{note}」")
        coordinates.append(row.get("note_anchor"))
    if notes:
        choice += "；" + "；".join(notes)
    return _design_choice_paragraph(
        lead="写盘顺序：",
        problem="崩溃恢复时恢复逻辑只能按 meta 页定位已经写出的数据页，因此数据页必须先于 meta 页落盘",
        choice=choice,
        invariant=(
            f"`{meta_call}` 落盘时其指向的数据页已经写出：先写数据页、最后由 "
            f"`{meta_call}` 写 meta；因此 meta 页在落盘时指向已经写出的数据页"
        ),
        consequence=(
            "若 meta 页先落盘或中途崩溃，恢复时会按 meta 页读到尚未写出的数据页，"
            "留下指向未写完数据的悬空引用"
        ),
        coordinates=coordinates,
    )


def meta_page_rotation_note(evidence: Mapping) -> str:
    """Dual meta-page rotation and validation selection from a writer's rule and reader comment."""
    source_notes = [row for row in (evidence.get("source_notes") or []) if isinstance(row, Mapping)]
    rotation = None
    rotation_row = None
    for note in source_notes:
        analysis = note.get("body_analysis")
        if not isinstance(analysis, Mapping) or not analysis:
            analysis = _analysis(note)
        if not analysis:
            continue
        for row in _rows(analysis, "changes"):
            value = str(row.get("value") or "")
            target = str(row.get("target") or "")
            if re.search(r"%\s*2", value) and "txid" in (value + target).lower():
                rotation, rotation_row = note, row
                break
        if rotation is not None:
            break
    meta_call = ""
    meta_text = ""
    meta_anchor = ""
    meta_condition = ""
    meta_condition_anchor = ""
    validate_calls: list[tuple[str, str]] = []
    ordered_notes = sorted(
        source_notes,
        key=lambda note: (
            0 if str(note.get("call") or "").rsplit(".", 1)[-1].lower() == "meta" else 1
        ),
    )
    for note in ordered_notes:
        call = str(note.get("call") or "")
        short = call.rsplit(".", 1)[-1].lower()
        analysis = note.get("body_analysis")
        if not isinstance(analysis, Mapping) or not analysis:
            analysis = _analysis(note)
        if not analysis:
            continue
        meta_like = "meta" in short or any(
            "txid" in str(row.get("condition") or "").lower()
            for row in _rows(analysis, "conditions")
        )
        if not meta_like:
            continue
        for key in ("conditions", "main", "conditional"):
            for row in _rows(analysis, key):
                text = _first_sentence(row.get("note"))
                condition = " ".join(str(row.get("condition") or "").split())
                if not text or not re.search(r"txid|meta|valid", text, re.I):
                    continue
                meta_call, meta_text = call, text
                words = text.split()[:4]
                pattern = r"\s+".join(re.escape(word) for word in words)
                meta_anchor = _body_anchor_line(
                    note.get("anchor"), note.get("body") or note.get("entry_body"), pattern
                ) or str(row.get("anchor") or "")
                if "txid" in condition.lower():
                    meta_condition = condition
                    meta_condition_anchor = str(row.get("anchor") or "")
                break
            if meta_text:
                break
        if meta_text:
            break
    for note in ordered_notes:
        analysis = note.get("body_analysis")
        if not isinstance(analysis, Mapping) or not analysis:
            analysis = _analysis(note)
        if not analysis:
            continue
        for key in ("main", "conditional"):
            for row in _rows(analysis, key):
                call = str(row.get("call") or "")
                if not re.search(r"valid|verify|check", call, re.I):
                    continue
                anchor = str(row.get("anchor") or "")
                if call and (call, anchor) not in validate_calls:
                    validate_calls.append((call, anchor))
            if validate_calls:
                break
        if validate_calls:
            break
    if rotation is None and not meta_text:
        return ""
    choice_bits: list[str] = []
    coordinates: list[object] = []
    if rotation is not None and rotation_row is not None:
        rotation_anchor = str(rotation_row.get("anchor") or "")
        choice_bits.append(
            f"`{rotation.get('call')}` 把 `{rotation_row.get('target')}` 设为 "
            f"`{rotation_row.get('value')}`（`{rotation_anchor}`），按 txid 在两份 meta 页之间交替选择写入页"
        )
        coordinates.append(rotation_anchor)
    if meta_text:
        where = f"（`{meta_anchor}`）" if meta_anchor else ""
        choice_bits.append(f"`{meta_call}` 的注释写明「{meta_text}」{where}")
        coordinates.extend([meta_anchor, meta_condition_anchor])
    if meta_condition:
        choice_bits.append(
            f"读取时按条件 `{meta_condition}`（`{meta_condition_anchor}`）比较两份页的 txid，选更高的一页"
        )
    if validate_calls:
        shown = "、".join(
            f"`{call}`" + (f"（`{anchor}`）" if anchor else "")
            for call, anchor in validate_calls[:3]
        )
        choice_bits.append(f"再调用 {shown} 校验，失败则回退另一页")
        coordinates.extend(anchor for _call, anchor in validate_calls[:3])
    if not choice_bits:
        return ""
    lead = "双 meta 页轮换：" if rotation is not None else "meta 页选择："
    return _design_choice_paragraph(
        lead=lead,
        problem="单份 meta 页在写入中途崩溃会失去唯一可用元数据，需要在两份 meta 页之间保留上一版本的可用副本",
        choice="；".join(choice_bits),
        invariant=(
            "每个事务只覆盖两份 meta 页中的一份，另一份保留上一 txid 的可用状态；"
            "读取时选 txid 最高且通过校验的一页"
        ),
        consequence=(
            "若两页同时被覆盖或跳过校验只取固定页，崩溃后可能丢失上一可用版本，"
            "或选中校验失败的半写页"
        ),
        coordinates=coordinates,
    )


def _find_close_callback(
    analysis: Mapping, close_re: re.Pattern, callback_re: re.Pattern
) -> tuple[Mapping, tuple[Mapping, str, str]] | None:
    main = sorted(_rows(analysis, "main"), key=lambda row: _anchor_line(row.get("anchor"))[1])
    close_rows = [row for row in main if close_re.search(str(row.get("call") or ""))]
    if not close_rows:
        all_rows = sorted(
            [*_rows(analysis, "main"), *_rows(analysis, "conditional")],
            key=lambda row: _anchor_line(row.get("anchor"))[1],
        )
        close_rows = [row for row in all_rows if close_re.search(str(row.get("call") or ""))]
    if not close_rows:
        return None
    close_row = close_rows[-1]
    close_line = _anchor_line(close_row.get("anchor"))[1]
    callbacks: list[tuple[Mapping, str, str]] = []
    for row in _rows(analysis, "conditional"):
        if not row.get("loop") and not re.match(r"\s*for\b", str(row.get("condition") or "")):
            continue
        line = _anchor_line(row.get("anchor"))[1]
        if close_line > 0 and line > 0 and line <= close_line:
            continue
        condition = " ".join(str(row.get("condition") or "").split())
        note = str(row.get("note") or "")
        signal = f"{condition} {note} {row.get('call') or ''}"
        locks_removed = bool(
            re.search(r"locks? (?:have been|has been|were|are) removed|after .*close", note, re.I)
        )
        if not callback_re.search(signal) and not locks_removed:
            continue
        callbacks.append((row, condition, note))
    if not callbacks:
        for row in _rows(analysis, "loops"):
            condition = " ".join(str(row.get("condition") or "").split())
            line = _anchor_line(row.get("anchor"))[1]
            if close_line > 0 and line > 0 and line <= close_line:
                continue
            if callback_re.search(condition):
                callbacks.append((row, condition, str(row.get("note") or "")))
    if not callbacks:
        return None
    return close_row, callbacks[0]


def close_callback_note(evidence: Mapping) -> str:
    """Commit-style callbacks that run only after the close step releases its locks."""
    close_re = re.compile(r"(?:^|[._])(?:close|cleanup|finalize|finish|release|teardown)$", re.I)
    callback_re = re.compile(
        r"handler|callback|hook|listener|\bfn\b|callbacks|handlers",
        re.I,
    )
    for name, _item, analysis in _evidence_analyses(evidence):
        found = _find_close_callback(analysis, close_re, callback_re)
        if found is None:
            continue
        close_row, (cb_row, cb_condition, cb_note) = found
        close_call = str(close_row.get("call") or "")
        close_anchor = str(close_row.get("anchor") or "")
        close_note = _first_sentence(close_row.get("note"))
        close_note_anchor = str(close_row.get("note_anchor") or "")
        if close_note and close_note_anchor and close_anchor:
            note_line = _anchor_line(close_note_anchor)[1]
            close_line_no = _anchor_line(close_anchor)[1]
            if note_line > 0 and close_line_no > 0 and note_line != close_line_no - 1:
                close_note = ""
        cb_call = str(cb_row.get("call") or "")
        cb_anchor = str(cb_row.get("anchor") or "")
        cb_quote = _first_sentence(cb_note)
        cb_note_anchor = str(cb_row.get("note_anchor") or "")
        entry = name
        choice = (
            f"`{entry}` 的回调在 `{close_call}` 之后执行：先调用 `{close_call}`"
            f"（`{close_anchor}`"
            + (f"，注释「{close_note}」" if close_note else "")
            + "）完成收束与锁释放，再在循环 "
            f"`{cb_condition}`（`{cb_anchor}`）中调用回调"
            + (f" `{cb_call}`" if cb_call else "")
            + (f"（注释「{cb_quote}」）" if cb_quote else "")
        )
        return _design_choice_paragraph(
            lead="回调时机：",
            problem="提交回调若在锁仍被持有或事务尚未收束时运行，会重入未释放的锁并看到未完成状态",
            choice=choice,
            invariant=f"回调在 `{close_call}` 完成之后执行，此时事务已关闭、锁已释放，回调可安全发起新的读写",
            consequence=(
                f"若把回调放在 `{close_call}` 之前，锁尚未释放，回调重入同一存储会被阻塞或死锁，"
                "或读到未收束的事务视图"
            ),
            coordinates=[close_anchor, close_note_anchor, cb_anchor, cb_note_anchor],
        )
    return ""


def _concurrency_producer(evidence: Mapping) -> tuple[Mapping, str, str] | None:
    evidence_rows = [
        *(row for row in (evidence.get("core_mechanisms") or []) if isinstance(row, Mapping)),
        *(row for row in (evidence.get("source_notes") or []) if isinstance(row, Mapping)),
    ]
    for row in evidence_rows:
        body = str(row.get("entry_body") or row.get("body") or "")
        first = body.splitlines()[0] if body else ""
        if "func" not in first or "chan" not in first:
            continue
        match = re.search(r"\bgo\s+([A-Za-z_][\w.]*)\s*\(", body)
        if not match:
            continue
        return row, body, match.group(1)
    return None


def concurrency_contract_note(evidence: Mapping) -> str:
    """Channel-returning API and its caller contract, from signatures and call sites."""
    found = _concurrency_producer(evidence)
    if found is None:
        return ""
    producer, producer_body, spawn = found
    symbol = str(producer.get("symbol") or producer.get("call") or "")
    short = symbol.rsplit(".", 1)[-1]
    anchor = str(producer.get("anchor") or "")
    first_line = producer_body.splitlines()[0].strip()
    chan_type = ""
    chan_match = re.search(r"(<*-?\s*chan\s+\w+|chan\s+\w+)", first_line)
    if chan_match:
        chan_type = chan_match.group(1).replace("->", "")
    spawn_anchor = _body_anchor_line(anchor, producer_body, rf"\bgo\s+{re.escape(spawn)}\s*\(")
    chan_anchor = _body_anchor_line(anchor, producer_body, r"(?:make|new)\s*\(?\s*chan\b") or anchor
    ret = f"`{symbol}` 返回 `{chan_type or '<-chan'}`" if chan_type else f"`{symbol}` 返回 channel"
    sentence = f"并发契约：{ret}，入口在 `{chan_anchor}` 创建 channel 并以 `go {spawn}` 在 goroutine 中运行（`{spawn_anchor or anchor}`），随后把 channel 返回给调用方。"
    consumers = [
        row
        for row in (evidence.get("mechanisms") or [])
        if isinstance(row, Mapping) and row is not producer
    ]
    return sentence + _consumer_contract(consumers, short)


def _consumer_contract(consumers: Sequence[Mapping], short: str) -> str:
    for consumer in consumers:
        analysis = _analysis(consumer)
        body = str(consumer.get("entry_body") or consumer.get("body") or "")
        for row in [*_rows(analysis, "conditional"), *_rows(analysis, "main")]:
            call = str(row.get("call") or "")
            if call.rsplit(".", 1)[-1] != short:
                continue
            condition = " ".join(str(row.get("condition") or "").split())
            cond_anchor = ""
            for site in _rows(analysis, "conditions"):
                if " ".join(str(site.get("condition") or "").split()) == condition:
                    cond_anchor = str(site.get("anchor") or "")
                    break
            note = " ".join(str(row.get("note") or "").split())
            panic_anchor = ""
            panic_text = ""
            for error in _rows(analysis, "errors"):
                text = str(error.get("text") or "")
                if "panic" in text.lower():
                    panic_anchor = str(error.get("anchor") or "")
                    panic_text = " ".join(text.split())
                    break
            if not body or "<-" not in body:
                continue
            entry = str(consumer.get("entry") or consumer.get("symbol") or "")
            cond_text = ""
            if condition:
                cond_text = f"条件 `{condition}`" + (f"（`{cond_anchor}`）" if cond_anchor else "") + " 成立时"
            contradiction = bool(
                note and _comment_claims_first_only(note) and _collects_all_errors(body)
            )
            if contradiction:
                tail = "有错时 panic 终止提交"
                collect_anchor = _body_anchor_line(
                    consumer.get("anchor") or consumer.get("entry_anchor"), body, r"\bappend\s*\("
                )
                span = (
                    _span_anchor(collect_anchor, panic_anchor)
                    if collect_anchor
                    else f"`{panic_anchor}`"
                )
                detail = f"`{panic_text}`" if panic_text else "panic"
                note_text = (
                    f"；注释称只报告首个错误，但实际实现（{span}）收集全部错误并拼接后 "
                    f"{detail}，注释与实际实现不一致，以代码为准"
                )
            else:
                tail = (
                    f"有错时 panic 终止提交（`{panic_anchor}`）"
                    if panic_anchor
                    else "有错时终止提交"
                )
                note_text = f"；注释写明「{note}」" if note else ""
            return (
                f"`{entry}` 在{cond_text}从该 channel 逐条读取错误直到 channel 关闭，并在{tail}"
                + note_text
                + "。"
            )
    return ""
