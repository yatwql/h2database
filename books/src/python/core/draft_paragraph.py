#!/usr/bin/env python3
"""Draft one paragraph with the model and leave it as a proposal — never as manuscript.

The pipeline this closes:

  lib/reader.py        which chapter is weakest, and in what
  this tool            one prompt, one reply, contract-checked, written to a proposal file
  core/apply_proposal  the valve: contract + fact anchor + re-measurement, then the file

Facts travel with the prompt and with the proposal: the model may phrase what the
measurement found, it may not introduce numbers. A reply that breaks the contract is
dropped here (the deterministic text would stand in during ingest); a reply that passes
still has to pass the valve.

Usage:
  python core/draft_paragraph.py --weakest --task lead
  python core/draft_paragraph.py --chapter ch6-3-query-algorithms.md --section '6.15 延展阅读'
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _llm, _llm_contract, _llm_prompts, _mdutil, reader

PACKAGE_RE = re.compile(r'\b(?:[a-z][a-z0-9_]*\.)+([A-Za-z][\w]*)')


def chapter_facts(lines: list[str], title: str) -> dict:
    """The numbers a drafted paragraph may quote, all measured from the chapter."""
    text = '\n'.join(lines)
    packages = PACKAGE_RE.findall(text)
    counts: dict[str, int] = {}
    for name in packages:
        counts[name] = counts.get(name, 0) + 1
    top = max(counts, key=lambda name: counts[name]) if counts else ''
    return {
        'pkgs': len(counts),
        'lines': len(lines),
        'title': title,
        'top': top,
    }


def pick_chapter(name: str | None, weakest: bool) -> str:
    """The manuscript file to draft for, resolved from `--chapter` or the metrics."""
    if name:
        path = os.path.join(_config.MANUSCRIPT_DIR, name)
        if not os.path.isfile(path):
            raise SystemExit(f'error: no manuscript file {name}')
        return path
    if not weakest:
        raise SystemExit('error: pass --chapter <file> or --weakest')
    worst: tuple[float, str] | None = None
    for path in _config.chapter_files(include_cover=False):
        lines = _fsutil.read_lines(path)
        for title, block in reader.chapter_blocks(lines):
            row = reader.measure_chapter(title, block, reader.settings())
            score = sum(row[key] for key in reader.GATED)
            if worst is None or score < worst[0]:
                worst = (score, path)
    if worst is None:
        raise SystemExit('error: no chapters to measure')
    return worst[1]


def anchors(lines: list[str], limit: int = 3) -> list[str]:
    """Existing `file:line` references in the chapter — what a draft may cite."""
    ref_re = _mdutil.source_ref_re(tuple(_config.source_suffixes()))
    found: list[str] = []
    for raw in lines:
        for match in ref_re.finditer(raw):
            value = match.group(0)
            if value not in found:
                found.append(value)
            if len(found) >= limit:
                return found
    return found


def _default_section(lines: list[str], task: str) -> str:
    """Which section a draft targets when the caller names none.

    A summary goes to the section the language pack calls `summary` (本章小结); a lead
    goes to the first section under the H1 — replacing the H1's own body would draft
    over a whole chapter, which the valve would refuse on the re-measurement anyway.
    """
    headings = _mdutil.heading_lines(lines)
    if task == 'summary':
        wanted = str((_config.language().get('sections') or {}).get('summary') or '')
        for _line, _level, title in headings:
            if wanted and wanted in title:
                return title
    for _line, level, title in headings:
        if level >= 2:
            return title
    return ''


def section_lines(lines: list[str], section: str | None, task: str = 'lead') -> tuple[str, str]:
    """(section title, its current text): the named one, or the default for the task."""
    headings = _mdutil.heading_lines(lines)
    wanted = (section or _default_section(lines, task)).strip()
    if not wanted:
        raise SystemExit(f'error: no section to draft for in {os.path.basename(lines[0])}')
    for index, (line, level, title) in enumerate(headings):
        if wanted and wanted not in title:
            continue
        end = len(lines)
        for later, later_level, _title in headings[index + 1:]:
            if later_level <= level:
                end = later
                break
        body = '\n'.join(lines[line + 1:end]).strip()
        return title, body
    raise SystemExit(f'error: section {section!r} not found in {os.path.basename(lines[0])}')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    parser.add_argument('--chapter', help='manuscript file name to draft for')
    parser.add_argument('--weakest', action='store_true', help='draft for the weakest chapter')
    parser.add_argument('--section', help='section title to replace (default: the last section)')
    parser.add_argument('--task', default='lead', choices=('lead', 'summary'))
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)

    path = pick_chapter(args.chapter, args.weakest)
    lines = _fsutil.read_lines(path)
    title, current = section_lines(lines, args.section, args.task)
    facts = chapter_facts(lines, title)

    prompt = _llm_prompts.render(args.task, facts)
    cited = anchors(lines)
    # the gate judges the first sentence's length; say so instead of letting a draft fail
    limit = int(reader.settings()['summary_sentence_chars'])
    instruction = (f'\n\n第一句不超过 {limit} 字（引用出处不计入长度），并且先给结论，'
                   '不要用「下面」「本节将」开头。')
    if cited:
        instruction += ('\n\n必须引用下面其中一处出处（原样照抄，二选一即可）：'
                        + '、'.join(f'`{value}`' for value in cited))
    if current:
        instruction += f'\n\n现有文字（要替换的就是它，只输出替换文字）：\n{current[:1200]}\n'
    else:
        instruction += '\n' 
    reply = _llm.complete(prompt + instruction, scenario='chapter-draft')
    accepted = _llm_contract.enforce(args.task, prompt, reply, facts)
    if not accepted:
        message = '模型回稿未通过契约，未生成提案'
        if args.json:
            print(json.dumps({'proposal': None, 'reason': message}, ensure_ascii=False))
        else:
            print(message)
        return 1

    proposal = {
        'task': args.task,
        'file': os.path.basename(path),
        'section': title,
        'text': accepted.strip(),
        'facts': facts,
    }
    folder = os.path.join(_config.tmp_dir(), 'llm', os.path.splitext(os.path.basename(path))[0])
    _fsutil.ensure_dir(os.path.join(folder, 'proposal.json'))
    target = os.path.join(folder, f'{args.task}.json')
    _fsutil.dump_json(target, proposal)

    if args.json:
        print(json.dumps({'proposal': target, 'facts': facts}, ensure_ascii=False))
        return 0
    print(f'提案已生成：{os.path.relpath(target, _config.BOOK_ROOT)}')
    print(f'  章节 {proposal["file"]} · 小节 {title} · 事实 {facts}')
    print(f'  下一步：python books/src/python/core/apply_proposal.py '
          f'{os.path.relpath(target, _config.BOOK_ROOT)} --dry-run')
    return 0


if __name__ == '__main__':
    sys.exit(_errors.run(main, sys.argv[1:]))
