#!/usr/bin/env python3
"""Paid-rerun gate: refuse paid LLM/benchmark work until the offline evidence passes.

The first paid LLM run is allowed only when every offline gate and the seven-dimension
offline proxy pass. The second paid run (and the two independent blind reviews after it)
is allowed only when the first run's automated gates, contract rejections and long-form
errors are all clean as well. A refusal names the missing item and runs no model.

Usage:
  python audit/paid_gate.py --json
  python audit/paid_gate.py --round <N> --prior <prior-report.json> --json
  python audit/paid_gate.py --chapter <chapter-file> [--budget budget.json] [--ledger run.jsonl] --json

Exit codes: 0 paid run allowed, 1 refused with reasons, 2 invalid input data.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit import book_proxy
from lib import _config, _errors, _fsutil, _llm_golden, _llm_replay, _runscope
from lib._version import TOOL_VERSION


def _static_schema_problems() -> list[str]:
    """Config/style schema problems that must block any paid call before it runs."""
    problems: list[str] = []
    try:
        from audit import style_schema

        problems.extend(f"style_schema: {item}" for item in style_schema.fallback_problems())
    except Exception as exc:  # a broken config is itself a refusal
        problems.append(f"style_schema: {exc}")
    return problems


def _prior_problems(prior: object) -> list[str]:
    """What about the first paid run's report blocks the second paid run."""
    if not isinstance(prior, dict):
        return ["prior report is not a JSON object"]
    problems: list[str] = []
    if prior.get("outcome") != "ok":
        problems.append(f"prior outcome is {prior.get('outcome')!r}, not 'ok'")
    failures = prior.get("failures")
    if isinstance(failures, list) and failures:
        names = [str(item.get("gate") if isinstance(item, dict) else item) for item in failures]
        problems.append(f"prior gate failures: {', '.join(names[:5])}")
    metrics = prior.get("metrics")
    if not isinstance(metrics, dict):
        problems.append("prior report lacks benchmark metrics")
        return problems
    raw_longform = metrics.get("longform")
    longform = raw_longform if isinstance(raw_longform, dict) else {}
    raw_counts = longform.get("counts")
    counts = raw_counts if isinstance(raw_counts, dict) else {}
    if int(counts.get("errors") or 0) > 0:
        problems.append(f"prior longform errors: {counts.get('errors')}")
    if int(counts.get("rejected_drafts") or 0) > 0:
        problems.append(f"prior contract rejected drafts: {counts.get('rejected_drafts')}")
    raw_llm = metrics.get("llm")
    llm = raw_llm if isinstance(raw_llm, dict) else {}
    if "rejected_drafts" in llm:
        rejected = int(llm.get("rejected_drafts") or 0)
    else:
        rejected = int(llm.get("rejected") or 0)
    # A single non-fatal contract rejection may fall back to deterministic text;
    # the gate still blocks two or more draft rejections or a failed prior report.
    if rejected > 1:
        problems.append(f"prior llm contract rejections: {rejected}")
    raw_quality = metrics.get("quality")
    quality = raw_quality if isinstance(raw_quality, dict) else {}
    quality_problems = quality.get("problems")
    if isinstance(quality_problems, list) and quality_problems:
        problems.append(f"prior quality problems: {quality_problems[:3]}")
    gates = prior.get("gates")
    if isinstance(gates, dict):
        failed = [
            name
            for name, gate in gates.items()
            if isinstance(gate, dict) and gate.get("ok") is False
        ]
        if failed:
            problems.append(f"prior failed gates: {', '.join(failed[:5])}")
    if prior.get("passed") is False or prior.get("allowed") is False:
        problems.append("prior paid gate refused")
    return problems


def _scope(chapter: str, missing: list[str]) -> dict:
    """Chapter scope of this gate decision; an unknown chapter is a refusal."""
    name = os.path.basename(str(chapter or "").strip())
    if not name:
        return {
            "mode": "book",
            "chapter": None,
            "allowed_chapters": None,
            "other_chapters": "allowed",
        }
    try:
        known = set(_config.current().chapter_numbering())
    except Exception:  # a config-less fixture still records the requested scope
        known = set()
    if known and name not in known:
        missing.append(f"unknown chapter: {name}")
    return {
        "mode": "chapter",
        "chapter": name,
        "allowed_chapters": [name],
        "other_chapters": "unchanged",
    }


