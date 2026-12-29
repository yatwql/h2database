"""Core mechanism method demand and prose depth checks."""

from __future__ import annotations

import os
import re

CORE_MECHANISM_VERBS = frozenset(
    "abort acquire allocate append begin check close commit compact copy delete evict first flush free get grow init insert last lock merge next open pop prev push put read rebalance reclaim rehash reindex release reload remove reset resize rollback seek spill split sync unlock validate write".split()
)
MECHANISM_ACTION_CUES = tuple(
    "状态 写入 置为 改为 清空 追加 释放 分配 回收 回滚 失败 返回 条件 分支 否则 循环 遍历 读取 更新 复制 切换 持久化 校验 同步 刷新 分裂 合并 溢出 重平衡 刷盘 代价 落点".split()
)
MECHANISM_WORD_RE = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z]|$)|[0-9]+")


def mechanism_name_parts(symbol: str) -> set[str]:
    short = str(symbol or "").rsplit(".", 1)[-1]
    parts = {part.lower() for part in MECHANISM_WORD_RE.findall(short)}
    parts.update(part for part in re.split(r"[^A-Za-z0-9]+", short.lower()) if part)
    return parts


def is_core_mechanism(symbol: str) -> bool:
    return bool(mechanism_name_parts(symbol) & CORE_MECHANISM_VERBS)


def _path_owner(
    pkg: str,
    row: dict,
    names: set[str],
    short: str,
    method_owner_candidates: dict,
    file_units: dict,
    file_spans: dict,
) -> str:
    head = str(row.get("entry") or row.get("sink") or "").strip().split(".", 1)[0]
    if head in names:
        return head
    candidates = method_owner_candidates.get((pkg, short)) or set()
    if len(candidates) == 1:
        return next(iter(candidates))
    rel_field = (
        "entry_rel" if row.get("entry") == row.get("entry") and row.get("entry") else "sink_rel"
    )
    line_field = "entry_line" if row.get("entry") else "sink_line"
    base = os.path.basename(str(row.get(rel_field) or "").replace("\\", "/"))
    file_candidates = file_units.get((pkg, base)) or set()
    if len(file_candidates) == 1:
        return next(iter(file_candidates))
    try:
        lineno = int(row.get(line_field) or 0)
    except (TypeError, ValueError):
        lineno = 0
    spans = file_spans.get((pkg, base)) or []
    matched = [
        name
        for name, start, span in spans
        if lineno > 0 and start > 0 and start <= lineno < start + max(1, span)
    ]
    return matched[0] if len(matched) == 1 else ""


def _scan_path_demand(
    packages,
    unit_names,
    method_owner_candidates,
    file_units,
    file_spans,
    owner_entries,
    unit_methods,
) -> None:
    for pkg, info in packages.items():
        if not isinstance(info, dict):
            continue
        names = unit_names.get(pkg, set())
        for row in info.get("paths") or []:
            if not isinstance(row, dict) or row.get("broken_at"):
                continue
            for field, rel_field, line_field in (
                ("entry", "entry_rel", "entry_line"),
                ("sink", "sink_rel", "sink_line"),
            ):
                symbol = str(row.get(field) or "").strip()
                if not symbol:
                    continue
                short = symbol.rsplit(".", 1)[-1]
                head = symbol.split(".", 1)[0] if "." in symbol else ""
                owner = (
                    head
                    if head in names
                    else _path_owner(
                        pkg,
                        {
                            **row,
                            field: symbol,
                            rel_field: row.get(rel_field),
                            line_field: row.get(line_field),
                        },
                        names,
                        short,
                        method_owner_candidates,
                        file_units,
                        file_spans,
                    )
                )
                if not owner or owner not in names:
                    continue
                if field == "entry" and short:
                    entries = owner_entries.setdefault((pkg, owner), [])
                    if short not in entries:
                        entries.append(short)
                if is_core_mechanism(short):
                    bucket = unit_methods.setdefault((pkg, owner), {})
                    bucket[short] = bucket.get(short, 0) + 1


