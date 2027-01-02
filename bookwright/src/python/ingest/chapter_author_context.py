#!/usr/bin/env python3
"""Chapter author seam: build a chapter's fact constraints, validate drafts and fall back.

The context is derived read-only from the outline and the same source evidence the
chapter renderer uses (`RepoModel` units, call paths, dossiers, invariants, failures and
source excerpts). A structured chapter draft carries an outline, 2-3 main mechanisms,
natural paragraphs with grounded fact references, trade-offs and questions.

Validation is deterministic: unknown source coordinates, invented numbers, foreign
symbols, ungrounded references, empty outline sections, duplicate paragraphs, stacked
tables/lists and missing trade-off or question fields are rejected. `fallback_draft`
returns a safe deterministic structured draft that passes the same validation, so a
rejected model reply never blocks the workflow or writes the manuscript.

Usage:
  python ingest/chapter_author.py --chapter <chapter file> --json
  python ingest/chapter_author.py --context <context json> --validate [--draft <json>] --json

Exit codes: 0 context emitted or draft accepted, 1 draft rejected, 2 usage error.
"""

from __future__ import annotations

import json
import os
import re
import sys
from functools import lru_cache

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import design_sections, languages, longform_evidence, mechanism_facts, outline
from lib import _config, _excerpt, _mdutil, write_checks

SCHEMA = 1
MECHANISM_MIN = 2
MECHANISM_MAX = 3
OUTLINE_MIN = 2
PARAGRAPH_MIN = 60
PARAGRAPH_MAX = 1200


# ---- small helpers ---------------------------------------------------------


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _clip(value: object, limit: int = 160) -> str:
    text = str(value or "").strip()
    return _mdutil.clip_complete(text, limit) if text else ""


def _normalise_path(value: object) -> str:
    text = str(value or "").replace("\\", "/").strip()
    while text.startswith("./"):
        text = text[2:]
    return text


def _suffixes() -> tuple[str, ...]:
    try:
        return tuple(_config.source_suffixes())
    except Exception:  # a book without a source table still has a context
        return ()


def _unique(items: list[str]) -> list[str]:
    found: list[str] = []
    for item in items:
        if item and item not in found:
            found.append(item)
    return found


# ---- chapter sources and evidence ------------------------------------------


def _chapter_sources(chapter_file: str) -> tuple[dict, str, dict, int, str]:
    record = longform_evidence._load_outline()
    entry = longform_evidence._chapter_entry(record, chapter_file)
    file_name = str(entry.get("file") or os.path.basename(chapter_file))
    raw_packages = entry.get("packages")
    packages: dict = raw_packages if isinstance(raw_packages, dict) else {}
    cn, title = longform_evidence._chapter_meta(file_name)
    return entry, file_name, packages, cn, title


def _evidence_for(packages: dict, pkgs_sorted: list, file_name: str, cn: int, title: str) -> dict:
    total_lines = sum(int(info.get("lines") or 0) for info in packages.values())
    ctx = {
        "chapter_file": file_name,
        "chapter_title": title,
        "cn": cn,
        "packages": packages,
        "pkgs_sorted": pkgs_sorted,
        "outline_path_count": outline.chapter_path_total(packages),
        "facts": {"pkgs": len(packages), "lines": f"{total_lines:,}"},
        "total_lines": total_lines,
    }
    generation = _config.POLICY.get("generation") or {}
    return design_sections.chapter_evidence_for(ctx, generation, design_sections.source_excerpt)


# ---- fact constraints -------------------------------------------------------


