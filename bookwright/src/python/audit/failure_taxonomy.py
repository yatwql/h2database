#!/usr/bin/env python3
"""Offline failure taxonomy for a controlled run (no provider calls).

Reads a controlled-run report/ledger plus the book's LLM state ledgers, classifies
every rejected draft, and flags responses whose billed completion tokens dwarf the
saved answer text (a provider-side truncation or hidden-reasoning signature). Nothing
here calls a model; the analysis is reproducible from frozen artifacts.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil

PROBLEM_RULES = (
    ("missing required mechanism facts", "missing_required_facts"),
    ("citations absent from the evidence", "missing_citations"),
    ("references symbols from another chapter", "cross_chapter_symbol"),
    ("count conflict", "count_conflict"),
    ("missing required", "missing_required_section"),
    ("truncated", "truncated_text"),
    ("unbalanced", "truncated_text"),
)
SHORT_TEXT_BYTES = 512
BILLED_TOKEN_FLOOR = 1000
STOP_REASONS = {"max_tokens", "length", "model_length"}


def classify_problem(problem: str) -> str:
    """Map one contract problem string to a stable category."""
    text = str(problem or "")
    for needle, category in PROBLEM_RULES:
        if needle in text:
            return category
    return "other"


def classify_problems(problems: list[str]) -> list[str]:
    """Deduplicated categories for one rejected draft, preserving rule order."""
    out: list[str] = []
    for item in problems:
        category = classify_problem(str(item))
        if category not in out:
            out.append(category)
    return out


def _rows(path: str) -> list[dict]:
    try:
        lines = _fsutil.read_text(path).splitlines()
    except (OSError, _errors.ToolError):
        return []
    rows: list[dict] = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _read_json(path: str) -> dict:
    try:
        data = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError, _errors.ToolError):
        return {}
    return data if isinstance(data, dict) else {}


def _response_bytes(state_dir: str, row: dict) -> int | None:
    rel = str(row.get("response_path") or "")
    if not rel:
        return None
    path = os.path.join(state_dir, rel)
    try:
        return os.path.getsize(path)
    except OSError:
        return None


def _usage_for(usage_rows: list[dict], at: str) -> dict:
    """The closest usage row recorded around the draft ledger timestamp."""
    import datetime

    try:
        target = datetime.datetime.fromisoformat(at)
    except ValueError:
        return {}
    best: tuple[float, dict] | None = None
    for row in usage_rows:
        try:
            moment = datetime.datetime.fromisoformat(str(row.get("at") or ""))
        except ValueError:
            continue
        delta = abs((moment - target).total_seconds())
        if delta <= 5 and (best is None or delta < best[0]):
            best = (delta, row)
    return best[1] if best else {}


def _diagnose(
    categories: list[str], response_bytes: int | None, completion_tokens: int, stop_reason: str
) -> str:
    if stop_reason in STOP_REASONS:
        return "provider_truncated_at_token_limit"
    if (
        response_bytes is not None
        and response_bytes < SHORT_TEXT_BYTES
        and completion_tokens >= BILLED_TOKEN_FLOOR
    ):
        return (
            "provider_billed_many_tokens_but_returned_short_text "
            "(missing stop_reason/content block metadata in saved ledger; "
            "not a prompt-length or max_tokens ceiling because output stayed below max_tokens)"
        )
    if "missing_required_facts" in categories:
        return "prompt_or_contract_fact_mismatch"
    if "missing_citations" in categories:
        return "prompt_or_contract_citation_mismatch"
    if categories:
        return "contract_validation"
    return "unclassified"


def characterize(run_dir: str, state_dir: str = "") -> dict:
    """Return the classification report for one controlled run directory."""
    report = _read_json(os.path.join(run_dir, "report.json"))
    ledger = _rows(os.path.join(run_dir, "ledger.jsonl"))
    state = state_dir or _config.current().state_dir()
    usage_rows = _rows(os.path.join(state, "llm-usage.jsonl"))
    state_ledger = _rows(os.path.join(state, "llm-ledger.jsonl"))
    items: list[dict] = []
    for row in ledger:
        if row.get("kind") != "draft" or row.get("accepted") is not False:
            continue
        problems = [str(item) for item in (row.get("problems") or [])]
        categories = classify_problems(problems)
        task = str(row.get("task") or "")
        match = next(
            (
                item
                for item in reversed(state_ledger)
                if item.get("task") == task
                and list(item.get("problems") or []) == problems
            ),
            {},
        )
        usage = _usage_for(usage_rows, str(row.get("at") or ""))
        response_bytes = _response_bytes(state, match)
        if response_bytes is None and usage.get("response_bytes") is not None:
            response_bytes = int(usage.get("response_bytes") or 0)
        completion_tokens = int(usage.get("completion_tokens") or 0)
        stop_reason = str(usage.get("stop_reason") or match.get("stop_reason") or "")
        items.append(
            {
                "task": task,
                "problems": problems,
                "categories": categories,
                "response_bytes": response_bytes,
                "completion_tokens": completion_tokens,
                "stop_reason": stop_reason,
                "diagnosis": _diagnose(
                    categories, response_bytes, completion_tokens, stop_reason
                ),
                "route": "plan-146"
                if any(
                    key in categories
                    for key in (
                        "missing_required_facts",
                        "missing_citations",
                        "cross_chapter_symbol",
                        "count_conflict",
                    )
                )
                else "plan-135",
            }
        )
    summary: dict[str, int] = {}
    for item in items:
        for category in item["categories"]:
            summary[category] = summary.get(category, 0) + 1
    return {
        "run": os.path.basename(os.path.abspath(run_dir)),
        "outcome": report.get("outcome"),
        "chapter": report.get("chapter"),
        "rejected": len(items),
        "categories": summary,
        "items": items,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--run-dir", required=True, help="controlled run output directory")
    parser.add_argument("--state-dir", default="", help="book state directory (default active book)")
    parser.add_argument("--json", action="store_true", help="print JSON (default)")
    args = parser.parse_args(argv)
    if not os.path.isdir(args.run_dir):
        raise _errors.ToolError(f"error: run directory not found: {args.run_dir}", 2)
    data = characterize(args.run_dir, args.state_dir)
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
