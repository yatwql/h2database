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

MAX_DOSSIERS = 5
MAX_ENTRIES = 5
MAX_SINKS = 30
MAX_CHAINS = 3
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
    """Normalise one path's intermediate steps to `{call, anchor}` dicts."""
    steps = row.get("steps")
    out: list[dict] = []
    if not isinstance(steps, (list, tuple)):
        return out
    for item in steps:
        if not isinstance(item, Mapping):
            continue
        call = str(item.get("call") or "").strip()
        anchor = item.get("anchor")
        if not anchor and item.get("rel"):
            anchor = f"{item.get('rel')}:{item.get('line') or 0}"
        if call:
            out.append({"call": call, "anchor": str(anchor or "")})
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
    """Connected path groups: shared call symbols and shared type owners join paths.

    Owner-prefix linking keeps `Type.release` next to `Type.rollback` even when no path
    traverses both, so one type's state transitions stay in one mechanism family.
    """
    pairs: list[tuple[str, str]] = []
    owners: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        symbols = _chain_symbols(row)
        for left, right in zip(symbols, symbols[1:], strict=False):
            pairs.append((left, right))
        for symbol in symbols:
            owner = _owner(symbol)
            if owner:
                owners[owner].append(symbol)
    for members in owners.values():
        for symbol in members[1:]:
            pairs.append((members[0], symbol))
    roots = _union_find(pairs)
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[roots.get(row["entry"], row["entry"])].append(row)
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
    if sink["call"] and not (
        chain[-1]["call"] == sink["call"] and chain[-1]["anchor"] == sink["anchor"]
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
    parts: list[str] = []
    for row in groups[: max(1, int(max_owners))]:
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
    hidden = len(groups) - min(len(groups), max(1, int(max_owners)))
    if hidden > 0:
        parts.append(f"另有 {hidden} 个实现单元")
    return "；".join(parts)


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
        key=lambda row: (
            -owner_counts.get(_owner(str(row.get("name") or "")), 0),
            -int(row.get("paths") or 0),
            str(row.get("name") or ""),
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
) -> dict | None:
    entries = _entry_stats(group)
    if not entries:
        return None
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
        + 1.5 * (1 if related_invariants else 0)
        + 1.5 * (1 if related_failures else 0)
    )
    entry_body = (
        excerpt_fn(top["name"], top["anchor"]) or "" if excerpt_fn is not None else ""
    )
    return {
        "score": score,
        "key": top["name"],
        "entry": top["name"],
        "entry_anchor": top["anchor"],
        "entry_names": [item["name"] for item in entries],
        "entry_body": entry_body,
        "state_changes": state_changes(entry_body),
        "entries": [
            {
                "name": item["name"],
                "anchor": item["anchor"],
                "paths": item["paths"],
                "hops": item["hops"],
            }
            for item in entries[:MAX_ENTRIES]
        ],
        "path_count": len(group),
        "flow": chains[0] if chains else [],
        "chains": chains,
        "sinks": sinks,
        "invariants": related_invariants,
        "failures": related_failures,
        "excerpts": _excerpts_for(chains, sinks, entries, sink_entries, excerpt_fn),
    }


CALL_ORDER_RE = re.compile(r"(?<![\w.])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)\s*\(")
CALL_NOISE = frozenset({"time.Now", "time.Since", "os.Open", "strings.Join", "fmt.Errorf"})


def _clean_source_lines(text: str) -> list[str]:
    lines = []
    for line in str(text).splitlines():
        line = line.split("//", 1)[0]
        line = re.sub(r"\"[^\"\n]*\"|'[^'\n]*'|`[^`\n]*`", "", line)
        lines.append(line)
    return lines


def _calls_in(segment: str, out: list[str], limit: int) -> None:
    for match in CALL_ORDER_RE.finditer(segment):
        name = match.group(1)
        if name in CALL_NOISE or name in out:
            continue
        out.append(name)
        if len(out) >= limit:
            return


STATE_WRITE_RE = re.compile(
    r"(?<![\w.])([A-Za-z_]\w*(?:(?:\.|->)[A-Za-z_]\w*|\[[^\]]+\])+)"
    r"\s*(?<![=!<>:])([+\-*/|&]?=|\+\+|--)"
)
STATE_CALL_RE = re.compile(
    r"\b(append|delete|clear|close|free)\s*\(\s*([A-Za-z_]\w*(?:(?:\.|->)[A-Za-z_]\w*)*)"
)


