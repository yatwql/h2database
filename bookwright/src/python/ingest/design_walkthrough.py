"""Deterministic walkthrough and delegation facts for design narrative sections.

Renders source-grounded unit paragraphs, forwarding/observation supplements, and the
prompt facts enriched with public method doc comments. Every symbol and coordinate comes
from the unit inventory and the source, so callers stay behaviour-identical when the
provider is absent.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping

from ingest import mechanism_dossier, mechanism_facts, source_model
from ingest.design_behavior import (
    entry_behavior_paragraph,
)
from ingest.design_evidence import _norm_rel
from ingest.design_fallbacks import (
    _prompt_facts as _base_prompt_facts,
)
from ingest.design_fallbacks import incremental_core_entry_note
from lib import _excerpt, _fsutil, _mdutil


def _primary_line(unit: Mapping) -> int:
    """First public method/function definition line, else the unit's own declaration."""
    api_lines = unit.get("api_lines")
    lines = api_lines if isinstance(api_lines, Mapping) else {}
    for item in unit.get("api") or []:
        raw = str(lines.get(str(item)) or "").strip()
        lineno = int(raw) if raw.isdigit() else 0
        if lineno > 0:
            return lineno
    for value in lines.values():
        try:
            lineno = int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            lineno = 0
        if lineno > 0:
            return lineno
    try:
        return int(unit.get("line") or 0)
    except (TypeError, ValueError):
        return 0


def _substantive_line(unit: Mapping, rel: str) -> int:
    """Definition line of the unit's most substantial public method, not the first one.

    Deep-read excerpts were landing on a one-line forwarder (the first public method);
    picking the longest complete body among the recorded API lines gives the draft the
    method that carries the mechanism.
    """
    api_lines = unit.get("api_lines")
    lines = api_lines if isinstance(api_lines, Mapping) else {}
    candidates: list[int] = []
    for item in unit.get("api") or []:
        raw = str(lines.get(str(item)) or "").strip()
        lineno = int(raw) if raw.isdigit() else 0
        if lineno > 0 and lineno not in candidates:
            candidates.append(lineno)
        if len(candidates) >= 12:
            break
    if not candidates:
        return _primary_line(unit)
    best, best_len = candidates[0], -1
    for lineno in candidates:
        try:
            text = _excerpt.complete_text(rel, lineno)
        except (OSError, ValueError):
            text = ""
        size = len(text) if isinstance(text, str) else 0
        if size > best_len:
            best, best_len = lineno, size
    return best


def source_excerpt(unit: dict, limit: int = 60) -> str:
    """A complete method/declaration excerpt for a walkthrough draft.

    Picks the complete method body of the unit's most substantial public method and falls
    back to the unit declaration; no excerpt is produced when the complete span cannot be
    established.
    """
    rel = str(unit.get("rel") or unit.get("file") or "")
    if not rel:
        return ""
    line = _substantive_line(unit, rel)
    if line <= 0:
        return ""
    # Never fall back to a fixed-width slice: an incomplete method body would let the
    # model describe braces or behaviour the excerpt does not actually contain.
    complete = _excerpt.complete_text(rel, line)
    return complete if isinstance(complete, str) else ""


def _coord(rel: str, line: int) -> str:
    return f"{rel}:{line}" if rel and line > 0 else rel


def _span_coord(rel: str, start: int, end: int) -> str:
    if not rel or start <= 0:
        return ""
    return f"{rel}:{start}-{end}" if end > start else f"{rel}:{start}"


def _anchor_line(anchor: object) -> int:
    tail = str(anchor or "").rpartition(":")[2]
    return int(tail) if tail.isdigit() else 0


def _source_file_lines(rel: str) -> list[str]:
    if not rel:
        return []
    try:
        path = _excerpt.locate(rel)
        return [line.rstrip("\r\n") for line in _fsutil.read_lines(path)]
    except Exception:
        return []


def _leading_comments(lines: list[str], decl_line: int) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    index = decl_line - 2
    while index >= 0:
        raw = lines[index].strip()
        if not raw:
            break
        match = re.match(r"^(?://+|#+)\s?(.*)$", raw)
        if not match:
            break
        found.append((index + 1, match.group(1).strip()))
        index -= 1
    found.reverse()
    return found


