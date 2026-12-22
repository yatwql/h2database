#!/usr/bin/env python3
"""Run the offline seven-dimension proxy and write its report to the declared path.

`audit/book_proxy.py` is read-only: it computes the seven proxy readings and prints
JSON. A report is an artifact, so the core layer owns writing it, at the path the
proxy names (or `--out`).

Usage:
  python core/proxy_report.py [--book ROOT] [--out PATH] [--json]

Exit codes: 0 proxy passed, 1 proxy or offline gate failed, 2 usage or invalid input.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROXY_SCRIPT = os.path.join(PY_ROOT, "audit", "book_proxy.py")
PROXY_TIMEOUT_S = 300


def run_proxy(root: str, out: str = "") -> tuple[int, dict | None, str, str]:
    command = [sys.executable, PROXY_SCRIPT, "--json"]
    if out:
        command += ["--out", out]
    env = dict(os.environ)
    env["BOOK_ROOT"] = os.path.abspath(root)
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            env=env,
            timeout=PROXY_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 2, None, "", str(exc)
    payload: dict | None = None
    try:
        decoded = json.loads(completed.stdout)
        payload = decoded if isinstance(decoded, dict) else None
    except ValueError as exc:
        return completed.returncode, None, completed.stdout, f"invalid proxy JSON: {exc}"
    return completed.returncode, payload, completed.stdout, completed.stderr


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 passed, 1 failed, 2 usage or invalid input",
    )
    parser.add_argument("--book", default="", help="book root (default: active book)")
    parser.add_argument("--out", default="", help="report path (default: proxy report path)")
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    args = parser.parse_args(argv)
    root = os.path.abspath(args.book) if args.book else _config.resolve_book_root(None)
    if not os.path.isdir(root):
        raise _errors.ToolError(f"error: book root not found: {args.book or root}", 2)
    if args.out and not os.path.isabs(args.out):
        args.out = os.path.abspath(args.out)
    code, payload, stdout, stderr = run_proxy(root, args.out)
    if payload is None:
        raise _errors.ToolError(
            f"error: proxy report unavailable: {stderr or stdout or 'no output'}", 2
        )
    target = args.out or str(payload.get("report_path") or "")
    if not target:
        raise _errors.ToolError("error: proxy report path is empty", 2)
    payload["report_path"] = target
    _fsutil.ensure_dir(target)
    _fsutil.write_text(target, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(
            f"离线七维代理分：{payload['overall']['score']:.1f} / 100"
            f"（{'通过' if payload.get('passed') else '未达标'}）"
        )
        print(f"报告：{target}")
        for line in payload.get("missing") or []:
            print(f"  - {line}")
    return 0 if payload.get("passed") else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
