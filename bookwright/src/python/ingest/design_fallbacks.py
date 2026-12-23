#!/usr/bin/env python3
"""Deterministic fallback prose and prompt-fact formatting for design sections.

Kept apart from `design_sections.py` so both modules stay reviewable: the functions
here turn one chapter evidence dict into grounded sentences and the prompt fact strings,
with no rendering or provider calls of their own.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from ingest import mechanism_dossier, mechanism_facts, source_model
from lib import _config, _mdutil

UNKNOWN_CELL = "—"
MODE_LABELS = {"throw": "`throw`", "throws": "声明 `throws`", "panic": "panic"}
KIND_LABELS = {"assert": "断言", "comment": "注释"}


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _clip(text: object, limit: int = 80) -> str:
    """Clip to a complete clause/sentence boundary (never mid-word or unclosed)."""
    return _mdutil.clip_complete(text, limit)


def _phrase(value: object, limit: int = 40) -> str:
    """A clipped sentence fragment with trailing punctuation removed for joining."""
    return _clip(value, limit).rstrip("。；;，,.") or "—"


def _quoted(value: object, limit: int = 72) -> str:
    """Source-derived text quoted as a fact: `book_consistency` never reads a `§` inside it."""
    text = _phrase(value, limit)
    return f"「{text}」" if text and text != "—" else ""


def _unit_note(unit: Mapping) -> str:
    """Grounded responsibility: source summary, else declaration facts."""
    note = source_model.unit_responsibility(unit, limit=64).rstrip("。；;，,.")
    summary = str(unit.get("summary") or "").strip()
    return f"「{note}」" if summary and note else note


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
        paragraphs.append(f"本章覆盖 {len(roles)} 个包：{role_detail}。")
    if units:
        top = units[0]
        second = units[1] if len(units) > 1 else None
        top_anchor = top.get("declaration_anchor") or top["anchor"]
        sentence = (
            f"数据模型以 `{top['name']}` 为主干（`{top_anchor}`，{top['lines']:,} 行、"
            f"{top['public_api']} 个公开入口）；{_unit_note(top)}。"
        )
        if second is not None:
            second_anchor = second.get("declaration_anchor") or second["anchor"]
            sentence += (
                f"`{second['name']}` 为下一级支撑（`{second_anchor}`，"
                f"{second['lines']:,} 行、{second['public_api']} 个公开入口）；{_unit_note(second)}。"
            )
        max_degree = max(int(unit.get("call_degree") or 0) for unit in units)
        busiest = next(
            (unit for unit in units if int(unit.get("call_degree") or 0) == max_degree),
            top,
        )
        paragraphs.append(
            sentence + f"共 {len(units)} 个核心单元，调用关联最多的是 "
            f"`{busiest['name']}`（{max_degree} 条）。"
        )
    mechanisms = _mechanisms(evidence)
    for item in mechanisms[:2]:
        paragraphs.append(_mechanism_topology_paragraph(item))
    if paths:
        path = paths[0]
        paragraphs.append(
            f"关键流程从 `{path['entry']}`（`{path['entry_anchor']}`）经 "
            f"{path['hops']} 跳到 `{path['sink']}`（`{path['sink_anchor']}`）；"
            f"清单共记录 {evidence.get('path_count', len(paths))} 条可解析调用路径。"
        )
    elif mechanism_dossier_chains(mechanisms):
        paragraphs.append("本章的机制调用链见「关键流程与协作机制」小节。")
    else:
        paragraphs.append(
            "本章源码清单未记录可解析的生产调用路径。协作关系需按类型表与依赖方向补读。"
        )
    paragraphs.append(_synthesis_risk(invariants, failures))
    return "\n\n".join(paragraphs)


def mechanism_dossier_chains(mechanisms: list[dict]) -> list[list[dict]]:
    """All chains across the chapter's dossiers (kept small for callers that only test)."""
    out: list[list[dict]] = []
    for item in mechanisms:
        out.extend(mechanism_dossier.chains_of(item))
    return out