def _select_required_methods(unit_meta, owner_entries, unit_methods) -> list[str]:
    for (pkg, owner), meta in unit_meta.items():
        if unit_methods.get((pkg, owner)):
            continue
        fallback = next(iter(owner_entries.get((pkg, owner)) or []), "")
        if not fallback:
            apis = meta.get("apis") or []
            fallback = (
                apis[0]
                if apis
                else (owner if meta.get("kind") in ("function", "func", "fn") else "")
            )
        if fallback:
            unit_methods.setdefault((pkg, owner), {})[fallback] = 1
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

    def rank(method: str, count: int) -> tuple[int, int, str]:
        parts = mechanism_name_parts(method)
        weight = 3 if parts & strong else 2
        return (-weight, -count, method)

    ranked_groups: list[list[str]] = []
    for _key, methods in sorted(unit_methods.items()):
        ranked = sorted(methods, key=lambda name: rank(name, methods[name]))
        if ranked:
            ranked_groups.append(ranked)
    required: list[str] = []
    depth = 0
    while len(required) < 10 and any(depth < len(group) for group in ranked_groups):
        for group in ranked_groups:
            if depth < len(group) and group[depth] not in required:
                required.append(group[depth])
                if len(required) >= 10:
                    break
        depth += 1
    return required[:10]


def _collect_demand_units(packages: dict, state: dict) -> None:
    for pkg, info in packages.items():
        if not isinstance(info, dict):
            continue
        names = state["unit_names"].setdefault(pkg, set())
        for unit in info.get("key_classes") or info.get("classes") or []:
            if not isinstance(unit, dict) or not unit.get("name"):
                continue
            name = str(unit["name"])
            names.add(name)
            kind = str(unit.get("kind") or "").lower()
            if kind in ("const", "constant", "var", "variable"):
                continue
            rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
            if rel:
                base = os.path.basename(rel)
                state["file_units"].setdefault((pkg, base), set()).add(name)
                try:
                    start = int(unit.get("line") or 0)
                    span = int(unit.get("lines") or 0)
                except (TypeError, ValueError):
                    start, span = 0, 0
                state["file_spans"].setdefault((pkg, base), []).append((name, start, span))
            bucket = state["unit_methods"].setdefault((pkg, name), {})
            apis = [str(item) for item in (unit.get("api") or [])]
            for key in ("api_lines", "method_lines"):
                raw = unit.get(key)
                if isinstance(raw, dict):
                    apis.extend(str(item) for item in raw)
            if kind in ("function", "func", "fn") and is_core_mechanism(name):
                apis.append(name)
            unique_apis: list[str] = []
            for api in apis:
                short = api.rsplit(".", 1)[-1]
                if short and short not in unique_apis:
                    unique_apis.append(short)
            state["unit_meta"][(pkg, name)] = {"apis": unique_apis, "kind": kind}
            for short in unique_apis:
                state["method_owner_candidates"].setdefault((pkg, short), set()).add(name)
                if is_core_mechanism(short):
                    bucket[short] = bucket.get(short, 0) + 1


def core_method_demand(packages: dict) -> list[str]:
    """Core mechanism methods a chapter is expected to explain, one+ per core type."""
    state = {
        "unit_methods": {},
        "method_owner_candidates": {},
        "file_units": {},
        "file_spans": {},
        "owner_entries": {},
        "unit_names": {},
        "unit_meta": {},
    }
    _collect_demand_units(packages, state)
    unit_methods = state["unit_methods"]
    method_owner_candidates = state["method_owner_candidates"]
    file_units = state["file_units"]
    file_spans = state["file_spans"]
    owner_entries = state["owner_entries"]
    unit_names = state["unit_names"]
    unit_meta = state["unit_meta"]
    _scan_path_demand(
        packages,
        unit_names,
        method_owner_candidates,
        file_units,
        file_spans,
        owner_entries,
        unit_methods,
    )
    return _select_required_methods(unit_meta, owner_entries, unit_methods)


