#!/usr/bin/env python3
"""Generic mechanism dossiers built from resolved call paths and source facts.

A path table names an entry and a sink; it does not explain how a state machine or
algorithm moves between them. This module groups the chapter's resolved paths into
mechanism families (connected call symbols and shared type owners), keeps the chains
that cross the most hops, attaches the invariants and failures recorded in the same
files, and optionally adds complete method excerpts so a reader (or a drafting model)
can see the state changes the code performs. Nothing here names a repository, a book
or a language: every group, score and sentence derives from the inventory rows.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Mapping

from ingest import mechanism_body
from ingest.mechanism_call_plan import (
    _comment_span,
    call_plan,
    call_plan_steps,
)
from ingest.mechanism_call_plan import (
    branch_sites as branch_sites,
)
from ingest.mechanism_call_plan import (
    call_order as call_order,
)
from lib import write_checks

MAX_DOSSIERS = 5
MAX_ENTRIES = 12
MAX_SINKS = 30
MAX_CHAINS = 12
MAX_RELATED = 2
MAX_EXCERPTS = 14
MAX_EXCERPT_LINES = 60
MAX_EXCERPT_CHARS = 6000


def _anchor_rel(anchor: object) -> str:
    text = str(anchor or "")
    return text.rsplit(":", 1)[0] if ":" in text else text


def _owner(symbol: str) -> str:
    return symbol.split(".", 1)[0] if "." in symbol else ""


def _step_rows(row: Mapping) -> list[dict]:
    """Normalise path steps: declaration coordinate plus the call-site coordinate."""
    steps = row.get("steps")
    out: list[dict] = []
    if not isinstance(steps, (list, tuple)):
        return out
    for item in steps:
        if not isinstance(item, Mapping):
            continue
        call = str(item.get("call") or "").strip()
        if not call:
            continue
        call_anchor = str(item.get("call_anchor") or item.get("anchor") or "").strip()
        if not call_anchor and item.get("rel"):
            call_anchor = f"{item.get('rel')}:{item.get('line') or 0}"
        declaration = (
            str(item.get("declaration_anchor") or "").strip()
            or (
                f"{item.get('decl_rel')}:{item.get('decl_line') or 0}"
                if item.get("decl_rel")
                else ""
            )
            or call_anchor
        )
        step = {"call": call, "anchor": declaration}
        if call_anchor and call_anchor != declaration:
            step["call_anchor"] = call_anchor
        out.append(step)
    return out


def _chain_symbols(row: Mapping) -> list[str]:
    entry = str(row.get("entry") or "")
    sink = str(row.get("sink") or "")
    symbols = [entry]
    symbols.extend(step["call"] for step in _step_rows(row))
    symbols.append(sink)
    return [symbol for symbol in symbols if symbol]


def _union_find(pairs: list[tuple[str, str]]) -> dict[str, str]:
    parent: dict[str, str] = {}

    def find(item: str) -> str:
        parent.setdefault(item, item)
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    for left, right in pairs:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_left] = root_right
    return {item: find(item) for item in parent}


def _group_paths(rows: list[dict]) -> list[list[dict]]:
    """Group paths into component-local mechanism families.

    A file is the component boundary a reader can hold in mind; merging every path
    that shares a symbol across the whole repository collapses the chapter into one
    unreadable cluster. Files without a path location fall back to their owner or entry.
    """
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        rel = str(row.get("entry_rel") or row.get("entry_file") or "").replace("\\", "/")
        owner = _owner(str(row.get("entry") or ""))
        key = rel or owner or str(row.get("entry") or "")
        grouped[key].append(row)
    return [grouped[key] for key in sorted(grouped)]


def _entry_stats(rows: list[dict]) -> list[dict]:
    buckets: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        buckets[str(row.get("entry") or "")].append(row)
    stats: list[dict] = []
    for name, items in buckets.items():
        sinks = {str(item.get("sink") or "") for item in items}
        hops = max(int(item.get("hops") or 0) for item in items)
        score = 2.0 * len(sinks) + 1.5 * hops + min(len(items), 5)
        stats.append(
            {
                "name": name,
                "anchor": str(items[0].get("entry_anchor") or ""),
                "paths": len(items),
                "sinks": len(sinks),
                "hops": hops,
                "score": score,
                "rows": items,
            }
        )
    stats.sort(key=lambda item: (-item["score"], -item["paths"], -item["hops"], item["name"]))
    return stats


def _chain_for(row: Mapping) -> list[dict]:
    """Entry → intermediate steps → sink, with declaration anchors where known."""
    chain = [{"call": str(row.get("entry") or ""), "anchor": str(row.get("entry_anchor") or "")}]
    for step in _step_rows(row):
        if chain[-1]["call"] == step["call"] and chain[-1]["anchor"] == step["anchor"]:
            continue
        chain.append(step)
    sink = {"call": str(row.get("sink") or ""), "anchor": str(row.get("sink_anchor") or "")}
    last = chain[-1]["call"]
    if sink["call"] and not (
        last == sink["call"]
        or (last and last.rsplit(".", 1)[-1] == sink["call"].rsplit(".", 1)[-1])
    ):
        chain.append(sink)
    return chain


def _longest_row(rows: list[dict]) -> dict:
    return max(
        rows,
        key=lambda row: (
            int(row.get("hops") or 0),
            len(_step_rows(row)),
            str(row.get("sink_anchor") or ""),
        ),
    )


def _sink_rows(rows: list[dict]) -> list[dict]:
    buckets: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        buckets[str(row.get("sink") or "")].append(row)
    out: list[dict] = []
    for name, items in buckets.items():
        best = _longest_row(items)
        out.append(
            {
                "name": name,
                "anchor": str(best.get("sink_anchor") or ""),
                "hops": max(int(item.get("hops") or 0) for item in items),
                "paths": len(items),
            }
        )
    out.sort(key=lambda item: (-item["paths"], -item["hops"], item["name"]))
    return out[:MAX_SINKS]


def sink_groups(sinks: list[dict]) -> list[dict]:
    """Group sinks by owning type, preserving the dossier's relevance order."""
    groups: list[dict] = []
    index: dict[str, dict] = {}
    for sink in sinks or []:
        if not isinstance(sink, Mapping):
            continue
        name = str(sink.get("name") or "")
        if not name:
            continue
        owner = _owner(name)
        short = name.split(".", 1)[1] if "." in name else name
        key = owner or ""
        if key not in index:
            row = {"owner": owner, "names": [], "anchors": [], "count": 0}
            index[key] = row
            groups.append(row)
        row = index[key]
        if short not in row["names"]:
            row["names"].append(short)
        anchor = str(sink.get("anchor") or "")
        if anchor and anchor not in row["anchors"]:
            row["anchors"].append(anchor)
        row["count"] += 1
    return groups


