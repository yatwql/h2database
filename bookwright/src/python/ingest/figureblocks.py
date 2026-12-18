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
  python ingest/figureblocks.py --chapter ch1-topic.md         # print the block
  python ingest/figureblocks.py --chapter ch1-topic.md --write # place it
  python ingest/figureblocks.py --chapter ch1-topic.md --write --json
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _facts, _fsutil, _mdutil, _source_state, figurekit

BLOCK = "deps"
CLOSE = _facts.CONTENTS_END
KINDS = ("deps", "chain")
SECTION = "模块版图"


def inventory() -> dict:
    """The packages the digest recorded, or an empty mapping before the first digest."""
    return _source_state.load(_source_state.inventory_path())


def owned_packages(chapter: str) -> list[str]:
    """Packages this chapter owns (`[chapters.packages]` is the single-owner map)."""
    return sorted(
        {item.split("@", 1)[0] for item in (_config.chapter_packages().get(chapter) or [])}
    )


def render(chapter: str, kind: str = "deps", section: str | None = None) -> list[str]:
    """The block lines for one chapter: `deps` edges, or the calls inside its excerpts."""
    width = int(_config.THRESHOLDS.get("ascii_max_cols", 100))
    if kind == "chain":
        text = _fsutil.read_lines(os.path.join(_config.MANUSCRIPT_DIR, chapter))
        known = figurekit.project_classes(inventory().get("packages") or {})
        steps = figurekit.excerpt_chain(text, section=section, keep=known)
        return figurekit.block("chain", figurekit.fence(figurekit.call_chain(steps, width=width)))
    packages = inventory().get("packages") or {}
    owned = owned_packages(chapter)
    edges = figurekit.dependency_graph(packages, only=owned, width=width)
    return figurekit.block("deps", figurekit.fence(edges))


def place(text: str, lines: list[str], kind: str = "deps") -> str:
    """Replace the block if present, else insert it after the section heading."""
    rows = text.split("\n")
    opener = lines[0]
    if opener in rows:
        start = rows.index(opener)
        end = rows.index(CLOSE, start) if CLOSE in rows[start:] else len(rows) - 1
        return "\n".join(rows[:start] + lines + rows[end + 1 :])
    headings = _mdutil.heading_lines(rows)
    target = next((line for line, _level, title in headings if SECTION in title), None)
    if target is None:
        return "\n".join(rows[:1] + ["", *lines, ""] + rows[1:])
    cursor = target + 1
    while cursor < len(rows) and not rows[cursor].strip():
        cursor += 1
    return "\n".join(rows[:cursor] + lines + [""] + rows[cursor:])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--chapter", required=True, help="manuscript file name")
    parser.add_argument("--kind", default="deps", choices=KINDS, help="which figure to draw")
    parser.add_argument("--section", help="chain only: restrict to one section title")
    parser.add_argument("--write", action="store_true", help="place the block in the chapter")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    path = os.path.join(_config.MANUSCRIPT_DIR, args.chapter)
    if not os.path.isfile(path):
        raise SystemExit(f"error: no manuscript file {args.chapter}")
    lines = render(args.chapter, args.kind, args.section)
    if args.write:
        text = place(_fsutil.read_text(path), lines, args.kind)
        _fsutil.write_text(path, text)

    if args.json:
        print(
            json.dumps(
                {
                    "chapter": args.chapter,
                    "kind": args.kind,
                    "owned": owned_packages(args.chapter),
                    "lines": len(lines),
                    "written": args.write,
                    "block": "\n".join(lines),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    print("\n".join(lines))
    if args.write:
        print(f"\n已写入 {args.chapter}（{len(lines)} 行）")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