def _match_paren(text: str, start: int) -> int:
    depth = 0
    for index in range(start, len(text)):
        if text[index] == "(":
            depth += 1
        elif text[index] == ")":
            depth -= 1
            if depth == 0:
                return index
    return -1


def _first_code_line(body: str) -> str:
    for line in str(body or "").splitlines():
        if line.strip():
            return line.strip()
    return ""


def _split_result_tokens(text: str) -> list[str]:
    cleaned = text.strip()
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = cleaned[1:-1].strip()
    tokens: list[str] = []
    depth = 0
    current = ""
    for char in cleaned:
        if char in "([<":
            depth += 1
        elif char in ")]>":
            depth = max(0, depth - 1)
        if char == "," and depth == 0:
            tokens.append(current)
            current = ""
        else:
            current += char
    tokens.append(current)
    ignored = {"error", "exception", "throwable", "none", "void", "noreturn"}
    return [
        token.strip() for token in tokens if token.strip() and token.strip().lower() not in ignored
    ]


def _result_tokens(body: str) -> list[str]:
    head = _first_code_line(body)
    if re.match(r"^func\b", head):
        pos = head.find("(")
        if pos < 0:
            return []
        end = _match_paren(head, pos)
        if end < 0:
            return []
        # A receiver list precedes the method name; skip it before reading the
        # parameter list and the result expression.
        if head[:pos].strip() == "func":
            pos = head.find("(", end + 1)
            if pos < 0:
                return []
            end = _match_paren(head, pos)
            if end < 0:
                return []
        result = head[end + 1 :]
        brace = result.find("{")
        if brace >= 0:
            result = result[:brace]
        return _split_result_tokens(result)
    match = re.match(r"^(?:async\s+)?def\s+\w+\s*\(", head)
    if match:
        pos = head.find("(")
        end = _match_paren(head, pos)
        if end < 0:
            return []
        arrow = head.find("->", end)
        if arrow < 0:
            return []
        return _split_result_tokens(head[arrow + 2 :].rstrip(":"))
    return []


def _receiver_name(body: str) -> str:
    head = _first_code_line(body)
    if re.match(r"^func\b", head):
        pos = head.find("(")
        if pos >= 0:
            end = _match_paren(head, pos)
            inner = head[pos + 1 : end].strip() if end > pos else ""
            match = re.match(r"([A-Za-z_]\w*)?\s*\*?\s*([A-Za-z_]\w*)", inner)
            if match:
                return str(match.group(1) or match.group(2))
        return ""
    match = re.match(r"^(?:async\s+)?def\s+\w+\s*\(\s*([A-Za-z_]\w*)", head)
    return str(match.group(1)) if match else ""


def _package_units(info: Mapping | None) -> dict[str, dict]:
    units: dict[str, dict] = {}
    if not isinstance(info, Mapping):
        return units
    for key in ("classes", "key_classes", "unit_surface"):
        for unit in info.get(key) or []:
            if isinstance(unit, Mapping) and unit.get("name"):
                units.setdefault(str(unit["name"]), dict(unit))
    return units


def _primary_mechanism_entry(info: Mapping | None) -> str:
    """The package's primary core mechanism entry when the source inventory has one."""
    if not isinstance(info, Mapping):
        return ""
    paths = [dict(row) for row in info.get("paths") or [] if isinstance(row, Mapping)]
    if not paths:
        return ""
    mechanisms = mechanism_dossier.build_mechanisms(
        paths,
        info.get("invariants") or [],
        info.get("failures") or [],
        limit=1,
    )
    for item in mechanisms[:1]:
        entry = str(item.get("entry") or "")
        if entry:
            return entry.rsplit(".", 1)[-1]
    return ""


def _unit_core_entry(unit: Mapping, info: Mapping | None) -> str:
    """The unit's public method that is the package's core mechanism entry."""
    entry = _primary_mechanism_entry(info)
    if not entry:
        return ""
    api = {str(name) for name in unit.get("api") or []}
    return entry if entry in api else ""


