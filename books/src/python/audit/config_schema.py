#!/usr/bin/env python3
"""Configuration registry gate: every key has a home and a reader.

  UNREGISTERED  a key that the registry (`lib/_defaults/config-schema.json`) does not
                know — a typo, or a key nothing reads
  READERLESS    a registry row with no reader
  DUPLICATE     one key declared in two config files, where the merge order decides

The rules are documented in `docs/managements/configuration.md`.

Usage:
  python audit/config_schema.py
  python audit/config_schema.py --json
Exit 1 on any finding.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config_schema as registry
from lib import _errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)

    problems = registry.findings()
    if args.json:
        print(json.dumps({'count': len(problems), 'findings': problems},
                         ensure_ascii=False, indent=2))
        return 1 if problems else 0

    if not problems:
        print('  配置登记表与配置文件一致')
        return 0
    print(f'配置问题 {len(problems)} 处：')
    for item in problems:
        print(f'  - {item["file"]} [{item["kind"]}] {item["key"]}: {item["detail"]}')
    return 1


if __name__ == '__main__':
    sys.exit(_errors.run(main, sys.argv[1:]))
