"""Core mechanism target selection and whitelist derivation for chapter outlines."""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Mapping

from ingest import mechanism_dossier, source_model
from lib import _excerpt, _fsutil, write_checks

MAX_CHAIN_STEPS = 6
MAX_PATH_CHAINS = 4


def _int(value: object, default: int = 0) -> int:
    try:
        return int(str(value)) if str(value or "").strip() else default
    except (TypeError, ValueError):
        return default


def _core_norm_rel(value: object) -> str:
    return str(value or "").replace("\\", "/")


def _core_is_test_rel(rel: object) -> bool:
    path = _core_norm_rel(rel)
    if not path:
        return False
    return source_model.is_test_unit({"file": os.path.basename(path), "rel": path})


def _core_anchor(rel: object, line: object) -> str:
    path = _core_norm_rel(rel)
    try:
        lineno = int(str(line)) if str(line or "").strip() else 0
    except (TypeError, ValueError):
        lineno = 0
    if not path:
        return ""
    return f"{path}:{lineno}" if lineno > 0 else path


def _core_method_excerpt(_call: str, anchor: str) -> str:
    rel, sep, line = str(anchor or "").rpartition(":")
    if not sep or not rel or not line.isdigit():
        return ""
    try:
        return _excerpt.complete_text(rel, int(line)) or ""
    except (OSError, ValueError):
        return ""


def _core_unit_owner_for(pkg_info: Mapping, symbol: str, rel: str, line: int) -> str:
    units = source_model.substantive_units(dict(pkg_info), units_key="key_classes") or list(
        pkg_info.get("key_classes") or []
    )
    names = {str(unit.get("name") or "") for unit in units if isinstance(unit, Mapping)}
    if "." in symbol:
        head = symbol.split(".", 1)[0]
        if head in names:
            return head
    resolved = source_model.resolve_path_unit(symbol, rel, units, names, line)
    if resolved and str(resolved) in names:
        return str(resolved)
    head = symbol.split(".", 1)[0] if "." in symbol else ""
    return head if head in names else ""


def _new_target(
    pkg, owner, method, symbol, anchor, unit, *, public: bool, fallback: bool = False
) -> dict:
    row = {
        "package": str(pkg),
        "owner": owner,
        "method": method,
        "symbol": symbol,
        "anchor": anchor,
        "paths": 0,
        "sinks": [],
        "importance": float(unit.get("importance") or 0.0),
        "lines": int(unit.get("lines") or 0),
        "public": public,
    }
    if fallback:
        row["fallback"] = True
    return row


def _collect_pkg_path_targets(
    pkg, info, units, unit_names, owner_entries, seen_path_rows, path_rows_by_owner, candidates
) -> None:
    for raw in info.get("paths") or []:
        if not isinstance(raw, Mapping) or _core_is_test_rel(raw.get("entry_rel")):
            continue
        if str(raw.get("broken_at") or "").strip():
            continue
        for field in ("entry", "sink"):
            symbol = str(raw.get(field) or "").strip()
            if not symbol:
                continue
            short = symbol.rsplit(".", 1)[-1]
            rel = _core_norm_rel(raw.get(f"{field}_rel"))
            try:
                lineno = int(raw.get(f"{field}_line") or 0)
            except (TypeError, ValueError):
                lineno = 0
            owner = _core_unit_owner_for(info, symbol, rel, lineno)
            if not owner or owner not in unit_names:
                continue
            owner_key = (str(pkg), owner)
            if field == "entry":
                entries = owner_entries.setdefault(owner_key, [])
                if short and short not in entries:
                    entries.append(short)
            path_key = (str(pkg), owner, short)
            signature = (
                raw.get("entry"),
                raw.get("entry_line"),
                raw.get("sink"),
                raw.get("sink_line"),
            )
            if signature not in seen_path_rows.setdefault(path_key, set()):
                seen_path_rows[path_key].add(signature)
                path_rows_by_owner.setdefault(path_key, []).append(dict(raw))
            if not mechanism_dossier.is_core_mechanism(short):
                continue
            anchor = _core_anchor(rel, lineno)
            full = symbol if "." in symbol else (f"{owner}.{short}" if owner else short)
            key = (str(pkg), owner, short)
            row = candidates.get(key)
            if row is None:
                unit = next(
                    (u for u in units if str(u.get("name") or "") == owner),
                    {},
                )
                row = _new_target(
                    pkg,
                    owner,
                    short,
                    full,
                    anchor,
                    unit,
                    public=bool(
                        short in (unit.get("api") or []) or short in (unit.get("api_lines") or {})
                    ),
                )
                candidates[key] = row
            if raw.get("entry") and str(raw.get("entry")).rsplit(".", 1)[-1] == short:
                row["anchor"] = row["anchor"] or anchor
            row["paths"] += 1
            sink = str(raw.get("sink") or "")
            if sink and sink not in row["sinks"]:
                row["sinks"].append(sink)


