#!/usr/bin/env python3
"""Deterministic fallback prose and prompt-fact formatting for design sections."""

from __future__ import annotations

from collections.abc import Mapping

from ingest import (
    design_causal,
    design_comment_rationale,
    design_rationale,
    mechanism_dossier,
    mechanism_facts,
    source_model,
)
from ingest.design_behavior import (
    _compress_fact_detail,
    _return_effect,
    assignment_batch_summary,
    assignment_batch_text,
)
from lib import _config, _mdutil, write_checks

UNKNOWN_CELL = "—"


def _int(value: object, default: int = 0) -> int:
    if isinstance(value, bool):
        return int(value)
    if not isinstance(value, (int, float, str)):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _clip(text: object, limit: int = 80) -> str:
    """Clip to a complete clause/sentence boundary (never mid-word or unclosed)."""
    return _mdutil.clip_complete(text, limit)


def _phrase(value: object, limit: int = 40) -> str:
    """A clipped sentence fragment with trailing punctuation removed for joining."""
    return _clip(value, limit).rstrip("。；;，,.") or "—"


def _quoted(value: object, limit: int = 120) -> str:
    """Source-derived text quoted as a fact: `book_consistency` never reads a `§` inside it."""
    text = _phrase(value, limit)
    return f"「{text}」" if text and text != "—" else ""


def _unit_note(unit: Mapping, *, overview_ref: str = "") -> str:
    """Grounded responsibility from the unit's own facts, never a section pointer."""
    note = source_model.unit_responsibility(unit, limit=120).rstrip("。；;，,.")
    return f"「{note}」" if note else ""


def _chain_text(chain: list[dict], *, anchors: str = "endpoints") -> str:
    """Render one chain; only the endpoints carry coordinates in narrative prose."""
    return mechanism_dossier.chain_text(chain, anchors=anchors)


def _role_phrase(rows: list[dict]) -> str:
    if not rows:
        return ""
    parts = [
        f"`{row['name']}`（{row['role_label']}，{row['lines']:,} 行，"
        f"被项目内包依赖 {row.get('fan_in', 0)} 处）"
        for row in rows[:4]
    ]
    return "；".join(parts)


def synthesis_fallback(evidence: dict) -> str:
    """Deterministic architecture synthesis: components, state carriers, mechanism topology."""
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    paths = evidence.get("paths") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    paragraphs: list[str] = []
    if roles:
        role_detail = "；".join(
            f"`{row['name']}` 属{row['role_label']}（项目内出边 "
            f"{row.get('internal_dependencies', 0)} 条、外部导入 "
            f"{row.get('external_dependencies', 0)} 条）"
            for row in roles[:4]
        )
        scope = evidence.get("scope") or source_model.chapter_scope(evidence.get("packages") or {})
        chapter_no = _int(evidence.get("chapter"))
        lead = f"第{chapter_no}章" if chapter_no else "本章"
        if isinstance(scope, Mapping) and scope.get("scoped"):
            paragraphs.append(
                f"{lead}涉及 {len(roles)} 个包中的 {scope['units']} 个核心单元：{role_detail}。"
            )
        else:
            paragraphs.append(f"{lead}覆盖 {len(roles)} 个包：{role_detail}。")
    if units:
        top = units[0]
        second = units[1] if len(units) > 1 else None
        top_anchor = top.get("declaration_anchor") or top["anchor"]
        sentence = (
            f"数据模型以 `{top['name']}` 为主干（`{top_anchor}`，"
            f"{int(top.get('lines') or 0):,} 行、{int(top.get('public_api') or 0)} 个公开入口）。"
        )
        if second is not None:
            second_anchor = second.get("declaration_anchor") or second["anchor"]
            sentence += (
                f"`{second['name']}` 为下一级支撑（`{second_anchor}`，"
                f"{int(second.get('lines') or 0):,} 行、"
                f"{int(second.get('public_api') or 0)} 个公开入口）。"
            )
        paragraphs.append(sentence)
    models = mechanism_facts.data_model_rows(evidence)
    for model in models[:3]:
        shown_fields = model["fields"][:6]
        fields = "、".join(
            f"`{field['name']}`: {field['type']}"
            + (f"（`{field['anchor']}`）" if field["anchor"] else "")
            for field in shown_fields
        )
        extra = (
            f"；共 {len(model['fields'])} 项，其余见数据模型表"
            if len(model["fields"]) > len(shown_fields)
            else ""
        )
        type_counts = mechanism_facts.field_type_counts(model["fields"])
        type_note = (
            "；类型分布 " + "、".join(f"{type_name} {count} 项" for type_name, count in type_counts)
            if len(type_counts) > 1
            else ""
        )
        paragraphs.append(
            f"`{model['name']}`（`{model['anchor']}`）的字段模型：{fields}{extra}{type_note}。"
        )
    mechanisms = _mechanisms(evidence)
    cn = _int(evidence.get("chapter"))
    if paths:
        preferred_entry = str(mechanisms[0].get("entry") or "") if mechanisms else ""
        path = next(
            (row for row in paths if str(row.get("entry") or "") == preferred_entry),
            paths[0],
        )
        from ingest import reference_brief  # noqa: PLC0415 - keeps the section import graph flat

        flow_ref = f"{reference_brief.section_ref('flows', cn)}.2" if cn else "调用链与依赖证据"
        paragraphs.append(
            f"关键流程从 `{path['entry']}`（`{path['entry_anchor']}`）经 "
            f"{path['hops']} 跳到 `{path['sink']}`（`{path['sink_anchor']}`），"
            f"路径明细见 {flow_ref}。"
        )
    elif mechanism_dossier_chains(mechanisms):
        paragraphs.append("本章的机制调用链见「关键流程与协作机制」小节。")
    else:
        paragraphs.append(
            "本章源码清单未记录可解析的生产调用路径。协作关系需按类型表与依赖方向补读。"
        )
    paragraphs.append(_synthesis_risk(invariants, failures, scope=_chapter_tag(evidence)))
    return "\n\n".join(paragraphs)