def _synthesis_risk(invariants: list[dict], failures: list[dict], scope: str = "本章") -> str:
    risk_parts = []
    if invariants:
        kinds = _theme_text(invariants, "kind")
        risk_parts.append(
            f"不变量 {len(invariants)} 条{kinds}，例如 `{invariants[0]['anchor']}` 处约束了"
            f"{_quoted(invariants[0].get('text'), 72)}。"
        )
    else:
        risk_parts.append(f"{scope}源码清单未记录不变量。")
    if failures:
        modes = _theme_text(failures, "mode")
        risk_parts.append(
            f"失败入口 {len(failures)} 条{modes}，例如 `{failures[0]['anchor']}` 触发"
            f"{_quoted(failures[0].get('reason') or failures[0].get('type'), 72)}。"
        )
    else:
        risk_parts.append(f"{scope}源码清单未记录失败入口。")
    return "".join(risk_parts)


def _theme_text(rows: list[dict], key: str) -> str:
    counts: dict[str, int] = {}
    for row in rows:
        raw = str(row.get(key) or "unknown").strip() or "unknown"
        label = KIND_LABELS.get(raw, MODE_LABELS.get(raw, raw))
        counts[label] = counts.get(label, 0) + 1
    if not counts:
        return ""
    parts = [
        f"{label} {count} 条"
        for label, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    return "（" + "、".join(parts) + "）"


def _mechanisms(evidence: dict) -> list[dict]:
    cached = evidence.get("mechanisms")
    if isinstance(cached, list) and cached:
        return cached
    return mechanism_dossier.build_mechanisms(
        evidence.get("paths") or [],
        evidence.get("invariants") or [],
        evidence.get("failures") or [],
    )


def _sink_names(sinks: list[dict]) -> str:
    """All sink names grouped by owner, one sentence per owner, no method dropped."""
    return mechanism_dossier.summarize_sinks(sinks, max_owners=6, sample=6)


def _mechanism_topology_paragraph(item: Mapping) -> str:
    """One mechanism dossier as an architecture/state-family map."""
    entry = str(item.get("entry") or "")
    anchor = str(item.get("entry_anchor") or entry)
    entries = item.get("entries") or item.get("entry_names") or []
    names = [str(row.get("name") if isinstance(row, Mapping) else row or "") for row in entries]
    chains = mechanism_dossier.chains_of(item)
    steps = max((len(chain) - 1 for chain in chains), default=0)
    bits = [
        f"机制 `{entry}`（`{anchor}`）聚合 {int(item.get('path_count') or 0)} 条路径、"
        f"{len([name for name in names if name])} 个同簇入口"
    ]
    if steps:
        bits.append(f"最长链跨 {steps} 步")
    sinks = item.get("sinks") or []
    summary = mechanism_dossier.summarize_sinks(sinks, max_owners=3, sample=1)
    if summary:
        bits.append(f"落点分布在 {summary}")
    excerpts = item.get("excerpts") or []
    if excerpts:
        first = excerpts[0]
        bits.append(
            f"`{entry}` 的方法摘录覆盖 {len(excerpts)} 个实现示例"
            f"（如 `{first['call']}`，`{first['anchor']}`）"
        )
    return "；".join(bits) + "。"


def _ref(value: object) -> str:
    """A coordinate rendered as inline code, or empty when the fact did not carry one."""
    text = str(value or "").strip()
    return f"（`{text}`）" if text else ""


def _call_sentence(row: Mapping, label: str = "", *, cite: bool = True) -> str:
    call = str(row.get("call") or "")
    if not call:
        return label
    return f"`{call}`{_ref(row.get('anchor')) if cite else ''}"


def _condition_sentences(conditions: list[dict], conditional: list[dict]) -> list[str]:
    out: list[str] = []
    lead_cond = ""
    for index, row in enumerate(conditions[:1]):
        cite = _ref(row.get("anchor")) if index < 2 else ""
        lead_cond = _phaseless(row.get("condition"), 90)
        item = f"条件 `{lead_cond}`"
        if cite:
            item += f"（见 {cite.strip('（）')}）"
        out.append(item)
    for index, row in enumerate(conditional[:2]):
        cond_short = _phaseless(row.get("condition"), 90)
        call_txt = _call_sentence(row, cite=False)
        cite_txt = _ref(row.get("anchor")).strip("（）") if index < 2 else ""
        if (
            cond_short
            and lead_cond
            and (
                cond_short == lead_cond
                or lead_cond.startswith(cond_short)
                or cond_short.startswith(lead_cond[:12])
            )
        ):
            item = f"该条件下调用 {call_txt}"
        elif cond_short:
            item = f"条件 `{cond_short}` 成立时调用 {call_txt}"
        else:
            item = f"分支调用 {call_txt}"
        if cite_txt:
            item += f"（位于 {cite_txt}）"
        out.append(item)
    return out


def body_step_paragraph(
    analysis: Mapping,
    *,
    label: str,
    anchor: str = "",
    sinks: str = "",
    extras: list[str] | None = None,
) -> str:
    """Deterministic step-level narrative: input -> state change -> branch -> sink -> cost.

    Every step cites the call-site/fact coordinate carried by ``analysis``; a missing
    coordinate is omitted rather than backfilled to the entry line. Clauses are joined
    inside complete sentences instead of one-phrase fragments.
    """

    def rows_of(k):
        return [dict(r) for r in (analysis.get(k) or []) if isinstance(r, Mapping)]

    main, conditional, changes, conditions, loops = (
        rows_of(k) for k in ("main", "conditional", "changes", "conditions", "loops")
    )
    inputs = [str(x) for x in (analysis.get("inputs") or []) if str(x)]
    fields = [str(x) for x in (analysis.get("fields_read") or []) if str(x)]
    clauses: list[str] = []
    cite_in = _ref(anchor).strip("（）")
    if inputs:
        names = "、".join(f"`{name}`" for name in inputs[:4])
        clauses.append(
            f"`{label}` 输入侧接收参数 {names}" + (f"（起于 {cite_in}）" if cite_in else "")
        )
    else:
        clauses.append(f"`{label}`{_ref(anchor)}的输入侧无参数")
    if fields:
        clauses.append("并读取字段 " + "、".join(f"`{name}`" for name in fields[:4]))
    if main:
        for index, row in enumerate(main[:3], start=1):
            call_only = _call_sentence(row, cite=False)
            cite_txt = _ref(row.get("anchor")).strip("（）") if index <= 2 else ""
            item = f"步骤 {index} 调用 {call_only}"
            if cite_txt:
                item += f"（见 {cite_txt}）"
            clauses.append(item)
    elif anchor and not conditional:
        clauses.append(f"`{label}`{_ref(anchor)}无主干调用")
    if changes:
        for index, row in enumerate(changes[:3]):
            cite = _ref(row.get("anchor")) if index == 0 else ""
            prefix = "状态变化写入 " if index == 0 else "再写 "
            value = str(row.get("value") or "")
            assignment = f"`{row.get('target')}` {row.get('operator')}"
            if value:
                shown = (
                    f"`{value}`" if value.isascii() and any(c in value for c in '([{")') else value
                )
                assignment += f" {shown}"
            clauses.append(f"{prefix}{assignment}{cite}".rstrip())
    if conditions or conditional:
        clauses.extend(_condition_sentences(conditions, conditional))
    if sinks:
        sink_parts = [s.strip() for s in sinks.split("、") if s.strip()]
        if len(sink_parts) > 1:
            clauses.append(f"落点为 {sink_parts[0]}")
            for sp in sink_parts[1:3]:
                clauses.append(f"另及 {sp}")
        else:
            clauses.append(f"落点为 {sinks}")
    if extras:
        clauses.extend(item for item in extras if item)
    write_count = len(changes)
    branch_count = len(conditional) + len(conditions)
    clauses.append(
        f"`{label}` 代价与边界：可证主干 {len(main)} 步、条件/失败分支 {branch_count} 个"
    )
    loop_note = f"{len(loops)} 循环" if loops else "无循环"
    clauses.append(f"`{label}` 含 {write_count} 写入、{loop_note}")
    return "；".join(c.rstrip("。；") for c in clauses if c.strip()) + "。"


def _phaseless(value: object, limit: int) -> str:
    return _phrase(value, limit) if str(value or "").strip() else ""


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
        chain = [step for step in (row.get("chain") or []) if isinstance(step, Mapping)]
        if chain:
            for i, step in enumerate(chain[:6]):
                tag = "路径起于 " if i == 0 else "接 "
                extras.append(f"{tag}`{step.get('call')}`")
        paths = int(row.get("paths") or 0)
        if paths:
            extras.append(f"本章解析路径中有 {paths} 条经过该入口或落点")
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


def _mechanism_flow_paragraph(item: Mapping) -> str:
    """One mechanism dossier as a flow narrative: every entry chain and its landing."""
    entry = str(item.get("entry") or "")
    anchor = str(item.get("entry_anchor") or entry)
    chains = mechanism_dossier.chains_of(item)
    sentences = [
        f"机制 `{entry}`（`{anchor}`）记录 {int(item.get('path_count') or 0)} 条可解析路径"
    ]
    analysis = item.get("body_analysis")
    if not isinstance(analysis, Mapping) or not analysis:
        analysis = mechanism_dossier.analyze_body(
            str(item.get("entry_body") or ""), anchor, limit=8
        )
    sinks = item.get("sinks") or []
    summary = mechanism_dossier.summarize_sinks(sinks, max_owners=3, sample=2)
    sentences.append(
        body_step_paragraph(
            analysis,
            label=entry,
            anchor=anchor,
            sinks=summary,
        ).rstrip("。")
    )
    chain_entries: set[str] = set()
    for index, chain in enumerate(chains[:3]):
        text = _chain_text(chain, anchors="endpoints" if index == 0 else "none")
        if not text:
            continue
        chain_entries.add(str(chain[0].get("call") or ""))
        sentences.append(f"源码解析路径样本为 {text}")
    entries = item.get("entries") or item.get("entry_names") or []
    names = [str(row.get("name") if isinstance(row, Mapping) else row or "") for row in entries]
    others = [name for name in names if name and name not in chain_entries]
    if others:
        sentences.append("同簇入口还包括 " + "、".join(f"`{name}`" for name in others[:5]))
    invariants = item.get("invariants") or []
    if invariants:
        first = invariants[0]
        sentences.append(f"同文件不变量 `{first['anchor']}`：{_quoted(first.get('text'), 72)}")
    failures = item.get("failures") or []
    if failures:
        first = failures[0]
        sentences.append(
            f"同文件失败入口 `{first['anchor']}`："
            f"{_quoted(first.get('reason') or first.get('type'), 72)}"
        )
    excerpts = item.get("excerpts") or []
    if excerpts:
        sentences.append("源码摘录覆盖 " + _excerpt_citation(excerpts))
    return "。".join(sentences) + "。"


def _mechanism_summary_paragraph(item: Mapping) -> str:
    """Backward-compatible name for the implementation-topology paragraph."""
    return _mechanism_topology_paragraph(item)


def _excerpt_citation(excerpts: list[dict]) -> str:
    """Short citation of the excerpts: two examples plus the remaining count."""
    cited = "、".join(f"`{row['call']}`（`{row['anchor']}`）" for row in excerpts[:2])
    if len(excerpts) > 2:
        cited += f"，另有 {len(excerpts) - 2} 个方法的完整方法体"
    return cited


def _mechanism_constraint_paragraph(item: Mapping) -> str:
    """One mechanism dossier framed as constraint/trade-off evidence."""
    entry = str(item.get("entry") or "")
    anchor = str(item.get("entry_anchor") or entry)
    entries = item.get("entries") or item.get("entry_names") or []
    count = len([row for row in entries if row])
    parts = [
        f"机制 `{entry}`（`{anchor}`）覆盖 {count} 个入口、"
        f"{int(item.get('path_count') or 0)} 条路径、{len(item.get('sinks') or [])} 个落点"
    ]
    excerpts = item.get("excerpts") or []
    if excerpts:
        parts.append(f"`{entry}` 的实现摘录见 " + _excerpt_citation(excerpts))
    invariants = item.get("invariants") or []
    if invariants:
        first = invariants[0]
        parts.append(f"约束落在 `{first['anchor']}`：{_quoted(first.get('text'), 72)}")
    failures = item.get("failures") or []
    if failures:
        first = failures[0]
        parts.append(
            f"失败处理示例 `{first['anchor']}`："
            f"{_quoted(first.get('reason') or first.get('type'), 72)}"
        )
    return "；".join(parts) + "。"


def _unit_fact(unit: Mapping) -> str:
    api = "、".join(f"`{name}`" for name in (unit.get("api") or [])[:3])
    declaration = unit.get("declaration_anchor") or unit["anchor"]
    detail = (
        f"`{unit['package']}@{unit['name']}`（{unit.get('kind', 'unknown')}，"
        f"声明 {declaration}，{unit['lines']:,} 行、"
        f"{unit['public_api']} 个公开入口、调用关联 {unit.get('call_degree', 0)} 条；"
        f"示例方法 {unit['symbol']} @ {unit['anchor']}"
    )
    if api:
        detail += f"，API：{api}"
    return detail + f"，职责：{_unit_note(unit)}"


def _distinct_path_rows(paths: list[dict], limit: int) -> list[dict]:
    seen: set[tuple[str, str, int]] = set()
    rows: list[dict] = []
    for row in paths:
        key = (str(row.get("entry") or ""), str(row.get("sink") or ""), int(row.get("hops") or 0))
        if key in seen:
            continue
        seen.add(key)
        rows.append(row)
        if len(rows) >= limit:
            break
    return rows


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
        "symbols": "、".join(evidence.get("symbols") or []),
        "anchors": "、".join(evidence.get("anchors") or []),
        "excerpts": excerpt_text or "无",
        "foreign_symbols": _foreign_symbols(ctx),
        **mechanism_payload,
    }


