#!/usr/bin/env python3
"""Evidence collection helpers for design sections.

Paths, facts and dependency edges the chapter evidence context reads from the
inventory, with test/auxiliary filtering, path-scope selection and anchor normalisation
shared by the design narrative builders.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from ingest import source_model
from ingest.design_fallbacks import _int
from lib import _excerpt


def _norm_rel(value: object) -> str:
    return str(value or "").replace("\\", "/")


def _is_test_rel(rel: object) -> bool:
    path = _norm_rel(rel)
    if not path:
        return False
    return source_model.is_test_unit({"file": os.path.basename(path), "rel": path})


def _anchor(rel: object, line: object) -> str:
    path = _norm_rel(rel)
    lineno = _int(line)
    if not path:
        return ""
    return f"{path}:{lineno}" if lineno > 0 else path


def _fact_anchor(row: Mapping) -> str:
    return _anchor(row.get("rel"), row.get("line")) or "无源码坐标"


def _path_in_files(rel: object, files: set[str] | None) -> bool:
    if files is None:
        return True
    path = _norm_rel(rel)
    return bool(path) and (path in files or os.path.basename(path) in files)


def _evidence_path_steps(raw: Mapping) -> list[dict]:
    steps: list[dict] = []
    for item in raw.get("steps") or []:
        if isinstance(item, Mapping) and str(item.get("call") or "").strip():
            call = str(item.get("call") or "").strip()
            declaration = str(item.get("declaration_anchor") or "").strip() or _anchor(
                item.get("decl_rel"), item.get("decl_line")
            )
            row = {"call": call, "anchor": _anchor(item.get("rel"), item.get("line"))}
            if declaration:
                row["declaration_anchor"] = declaration
            steps.append(row)
    return steps


def _evidence_path_record(pkg: str, raw: Mapping) -> tuple[tuple, dict] | None:
    entry = str(raw.get("entry") or "").strip()
    sink = str(raw.get("sink") or "").strip()
    if not entry or not sink:
        return None
    entry_anchor = _anchor(raw.get("entry_rel"), raw.get("entry_line")) or "无源码坐标"
    sink_anchor = _anchor(raw.get("sink_rel"), raw.get("sink_line")) or "无源码坐标"
    steps = _evidence_path_steps(raw)
    hops = max(0, _int(raw.get("hops")))
    key = (
        pkg,
        entry,
        entry_anchor,
        sink,
        sink_anchor,
        hops,
        tuple((s["call"], s["anchor"], s.get("declaration_anchor", "")) for s in steps),
    )
    row = {
        "package": pkg,
        "entry": entry,
        "entry_rel": raw.get("entry_rel"),
        "entry_anchor": entry_anchor,
        "sink": sink,
        "sink_rel": raw.get("sink_rel"),
        "sink_anchor": sink_anchor,
        "hops": hops,
        "steps": steps,
    }
    return key, row


def _evidence_paths(
    pkgs_sorted: list, limit: int, selected_files: set[str] | None = None
) -> list[dict]:
    rows: list[dict] = []
    seen: set[tuple] = set()
    for pkg, info in pkgs_sorted:
        for raw in info.get("paths") or []:
            if not isinstance(raw, dict):
                continue
            if _is_test_rel(raw.get("entry_rel")) or _is_test_rel(raw.get("sink_rel")):
                continue
            if str(raw.get("broken_at") or "").strip():
                continue
            if selected_files is not None and not (
                _path_in_files(raw.get("entry_rel"), selected_files)
                or _path_in_files(raw.get("sink_rel"), selected_files)
            ):
                continue
            record = _evidence_path_record(pkg, raw)
            if record is None:
                continue
            key, row = record
            if key in seen:
                continue
            seen.add(key)
            rows.append(row)
    rows.sort(
        key=lambda row: (
            -row["hops"],
            row["entry"],
            row["sink"],
            row["entry_anchor"],
            row["sink_anchor"],
            row["package"],
        )
    )
    return rows[: max(0, int(limit))]


def _package_for_anchor(pkgs_sorted: list, anchor: object) -> dict | None:
    rel = _norm_rel(str(anchor or "").rpartition(":")[0]).rsplit("/", 1)[-1]
    if not rel:
        return None
    for _pkg, info in pkgs_sorted:
        if not isinstance(info, Mapping):
            continue
        file_lines = info.get("file_lines")
        if isinstance(file_lines, Mapping) and any(
            _norm_rel(path).rsplit("/", 1)[-1] == rel for path in file_lines
        ):
            return dict(info)
        for cls in info.get("key_classes") or []:
            if (
                isinstance(cls, Mapping)
                and _norm_rel(cls.get("rel") or cls.get("file")).rsplit("/", 1)[-1] == rel
            ):
                return dict(info)
    return None


def _source_notes(
    pkgs_sorted: list,
    targets: list[dict],
    selected_files: set[str] | None = None,
    limit: int = 24,
) -> list[dict]:
    """Callee analyses from other package files named by the chapter's mechanisms.

    A mechanism in one selected file often explains itself through a helper in a
    sibling file (a meta page writer, a validation helper). The helper's body and
    analysis travel with the evidence so prose can state why the order and the
    concurrency contract hold without inventing a reason.
    """
    from ingest import mechanism_dossier, outline_targets  # noqa: PLC0415

    calls: list[tuple[dict, str]] = []
    seen_calls: set[tuple[str, str]] = set()
    for target in targets:
        if not isinstance(target, Mapping):
            continue
        info = _package_for_anchor(pkgs_sorted, target.get("entry_anchor") or target.get("anchor"))
        if info is None:
            continue
        analysis = target.get("body_analysis")
        if not isinstance(analysis, Mapping):
            continue
        for row in [*(analysis.get("main") or []), *(analysis.get("conditional") or [])]:
            if not isinstance(row, Mapping) or row.get("argument"):
                continue
            call = str(row.get("call") or "")
            if not call or "." not in call:
                continue
            key = (str(target.get("entry_anchor") or ""), call)
            if key in seen_calls:
                continue
            seen_calls.add(key)
            calls.append((info, call))
    notes: list[dict] = []
    seen_notes: set[tuple[str, str]] = set()
    for info, call in calls:
        if len(notes) >= limit:
            break
        try:
            found = outline_targets._method_declaration(info, call)
        except Exception:
            found = None
        if not found:
            continue
        owner, method, anchor, body = found
        rel = _norm_rel(anchor.rpartition(":")[0])
        if selected_files is not None and _path_in_files(rel, selected_files):
            continue
        symbol = f"{owner}.{method}" if owner else method
        key_anchor = (symbol, anchor)
        if key_anchor in seen_notes:
            continue
        seen_notes.add(key_anchor)
        notes.append(
            {
                "call": symbol,
                "anchor": anchor,
                "body": body,
                "body_analysis": mechanism_dossier.analyze_body(
                    body, anchor, limit=10, change_limit=32
                ),
            }
        )
    return notes


def _evidence_facts(
    pkgs_sorted: list, key: str, selected_files: set[str] | None = None
) -> list[dict]:
    rows: list[dict] = []
    for pkg, info in pkgs_sorted:
        for raw in info.get(key) or []:
            if not isinstance(raw, dict):
                continue
            rel = _norm_rel(raw.get("rel"))
            if rel and _is_test_rel(rel):
                continue
            if selected_files is not None and not _path_in_files(rel, selected_files):
                continue
            rows.append({**raw, "package": pkg, "anchor": _fact_anchor(raw)})
    return rows


def _evidence_dependencies(
    clean: Mapping, limit: int = 12, global_packages: Mapping | None = None
) -> list[dict]:
    """Chapter-local dependency edges, split into project-internal vs external."""
    source_map = dict(global_packages) if isinstance(global_packages, Mapping) else dict(clean)
    profiles = source_model.dependency_profiles(source_map)
    names = {str(name) for name in clean}
    rows: list[dict] = []
    for source in sorted(names):
        profile = profiles.get(source) or {}
        for row in profile.get("internal_dependencies") or []:
            rows.append(
                {
                    "source": source,
                    "target": str(row["target"]),
                    "weight": _int(row.get("weight")),
                    "internal": True,
                    "target_role": str(row.get("role") or "module"),
                    "target_role_label": str(row.get("role_label") or "模块层"),
                }
            )
        for row in profile.get("external_dependencies") or []:
            rows.append(
                {
                    "source": source,
                    "target": str(row["target"]),
                    "weight": _int(row.get("weight")),
                    "internal": False,
                    "target_role": "external",
                    "target_role_label": "外部（标准库/第三方）",
                }
            )
    rows.sort(
        key=lambda row: (
            0 if row.get("internal") else 1,
            -row["weight"],
            row["source"],
            row["target"],
        )
    )
    return rows[: max(0, int(limit))]


def _method_excerpt(_call: str, anchor: str) -> str:
    """Complete source text for one path step/sink declaration, or empty."""
    rel, sep, line = str(anchor or "").rpartition(":")
    if not sep or not rel or not line.isdigit():
        return ""
    try:
        return _excerpt.complete_text(rel, int(line))
    except (OSError, ValueError):
        return ""