def mechanism_dossier_chains(mechanisms: list[dict]) -> list[list[dict]]:
    """All chains across the chapter's dossiers (kept small for callers that only test)."""
    out: list[list[dict]] = []
    for item in mechanisms:
        out.extend(mechanism_dossier.chains_of(item))
    return out


def _synthesis_risk(invariants: list[dict], failures: list[dict], scope: str = "本章") -> str:
    """The one place the chapter narrative discloses invariant and failure counts."""
    risk_parts = []
    if invariants:
        risk_parts.append(
            f"约束示例见 `{invariants[0]['anchor']}`：{_quoted(invariants[0].get('text'))}"
        )
    else:
        risk_parts.append(f"{scope}源码清单未记录不变量")
    if failures:
        risk_parts.append(
            f"失败示例见 `{failures[0]['anchor']}`："
            f"{_quoted(failures[0].get('reason') or failures[0].get('type'))}"
        )
    else:
        risk_parts.append(f"{scope}源码清单未记录失败入口")
    sentence = "；".join(risk_parts)
    if invariants or failures:
        sentence += f"；{scope}共记录不变量 {len(invariants)} 条、失败入口 {len(failures)} 条"
    return sentence + "。"


def _mechanisms(evidence: dict) -> list[dict]:
    cached = evidence.get("mechanisms")
    if isinstance(cached, list) and cached:
        return cached
    return mechanism_dossier.build_mechanisms(
        evidence.get("paths") or [],
        evidence.get("invariants") or [],
        evidence.get("failures") or [],
    )


def _mechanism_topology_paragraph(item: Mapping) -> str:
    """One mechanism dossier as an architecture/state-family map."""
    entry = str(item.get("entry") or "")
    anchor = str(item.get("entry_anchor") or entry)
    chains = mechanism_dossier.chains_of(item)
    steps = max((len(chain) - 1 for chain in chains), default=0)
    bits = [
        f"机制 `{entry}` 聚合 {int(item.get('path_count') or 0)} 条入口→落点可解析路径、"
        f"{mechanism_dossier.entry_count(item)} 个同簇入口"
    ]
    if steps:
        bits.append(f"调用链最长 {steps} 跳")
    sinks = item.get("sinks") or []
    summary = mechanism_dossier.summarize_sinks(sinks, max_owners=3, sample=1)
    if summary:
        bits.append(f"落点分布在 {summary}")
    if anchor:
        bits.append(f"入口 `{anchor}`")
    return "；".join(bits) + "。"


def _ref(value: object) -> str:
    """A coordinate rendered as inline code, or empty when the fact did not carry one."""
    text = str(value or "").strip()
    return f"（`{text}`）" if text else ""


def _call_sentence(row: Mapping, label: str = "", *, cite: bool = True) -> str:
    call = str(row.get("call") or "")
    if not call:
        return label
    expression = str(row.get("expression") or "")
    suffix = ""
    if expression.startswith(call):
        args = expression[len(call) :].strip()
        if args.startswith("(") and args.endswith(")") and args != "()":
            suffix = args
    return f"`{call}`{suffix}{_ref(row.get('anchor')) if cite else ''}"