def _flow_paths_paragraph(evidence: dict, paths: list[dict], units: list[dict]) -> str:
    if not paths:
        return "本章源码清单未记录可解析的生产调用路径；协作关系按核心单元与依赖方向归纳。"
    lead = paths[0]
    sentence = (
        f"本章选取 {len(paths)} 条代表性生产调用路径。主链从 `{lead['entry']}`"
        f"（`{lead['entry_anchor']}`）经 {lead['hops']} 跳到 `{lead['sink']}`"
        f"（`{lead['sink_anchor']}`）。"
    )
    if len(paths) > 1:
        second = paths[1]
        sentence += f"另一条从 `{second['entry']}` 到 `{second['sink']}`（{second['hops']} 跳）。"
    target_unit = str(units[0].get("name") or "") if units else ""
    total = evidence.get("path_count", len(paths))
    tail = f"清单共记录 {total} 条可解析路径，以上为主链示例；"
    if target_unit:
        tail += f"调用方从这些入口进入 `{target_unit}` 所在实现单元。"
    else:
        tail += "以上为主链示例。"
    return sentence + tail


def _flow_units_paragraph(units: list[dict]) -> str:
    if not units:
        return ""
    top = units[0]
    anchor = top.get("declaration_anchor") or top["anchor"]
    leaders = f"`{top['name']}`（`{anchor}`，{top['lines']:,} 行、{top['public_api']} 个公开入口）"
    if len(units) > 1:
        second = units[1]
        leaders += (
            f"、`{second['name']}`（{second['lines']:,} 行、{second['public_api']} 个公开入口）"
        )
    more = f"等 {len(units)} 个核心单元" if len(units) > 2 else ""
    degrees = "；".join(f"`{unit['name']}` {unit.get('call_degree', 0)} 条" for unit in units[:3])
    return f"核心单元为 {leaders}{more}；调用关联分别为 {degrees}。"