def _without_entry_methods(unit: Mapping, entry: str) -> dict:
    """Copy of a unit with the already-described core entry removed from its API surface."""
    clone = dict(unit)
    for key in ("api", "api_lines", "api_summaries", "method_lines"):
        raw = unit.get(key)
        if isinstance(raw, Mapping):
            clone[key] = {k: v for k, v in raw.items() if str(k) != entry}
        elif isinstance(raw, list):
            clone[key] = [item for item in raw if str(item) != entry]
    return clone


def _method_line(unit: Mapping, method: str) -> int:
    for key in ("api_lines", "method_lines"):
        raw = unit.get(key)
        if isinstance(raw, Mapping) and raw.get(method):
            try:
                value = int(str(raw.get(method)))
            except (TypeError, ValueError):
                value = 0
            if value > 0:
                return value
    rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    for lineno, line in enumerate(_source_file_lines(rel), 1):
        if re.search(rf"\b{re.escape(method)}\s*\(", line) and re.search(
            r"\b(?:func|def|fn)\b", line
        ):
            return lineno
    return 0


def _delegate_target(unit: Mapping, info: Mapping | None, call: str, method: str) -> dict | None:
    parts = [part for part in str(call or "").split(".") if part]
    if len(parts) < 3:
        return None
    field_name = parts[-2]
    type_name = ""
    fields = unit.get("fields")
    if isinstance(fields, list):
        for field in fields:
            if not isinstance(field, Mapping) or str(field.get("name") or "") != field_name:
                continue
            raw = str(field.get("type") or "").strip().lstrip("*&")
            type_name = raw.split("[", 1)[0].split(" ", 1)[0]
            break
    units = _package_units(info)
    target = units.get(type_name) if type_name else None
    if target is None:
        target = units.get(field_name)
    if target is None:
        return None
    rel = str(target.get("rel") or target.get("file") or "").replace("\\", "/")
    line = _method_line(target, method)
    if not rel or line <= 0:
        return None
    owner = type_name or str(target.get("name") or "")
    return {
        "call": str(call),
        "prefix": str(call).rsplit(".", 1)[0],
        "owner": owner,
        "method": method,
        "anchor": _coord(rel, line),
        "rel": rel,
    }


def _side_effect_call(call: str) -> bool:
    verbs = (
        mechanism_facts.PERSIST_VERBS | mechanism_facts.VERIFY_VERBS | mechanism_facts.CLEANUP_VERBS
    )
    return bool(set(mechanism_dossier.mechanism_name_parts(call)) & verbs)


def _branch_return(lines: list[str], line_no: int) -> tuple[str, int]:
    for offset in range(3):
        index = line_no - 1 + offset
        if index < 0 or index >= len(lines):
            break
        code = lines[index].split("//", 1)[0]
        match = re.search(r"\breturn\b\s*(.*)$", code)
        if not match:
            continue
        expr = match.group(1).strip().rstrip(";").rstrip("}").strip()
        if expr:
            return expr, index + 1
    return "", 0


def _guard_branches(analysis: Mapping, lines: list[str], rel: str) -> list[dict]:
    main_lines = [
        _anchor_line(row.get("anchor"))
        for row in analysis.get("main") or []
        if isinstance(row, Mapping) and row.get("call")
    ]
    first_main = min(main_lines) if main_lines else 0
    guards: list[dict] = []
    for row in analysis.get("conditions") or []:
        if not isinstance(row, Mapping):
            continue
        keyword = str(row.get("keyword") or "").strip()
        if keyword == "else":
            continue
        condition = " ".join(str(row.get("condition") or "").split())
        anchor = str(row.get("anchor") or "")
        line_no = _anchor_line(anchor)
        if not condition or line_no <= 0:
            continue
        if first_main and line_no > first_main:
            continue
        expr, return_line = _branch_return(lines, line_no)
        if not expr:
            continue
        guards.append(
            {
                "condition": condition,
                "anchor": anchor,
                "return": expr,
                "span": _span_coord(rel, line_no, return_line),
            }
        )
    return guards