def _condition_sentences(conditions: list[dict], conditional: list[dict]) -> list[str]:
    out: list[str] = []
    lead_cond = ""
    for index, row in enumerate(conditions[:1]):
        cite = _ref(row.get("anchor")) if index < 2 else ""
        lead_cond = _condition_expr(row.get("condition"))
        item = f"条件 `{lead_cond}`"
        if cite:
            item += f"（见 {cite.strip('（）')}）"
        out.append(item)
    lead_actions: list[str] = []
    for row in conditional[:2]:
        cond_short = _condition_expr(row.get("condition"))
        call_txt = _call_sentence(row, cite=False)
        effect = _return_effect(str(row.get("returns") or "")) if row.get("returns") else ""
        if not call_txt and not effect:
            continue
        action = f"调用 {call_txt}" if call_txt else effect
        branch_cond = (
            cond_short
            and lead_cond
            and (
                cond_short == lead_cond
                or lead_cond.startswith(cond_short)
                or cond_short.startswith(lead_cond[:12])
            )
        )
        if branch_cond:
            lead_actions.append(action)
            continue
        if cond_short:
            item = f"条件 `{cond_short}` 成立时{action}"
        else:
            item = f"分支{action}"
        out.append(item)
    if lead_actions and out:
        verbs = {action.split(" ", 1)[0] for action in lead_actions}
        if len(verbs) == 1 and len(lead_actions) > 1:
            verb = next(iter(verbs))
            joined = verb + " " + "、".join(action.split(" ", 1)[1] for action in lead_actions)
        else:
            joined = "、".join(lead_actions)
        out[0] = f"{out[0]}成立时{joined}"
    return out


def body_step_paragraph(
    analysis: Mapping,
    *,
    label: str,
    anchor: str = "",
    sinks: str = "",
    extras: list[str] | None = None,
) -> str:
    """Deterministic step-level narrative: input -> state change -> branch -> sink -> cost."""

    def rows_of(k):
        return [dict(r) for r in (analysis.get(k) or []) if isinstance(r, Mapping)]

    main, conditional, changes, conditions, loops, returns = (
        rows_of(k) for k in ("main", "conditional", "changes", "conditions", "loops", "returns")
    )
    loop_conditionals = [
        row
        for row in conditional
        if row.get("loop")
        or str(row.get("condition") or "").lstrip().startswith(("for ", "for(", "while ", "while("))
    ]
    branch_conditionals = [row for row in conditional if row not in loop_conditionals]
    inputs = [str(x) for x in (analysis.get("inputs") or []) if str(x)]
    fields = [str(x) for x in (analysis.get("fields_read") or []) if str(x)]
    sentences: list[str] = []
    cite_in = _ref(anchor).strip("（）")
    io_bits: list[str] = []
    if inputs:
        names = "、".join(f"`{name}`" for name in inputs[:4])
        more = f"（共 {len(inputs)} 个）" if len(inputs) > 4 else ""
        io_bits.append(
            f"`{label}` 输入侧接收参数 {names}{more}" + (f"（起于 {cite_in}）" if cite_in else "")
        )
    else:
        io_bits.append(f"`{label}`{_ref(anchor)}的输入侧无参数")
    if fields:
        shown_fields = fields[:4]
        total_fields = int(analysis.get("fields_read_total") or len(fields))
        if total_fields > len(shown_fields):
            more = f"（共 {total_fields} 个，节选前 {len(shown_fields)} 个）"
        else:
            more = ""
        io_bits.append("读取字段 " + "、".join(f"`{name}`" for name in shown_fields) + more)
    sentences.append("；".join(io_bits))
    omitted: list[str] = []
    step_total = sum(1 for row in main if not row.get("argument"))
    if main:
        steps: list[str] = []
        shown_step = 0
        for index, row in enumerate(main[:4], start=1):
            call_only = _call_sentence(row, cite=False)
            cite_txt = _ref(row.get("anchor")).strip("（）") if index <= 2 else ""
            if row.get("argument"):
                item = f"实参求值 {call_only}（不计入步序）"
            else:
                shown_step += 1
                item = f"步骤 {shown_step} 调用 {call_only}"
            if cite_txt:
                item += f"（见 {cite_txt}）"
            steps.append(item)
        if shown_step < step_total:
            steps.append(f"节选 {shown_step}/{step_total} 步")
            omitted.append(f"{step_total - shown_step} 步")
        sentences.append("主干上" + "；".join(steps))
    elif anchor and not branch_conditionals and not conditions:
        sentences.append(f"`{label}`{_ref(anchor)}无主干调用")
    deferred = [dict(row) for row in (analysis.get("deferred") or []) if isinstance(row, Mapping)]
    if deferred:

        def defer_text(item: Mapping) -> str:
            call = str(item.get("call") or "")
            anchor = str(item.get("anchor") or "")
            return f"`{call}`" + (f"（{anchor}）" if anchor else "")

        sentences.append(
            "延迟清理 "
            + "、".join(defer_text(item) for item in deferred[:3])
            + " 在函数退出时执行，不计入主干步序"
        )
    if changes:
        total_changes = int(analysis.get("changes_total") or len(changes))
        batch = assignment_batch_summary(changes)
        if batch is not None and int(batch["count"]) == total_changes:
            sentences.append(
                "状态变化写入："
                + assignment_batch_text(batch)
                + f"；节选 1/{total_changes} 项写入（逐项赋值从略）"
            )
        else:
            change_bits: list[str] = []
            shown_changes = min(len(changes), 3)
            for index, row in enumerate(changes[:3]):
                cite = _ref(row.get("anchor")) if index == 0 else ""
                prefix = "状态变化写入 " if index == 0 else "再写 "
                value = str(row.get("value") or "")
                assignment = f"`{row.get('target')}` {row.get('operator')}"
                if value:
                    shown = (
                        f"`{value}`"
                        if value.isascii() and any(c in value for c in "([{")
                        else value
                    )
                    assignment += f" {shown}"
                change_bits.append(f"{prefix}{assignment}{cite}".rstrip())
            if shown_changes < total_changes:
                change_bits.append(f"节选 {shown_changes}/{total_changes} 项写入")
                omitted.append(f"{total_changes - shown_changes} 项写入")
            sentences.append("；".join(change_bits))
    sites, _nested = mechanism_dossier.branch_sites(analysis)
    branch_rows = []
    for site in sites:
        site_condition = str(site.get("condition") or "")
        site_anchor = str(site.get("anchor") or "")
        site_calls = [
            dict(call_row)
            for call_row in (site.get("calls") or [])
            if isinstance(call_row, Mapping) and str(call_row.get("call") or "")
        ]
        if not site_calls:
            branch_rows.append(
                {
                    "call": "",
                    "condition": site_condition,
                    "anchor": site_anchor,
                    "returns": str(site.get("returns") or ""),
                }
            )
        for call_row in site_calls:
            call_row["condition"] = site_condition
            call_row.setdefault("anchor", site_anchor)
            branch_rows.append(call_row)
    branch_total = len(sites)
    if conditions or branch_rows:
        cond_bits = _condition_sentences(conditions, branch_rows)
        if branch_total > 2:
            cond_bits.append(f"节选 2/{branch_total} 个分支条件")
            omitted.append(f"{branch_total - 2} 个分支条件")
        sentences.append("；".join(cond_bits))
    if loop_conditionals and not (main or conditions or branch_rows):
        loop_bits: list[str] = []
        for row in loop_conditionals[:2]:
            condition = _condition_expr(row.get("condition"))
            call_text = _call_sentence(row, cite=False)
            cite = _ref(row.get("anchor")).strip("（）")
            item = (
                f"循环 `{condition}` 时依次调用 {call_text}"
                if condition
                else f"循环中依次调用 {call_text}"
            )
            if cite:
                item += f"（见 {cite}）"
            loop_bits.append(item)
        if len(loop_conditionals) > 2:
            loop_bits.append(f"节选 2/{len(loop_conditionals)} 个循环")
        sentences.append("；".join(loop_bits))
    if omitted:
        row = f"`{anchor or label}` 行" if (anchor or label) else "对应行"
        sentences.append(f"未列出的 {'、'.join(omitted)}见核心机制事实表 {row}")
    if sinks:
        sink_parts = [s.strip() for s in sinks.split("、") if s.strip()]
        lead = f"`{label}` " if label else ""
        if len(sink_parts) > 1:
            others = "、".join(sink_parts[1:3])
            sentences.append(f"{lead}落点为 {sink_parts[0]}（另及 {others}）")
        else:
            sentences.append(f"{lead}落点为 {sinks}")
    if extras:
        sentences.append("；".join(item for item in extras if item))
    write_count = len(changes)
    branch_count = mechanism_facts.branch_count(analysis)
    loop_note = f"{len(loops)} 循环" if loops else "无循环"
    sentences.append(
        f"`{label}` 代价与边界：主干 {step_total} 步、分支 {branch_count} 个、{write_count} 写入、{loop_note}"
    )
    if returns and not (main or conditional or changes or conditions or loops):
        return_bits: list[str] = []
        for index, row in enumerate(returns[:2], start=1):
            expression = _clip(row.get("expression"), 120)
            if not expression:
                continue
            cite = _ref(row.get("anchor")).strip("（）")
            item = f"步骤 {index} 返回 `{expression}`"
            if cite and index == 1:
                item += f"（见 {cite}）"
            return_bits.append(item)
        if return_bits:
            sentences.append("；".join(return_bits))
    return "。".join(s.rstrip("。；") for s in sentences if s.strip()) + "。"