def _chapter_tag(evidence: Mapping) -> str:
    cn = _int(evidence.get("chapter"))
    return f"第{cn}章" if cn else "本章"


def _flow_dependencies_paragraph(dependencies: list[dict], evidence: dict) -> str:
    external_rows = [row for row in dependencies if not row.get("internal")]
    internal_rows = [row for row in dependencies if row.get("internal")]
    counts = evidence.get("dependency_counts") or {}
    external_total = int(counts.get("external", len(external_rows)))
    internal_total = int(counts.get("internal", len(internal_rows)))
    shared = evidence.get("dependencies_shared_with")
    tag = _chapter_tag(evidence)
    if shared:
        return (
            f"{tag}的包级依赖范围与第{shared}章共享：项目内 {internal_total} 条、"
            f"外部 {external_total} 条，明细不在本章重复展开。"
        )
    if internal_rows:
        top_dep = internal_rows[0]
        return (
            f"本章记录 {internal_total} 条项目内包依赖、{external_total} 条外部"
            f"（标准库/第三方）引用；项目内引用次数最高的是 `{top_dep['source']}` → "
            f"`{top_dep['target']}`（{top_dep['target_role_label']}，{top_dep['weight']} 次）。"
        )
    sample = external_rows[0] if external_rows else dependencies[0]
    return (
        f"本章记录 0 条项目内包依赖、{external_total} 条外部（标准库/第三方）引用"
        f"（如 `{sample['source']}` → `{sample['target']}`，{sample['weight']} 次）；"
        "外部导入只说明运行依赖，不构成项目内耦合。"
    )


