#!/usr/bin/env python3
"""Reader-side metrics: what makes a section hard to follow, measured per chapter.

The gate suite answers "is it there, is it big enough, can it be checked". It does not
answer "can a reader follow it": a section may clear every density floor and still open
with a sentence that says nothing, show code nobody explains, or place a figure the text
never refers to. Six proxies stand in for that, per chapter, and the three weakest are
named — a list to edit from, not a verdict.

Nothing here gates yet: every floor in `style.json [comprehension]` defaults to 0, which
means "report only". `docs/plan/expression-checks/` turns the three judgements that
survive review into floors with a ratchet.

Usage:
  python audit/comprehension.py
  python audit/comprehension.py --json
  python audit/comprehension.py --target 'ch6*.md'
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _fsutil, _mdutil

BASELINE_NAME = 'comprehension'

DEFAULTS = {
    'summary_sentence_chars': 40,   # a longer first sentence is not a summary
    'explain_window': 3,            # lines after a fence where the explanation must sit
    'empty_lead_markers': ('下面', '本节将', '我们来看', '首先', '接下来', '本章将', '让我们'),
    'definition_markers': ('是指', '指的是', '即', '：', ':'),
    'vague_openers': ('其', '该', '此', '这'),
    'prerequisite_marker': '前置知识',
}

METRICS = (
    ('first_sentence_rate', '首句结论率'),
    ('excerpt_explained_rate', '摘录解释率'),
    ('figure_referenced_rate', '图示引用率'),
    ('term_defined_rate', '术语首现定义率'),
    ('single_topic_rate', '段落单一主题率'),
    ('prerequisite_rate', '前置知识点名率'),
)

GLOSSARY_ENTRY_RE = re.compile(r'^- \*\*([^*]+)\*\*', re.MULTILINE)


def settings() -> dict:
    """This book's overrides on top of the built-in defaults (0 floors = report only)."""
    merged = dict(DEFAULTS)
    merged.update({key: value for key, value in (_config.STYLE_POLICY.get('comprehension') or {}).items()
                   if value not in (None, '')})
    return merged


def _rate(ok: int, total: int) -> float:
    return round(ok / total * 100, 1) if total else 0.0


def _first_sentence(text: str) -> str:
    parts = [part for part in _mdutil.SENTENCE_RE.split(text) if part.strip()]
    return parts[0].strip() if parts else ''


def _is_summary(sentence: str, config: dict) -> bool:
    if not sentence or len(sentence) > int(config['summary_sentence_chars']):
        return False
    return not any(sentence.startswith(marker) for marker in config['empty_lead_markers'])


def _prose_line(raw: str) -> bool:
    stripped = raw.strip()
    return bool(stripped) and not stripped.startswith(('#', '|', '---'))


def chapter_blocks(lines: list[str]) -> list[tuple[str, list[str]]]:
    """(chapter title, its lines) split on level-1 headings, in reading order."""
    headings = [row for row in _mdutil.heading_lines(lines) if row[1] == 1]
    blocks: list[tuple[str, list[str]]] = []
    for order, (start, _level, title) in enumerate(headings):
        end = headings[order + 1][0] if order + 1 < len(headings) else len(lines)
        blocks.append((title, lines[start:end]))
    return blocks