def _method_limitation(
    name: str,
    rel: str,
    decl_line: int,
    comments: list[tuple[int, str]],
    guards: list[dict],
) -> str:
    extra = [text for _line, text in comments[1:] if text]
    has_nil = bool(re.search(r"\b(?:nil|null|none)\b", " ".join(extra), re.I))
    if not has_nil and not guards:
        return ""
    start = comments[0][0] if comments else decl_line
    end = comments[-1][0] if comments else decl_line
    if guards:
        end = max(end, max(_anchor_line(row["anchor"]) for row in guards))
    bits: list[str] = []
    if extra and (has_nil or guards):
        bits.append("、".join(f"“{text}”" for text in extra))
    if guards:
        branches = "、".join(
            f"条件 `{row['condition']}` 时返回 `{row['return']}`（`{row['span']}`）"
            for row in guards
        )
        bits.append("分支 " + branches)
    return f"`{name}`（`{_span_coord(rel, start, end)}`）：" + "；".join(bits)


def _method_summary(unit: Mapping, method: str, comments: list[tuple[int, str]]) -> str:
    raw = unit.get("api_summaries")
    if isinstance(raw, Mapping):
        text = " ".join(str(raw.get(method) or "").split())
        if text:
            return text
    if comments:
        return comments[0][1]
    return ""


def _split_top_level(text: str, sep: str = ",") -> list[str]:
    parts: list[str] = []
    current = ""
    depth = 0
    for char in text:
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        if char == sep and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    parts.append(current)
    return [part.strip() for part in parts if part.strip()]


def _param_names(text: str) -> list[str]:
    names: list[str] = []
    for part in _split_top_level(text):
        candidate = re.split(r"[\s:=]+", part.lstrip("*&"), maxsplit=1)[0].strip()
        if (
            not candidate
            or candidate in {"self", "this", "_"}
            or not re.match(r"^[A-Za-z_]\w*$", candidate)
            or candidate in names
        ):
            continue
        names.append(candidate)
    return names


def _signature_parts(body: str) -> tuple[list[str], str]:
    head = _first_code_line(body)
    if not head:
        return [], ""
    if re.match(r"^func\b", head):
        pos = head.find("(")
        if pos < 0:
            return [], ""
        end = _match_paren(head, pos)
        if end < 0:
            return [], ""
        if head[:pos].strip() == "func":
            pos = head.find("(", end + 1)
            if pos < 0:
                return [], ""
            end = _match_paren(head, pos)
            if end < 0:
                return [], ""
        return _param_names(head[pos + 1 : end]), head[end + 1 :].split("{", 1)[0].strip()
    match = re.match(r"^(?:async\s+)?def\s+\w+\s*\(", head)
    if match:
        pos = head.find("(")
        end = _match_paren(head, pos)
        if end < 0:
            return [], ""
        arrow = head.find("->", end)
        result = head[arrow + 2 :].strip().rstrip(":") if arrow >= 0 else ""
        return _param_names(head[pos + 1 : end]), result
    return [], ""


def _result_types(result_text: str) -> list[str]:
    cleaned = result_text.strip()
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = cleaned[1:-1].strip()
    out: list[str] = []
    for token in _split_top_level(cleaned):
        text = token.strip()
        match = re.match(r"^([A-Za-z_]\w*)\s+(.+)$", text)
        if match and match.group(1) not in {"chan", "func", "struct", "interface", "map"}:
            text = match.group(2).strip()
        if text and text.lower() not in {"void", "noreturn"} and text not in out:
            out.append(text)
    return out


def _failure_effect(text: str) -> str:
    raw = " ".join(str(text or "").split()).rstrip(";")
    match = re.match(r"^return\b(.*)$", raw)
    if match:
        rest = match.group(1).strip()
        return f"返回 `{rest}`" if rest else "直接返回"
    if raw.startswith("panic"):
        rest = raw[len("panic") :].strip()
        return f"触发 `panic`{('：' + rest) if rest else ''}"
    if raw.lstrip().lower().startswith(("_assert", "assert")):
        return f"断言 `{raw}`"
    return f"`{raw}`"


