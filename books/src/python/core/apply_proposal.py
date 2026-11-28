#!/usr/bin/env python3
"""Apply a drafted paragraph only after three checks pass — the valve for LLM output.

An LLM may draft; it may not decide. A proposal is a JSON file naming one section and the
text that should replace it, and this tool is the only way that text reaches the
manuscript:

  CONTRACT   `[llm_tasks]` — length, single paragraph, digits that were not supplied
  ANCHOR     the text must cite something checkable (a `file:line`, a `Class.method(`)
  MEASURE    the target chapter's reader-side rates may not fall (lib/reader.py)

A proposal that fails any of them is left where it was, with the reason printed. Nothing
is applied silently, and `--dry-run` shows the replacement without touching the file.

Proposal shape:

  {"task": "lead", "file": "ch1-2-architecture.md", "section": "1.5 常见误区",
   "text": "…", "facts": {"pkgs": 58, "lines": 232284, "title": "…"}}

Usage:
  python core/apply_proposal.py data/tmp/llm/ch1/lead.json --dry-run
  python core/apply_proposal.py data/tmp/llm/ch1/lead.json
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _llm_contract, _mdutil, reader


def load(path: str) -> dict:
    """The proposal file, or a clean exit naming what is wrong with it."""
    if not os.path.isfile(path):
        raise SystemExit(f'error: no proposal at {path}')
    try:
        payload = json.loads(_fsutil.read_text(path))
    except ValueError as exc:
        raise SystemExit(f'error: {path} is not valid JSON: {exc}') from exc
    for field in ('task', 'file', 'text'):
        if not payload.get(field):
            raise SystemExit(f'error: {path} is missing "{field}"')
    return payload


def target_path(name: str) -> str:
    path = os.path.normpath(os.path.join(_config.MANUSCRIPT_DIR, name))
    root = os.path.normpath(_config.MANUSCRIPT_DIR)
    if not path.startswith(root + os.sep):
        raise SystemExit(f'error: {name} is not a manuscript file')
    if not os.path.isfile(path):
        raise SystemExit(f'error: no manuscript file {name}')
    return path


def paragraph_span(lines: list[str], section: str) -> tuple[int, int]:
    """(start, end) of the first paragraph inside a section: what a draft replaces.

    A draft is one paragraph, so exactly one paragraph is swapped: the section keeps its
    subsections, its listings and its neighbours. Replacing a whole section body would
    let a one-sentence proposal delete structure, which the re-measurement then catches —
    better to not offer that reach in the first place.
    """
    headings = _mdutil.heading_lines(lines)
    wanted = (section or '').strip()
    heading = next((row for row in headings if not wanted or wanted in row[2]), None)
    if heading is None:
        raise SystemExit(f'error: section {section!r} not found')
    line, level, _title = heading
    end_of_section = len(lines)
    for later, later_level, _later_title in headings[headings.index(heading) + 1:]:
        if later_level <= level:
            end_of_section = later
            break
    mask = _mdutil.fence_mask(lines)
    start = line + 1
    while start < end_of_section and (mask[start] or not lines[start].strip()
                                      or lines[start].lstrip().startswith(('#', '|'))):
        start += 1
    if start >= end_of_section:
        return line + 1, line + 1          # an empty section: the draft becomes its first text
    end = start
    while end < end_of_section and lines[end].strip() and not mask[end]:
        end += 1
    return start, end


def fact_anchor(text: str) -> str:
    """The first checkable reference in `text`, or '' when there is none."""
    ref = _mdutil.source_ref_re(tuple(_config.source_suffixes())).search(text)
    if ref:
        return ref.group(0)
    symbol = _mdutil.SYMBOL_RE.search(text)
    return symbol.group(0) if symbol else ''


def chapter_rates(lines: list[str], section: str) -> dict:
    """Reader-side rates of the chapter that owns `section`."""
    start, _end = paragraph_span(lines, section)
    for title, block in reader.chapter_blocks(lines):
        if start >= 0 and title and block and lines[start - 1] in block:
            return reader.measure_chapter(title, block, reader.settings())
    title, block = reader.chapter_blocks(lines)[0]
    return reader.measure_chapter(title, block, reader.settings())


def check(proposal: dict, path: str) -> list[str]:
    """Every reason this proposal may not be applied; empty means it may."""
    problems = list(_llm_contract.check(proposal['task'], proposal['text'],
                                        proposal.get('facts') or {}))
    if not fact_anchor(proposal['text']):
        problems.append('no fact anchor: the text cites neither `file:line` nor `Class.method(`')
    return problems


def measure_drop(before: dict, after: dict) -> list[str]:
    """Gated rates that the rewrite would lower."""
    dropped: list[str] = []
    for key in reader.GATED:
        label = dict(reader.METRICS)[key]
        if after[key] + 0.05 < before[key]:
            dropped.append(f'{label} {before[key]:.1f}% → {after[key]:.1f}%')
    return dropped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    parser.add_argument('proposal')
    parser.add_argument('--dry-run', action='store_true', help='show the replacement only')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)

    proposal = load(args.proposal)
    path = target_path(proposal['file'])
    lines = _fsutil.read_lines(path)
    start, end = paragraph_span(lines, proposal.get('section') or '')

    problems = check(proposal, path)
    updated = lines[:start] + [proposal['text'].strip(), ''] + lines[end:]
    if not problems:
        before = chapter_rates(lines, proposal.get('section') or '')
        after = chapter_rates(updated, proposal.get('section') or '')
        problems += measure_drop(before, after)

    diff = ''.join(difflib.unified_diff(lines, updated, fromfile=proposal['file'],
                                        tofile=proposal['file'], n=1))
    if args.json:
        print(json.dumps({'applied': False, 'problems': problems, 'diff': diff},
                         ensure_ascii=False, indent=2))
        return 1 if problems else 0

    if problems:
        print(f'提案未采用（{len(problems)} 项未通过）：')
        for problem in problems:
            print(f'  - {problem}')
        return 1
    if args.dry_run:
        print(diff)
        return 0

    backup = os.path.join(_config.tmp_dir(), 'proposal-backup', os.path.basename(path))
    _fsutil.ensure_dir(backup)
    _fsutil.write_text(backup, '\n'.join(lines))
    _fsutil.write_text(path, '\n'.join(updated))
    print(f'已采用提案：{proposal["file"]}（备份 {os.path.relpath(backup, _config.BOOK_ROOT)}）')
    return 0


if __name__ == '__main__':
    sys.exit(_errors.run(main, sys.argv[1:]))
