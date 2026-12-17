#!/usr/bin/env python3
"""One book's content gates: build unless told not to, then the content category.

`scripts/check-book.sh` / `.ps1` are thin wrappers over this module; a book's CI job
runs the same command. The children go through `core.actions._make`, which streams
their output as it arrives — the same seam the channel actions use.

Usage:
  python core/check_book.py [--no-build] [make.py check args...]

Exit codes: 0 pass; 1 fail; 2 usage error.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _errors

from core import actions


def _stream(line: str) -> None:
    print(line, flush=True)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in ("-h", "--help"):
        print((__doc__ or "").splitlines()[0])
        return 0
    build = "--no-build" not in args
    extra = [arg for arg in args if arg != "--no-build"]
    if build:
        # the structure gate compares chapters against the merged document: judging a
        # merge built from someone else's edit reports content failures that are not there
        code, _output = actions._make("build", on_line=_stream)
        if code:
            return code
    code, _output = actions._make(
        "check", "--category", "content", "--keep-going", *extra, on_line=_stream
    )
    return code


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