def _flow_constraint_paragraph(invariants: list[dict], failures: list[dict]) -> str:
    constraints: list[str] = []
    if invariants:
        example = invariants[0]
        constraints.append(
            f"不变量共 {len(invariants)} 条{_theme_text(invariants, 'kind')}，"
            f"示例 `{example['anchor']}`：{_quoted(example.get('text'), 72)}。"
        )
    else:
        constraints.append("源码清单未记录不变量。")
    if failures:
        example = failures[0]
        constraints.append(
            f"失败入口共 {len(failures)} 条{_theme_text(failures, 'mode')}，"
            f"示例 `{example['anchor']}`："
            f"{_quoted(example.get('reason') or example.get('type'), 72)}。"
        )
    else:
        constraints.append("源码清单未记录失败入口。")
    return "".join(constraints)


def flows_fallback(evidence: dict) -> str:
    """Deterministic flow narrative: mechanism chains first, then paths/deps/constraints."""
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    paths = evidence.get("paths") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    paragraphs: list[str] = []
    for item in _mechanisms(evidence)[:3]:
        paragraphs.append(_mechanism_flow_paragraph(item))
    paragraphs.append(_flow_paths_paragraph(evidence, paths, units))
    if units:
        paragraphs.append(_flow_units_paragraph(units))
    if dependencies:
        paragraphs.append(_flow_dependencies_paragraph(dependencies, evidence))
    elif roles:
        paragraphs.append(f"包的分层角色为：{_role_phrase(roles)}。")
    if invariants or failures:
        paragraphs.append(_flow_constraint_paragraph(invariants, failures))
    return "\n\n".join(paragraphs)