def _behavior_failures(
    analysis: Mapping, lines: list[str], rel: str, comments: list[tuple[int, str]]
) -> str:
    entries: list[str] = []
    seen: set[tuple[str, str]] = set()
    for guard in _guard_branches(analysis, lines, rel):
        cond = str(guard.get("condition") or "").strip()
        ret = str(guard.get("return") or "").strip()
        effect = f"返回 `{ret}`" if ret else "直接返回"
        key = (" ".join(cond.split()), effect)
        if key in seen:
            continue
        seen.add(key)
        span = str(guard.get("span") or "")
        entries.append(f"条件 `{cond}` 时{effect}" + (f"（`{span}`）" if span else ""))
    errors = [row for row in (analysis.get("errors") or []) if isinstance(row, Mapping)]
    recovery: list[str] = []
    for row in errors:
        text = str(row.get("text") or "").strip()
        if not text or (text.endswith("{") and "}" not in text):
            continue
        cond = " ".join(str(row.get("condition") or "").split())
        effect = _failure_effect(text)
        key = (cond, effect)
        if cond != "else" and key not in seen:
            seen.add(key)
            anchor = str(row.get("anchor") or "")
            phrase = f"条件 `{cond}` 时{effect}" if cond else effect
            entries.append(phrase + (f"（`{anchor}`）" if anchor else ""))
        for item in row.get("recovery") or []:
            if not isinstance(item, Mapping):
                continue
            call = str(item.get("call") or "")
            anchor = str(item.get("anchor") or "")
            phrase = f"`{call}`" + (f"（`{anchor}`）" if anchor else "")
            if call and phrase not in recovery:
                recovery.append(phrase)
    extra_rows = [(line, text) for line, text in comments[1:] if text]
    extra_text = (
        _mdutil.clip_complete(" ".join(text for _line, text in extra_rows), 80, mark="…")
        .replace("“", "")
        .replace("”", "")
        .rstrip("。；;，,")
        if extra_rows
        else ""
    )
    pieces: list[str] = []
    if entries:
        if len(entries) > 2:
            pieces.append("、".join(entries[:2]) + f" 等 {len(entries)} 个失败/边界分支")
        else:
            pieces.append("、".join(entries))
    if recovery:
        pieces.append("失败时清理 " + "、".join(recovery[:2]))
    if extra_text:
        anchor = f"`{rel}:{extra_rows[0][0]}`" if rel and extra_rows[0][0] else ""
        pieces.append(f"注释边界「{extra_text}」" + (f"（{anchor}）" if anchor else ""))
    if not pieces:
        return ""
    return "失败/边界：" + "，".join(pieces)


def _delegate_record(
    unit: Mapping,
    info: Mapping | None,
    rel: str,
    decl_line: int,
    method: str,
    body: str,
    analysis: Mapping,
    coord: str,
    comments: list[tuple[int, str]],
) -> tuple[dict | None, str]:
    """The forwarding entry when the method body is one call on a receiver field path."""
    main_calls = [
        str(row.get("call") or "")
        for row in analysis.get("main") or []
        if isinstance(row, Mapping) and row.get("call")
    ]
    if not (
        len(main_calls) == 1
        and not analysis.get("conditions")
        and not analysis.get("deferred")
        and not analysis.get("changes")
    ):
        return None, ""
    call = main_calls[0]
    if not re.search(rf"\breturn\s+{re.escape(call)}\s*\(", body):
        return None, ""
    target = _delegate_target(unit, info, call, method)
    if not target:
        return None, ""
    record = {
        "name": method,
        "decl": coord,
        "call": call,
        "prefix": target["prefix"],
        "owner": target["owner"],
        "method": target["method"],
        "anchor": target["anchor"],
        "rel": target["rel"],
    }
    return record, _method_limitation(method, rel, decl_line, comments, [])


def _observation_record(
    unit: Mapping,
    rel: str,
    decl_line: int,
    method: str,
    body: str,
    analysis: Mapping,
    lines: list[str],
    comments: list[tuple[int, str]],
    coord: str,
) -> tuple[dict | None, str]:
    """The read-only observation when the method returns data without side effects."""
    tokens = _result_tokens(body)
    if not tokens:
        return None, ""
    calls = [
        str(row.get("call") or "")
        for key in ("main", "conditional", "deferred")
        for row in analysis.get(key) or []
        if isinstance(row, Mapping) and row.get("call")
    ]
    if any(_side_effect_call(call) for call in calls):
        return None, ""
    receiver = _receiver_name(body)
    raw_changes = [row for row in analysis.get("changes") or [] if isinstance(row, Mapping)]
    if receiver and any(
        str(row.get("target") or "").startswith(receiver + ".") for row in raw_changes
    ):
        return None, ""
    guards = _guard_branches(analysis, lines, rel)
    if raw_changes and not guards:
        return None, ""
    summary = _method_summary(unit, method, comments) or (
        "返回 " + "、".join(f"`{token}`" for token in tokens)
    )
    record = {
        "name": f"{unit.get('name')}.{method}" if unit.get("name") else method,
        "decl": coord,
        "summary": summary,
    }
    return record, _method_limitation(method, rel, decl_line, comments, guards)