def _row_anchors(row: dict, out: set[str], parent_rel: str) -> str:
    rel = _normalise_path(row.get("rel") or row.get("file") or parent_rel or "")
    line = _int(row.get("line"))
    if rel and line > 0:
        out.add(f"{rel}:{line}")
    for rel_key, line_key in (("entry_rel", "entry_line"), ("sink_rel", "sink_line")):
        pair_rel = _normalise_path(row.get(rel_key) or rel)
        pair_line = _int(row.get(line_key))
        if pair_rel and pair_line > 0:
            out.add(f"{pair_rel}:{pair_line}")
    api_lines = row.get("api_lines")
    if rel and isinstance(api_lines, dict):
        for raw in api_lines.values():
            api_line = _int(raw)
            if api_line > 0:
                out.add(f"{rel}:{api_line}")
    return rel


def _walk_anchors(value: object, out: set[str], regex, parent_rel: str = "") -> None:
    if isinstance(value, dict):
        rel = _row_anchors(value, out, parent_rel)
        for item in value.values():
            _walk_anchors(item, out, regex, rel)
    elif isinstance(value, list):
        for item in value:
            _walk_anchors(item, out, regex, parent_rel)
    elif isinstance(value, str):
        for match in regex.finditer(value):
            line = _int(match.group("start"))
            if line > 0:
                out.add(f"{_normalise_path(match.group('path'))}:{line}")


def _collect_anchors(*payloads: object) -> list[str]:
    anchors: set[str] = set()
    suffixes = _suffixes()
    regex = _mdutil.source_span_re(suffixes)
    for payload in payloads:
        _walk_anchors(payload, anchors, regex)
    return sorted(anchors)


def _add_symbol(symbols: list[str], value: object) -> None:
    text = str(value or "").strip()
    if text and text not in symbols:
        symbols.append(text)


def _collect_symbols(
    evidence: dict, model: dict, packages: dict, candidates: list[dict]
) -> list[str]:
    symbols: list[str] = []
    for value in evidence.get("symbols") or []:
        _add_symbol(symbols, value)
    _, mechanism_symbols = longform_evidence._mechanism_terms(evidence.get("mechanisms") or [])
    for value in mechanism_symbols:
        _add_symbol(symbols, value)
    for row in evidence.get("core_mechanisms") or []:
        if isinstance(row, dict):
            for key in ("symbol", "entry", "method", "name"):
                _add_symbol(symbols, row.get(key))
    for row in candidates:
        _add_symbol(symbols, row.get("entry"))
        _add_symbol(symbols, row.get("name"))
    for row in evidence.get("units") or []:
        if isinstance(row, dict):
            _add_symbol(symbols, row.get("name"))
            _add_symbol(symbols, row.get("symbol"))
    for pkg, info in packages.items():
        if not isinstance(info, dict):
            continue
        _add_symbol(symbols, pkg)
        for unit in info.get("chapter_units") or info.get("key_classes") or []:
            if not isinstance(unit, dict):
                continue
            name = str(unit.get("name") or "").strip()
            _add_symbol(symbols, name)
            for field in unit.get("fields") or []:
                if isinstance(field, dict):
                    _add_symbol(symbols, field.get("name"))
            for api in unit.get("api") or []:
                _add_symbol(symbols, api)
                _add_symbol(symbols, f"{name}.{api}" if name else api)
            for key in ("api_lines", "method_lines"):
                for api in unit.get(key) or {}:
                    _add_symbol(symbols, api)
                    _add_symbol(symbols, f"{name}.{api}" if name else api)
    main = model.get("main_unit") or {}
    _add_symbol(symbols, main.get("name"))
    return symbols


def _declaration_anchors(packages: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for unit in info.get("key_classes") or info.get("classes") or []:
            if not isinstance(unit, dict) or not unit.get("name"):
                continue
            rel = _normalise_path(unit.get("rel") or unit.get("file") or "")
            line = _int(unit.get("line") or unit.get("start_line"))
            if rel and line > 0:
                out.setdefault(str(unit["name"]), f"{rel}:{line}")
    return out


def _add_number(numbers: set[int], value: object) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, int):
        numbers.add(value)
    elif isinstance(value, float) and value.is_integer():
        numbers.add(int(value))