def summarize_sinks(
    sinks: list[dict], *, max_owners: int = 4, sample: int = 2, with_anchor: bool = False
) -> str:
    """A readable landing summary: owner, entry count and at most ``sample`` methods."""
    groups = sink_groups(sinks)
    if not groups:
        return ""
    shown = max(1, int(max_owners))
    parts: list[str] = []
    for row in groups[:shown]:
        owner = str(row["owner"] or "")
        names = [str(name) for name in row["names"][: max(1, int(sample))]]
        anchor = str(row["anchors"][0]) if with_anchor and row["anchors"] else ""
        suffix = f"（`{anchor}`）" if anchor else ""
        listed = "、".join(f"`{name}`" for name in names)
        if not owner:
            parts.append(f"{listed}{suffix}（独立入口）")
        elif row["count"] == 1:
            parts.append(f"`{owner}` 的 {listed}{suffix}")
        else:
            more = f"等 {row['count']} 个方法" if row["count"] > len(names) else ""
            parts.append(f"`{owner}` 的 {listed}{more}{suffix}")
    hidden_groups = groups[shown:]
    if hidden_groups:
        hidden_sinks = sum(int(row["count"]) for row in hidden_groups)
        parts.append(f"另有 {hidden_sinks} 个落点（{len(hidden_groups)} 个实现单元）")
    return "；".join(parts)


def entry_count(item: Mapping) -> int:
    """Total same-cluster entries the dossier grouped, including names past the row cap."""
    names = [row for row in (item.get("entry_names") or []) if str(row or "").strip()]
    entries = [row for row in (item.get("entries") or []) if row]
    try:
        declared = int(item.get("entry_count") or 0)
    except (TypeError, ValueError):
        declared = 0
    return max(declared, len(names), len(entries))


