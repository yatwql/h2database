#!/usr/bin/env python3
"""Deterministic structured fallback draft for chapter authoring."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest.chapter_author_context import _unique

SCHEMA = 1
MECHANISM_MIN = 2
MECHANISM_MAX = 3
PARAGRAPH_MIN = 60


def _fact_anchor(context: dict, rows_key: str) -> str:
    for row in (context.get("facts") or {}).get(rows_key) or []:
        if not isinstance(row, dict):
            continue
        for key in ("anchor", "entry_anchor", "sink_anchor"):
            value = str(row.get(key) or "").strip()
            if value:
                return value
    anchors = context.get("constraints", {}).get("anchors") or []
    return str(anchors[0]) if anchors else ""


def _fallback_mechanisms(context: dict) -> list[dict]:
    facts = context.get("facts") or {}
    allowed = set(context.get("constraints", {}).get("symbols") or [])
    out: list[dict] = []
    seen: set[str] = set()
    seen_anchors: set[str] = set()

    def add(entry: str, anchor: str, why: str) -> bool:
        entry = str(entry or "").strip()
        anchor = str(anchor or "").strip()
        if not entry or not anchor or entry in seen or anchor in seen_anchors:
            return False
        seen.add(entry)
        seen_anchors.add(anchor)
        out.append({"entry": entry, "anchor": anchor, "why": why})
        return True

    for row in facts.get("mechanism_candidates") or []:
        if len(out) >= MECHANISM_MAX:
            break
        anchor = str(row.get("anchor") or "")
        entry = str(row.get("entry") or row.get("name") or "")
        add(entry, anchor, f"源码证据在 `{anchor}` 记录 `{entry}` 的入口与后续调用，构成主机制。")
    for row in facts.get("paths") or []:
        if len(out) >= MECHANISM_MIN or not isinstance(row, dict):
            continue
        for entry_key, anchor_key in (("entry", "entry_anchor"), ("sink", "sink_anchor")):
            if len(out) >= MECHANISM_MIN:
                break
            entry = str(row.get(entry_key) or "")
            if allowed and entry not in allowed:
                continue
            anchor = str(row.get(anchor_key) or "")
            add(
                entry,
                anchor,
                f"源码调用路径在 `{anchor}` 记录 `{entry}`，构成主机制的一条入口或落点。",
            )
    for unit in facts.get("units") or []:
        if len(out) >= MECHANISM_MIN or not isinstance(unit, dict):
            continue
        entry = str(unit.get("name") or unit.get("symbol") or "")
        anchor = str(unit.get("anchor") or "")
        add(entry, anchor, f"源码证据以 `{anchor}` 的核心单元为入口，作为本章主机制的依据。")
    return out


def _fallback_symbol(context: dict) -> str:
    for mech in _fallback_mechanisms(context):
        return str(mech["entry"])
    symbols = context.get("constraints", {}).get("symbols") or []
    return str(symbols[0]) if symbols else ""


def _fallback_overview(context: dict) -> tuple[str, list[str]]:
    counts = (context.get("facts") or {}).get("counts") or {}
    units = (context.get("facts") or {}).get("units") or []
    parts: list[str] = []
    packages = counts.get("packages")
    unit_count = counts.get("units", counts.get("core_units"))
    entries = counts.get("public_entries")
    if packages is not None and unit_count is not None and entries is not None:
        parts.append(
            f"本章覆盖 {packages} 个源码包、{unit_count} 个核心单元，公开入口合计 {entries} 个。"
        )
    refs: list[str] = []
    for unit in units[:2]:
        if not isinstance(unit, dict):
            continue
        name = str(unit.get("name") or "").strip()
        anchor = str(unit.get("anchor") or "").strip()
        if name and anchor:
            parts.append(
                f"`{name}`（`{anchor}`）承担本章的核心职责，其声明与公开入口以该坐标为准。"
            )
            refs.extend([name, anchor])
    if not parts:
        anchor = _fact_anchor(context, "units")
        parts.append(f"本章按源码证据 `{anchor}` 组织核心单元与职责边界。")
        refs.append(anchor)
    text = "".join(parts)
    if len(text) < PARAGRAPH_MIN:
        symbol = _fallback_symbol(context)
        anchor = refs[-1] if refs else _fact_anchor(context, "units")
        text += f"读者可沿 `{symbol}`（`{anchor}`）核对职责边界与调用顺序。"
        refs.extend([symbol, anchor])
    return text, _unique(refs)


def _fallback_mechanism_text(context: dict) -> tuple[str, list[str]]:
    mechs = _fallback_mechanisms(context)
    entries = [f"`{row['entry']}`（`{row['anchor']}`）" for row in mechs]
    counts = (context.get("facts") or {}).get("counts") or {}
    text = "源码主机制可从入口到落点的调用关系核对：" + "、".join(entries) + "。"
    refs = [row[key] for row in mechs for key in ("entry", "anchor")]
    paths = counts.get("paths")
    if paths is not None:
        text += f"证据共记录 {paths} 条调用路径，阅读时应沿入口坐标核对每一步调用与落点。"
    if len(text) < PARAGRAPH_MIN and mechs:
        text += f"每一步的落点与失败分支均以 `{mechs[0]['anchor']}` 附近的源码为准。"
    return text, _unique(refs)


def _fallback_risk_text(context: dict) -> tuple[str, list[str]]:
    anchor = (
        _fact_anchor(context, "invariants")
        or _fact_anchor(context, "failures")
        or _fact_anchor(context, "units")
    )
    symbol = _fallback_symbol(context)
    counts = (context.get("facts") or {}).get("counts") or {}
    text = (
        f"源码证据在 `{anchor}` 记录了约束或失败路径，实现围绕 `{symbol}` 组织调用顺序；"
        "取舍的代价在于调用方必须同时核对失败分支与清理步骤，不能只看成功路径。"
    )
    failures = counts.get("failures")
    if failures is not None and len(text) < PARAGRAPH_MIN:
        text += f"源码清单共记录 {failures} 条失败入口，需逐条核对坐标。"
    return text, _unique([anchor, symbol])


def _fallback_question(context: dict) -> dict:
    mechs = _fallback_mechanisms(context)
    first = (
        mechs[0]
        if mechs
        else {"entry": _fallback_symbol(context), "anchor": _fact_anchor(context, "units")}
    )
    failure_anchor = _fact_anchor(context, "failures") or first["anchor"]
    return {
        "question": f"`{first['entry']}`（`{first['anchor']}`）在失败路径上由哪一步恢复或返回？",
        "answer": (
            f"证据在 `{failure_anchor}` 记录了相关约束或失败入口；"
            "回答前应先核对该坐标所指的声明、调用顺序与失败分支。"
        ),
        "fact_refs": _unique([first["entry"], first["anchor"], failure_anchor]),
    }


def _fallback_question_text(context: dict) -> tuple[str, list[str]]:
    anchor = _fact_anchor(context, "failures") or _fact_anchor(context, "units")
    symbol = _fallback_symbol(context)
    text = (
        f"阅读本章时先抓住 `{symbol}`（`{anchor}`）这条主线：对照入口坐标标注条件与状态变化，"
        "再把失败分支与清理步骤逐一回填到源码，遇到证据缺口时以实际坐标所指的实现为准。"
    )
    return text, _unique([symbol, anchor])


def _fallback_demand_paragraph(context: dict) -> str:
    demand = (context.get("constraints") or {}).get("mechanism_demand") or {}
    names: list[str] = []
    for key in ("entries", "core_methods", "helpers"):
        for name in demand.get(key) or []:
            text = str(name or "").strip()
            if text and text not in names:
                names.append(text)
    if not names:
        return ""
    symbol = _fallback_symbol(context)
    listed = "、".join(f"`{name}`" for name in names)
    return (
        f"本章需要分别核对的方法包括 {listed}；阅读时先确认每个方法的入口与条件分支，"
        f"失败返回时沿对应恢复路径核对，随后状态写入 `{symbol}`，再按调用步骤检查落点。"
    )


def _shorten_sentences(text: str, limit: int = 36) -> str:
    raw = str(text or "").strip()
    if not raw:
        return raw
    for separator in ("；", "："):
        raw = raw.replace(separator, "。")
    chunks: list[str] = []
    for sentence in raw.split("。"):
        sentence = sentence.strip()
        while len(sentence) > limit:
            cut = max(
                sentence.rfind("，", 0, limit),
                sentence.rfind("、", 0, limit),
            )
            if cut < 10:
                break
            chunks.append(sentence[:cut].strip())
            sentence = sentence[cut + 1 :].strip()
        if sentence:
            chunks.append(sentence)
    return "。".join(chunks).rstrip("。") + "。"


def _fallback_paragraphs(context: dict, outline: list[dict]) -> tuple[list[dict], list[str]]:
    overview_text, overview_refs = _fallback_overview(context)
    mech_text, mech_refs = _fallback_mechanism_text(context)
    risk_text, risk_refs = _fallback_risk_text(context)
    question_text, question_refs = _fallback_question_text(context)
    paragraphs = [
        {"section": outline[0]["heading"], "text": overview_text, "fact_refs": overview_refs},
        {"section": outline[1]["heading"], "text": mech_text, "fact_refs": mech_refs},
        {"section": outline[2]["heading"], "text": risk_text, "fact_refs": risk_refs},
        {"section": outline[3]["heading"], "text": question_text, "fact_refs": question_refs},
    ]
    demand_text = _fallback_demand_paragraph(context)
    if demand_text:
        paragraphs[1]["text"] = f"{paragraphs[1]['text']}{demand_text}"
        paragraphs[1]["fact_refs"] = _unique(
            list(paragraphs[1].get("fact_refs") or []) + list(mech_refs or overview_refs)
        )
    return paragraphs, list(risk_refs)


def _fallback_tradeoff(context: dict, risk_refs: list[str]) -> dict:
    anchor = risk_refs[0] if risk_refs else _fact_anchor(context, "units")
    symbol = _fallback_symbol(context)
    return {
        "constraint": f"源码坐标 `{anchor}` 记录了需要保持的约束或失败边界。",
        "choice": f"实现围绕 `{symbol}` 组织调用路径，并把失败处理放在同一个坐标体系内。",
        "cost": "改动调用顺序或清理步骤时要同时核对相关坐标，否则容易破坏边界行为。",
        "fact_refs": _unique([anchor, symbol]),
    }


def _shorten_rows(rows: list[dict], keys: tuple[str, ...]) -> None:
    for row in rows:
        for key in keys:
            row[key] = _shorten_sentences(str(row.get(key) or ""))


def fallback_draft(context: dict) -> dict:
    """A deterministic structured draft that uses only grounded facts and coordinates."""
    chapter = context.get("chapter") or {}
    outline = [
        {"heading": "核心对象与职责", "purpose": "交代核心单元、公开入口与职责边界"},
        {"heading": "主机制与调用路径", "purpose": "列出 2-3 条主机制及其中间调用"},
        {"heading": "设计取舍与风险边界", "purpose": "归纳约束、失败路径与取舍代价"},
        {"heading": "待解决的问题", "purpose": "留下需要回看源码确认的问题"},
    ]
    paragraphs, risk_refs = _fallback_paragraphs(context, outline)
    tradeoff = _fallback_tradeoff(context, risk_refs)
    for row in paragraphs:
        row["text"] = _shorten_sentences(str(row.get("text") or ""))
    _shorten_rows([tradeoff], ("constraint", "choice", "cost"))
    questions = [_fallback_question(context)]
    _shorten_rows(questions, ("question", "answer"))
    return {
        "schema": SCHEMA,
        "deterministic": True,
        "chapter": {
            "file": str(chapter.get("file") or ""),
            "number": chapter.get("number", 1),
            "title": str(chapter.get("title") or ""),
        },
        "guide": (
            f"第{chapter.get('number', 1)}章围绕 {chapter.get('title', '')} 的主要机制与边界展开，"
            "先建立系统位置与数据模型，再沿调用路径核对约束与失败处理。"
        ),
        "goals": [
            "说清本章核心类型的职责、字段与事务边界。",
            "沿主机制调用路径说明状态变化、条件分支与落点。",
            "给出设计取舍的代价与验证问题。",
        ],
        "summary": (
            f"本章以 `{_fallback_symbol(context)}` 为切入口，把数据模型、调用路径、"
            "失败边界与设计取舍放到同一组源码坐标下核对。"
        ),
        "outline": outline,
        "main_mechanisms": _fallback_mechanisms(context),
        "paragraphs": paragraphs,
        "tradeoffs": [tradeoff],
        "questions": questions,
    }
