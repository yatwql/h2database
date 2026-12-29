#!/usr/bin/env python3
"""Offline cost audit for controlled runs and same-config cost comparisons."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _errors, _fsutil, _runscope
from lib._version import TOOL_VERSION

BUDGET_KEYS = ("max_calls", "max_tokens", "max_cost")


def _dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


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


def _file_digest(path: str) -> str:
    try:
        with open(path, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()
    except OSError:
        return ""


def _is_call(row: dict) -> bool:
    kind = row.get("kind")
    if kind == "call":
        return True
    if kind not in (None, ""):
        return False
    return any(
        key in row for key in ("prompt_tokens", "completion_tokens", "cost_display", "tokens")
    )


def _totals(rows: list[dict]) -> dict:
    calls = [row for row in rows if _is_call(row)]
    by_scenario: dict[str, dict] = {}
    providers: set[str] = set()
    models: set[str] = set()
    currencies: set[str] = set()
    unpriced = 0
    for row in calls:
        scenario = str(row.get("scenario") or "unknown")
        bucket = by_scenario.setdefault(scenario, {"calls": 0, "tokens": 0, "cost": 0.0})
        tokens = int(row.get("tokens") or 0) or (
            int(row.get("prompt_tokens") or 0) + int(row.get("completion_tokens") or 0)
        )
        raw_cost = row.get("cost_display")
        if raw_cost is None or raw_cost == "":
            unpriced += 1
            cost = 0.0
        else:
            try:
                cost = float(raw_cost)
            except (TypeError, ValueError):
                unpriced += 1
                cost = 0.0
        bucket["calls"] += 1
        bucket["tokens"] += tokens
        bucket["cost"] = round(bucket["cost"] + cost, 6)
        providers.add(str(row.get("provider") or ""))
        models.add(str(row.get("model") or ""))
        currencies.add(str(row.get("display_currency") or ""))
    total_cost = round(
        sum(
            float(row.get("cost_display") or 0.0)
            for row in calls
            if row.get("cost_display") not in (None, "")
        ),
        6,
    )
    return {
        "calls": len(calls),
        "tokens": sum(
            int(row.get("tokens") or 0)
            or int(row.get("prompt_tokens") or 0) + int(row.get("completion_tokens") or 0)
            for row in calls
        ),
        "cost": total_cost,
        "unpriced_calls": unpriced,
        "currency": sorted(currency for currency in currencies if currency) or [],
        "providers": sorted(provider for provider in providers if provider),
        "models": sorted(model for model in models if model),
        "by_scenario": by_scenario,
        "rejected_drafts": _runscope.unresolved_rejected_drafts(rows),
        "rejected_attempts": sum(
            1 for row in rows if row.get("kind") == "draft" and row.get("accepted") is False
        ),
        "refusals": sum(1 for row in rows if row.get("kind") == "refusal"),
    }


def audit(ledger_path: str, whole_book_ledger: str = "") -> dict:
    """Summarise one run ledger and compare it to a same-config whole-book ledger."""
    chapter = _totals(_rows(ledger_path))
    report: dict = {
        "ledger": os.path.abspath(ledger_path),
        "ledger_sha256": _file_digest(ledger_path),
        "chapter": chapter,
    }
    if not whole_book_ledger:
        return report
    whole = _totals(_rows(whole_book_ledger))
    reasons: list[str] = []
    if not chapter["providers"] or chapter["providers"] != whole["providers"]:
        reasons.append("provider/model configuration differs")
    if chapter["models"] != whole["models"] or not chapter["models"]:
        reasons.append("provider/model configuration differs")
    if chapter["currency"] != whole["currency"]:
        reasons.append("display currency differs")
    if chapter.get("unpriced_calls") or whole.get("unpriced_calls"):
        reasons.append("unpriced calls present; pricing basis cannot be compared")
    if not whole["cost"]:
        reasons.append("whole-book baseline has zero cost")
    quarter_bound = round(whole["cost"] * 0.25, 6) if whole["cost"] else None
    ratio = round(chapter["cost"] / whole["cost"], 4) if whole["cost"] else None
    report["whole_book"] = whole
    report["whole_book_ledger"] = os.path.abspath(whole_book_ledger)
    report["whole_book_ledger_sha256"] = _file_digest(whole_book_ledger)
    report["comparison"] = {
        "comparable": not reasons,
        "reasons": reasons,
        "providers": chapter["providers"],
        "models": chapter["models"],
        "display_currency": chapter["currency"],
        "chapter_cost": chapter["cost"],
        "whole_book_cost": whole["cost"],
        "quarter_bound": quarter_bound,
        "ratio": ratio,
        "within_quarter": bool(
            not reasons and ratio is not None and chapter["cost"] <= (quarter_bound or 0)
        ),
    }
    return report


def _load_json(path: str) -> dict:
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, _errors.ToolError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _report_ledger_path(report_path: str, report: dict, explicit: str) -> str:
    if explicit:
        return os.path.abspath(explicit)
    declared = str((report.get("ledger") or {}).get("path") or "")
    if declared and os.path.isfile(declared):
        return os.path.abspath(declared)
    sibling = os.path.join(os.path.dirname(os.path.abspath(report_path)), "ledger.jsonl")
    if os.path.isfile(sibling):
        return os.path.abspath(sibling)
    return os.path.abspath(declared) if declared else sibling


def _budget_limits(budget_path: str, report: dict) -> tuple[dict, list[str], str]:
    policy = _dict(report.get("budget_policy"))
    source = budget_path or str(policy.get("source") or "")
    if not source:
        offline = _dict(report.get("offline_gate"))
        decision = _dict(offline.get("decision"))
        budget = _dict(decision.get("budget"))
        source = str(budget.get("source") or "")
    if source:
        try:
            loaded = _runscope.load_budget(source)
        except ValueError as exc:
            return {}, [str(exc)], source
        limits = {key: loaded.get(key) for key in BUDGET_KEYS}
        problems: list[str] = []
        if not loaded.get("configured"):
            problems.append("no budget configured")
        elif all(value is None for value in limits.values()):
            problems.append("budget sets no ceiling (max_calls/max_tokens/max_cost)")
        return limits, problems, source
    policy_limits = _dict(policy.get("limits"))
    if policy_limits:
        limits = {key: policy_limits.get(key) for key in BUDGET_KEYS}
        problems = [str(item) for item in (policy.get("problems") or [])]
        if policy.get("ok") is False and not problems:
            problems.append("reported budget policy failed")
        return limits, problems, ""
    return {}, ["no budget policy recorded in report"], ""


def _budget_check(limits: dict, problems: list[str], chapter: dict) -> dict:
    findings = list(problems)
    if not limits or all(limits.get(key) is None for key in BUDGET_KEYS):
        findings.append("budget sets no ceiling (max_calls/max_tokens/max_cost)")
    for key, used_key in (("max_calls", "calls"), ("max_tokens", "tokens"), ("max_cost", "cost")):
        limit = limits.get(key)
        if limit is not None and chapter[used_key] > limit:
            findings.append(f"{key} exceeded: {chapter[used_key]} > {limit}")
    findings = list(dict.fromkeys(findings))
    return {
        "ok": not findings,
        "limits": limits,
        "used": {
            "calls": chapter["calls"],
            "tokens": chapter["tokens"],
            "cost": chapter["cost"],
            "currency": (chapter["currency"] or [None])[0],
        },
        "problems": findings,
    }


def _evidence_scope_ok(calls: list[dict], expected_chapter: str) -> bool:
    ok = all(str(row.get("scope") or "chapter") == "chapter" for row in calls)
    if expected_chapter:
        ok = ok and all(
            str(row.get("chapter") or expected_chapter) == expected_chapter for row in calls
        )
    return ok


def _evidence_checks(
    report: dict,
    chapter: dict,
    whole: dict,
    comparison: dict,
    budget: dict,
    audit_report: dict,
    ledger_path: str,
    scope_ok: bool,
) -> dict:
    declared_ledger = str((report.get("ledger") or {}).get("path") or "")
    gates = _dict(report.get("gates"))
    acceptance = _dict(report.get("acceptance"))
    scope = _dict(report.get("scope"))
    offline = _dict(report.get("offline_gate"))
    paid_calls = report.get("paid_calls")
    expected_gates = int(gates.get("expected") or 0)
    return {
        "report_found": bool(report),
        "report_outcome_ok": str(report.get("outcome") or "") == "ok",
        "offline_gate_allowed": offline.get("allowed") is True,
        "acceptance_all_true": bool(acceptance)
        and all(value is True for value in acceptance.values()),
        "gates_all_ok": bool(gates.get("all_ok"))
        and expected_gates > 0
        and int(gates.get("passed") or 0) == expected_gates,
        "scope_clean": not [str(item) for item in (scope.get("scope_violations") or [])],
        "ledger_scope_clean": scope_ok,
        "ledger_matches_report": (not declared_ledger)
        or os.path.abspath(declared_ledger) == os.path.abspath(ledger_path),
        "ledger_calls_match_report": paid_calls == chapter["calls"]
        and (
            not (report.get("ledger") or {}).get("calls")
            or (report.get("ledger") or {}).get("calls") == chapter["calls"]
        ),
        "zero_rejected_drafts": int(chapter.get("rejected_drafts") or 0) == 0,
        "zero_refusals": int(chapter.get("refusals") or 0) == 0,
        "budget_ok": bool(budget["ok"]),
        "priced_calls_only": int(chapter.get("unpriced_calls") or 0) == 0
        and int(whole.get("unpriced_calls") or 0) == 0,
        "whole_book_present": bool(whole.get("calls")) and float(whole.get("cost") or 0) > 0,
        "comparison_comparable": bool(comparison.get("comparable")),
        "within_quarter": bool(comparison.get("within_quarter")),
        "ledger_sha256": bool(audit_report.get("ledger_sha256"))
        and bool(audit_report.get("whole_book_ledger_sha256")),
    }


def _evidence_scale(chapter: dict, whole: dict, comparison: dict) -> dict:
    return {
        "calls_ratio": round(chapter["calls"] / whole["calls"], 4) if whole.get("calls") else None,
        "tokens_ratio": round(chapter["tokens"] / whole["tokens"], 4)
        if whole.get("tokens")
        else None,
        "cost_ratio": comparison.get("ratio"),
    }


def _evidence_payload(
    report_path: str,
    ledger_path: str,
    whole_path: str,
    budget_input: str,
    report: dict,
    chapter: dict,
    whole: dict,
    comparison: dict,
    scale: dict,
    budget: dict,
    checks: dict,
    reasons: list[str],
) -> dict:
    gates = _dict(report.get("gates"))
    acceptance = _dict(report.get("acceptance"))
    scope = _dict(report.get("scope"))
    return {
        "schema": 1,
        "tool_version": TOOL_VERSION,
        "kind": "cost-evidence",
        "inputs": {
            "chapter_report": {"path": report_path, "sha256": _file_digest(report_path)},
            "chapter_ledger": {"path": ledger_path, "sha256": _file_digest(ledger_path)},
            "whole_book_ledger": {"path": whole_path, "sha256": _file_digest(whole_path)},
            "budget": {
                "path": os.path.abspath(budget_input) if budget_input else "",
                "sha256": _file_digest(budget_input) if budget_input else "",
            },
        },
        "report": {
            "outcome": report.get("outcome"),
            "paid_calls": report.get("paid_calls"),
            "acceptance": acceptance,
            "gates": {
                "expected": gates.get("expected"),
                "passed": gates.get("passed"),
                "all_ok": gates.get("all_ok"),
            },
            "scope_violations": [str(item) for item in (scope.get("scope_violations") or [])],
            "budget_policy": report.get("budget_policy"),
        },
        "chapter": chapter,
        "whole_book": whole,
        "comparison": comparison,
        "scale": scale,
        "budget_check": budget,
        "checks": checks,
        "reasons": reasons,
        "ok": all(checks.values()),
    }


def evidence(
    chapter_report: str,
    whole_book_ledger: str,
    budget_path: str = "",
    chapter_ledger: str = "",
) -> dict:
    """Recompute the same-config cost proof from an existing report, ledger and budget."""
    report_path = os.path.abspath(chapter_report)
    report = _load_json(report_path)
    ledger_path = _report_ledger_path(report_path, report, chapter_ledger)
    whole_path = os.path.abspath(whole_book_ledger)
    audit_report = audit(ledger_path, whole_path)
    chapter = audit_report["chapter"]
    whole = audit_report.get("whole_book") or {}
    comparison = audit_report.get("comparison") or {
        "comparable": False,
        "reasons": ["whole-book ledger missing"],
        "chapter_cost": chapter["cost"],
        "whole_book_cost": 0.0,
        "quarter_bound": None,
        "ratio": None,
        "within_quarter": False,
    }
    limits, budget_problems, budget_source = _budget_limits(budget_path, report)
    budget = _budget_check(limits, budget_problems, chapter)
    calls = [row for row in _rows(ledger_path) if _is_call(row)]
    expected_chapter = str(report.get("chapter") or "")
    checks = _evidence_checks(
        report,
        chapter,
        whole,
        comparison,
        budget,
        audit_report,
        ledger_path,
        _evidence_scope_ok(calls, expected_chapter),
    )
    reasons = [name for name, passed in checks.items() if not passed]
    reasons.extend(str(item) for item in (comparison.get("reasons") or []))
    reasons.extend(str(item) for item in (budget.get("problems") or []))
    reasons = list(dict.fromkeys(reasons))
    scale = _evidence_scale(chapter, whole, comparison)
    return _evidence_payload(
        report_path,
        ledger_path,
        whole_path,
        budget_source or "",
        report,
        chapter,
        whole,
        comparison,
        scale,
        budget,
        checks,
        reasons,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--ledger", default="", help="run ledger JSONL")
    parser.add_argument("--run-dir", default="", help="controlled run directory with ledger.jsonl")
    parser.add_argument("--whole-book-ledger", default="", help="same-config whole-book ledger")
    parser.add_argument("--report", default="", help="controlled-run report.json for evidence")
    parser.add_argument("--budget", default="", help="budget JSON for evidence budget check")
    parser.add_argument("--out", default="", help="write the JSON result to this file")
    parser.add_argument("--json", action="store_true", help="print JSON (default)")
    args = parser.parse_args(argv)
    if args.report:
        if not args.whole_book_ledger:
            raise _errors.ToolError("error: --report requires --whole-book-ledger", 2)
        if not os.path.isfile(args.report):
            raise _errors.ToolError(f"error: report not found: {args.report}", 2)
        payload = evidence(args.report, args.whole_book_ledger, args.budget, args.ledger)
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        if args.out:
            _fsutil.ensure_dir(args.out)
            _fsutil.write_text(args.out, text + "\n")
        print(text)
        return 0 if payload["ok"] else 1
    ledger = args.ledger or (os.path.join(args.run_dir, "ledger.jsonl") if args.run_dir else "")
    if not ledger or not os.path.isfile(ledger):
        raise _errors.ToolError(f"error: ledger not found: {ledger or '(missing)'}", 2)
    result = audit(ledger, args.whole_book_ledger)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        _fsutil.ensure_dir(args.out)
        _fsutil.write_text(args.out, text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