def distinct_path_rows(paths: list[dict], limit: int) -> list[dict]:
    """One representative row per (entry, sink), preferring the direct call.

    Inventories walk every call row, so the same entry/sink pair can appear through a
    branch (longer chain) and through a direct call. Reader-facing tables list one row
    per pair, choosing the shortest proved path, so hop counts match the direct source
    call instead of the branch that happened to be discovered first.
    """
    best: dict[tuple[str, str], dict] = {}
    for row in paths or []:
        if not isinstance(row, Mapping):
            continue
        entry = str(row.get("entry") or "")
        sink = str(row.get("sink") or "")
        if not entry or not sink:
            continue
        key = (entry, sink)
        current = best.get(key)
        rank = (
            int(row.get("hops") or 0),
            len(row.get("steps") or []),
            str(row.get("entry_anchor") or ""),
            str(row.get("sink_anchor") or ""),
        )
        if current is None or rank < current["rank"]:
            best[key] = {"rank": rank, "row": dict(row)}
    rows = [item["row"] for item in best.values()]
    rows.sort(
        key=lambda row: (
            -int(row.get("hops") or 0),
            str(row.get("entry") or ""),
            str(row.get("sink") or ""),
            str(row.get("entry_anchor") or ""),
            str(row.get("sink_anchor") or ""),
        )
    )
    return rows[: max(0, int(limit))]


def chains_of(item: Mapping) -> list[list[dict]]:
    """Every chain a dossier carries, falling back to its single main flow."""
    chains = item.get("chains")
    rows: list[list[dict]] = []
    if isinstance(chains, list):
        for chain in chains:
            if isinstance(chain, list) and chain:
                rows.append([dict(step) for step in chain if isinstance(step, Mapping)])
    if not rows:
        flow = item.get("flow")
        if isinstance(flow, list) and flow:
            rows.append([dict(step) for step in flow if isinstance(step, Mapping)])
    return [chain for chain in rows if chain]


def chain_text(chain: list[dict], *, anchors: str = "endpoints") -> str:
    """Render one call chain; narrative keeps coordinates on the endpoints."""
    steps = [step for step in chain if step.get("call")]
    if not steps:
        return ""
    parts: list[str] = []
    for index, step in enumerate(steps):
        call = str(step.get("call") or "")
        anchor = ""
        if anchors == "all" or (anchors == "endpoints" and index in (0, len(steps) - 1)):
            anchor = str(step.get("anchor") or "")
        label = f"`{call}`（`{anchor}`）" if anchor else f"`{call}`"
        parts.append(label if index == 0 else f"→ {label}")
    # Semicolons keep long source paths from becoming 200-character sentences in
    # chapter prose while preserving the direction of every step.
    return "；".join(parts)


def _related(rows: list[dict], key: str, files: set[str]) -> list[dict]:
    out: list[dict] = []
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        anchor = str(row.get("anchor") or "")
        if not anchor and row.get("rel"):
            anchor = f"{row['rel']}:{row.get('line') or 0}"
        if _anchor_rel(anchor) not in files:
            continue
        item = {"anchor": anchor}
        for field in ("text", "kind", "type", "mode", "reason"):
            if row.get(field) not in (None, ""):
                item[field] = row[field]
        out.append(item)
    return out[:MAX_RELATED]


def _component_files(rows: list[dict]) -> set[str]:
    files: set[str] = set()
    for row in rows:
        for field in ("entry_anchor", "sink_anchor"):
            rel = _anchor_rel(row.get(field))
            if rel:
                files.add(rel)
        for step in _step_rows(row):
            rel = _anchor_rel(step["anchor"])
            if rel:
                files.add(rel)
    return files


def _excerpts_for(
    chains: list[list[dict]],
    sinks: list[dict],
    entries: list[dict],
    sink_entries: dict[str, int],
    excerpt_fn: Callable[[str, str], str] | None,
) -> list[dict]:
    """Complete method excerpts for the state/rules a mechanism dossier names.

    Rare sinks and entries whose sink no other entry reaches come first: those are the
    private helpers and rule checks (`inlineable`, `release`, `rollback`) a path table
    only names. Entries in the top mechanism chain follow, then the remaining sinks.
    """
    if excerpt_fn is None:
        return []
    candidates: list[tuple[str, str]] = []
    rare_entries: list[tuple[str, str]] = []
    common_entries: list[tuple[str, str]] = []
    for item in entries:
        bucket = rare_entries if int(item.get("rare") or 0) else common_entries
        bucket.append((str(item["name"]), str(item["anchor"])))
    owner_counts: dict[str, int] = defaultdict(int)
    for sink in sinks:
        owner_counts[_owner(str(sink.get("name") or ""))] += 1
    ordered_sinks = sorted(
        sinks,
        key=lambda r: (
            -owner_counts.get(_owner(str(r.get("name") or "")), 0),
            -int(r.get("paths") or 0),
            str(r.get("name") or ""),
        ),
    )
    candidates.extend(rare_entries)
    for sink in ordered_sinks:
        candidates.append((str(sink.get("name") or ""), str(sink.get("anchor") or "")))
    candidates.extend(common_entries)
    for chain in chains:
        for step in chain:
            candidates.append((step["call"], step["anchor"]))
    seen: set[tuple[str, str]] = set()
    out: list[dict] = []
    total = 0
    for call, anchor in candidates:
        if (call, anchor) in seen or not call or not anchor:
            continue
        seen.add((call, anchor))
        try:
            text = excerpt_fn(call, anchor) or ""
        except Exception:  # a test fixture without a source tree has no excerpt to add
            text = ""
        if not text.strip():
            continue
        lines = text.count("\n") + 1
        if lines > MAX_EXCERPT_LINES or total + len(text) > MAX_EXCERPT_CHARS:
            continue
        total += len(text)
        out.append({"call": call, "anchor": anchor, "text": text})
        if len(out) >= MAX_EXCERPTS:
            break
    return out


