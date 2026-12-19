#!/usr/bin/env python3
"""Grouping and packing helpers for chapter planning.

Connected-component clustering, balanced packing and thin/non-substantive bucket
merging are pure list/weight operations over the package inventory; they live here so
`chapter_plan` stays within the reviewable module size while the planner keeps one
entry point.
"""

from __future__ import annotations

import os
import re

from ingest import source_model

MIN_THIN_PACKAGE_LINES = 40


def _union_groups(names: list[str], edges: list[tuple[str, str]]) -> list[list[str]]:
    """Connected components over the names, preserving the input order inside each."""
    parent = {name: name for name in names}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        if a in parent and b in parent:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
    buckets: dict[str, list[str]] = {}
    for name in names:
        buckets.setdefault(find(name), []).append(name)
    return list(buckets.values())


def _pack_groups(
    groups: list[list[str]],
    weights: dict[str, int],
    limit: int,
    order: dict[str, float] | None = None,
) -> list[list[str]]:
    """Keep related groups together while balancing chapter sizes into `limit` buckets."""
    order = order or {}
    ordered = sorted(
        groups,
        key=lambda g: (
            -max((order.get(n, 0.0) for n in g), default=0.0),
            -sum(weights.get(n, 0) for n in g),
            g,
        ),
    )
    count = max(1, min(limit, len(ordered)))
    buckets: list[list[str]] = [[] for _ in range(count)]
    totals = [0] * count
    for group in ordered:
        target = min(range(count), key=lambda i: (totals[i], len(buckets[i])))
        buckets[target].extend(group)
        totals[target] += sum(weights.get(n, 0) for n in group)
    buckets = [bucket for bucket in buckets if bucket]
    buckets.sort(
        key=lambda b: (
            -max((order.get(n, 0.0) for n in b), default=0.0),
            -sum(weights.get(n, 0) for n in b),
            b[0],
        )
    )
    return buckets


def _merge_tiny_buckets(buckets: list[list[str]], weights: dict[str, int]) -> list[list[str]]:
    """Fold a bucket below 5% of the package's unit lines into its lightest neighbour.

    A separate-file constant would otherwise get its own chapter whenever packing
    finds enough clusters to fill every slot.
    """
    total = sum(weights.values())
    if not total:
        return buckets
    floor = total * 0.05
    merged = [list(bucket) for bucket in buckets]
    while len(merged) > 1:
        sizes = [sum(weights.get(name, 0) for name in bucket) for bucket in merged]
        tiny = [index for index, size in enumerate(sizes) if size < floor]
        if not tiny:
            break
        small = min(tiny, key=lambda index: (sizes[index], index))
        target = min(
            (index for index in range(len(merged)) if index != small),
            key=lambda index: (sizes[index], index),
        )
        merged[target].extend(merged[small])
        del merged[small]
    return merged


def _merge_nonsubstantive_buckets(
    buckets: list[list[str]], by_name: dict[str, dict], weights: dict[str, int]
) -> list[list[str]]:
    """Fold a constant-only bucket into a neighbour so data never titles a chapter."""
    merged = [list(bucket) for bucket in buckets]

    def substantive(bucket: list[str]) -> bool:
        return any(
            not name.startswith("file:")
            and name in by_name
            and source_model.is_substantive_unit(by_name[name])
            for name in bucket
        )

    while len(merged) > 1:
        index = next((i for i, bucket in enumerate(merged) if not substantive(bucket)), None)
        if index is None:
            break
        sizes = [sum(weights.get(name, 0) for name in bucket) for bucket in merged]
        target = min(
            (i for i in range(len(merged)) if i != index),
            key=lambda i: (sizes[i], i),
        )
        merged[target].extend(merged[index])
        del merged[index]
    return merged



def _split_oversized_groups(
    groups: list[list[str]], limit: int, weights: dict[str, int] | None = None
) -> list[list[str]]:
    """Break an oversized component into singletons so packing can balance chapters.

    A star dependency graph (every package depends on one core package) connects
    everything into one component; packing that single group can only yield one
    chapter no matter how many packages it holds. A component that is merely large
    relative to one chapter's share of the book is split for the same reason: keeping
    it atomic leaves one over-long chapter next to many thin ones. Small books keep
    their tightly related components together.
    """
    weights = weights or {}
    total = sum(weights.values())
    average = (total / limit) if limit > 0 and total > 0 else 0.0
    split: list[list[str]] = []
    for group in groups:
        weight = sum(weights.get(name, 0) for name in group)
        heavy = limit >= 6 and len(group) > 1 and average > 0 and weight > average * 2
        if len(group) > limit or heavy:
            split.extend([name] for name in group)
        else:
            split.append(group)
    return split


