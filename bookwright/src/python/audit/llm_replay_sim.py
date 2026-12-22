#!/usr/bin/env python3
"""Run a full offline LLM replay simulation on a temporary copy of a book.

The original book is never written. The copy is given a replay fixture through
BOOKWRIGHT_LLM_REPLAY and measured with the normal benchmark/paid-gate/gates path;
a missing corpus response fails cleanly instead of being fabricated.

Usage:
  python audit/llm_replay_sim.py --book <book-root> --replay <fixture.json> [--out report.json]

Exit codes: 0 simulation passed, 1 benchmark/gates failed or replay missing, 2 usage/environment error.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _errors

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLCHAIN_ROOT = os.path.dirname(os.path.dirname(PY_ROOT))
BENCHMARK = os.path.join(PY_ROOT, "core", "book_benchmark.py")


def _validate_replay(replay: str) -> None:
    try:
        with open(replay, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError) as exc:
        raise _errors.ToolError(f"error: replay fixture unreadable: {exc}", 2) from exc
    responses = payload.get("responses") if isinstance(payload, dict) else None
    if not isinstance(responses, list) or not responses:
        raise _errors.ToolError(
            "error: replay corpus is empty; accumulate real LLM responses before simulation", 1
        )


def _check_report(out: str) -> int:
    try:
        with open(out, encoding="utf-8") as handle:
            raw_report = json.load(handle)
    except (OSError, ValueError) as exc:
        print(f"replay simulation produced no readable report: {exc}", file=sys.stderr)
        return 1
    report: dict = raw_report if isinstance(raw_report, dict) else {}
    raw_metrics = report.get("metrics")
    metrics: dict = raw_metrics if isinstance(raw_metrics, dict) else {}
    raw_llm = metrics.get("llm")
    llm: dict = raw_llm if isinstance(raw_llm, dict) else {}
    if int(llm.get("ledger_rows") or llm.get("rows") or 0) <= 0:
        print("replay simulation made no replayed LLM calls", file=sys.stderr)
        return 1
    rejected = llm.get("rejected_drafts") if "rejected_drafts" in llm else llm.get("rejected")
    if int(rejected or 0) > 0:
        print(f"replay simulation had {rejected} rejected drafts", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--book", required=True, help="source book root; copied before simulation")
    parser.add_argument("--replay", required=True, help="replay fixture JSON (responses list)")
    parser.add_argument("--out", default="", help="benchmark report path (original book untouched)")
    parser.add_argument("--proxy-report", default="", help="optional proxy report path")
    parser.add_argument("--json", action="store_true", help="emit benchmark JSON output")
    args = parser.parse_args(argv)
    book = os.path.abspath(args.book)
    replay = os.path.abspath(args.replay)
    if not os.path.isdir(book):
        raise _errors.ToolError(f"error: book root not found: {book}", 2)
    if not os.path.isfile(replay):
        raise _errors.ToolError(f"error: replay fixture not found: {replay}", 2)
    _validate_replay(replay)
    benchmark_dir = os.path.join(TOOLCHAIN_ROOT, "data", "tmp", "benchmarks")
    out = args.out or os.path.join(benchmark_dir, "llm-replay-sim.json")
    proxy = args.proxy_report or os.path.join(benchmark_dir, "llm-replay-sim-proxy.json")
    with tempfile.TemporaryDirectory(prefix="llm-replay-") as tmp:
        copy = os.path.join(tmp, "books", os.path.basename(book.rstrip(os.sep)) or "book")
        try:
            os.makedirs(os.path.join(tmp, "books"), exist_ok=True)
            os.makedirs(os.path.join(tmp, "data", "config"), exist_ok=True)
            os.makedirs(os.path.join(tmp, "docs"), exist_ok=True)
            for name in ("llm_provider.json", "llm_settings.json", "llm_pricing.json"):
                source = os.path.join(TOOLCHAIN_ROOT, "data", "config", name)
                if os.path.isfile(source):
                    shutil.copy2(source, os.path.join(tmp, "data", "config", name))
            language_dir = os.path.join(TOOLCHAIN_ROOT, "data", "language")
            if os.path.isdir(language_dir):
                shutil.copytree(language_dir, os.path.join(tmp, "data", "language"))
            shutil.copytree(book, copy, symlinks=True)
        except OSError as exc:
            raise _errors.ToolError(f"error: cannot copy book for replay: {exc}", 2) from exc
        env = os.environ.copy()
        env["BOOKWRIGHT_LLM_REPLAY"] = replay
        env["BOOK_ROOT"] = copy
        cmd = [
            sys.executable,
            BENCHMARK,
            "--book",
            copy,
            "--generate",
            "llm",
            "--round",
            "1",
            "--allow-write",
            "--out",
            out,
            "--proxy-report",
            proxy,
        ]
        if args.json:
            cmd.append("--json")
        code = subprocess.call(cmd, env=env)
        return code if code != 0 else _check_report(out)


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