def _dossier_for_group(
    group: list[dict],
    invariants: list[dict] | None,
    failures: list[dict] | None,
    excerpt_fn: Callable[[str, str], str] | None,
    preferred: set[str] | None = None,
) -> dict | None:
    entries = _entry_stats(group)
    if not entries:
        return None
    if preferred:
        entries = [item for item in entries if item["name"] in preferred] + [
            item for item in entries if item["name"] not in preferred
        ]
    top = entries[0]
    sinks = _sink_rows(group)
    sink_entries: dict[str, int] = defaultdict(int)
    sink_sources: dict[str, set[str]] = defaultdict(set)
    for row in group:
        sink_sources[str(row.get("sink") or "")].add(str(row.get("entry") or ""))
    for sink, sources in sink_sources.items():
        sink_entries[sink] = len(sources)
    for item in entries:
        item["rare"] = any(
            sink_entries.get(str(row.get("sink") or ""), 99) <= 1 for row in item["rows"]
        )
    chains = [_chain_for(_longest_row(item["rows"])) for item in entries[:MAX_CHAINS]]
    files = _component_files(group)
    related_invariants = _related(invariants or [], "invariant", files)
    related_failures = _related(failures or [], "failure", files)
    score = (
        top["score"]
        + 0.5 * min(len(entries), MAX_ENTRIES)
        + 1.5 * bool(related_invariants)
        + 1.5 * bool(related_failures)
    )
    entry_body = excerpt_fn(top["name"], top["anchor"]) or "" if excerpt_fn is not None else ""
    return {
        "score": score,
        "key": top["name"],
        "entry": top["name"],
        "entry_anchor": top["anchor"],
        "entry_count": len(entries),
        "entry_names": [item["name"] for item in entries],
        "entry_body": entry_body,
        "body_analysis": analyze_body(entry_body, top["anchor"], limit=10, change_limit=32),
        "state_changes": state_changes(entry_body),
        "entries": [
            {"name": i["name"], "anchor": i["anchor"], "paths": i["paths"], "hops": i["hops"]}
            for i in entries[:MAX_ENTRIES]
        ],
        "path_count": len(group),
        "flow": chains[0] if chains else [],
        "chains": chains,
        "paths": [dict(row) for row in group],
        "sinks": sinks,
        "invariants": related_invariants,
        "failures": related_failures,
        "excerpts": _excerpts_for(chains, sinks, entries, sink_entries, excerpt_fn),
    }


_clean_source_lines = mechanism_body.clean_source_lines

# Method names whose work is a core mechanism step (allocation, persistence, tree/split
# invariants, transaction boundaries). The list is vocabulary for ranking, never a
# statement about one repository: any codebase naming `allocate`/`split`/`Commit` etc.
CORE_MECHANISM_VERBS = frozenset(
    {
        "abort",
        "acquire",
        "allocate",
        "append",
        "begin",
        "check",
        "close",
        "commit",
        "compact",
        "copy",
        "delete",
        "evict",
        "first",
        "flush",
        "free",
        "get",
        "grow",
        "init",
        "insert",
        "last",
        "lock",
        "merge",
        "next",
        "open",
        "pop",
        "prev",
        "push",
        "put",
        "read",
        "rebalance",
        "reclaim",
        "rehash",
        "reindex",
        "release",
        "reload",
        "remove",
        "reset",
        "resize",
        "rollback",
        "seek",
        "split",
        "spill",
        "sync",
        "unlock",
        "validate",
        "write",
    }
)
WORD_PARTS_RE = write_checks.MECHANISM_WORD_RE