def _merge_thin_package_buckets(
    buckets: list[list[str]], weights: dict[str, int], min_lines: int = MIN_THIN_PACKAGE_LINES
) -> list[list[str]]:
    """Fold a tiny package bucket into its lightest neighbour in a multi-chapter book.

    A wrapper package with a handful of lines would otherwise become its own thin
    chapter while a large component absorbs the rest of the book. Tiny buckets are
    merged only once the plan has at least four chapters; a two-package book keeps
    the established one-chapter-per-package mapping.
    """
    if len(buckets) < 4:
        return buckets
    merged = [list(bucket) for bucket in buckets]
    total = sum(weights.values())
    if not total:
        return merged
    floor = float(min_lines)
    while len(merged) > 1:
        sizes = [sum(weights.get(name, 0) for name in bucket) for bucket in merged]
        tiny = [index for index, size in enumerate(sizes) if size < floor]
        if not tiny:
            break
        small = min(tiny, key=lambda index: (sizes[index], index))
        target = min(
            (index for index in range(len(merged)) if index != small),
            key=lambda index: (sizes[index], index),
        )
        merged[target].extend(merged[small])
        del merged[small]
    return merged


def _entity_tokens(text: object) -> set[str]:
    """Lower-case alpha tokens, splitting camelCase so `BucketStats` -> bucket/stats."""
    raw = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(text or ""))
    return {
        token.lower()
        for token in re.findall(r"[A-Za-z]{3,}", raw)
        if token.lower() not in _TOKEN_STOPWORDS
    }


_TOKEN_STOPWORDS = frozenset(
    {
        "the", "and", "for", "from", "that", "this", "with", "into", "about", "are",
        "all", "any", "one", "two", "per", "only", "when", "will", "must", "more",
        "than", "then", "also", "used", "returns", "represents", "inside", "over",
        "given", "between", "through", "each", "other", "after", "before", "value",
        "values", "file", "files", "data", "type", "types", "list", "new", "make",
        "string", "byte", "bytes", "error", "errors", "info", "options", "stats",
        "default", "open", "close", "read", "write", "run", "get", "set", "add",
    }
)


def _mechanism_units(group: list[str], by_name: dict[str, dict]) -> list[dict]:
    return [by_name[name] for name in group if name in by_name and not name.startswith("file:")]


def _group_stems(units: list[dict]) -> set[str]:
    stems = set()
    for unit in units:
        rel = str(unit.get("file") or unit.get("rel") or "").replace("\\", "/")
        if not rel:
            continue
        base = os.path.basename(rel)
        stem = re.sub(r"\.[^.]+$", "", base).lower()
        # A numbered stem (`unit0`, `c3`) is a distinct mechanism key; matching only its
        # alphabetic prefix would collapse every numbered file into one community.
        if re.search(r"\d", stem):
            stems.add(stem)
            continue
        tokens = re.findall(r"[a-z]{3,}", stem)
        if tokens:
            stems.add(tokens[-1])
    return stems


def _group_blob(units: list[dict]) -> str:
    return " ".join(
        f"{unit.get('name') or ''} {unit.get('summary') or ''}" for unit in units
    ).lower()


def _group_name_tokens(units: list[dict]) -> set[str]:
    return {
        token for unit in units for token in _entity_tokens(unit.get("name") or "")
    }


def _stem_mentions(units: list[dict], other_blob: str) -> int:
    count = 0
    for stem in _group_stems(units):
        if re.search(r"(?<![a-z0-9])" + re.escape(stem) + r"(?![a-z0-9])", other_blob):
            count += 1
    return count


def _mechanism_score(
    a_units: list[dict],
    b_units: list[dict],
    call_edges: set[tuple[str, str]],
    common_tokens: set[str] | None = None,
) -> float:
    """Affinity between two unit groups from mechanism mentions, names and call edges."""
    a_blob, b_blob = _group_blob(a_units), _group_blob(b_units)
    a_mentions = _stem_mentions(b_units, a_blob)
    b_mentions = _stem_mentions(a_units, b_blob)
    score = 2.0 * (a_mentions + b_mentions)
    shared_names = _group_name_tokens(a_units) & _group_name_tokens(b_units)
    if common_tokens:
        shared_names -= common_tokens
    score += 1.0 * len(shared_names)
    a_set = {str(unit.get("name") or "") for unit in a_units}
    b_set = {str(unit.get("name") or "") for unit in b_units}
    calls = sum(
        1
        for entry, sink in call_edges
        if (entry in a_set and sink in b_set) or (entry in b_set and sink in a_set)
    )
    score += min(calls, 6) * 0.25
    return score