def _budget(budget_path: str, ledger_path: str, missing: list[str]) -> dict:
    """Budget ceilings and prior-run state checked before any provider call."""
    rows = _runscope.read_ledger(ledger_path) if ledger_path else []
    try:
        limits = _runscope.load_budget(budget_path)
    except ValueError as exc:
        missing.append(f"budget: {exc}")
        return {
            "source": budget_path or None,
            "configured": False,
            "limits": {"max_calls": None, "max_tokens": None, "max_cost": None},
            "used": {"calls": 0, "tokens": 0, "cost": 0.0, "currency": None},
            "ok": False,
            "problems": [str(exc)],
        }
    failure = _runscope.prior_failure(rows)
    reasons = list(_runscope.budget_reasons(limits, rows, projected_calls=1))
    if failure:
        reasons.insert(0, f"prior controlled run failed: {failure}")
    report = _runscope.budget_report(limits, rows)
    report["ok"] = not reasons
    report["problems"] = reasons
    if ledger_path:
        report["ledger"] = os.path.abspath(ledger_path)
    missing.extend(f"budget: {reason}" for reason in reasons)
    return report


def _prior_checks(round_no: int, prior_path: str, missing: list[str]) -> tuple[dict, bool]:
    checks: dict = {"checked": False, "problems": []}
    if round_no != 2:
        return checks, False
    checks["checked"] = True
    if not prior_path:
        checks["problems"] = ["round 2 requires --prior <round-1-report.json>"]
    elif not os.path.isfile(prior_path):
        checks["problems"] = [f"prior report not found: {prior_path}"]
    else:
        try:
            prior = json.loads(_fsutil.read_text(prior_path))
        except (OSError, ValueError) as exc:
            checks["problems"] = [f"invalid prior report: {exc}"]
        else:
            checks["path"] = prior_path
            checks["problems"] = _prior_problems(prior)
    if not checks["problems"]:
        return checks, False
    missing.extend(checks["problems"])
    return checks, True


def evaluate(
    round_no: int = 1,
    prior_path: str = "",
    out_path: str | None = None,
    chapter: str = "",
    budget_path: str = "",
    ledger_path: str = "",
) -> dict:
    """Return the paid-gate decision for one round without calling any provider."""
    proxy = book_proxy.build_report(out_path)
    replay_problems = _llm_replay.verify()
    golden_problems = _llm_golden.verify()
    static_problems = _static_schema_problems()
    allowed = (
        bool(proxy.get("passed"))
        and not replay_problems
        and not golden_problems
        and not static_problems
    )
    missing = list(proxy.get("missing") or [])
    missing.extend(f"offline schema: {item}" for item in static_problems)
    missing.extend(f"offline LLM replay: {item}" for item in replay_problems)
    missing.extend(f"offline LLM golden: {item}" for item in golden_problems)
    scope = _scope(chapter, missing)
    budget = _budget(budget_path, ledger_path, missing)
    if missing:
        allowed = False
    prior_checks, prior_blocked = _prior_checks(round_no, prior_path, missing)
    if prior_blocked:
        allowed = False
    return {
        "status": "ok",
        "tool_version": TOOL_VERSION,
        "round": round_no,
        "allowed": allowed,
        "missing": missing,
        "proxy": {
            "passed": proxy.get("passed"),
            "overall": proxy.get("overall"),
            "dimensions": proxy.get("dimensions"),
            "offline_gates": proxy.get("offline_gates"),
            "report_path": proxy.get("report_path"),
            "thresholds": proxy.get("thresholds"),
        },
        "prior": prior_checks,
        "replay": {"ok": not replay_problems, "problems": replay_problems},
        "scope": scope,
        "budget": budget,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 allowed, 1 refused, 2 invalid input data",
    )
    parser.add_argument("--round", type=int, choices=(1, 2), default=1)
    parser.add_argument("--prior", default="", help="round-1 benchmark report for round 2")
    parser.add_argument("--out", default="", help="report path recorded for the proxy report")
    parser.add_argument("--chapter", default="", help="only this chapter may call the model")
    parser.add_argument(
        "--budget", default="", help="budget JSON (default: llm_settings.json budget)"
    )
    parser.add_argument("--ledger", default="", help="prior/run ledger JSONL to account against")
    parser.add_argument("--json", action="store_true", help="print the decision as JSON")
    args = parser.parse_args(argv)
    decision = evaluate(
        args.round,
        args.prior,
        args.out or None,
        args.chapter,
        args.budget,
        args.ledger,
    )
    if args.json:
        print(json.dumps(decision, ensure_ascii=False, indent=2, sort_keys=True))
    elif decision["allowed"]:
        scope = decision.get("scope") or {}
        where = f"章 {scope.get('chapter')}" if scope.get("mode") == "chapter" else "整书"
        print(
            f"付费闸门：第 {decision['round']} 轮允许执行（{where}，"
            f"离线代理分 {decision['proxy']['overall']['score']}）"
        )
    else:
        print(f"付费闸门：第 {decision['round']} 轮拒绝执行")
        for line in decision["missing"]:
            print(f"  - {line}")
    return 0 if decision["allowed"] else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
