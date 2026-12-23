#!/usr/bin/env python3
"""Subprocess clients for the benchmark's offline gates and proxy report.

`core/book_benchmark.py` stays the orchestrator; the low-level child calls live here
so the benchmark file stays within its length budget and every subprocess call uses one
named timeout constant.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

from lib import _errors

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAID_GATE_SCRIPT = os.path.join(PY_ROOT, "audit", "paid_gate.py")
PROXY_REPORT_SCRIPT = os.path.join(PY_ROOT, "core", "proxy_report.py")
GATE_CLIENT_TIMEOUT_S = 300


def chapter_name(cfg, value: str) -> str:
    """Validate an optional `--chapter` file name against the book's chapter table."""
    name = os.path.basename(str(value or "").strip())
    known = set(cfg.chapter_numbering())
    if known and name and name not in known:
        raise _errors.ToolError(f"error: unknown chapter {name!r}", 2)
    return name


def _env(root: str) -> dict[str, str]:
    env = dict(os.environ)
    env["BOOK_ROOT"] = os.path.abspath(root)
    env["BOOK_LOG_DIR"] = os.path.join(os.path.abspath(root), "tmp", "benchmark-logs")
    return env


def _run(command: list[str], root: str) -> tuple[int | None, str, str]:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            env=_env(root),
            timeout=GATE_CLIENT_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, "", str(exc)
    return completed.returncode, completed.stdout, completed.stderr


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1][:300] if lines else ""


def read_jsonl(path: str) -> tuple[list[dict], int]:
    """Read JSONL rows and count invalid lines."""
    if not os.path.isfile(path):
        return [], 0
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return [], 0
    rows: list[dict] = []
    invalid = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            invalid += 1
            continue
        if isinstance(item, dict):
            rows.append(item)
        else:
            invalid += 1
    return rows, invalid


def paid_gate_decision(
    root: str,
    round_no: int = 1,
    prior: str = "",
    *,
    chapter: str = "",
    budget: str = "",
    ledger: str = "",
) -> dict:
    """Run the offline paid gate and return its decision payload."""
    command = [sys.executable, PAID_GATE_SCRIPT, "--json", "--round", str(round_no)]
    if prior:
        command += ["--prior", os.path.abspath(prior)]
    if chapter:
        command += ["--chapter", chapter]
    if budget:
        command += ["--budget", os.path.abspath(budget)]
    if ledger:
        command += ["--ledger", os.path.abspath(ledger)]
    code, out, err = _run(command, root)
    try:
        payload = json.loads(out)
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        detail = (err or out or "no output").strip()[-300:]
        return {
            "allowed": False,
            "missing": [f"paid gate unavailable (exit {code}): {detail}"],
        }
    return payload


def write_proxy_report(root: str, out_path: str) -> dict:
    """Run the offline proxy and write its report to `out_path`."""
    target = os.path.abspath(out_path)
    code, out, err = _run(
        [
            sys.executable,
            PROXY_REPORT_SCRIPT,
            "--book",
            os.path.abspath(root),
            "--out",
            target,
            "--json",
        ],
        root,
    )
    return {
        "path": target,
        "exit_code": code,
        "summary": _last_line(err or out),
    }


def protocol_extra(root: str, round_no: int, paid_decision: dict | None, proxy_report: str) -> dict:
    """Optional protocol fields for the benchmark report (gate metadata and proxy)."""
    extra: dict = {}
    if paid_decision is not None:
        extra["paid_gate"] = {
            "round": round_no,
            "allowed": bool(paid_decision.get("allowed")),
            "proxy_report": (paid_decision.get("proxy") or {}).get("report_path"),
            "scope": paid_decision.get("scope"),
            "budget": paid_decision.get("budget"),
        }
    if proxy_report:
        extra["proxy_report"] = write_proxy_report(root, proxy_report)
    return extra