def _collect_pkg_unit_targets(pkg, units, owner_entries, candidates) -> None:
    for unit in units:
        owner = str(unit.get("name") or "")
        if not owner:
            continue
        raw_api_lines = unit.get("api_lines")
        api_lines_map: dict = dict(raw_api_lines) if isinstance(raw_api_lines, dict) else {}
        raw_methods = unit.get("method_lines")
        if isinstance(raw_methods, dict):
            for method_name, method_line in raw_methods.items():
                api_lines_map.setdefault(str(method_name), method_line)
        all_apis = [str(item) for item in (unit.get("api") or [])]
        if isinstance(raw_api_lines, dict):
            all_apis.extend(str(item) for item in raw_api_lines)
        if isinstance(raw_methods, dict):
            all_apis.extend(str(item) for item in raw_methods)
        for api in all_apis:
            if not mechanism_dossier.is_core_mechanism(api):
                continue
            rel = _core_norm_rel(unit.get("rel") or unit.get("file"))
            found_line = api_lines_map[api] if api in api_lines_map else None
            lineno = _int(found_line or unit.get("line"))
            key = (str(pkg), owner, api)
            declaring = _core_anchor(rel, lineno) if found_line else ""
            if key in candidates:
                candidates[key]["public"] = True
                if declaring:
                    candidates[key]["anchor"] = declaring
                candidates[key]["anchor"] = candidates[key]["anchor"] or _core_anchor(rel, lineno)
                continue
            candidates[key] = _new_target(
                pkg,
                owner,
                api,
                f"{owner}.{api}",
                declaring or _core_anchor(rel, lineno),
                unit,
                public=True,
            )
        # Every core type keeps at least one target even when no verb-named method exists.
        if not any(
            pkg_key == str(pkg) and owner_key == owner for pkg_key, owner_key, _method in candidates
        ):
            fallback = next(iter(owner_entries.get((str(pkg), owner)) or []), "")
            if not fallback:
                apis = all_apis
                fallback = (
                    apis[0]
                    if apis
                    else (owner if str(unit.get("kind") or "") == "function" else "")
                )
            if fallback:
                rel = _core_norm_rel(unit.get("rel") or unit.get("file"))
                found_line = api_lines_map.get(fallback)
                lineno = _int(found_line or unit.get("line"))
                symbol = fallback if fallback == owner else f"{owner}.{fallback}"
                candidates[(str(pkg), owner, fallback)] = _new_target(
                    pkg,
                    owner,
                    fallback,
                    symbol,
                    _core_anchor(rel, lineno),
                    unit,
                    public=fallback in all_apis,
                    fallback=True,
                )


def _path_unit_for_method(info, units, method):
    for raw in info.get("paths") or []:
        if not isinstance(raw, Mapping):
            continue
        for field in ("entry", "sink"):
            if str(raw.get(field) or "").rsplit(".", 1)[-1] != method:
                continue
            symbol = str(raw.get(field) or "")
            rel = _core_norm_rel(raw.get(f"{field}_rel"))
            line = _int(raw.get(f"{field}_line"))
            owner = _core_unit_owner_for(info, symbol, rel, line)
            unit = next((item for item in units if str(item.get("name") or "") == owner), None)
            if unit is not None:
                return unit, rel, line
    return None, "", 0


