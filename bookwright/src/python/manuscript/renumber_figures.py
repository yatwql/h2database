#!/usr/bin/env python3
"""Renumber a chapter's figures to 1…N in reading order, with a verified write.

A chapter's figures were numbered in place by whoever wrote each section, so six
chapters in this book carry two interleaved series (7-1…7-5, 7-65, 7-6, 7-66, 7-8…).
Renumbering by hand went wrong twice — a caption rewritten next to the wrong fence, a
reference left pointing at an old number — so the operation lives in
`lib/figurenumbers.py`: it plans, it verifies the plan against the same shapes the content
gate reads, and it writes only what it could verify. That module is the pass and this file
is the command, because `manuscript/diagram_assets.py --regenerate` runs the same pass
after it writes figures and a layer may not import its sibling.

Rewritten: caption numbers, `图 C-N` references outside fences, the prose lead-in of a
fence (a line that *starts* with 「如图 C-N 所示」), and asset file names. Inside the art
itself nothing changes — those numbers are part of the drawing.

Usage:
  python manuscript/renumber_figures.py            # plan only
  python manuscript/renumber_figures.py --json
  python manuscript/renumber_figures.py --write    # apply (refuses an unverified plan)
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _errors, _fsutil
from lib.figurenumbers import (  # noqa: F401 - re-exported: this command's own surface
    FENCE,
    IMAGE,
    LEAD_IN,
    captions_in,
    chapters_by_file,
    fence_mask,
    reading_order,
    rewrite,
    split_id,
    summary,
    verify,
)
from lib.figurenumbers import (
    renumber as plan,
)


def main(argv: list[str] | None = None) -> int:
    _fsutil.pin_stdout_utf8()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--write", action="store_true", help="apply a verified plan")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    report = plan(write=args.write)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(summary(report, args.write))
    return 0 if report["verified"] else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main))
