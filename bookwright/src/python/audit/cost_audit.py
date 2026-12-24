#!/usr/bin/env python3
"""Offline cost audit for controlled runs and same-config cost comparisons."""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _errors, _fsutil, _runscope


def _rows(path: str) -> list[dict]:
    try:
        text = _fsutil.read_text(path)
    except (OSError, _errors.ToolError):
        return []
    rows: list[dict] = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _totals(rows: list[dict]) -> dict:
    calls = [row for row in rows if row.get("kind") == "call"]
    by_scenario: dict[str, dict] = {}
    providers: set[str] = set()
    currencies: set[str] = set()
    for row in calls:
        scenario = str(row.get("scenario") or "unknown")
        bucket = by_scenario.setdefault(scenario, {"calls": 0, "tokens": 0, "cost": 0.0})
        tokens = int(row.get("tokens") or 0) or (
            int(row.get("prompt_tokens") or 0) + int(row.get("completion_tokens") or 0)
        )
        cost = float(row.get("cost_display") or 0.0)
        bucket["calls"] += 1
        bucket["tokens"] += tokens
        bucket["cost"] = round(bucket["cost"] + cost, 6)
        providers.add(str(row.get("provider") or ""))
        currencies.add(str(row.get("display_currency") or ""))
    total_cost = round(sum(float(row.get("cost_display") or 0.0) for row in calls), 6)
    return {
        "calls": len(calls),
        "tokens": sum(
            int(row.get("tokens") or 0)
            or int(row.get("prompt_tokens") or 0) + int(row.get("completion_tokens") or 0)
            for row in calls
        ),
        "cost": total_cost,
        "currency": sorted(currency for currency in currencies if currency) or [],
        "providers": sorted(provider for provider in providers if provider),
        "by_scenario": by_scenario,
        "rejected_drafts": _runscope.unresolved_rejected_drafts(rows),
        "rejected_attempts": sum(
            1 for row in rows if row.get("kind") == "draft" and row.get("accepted") is False
        ),
        "refusals": sum(1 for row in rows if row.get("kind") == "refusal"),
    }


def audit(ledger_path: str, whole_book_ledger: str = "") -> dict:
    """Summarise one run ledger and, when given, compare it to a whole-book ledger."""
    chapter = _totals(_rows(ledger_path))
    report: dict = {"ledger": os.path.abspath(ledger_path), "chapter": chapter}
    if not whole_book_ledger:
        return report
    whole = _totals(_rows(whole_book_ledger))
    reasons: list[str] = []
    if not chapter["providers"] or chapter["providers"] != whole["providers"]:
        reasons.append("provider/model configuration differs")
    if chapter["currency"] != whole["currency"]:
        reasons.append("display currency differs")
    if not whole["cost"]:
        reasons.append("whole-book baseline has zero cost")
    ratio = round(chapter["cost"] / whole["cost"], 4) if whole["cost"] else None
    report["whole_book"] = whole
    report["comparison"] = {
        "comparable": not reasons,
        "reasons": reasons,
        "ratio": ratio,
        "within_quarter": bool(ratio is not None and ratio <= 0.25),
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--ledger", default="", help="run ledger JSONL")
    parser.add_argument("--run-dir", default="", help="controlled run directory with ledger.jsonl")
    parser.add_argument("--whole-book-ledger", default="", help="same-config whole-book ledger")
    parser.add_argument("--json", action="store_true", help="print JSON (default)")
    args = parser.parse_args(argv)
    ledger = args.ledger or (os.path.join(args.run_dir, "ledger.jsonl") if args.run_dir else "")
    if not ledger or not os.path.isfile(ledger):
        raise _errors.ToolError(f"error: ledger not found: {ledger or '(missing)'}", 2)
    print(json.dumps(audit(ledger, args.whole_book_ledger), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