def _backfill_demand_targets(pkgs_sorted, demand, candidates, selected_files=None) -> None:
    demand = write_checks.core_method_demand(
        {str(pkg): info for pkg, info in pkgs_sorted if isinstance(info, dict)}
    )
    for pkg, info in pkgs_sorted:
        if not isinstance(info, Mapping):
            continue
        units = source_model.substantive_units(dict(info), units_key="key_classes") or list(
            info.get("key_classes") or []
        )
        if selected_files is not None:
            from ingest.design_sections import _norm_rel, _path_in_files  # noqa: PLC0415

            units = [
                unit
                for unit in units
                if isinstance(unit, Mapping)
                and _path_in_files(_norm_rel(unit.get("rel") or unit.get("file")), selected_files)
            ]
        for method in demand:
            if any(row["method"] == method for row in candidates.values()):
                continue
            unit = next(
                (
                    i
                    for i in units
                    if i.get("name") == method
                    or method in (i.get("api") or [])
                    or method in (i.get("api_lines") or {})
                    or method in (i.get("method_lines") or {})
                ),
                None,
            )
            entry_rel, entry_line = "", 0
            if unit is None:
                unit, entry_rel, entry_line = _path_unit_for_method(info, units, method)
            if unit is None:
                continue
            owner = str(unit.get("name") or "")
            rel = entry_rel or _core_norm_rel(unit.get("rel") or unit.get("file"))
            api_map: dict = dict(unit.get("api_lines") or {})
            raw_methods = unit.get("method_lines")
            if isinstance(raw_methods, dict):
                api_map.setdefault(str(method), raw_methods.get(method))
            lineno = entry_line or _int(api_map.get(method)) or _int(unit.get("line"))
            symbol = method if method == owner else f"{owner}.{method}"
            candidates.setdefault(
                (str(pkg), owner, method),
                {
                    "package": str(pkg),
                    "owner": owner,
                    "method": method,
                    "symbol": symbol,
                    "anchor": _core_anchor(rel, lineno),
                    "paths": 0,
                    "sinks": [],
                    "importance": float(unit.get("importance") or 0.0),
                    "lines": _int(unit.get("lines")),
                    "public": method in (unit.get("api") or []) or method in api_map,
                },
            )