def _top_role(roles: list[dict]) -> dict | None:
    if not roles:
        return None
    return sorted(roles, key=lambda row: (-_int(row.get("fan_in")), str(row.get("name") or "")))[0]


def _tradeoff_constraint_text(invariants: list[dict], failures: list[dict]) -> list[str]:
    """Constraint and failure sentences for the deterministic trade-off narrative."""
    parts: list[str] = []
    if invariants:
        example = invariants[0]
        parts.append(
            f"约束侧记录 {len(invariants)} 条不变量{_theme_text(invariants, 'kind')}。"
            f"示例 `{example['anchor']}` 约束了{_quoted(example.get('text'), 72)}。"
        )
    else:
        parts.append("源码清单未记录不变量。")
    if failures:
        example = failures[0]
        parts.append(
            f"失败侧记录 {len(failures)} 条入口{_theme_text(failures, 'mode')}。"
            f"示例 `{example['anchor']}` 触发{_quoted(example.get('reason') or example.get('type'), 72)}。"
        )
    else:
        parts.append("源码清单未记录失败入口。")
    return parts


def tradeoffs_fallback(evidence: dict) -> str:
    """Deterministic classic-design narrative derived from units and constraints."""
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    paragraphs: list[str] = []
    if units:
        top = units[0]
        top_decl = top.get("declaration_anchor") or top["anchor"]
        sentence = (
            f"本章的核心设计围绕 `{top['name']}`（`{top_decl}`，{top['lines']:,} 行、"
            f"{top['public_api']} 个公开入口、调用关联 {top.get('call_degree', 0)} 条）展开。"
        )
        if len(units) > 1:
            second = units[1]
            second_decl = second.get("declaration_anchor") or second["anchor"]
            sentence += (
                f"并以 `{second['name']}`（`{second_decl}`，{second['lines']:,} 行、"
                f"{second['public_api']} 个公开入口）为下一级支撑。"
            )
        paragraphs.append(sentence)
    else:
        paragraphs.append("本章未记录可列出的实质单元。设计取舍需结合完整源码清单判断。")
    if roles:
        top_role = _top_role(roles)
        if top_role is not None:
            paragraphs.append(
                f"依赖角色上，{_role_phrase(roles)}。"
                f"其中 `{top_role['name']}` 被项目内包依赖 {top_role['fan_in']} 处、"
                f"记录外部（标准库/第三方）导入 {top_role.get('external_dependencies', 0)} 条。"
            )
    if dependencies:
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
    for item in _mechanisms(evidence)[:2]:
        paragraphs.append(_mechanism_constraint_paragraph(item))
    constraint_text = _tradeoff_constraint_text(invariants, failures)
    paragraphs.append("".join(constraint_text))
    return "\n\n".join(paragraphs)


