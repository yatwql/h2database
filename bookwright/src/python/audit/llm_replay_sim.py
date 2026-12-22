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
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCHMARK = os.path.join(PY_ROOT, "core", "book_benchmark.py")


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
    out = args.out or _config.toolchain_path("data", "tmp", "benchmarks", "llm-replay-sim.json")
    proxy = args.proxy_report or _config.toolchain_path(
        "data", "tmp", "benchmarks", "llm-replay-sim-proxy.json"
    )
    with tempfile.TemporaryDirectory(prefix="bookwright-replay-") as tmp:
        copy = os.path.join(tmp, os.path.basename(book.rstrip(os.sep)) or "book")
        shutil.copytree(book, copy, symlinks=True)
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
        return subprocess.call(cmd, env=env)


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