CONCRETE_STATE_RE = re.compile(
    r"(?<![=!<>])=(?!=)|\+\+|--|\+=|-=|"
    r"(?:状态变化|状态写入|写入|置为|清空|累加|追加|记录为|设为)\s*`?[A-Za-z_][A-Za-z0-9_.\[\]]*"
)
CONCRETE_BRANCH_RE = re.compile(
    r"条件\s*`[^`]+`|成立时(?:调用|执行)|失败返回|失败分支|panic\s*\(|err\s*!=\s*nil"
)
CONCRETE_STEP_RE = re.compile(r"步骤\s*\d+|第\s*\d+\s*步|主干上|依次|随后|然后|再写|→")
NO_MAIN_RE = re.compile(r"无主干调用|无主干|不发起主干调用")


def prose_paragraphs(text: str) -> list[str]:
    """Reader-facing prose blocks, with fences, tables and structural lines removed."""
    paras: list[str] = []
    buf: list[str] = []
    in_fence = False

    def flush() -> None:
        if buf:
            paras.append(" ".join(buf))
            buf.clear()

    for raw in str(text or "").splitlines():
        stripped = raw.strip()
        if stripped.startswith("```"):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not stripped or stripped.startswith(("#", "|", "<!--")):
            flush()
            continue
        buf.append(stripped)
    flush()
    return paras


def _method_paragraphs(paragraphs: list[str], method: str) -> list[str]:
    pattern = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(method)}(?![A-Za-z0-9_])")
    return [para for para in paragraphs if pattern.search(para)]


def _paragraph_dims(para: str) -> dict[str, bool]:
    return {
        "state": bool(CONCRETE_STATE_RE.search(para)),
        "branch": bool(CONCRETE_BRANCH_RE.search(para)),
        "step": bool(CONCRETE_STEP_RE.search(para)),
    }


def mechanism_depth_details(text: str, required: list[str]) -> dict:
    """Per-method concrete state-change, branch and ordered-step evidence in prose."""
    paragraphs = prose_paragraphs(text)
    covered: list[str] = []
    missing: list[str] = []
    state_methods: list[str] = []
    branch_methods: list[str] = []
    step_methods: list[str] = []
    for method in required:
        hits = _method_paragraphs(paragraphs, method)
        dims = {"state": False, "branch": False, "step": False}
        no_main = False
        for para in hits:
            found = _paragraph_dims(para)
            for key in dims:
                dims[key] = dims[key] or found[key]
            no_main = no_main or bool(NO_MAIN_RE.search(para))
        if dims["state"]:
            state_methods.append(method)
        if dims["branch"]:
            branch_methods.append(method)
        if dims["step"]:
            step_methods.append(method)
        # A method with a top-level main call needs two concrete dimensions; one that
        # has no main call (accessors, pure state helpers, loop-only walkers) is
        # explained by any one concrete dimension.
        explained = sum(1 for value in dims.values() if value) >= 2 or (
            no_main and any(dims.values())
        )
        (covered if explained else missing).append(method)
    return {
        "covered": covered,
        "missing": missing,
        "state": state_methods,
        "branch": branch_methods,
        "step": step_methods,
        "total": len(required),
    }


def mechanism_entry_coverage(text: str, entries: list[str]) -> tuple[int, int]:
    """(covered, total): key mechanism entries explained with a concrete state/branch/step."""
    if not entries:
        return 0, 0
    paragraphs = prose_paragraphs(text)
    covered = 0
    for entry in entries:
        hits = _method_paragraphs(paragraphs, entry)
        if any(any(_paragraph_dims(para).values()) for para in hits):
            covered += 1
    return covered, len(entries)


def mechanism_depth(text: str, required: list[str]) -> tuple[int, int, list[str]]:
    """Core method names that have concrete state/branch/order evidence in prose."""
    if not required:
        return 0, 0, []
    details = mechanism_depth_details(text, required)
    return len(details["covered"]), details["total"], details["covered"]
