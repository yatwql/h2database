#!/usr/bin/env python3
"""Write the file-length ledger: the numbers a person should not be transcribing.

`docs/managements/review-findings.md` carries a growth table — one row per file that
once outgrew its budget, with its measured length. The gate compares each row against
the measurement and complains when a file has grown past the threshold without the row
following, but the gate may not edit the document: a gate measures and judges, while
changing a management document is an edit somebody asked for.

The measurement itself is `lib/_file_length.py`, the same one the gate reads, so the
number written here and the number judged there cannot disagree.

Usage:
  python core/ledger.py            # rewrite every registered length
  python core/ledger.py --dry-run  # say how many rows would change
"""

from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _file_length, _fsutil


def update_ledger(book_root: str | None = None, dry_run: bool = False) -> int:
    """Rewrite every registered length with the measurement; returns rows updated."""
    root = book_root or _config.TOOLCHAIN_ROOT
    path = os.path.join(root, _file_length.ledger_rel())
    if not os.path.isfile(path):
        return 0
    lengths = _file_length.measured(book_root)
    text = _fsutil.read_text(path)
    updated = 0

    def rewrite(match: re.Match) -> str:
        nonlocal updated
        name = match.group(2)
        if name not in lengths:
            return match.group(0)
        updated += 1
        return f"{match.group(1)}{name}{match.group(3)}{lengths[name]}{match.group(5)}"

    new_text = _file_length.LEDGER_ROW_RE.sub(rewrite, text)
    if not dry_run and new_text != text:
        _fsutil.write_text(path, new_text)
    if not dry_run:
        _file_length.write_state(book_root, lengths)
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--dry-run", action="store_true", help="report, do not write")
    args = parser.parse_args(argv)
    count = update_ledger(dry_run=args.dry_run)
    verb = "会更新" if args.dry_run else "已更新"
    print(f"{verb}台账 {count} 行")
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