def mechanism_name_parts(symbol: object) -> list[str]:
    """Lower-case identifier tokens of a call/method name (camelCase and snake_case)."""
    short = str(symbol or "").rsplit(".", 1)[-1]
    parts = [part.lower() for part in WORD_PARTS_RE.findall(short)]
    if short:
        parts.extend(part for part in re.split(r"[^A-Za-z0-9]+", short.lower()) if part)
    return parts or [short.lower()] if short else []


def is_core_mechanism(symbol: object) -> bool:
    """Whether a method name names a core state/algorithm operation."""
    return bool(set(mechanism_name_parts(symbol)) & CORE_MECHANISM_VERBS)


def core_mechanism_rank(symbol: object, *, public: bool = True) -> int:
    """Sort key for core mechanism methods: central operations before helpers."""
    name = str(symbol or "").rsplit(".", 1)[-1].lower()
    if not is_core_mechanism(name):
        return 0
    strong = {
        "allocate",
        "commit",
        "free",
        "rebalance",
        "read",
        "release",
        "reload",
        "rollback",
        "split",
        "spill",
        "write",
    }
    parts = set(mechanism_name_parts(name))
    score = 3 if parts & strong else 2
    return score + (1 if public else 0)


_state_changes_lines = mechanism_body.state_changes_lines
state_changes = mechanism_body.state_changes


_offset_anchor = mechanism_body.offset_anchor
step_label = mechanism_body.step_label


def _method_inputs(text: str) -> tuple[list[str], list[str], int]:
    """Parameter names, shown dotted fields and the complete field-read count."""
    lines = _clean_source_lines(text)
    header = " ".join(line.strip() for line in lines[:4])
    params: list[str] = []
    go_match = re.search(
        r"\bfunc\s+(?:\([^)]*\)\s*)?[A-Za-z_]\w*\s*\(([^)]*)\)",
        header,
    )
    groups = re.findall(r"\(([^)]*)\)", header)
    chosen = ""
    if go_match is not None:
        chosen = go_match.group(1)
    elif len(groups) >= 2 and groups[1].strip():
        chosen = groups[1]
    elif groups:
        chosen = groups[0]
    for part in chosen.split(","):
        part = part.strip()
        if not part:
            continue
        candidate = re.split(r"[:\s*=]", part.lstrip("*&"), maxsplit=1)[0].strip()
        if candidate and candidate not in params and candidate not in {"self", "this", "_"}:
            params.append(candidate)
    changes = {row["target"] for row in _state_changes_lines(text, limit=12)}
    bound = mechanism_body.bound_roots(lines, header, params)
    all_fields: list[str] = []
    for line in lines:
        for match in re.finditer(r"\b[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+\b", line):
            found = match.group(0)
            root = found.split(".", 1)[0]
            if root not in bound or found in changes or line[match.end() : match.end() + 1] == "(":
                continue
            if found not in all_fields:
                all_fields.append(found)
    return params[:6], all_fields[:6], len(all_fields)


def analyze_body(
    text: str, anchor: object = "", *, limit: int = 8, change_limit: int | None = None
) -> dict:
    """Structured step analysis of one method body for narrative and figures.

    Every event carries the absolute source anchor derived by adding its line offset from
    the declaration anchor; no event falls back to the entry line. ``changes_total`` keeps
    the complete state-write count when ``change_limit`` caps the emitted rows.
    """
    plan = call_plan_steps(text, limit=limit)
    changes, changes_total = mechanism_body.state_changes_rows(
        text, limit=limit if change_limit is None else change_limit
    )
    lines = _clean_source_lines(text)
    raw_lines = str(text).splitlines()
    loops = [
        {
            "line": int(row.get("line") or 0),
            "anchor": _offset_anchor(anchor, int(row.get("line") or 0)),
            "text": str(row.get("condition") or ""),
            "condition": str(row.get("condition") or ""),
            "keyword": str(row.get("keyword") or ""),
        }
        for row in plan.get("loops") or []
        if isinstance(row, Mapping)
    ]
    if not loops:
        loops = [
            {"line": index, "anchor": _offset_anchor(anchor, index), "text": line.strip()}
            for index, line in enumerate(lines)
            if re.match(r"^\s*(?:for|while)\b", line)
        ]
    errors = mechanism_body.failure_rows(text, anchor)
    params, fields, fields_total = _method_inputs(text)
    plan_rows = (
        plan["main"]
        + plan["conditional"]
        + plan["deferred"]
        + plan["conditions"]
        + list(plan.get("loops") or [])
    )
    for row in plan_rows:
        line = int(row.get("line") or 0)
        row.setdefault("anchor", _offset_anchor(anchor, line))
        note, note_line = _comment_span(raw_lines, line)
        if note:
            row["note"] = note
            if note_line >= 0:
                row["note_anchor"] = _offset_anchor(anchor, note_line)
    for row in changes:
        row["line"] = int(row.get("line") or 0)
        row["anchor"] = _offset_anchor(anchor, row["line"])
    return {
        "source_anchor": str(anchor or ""),
        "main": plan["main"],
        "conditional": plan["conditional"],
        "deferred": plan.get("deferred") or [],
        "conditions": plan["conditions"],
        "changes": changes,
        "changes_total": changes_total,
        "changes_omitted": max(0, changes_total - len(changes)),
        "loops": loops,
        "errors": errors,
        "inputs": params,
        "fields_read": fields,
        "fields_read_total": fields_total,
    }


