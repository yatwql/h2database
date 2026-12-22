"""Offline replay gate for known paid-LLM draft failures.

Each fixture case is the smallest real input that must be rejected by the drafting
contract before a paid rerun is allowed. `paid_gate.py` calls `verify()` so a
contract regression fails offline instead of spending model calls.
"""

from __future__ import annotations

import json
import os

from lib import _llm_contract

_FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_defaults", "llm_replay.json")


def verify(path: str = "") -> list[str]:
    """Return replay failures; empty means every recorded case is still handled."""
    fixture = path or _FIXTURE
    try:
        with open(fixture, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        return [f"replay fixture unreadable: {exc}"]
    cases = data.get("cases") if isinstance(data, dict) else None
    if not isinstance(cases, list) or not cases:
        return ["replay fixture has no cases"]
    problems: list[str] = []
    for row in cases:
        if not isinstance(row, dict):
            problems.append("replay case is not an object")
            continue
        case_id = str(row.get("id") or "?")
        task = str(row.get("task") or "")
        text = str(row.get("text") or "")
        raw_facts = row.get("facts")
        facts: dict = raw_facts if isinstance(raw_facts, dict) else {}
        expected = str(row.get("expect") or "")
        found = _llm_contract.check(task, text, facts)
        if expected and not any(expected in item for item in found):
            problems.append(f"{case_id}: expected {expected!r}, got {found or 'accepted'}")
        elif not expected and found:
            problems.append(f"{case_id}: expected accepted, got {found}")
    return problems
