#!/usr/bin/env python3
"""Per-entry behavior paragraphs split out of `ingest.design_walkthrough`."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence


def _behavior_outcome(analysis: Mapping, result_text: str) -> str:
    from ingest import design_walkthrough as _w

    changes = [row for row in (analysis.get("changes") or []) if isinstance(row, Mapping)]
    total = int(analysis.get("changes_total") or len(changes))
    bits: list[str] = []
    batch = assignment_batch_summary(changes) if changes else None
    if batch is not None and int(batch["count"]) == total:
        bits.append("状态写入：" + assignment_batch_text(batch, include_pattern=False))
    elif total:
        targets = [str(row.get("target") or "") for row in changes if row.get("target")]
        unique = list(dict.fromkeys(targets))
        target_text = "、".join(f"`{name}`" for name in unique[:2])
        if len(unique) > 2:
            target_text += " 等"
        bits.append(f"状态写入 {total} 处" + (f"（{target_text}）" if target_text else ""))
    tokens = _w._result_types(result_text)
    if tokens:
        bits.append("返回 " + "、".join(f"`{token}`" for token in tokens[:3]))
    if not bits:
        bits.append("无本地状态写入")
    return "，".join(bits)


def _behavior_entry_text(record: Mapping) -> str:
    inputs = [str(item) for item in record.get("inputs") or [] if str(item)]
    facts: list[str] = []
    summary = str(record.get("summary") or "").replace("“", "").replace("”", "")
    if summary:
        facts.append(f"职责：{summary}")
    inputs_text = ""
    if inputs:
        shown = "、".join(f"`{name}`" for name in inputs[:4])
        more = f" 等 {len(inputs)} 个" if len(inputs) > 4 else ""
        inputs_text = f"参数 {shown}{more}"
    outcome = str(record.get("outcome") or "")
    has_outcome = bool(outcome and outcome != "无本地状态写入")
    signature_coord = str(record.get("signature_coord") or "")
    if has_outcome and signature_coord:
        outcome = f"{outcome}（`{signature_coord}`）"
    elif not has_outcome and inputs_text and signature_coord:
        inputs_text = f"{inputs_text}（`{signature_coord}`）"
    if inputs_text:
        facts.append(inputs_text)
    if has_outcome:
        if inputs_text:
            facts[-1] = f"{facts[-1]}，{outcome}"
        else:
            facts.append(outcome)
    failures = str(record.get("failures") or "")
    if failures:
        facts.append(failures)
    if not facts:
        facts.append("无额外行为约束")
    return f"`{record['name']}`（`{record['coord']}`）：" + "；".join(facts)


def _behavior_lead(owner: str, core_entry: str, count: int) -> str:
    """Lead-in for the non-core public entries; name the core entry so counts close."""
    if core_entry:
        total = count + 1
        core = f"{owner}.{core_entry}" if owner else core_entry
        return (
            f"除核心入口外，其余公开入口行为见下（`{owner}` 共 {total} 个公开入口）。"
            f"核心入口 `{core}` 已在机制流程与事实表展开，这里只补充其余入口的边界。"
        )
    return f"其余公开入口的行为边界如下（共 {count} 个）："


def entry_behavior_paragraph(unit: Mapping, info: Mapping | None = None) -> str:
    from ingest import design_walkthrough as _w

    rel = _w._norm_rel(unit.get("rel") or unit.get("file"))
    if not rel:
        return ""
    lines = _w._source_file_lines(rel)
    if not lines:
        return ""
    api_lines = unit.get("api_lines")
    api_map = api_lines if isinstance(api_lines, Mapping) else {}
    core_entry = _w._unit_core_entry(unit, info)
    owner = str(unit.get("name") or "")
    entries: list[str] = []
    seen_signatures: set[tuple[tuple[str, ...], str]] = set()
    for raw_method in unit.get("api") or []:
        method = str(raw_method)
        if not method or method == core_entry:
            continue
        try:
            decl_line = int(str(api_map.get(method) or ""))
        except (TypeError, ValueError):
            decl_line = 0
        if decl_line <= 0:
            decl_line = _w._method_line(unit, method)
        if decl_line <= 0:
            continue
        try:
            body = _w._excerpt.complete_text(rel, decl_line) or ""
        except (OSError, ValueError):
            body = ""
        if not body:
            continue
        coord = _w._coord(rel, decl_line)
        analysis = _w.mechanism_dossier.analyze_body(body, coord, limit=12, change_limit=32)
        comments = _w._leading_comments(lines, decl_line)
        inputs, result_text = _w._signature_parts(body)
        if not inputs:
            inputs = [str(item) for item in analysis.get("inputs") or [] if str(item)]
        outcome = _behavior_outcome(analysis, result_text)
        signature = (tuple(inputs), outcome)
        duplicate_signature = signature in seen_signatures
        seen_signatures.add(signature)
        record = {
            "name": f"{owner}.{method}" if owner else method,
            "coord": coord,
            "summary": _w._method_summary(unit, method, comments),
            "inputs": inputs,
            "outcome": outcome,
            "signature_coord": coord if duplicate_signature else "",
            "failures": _w._behavior_failures(analysis, lines, rel, comments),
        }
        entries.append(_behavior_entry_text(record))
    if not entries:
        return ""
    return _behavior_lead(owner, str(core_entry or ""), len(entries)) + "。".join(entries) + "。"


_FIELD_BATCH_MIN = 6
_FIELD_PLACEHOLDER = "<字段>"


def _assignment_verb(operator: str, template: str) -> str:
    if operator == "+=":
        return "逐项累加"
    if operator == "-=":
        return "逐项累减"
    if operator in ("=", ":=") and re.search(r"(?:^|[^=!<>])-(?!=)", template):
        return "逐项求差"
    return "逐项写入"


def _assignment_from_fact_item(item: str) -> dict | None:
    text = item.strip().rstrip("→").strip()
    if text.startswith("[状态写入]"):
        text = text[len("[状态写入]") :].strip()
    match = re.match(r"^`(.+)`（([^（）]+)）$", text)
    if not match:
        return None
    assignment, anchor = match.group(1), match.group(2)
    for operator in ("+=", "-=", "*=", "/=", "="):
        marker = f" {operator} "
        if marker in assignment:
            target, value = assignment.split(marker, 1)
            return {
                "target": target.strip(),
                "operator": operator,
                "value": value.strip(),
                "anchor": anchor.strip(),
            }
    return None


def _compress_fact_detail(detail: str) -> str:
    """Replace a homogeneous field-assignment run in a fact cell with its summary."""
    sep = " → " if " → " in detail else "；"
    if sep not in detail:
        return detail
    prefix = ""
    parts = detail.split(sep)
    if parts and "源码顺序：" in parts[0] and not parts[0].lstrip().startswith(("[状态写入]", "`")):
        before, _, rest = parts[0].partition("源码顺序：")
        prefix = before + "源码顺序："
        parts[0] = rest
    out: list[str] = []
    changed = False
    index = 0
    while index < len(parts):
        run: list[dict] = []
        cursor = index
        while cursor < len(parts):
            parsed = _assignment_from_fact_item(parts[cursor])
            if parsed is None:
                break
            run.append(parsed)
            cursor += 1
        if len(run) >= _FIELD_BATCH_MIN:
            batch = assignment_batch_summary(run)
            if batch is not None:
                out.append(f"（概要）{assignment_batch_text(batch)}（{len(run)} 项状态写入合并）")
                changed = True
                index = cursor
                continue
        out.append(parts[index])
        index += 1
    if not changed:
        return detail
    return prefix + sep.join(out)


def assignment_batch_summary(changes: Sequence[Mapping]) -> dict | None:
    """Recognise a field-by-field batch assignment on one aggregate value.

    A merge or subtraction that writes a dozen fields one line at a time is a single
    mechanism-level fact; collapsing it keeps the narrative and table a summary instead
    of replaying the body. Returns ``None`` when the rows are not one consistent pattern.
    """
    rows = [row for row in changes if isinstance(row, Mapping)]
    if len(rows) < _FIELD_BATCH_MIN:
        return None
    operators = {str(row.get("operator") or "").strip() for row in rows}
    if len(operators) != 1:
        return None
    operator = next(iter(operators))
    if operator not in ("=", ":=", "+=", "-=", "*=", "/="):
        return None
    prefixes: list[str] = []
    leaves: list[str] = []
    values: list[str] = []
    for row in rows:
        target = str(row.get("target") or "").strip()
        if "." not in target:
            return None
        prefix, leaf = target.rsplit(".", 1)
        if not prefix or not leaf or "." in leaf:
            return None
        prefixes.append(prefix)
        leaves.append(leaf)
        values.append(str(row.get("value") or "").strip())
    if len(set(prefixes)) != 1 or len(set(leaves)) != len(leaves):
        return None
    first_leaf = leaves[0]
    template = (
        values[0].replace(first_leaf, _FIELD_PLACEHOLDER)
        if first_leaf and first_leaf in values[0]
        else values[0]
    )
    for leaf, value in zip(leaves[1:], values[1:], strict=False):
        expected = (
            template.replace(_FIELD_PLACEHOLDER, leaf)
            if _FIELD_PLACEHOLDER in template
            else template
        )
        if value != expected:
            return None
    coord = _batch_coord(rows)
    pattern = f"{prefixes[0]}.{_FIELD_PLACEHOLDER} {operator}"
    if template:
        pattern += f" {template}"
    return {
        "count": len(rows),
        "coord": coord,
        "operator": operator,
        "pattern": pattern,
        "verb": _assignment_verb(operator, template),
    }


def _batch_coord(rows: Sequence[Mapping]) -> str:
    anchors = [str(row.get("anchor") or "") for row in rows if str(row.get("anchor") or "")]
    if not anchors:
        return ""
    first_rel, _, first_line = anchors[0].rpartition(":")
    last_rel, _, last_line = anchors[-1].rpartition(":")
    if first_line.isdigit() and last_line.isdigit() and first_rel == last_rel:
        return f"{first_rel}:{first_line}-{last_line}" if first_line != last_line else anchors[0]
    return anchors[0]


def assignment_batch_text(summary: Mapping, *, include_pattern: bool = True) -> str:
    """One clause naming a batch assignment's field count, location and pattern.

    The public-entry behavior summary keeps only the conclusion and coordinates; the
    assignment pattern is expanded once in the core mechanism facts section and table.
    """
    coord = str(summary.get("coord") or "")
    where = f"（`{coord}`）" if coord else ""
    count = int(summary.get("count") or 0)
    text = f"对 {count} 个字段{summary.get('verb') or '逐项写入'}{where}"
    if include_pattern and summary.get("pattern"):
        text += f"，模式为 `{summary.get('pattern')}`"
    return text


def _return_effect(text: str) -> str:
    raw = " ".join(str(text or "").split()).rstrip(";")
    match = re.match(r"^(return|panic|raise|throw)\b(.*)$", raw)
    if not match:
        return "直接返回"
    verb, rest = match.group(1), match.group(2).strip()
    if verb in ("return", "raise", "throw"):
        return f"返回 `{rest}`" if rest else "直接返回"
    return f"触发 `panic`{('：' + rest) if rest else ''}"