def _flow_bullets(evidence: dict) -> list[str]:
    paths = evidence.get("paths") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    tag = _chapter_tag(evidence)
    lines: list[str] = []
    if paths:
        example = paths[0]
        lines.append(
            f"- **调用路径**：{tag}共 {evidence.get('path_count', len(paths))} 条，示例 `{example['entry']}` → "
            f"`{example['sink']}`（{example['hops']} 跳，`{example['entry_anchor']}` → "
            f"`{example['sink_anchor']}`）。"
        )
    else:
        lines.append(f"- **调用路径**：{tag}源码清单未记录可解析的生产调用路径。")
    if dependencies:
        example = dependencies[0]
        internal_rows = [row for row in dependencies if row.get("internal")]
        example = internal_rows[0] if internal_rows else dependencies[0]
        counts = evidence.get("dependency_counts") or {}
        lines.append(
            f"- **依赖协作**：{tag}共 {counts.get('total', len(dependencies))} 条"
            f"（项目内 {counts.get('internal', len(internal_rows))} 条、"
            f"外部 {counts.get('external', len(dependencies) - len(internal_rows))} 条），"
            f"示例 `{example['source']}` → `{example['target']}`"
            f"（{example['target_role_label']}，{example['weight']} 次）。"
        )
    else:
        lines.append(f"- **依赖协作**：{tag}源码清单未记录包间依赖。")
    if invariants:
        example = invariants[0]
        lines.append(
            f"- **不变量**：{tag}共 {len(invariants)} 条{_theme_text(invariants, 'kind')}；"
            f"示例 `{example['anchor']}`：{_phrase(example.get('text'), 72)}。"
        )
    else:
        lines.append(f"- **不变量**：{tag}源码清单未记录不变量。")
    if failures:
        example = failures[0]
        lines.append(
            f"- **失败入口**：{tag}共 {len(failures)} 条{_theme_text(failures, 'mode')}；"
            f"示例 `{example['anchor']}`："
            f"{_phrase(example.get('reason') or example.get('type'), 72)}。"
        )
    else:
        lines.append(f"- **失败入口**：{tag}源码清单未记录失败入口。")
    return lines