def _collect_numbers(evidence: dict, model: dict, packages: dict, cn: int) -> list[int]:
    numbers: set[int] = {cn, MECHANISM_MIN, MECHANISM_MAX, OUTLINE_MIN}
    for value in (model.get("counts") or {}).values():
        _add_number(numbers, value)
    for row in model.get("packages") or []:
        for key in (
            "files",
            "lines",
            "units",
            "types",
            "functions",
            "constants",
            "public_units",
            "public_entries",
        ):
            _add_number(numbers, row.get(key))
    for row in model.get("files") or []:
        for key in ("lines", "units", "public_entries"):
            _add_number(numbers, row.get(key))
    for value in (model.get("paths") or {}).values():
        _add_number(numbers, value)
    main = model.get("main_unit") or {}
    _add_number(numbers, main.get("lines"))
    _add_number(numbers, main.get("public_entries"))
    for value in (evidence.get("counts") or {}).values():
        _add_number(numbers, value)
    for key in ("path_count", "mechanism_count", "invariant_count", "failure_count", "chapter"):
        _add_number(numbers, evidence.get(key))
    for row in evidence.get("units") or []:
        if isinstance(row, dict):
            _add_number(numbers, row.get("lines"))
            _add_number(numbers, row.get("public_api"))
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        _add_number(numbers, info.get("lines"))
        _add_number(numbers, info.get("files"))
        for unit in info.get("chapter_units") or info.get("key_classes") or []:
            if isinstance(unit, dict):
                _add_number(numbers, unit.get("lines"))
                _add_number(numbers, unit.get("public_api"))
    return sorted(numbers)