def _condition_expr(value: object) -> str:
    """A source condition verbatim apart from line-wrap whitespace; never clipped."""
    return " ".join(str(value or "").split())


def _chain_step(step: Mapping) -> str:
    return f"`{step.get('call')}`"


def _path_chain_text(row: Mapping, *, symbol: str = "") -> str:
    """One arrow chain per resolved path; distinct paths never share one sequence."""
    chains = [
        [step for step in chain if isinstance(step, Mapping)]
        for chain in (row.get("chains") or [])
        if isinstance(chain, list)
    ]
    if not chains:
        chain = [step for step in (row.get("chain") or []) if isinstance(step, Mapping)]
        chains = [chain] if chain else []
    valid = [chain for chain in chains if chain]
    if (
        symbol
        and valid
        and all(
            str(step.get("call") or "").lower() == symbol.lower()
            for chain in valid
            for step in chain
        )
    ):
        return ""
    rendered: list[str] = []
    for index, chain in enumerate(valid, start=1):
        calls = [_chain_step(step) for step in chain[:6] if step.get("call")]
        if not calls:
            continue
        if len(valid) == 1:
            head = f"解析路径：`{symbol}` → " if symbol else "解析路径："
            rendered.append(head + " → ".join(calls))
        elif len(calls) == 1:
            origin = f"`{symbol}` 条件分支直达" if symbol else "直达"
            rendered.append(f"路径 {index}：{calls[0]}（{origin}）")
        else:
            rendered.append(f"路径 {index}：" + " → ".join(calls))
    return "；".join(rendered)


