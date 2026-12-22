#!/usr/bin/env python3
"""Export recorded LLM responses as an offline replay fixture.

Usage:
  python audit/llm_corpus.py --book <book-root> --out <fixture.json> [--json]

Exit codes: 0 exported (even when zero recorded responses), 2 usage/book error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _errors, _llm_replay


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--book", required=True, help="book root containing state/llm-ledger.jsonl")
    parser.add_argument("--out", required=True, help="output replay fixture JSON path")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not os.path.isdir(args.book):
        raise _errors.ToolError(f"error: book root not found: {args.book}", 2)
    try:
        meta = _llm_replay.export_corpus(args.book, args.out)
    except ValueError as exc:
        raise _errors.ToolError(f"error: {exc}", 2) from exc
    if args.json:
        print(json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(
            f"回放语料导出：accepted={meta['accepted']} rejected={meta['rejected']} "
            f"missing_files={meta['missing_files']} -> {args.out}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