def _file_lines_map(packages: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for rel, count in (info.get("file_lines") or {}).items():
            key = _normalise_path(rel)
            value = _int(count)
            if not key or value <= 0:
                continue
            out[key] = max(out.get(key, 0), value)
            base = os.path.basename(key)
            out[base] = max(out.get(base, 0), value)
    return out


def _mechanism_candidates(evidence: dict) -> list[dict]:
    out: list[dict] = []
    seen_entries: set[str] = set()
    seen_anchors: set[str] = set()
    for row in evidence.get("mechanisms") or []:
        if not isinstance(row, dict):
            continue
        entry = str(row.get("entry") or "").strip()
        anchor = str(row.get("entry_anchor") or "").strip()
        if not entry or not anchor or entry in seen_entries or anchor in seen_anchors:
            continue
        seen_entries.add(entry)
        seen_anchors.add(anchor)
        out.append({"name": entry, "entry": entry, "anchor": anchor, "kind": "dossier"})
    for row in evidence.get("core_mechanisms") or []:
        if not isinstance(row, dict):
            continue
        entry = str(row.get("symbol") or row.get("method") or row.get("entry") or "").strip()
        anchor = str(row.get("anchor") or "").strip()
        if not entry or not anchor or entry in seen_entries or anchor in seen_anchors:
            continue
        seen_entries.add(entry)
        seen_anchors.add(anchor)
        out.append({"name": entry, "entry": entry, "anchor": anchor, "kind": "core"})
    return out


# ---- bounded evidence and prompt facts -------------------------------------


def _trim_rows(rows: object, keys: tuple[str, ...], limit: int, clip: int = 180) -> list[dict]:
    out: list[dict] = []
    if not isinstance(rows, list):
        return out
    for row in rows[:limit]:
        if not isinstance(row, dict):
            continue
        item: dict = {}
        for key in keys:
            if key not in row:
                continue
            value = row[key]
            if isinstance(value, str):
                value = _clip(value, clip)
            elif isinstance(value, list):
                value = [
                    _clip(entry, min(clip, 120)) if isinstance(entry, str) else entry
                    for entry in value[:6]
                ]
            elif isinstance(value, dict):
                value = {
                    str(k): _clip(v, min(clip, 120)) if isinstance(v, str) else v
                    for k, v in list(value.items())[:8]
                }
            item[key] = value
        out.append(item)
    return out


def _brief_mechanisms(evidence: dict, limit: int = 3) -> list[dict]:
    rows: list[dict] = []
    for mech in (evidence.get("mechanisms") or [])[:limit]:
        if not isinstance(mech, dict):
            continue
        steps: list[dict] = []
        for key in ("flow", "steps"):
            steps.extend(row for row in (mech.get(key) or []) if isinstance(row, dict))
        for chain in mech.get("chains") or []:
            if isinstance(chain, list):
                steps.extend(row for row in chain if isinstance(row, dict))
        row = {
            "entry": mech.get("entry"),
            "entry_anchor": mech.get("entry_anchor"),
            "steps": _trim_rows(steps, ("call", "anchor", "line"), 8, 120),
            "sinks": _trim_rows(mech.get("sinks"), ("name", "anchor"), 6, 120),
            "invariants": _trim_rows(mech.get("invariants"), ("kind", "text", "anchor"), 4, 160),
            "failures": _trim_rows(
                mech.get("failures"), ("type", "mode", "reason", "anchor"), 4, 160
            ),
            "excerpts": _trim_rows(
                mech.get("excerpts"), ("call", "anchor", "code", "excerpt"), 3, 300
            ),
        }
        rows.append({key: value for key, value in row.items() if value not in (None, "", [], {})})
    return rows


def _counts_payload(evidence: dict, model: dict) -> dict:
    raw = dict(evidence.get("counts") or mechanism_facts.counts(evidence))
    model_counts = model.get("counts") or {}
    total_lines = sum(int(row.get("lines") or 0) for row in model.get("packages") or [])
    payload = {
        "packages": raw.get("packages", model_counts.get("packages")),
        "units": raw.get("units", model_counts.get("core_units")),
        "core_units": model_counts.get("core_units"),
        "all_units": model_counts.get("all_units"),
        "types": model_counts.get("types"),
        "functions": model_counts.get("functions"),
        "constants": model_counts.get("constants"),
        "public_units": model_counts.get("public_units"),
        "public_entries": model_counts.get("public_entries"),
        "paths": raw.get("paths", (model.get("paths") or {}).get("recorded")),
        "invariants": raw.get("invariants"),
        "failures": raw.get("failures"),
        "dependencies": raw.get("dependencies"),
        "dependencies_internal": raw.get("dependencies_internal"),
        "dependencies_external": raw.get("dependencies_external"),
        "inbound_paths": raw.get("inbound_paths"),
        "mechanisms": raw.get("mechanisms"),
        "total_lines": total_lines,
    }
    return {key: value for key, value in payload.items() if isinstance(value, (int, float))}


def _counts_text(counts: dict) -> str:
    return "；".join(f"{key}={value}" for key, value in counts.items())


def _brief(evidence: dict, model: dict, packages: dict | None = None) -> dict:
    units = _trim_rows(
        evidence.get("units"),
        (
            "package",
            "name",
            "kind",
            "lines",
            "public_api",
            "symbol",
            "anchor",
            "summary",
            "fields",
            "excerpt",
        ),
        6,
        240,
    )
    decl = _declaration_anchors(packages or {})
    for row in units:
        name = str(row.get("name") or "")
        if name in decl:
            row["anchor"] = decl[name]
    return {
        "counts": _counts_payload(evidence, model),
        "packages": _trim_rows(
            evidence.get("packages"),
            ("name", "role_label", "lines", "files", "public_api", "fan_in"),
            6,
        ),
        "units": units,
        "mechanisms": _brief_mechanisms(evidence),
        "core_mechanisms": _trim_rows(
            evidence.get("core_mechanisms"), ("symbol", "anchor", "lines", "rank", "sinks"), 6
        ),
        "paths": _trim_rows(
            evidence.get("paths"),
            ("entry", "entry_anchor", "sink", "sink_anchor", "hops", "steps"),
            6,
        ),
        "invariants": _trim_rows(evidence.get("invariants"), ("kind", "text", "anchor"), 6),
        "failures": _trim_rows(evidence.get("failures"), ("type", "mode", "reason", "anchor"), 6),
        "rationales": _trim_rows(evidence.get("rationales"), ("kind", "text", "anchor"), 6),
        "dependencies": _trim_rows(
            evidence.get("dependencies"), ("source", "target", "internal", "weight"), 8
        ),
        "data_models": _trim_rows(
            evidence.get("data_models"), ("name", "kind", "anchor", "fields"), 6
        ),
    }


def _api_surface(packages: dict) -> list[dict]:
    rows: list[dict] = []
    for pkg, info in packages.items():
        if not isinstance(info, dict):
            continue
        for row in info.get("api_surface") or []:
            if not isinstance(row, dict) or not row.get("api"):
                continue
            rel = _normalise_path(row.get("rel") or row.get("file") or "")
            line = _int(row.get("line"))
            anchor = f"{rel}:{line}" if rel and line > 0 else ""
            rows.append(
                {
                    "unit": str(row.get("unit") or pkg),
                    "api": str(row.get("api") or ""),
                    "kind": str(row.get("kind") or ""),
                    "anchor": anchor,
                    "summary": _clip(row.get("summary") or "", 160),
                }
            )
    return rows[:32]


def _field_rows(packages: dict, limit: int = 36) -> list[dict]:
    rows: list[dict] = []
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for unit in info.get("key_classes") or info.get("classes") or []:
            if not isinstance(unit, dict) or not unit.get("name"):
                continue
            rel = _normalise_path(unit.get("rel") or unit.get("file") or "")
            for field in unit.get("fields") or []:
                if not isinstance(field, dict) or not field.get("name"):
                    continue
                line = _int(field.get("line"))
                anchor = str(field.get("anchor") or (f"{rel}:{line}" if rel and line > 0 else ""))
                rows.append(
                    {
                        "unit": str(unit.get("name") or ""),
                        "name": str(field.get("name") or ""),
                        "type": str(field.get("type") or ""),
                        "comment": _clip(field.get("comment") or "", 120),
                        "anchor": anchor,
                    }
                )
                if len(rows) >= limit:
                    return rows
    return rows


def _mechanism_demand(packages: dict) -> dict:
    core = list(write_checks.core_method_demand(packages))[:10]
    counts: dict[str, int] = {}
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for row in info.get("paths") or []:
            if not isinstance(row, dict) or str(row.get("broken_at") or "").strip():
                continue
            entry = str(row.get("entry") or "").strip()
            if entry:
                counts[entry] = counts.get(entry, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return {"entries": [name for name, _ in ranked[:3]], "core_methods": core}


def _wanted_excerpt_names(packages: dict, demand: dict) -> list[str]:
    wanted: list[str] = []
    for name in [*demand.get("entries", []), *demand.get("core_methods", [])]:
        short = str(name).rsplit(".", 1)[-1]
        if short and short not in wanted:
            wanted.append(short)
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for unit in info.get("key_classes") or info.get("classes") or []:
            if not isinstance(unit, dict):
                continue
            for key in unit.get("method_lines") or {}:
                if key in {"init", "open", "close", "reload", "spill", "rebalance"}:
                    if key not in wanted:
                        wanted.append(str(key))
    return wanted


def _excerpt_targets(packages: dict) -> dict[str, tuple[str, int]]:
    found: dict[str, tuple[str, int]] = {}
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for row in info.get("api_surface") or []:
            if not isinstance(row, dict):
                continue
            api = str(row.get("api") or "")
            rel = _normalise_path(row.get("rel") or row.get("file") or "")
            line = _int(row.get("line"))
            if api and rel and line > 0 and api not in found:
                found[api] = (rel, line)
        for unit in info.get("key_classes") or info.get("classes") or []:
            if not isinstance(unit, dict):
                continue
            rel = _normalise_path(unit.get("rel") or unit.get("file") or "")
            for key in ("api_lines", "method_lines"):
                for api, raw_line in (unit.get(key) or {}).items():
                    line = _int(raw_line)
                    short = str(api).rsplit(".", 1)[-1]
                    if short and rel and line > 0 and short not in found:
                        found[short] = (rel, line)
    return found


def _same_file_callees(
    out: list[dict],
    found: dict[str, tuple[str, int]],
    fetched: set[str],
    wanted: list[str],
) -> list[tuple[str, str, int]]:
    # A demanded method often delegates to a same-file helper (for example a recursive
    # checker). Expose those one-hop callees when the block budget still has room, so the
    # author can describe the helper's interaction instead of guessing its body.
    callees: list[tuple[str, str, int]] = []
    seen: set[str] = set()
    for row in out:
        anchor = str(row.get("anchor") or "")
        rel, _, _line = anchor.rpartition(":")
        rel = _normalise_path(rel)
        if not rel:
            continue
        for match in re.finditer(r"\b([A-Za-z_]\w*)\s*\(", str(row.get("code") or "")):
            callee = match.group(1)
            if callee in seen or callee in fetched or callee in wanted:
                continue
            target = found.get(callee)
            if not target or _normalise_path(target[0]) != rel:
                continue
            seen.add(callee)
            callees.append((callee, target[0], target[1]))
    return callees


@lru_cache(maxsize=512)
def _file_declarations(path: str) -> tuple[tuple[str, str, int], ...]:
    """(owner, name, line) declarations in one source file, including private helpers."""
    try:
        lang = _excerpt.lang_of(path)
        if not lang:
            return ()
        adapter = languages.get(lang)
        fragment = adapter.parse(path)
    except Exception:
        return ()
    rows: list[tuple[str, str, int]] = []
    for row in getattr(fragment, "declarations", None) or []:
        if not isinstance(row, dict):
            continue
        owner = str(row.get("owner") or "")
        name = str(row.get("name") or "")
        line = _int(row.get("line"))
        if name and line > 0:
            rows.append((owner, name, line))
    for unit in getattr(fragment, "units", None) or []:
        name = str(getattr(unit, "name", "") or "")
        line = _int(getattr(unit, "line", 0))
        if name and line > 0:
            rows.append(("", name, line))
        for method, raw_line in (getattr(unit, "method_lines", None) or {}).items():
            method_line = _int(raw_line)
            if method and method_line > 0:
                rows.append((name, str(method), method_line))
    return tuple(rows)


def _qualified_targets(packages: dict) -> dict[str, tuple[str, int]]:
    """Map lowercase qualified/short call names to their declaration coordinates."""
    found: dict[str, tuple[str, int]] = {}
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for row in info.get("api_surface") or []:
            if not isinstance(row, dict):
                continue
            api = str(row.get("api") or "")
            rel = _normalise_path(row.get("rel") or row.get("file") or "")
            line = _int(row.get("line"))
            if api and rel and line > 0:
                found.setdefault(api.lower(), (rel, line))
        for unit in info.get("key_classes") or info.get("classes") or []:
            if not isinstance(unit, dict):
                continue
            unit_name = str(unit.get("name") or "")
            rel = _normalise_path(unit.get("rel") or unit.get("file") or "")
            if not rel:
                continue
            for key in ("api_lines", "method_lines"):
                for api, raw_line in (unit.get(key) or {}).items():
                    line = _int(raw_line)
                    short = str(api).rsplit(".", 1)[-1]
                    if not short or line <= 0:
                        continue
                    if unit_name:
                        found.setdefault(f"{unit_name}.{short}".lower(), (rel, line))
                    found.setdefault(short.lower(), (rel, line))
        file_lines = info.get("file_lines")
        for rel in file_lines if isinstance(file_lines, dict) else []:
            rel_norm = _normalise_path(rel)
            if not rel_norm:
                continue
            try:
                path = _excerpt.locate(rel_norm)
            except (FileNotFoundError, OSError):
                continue
            for owner, name, line in _file_declarations(path):
                if owner:
                    found.setdefault(f"{owner}.{name}".lower(), (rel_norm, line))
                found.setdefault(name.lower(), (rel_norm, line))
    return found


_CALL_EXPR_RE = re.compile(r"\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*\(")


def _cross_file_callees(code: str, rel: str, targets: dict[str, tuple[str, int]]) -> list[dict]:
    """Cross-file call sites visible in a source excerpt, with their coordinates."""
    rel_norm = _normalise_path(rel)
    rows: list[dict] = []
    seen: set[str] = set()
    for match in _CALL_EXPR_RE.finditer(code):
        receiver, method = match.group(1), match.group(2)
        target = targets.get(f"{receiver}.{method}".lower())
        if not target:
            continue
        target_rel = _normalise_path(target[0])
        if not target_rel or target_rel == rel_norm:
            continue
        anchor = f"{target[0]}:{target[1]}"
        if anchor in seen:
            continue
        seen.add(anchor)
        rows.append({"call": f"{receiver}.{method}", "anchor": anchor})
    return rows[:4]


def _source_excerpt_helpers(prompt_facts: dict) -> list[str]:
    try:
        rows = json.loads(str((prompt_facts or {}).get("source_excerpts") or "[]"))
    except (TypeError, ValueError):
        return []
    if not isinstance(rows, list):
        return []
    names: list[str] = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("helper"):
            continue
        name = str(row.get("method") or "").strip()
        if name and name not in names:
            names.append(name)
    return names


def _source_excerpts(packages: dict, demand: dict, limit: int = 16) -> list[dict]:
    wanted = _wanted_excerpt_names(packages, demand)
    found = _excerpt_targets(packages)
    targets = _qualified_targets(packages)
    out: list[dict] = []
    fetched: set[str] = set()

    def fetch(name: str, rel: str, line: int, *, helper: bool = False) -> None:
        try:
            block = _excerpt.complete_block(rel, line)
        except Exception:
            block = ""
        if isinstance(block, str) and block:
            row: dict[str, object] = {
                "method": name,
                "anchor": f"{rel}:{line}",
                "code": block[:5000],
            }
            if helper:
                row["helper"] = True
            out.append(row)
            fetched.add(name)

    for name in wanted:
        if len(out) >= limit:
            break
        target = None if name in fetched else found.get(name)
        if target:
            fetch(name, target[0], target[1])
    for name, rel, line in _same_file_callees(out, found, fetched, wanted):
        if len(out) >= limit:
            break
        if name not in fetched:
            fetch(name, rel, line, helper=True)
    snippets: dict[str, str] = {}
    for row in out:
        anchor = str(row.get("anchor") or "")
        rel = _normalise_path(anchor.rpartition(":")[0])
        callees = _cross_file_callees(str(row.get("code") or ""), rel, targets)
        if not callees:
            continue
        for item in callees:
            snippet = _callee_snippet(item.get("anchor"), snippets)
            if snippet:
                item["snippet"] = snippet
        row["callees"] = callees
    return out


def _callee_snippet(anchor: object, cache: dict[str, str]) -> str:
    target_anchor = str(anchor or "")
    target_rel, _, target_line = target_anchor.rpartition(":")
    if not target_rel or not target_line.isdigit():
        return ""
    if target_anchor not in cache:
        try:
            block = _excerpt.complete_block(target_rel, int(target_line))
        except Exception:
            block = ""
        cache[target_anchor] = (block or "")[:1200]
    return cache[target_anchor]


def _depth_coverage_floor() -> float:
    """Validation floor aligned with the book-quality mechanism-depth gate."""
    try:
        quality = _config.STYLE_POLICY.get("quality") or {}
        value = float(quality.get("min_mechanism_depth_pct") or 0) / 100.0
    except (AttributeError, TypeError, ValueError):
        value = 0.0
    return max(0.5, min(1.0, value)) if value > 0 else 0.5


def _mechanism_truth(evidence: dict) -> dict:
    flow_facts = mechanism_facts.facts(evidence)
    return {
        key: flow_facts.get(key)
        for key in (
            "state_changes",
            "branches",
            "failure_recovery",
            "persistence_order",
            "declarations",
        )
        if flow_facts.get(key)
    }


def _prompt_constraints() -> str:
    return json.dumps(
        {
            "outline_min_sections": OUTLINE_MIN,
            "mechanisms_min": MECHANISM_MIN,
            "mechanisms_max": MECHANISM_MAX,
            "paragraph_min_chars": PARAGRAPH_MIN,
            "paragraph_max_chars": PARAGRAPH_MAX,
            "tradeoffs_min_items": 1,
            "questions_min_items": 1,
        },
        ensure_ascii=False,
        indent=1,
    )


def _prompt_facts_payload(
    brief: dict,
    payload: dict,
    anchors: list[str],
    symbols: list[str],
    numbers: list[int],
) -> dict:
    def dump(value: object) -> str:
        return json.dumps(value, ensure_ascii=False, indent=1)

    facts = {
        "chapter": payload["title"],
        "chapter_file": payload["chapter_file"],
        "number": payload["cn"],
        "paragraph_min_chars": PARAGRAPH_MIN,
        "paragraph_max_chars": PARAGRAPH_MAX,
        "model": payload["model"],
        "mechanisms": payload["mechanisms"],
        "mechanism_truth": dump(payload["mechanism_truth"]),
        "evidence": dump(brief),
        "api_surface": dump(payload["api_rows"]),
        "fields": dump(payload["fields"]),
        "source_excerpts": dump(payload["excerpts"]),
        "demand": dump(payload["demand"]),
        "constraints": payload["constraints"],
        "anchors": "、".join(anchors),
        "symbols": "、".join(symbols),
        "numbers": "、".join(str(number) for number in numbers),
    }
    return facts


def _prompt_facts(
    evidence: dict,
    model: dict,
    cn: int,
    title: str,
    anchors: list[str],
    symbols: list[str],
    numbers: list[int],
    candidates: list[dict],
    chapter_file: str,
    packages: dict,
) -> tuple[dict, dict]:
    brief = _brief(evidence, model, packages)
    demand = _mechanism_demand(packages)
    api_rows = _api_surface(packages)
    fields = _field_rows(packages)
    excerpts = _source_excerpts(packages, demand)
    model_brief = json.dumps(
        {
            "counts": model.get("counts") or {},
            "packages": model.get("packages") or [],
            "main_unit": model.get("main_unit") or {},
            "paths": model.get("paths") or {},
        },
        ensure_ascii=False,
        indent=1,
    )
    mechanism_text = json.dumps(
        {"candidates": candidates[:6], "dossiers": brief["mechanisms"]},
        ensure_ascii=False,
        indent=1,
    )
    payload = {
        "title": title,
        "chapter_file": chapter_file,
        "cn": cn,
        "model": model_brief,
        "mechanisms": mechanism_text,
        "mechanism_truth": _mechanism_truth(evidence),
        "api_rows": api_rows,
        "fields": fields,
        "excerpts": excerpts,
        "demand": demand,
        "constraints": _prompt_constraints(),
    }
    facts = _prompt_facts_payload(brief, payload, anchors, symbols, numbers)
    counts = brief["counts"]
    contract_counts = {key: value for key, value in counts.items() if key != "mechanisms"}
    contract = {
        "chapter": title,
        "pkgs": counts.get("packages"),
        "lines": counts.get("total_lines"),
        "counts": _counts_text(contract_counts),
        "symbols": facts["symbols"],
        "anchors": facts["anchors"],
        "excerpts": "\n".join(str(value) for value in facts.values()),
    }
    return facts, contract


# ---- structured draft validation -------------------------------------------