def build_mechanisms(
    paths: list[dict],
    invariants: list[dict] | None = None,
    failures: list[dict] | None = None,
    *,
    limit: int = MAX_DOSSIERS,
    excerpt_fn: Callable[[str, str], str] | None = None,
    preferred: set[str] | None = None,
) -> list[dict]:
    """Mechanism dossiers for a chapter, highest-salience families first."""
    rows = [
        row
        for row in (paths or [])
        if isinstance(row, Mapping)
        and str(row.get("entry") or "").strip()
        and str(row.get("sink") or "").strip()
        and not str(row.get("broken_at") or "").strip()
    ]
    if not rows:
        return []
    dossiers = [
        item
        for group in _group_paths([dict(row) for row in rows])
        if (item := _dossier_for_group(group, invariants, failures, excerpt_fn, preferred))
    ]
    dossiers.sort(key=lambda item: (-item["score"], -item["path_count"], item["entry"]))
    for item in dossiers:
        item.pop("score", None)
    return dossiers[: max(0, int(limit))]


def format_mechanisms(mechanisms: list[dict]) -> str:
    """Compact prompt-facts text: each dossier's chain, sinks, constraints and failures."""
    parts: list[str] = []
    for item in mechanisms:
        chain = "→".join(
            mechanism_body.step_label(step, anchor=True)
            for step in (item.get("flow") or [])
            if step.get("call")
        )
        sinks = "、".join(
            f"`{sink['name']}`（{sink['anchor']}）" for sink in (item.get("sinks") or [])
        )
        entries = "、".join(f"`{name}`" for name in (item.get("entry_names") or []))
        bits = [f"入口 `{item['entry']}`（{item['entry_anchor']}）"]
        if entries:
            bits.append(f"同簇入口：{entries}")
        if chain:
            bits.append(f"最长链：{chain}")
        for name, row_chain in zip(
            (item.get("entry_names") or [])[:12],
            chains_of(item)[:12],
            strict=False,
        ):
            steps_text = "→".join(
                mechanism_body.step_label(step, anchor=True)
                for step in row_chain
                if step.get("call")
            )
            if steps_text:
                bits.append(f"入口 `{name}` 步骤链：{steps_text}")
        plan = call_plan(str(item.get("entry_body") or ""), limit=6)
        if plan["main"]:
            bits.append("可证主干调用：" + "→".join(f"`{name}`" for name in plan["main"]))
        if plan["conditional"]:
            bits.append(
                "条件/失败分支调用：" + "、".join(f"`{name}`" for name in plan["conditional"])
            )
        changes = item.get("state_changes") or []
        if changes:
            shown = "、".join(f"`{row['target']}` {row['operator']}" for row in changes[:4])
            bits.append(f"字段/状态写入：{shown}")
        if sinks:
            bits.append(f"落点：{sinks}")
        if item.get("invariants"):
            example = item["invariants"][0]
            text = " ".join(str(example.get("text") or "").split())
            bits.append(f"不变量 `{example['anchor']}`：{text}")
        if item.get("failures"):
            example = item["failures"][0]
            reason = " ".join(str(example.get("reason") or example.get("type") or "").split())
            bits.append(f"失败入口 `{example['anchor']}`：{reason}")
        parts.append("；".join(bits))
    return " || ".join(parts)