def state_changes(text: str, *, limit: int = 8) -> list[dict]:
    """Field/container writes observed in one method body, in source order.

    Only dotted/indexed targets count as state: local-variable declarations are not
    state facts, and equality checks are excluded by the operator lookbehind.
    """
    if not text:
        return []
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for line in _clean_source_lines(text):
        for match in STATE_WRITE_RE.finditer(line):
            target, op = match.group(1), match.group(2)
            key = (target, op)
            if key in seen:
                continue
            seen.add(key)
            out.append({"target": target, "operator": op})
            if len(out) >= limit:
                return out
        for match in STATE_CALL_RE.finditer(line):
            target, call = match.group(2), match.group(1)
            key = (target, call)
            if key in seen:
                continue
            seen.add(key)
            out.append({"target": target, "operator": call + "()"})
            if len(out) >= limit:
                return out
    return out


def call_plan(text: str, *, limit: int = 8) -> dict[str, list[str]]:
    """Method-body calls split by control context: main vs conditional/failure.

    Only calls evaluated on the top-level statement path (including an ``if``
    initializer before the branch) are main calls. Calls inside any nested block —
    error handlers such as ``tx.rollback`` or StrictMode-only checks — are collected
    separately and never rendered as linear main-path steps.
    """
    main: list[str] = []
    conditional: list[str] = []
    if not text:
        return {"main": main, "conditional": conditional}
    depth = 0
    base_depth = 0
    inner = False
    control_re = re.compile(r"^(?:if|switch|for|while)\b")
    decl_re = re.compile(r"^(?:pub(?:\([^)]*\))?\s+)?(?:func|fn|def|class|interface|struct)\b")
    for line in _clean_source_lines(text):
        if not line.strip():
            continue
        index = 0
        while index < len(line) and line[index] in " \t}":
            if line[index] == "}":
                depth = max(base_depth - 1 if inner else 0, depth - 1)
            index += 1
        rest = line[index:]
        head = rest.strip()
        if not inner and decl_re.match(head) and "{" in rest:
            depth += rest.count("{") - rest.count("}")
            base_depth = depth
            inner = True
            continue
        top = depth <= base_depth
        if top and control_re.match(head):
            keyword = head.split(None, 1)[0]
            header, _sep, body = rest.partition("{")
            header_calls = header if keyword in ("if", "switch") else ""
            if header_calls:
                _calls_in(header_calls, main, max(1, int(limit)))
            if body:
                _calls_in(body, conditional, max(1, int(limit)))
            depth += rest.count("{") - rest.count("}")
            continue
        target = main if top else conditional
        _calls_in(rest, target, max(1, int(limit)))
        depth += rest.count("{") - rest.count("}")
    return {"main": main, "conditional": conditional}


def call_order(text: str, *, limit: int = 8) -> list[str]:
    """Backward-compatible main-path call order (conditional branches excluded)."""
    return call_plan(text, limit=limit)["main"]


def build_mechanisms(
    paths: list[dict],
    invariants: list[dict] | None = None,
    failures: list[dict] | None = None,
    *,
    limit: int = MAX_DOSSIERS,
    excerpt_fn: Callable[[str, str], str] | None = None,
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
        if (item := _dossier_for_group(group, invariants, failures, excerpt_fn))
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
            f"`{step['call']}`（{step['anchor']}）"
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
        plan = call_plan(str(item.get("entry_body") or ""), limit=6)
        if plan["main"]:
            bits.append("可证主干调用：" + "→".join(f"`{name}`" for name in plan["main"]))
        if plan["conditional"]:
            bits.append("条件/失败分支调用：" + "、".join(f"`{name}`" for name in plan["conditional"]))
        changes = item.get("state_changes") or []
        if changes:
            shown = "、".join(f"`{row['target']}` {row['operator']}" for row in changes[:4])
            bits.append(f"字段/状态写入：{shown}")
        if sinks:
            bits.append(f"落点：{sinks}")
        if item.get("invariants"):
            example = item["invariants"][0]
            bits.append(f"不变量 `{example['anchor']}`：{_compact(example.get('text'), 60)}")
        if item.get("failures"):
            example = item["failures"][0]
            bits.append(
                f"失败入口 `{example['anchor']}`："
                f"{_compact(example.get('reason') or example.get('type'), 50)}"
            )
        parts.append("；".join(bits))
    return " || ".join(parts)


def _compact(value: object, limit: int) -> str:
    from lib import _mdutil

    return _mdutil.clip_complete(value, limit)
