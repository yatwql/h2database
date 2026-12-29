#!/usr/bin/env python3
"""Per-round budget, usage accounting and rollback rules for the offline evaluator.

Kept out of `core/book_eval.py` so the report builder stays within its file-length
budget: reads benchmark projections only, never calls a model or writes a book.
"""

from __future__ import annotations

import os

from lib import _config, _runscope

ROLLBACK_CONDITIONS = (
    ("inconsistent_runs", "two runs of an entry match on the normalized projection", True),
    ("golden_failed", "language inventory golden fixtures pass", True),
    ("llm_usage_changed", "LLM usage and ledger files stay byte-identical", True),
    ("run_failed", "every run exits 0 with outcome ok and no failures", True),
    ("gate_failed", "no benchmark gate reports ok=false", True),
    ("quality_problems", "book_quality problems are empty", True),
    ("budget_exceeded", "calls, tokens and cost per round stay within the declared budget", True),
    ("paid_review_regressed", "a paid round raises the average score without regression", False),
)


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


def _as_dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _display_path(path: str) -> str:
    try:
        rel = os.path.relpath(path, _config.checkout_root())
    except ValueError:  # pragma: no cover - different drive on Windows
        return path
    return rel.replace(os.sep, "/") if not rel.startswith("..") else path


def run_signals(run: dict) -> dict:
    """Run-scoped ledger usage, cumulative book usage and failure signals of one run."""
    projection = _as_dict(run.get("projection"))
    ledger = _as_dict(projection.get("ledger"))
    metrics = _as_dict(projection.get("metrics"))
    llm = _as_dict(metrics.get("llm"))
    gates = _as_dict(projection.get("gates"))
    quality = _as_dict(metrics.get("quality"))
    failures = projection.get("failures")
    problems = quality.get("problems")
    return {
        "usage": {
            "calls": _int(ledger.get("calls")),
            "tokens": _int(ledger.get("tokens")),
            "cost": round(_float(ledger.get("cost")), 6),
            "currency": ledger.get("currency"),
        },
        "book": {
            "rows": _int(llm.get("rows")),
            "tokens": _int(llm.get("tokens")),
            "cost": round(_float(llm.get("cost")), 6),
            "currency": llm.get("currency"),
        },
        "outcome": projection.get("outcome"),
        "failures": [str(item) for item in failures] if isinstance(failures, list) else [],
        "failed_gates": sorted(
            str(name)
            for name, gate in gates.items()
            if isinstance(gate, dict) and gate.get("ok") is False
        ),
        "quality_problems": [str(item) for item in problems] if isinstance(problems, list) else [],
    }


def entry_rollback(
    run1: dict, run2: dict, s1: dict, s2: dict, consistent: bool, differences: list, llm_ok: bool
) -> dict:
    """Rollback conditions observable on one entry's two runs."""
    details: list[dict] = []

    def add(condition: str, detail: str) -> None:
        details.append({"id": condition, "detail": detail})

    if not consistent:
        add("inconsistent_runs", f"two runs differ ({len(differences)} difference(s))")
    if not llm_ok:
        add("llm_usage_changed", "LLM usage or ledger file changed during evaluation")
    notes = [f"run {item['run']}: {item['error']}" for item in (run1, run2) if item["error"]]
    notes += [
        f"run {item['run']} exit {item['exit_code']}"
        for item in (run1, run2)
        if item["exit_code"] not in (0, None)
    ]
    for step, signals in ((1, s1), (2, s2)):
        if signals["outcome"] != "ok":
            notes.append(f"run {step}: outcome {signals['outcome']!r}")
        if signals["failures"]:
            notes.append(f"run {step}: {len(signals['failures'])} failure(s)")
    if notes:
        add("run_failed", "; ".join(notes[:4]))
    failed = sorted(set(s1["failed_gates"]) | set(s2["failed_gates"]))
    if failed:
        add("gate_failed", f"failed gates: {', '.join(failed)}")
    problems = sorted(set(s1["quality_problems"]) | set(s2["quality_problems"]))
    if problems:
        add("quality_problems", f"quality problems: {'; '.join(problems[:4])}")
    return {"triggered": sorted({item["id"] for item in details}), "details": details}


def budget_spec(path: str) -> dict:
    """Declared per-round budget ceilings (same loader as controlled runs)."""
    budget = _runscope.load_budget(path)
    limits = {key: budget.get(key) for key in ("max_calls", "max_tokens", "max_cost")}
    source = str(budget.get("source") or "")
    return {
        "configured": bool(budget.get("configured")),
        "source": _display_path(source) if source else "",
        "limits": limits,
        "currency": budget.get("currency"),
    }


def budget_problems(budget: dict, used: dict) -> list[str]:
    """Ceilings exceeded by one round's used calls, tokens or cost."""
    if not budget.get("configured"):
        return []
    limits = budget.get("limits") or {}
    problems: list[str] = []
    pairs = (("max_calls", "calls"), ("max_tokens", "tokens"), ("max_cost", "cost"))
    for limit_key, metric in pairs:
        limit = limits.get(limit_key)
        value = used.get(metric) or 0
        if limit is not None and value > limit:
            problems.append(f"budget {limit_key} exceeded: used {value} of {limit}")
    return problems


def summarize_policy(budget: dict, golden: dict, entry_results: list[dict]) -> tuple[dict, dict]:
    """Aggregate per-round usage against the budget and evaluate rollback triggers."""
    rounds = {
        key: {"calls": 0, "tokens": 0, "cost": 0.0, "currency": None} for key in ("run1", "run2")
    }
    problems: list[str] = []
    details: list[dict] = []
    for entry in entry_results:
        for key in ("run1", "run2"):
            used = entry["usage"][key]
            bucket = rounds[key]
            bucket["calls"] += _int(used.get("calls"))
            bucket["tokens"] += _int(used.get("tokens"))
            bucket["cost"] = round(bucket["cost"] + _float(used.get("cost")), 6)
            if bucket["currency"] is None and used.get("currency"):
                bucket["currency"] = used.get("currency")
        details += [
            {"id": item["id"], "detail": f"{entry['id']}: {item['detail']}"}
            for item in entry["rollback"]["details"]
        ]
    for key, used in rounds.items():
        if used["currency"] is None:
            used["currency"] = budget.get("currency")
        for reason in budget_problems(budget, used):
            problems.append(f"{key}: {reason}")
            details.append({"id": "budget_exceeded", "detail": f"{key}: {reason}"})
    if not golden["ok"]:
        details.append(
            {
                "id": "golden_failed",
                "detail": f"language golden fixtures failed: {golden['summary']}",
            }
        )
    triggered = [
        name
        for name, _rule, _evaluated in ROLLBACK_CONDITIONS
        if any(item["id"] == name for item in details)
    ]
    budget_report = {
        "ok": not problems,
        "configured": budget["configured"],
        "limits": budget["limits"],
        "currency": budget["currency"],
        "rounds": rounds,
        "problems": problems,
    }
    rollback_report = {"required": bool(triggered), "triggered": triggered, "details": details}
    return budget_report, rollback_report