def measure_chapter(title: str, lines: list[str], config: dict) -> dict:
    mask = _mdutil.fence_mask(lines)
    headings = [row for row in _mdutil.heading_lines(lines) if row[1] in (2, 3)]

    # 1. every section opens with a sentence that carries a conclusion
    sections = summaries = 0
    for order, (start, _level, _title) in enumerate(headings):
        end = headings[order + 1][0] if order + 1 < len(headings) else len(lines)
        text = ' '.join(raw.strip() for index, raw in enumerate(lines[start + 1:end], start + 1)
                        if not mask[index] and _prose_line(raw))
        if not text:
            continue
        sections += 1
        summaries += 1 if _is_summary(_first_sentence(text), config) else 0

    # 2. an excerpt is explained by a prose line shortly after its closing fence
    ref_re = _mdutil.source_ref_re(tuple(_config.source_suffixes()))
    excerpts = explained = 0
    index = 0
    while index < len(lines):
        if not mask[index] or (index and mask[index - 1]):
            index += 1
            continue
        # an excerpt announces itself either above the fence (prose line with a
        # coordinate) or as the fence's first line (`// File.java:1-2`)
        above = any(ref_re.search(raw) for raw in lines[max(0, index - 4):index])
        inside = index + 1 < len(lines) and bool(ref_re.search(lines[index + 1]))
        header = above or inside
        cursor = index + 1
        while cursor < len(lines) and mask[cursor]:
            cursor += 1
        if header:
            excerpts += 1
            window = lines[cursor:cursor + int(config['explain_window'])]
            if any(_prose_line(raw) and not raw.lstrip().startswith('**图') for raw in window):
                explained += 1
        index = max(cursor, index + 1)

    # 3. every figure is referred to by the prose
    figures = referenced = 0
    for raw in lines:
        caption = _mdutil.FIGURE_CAPTION_RE.match(raw)   # one caption per line, not a document scan
        if not caption:
            continue
        figures += 1
        referenced += 1 if _figure_referenced(caption.group(1), lines) else 0

    # 4. a glossary term's first mention sits in the paragraph that defines it
    terms = _glossary_terms()
    seen = defined = 0
    for term in terms:
        paragraph = _first_paragraph_with(lines, term)
        if paragraph is None:
            continue
        seen += 1
        defined += 1 if any(marker in paragraph for marker in config['definition_markers']) else 0

    # 5. paragraphs carry one topic: they rarely open with a bare pronoun
    paragraphs: list[str] = []
    buffer: list[str] = []
    for cursor, raw in enumerate(lines):
        stripped = raw.strip()
        if mask[cursor] or not stripped or stripped.startswith(('#', '|', '---')):
            if buffer:
                paragraphs.append(''.join(buffer))
                buffer = []
            continue
        buffer.append(stripped)
    if buffer:
        paragraphs.append(''.join(buffer))
    openers = tuple(config['vague_openers'])
    focused = sum(1 for paragraph in paragraphs if not paragraph.lstrip().startswith(openers))

    # 6. the chapter lead names what a reader must already know
    lead = ' '.join(lines[:12])
    prerequisite = 1 if str(config['prerequisite_marker']) in lead else 0

    return {
        'chapter': title,
        'sections': sections,
        'first_sentence_rate': _rate(summaries, sections),
        'excerpts': excerpts,
        'excerpt_explained_rate': _rate(explained, excerpts),
        'figures': figures,
        'figure_referenced_rate': _rate(referenced, figures),
        'terms': seen,
        'term_defined_rate': _rate(defined, seen),
        'paragraphs': len(paragraphs),
        'single_topic_rate': _rate(focused, len(paragraphs)),
        'prerequisite_rate': _rate(prerequisite, 1),
    }


def _figure_referenced(figure_id: str, lines: list[str]) -> bool:
    """Whether the prose says `图 X-Y` anywhere (the caption itself does not count)."""
    needle = f'{_mdutil.FIGURE_LABEL} {figure_id}'
    return any(needle in raw for raw in lines
               if not _mdutil.FIGURE_CAPTION_RE.match(raw))


def _glossary_terms() -> list[str]:
    path = _config.glossary_path()
    if not os.path.isfile(path):
        return []
    return GLOSSARY_ENTRY_RE.findall(_fsutil.read_text(path))


def _first_paragraph_with(lines: list[str], term: str) -> str | None:
    mask = _mdutil.fence_mask(lines)
    paragraph: list[str] = []
    for cursor, raw in enumerate(lines):
        stripped = raw.strip()
        if mask[cursor] or not stripped or stripped.startswith(('#', '|', '---')):
            if term in ''.join(paragraph):
                return ''.join(paragraph)
            paragraph = []
            continue
        paragraph.append(stripped)
    joined = ''.join(paragraph)
    return joined if term in joined else None


GATED = ('first_sentence_rate', 'excerpt_explained_rate', 'figure_referenced_rate')


def floors() -> dict[str, float]:
    """Book-level floors in percent; 0 means "report only" for that metric."""
    configured = _config.STYLE_POLICY.get('comprehension') or {}
    return {key: float(configured.get(key) or 0) for key in GATED}


def summarise(rows: list[dict]) -> dict[str, float]:
    """Book-level rates, weighted by the thing each rate is a share of."""
    def share(ok_key: str, total_key: str) -> float:
        total = sum(int(row.get(total_key) or 0) for row in rows)
        ok = sum(round(row[ok_key] / 100 * int(row.get(total_key) or 0)) for row in rows)
        return _rate(ok, total)

    return {
        'first_sentence_rate': share('first_sentence_rate', 'sections'),
        'excerpt_explained_rate': share('excerpt_explained_rate', 'excerpts'),
        'figure_referenced_rate': share('figure_referenced_rate', 'figures'),
        'term_defined_rate': share('term_defined_rate', 'terms'),
        'single_topic_rate': share('single_topic_rate', 'paragraphs'),
        'prerequisite_rate': share('prerequisite_rate', 'sections'),
    }