def core_mechanism_paragraphs(evidence: Mapping, *, limit: int = 10) -> list[str]:
    """Step-level paragraphs for the evidence context's core mechanism methods."""
    targets = evidence.get("core_mechanisms") or []
    paragraphs: list[str] = []
    for row in targets[: max(1, int(limit))]:
        if not isinstance(row, Mapping):
            continue
        analysis = row.get("body_analysis")
        if not isinstance(analysis, Mapping):
            analysis = {}
        symbol = str(row.get("symbol") or row.get("method") or "")
        anchor = str(row.get("anchor") or "")
        sinks = [str(name) for name in (row.get("sinks") or []) if str(name)][:4]
        sink_text = "、".join(f"`{name}`" for name in sinks)
        extras: list[str] = []
        chain_text = _path_chain_text(row, symbol=symbol)
        if chain_text:
            extras.append("同簇入口相关路径：" + chain_text)
        paths = int(row.get("paths") or 0)
        if paths:
            extras.append(f"`{symbol}` 的可解析路径有 {paths} 条经过该入口或落点")
        paragraphs.append(
            body_step_paragraph(
                analysis,
                label=symbol,
                anchor=anchor,
                sinks=sink_text,
                extras=extras,
            )
        )
    return paragraphs


def _flow_ref(chapter: int) -> str:
    if chapter <= 0:
        return "机制综述"
    from ingest import reference_brief  # noqa: PLC0415 - keeps the section import graph flat

    return f"{reference_brief.section_ref('flows', chapter)}.1"


def _facts_ref(chapter: int) -> str:
    if chapter <= 0:
        return "核心机制事实表"
    from ingest import reference_brief  # noqa: PLC0415 - keeps the section import graph flat

    return f"{reference_brief.section_ref('deep_dive', chapter)}.2"


def incremental_core_entry_note(entry: str, chapter: int) -> str:
    """Pointer for a core entry whose step chain is already told elsewhere."""
    return (
        f"核心入口 `{entry}` 的步骤链与条件分支已在 {_facts_ref(chapter)} 展开"
        f"（如图 {chapter}-3 所示）；本节只保留单元级增量。"
    )


def _entry_checks_sentence(item: Mapping) -> str:
    """Entry guards only; the main-chain summary belongs to the mechanism overview."""
    lifecycle = design_rationale.lifecycle_motivation(
        item, include_head=True, include_reasons=False
    )
    if not lifecycle:
        return ""
    first = lifecycle.split("。", 1)[0].strip()
    if "主干之前" in first:
        return f"机制 {first}。"
    return ""


def _mechanism_flow_paragraph(
    item: Mapping, *, chapter: int = 0, evidence: Mapping | None = None
) -> str:
    """Incremental causal flow for one mechanism dossier, pointing at figure and facts.

    The main-chain step summary and branch counts are already rendered in the mechanism
    overview and the core mechanism fact table; this paragraph adds the entry guards,
    write-order cause and failure recovery without repeating that step wall.
    """
    entry = str(item.get("entry") or "")
    anchor = str(item.get("entry_anchor") or entry)
    sentences: list[str] = []
    checks = _entry_checks_sentence(item)
    if checks:
        sentences.append(checks.rstrip("。"))
    pointer = (
        f"主干步序与条件分支已在 {_facts_ref(chapter)} 按源码顺序列出"
        f"（如图 {chapter}-3 所示），本节只补顺序因果"
    )
    sentences.append(pointer if checks else f"机制 `{entry}`（`{anchor}`）{pointer}")
    order = design_causal.commit_order_reason(item)
    if order:
        pointer = design_rationale.fact_pointer(evidence or {}, "write_order")
        sentences.append(f"写盘顺序与失败回滚的因果与取舍{pointer or '见经典设计与权衡一节'}")
    else:
        chains = mechanism_dossier.chains_of(item)
        sample = _chain_text(chains[0], anchors="endpoints") if chains else ""
        if sample:
            sentences.append(f"机制 `{entry}`（`{anchor}`）的源码解析路径样本为 {sample}")
        elif not checks:
            sentences.insert(0, f"机制 `{entry}`（`{anchor}`）用于组织同簇入口与落点")
            failure = design_rationale.failure_motivation(item)
            if failure:
                sentences.append(failure.rstrip("。"))
    return "。".join(sentences) + "。"