def _rank_and_select_targets(
    candidates, path_rows_by_owner, demand, limit, excerpt_fn
) -> list[dict]:
    rows = list(candidates.values())
    for row in rows:
        paths = path_rows_by_owner.get((row["package"], row["owner"], row["method"])) or []
        chain: list[dict] = []
        chains: list[list[dict]] = []
        seen_steps: set[tuple[str, str]] = set()
        seen_chains: set[tuple[tuple[str, str], ...]] = set()
        for raw in paths:
            raw_steps = raw.get("steps")
            if not isinstance(raw_steps, list):
                continue
            path_chain: list[dict] = []
            for step in raw_steps:
                if not isinstance(step, Mapping):
                    continue
                call = step.get("call")
                if not call:
                    continue
                call_anchor = str(
                    step.get("call_anchor")
                    or step.get("anchor")
                    or _core_anchor(step.get("rel"), step.get("line"))
                )
                declaration = (
                    str(step.get("declaration_anchor") or "")
                    or _core_anchor(step.get("decl_rel"), step.get("decl_line"))
                    or call_anchor
                )
                key = (str(call), declaration)
                entry = {"call": str(call), "anchor": declaration}
                if call_anchor and call_anchor != declaration:
                    entry["call_anchor"] = call_anchor
                path_chain.append(entry)
                if key not in seen_steps:
                    seen_steps.add(key)
                    chain.append(entry)
                if len(path_chain) >= MAX_CHAIN_STEPS:
                    break
            if path_chain:
                signature = tuple((step["call"], step["anchor"]) for step in path_chain)
                if signature not in seen_chains and len(chains) < MAX_PATH_CHAINS:
                    seen_chains.add(signature)
                    chains.append(path_chain)
        row["chain"] = chain[:MAX_CHAIN_STEPS]
        row["chains"] = chains
        row["rank"] = mechanism_dossier.core_mechanism_rank(
            row["method"], public=bool(row.get("public"))
        )
        lookup = excerpt_fn or _core_method_excerpt
        body = lookup(row["symbol"], row["anchor"]) or ""
        row["entry_body"] = body
        row["body_analysis"] = mechanism_dossier.analyze_body(
            body, row["anchor"], limit=10, change_limit=32
        )
    rows.sort(
        key=lambda r: (
            -int(r.get("rank") or 0),
            -float(r.get("importance") or 0.0),
            -int(r.get("paths") or 0),
            -int(r.get("lines") or 0),
            str(r.get("owner") or ""),
            str(r.get("method") or ""),
        )
    )
    cap = max(1, int(limit))
    selected: list[dict] = []
    seen_owners: set[tuple[str, str]] = set()

    def add(row: dict) -> bool:
        if row in selected:
            return False
        selected.append(row)
        seen_owners.add((row["package"], row["owner"]))
        return len(selected) >= cap

    for method in demand:
        row = next((item for item in rows if item.get("method") == method), None)
        if row is not None and add(row):
            return selected
    for row in rows:
        owner_key = (row["package"], row["owner"])
        if owner_key in seen_owners:
            continue
        if add(row):
            return selected
    for row in rows:
        if add(row):
            break
    return selected


