#!/usr/bin/env python3
"""Causal design notes grounded in mechanism order, source notes and call contracts.

Split from `design_rationale.py` so each module stays reviewable: these helpers read
mechanism analyses, sibling-file source notes and core mechanism bodies, and explain
commit write order, dual meta-page rotation and channel-returning APIs without inventing
a reason the source does not state.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from ingest.design_rationale import (
    _analysis,
    _anchor_line,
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


def commit_order_reason(item: Mapping) -> str:
    """Why the data-write phase runs before the meta-write phase, from the code order."""
    analysis = _analysis(item)
    main = [
        row
        for row in _rows(analysis, "main")
        if str(row.get("call") or "") and not row.get("argument")
    ]
    writes = [
        row
        for row in main
        if re.search(r"write", str(row.get("call") or ""), re.I)
        and not re.search(r"meta", str(row.get("call") or ""), re.I)
    ]
    metas = [
        row
        for row in main
        if re.search(r"write.*meta|meta.*write", str(row.get("call") or ""), re.I)
    ]
    if not writes or not metas:
        return ""
    write_row, meta_row = writes[-1], metas[0]
    write_line = _anchor_line(write_row.get("anchor"))[1]
    meta_line = _anchor_line(meta_row.get("anchor"))[1]
    if write_line <= 0 or meta_line <= 0 or write_line >= meta_line:
        return ""
    changed: list[str] = []
    for row in _rows(analysis, "changes"):
        target = str(row.get("target") or "")
        line = _anchor_line(row.get("anchor"))[1]
        if "meta" in target.lower() and 0 < line < write_line:
            anchor = str(row.get("anchor") or "")
            changed.append(f"`{target}`" + (f"（`{anchor}`）" if anchor else ""))
    write_call = str(write_row.get("call") or "")
    meta_call = str(meta_row.get("call") or "")
    sentences = [
        f"写盘顺序：`{write_call}`（`{write_row.get('anchor')}`）在 "
        f"`{meta_call}`（`{meta_row.get('anchor')}`）之前。"
    ]
    if changed:
        sentences.append("写盘前，源码已更新 " + "、".join(changed[:3]) + " 等 meta 字段。")
    notes = []
    for row in (write_row, meta_row):
        note = _first_sentence(row.get("note"))
        if note:
            notes.append(f"`{str(row.get('call') or '')}` 的注释是「{note}」")
    if notes:
        sentences.append("；".join(notes) + "。")
    sentences.append(
        f"先写数据页、最后由 `{meta_call}` 写 meta；因此 meta 页在落盘时指向已经写出的数据页。"
    )
    return "".join(sentences)


def meta_page_rotation_note(evidence: Mapping) -> str:
    """Dual meta-page rotation from a meta writer's page-id rule and reader comment."""
    source_notes = [row for row in (evidence.get("source_notes") or []) if isinstance(row, Mapping)]
    rotation = None
    rotation_row = None
    for note in source_notes:
        analysis = note.get("body_analysis")
        if not isinstance(analysis, Mapping):
            continue
        for row in _rows(analysis, "changes"):
            value = str(row.get("value") or "")
            if re.search(r"%\s*2", value) and "txid" in value.lower():
                rotation, rotation_row = note, row
                break
        if rotation is not None:
            break
    meta_call = ""
    meta_text = ""
    meta_anchor = ""
    for note in source_notes:
        call = str(note.get("call") or "")
        if call.rsplit(".", 1)[-1].lower() != "meta":
            continue
        analysis = note.get("body_analysis")
        if not isinstance(analysis, Mapping):
            continue
        for key in ("conditions", "main", "conditional"):
            for row in _rows(analysis, key):
                text = _first_sentence(row.get("note"))
                if text and ("txid" in text.lower() or "meta" in text.lower()):
                    meta_call, meta_text = str(note.get("call") or ""), text
                    words = text.split()[:4]
                    pattern = r"\s+".join(re.escape(word) for word in words)
                    meta_anchor = _body_anchor_line(
                        note.get("anchor"), note.get("body"), pattern
                    ) or str(row.get("anchor") or "")
                    break
            if meta_text:
                break
        if meta_text:
            break
    if rotation is None and not meta_text:
        return ""
    parts: list[str] = []
    if rotation is not None and rotation_row is not None:
        parts.append(
            f"`{rotation.get('call')}` 把 `{rotation_row.get('target')}` 设为 "
            f"`{rotation_row.get('value')}`（`{rotation_row.get('anchor')}`）"
        )
    if meta_text:
        where = f"（`{meta_anchor}`）" if meta_anchor else ""
        parts.append(f"`{meta_call}` 的注释写明「{meta_text}」{where}")
    if not parts:
        return ""
    lead = "双 meta 页轮换：" if rotation is not None else "meta 页选择："
    return lead + "；".join(parts) + "。"


def concurrency_contract_note(evidence: Mapping) -> str:
    """Channel-returning API and its caller contract, from signatures and call sites."""
    evidence_rows = [
        *(row for row in (evidence.get("core_mechanisms") or []) if isinstance(row, Mapping)),
        *(row for row in (evidence.get("source_notes") or []) if isinstance(row, Mapping)),
    ]
    producer = None
    producer_body = ""
    spawn = ""
    for row in evidence_rows:
        body = str(row.get("entry_body") or row.get("body") or "")
        first = body.splitlines()[0] if body else ""
        if "func" not in first or "chan" not in first:
            continue
        match = re.search(r"\bgo\s+([A-Za-z_][\w.]*)\s*\(", body)
        if not match:
            continue
        producer, producer_body, spawn = row, body, match.group(1)
        break
    if producer is None:
        return ""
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
    ret = (
        f"`{symbol}`（`{anchor}`）返回 `{chan_type or '<-chan'}`"
        if chan_type
        else f"`{symbol}`（`{anchor}`）返回 channel"
    )
    sentence = f"并发契约：{ret}，入口在 `{chan_anchor}` 创建 channel 并以 `go {spawn}` 在 goroutine 中运行（`{spawn_anchor or anchor}`），随后把 channel 返回给调用方。"
    consumers = [
        row
        for row in (evidence.get("mechanisms") or [])
        if isinstance(row, Mapping) and row is not producer
    ]
    consumes = ""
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
            cond_text = (
                f"条件 `{condition}`" + (f"（`{cond_anchor}`）" if cond_anchor else "") + " 成立时"
                if condition
                else ""
            )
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
            consumes = (
                f"`{entry}` 在{cond_text}从该 channel 逐条读取错误直到 channel 关闭，并在{tail}"
                + note_text
                + "。"
            )
            break
        if consumes:
            break
    return sentence + consumes