def _delegation_facts(
    unit: Mapping, info: Mapping | None, rel: str, lines: list[str]
) -> tuple[list[dict], list[dict], list[str]]:
    """The unit's forwarding entries, read-only observations and their limitations."""
    api_lines = unit.get("api_lines")
    api_map = api_lines if isinstance(api_lines, Mapping) else {}
    delegates: list[dict] = []
    observations: list[dict] = []
    limitations: list[str] = []
    for raw_method in unit.get("api") or []:
        method = str(raw_method)
        try:
            decl_line = int(str(api_map.get(method) or ""))
        except (TypeError, ValueError):
            decl_line = 0
        if decl_line <= 0:
            continue
        try:
            body = _excerpt.complete_text(rel, decl_line) or ""
        except (OSError, ValueError):
            body = ""
        if not body:
            continue
        coord = _coord(rel, decl_line)
        analysis = mechanism_dossier.analyze_body(body, coord, limit=12, change_limit=32)
        comments = _leading_comments(lines, decl_line)
        delegate, limitation = _delegate_record(
            unit, info, rel, decl_line, method, body, analysis, coord, comments
        )
        if delegate is not None:
            delegates.append(delegate)
            if limitation:
                limitations.append(limitation)
            continue
        observation, limitation = _observation_record(
            unit, rel, decl_line, method, body, analysis, lines, comments, coord
        )
        if observation is not None:
            observations.append(observation)
            if limitation:
                limitations.append(limitation)
    return delegates, observations, limitations


def _delegation_paragraph(
    delegates: list[dict], observations: list[dict], limitations: list[str]
) -> str:
    sections: list[str] = []
    if delegates:
        prefixes = "、".join(f"`{name}.*`" for name in sorted({d["prefix"] for d in delegates}))
        landings = "、".join(f"`{name}`" for name in sorted({d["rel"] for d in delegates}))
        entries = "；".join(
            f"`{d['name']}`（`{d['decl']}`）→ `{d['call']}` → "
            f"`{d['owner']}.{d['method']}`（`{d['anchor']}`）"
            for d in delegates
        )
        sections.append(
            f"委托入口 {len(delegates)} 个，均委托 {prefixes}（落地 {landings}）：{entries}"
        )
    if limitations:
        sections.append("限制与分支：" + "；".join(limitations))
    if observations:
        entries = "；".join(
            f"`{item['name']}`（`{item['decl']}`）语义为 “{item['summary']}”"
            for item in observations
        )
        sections.append(f"只读观测 {len(observations)} 个：{entries}")
    label = (
        "委托入口与只读观测"
        if delegates and observations
        else ("委托入口" if delegates else "只读观测")
    )
    return label + "：" + "。".join(sections) + "。"


def delegation_observation_paragraph(unit: Mapping, info: Mapping | None) -> str:
    """Deterministic source-fact paragraph for forwarding entries and read-only observers.

    Delegated entries are thin wrappers whose body returns one call on a field path of the
    receiver; the target declaration is resolved through the field type. Read-only
    observations return data without mutating the receiver or invoking side-effect verbs,
    and their semantics come from the source doc comments. Every name and coordinate is
    read from the unit and its source, never from a chapter template.
    """
    rel = _norm_rel(unit.get("rel") or unit.get("file"))
    if not rel:
        return ""
    lines = _source_file_lines(rel)
    if not lines:
        return ""
    delegates, observations, limitations = _delegation_facts(unit, info, rel, lines)
    if not delegates and not observations:
        return ""
    return _delegation_paragraph(delegates, observations, limitations)