def _mechanism_constraint_paragraph(
    item: Mapping, *, include_invariants: bool = True, include_failures: bool = True
) -> str:
    """One mechanism dossier framed as a design trade-off, not a count restatement."""
    sentences: list[str] = []
    tradeoff = design_rationale.tradeoff_motivation(item)
    if tradeoff:
        sentences.append(("机制 " + tradeoff).rstrip("。"))
    else:
        lifecycle = design_rationale.lifecycle_motivation(item)
        if lifecycle:
            sentences.append(("机制 " + lifecycle).rstrip("。"))
    invariants = item.get("invariants") or []
    if invariants and include_invariants:
        motivation = design_rationale.invariant_motivation(invariants)
        if motivation:
            sentences.append(motivation.rstrip("。"))
    failures = item.get("failures") or []
    if failures and include_failures:
        first = failures[0]
        sentences.append(
            f"失败边界 `{first.get('anchor')}`：{_quoted(first.get('reason') or first.get('type'))}"
        )
    if not sentences:
        entry = str(item.get("entry") or "")
        anchor = str(item.get("entry_anchor") or entry)
        sentences.append(f"机制 `{entry}`（`{anchor}`）按入口与落点承接调用")
    return "。".join(sentences) + "。"


def _unit_fact(unit: Mapping) -> str:
    api = "、".join(f"`{name}`" for name in (unit.get("api") or [])[:3])
    declaration = unit.get("declaration_anchor") or unit["anchor"]
    detail = (
        f"`{unit['package']}@{unit['name']}`（{unit.get('kind', 'unknown')}，"
        f"声明 {declaration}，{unit['lines']:,} 行、"
        f"{unit['public_api']} 个公开入口；"
        f"示例方法 {unit['symbol']} @ {unit['anchor']}"
    )
    if api:
        detail += f"，API：{api}"
    return detail + f"，职责：{_unit_note(unit)}"


def _distinct_path_rows(paths: list[dict], limit: int) -> list[dict]:
    return mechanism_dossier.distinct_path_rows(paths, limit)


def _mechanism_facts(evidence: dict, units: list[dict], paths: list[dict]) -> tuple[str, str, str]:
    """(paths fact with mechanism dossiers, mechanisms fact, excerpt fact)."""
    mechanisms = _mechanisms(evidence)
    mechanism_text = mechanism_dossier.format_mechanisms(mechanisms)
    base_paths = (
        "；".join(
            f"`{row['entry']}`（{row['entry_anchor']}）→ `{row['sink']}`"
            f"（{row['sink_anchor']}，{row['hops']} 跳）"
            for row in _distinct_path_rows(paths, 6)
        )
        or "无"
    )
    if mechanism_text:
        base_paths += "；机制档案：" + mechanism_text
    unit_excerpts = [
        str(unit.get("excerpt") or "").strip()
        for unit in units[:3]
        if str(unit.get("excerpt") or "").strip()
    ]
    excerpt_text = "\n\n".join(unit_excerpts)
    for item in mechanisms:
        for row in item.get("excerpts") or []:
            snippet = f"// {row['call']} @ {row['anchor']}\n{row['text']}"
            if len(excerpt_text) + len(snippet) > 9000:
                continue
            excerpt_text = f"{excerpt_text}\n\n{snippet}" if excerpt_text else snippet
    return base_paths, mechanism_text, excerpt_text


def _foreign_symbols(ctx: Mapping) -> str:
    """Unit/package selectors owned by other chapters, for the wrong-chapter check."""
    chapter_file = str(ctx.get("chapter_file") or "")
    if not chapter_file:
        return ""
    try:
        mapping = _config.chapter_packages() or {}
    except Exception:
        return ""
    own = {str(selector) for selector in (mapping.get(chapter_file) or [])}
    own_packages = {selector.split("@", 1)[0] for selector in own}
    own_units = {selector.split("@", 1)[1] for selector in own if "@" in selector}
    foreign: list[str] = []
    for file_name, selectors in mapping.items():
        if file_name == chapter_file:
            continue
        for selector in selectors or []:
            text = str(selector)
            package, sep, unit = text.partition("@")
            if sep and unit and unit not in own_units and text not in own and unit not in foreign:
                foreign.append(unit)
            elif not sep and package and package not in own_packages and package not in foreign:
                foreign.append(package)
    return "、".join(foreign)


