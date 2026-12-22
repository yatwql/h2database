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


def _scan_path_demand(packages, unit_names, method_owner_candidates, file_units, file_spans, owner_entries, unit_methods) -> None:
    for pkg, info in packages.items():
        if not isinstance(info, dict):
            continue
        names = unit_names.get(pkg, set())
        for row in info.get("paths") or []:
            if not isinstance(row, dict) or row.get("broken_at"):
                continue
            fields = [
                ("entry", "entry_rel", "entry_line"),
                ("sink", "sink_rel", "sink_line"),
            ]
            for field, rel_field, line_field in fields:
                symbol = str(row.get(field) or "").strip()
                if not symbol:
                    continue
                short = symbol.rsplit(".", 1)[-1]
                head = symbol.split(".", 1)[0] if "." in symbol else ""
                owner = head if head in names else ""
                if not owner:
                    candidates = method_owner_candidates.get((pkg, short)) or set()
                    if len(candidates) == 1:
                        owner = next(iter(candidates))
                    else:
                        base = os.path.basename(str(row.get(rel_field) or "").replace("\\", "/"))
                        file_candidates = file_units.get((pkg, base)) or set()
                        if len(file_candidates) == 1:
                            owner = next(iter(file_candidates))
                        else:
                            try:
                                lineno = int(row.get(line_field) or 0)
                            except (TypeError, ValueError):
                                lineno = 0
                            spans = file_spans.get((pkg, base)) or []
                            matched = [
                                name
                                for name, start, span in spans
                                if lineno > 0
                                and start > 0
                                and start <= lineno < start + max(1, span)
                            ]
                            if len(matched) == 1:
                                owner = matched[0]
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



def core_method_demand(packages: dict) -> list[str]:
    """Core mechanism methods a chapter is expected to explain, one+ per core type."""
    unit_methods: dict[tuple[str, str], dict[str, int]] = {}
    method_owner_candidates: dict[tuple[str, str], set[str]] = {}
    file_units: dict[tuple[str, str], set[str]] = {}
    file_spans: dict[tuple[str, str], list[tuple[str, int, int]]] = {}
    owner_entries: dict[tuple[str, str], list[str]] = {}
    unit_names: dict[str, set[str]] = {}
    unit_meta: dict[tuple[str, str], dict] = {}
    for pkg, info in packages.items():
        if not isinstance(info, dict):
            continue
        names = unit_names.setdefault(pkg, set())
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
                file_units.setdefault((pkg, base), set()).add(name)
                try:
                    start = int(unit.get("line") or 0)
                    span = int(unit.get("lines") or 0)
                except (TypeError, ValueError):
                    start, span = 0, 0
                file_spans.setdefault((pkg, base), []).append((name, start, span))
            bucket = unit_methods.setdefault((pkg, name), {})
            apis = [str(item) for item in (unit.get("api") or [])]
            raw_lines = unit.get("api_lines")
            if isinstance(raw_lines, dict):
                apis.extend(str(item) for item in raw_lines)
            raw_methods = unit.get("method_lines")
            if isinstance(raw_methods, dict):
                apis.extend(str(item) for item in raw_methods)
            if kind in ("function", "func", "fn") and is_core_mechanism(name):
                apis.append(name)
            unique_apis: list[str] = []
            for api in apis:
                short = api.rsplit(".", 1)[-1]
                if short and short not in unique_apis:
                    unique_apis.append(short)
            unit_meta[(pkg, name)] = {"apis": unique_apis, "kind": kind}
            for short in unique_apis:
                method_owner_candidates.setdefault((pkg, short), set()).add(name)
                if is_core_mechanism(short):
                    bucket[short] = bucket.get(short, 0) + 1
    _scan_path_demand(packages, unit_names, method_owner_candidates, file_units, file_spans, owner_entries, unit_methods)
    return _select_required_methods(unit_meta, owner_entries, unit_methods)


def mechanism_depth(text: str, required: list[str]) -> tuple[int, int, list[str]]:
    """Core method names present in prose with a state/branch action for that step."""
    if not required:
        return 0, 0, []
    prose: list[str] = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not stripped or stripped.startswith(("|", "#", "<!--")):
            continue
        prose.append(stripped)
    covered: list[str] = []
    for method in required:
        pattern = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(method)}(?![A-Za-z0-9_])")
        for line in prose:
            if pattern.search(line) and any(cue in line for cue in MECHANISM_ACTION_CUES):
                covered.append(method)
                break
    return len(covered), len(required), covered
