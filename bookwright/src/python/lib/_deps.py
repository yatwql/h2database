#!/usr/bin/env python3
"""Generic dependency-target resolution shared by ingest and audit layers."""

from __future__ import annotations


def normalized_path(value: object) -> str:
    return str(value or "").replace("\\", "/").strip("/")


def name_matches(target: str, candidate: str) -> bool:
    if not target or not candidate:
        return False
    if target == candidate:
        return True
    return any(
        target.endswith(separator + candidate) or candidate.endswith(separator + target)
        for separator in ("/", ".")
    )


def resolve_dependency(target: str, packages: dict, exclude: str = "") -> tuple[str, bool]:
    """Resolve an import path to a project package, using path/prefix/suffix matches.

    Go imports name the full module path (`github.com/acme/bolt`), while the package
    key is the directory relative to the analysed root (`bolt` or `cmd/bolt`). Matching
    both the package name and its declared path by path segments resolves that without
    hard-coding a module prefix; the longest matching package key wins so
    `.../cmd/bolt` prefers `cmd/bolt` over `bolt`. `exclude` is the importing package:
    a short external name (`python`, `widget`) must not suffix-match the package itself.
    """
    raw = str(target or "")
    if raw in packages:
        return raw, True
    target_norm = normalized_path(raw)
    if target_norm in packages:
        return target_norm, True
    scored: list[tuple[tuple[bool, int, int], str]] = []
    for raw_name, info in packages.items():
        name = str(raw_name)
        if exclude and name == exclude:
            continue
        candidates = [name]
        path = normalized_path((info or {}).get("path") if isinstance(info, dict) else "")
        if path and path != "." and path not in candidates:
            candidates.append(path)
        for candidate in candidates:
            normalized = normalized_path(candidate)
            if not name_matches(target_norm, normalized):
                continue
            scored.append(
                (
                    (
                        normalized == target_norm,
                        len(normalized),
                        1 if normalized == name else 0,
                    ),
                    name,
                )
            )
            break
    if not scored:
        return raw, False
    scored.sort(key=lambda row: row[0], reverse=True)
    return scored[0][1], True