def _method_comment_facts(evidence: Mapping) -> str:
    bits: list[str] = []
    for unit in evidence.get("units") or []:
        if not isinstance(unit, Mapping):
            continue
        rows = unit.get("method_summaries")
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            summary = " ".join(str(row.get("summary") or "").split())
            symbol = str(row.get("symbol") or "")
            anchor = str(row.get("anchor") or "")
            if summary and symbol and anchor:
                bits.append(f"`{symbol}` @ {anchor}：{summary}")
    return "；".join(bits[:60])


def _prompt_facts(ctx: Mapping, evidence: dict) -> dict:
    """Prompt facts enriched with each public method's source doc-comment summary."""
    facts = _base_prompt_facts(ctx, evidence)
    method_facts = _method_comment_facts(evidence)
    if method_facts:
        units = str(facts.get("units") or "无")
        facts["units"] = f"{units}；公开方法注释摘要：{method_facts}"
    return facts


def deterministic_unit_paragraph(
    unit: dict,
    *,
    package: str = "",
    summary_ref: str = "",
    core_entry: str = "",
    cn: int = 0,
) -> str:
    """Evidence-only walkthrough paragraph for one unit; never invents mechanism.

    A unit hosting the chapter's core mechanism entry points at the flow section and
    call-flow diagram instead of repeating that entry's step chain here; only the
    unit-level facts stay in this paragraph.
    """
    evidence = source_model.evidence_for_unit(unit, package=package)
    name = evidence["name"]
    if not name:
        return ""
    kind_labels = {"type": "类型", "function": "函数", "const": "常量", "unknown": "单元"}
    kind = kind_labels.get(evidence["kind"], "单元")
    anchor = evidence.get("declaration_anchor") or evidence["anchor"]
    api = [str(item) for item in evidence.get("api") or []]
    method_bits = [f"`{item}`" for item in api[:3]]
    methods = "、".join(method_bits)
    parts = [
        f"`{name}` 是{kind}，声明于 `{anchor}`，实现行 {evidence['lines']:,} 行（不含注释与空行），"
        f"公开入口 {evidence['public_api']} 个。"
    ]
    if methods:
        suffix = f" 等 {len(api)} 个" if len(api) > len(method_bits) else ""
        parts.append(f"源码记录的代表入口包括 {methods}{suffix}。")
    type_counts = mechanism_facts.field_type_counts(evidence.get("fields") or [])
    if len(type_counts) > 1:
        breakdown = "、".join(f"{type_name} {count} 项" for type_name, count in type_counts)
        parts.append(
            f"字段共 {len(evidence.get('fields') or [])} 项，按声明类型分布为 {breakdown}。"
        )
    if evidence["public_api"] == 0:
        parts.append(
            f"{name} 是 {evidence['lines']:,} 行的包内类型/标识符声明（0 个公开方法），"
            "只作为字段与参数的内部类型使用，不构成对外 API 入口。"
        )
    elif not evidence.get("summary"):
        parts.append(f"`{name}` 未附职责注释；以上声明位置、公开入口与调用关联均来自源码清单。")
    if core_entry:
        parts.append(incremental_core_entry_note(core_entry, cn))
    return "".join(parts)


def _walkthrough_excerpt(unit: Mapping, core_entry: str, excerpt_fn: Callable[[dict], str]) -> str:
    """A complete excerpt that avoids re-showing the core entry's described step chain."""
    if not core_entry:
        return excerpt_fn(dict(unit)) or ""
    excerpt_unit = _without_entry_methods(unit, core_entry)
    if not excerpt_unit.get("api"):
        return ""
    return excerpt_fn(excerpt_unit) or ""


def _with_core_pointer(paragraph: str, core_entry: str, cn: int) -> str:
    if not core_entry:
        return paragraph
    note = incremental_core_entry_note(core_entry, cn)
    return paragraph if note in paragraph else paragraph.rstrip() + note