def _prompt_facts(ctx: Mapping, evidence: dict) -> dict:
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    paths = evidence.get("paths") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    rationales = evidence.get("rationales") or []
    base_paths, mechanism_text, excerpt_text = _mechanism_facts(evidence, units, paths)
    chapter = str(ctx.get("chapter_title") or f"第{ctx.get('cn')}章")
    mechanism_payload = mechanism_facts.facts(evidence)
    return {
        "chapter": chapter,
        "pkgs": ctx.get("facts", {}).get("pkgs", len(ctx.get("packages") or {})),
        "lines": ctx.get("facts", {}).get("lines", str(ctx.get("total_lines") or 0)),
        "roles": "；".join(
            f"`{row['name']}`={row['role_label']}（全局被项目内包依赖 {row['fan_in']} 处，"
            f"项目内出边 {row.get('internal_dependencies', 0)} 条，"
            f"外部依赖 {row.get('external_dependencies', 0)} 条）"
            for row in roles[:6]
        )
        or "无",
        "units": "；".join(_unit_fact(unit) for unit in units[:6]) or "无",
        "paths": base_paths,
        "mechanisms": mechanism_text or "无",
        "dependencies": "；".join(
            f"`{row['source']}`→`{row['target']}`"
            f"（{'项目内 ' if row.get('internal') else ''}{row['target_role_label']}，"
            f"{row['weight']} 次）"
            for row in dependencies[:8]
        )
        or "无",
        "invariants": "；".join(
            f"{row.get('kind', '')} @ {row['anchor']}："
            + " ".join(str(row.get("text") or "").split())
            for row in invariants[:4]
        )
        or "无",
        "failures": "；".join(
            f"{row.get('type', '')}/{row.get('mode', '')} @ {row['anchor']}："
            + " ".join(str(row.get("reason") or "").split())
            for row in failures[:4]
        )
        or "无",
        "rationales": "；".join(
            f"{row.get('anchor', '')}：" + " ".join(str(row.get("text") or "").split())
            for row in rationales[:8]
        )
        or "无",
        "symbols": "、".join(evidence.get("symbols") or []),
        "anchors": "、".join(evidence.get("anchors") or []),
        "excerpts": excerpt_text or "无",
        "foreign_symbols": _foreign_symbols(ctx),
        **mechanism_payload,
    }


def _flow_paths_paragraph(evidence: dict, paths: list[dict], units: list[dict]) -> str:
    if not paths:
        return "本章源码清单未记录可解析的生产调用路径；协作关系按核心单元与依赖方向归纳。"
    shown = _distinct_path_rows(paths, max(1, len(paths)))
    total = evidence.get("path_count", len(shown))
    cn = _int(evidence.get("chapter"))
    from ingest import reference_brief  # noqa: PLC0415 - keeps the section import graph flat

    flows_ref = f"{reference_brief.section_ref('flows', cn)}.2" if cn else "调用链与依赖证据"
    api_ref = f"{reference_brief.section_ref('api_coords', cn)}.5" if cn else "调用路径表"
    target_unit = str(units[0].get("name") or "") if units else ""
    tail = f"；清单共记录 {total} 条可解析路径，入口与落点见 {api_ref}"
    if target_unit:
        tail += f"，调用方从这些入口进入 `{target_unit}` 所在实现单元"
    return f"本章选取 {len(shown)} 条代表性生产调用路径，中间跳与调用点见 {flows_ref}{tail}。"


def _chapter_tag(evidence: Mapping) -> str:
    cn = _int(evidence.get("chapter"))
    return f"第{cn}章" if cn else "本章"


def _flow_constraint_paragraph(
    invariants: list[dict], failures: list[dict], evidence: Mapping | None = None
) -> str:
    constraints: list[str] = []
    if invariants:
        pointer = design_rationale.fact_pointer(evidence or {}, "invariant", with_table=True)
        constraints.append(
            f"不变量示例，{pointer}。" if pointer else "不变量示例，坐标见不变量表。"
        )
    else:
        constraints.append("源码清单未记录不变量。")
    if failures:
        pointer = design_rationale.fact_pointer(evidence or {}, "failure", with_table=True)
        constraints.append(f"失败入口，{pointer}。" if pointer else "失败入口，坐标见失败路径表。")
    else:
        constraints.append("源码清单未记录失败入口。")
    return "".join(constraints)


def flows_fallback(evidence: dict) -> str:
    """Deterministic flow narrative: mechanism chains first, then paths/deps/constraints."""
    units = evidence.get("units") or []
    paths = evidence.get("paths") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    paragraphs: list[str] = []
    chapter = _int(evidence.get("chapter"))
    for item in _mechanisms(evidence)[:3]:
        paragraphs.append(_mechanism_flow_paragraph(item, chapter=chapter, evidence=evidence))
    paragraphs.append(_flow_paths_paragraph(evidence, paths, units))
    if invariants or failures:
        paragraphs.append(_flow_constraint_paragraph(invariants, failures, evidence))
    return "\n\n".join(paragraphs)


def _top_role(roles: list[dict]) -> dict | None:
    if not roles:
        return None
    return sorted(roles, key=lambda row: (-_int(row.get("fan_in")), str(row.get("name") or "")))[0]


def _tradeoff_constraint_text(
    invariants: list[dict], failures: list[dict], evidence: Mapping | None = None
) -> list[str]:
    """Constraint and failure sentences for the deterministic trade-off narrative."""
    parts: list[str] = []
    if invariants:
        pointer = design_rationale.fact_pointer(evidence or {}, "invariant", with_table=True)
        parts.append(
            f"约束与失败边界：不变量，{pointer}。" if pointer else "约束示例，坐标见不变量表。"
        )
    else:
        parts.append("源码清单未记录不变量。")
    if failures:
        pointer = design_rationale.fact_pointer(evidence or {}, "failure", with_table=True)
        parts.append(f"失败入口，{pointer}。" if pointer else "失败入口，坐标见失败路径表。")
    else:
        parts.append("源码清单未记录失败入口。")
    return parts


