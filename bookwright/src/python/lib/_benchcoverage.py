#!/usr/bin/env python3
"""Normalise a source_coverage JSON payload into the benchmark's coverage metric."""

from __future__ import annotations


def _int(value: object) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0


def coverage_summary(payload: dict | None) -> dict:
    if not isinstance(payload, dict):
        return {"status": "error", "percent": None, "summary": {}, "counts": {}}
    raw_summary = payload.get("summary")
    summary: dict = raw_summary if isinstance(raw_summary, dict) else {}
    raw_counts = payload.get("counts")
    counts: dict = raw_counts if isinstance(raw_counts, dict) else {}
    total = _int(summary.get("packages")) + _int(summary.get("units")) + _int(summary.get("apis"))
    missing = (
        _int(summary.get("missing_packages"))
        + _int(summary.get("missing_units"))
        + _int(summary.get("missing_apis"))
    )
    status = str(payload.get("status") or "unknown")
    percent = None
    if status == "ok":
        percent = round(100.0 * max(0, total - missing) / total, 1) if total else 100.0
    return {
        "status": status,
        "percent": percent,
        "mapping_source": payload.get("mapping_source"),
        "summary": dict(summary),
        "counts": dict(counts),
        "mechanism": dict(payload.get("mechanism") or {}),
    }