def _walkthrough_unit_paragraphs(
    cn: int,
    pkg: str,
    unit: dict,
    info: Mapping | None,
    refs: Mapping[str, str],
    prose_fn: Callable[..., str],
    excerpt_fn: Callable[[dict], str],
) -> list[str]:
    """One unit's walkthrough paragraph (or fallback) plus its surface paragraph."""
    evidence = source_model.evidence_for_unit(unit, package=pkg)
    name = evidence["name"]
    if not name:
        return []
    core_entry = _unit_core_entry(unit, info)
    fallback = deterministic_unit_paragraph(
        unit,
        package=pkg,
        summary_ref=refs.get(name, f"§{cn}.5.2" if cn else ""),
        core_entry=core_entry,
        cn=cn,
    )
    excerpt = _walkthrough_excerpt(unit, core_entry, excerpt_fn)
    if not excerpt.strip():
        rows = [fallback]
    else:
        paragraph = prose_fn(
            "section",
            fallback,
            chapter=cn,
            cls=name,
            pkg=pkg,
            lines=f"{evidence['lines']:,}",
            methods=int(evidence["public_api"]),
            summary=evidence["summary"] or "无",
            symbols=evidence["symbol"],
            anchors=evidence["anchor"],
            excerpt=excerpt,
        )
        rows = [_with_core_pointer(paragraph or fallback, core_entry, cn)]
    supplement = delegation_observation_paragraph(unit, info)
    if supplement:
        rows.append(supplement)
    behavior = entry_behavior_paragraph(unit, info)
    if behavior:
        rows.append(behavior)
    return rows


def walkthrough_paragraphs(
    cn: int,
    pkgs_sorted: list,
    *,
    enabled: bool,
    prose_fn: Callable[..., str],
    excerpt_fn: Callable[[dict], str],
    limit: int,
    summary_refs: dict[str, str] | None = None,
) -> list[str]:
    """Per-class walkthrough paragraphs grounded in a complete source excerpt.

    When a unit has no usable complete excerpt, or the model reply violates the
    contract, the deterministic evidence paragraph stands in. A unit hosting the
    chapter's core mechanism entry points at its flow narrative instead of repeating
    that entry's step chain, and is drafted from a different method's complete excerpt.
    """
    if not enabled:
        return []
    info_by_pkg = {str(pkg): info for pkg, info in pkgs_sorted if isinstance(info, Mapping)}
    out: list[str] = []
    refs = summary_refs or {}
    shown = 0
    for pkg, unit in _ranked_walkthrough_units(pkgs_sorted):
        if shown >= limit:
            break
        rows = _walkthrough_unit_paragraphs(
            cn, str(pkg), unit, info_by_pkg.get(str(pkg)), refs, prose_fn, excerpt_fn
        )
        if not rows:
            continue
        out.extend(rows)
        shown += 1
    return out


def deterministic_walkthroughs(
    cn: int, pkgs_sorted: list, *, limit: int = 6, summary_refs: dict[str, str] | None = None
) -> list[str]:
    """Always-available evidence walkthroughs; the chapter head unit is never skipped."""
    info_by_pkg = {str(pkg): info for pkg, info in pkgs_sorted if isinstance(info, Mapping)}
    rows: list[str] = []
    refs = summary_refs or {}
    shown = 0
    for pkg, unit in _ranked_walkthrough_units(pkgs_sorted):
        if shown >= limit:
            break
        evidence = source_model.evidence_for_unit(unit, package=pkg)
        name = str(evidence.get("name") or "")
        info = info_by_pkg.get(str(pkg))
        core_entry = _unit_core_entry(unit, info)
        paragraph = deterministic_unit_paragraph(
            unit,
            package=pkg,
            summary_ref=refs.get(name, f"§{cn}.5.2" if cn else ""),
            core_entry=core_entry,
            cn=cn,
        )
        if paragraph:
            rows.append(paragraph)
            supplement = delegation_observation_paragraph(unit, info_by_pkg.get(str(pkg)))
            if supplement:
                rows.append(supplement)
            behavior = entry_behavior_paragraph(unit, info_by_pkg.get(str(pkg)))
            if behavior:
                rows.append(behavior)
            shown += 1
    return rows


def _ranked_walkthrough_units(pkgs_sorted: list) -> list[tuple[str, dict]]:
    pairs = [
        (pkg, unit)
        for pkg, info in pkgs_sorted
        for unit in source_model.substantive_units(info, units_key="key_classes")
    ]
    pairs.sort(
        key=lambda item: (
            -float(item[1].get("importance") or 0.0),
            -int(item[1].get("lines") or 0),
            str(item[1].get("name") or ""),
        )
    )
    return pairs
