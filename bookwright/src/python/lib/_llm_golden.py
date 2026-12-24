#!/usr/bin/env python3
"""Golden acceptance cases for the LLM drafting contract.

A small sanitized corpus freezes the shape of real provider accept/reject responses:
correct drafts must pass, and the known wrong shapes (missing required fact, invented
number, forbidden placeholder) must still be rejected. It runs offline before any paid
generation.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _llm_contract

CASES = (
    {
        "name": "accepted-short-lead",
        "task": "lead",
        "facts": {
            "symbols": "Entry",
            "anchors": "a.go:10",
            "required_facts": "Entry",
        },
        "response": "这段导读说明 Entry 的职责边界与调用入口，并指向 a.go:10。",
        "ok": True,
    },
    {
        "name": "rejected-missing-required-fact",
        "task": "lead",
        "facts": {
            "symbols": "Entry",
            "anchors": "a.go:10",
            "required_facts": "Entry、verify",
        },
        "response": "这段导读只说明了 Entry 的入口，没有覆盖另一个必含事实。",
        "ok": False,
    },
    {
        "name": "rejected-invented-number",
        "task": "lead",
        "facts": {"symbols": "Entry", "anchors": "a.go:10"},
        "response": "这段导读声称 Entry 有 99 个入口，但事实中没有这个数字。",
        "ok": False,
    },
    {
        "name": "rejected-placeholder",
        "task": "lead",
        "facts": {"symbols": "Entry", "anchors": "a.go:10"},
        "response": "Entry 的细节详见术语表对应条目，不再展开说明。",
        "ok": False,
    },
)


def verify() -> list[str]:
    """Return problems with the golden corpus; empty means the contract behaves as frozen."""
    problems: list[str] = []
    for case in CASES:
        found = _llm_contract.check(case["task"], case["response"], case["facts"])
        accepted = not found
        if accepted != bool(case["ok"]):
            problems.append(
                f"{case['name']}: expected {'accepted' if case['ok'] else 'rejected'}, "
                f"got {found or 'accepted'}"
            )
    return problems
