#!/usr/bin/env python3
"""Benchmark readings that come from the book's own state files.

Kept out of `core/book_benchmark.py` so the orchestrator stays within its file-length
budget: these functions only read and aggregate what another owner already wrote
(`state/llm-usage.jsonl`, `state/llm-ledger.jsonl`, `state/longform-report.json`).
"""

from __future__ import annotations

import collections
import json
import os

from lib import _fsutil, _gateclient, _runscope

FINDING_LIMIT = 20


def _int(value: object) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0


def _float(value: object) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0


def book_path(cfg, path: str) -> str:
    """Book-relative path for a state file, with a portable separator."""
    try:
        return os.path.relpath(path, cfg.root).replace(os.sep, "/")
    except ValueError:  # pragma: no cover - different drive on Windows
        return path


def _ledger_kind(row: dict) -> str:
    """Ledger entry kind, deriving it from `task` for rows written before `kind` existed."""
    kind = str(row.get("kind") or "")
    if kind:
        return kind
    task = str(row.get("task") or "")
    if not task or "accepted" not in row:
        return ""
    return "review" if task.startswith("review") else "draft"


def llm_metrics(cfg) -> dict:
    """LLM usage and contract rejections recorded by the active book."""
    state = cfg.state_dir()
    usage_path = os.path.join(state, "llm-usage.jsonl")
    rows, invalid = _gateclient.read_jsonl(usage_path)
    ledger_rows, ledger_invalid = _gateclient.read_jsonl(os.path.join(state, "llm-ledger.jsonl"))
    prompt = sum(_int(row.get("prompt_tokens")) for row in rows)
    completion = sum(_int(row.get("completion_tokens")) for row in rows)
    costs: dict[str, float] = collections.defaultdict(float)
    currencies: list[str] = []
    for row in rows:
        currency = str(row.get("display_currency") or row.get("currency") or "USD")
        amount = row.get("cost_display")
        if amount is None:
            amount = row.get("cost")
        costs[currency] += _float(amount)
        currencies.append(currency)
    primary = currencies[-1] if currencies else None
    typed_rows = [{**row, "kind": _ledger_kind(row)} for row in ledger_rows]
    rejected_rows = [row for row in typed_rows if row.get("accepted") is False]
    draft_rows = [row for row in typed_rows if row.get("kind") == "draft"]
    review_rows = [row for row in typed_rows if row.get("kind") == "review"]
    rejected_drafts = _runscope.unresolved_rejected_drafts(draft_rows)
    rejected_reviews = sum(1 for row in review_rows if row.get("accepted") is False)
    return {
        "available": os.path.isfile(usage_path),
        "usage_path": book_path(cfg, usage_path),
        "rows": len(rows),
        "ledger_rows": len(ledger_rows),
        "rejected": len(rejected_rows),
        "rejected_drafts": rejected_drafts,
        "rejected_reviews": rejected_reviews,
        "invalid_rows": invalid + ledger_invalid,
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "tokens": prompt + completion,
        "cost": round(costs.get(primary, 0.0), 6) if primary else 0.0,
        "currency": primary,
        "cost_by_currency": {key: round(value, 6) for key, value in sorted(costs.items())},
        "scenarios": dict(
            sorted(collections.Counter(str(r.get("scenario") or "") for r in rows).items())
        ),
        "models": dict(
            sorted(collections.Counter(str(r.get("model") or "") for r in rows).items())
        ),
    }


def longform_metrics(cfg) -> dict:
    """Bounded longform report summary when the book has one."""
    path = os.path.join(cfg.state_dir(), "longform-report.json")
    if not os.path.isfile(path):
        return {"available": False, "path": book_path(cfg, path), "counts": {}, "ok": None}
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError) as exc:
        return {
            "available": True,
            "path": book_path(cfg, path),
            "counts": {},
            "ok": False,
            "error": str(exc),
        }
    counts = payload.get("counts") if isinstance(payload, dict) else {}
    if not isinstance(counts, dict):
        counts = {}
    errors = payload.get("errors") if isinstance(payload, dict) else []
    error_rows = [str(item) for item in errors[:FINDING_LIMIT]] if isinstance(errors, list) else []
    issues: list[str] = []
    if _int(counts.get("errors", len(error_rows))):
        issues.append(f"errors={_int(counts.get('errors', len(error_rows)))}")
    if _int(counts.get("calls", 0)) == 0:
        issues.append("no model calls")
    if _int(counts.get("accepted_drafts", 0)) == 0:
        issues.append("no accepted drafts")
    if _int(counts.get("review_calls", 0)) == 0:
        issues.append("no review calls")
    return {
        "available": True,
        "path": book_path(cfg, path),
        "counts": {
            key: _int(value)
            for key, value in sorted(counts.items())
            if isinstance(value, (int, float))
        },
        "findings_count": _int(counts.get("findings", 0)),
        "errors": error_rows,
        "issues": issues,
        "ok": not issues,
    }