def tradeoffs_fallback(evidence: dict) -> str:
    """Deterministic classic-design narrative from rationale comments and constraints."""
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    rationales = evidence.get("rationales") or []
    paragraphs: list[str] = []
    if units:
        names = "、".join(f"`{unit['name']}`" for unit in units[:3])
        paragraphs.append(f"本章的经典设计取舍围绕 {names} 展开，依据来自源码注释与失败分支。")
    else:
        paragraphs.append("本章未记录可列出的实质单元。设计取舍需结合完整源码清单判断。")
    insights = design_rationale.mechanism_design_notes(evidence)
    if insights:
        paragraphs.extend(insights)
    points = design_comment_rationale.tradeoff_points(rationales, limit=4, evidence=evidence)
    if points:
        paragraphs.extend(points)
    elif roles:
        top_role = _top_role(roles)
        if top_role is not None:
            paragraphs.append(
                f"依赖角色上，{_role_phrase(roles)}。"
                f"其中 `{top_role['name']}` 被项目内包依赖 {top_role['fan_in']} 处、"
                f"记录外部（标准库/第三方）导入 {top_role.get('external_dependencies', 0)} 条。"
            )
    if not points and dependencies:
        internal_rows = [row for row in dependencies if row.get("internal")]
        external_rows = [row for row in dependencies if not row.get("internal")]
        if internal_rows:
            top_dep = internal_rows[0]
            paragraphs.append(
                f"项目内主要依赖关系是 `{top_dep['source']}` → `{top_dep['target']}`"
                f"（{top_dep['target_role_label']}，{top_dep['weight']} 次引用）。"
                "它限定了组件复用的边界与重构时的影响范围。"
            )
        else:
            sample = external_rows[0] if external_rows else dependencies[0]
            counts = evidence.get("dependency_counts") or {}
            total = int(counts.get("external", len(external_rows)))
            paragraphs.append(
                f"本章没有项目内包依赖；外部（标准库/第三方）引用 {total} 条，"
                f"如 `{sample['source']}` → `{sample['target']}`（{sample['weight']} 次），"
                "只作运行环境依赖，不参与项目内耦合与反向依赖。"
            )
    if not insights:
        for item in _mechanisms(evidence)[:3]:
            tradeoff = design_rationale.tradeoff_motivation(item)
            if tradeoff:
                paragraphs.append("机制 " + tradeoff)
            elif not points:
                paragraphs.append(
                    _mechanism_constraint_paragraph(
                        item, include_invariants=False, include_failures=False
                    )
                )
    if points:
        if invariants or failures:
            paragraphs.append("约束与失败边界的坐标见相应事实表。")
    else:
        paragraphs.append("".join(_tradeoff_constraint_text(invariants, failures, evidence)))
    return "\n\n".join(paragraphs)


def _chunked_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    """Markdown tables whose every block stays within the configured row budget."""
    limit = max(1, write_checks.table_row_budget())
    out: list[str] = []
    for start in range(0, len(rows), limit):
        out += [*_mdutil.table(headers, rows[start : start + limit], limit), ""]
    return out


def core_mechanism_section(
    cn: int, heading_no: int, evidence: Mapping, *, sub_index: int = 2
) -> list[str]:
    """Deep-read evidence appendix: step prose plus type fields and mechanism facts."""
    rows = mechanism_facts.core_evidence_rows(evidence)
    models = mechanism_facts.data_model_rows(evidence)
    paragraphs = (
        [] if evidence.get("llm_narrative") else core_mechanism_paragraphs(evidence, limit=10)
    )
    if not rows and not models and not paragraphs:
        return []
    out = ["", f"### {cn}.{heading_no}.{sub_index} 核心机制事实", ""]
    for paragraph in paragraphs:
        out += [paragraph, ""]
    if models:
        model_rows: list[list[str]] = []
        for model in models:
            for field in model["fields"]:
                comment = " ".join(str(field.get("comment") or "").split())
                model_rows.append(
                    [
                        f"`{model['name']}`",
                        f"`{model['anchor']}`",
                        f"`{field['name']}`",
                        f"`{field['type']}`" if field["type"] else "—",
                        f"`{field['anchor']}`" if field["anchor"] else "—",
                        comment[:60] or "—",
                    ]
                )
        out += _chunked_table(
            ["类型", "声明坐标", "字段", "类型", "字段坐标", "注释摘要"], model_rows
        )
    if rows:
        out += _chunked_table(
            ["机制", "坐标", "事实"],
            [
                [
                    f"`{label}`",
                    f"`{anchor}`" if anchor else "—",
                    f"{kind}：{_compress_fact_detail(detail)}",
                ]
                for label, anchor, kind, detail in rows
            ],
        )
    out.append("")
    return out
