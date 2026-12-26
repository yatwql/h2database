#!/usr/bin/env python3
"""Source-unit and call-path reference helpers for chapter prose.

Split out of `chapter_sections.py` so both modules stay reviewable: unit and file
lookups, coordinates, failure/invariant/path samples and zero-entry filtering, all
read straight from the chapter's own facts. `chapter_sections` re-exports every
helper so existing callers keep the same names.
"""

from __future__ import annotations

import os

from ingest import mechanism_dossier, source_model
from lib import _mdutil


def _public_count(unit: dict) -> int:
    """Public entry count for one unit, excluding unexported helpers."""
    return source_model.public_api_count(unit)


def _largest_file(info: dict) -> tuple[str, int]:
    """Largest production file from the real per-file line map, or ('', 0)."""
    raw = info.get("file_lines")
    if not isinstance(raw, dict) or not raw:
        return "", 0
    name, lines = max(raw.items(), key=lambda item: (int(item[1] or 0), str(item[0])))
    return str(name), int(lines or 0)


def _unit_file(info: dict, unit: dict) -> tuple[str, int]:
    """The source file that declares one unit and its full line count."""
    rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    raw = info.get("file_lines")
    if not rel or not isinstance(raw, dict):
        return os.path.basename(rel), 0
    lines = int(raw.get(rel) or raw.get(os.path.basename(rel)) or 0)
    return os.path.basename(rel), lines


def _file_units(info: dict, file_name: str) -> list[dict]:
    """Extracted units declared in one source file, matched by file name."""
    base = os.path.basename(str(file_name or "").replace("\\", "/"))
    if not base:
        return []
    return [
        unit
        for unit in _unit_rows(info)
        if os.path.basename(str(unit.get("rel") or unit.get("file") or "").replace("\\", "/"))
        == base
    ]


def _file_siblings(info: dict, file_name: str, unit_name: str) -> list[dict]:
    """Other units in the same source file that carry implementation lines."""
    return [
        unit
        for unit in _file_units(info, file_name)
        if str(unit.get("name") or "") != unit_name and int(unit.get("lines") or 0) > 0
    ]


def _sibling_phrase(units: list[dict], limit: int = 3, *, include_lines: bool = True) -> str:
    """Name same-file sibling units, optionally with their implementation line counts."""
    if not include_lines:
        return "、".join(f"`{unit.get('name')}`" for unit in units[:limit])
    return "、".join(
        f"`{unit.get('name')}`（{int(unit.get('lines') or 0):,} 行）" for unit in units[:limit]
    )


def _top_unit_anchor(unit: dict) -> str:
    evidence = source_model.evidence_for_unit(unit)
    return str(evidence.get("declaration_anchor") or evidence.get("anchor") or "")


def _clip(value: object, limit: int = 46) -> str:
    """A phrase clipped at a complete boundary, without a trailing full stop."""
    text = " ".join(str(value or "").split())
    if not text:
        return ""
    return _mdutil.clip_complete(text, limit).rstrip("。.;；，,：:")


def _coord(rel: object, line: object) -> str:
    name = str(rel or "").replace("\\", "/")
    try:
        number = int(str(line or 0))
    except (TypeError, ValueError):
        number = 0
    if name and number > 0:
        return f"`{name}:{number}`"
    return f"`{name}`" if name else ""


def _unit_rows(info: dict) -> list[dict]:
    return [
        unit
        for unit in (info.get("key_classes") or [])
        if isinstance(unit, dict) and unit.get("name")
    ]


def _unit_path_refs(info: dict, name: str) -> list[dict]:
    """Path rows whose entry or sink names this unit (head or short symbol match)."""
    if not name:
        return []
    rows: list[dict] = []
    for row in info.get("paths") or []:
        if not isinstance(row, dict):
            continue
        for key in ("entry", "sink"):
            symbol = str(row.get(key) or "")
            if (
                symbol == name
                or symbol.split(".", 1)[0] == name
                or symbol.rsplit(".", 1)[-1] == name
            ):
                rows.append(row)
                break
    return rows


def _zero_entry_units(info: dict) -> list[dict]:
    """Substantive zero-entry units: one-line declarations are not worth an exercise."""
    return [
        unit
        for unit in _unit_rows(info)
        if source_model.public_api_count(unit) == 0
        and source_model.unit_kind(unit) not in ("const",)
        and int(unit.get("lines") or 0) > 1
    ]


def _failure_sample(info: dict) -> dict | None:
    rows = [row for row in (info.get("failures") or []) if isinstance(row, dict)]
    if not rows:
        return None
    first = rows[0]
    return {
        "count": len(rows),
        "kind": str(first.get("type") or first.get("mode") or "失败入口"),
        "reason": _clip(first.get("reason"), 80) or "未记录触发条件",
        "coord": _coord(first.get("rel"), first.get("line")) or "源码坐标未记录",
    }


def _invariant_sample(info: dict) -> dict | None:
    rows = [row for row in (info.get("invariants") or []) if isinstance(row, dict)]
    if not rows:
        return None
    first = rows[0]
    kind = str(first.get("kind") or "不变量")
    label = {"comment": "注释", "assert": "断言"}.get(kind, kind)
    return {
        "count": len(rows),
        "kind": label,
        "text": _clip(first.get("text"), 120) or "未记录约束文本",
        "coord": _coord(first.get("rel"), first.get("line")) or "源码坐标未记录",
    }


def _path_sample(info: dict) -> dict | None:
    candidates = [row for row in (info.get("paths") or []) if isinstance(row, dict)]
    for row in mechanism_dossier.distinct_path_rows(candidates, 10**6):
        entry = str(row.get("entry") or "")
        sink = str(row.get("sink") or "")
        if not entry or not sink:
            continue
        return {
            "entry": entry,
            "entry_coord": _coord(row.get("entry_rel"), row.get("entry_line")),
            "sink": sink,
            "sink_coord": _coord(row.get("sink_rel"), row.get("sink_line")),
            "hops": int(row.get("hops") or 0),
        }
    return None


def _file_owner(info: dict, file_name: str) -> str:
    base = os.path.basename(file_name)
    for unit in _unit_rows(info):
        rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
        if rel and os.path.basename(rel) == base:
            return str(unit.get("name") or "")
    return ""
