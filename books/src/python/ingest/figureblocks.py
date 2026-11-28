#!/usr/bin/env python3
"""Write a generated diagram into a chapter, or print it.

The dependency figure is drawn by `lib/figurekit.py` from the source inventory
(`depends_on` counts) and `[chapters.packages]` (which packages the chapter owns), then
placed inside a `<!-- generated:figure:deps -->` block. A second run replaces that block
and touches nothing else, so `make.py build` stays byte-identical when the tree did not
move.

The caption and the bridging sentence stay in the manuscript: a generated block carries
the edges, not the prose that explains them.

Usage:
  python ingest/figureblocks.py --chapter ch3-packages.md          # print the block
  python ingest/figureblocks.py --chapter ch3-packages.md --write  # place it
  python ingest/figureblocks.py --chapter ch3-packages.md --write --json
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdutil, _source_state, figurekit

BLOCK = 'deps'
OPEN = f'<!-- generated:figure:{BLOCK} -->'
CLOSE = '<!-- /generated -->'
SECTION = '模块版图'


def inventory() -> dict:
    """The packages the digest recorded, or an empty mapping before the first digest."""
    return _source_state.load(_source_state.inventory_path())


def owned_packages(chapter: str) -> list[str]:
    """Packages this chapter owns (`[chapters.packages]` is the single-owner map)."""
    return sorted((_config.chapter_packages() or {}).get(chapter) or [])


def render(chapter: str) -> list[str]:
    """The block lines for one chapter: fence, edges, markers."""
    packages = inventory().get('packages') or {}
    owned = owned_packages(chapter)
    width = int(_config.THRESHOLDS.get('ascii_max_cols', 100))
    edges = figurekit.dependency_graph(packages, only=owned, width=width)
    return figurekit.block(BLOCK, figurekit.fence(edges))


def place(text: str, lines: list[str]) -> str:
    """Replace the block if present, else insert it after the section heading."""
    rows = text.split('\n')
    if OPEN in rows:
        start = rows.index(OPEN)
        end = rows.index(CLOSE, start) if CLOSE in rows[start:] else len(rows) - 1
        return '\n'.join(rows[:start] + lines + rows[end + 1:])
    headings = _mdutil.heading_lines(rows)
    target = next((line for line, _level, title in headings if SECTION in title), None)
    if target is None:
        return '\n'.join(rows[:1] + ['', *lines, ''] + rows[1:])
    cursor = target + 1
    while cursor < len(rows) and not rows[cursor].strip():
        cursor += 1
    return '\n'.join(rows[:cursor] + lines + [''] + rows[cursor:])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    parser.add_argument('--chapter', required=True, help='manuscript file name')
    parser.add_argument('--write', action='store_true', help='place the block in the chapter')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)

    path = os.path.join(_config.MANUSCRIPT_DIR, args.chapter)
    if not os.path.isfile(path):
        raise SystemExit(f'error: no manuscript file {args.chapter}')
    lines = render(args.chapter)
    if args.write:
        text = place(_fsutil.read_text(path), lines)
        _fsutil.write_text(path, text)

    if args.json:
        print(json.dumps({'chapter': args.chapter, 'owned': owned_packages(args.chapter),
                          'lines': len(lines), 'written': args.write,
                          'block': '\n'.join(lines)}, ensure_ascii=False, indent=2))
        return 0
    print('\n'.join(lines))
    if args.write:
        print(f'\n已写入 {args.chapter}（{len(lines)} 行）')
    return 0


if __name__ == '__main__':
    sys.exit(_errors.run(main, sys.argv[1:]))