GO_FUNC_DECL_RE = re.compile(r"^\s*func\s*(?:\(([^)]*)\)\s*)?([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*\(")
DEF_DECL_RE = re.compile(r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\(")
FN_DECL_RE = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)\b")
C_METHOD_DECL_RE = re.compile(r"^\s*(?:[\w$<>\[\],*&?]+\s+)+([A-Za-z_]\w*)\s*\(")
CONTROL_LINE_RE = re.compile(r"^\s*(?:if|for|while|switch|catch|return|new|case|select)\b")


def _go_receiver_type(receiver: str) -> tuple[str, str]:
    """(variable name, declared type) from a Go receiver parameter list."""
    match = re.match(r"^\s*([A-Za-z_]\w*)?\s*\*?\s*([A-Za-z_]\w*)", receiver)
    if not match:
        return "", ""
    return str(match.group(1) or ""), str(match.group(2) or "")


def _declared_owner(owner: str) -> str:
    parts = [part for part in str(owner or "").split(".") if part]
    return parts[-1].lstrip("*&") if parts else ""


def _python_class_owner(lines: list[str], lineno: int) -> str:
    """Enclosing Python class of the `def` on 1-based `lineno`, or '' when module-level."""
    raw = lines[lineno - 1]
    indent = len(raw) - len(raw.lstrip())
    if indent == 0:
        return ""
    for index in range(lineno - 2, -1, -1):
        line = lines[index]
        stripped = line.lstrip()
        if not stripped or stripped.startswith("#"):
            continue
        if len(line) - len(stripped) >= indent:
            continue
        match = re.match(r"class\s+([A-Za-z_]\w*)", stripped)
        if match:
            return match.group(1)
        if re.match(r"(?:async\s+)?def\s+", stripped):
            return ""
    return ""


def _method_declaration(info: Mapping, call: str) -> tuple[str | None, str, str, str] | None:
    """Locate a called method's declaration, canonical owner and complete body.

    Standard-library or unresolved receiver expressions (`f.Seek`, `os.OpenFile`) name
    no declaration in the package and are rejected; a receiver alias (`tx.page`) is
    canonicalised to the declared receiver type (`Tx.page`). Python declarations take
    the enclosing class as owner and leave module-level functions unowned, so a helper
    called from a method is not reported as `Class.helper`.
    """
    method = call.rsplit(".", 1)[-1]
    parts = [part for part in call.split(".") if part]
    owner = _declared_owner(parts[-2]) if len(parts) >= 2 else ""
    raw_files = info.get("file_lines")
    files = sorted(raw_files) if isinstance(raw_files, Mapping) else []
    for rel in files:
        try:
            path = _excerpt.locate(rel)
            lines = _fsutil.read_lines(path)
        except (OSError, FileNotFoundError):
            continue
        for lineno, raw in enumerate(lines, 1):
            stripped = raw.strip()
            if not stripped or re.search(rf"\b{re.escape(method)}\s*\(", raw) is None:
                continue
            canonical: str | None
            go = GO_FUNC_DECL_RE.match(raw)
            if go:
                if go.group(2) != method:
                    continue
                if go.group(1) is not None:
                    variable, receiver_type = _go_receiver_type(go.group(1))
                    if owner and owner not in (variable, receiver_type):
                        continue
                    canonical = receiver_type
                elif owner:
                    continue
                else:
                    canonical = ""
            else:
                def_match = DEF_DECL_RE.match(raw)
                fn_match = FN_DECL_RE.match(raw) if def_match is None else None
                if def_match is not None:
                    if def_match.group(1) != method:
                        continue
                    decl_owner = _python_class_owner(lines, lineno)
                    if decl_owner:
                        if not owner:
                            continue
                        canonical = decl_owner
                    else:
                        stem = os.path.splitext(os.path.basename(rel))[0]
                        if owner and owner != stem:
                            continue
                        canonical = ""
                elif fn_match is not None:
                    if fn_match.group(1) != method:
                        continue
                    canonical = owner or None
                else:
                    if CONTROL_LINE_RE.match(raw) or not stripped.endswith("{"):
                        continue
                    if owner and owner.lower() not in raw.lower():
                        continue
                    if "=" in raw.split(method, 1)[0] or ";" in raw.split(method, 1)[0]:
                        continue
                    declaration = C_METHOD_DECL_RE.match(raw)
                    if declaration is None or declaration.group(1) != method:
                        continue
                    canonical = owner or None
            try:
                body = _excerpt.complete_text(rel, lineno)
            except (OSError, ValueError):
                body = ""
            if body:
                return canonical, method, f"{_core_norm_rel(rel)}:{lineno}", body
    return None


def _callee_row(
    target: dict, canonical_owner: str | None, method: str, anchor: str, body: str
) -> dict:
    owner = str(target.get("owner") or "") if canonical_owner is None else canonical_owner
    symbol = f"{owner}.{method}" if owner else method
    return {
        "package": str(target.get("package") or ""),
        "owner": owner,
        "method": method,
        "symbol": symbol,
        "anchor": anchor,
        "paths": 0,
        "sinks": [],
        "chain": [],
        "chains": [],
        "importance": 0.0,
        "lines": 0,
        "public": False,
        "body_analysis": mechanism_dossier.analyze_body(body, anchor, limit=8, change_limit=32),
    }


def _expand_callee_targets(
    pkgs_sorted: list,
    targets: list[dict],
    *,
    limit: int = 14,
    selected_files: set[str] | None = None,
) -> list[dict]:
    """Add callee bodies with round-robin fairness across selected mechanisms."""
    infos = {str(pkg): info for pkg, info in pkgs_sorted if isinstance(info, Mapping)}
    expanded = [dict(row) for row in targets]
    seen = {(row.get("package"), row.get("symbol"), row.get("anchor")) for row in expanded}
    queue = list(targets)
    for _round in range(3):
        batches: list[list[tuple[tuple, dict]]] = []
        for target in queue:
            info = infos.get(str(target.get("package") or ""))
            analysis = target.get("body_analysis")
            batch: list[tuple[tuple, dict]] = []
            if isinstance(info, Mapping) and isinstance(analysis, Mapping):
                calls = [
                    str(row.get("call") or "")
                    for row in (analysis.get("main") or []) + (analysis.get("conditional") or [])
                    if isinstance(row, Mapping) and row.get("call")
                ]
                for call in calls:
                    found = _method_declaration(info, call)
                    if not found:
                        continue
                    canonical_owner, method, anchor, body = found
                    if selected_files is not None:
                        from ingest.design_sections import _path_in_files  # noqa: PLC0415

                        if not _path_in_files(anchor.rsplit(":", 1)[0], selected_files):
                            continue
                    candidate = _callee_row(target, canonical_owner, method, anchor, body)
                    key = (candidate["package"], candidate["symbol"], anchor)
                    if key not in seen:
                        batch.append((key, candidate))
            batches.append(batch)
        next_queue: list[dict] = []
        index = 0
        while len(expanded) < limit and any(index < len(batch) for batch in batches):
            for batch in batches:
                if index < len(batch) and len(expanded) < limit:
                    key, row = batch[index]
                    if key not in seen:
                        seen.add(key)
                        expanded.append(row)
                        next_queue.append(row)
            index += 1
        queue = next_queue
        if not queue:
            break
    return expanded


def core_mechanism_targets(
    pkgs_sorted: list,
    *,
    limit: int = 10,
    excerpt_fn: Callable[[str, str], str] | None = None,
    selected_files: set[str] | None = None,
) -> list[dict]:
    """Core mechanism methods a chapter must explain step by step."""
    candidates: dict[tuple[str, str, str], dict] = {}
    path_rows_by_owner: dict[tuple[str, str, str], list[dict]] = {}
    seen_path_rows: dict[tuple[str, str, str], set[tuple]] = {}
    owner_entries: dict[tuple[str, str], list[str]] = {}
    for pkg, info in pkgs_sorted:
        if not isinstance(info, Mapping):
            continue
        units = source_model.substantive_units(dict(info), units_key="key_classes")
        scoped_info: Mapping = info
        if selected_files is not None:
            from ingest.design_sections import (  # noqa: PLC0415
                _norm_rel,
                _path_in_files,
            )

            units = [
                unit
                for unit in units
                if _path_in_files(_norm_rel(unit.get("rel") or unit.get("file")), selected_files)
            ]
            scoped_info = dict(info)
            scoped_info["paths"] = [
                row
                for row in (info.get("paths") or [])
                if isinstance(row, Mapping)
                and (
                    _path_in_files(row.get("entry_rel"), selected_files)
                    or _path_in_files(row.get("sink_rel"), selected_files)
                )
            ]
        unit_names = {str(unit.get("name") or "") for unit in units}
        _collect_pkg_path_targets(
            pkg,
            scoped_info,
            units,
            unit_names,
            owner_entries,
            seen_path_rows,
            path_rows_by_owner,
            candidates,
        )
        _collect_pkg_unit_targets(pkg, units, owner_entries, candidates)
    demand = write_checks.core_method_demand(
        {str(p): i for p, i in pkgs_sorted if isinstance(i, dict)}
    )
    _backfill_demand_targets(pkgs_sorted, demand, candidates, selected_files)
    selected = _rank_and_select_targets(candidates, path_rows_by_owner, demand, limit, excerpt_fn)
    return _expand_callee_targets(
        pkgs_sorted, selected, limit=max(limit, 40), selected_files=selected_files
    )


def core_mechanism_terms(core_mechanisms: list[dict]) -> tuple[list[str], list[str]]:
    """Symbol and anchor whitelist terms for the chapter's core mechanism targets."""
    symbols: list[str] = []
    anchors: list[str] = []
    for row in core_mechanisms:
        if not isinstance(row, Mapping):
            continue
        chain = [s for s in (row.get("chain") or []) if isinstance(s, Mapping)]
        for value in [row.get("symbol"), *(s.get("call") for s in chain)]:
            text = str(value or "")
            if text and text not in symbols:
                symbols.append(text)
        for value in [row.get("anchor"), *(s.get("anchor") for s in chain)]:
            text = str(value or "")
            if text and text not in anchors:
                anchors.append(text)
    return symbols, anchors