def _tradeoff_bullets(evidence: dict) -> list[str]:
    roles = evidence.get("packages") or []
    units = evidence.get("units") or []
    dependencies = evidence.get("dependencies") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    tag = _chapter_tag(evidence)
    lines: list[str] = []
    if units:
        top = units[0]
        declaration = top.get("declaration_anchor") or top["anchor"]
        lines.append(
            f"- **核心单元**：`{top['name']}`（`{declaration}`，{top['lines']:,} 行、"
            f"{top['public_api']} 个公开入口、调用关联 {top.get('call_degree', 0)} 条）。"
        )
    else:
        lines.append(f"- **核心单元**：{tag}未记录可列出的实质单元。")
    top_role = _top_role(roles)
    if top_role is not None:
        counts = evidence.get("dependency_counts") or {}
        total = _int(counts.get("total", len(dependencies)))
        internal_total = _int(
            counts.get("internal", sum(1 for row in dependencies if row.get("internal")))
        )
        lines.append(
            f"- **依赖方向**：{tag}中 `{top_role['name']}` 为{top_role['role_label']}，"
            f"被项目内包依赖 {top_role['fan_in']} 处；本章共记录 {total} 条依赖"
            f"（项目内 {internal_total} 条）。"
        )
    else:
        lines.append(f"- **依赖方向**：{tag}源码清单未记录包依赖。")
    if invariants:
        example = invariants[0]
        lines.append(
            f"- **不变量约束**：{tag}共 {len(invariants)} 条{_theme_text(invariants, 'kind')}；"
            f"示例 `{example['anchor']}`：{_phrase(example.get('text'), 72)}。"
        )
    else:
        lines.append(f"- **不变量约束**：{tag}源码清单未记录不变量。")
    if failures:
        example = failures[0]
        lines.append(
            f"- **失败处理**：{tag}共 {len(failures)} 条{_theme_text(failures, 'mode')}；"
            f"示例 `{example['anchor']}`："
            f"{_phrase(example.get('reason') or example.get('type'), 72)}。"
        )
    else:
        lines.append(f"- **失败处理**：{tag}源码清单未记录失败入口。")
    return lines


FLOWS_INTRO = (
    "本节沿 {paths} 条代表性生产调用路径梳理组件协作，并标注不变量与失败点所在的源码坐标。"
)
TRADEOFFS_INTRO = "第{num}章围绕 {units} 个核心单元与 {deps} 条依赖关系，归纳经典设计选择、约束与权衡。"


def _risk_bullets(evidence: dict) -> list[str]:
    roles = evidence.get("packages") or []
    invariants = evidence.get("invariants") or []
    failures = evidence.get("failures") or []
    tag = _chapter_tag(evidence)
    lines: list[str] = []
    if roles:
        parts = [
            f"`{row['name']}`（{row['role_label']}，被项目内包依赖 {row['fan_in']} 处）"
            for row in roles[:4]
        ]
        lines.append(f"- **依赖角色**：{tag}" + "、".join(parts) + "。")
    if invariants:
        example = invariants[0]
        lines.append(
            f"- **不变量**：{tag}共 {len(invariants)} 条{_theme_text(invariants, 'kind')}；"
            f"示例 `{example['anchor']}`：{_phrase(example.get('text'), 72)}。"
        )
    else:
        lines.append(f"- **不变量**：{tag}源码清单未记录不变量。")
    if failures:
        example = failures[0]
        lines.append(
            f"- **失败入口**：{tag}共 {len(failures)} 条{_theme_text(failures, 'mode')}；"
            f"示例 `{example['anchor']}`："
            f"{_phrase(example.get('reason') or example.get('type'), 72)}。"
        )
    else:
        lines.append(f"- **失败入口**：{tag}源码清单未记录失败入口。")
    return lines


def core_mechanism_section(cn: int, heading_no: int, evidence: Mapping) -> list[str]:
    """Deep-read evidence appendix: mechanism facts as coordinates/lists, not step prose."""
    rows = mechanism_facts.core_evidence_lines(evidence)
    if not rows:
        return []
    out = ["", f"### {cn}.{heading_no}.2 核心机制事实", ""]
    parsed: list[tuple[str, str, str]] = []
    for row in rows:
        match = re.match(r"^- `([^`]+)`（`([^`]+)`）\s*(.*)$", row)
        if match:
            label, anchor, detail = match.groups()
            out.append(
                f"- `{label}`（`{anchor}`）的状态变化、条件分支、失败返回与恢复清理见下表。"
            )
            parsed.append((label, anchor, detail))
        else:
            out.append(row)
    if parsed:
        out += ["", "| 机制 | 坐标 | 事实 |", "| --- | --- | --- |"]
        for label, anchor, detail in parsed:
            out.append(f"| `{label}` | `{anchor}` | {detail.replace('|', '/')} |")
    out.append("")
    return out