def baseline_path() -> str:
    """Where the recorded per-chapter rates live (resolved per call, per edition)."""
    return _baseline.path_for(BASELINE_NAME)


def recorded() -> dict[str, dict[str, float]]:
    payload = _baseline.load_raw(BASELINE_NAME)
    return {str(name): dict(rates) for name, rates in (payload.get('chapters') or {}).items()}


def problems(rows: list[dict], limits: dict[str, float] | None = None) -> list[str]:
    """Book-level floors and the per-chapter ratchet: what got worse, and where."""
    limits = floors() if limits is None else limits
    book = summarise(rows)
    out: list[str] = []
    for key, label in METRICS:
        floor = limits.get(key, 0)
        if not floor:
            continue
        if book[key] < floor:
            out.append(f'全书{label} {book[key]:.1f}% < 下限 {floor:.1f}%')
    known = recorded()
    for row in rows:
        previous = known.get(row['chapter']) or {}
        for key, label in METRICS:
            if key not in previous:
                continue
            if row[key] + 0.05 < float(previous[key]):
                out.append(f'{row["chapter"]}：{label} {row[key]:.1f}% '
                           f'< 记录值 {float(previous[key]):.1f}%')
    return out


def obstacles(metrics: dict) -> list[tuple[str, float]]:
    """The three weakest rates of one chapter, weakest first."""
    return sorted(((label, metrics[key]) for key, label in METRICS), key=lambda item: item[1])[:3]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--check', action='store_true',
                        help='judge the book-level floors and the per-chapter ratchet')
    parser.add_argument('--update-baseline', action='store_true',
                        help='record the current per-chapter rates (the ratchet)')
    parser.add_argument('--target', metavar='GLOB', help='restrict to matching manuscript files')
    args = parser.parse_args(argv)

    config = settings()
    if args.target:
        import glob  # noqa: PLC0415 - only the CLI needs it

        paths = sorted(glob.glob(os.path.join(_config.MANUSCRIPT_DIR, args.target)))
    else:
        paths = _config.chapter_files(include_cover=False)

    rows: list[dict] = []
    for path in paths:
        if not os.path.isfile(path):
            continue
        lines = _fsutil.read_lines(path)
        for title, block in chapter_blocks(lines):
            row = measure_chapter(title, block, config)
            row['file'] = os.path.basename(path)
            rows.append(row)

    if args.update_baseline:
        _baseline.save_at(
            baseline_path(),
            {'chapters': {row['chapter']: {key: row[key] for key, _label in METRICS}
                          for row in rows}},
            note='Recorded reader-side rates. The ratchet only rises.',
            gate=BASELINE_NAME, kind='records', keyed_by='chapter',
        )
        print(f'已记录 {len(rows)} 章的读者侧读数 → {os.path.relpath(baseline_path(), _config.BOOK_ROOT)}')
        return 0

    if args.check:
        found = problems(rows)
        if args.json:
            print(json.dumps({'count': len(found), 'problems': found,
                              'book': summarise(rows), 'floors': floors()},
                             ensure_ascii=False, indent=2))
            return 1 if found else 0
        book = summarise(rows)
        for key, label in METRICS:
            floor = floors().get(key, 0)
            marker = f'（下限 {floor:.1f}%）' if floor else '（只报数）'
            print(f'  {label:<10} {book[key]:>6.1f}% {marker}')
        if found:
            print(f'\n读者侧问题 {len(found)} 处：')
            for problem in found:
                print(f'  - {problem}')
            return 1
        print('\n✅ 读者侧读数不低于下限与记录值')
        return 0

    if args.json:
        print(json.dumps({'chapters': rows}, ensure_ascii=False, indent=2))
        return 0

    if not rows:
        print('  没有可度量的章节')
        return 0
    print(f'读者侧度量：{len(rows)} 章（阈值默认 0 = 只报数）\n')
    print('  ' + f'{"章":<18}' + '  '.join(f'{label:>8}' for _key, label in METRICS))
    for row in rows:
        cells = '  '.join(f'{row[key]:>8.1f}' for key, _label in METRICS)
        print('  ' + f'{row["chapter"][:16]:<18}' + cells)
    print('\n每章最弱三项（修改入口）：')
    for row in rows:
        weak = '、'.join(f'{label} {value:.0f}%' for label, value in obstacles(row))
        print(f'  {row["chapter"][:16]:<18} {weak}')
    return 0


if __name__ == '__main__':
    sys.exit(_errors.run(main, sys.argv[1:]))