def _common_name_tokens(pool: list[list[str]], by_name: dict[str, dict]) -> set[str]:
    """Name tokens so common across groups they do not identify a mechanism."""
    counts: dict[str, int] = {}
    for group in pool:
        tokens = _group_name_tokens(_mechanism_units(group, by_name))
        for token in tokens:
            counts[token] = counts.get(token, 0) + 1
    threshold = max(3, (len(pool) + 1) // 2)
    return {token for token, count in counts.items() if count >= threshold}


def _fold_data_groups(
    pool: list[list[str]],
    by_name: dict[str, dict],
    call_edges: set[tuple[str, str]],
    common: set[str],
) -> None:
    """Fold constant-only groups (error tables, option defaults) into related groups."""
    while len(pool) > 1:
        data_index = next(
            (
                index
                for index, group in enumerate(pool)
                if not any(
                    source_model.is_substantive_unit(unit)
                    for unit in _mechanism_units(group, by_name)
                )
            ),
            None,
        )
        if data_index is None:
            return
        data_units = _mechanism_units(pool[data_index], by_name)
        best = max(
            (index for index in range(len(pool)) if index != data_index),
            key=lambda index: (
                _mechanism_score(
                    data_units, _mechanism_units(pool[index], by_name), call_edges, common
                ),
                -abs(
                    sum(int(u.get("lines") or 0) for u in data_units)
                    - sum(
                        int(u.get("lines") or 0)
                        for u in _mechanism_units(pool[index], by_name)
                    )
                ),
                -index,
            ),
        )
        pool[best].extend(pool[data_index])
        del pool[data_index]


def _merge_mutual_groups(
    pool: list[list[str]],
    by_name: dict[str, dict],
    call_edges: set[tuple[str, str]],
    common: set[str],
) -> None:
    """Merge mutually-referencing mechanism files (for example page + node)."""
    while len(pool) > 1:
        best_pair: tuple[float, int, int] | None = None
        for i in range(len(pool)):
            a_units = _mechanism_units(pool[i], by_name)
            for j in range(i + 1, len(pool)):
                b_units = _mechanism_units(pool[j], by_name)
                a_blob, b_blob = _group_blob(a_units), _group_blob(b_units)
                if not _stem_mentions(b_units, a_blob) or not _stem_mentions(
                    a_units, b_blob
                ):
                    continue
                score = _mechanism_score(a_units, b_units, call_edges, common)
                if score >= 4.0 and (best_pair is None or score > best_pair[0]):
                    best_pair = (score, i, j)
        if best_pair is None:
            return
        _, i, j = best_pair
        pool[i].extend(pool[j])
        del pool[j]


def _fold_small_groups(
    pool: list[list[str]],
    limit: int,
    by_name: dict[str, dict],
    call_edges: set[tuple[str, str]],
    common: set[str],
) -> None:
    """Fold the smallest group into its most related neighbour while affinity exists."""
    while len(pool) > limit:
        group_weights = [
            sum(int(unit.get("lines") or 0) for unit in _mechanism_units(group, by_name))
            for group in pool
        ]
        small = min(range(len(pool)), key=lambda index: (group_weights[index], pool[index]))
        small_units = _mechanism_units(pool[small], by_name)
        scored = [
            (
                _mechanism_score(
                    small_units, _mechanism_units(pool[index], by_name), call_edges, common
                ),
                -group_weights[index],
                -index,
                index,
            )
            for index in range(len(pool))
            if index != small
        ]
        best_score, _neg_weight, _neg_index, target = max(scored)
        if best_score <= 0:
            return
        pool[target].extend(pool[small])
        del pool[small]


def _mechanism_communities(
    groups: list[list[str]],
    by_name: dict[str, dict],
    classes: list[dict],
    info: dict,
    limit: int,
    edges: list[tuple[str, str]],
) -> list[list[str]]:
    """Merge file/unit groups into at most `limit` mechanism communities."""
    pool = [list(group) for group in groups if _mechanism_units(group, by_name)]
    if len(pool) <= 1:
        return pool
    call_edges = {(str(a), str(b)) for a, b in edges}
    common = _common_name_tokens(pool, by_name)
    _fold_data_groups(pool, by_name, call_edges, common)
    _merge_mutual_groups(pool, by_name, call_edges, common)
    _fold_small_groups(pool, limit, by_name, call_edges, common)
    if len(pool) > limit:
        weights: dict[str, int] = {}
        order: dict[str, float] = {}
        by_unit = {c["name"]: c for c in classes}
        for group in pool:
            for name in group:
                unit = by_unit.get(name) or {}
                weights[name] = int(unit.get("lines") or 0)
                order[name] = float(unit.get("importance") or 0.0)
        return _pack_groups(pool, weights, limit, order)
    return pool
