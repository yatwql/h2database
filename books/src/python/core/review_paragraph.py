#!/usr/bin/env python3
"""Cross-review one written section with the model, and keep only findings it can prove.

The gates answer "is it there, is it big enough, can it be checked". They cannot answer
"does the argument hold": a section can clear every floor and still jump from claim to
conclusion, use a term three paragraphs before defining it, or show an example that never
lands. This tool asks the model for exactly those findings — and for nothing the gates
already count.

It is read-only by construction: the manuscript is only read, findings go to
`data/tmp/llm/review/<chapter>.json`, and no gate verdict or baseline is touched. A finding
is kept only when its `quote` appears verbatim in the chapter text, so a claim about a
sentence nobody wrote is dropped instead of reported; every call is recorded in the ledger
`data/state/llm-ledger.jsonl`, accepted or not.

Usage:
  python core/review_paragraph.py --weakest
  python core/review_paragraph.py --chapter ch6-3-query-algorithms.md
  python core/review_paragraph.py --chapter ch6-3-query-algorithms.md --section '6.15 延展阅读'

Exit codes: 0 the review ran (findings are advisory, an empty result is a valid answer),
1 the model output could not be used, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _llm, _llm_contract, _mdutil, reader

TASK = 'review'
# One review is one prompt: a chapter is cut here rather than sent whole.
TEXT_LIMIT = 6000
FIELDS = ('section', 'quote', 'reason', 'evidence')

_fsutil.pin_stdout_utf8()


def pick_chapter(name: str | None, weakest: bool) -> str:
    """The manuscript file to review, resolved from `--chapter` or the reader rates."""
    if name:
        path = os.path.join(_config.MANUSCRIPT_DIR, name)
        if not os.path.isfile(path):
            raise _errors.ToolError(f'error: no manuscript file {name}', 2)
        return path
    if not weakest:
        raise _errors.ToolError('error: pass --chapter <file> or --weakest', 2)
    worst: tuple[float, str] | None = None
    for path in _config.chapter_files(include_cover=False):
        lines = _fsutil.read_lines(path)
        for title, block in reader.chapter_blocks(lines):
            row = reader.measure_chapter(title, block, reader.settings())
            score = sum(row[key] for key in reader.GATED)
            if worst is None or score < worst[0]:
                worst = (score, path)
    if worst is None:
        raise _errors.ToolError('error: no chapters to measure', 2)
    return worst[1]


def target_text(path: str, lines: list[str], section: str | None,
                limit: int = TEXT_LIMIT) -> dict:
    """What gets reviewed: the named section, else the whole chapter body.

    `text` is cut at `limit` characters so one review stays one prompt; `truncated` says so
    in the prompt rather than letting the model believe it saw the end of the section. The
    verbatim check runs against the whole chapter, so a quote from the cut part still counts.
    """
    headings = _mdutil.heading_lines(lines)
    chapter = next((title for _line, level, title in headings if level == 1), '')
    if section:
        for index, (line, level, title) in enumerate(headings):
            if section not in title:
                continue
            end = len(lines)
            for later, later_level, _later_title in headings[index + 1:]:
                if later_level <= level:
                    end = later
                    break
            body = '\n'.join(lines[line + 1:end]).strip()
            return _bounded(os.path.basename(path), chapter, title, body, limit)
        raise _errors.ToolError(
            f'error: section {section!r} not found in {os.path.basename(path)}', 2)
    start = headings[0][0] + 1 if headings and headings[0][1] == 1 else 0
    body = '\n'.join(lines[start:]).strip()
    return _bounded(os.path.basename(path), chapter, chapter, body, limit)


def _bounded(name: str, chapter: str, section: str, body: str, limit: int) -> dict:
    return {'file': name, 'chapter': chapter, 'section': section,
            'text': body[:limit], 'truncated': len(body) > limit}


def reader_context(lines: list[str]) -> dict:
    """The measured context the prompt carries: gated reader rates and the floors they miss."""
    config = reader.settings()
    rows: list[dict] = []
    for title, block in reader.chapter_blocks(lines):
        row = reader.measure_chapter(title, block, config)
        rows.append({'chapter': title, **{key: row[key] for key in reader.GATED}})
    floors = reader.floors()
    labels = dict(reader.METRICS)
    below = [f'{row["chapter"]} · {labels[key]} {row[key]:.1f}% < 下限 {floor:.1f}%'
             for row in rows
             for key in reader.GATED
             if (floor := floors.get(key, 0)) and row[key] < floor]
    return {'rows': rows, 'floors': floors, 'labels': labels, 'below': below}


def build_prompt(target: dict, context: dict) -> str:
    """The whole prompt: what to review, what was measured, and what not to report."""
    labels = context['labels']
    measured = '\n'.join(
        f'  · {row["chapter"]}：' + '，'.join(f'{labels[key]} {row[key]:.1f}%'
                                             for key in reader.GATED)
        for row in context['rows'])
    cut = (f'\n（正文过长，只截取了前 {len(target["text"])} 字。）' if target['truncated'] else '')
    return f"""你在替一本书做读者视角的交叉评审：脚本判「有没有、够不够」，你判「说不说得通」。

要评审的是《{target['chapter']}》的「{target['section']}」一节，只读，不要改写，也不要给替代文字。

读者侧读数（脚本已测得，越低越差）：
{measured}
低于下限的项：{'；'.join(context['below']) or '无'}

正文：
<<<
{target['text']}
>>>

只报脚本测不到的问题：
- 论证跳跃：一句直接引出结论，中间那一步没写；
- 没有解释的断言：说「这是关键」「因此更快」，却不说是怎么知道的；
- 落不到实处的例子：给了代码或例子，却没说明它说明了什么；
- 先用后定义的术语：术语在解释之前就被当作已知；
- 衔接断裂：段落之间没有承接，读者不知道为何转到这里。

脚本已经在管的（字数、句长、图号、图注句式、坐标能否解析、坐标密度、术语覆盖率、图表数量）
不要报，报了也不算。

每条一个 JSON 对象，字段固定：
{{"section": "小节标题", "quote": "正文原文，逐字照抄，不得改写", "reason": "读者会卡在哪里", \
"evidence": "你据以判断的正文线索，能带坐标就带"}}

只输出 JSON 数组，不要前言后语；没有问题就输出 []。{cut}
"""


def parse_findings(reply: str) -> list[dict] | None:
    """The findings a reply carries, or None when it cannot be read as findings at all.

    The array is located rather than trusting the whole reply: models wrap JSON in fences
    and in one line of prose often enough that requiring a bare array would waste calls.
    """
    start, end = reply.find('['), reply.rfind(']')
    if start < 0 or end <= start:
        return None
    try:
        payload = json.loads(reply[start:end + 1])
    except json.JSONDecodeError:
        return None
    if isinstance(payload, dict):
        payload = payload.get('findings')
    if not isinstance(payload, list):
        return None
    return [item for item in payload if isinstance(item, dict)]


def _flat(text: object) -> str:
    """Text with every run of whitespace flattened to one space, for quote matching."""
    return ' '.join(str(text).split())


def verify(findings: list[dict], text: str) -> tuple[list[dict], int]:
    """Keep the findings whose quote is in the text verbatim; count the rest.

    Whitespace is flattened on both sides so a quote that crosses a line break still
    matches; nothing else is forgiven, because a paraphrase is a claim about a sentence
    the manuscript does not contain.
    """
    body = _flat(text)
    kept: list[dict] = []
    dropped = 0
    for item in findings:
        quote = _flat(item.get('quote') or '')
        if not quote or quote not in body:
            dropped += 1
            continue
        kept.append({key: str(item.get(key) or '') for key in FIELDS})
    return kept, dropped


def output_path(path: str) -> str:
    """Where the findings land: scratch space, never the manuscript."""
    stem = os.path.splitext(os.path.basename(path))[0]
    return os.path.join(_config.tmp_dir(), 'llm', 'review', f'{stem}.json')


def write_review(target: dict, kept: list[dict], dropped: int, context: dict,
                 prompt: str) -> str:
    """Write the review file and return its path.

    `prompt` is stored as the same digest the ledger uses, so one file and one ledger row
    can be read against each other; the prompt text itself stays in neither.
    """
    payload = {**{key: target[key] for key in ('file', 'chapter', 'section', 'truncated')},
               'prompt': _llm_contract.digest(prompt),
               'rates': context['rows'], 'below': context['below'],
               'findings': kept, 'dropped': dropped}
    path = output_path(target['file'])
    _fsutil.ensure_dir(path)
    _fsutil.dump_json(path, payload)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    parser.add_argument('--chapter', help='manuscript file name to review')
    parser.add_argument('--weakest', action='store_true', help='review the weakest chapter')
    parser.add_argument('--section', help='section title to review (default: the whole chapter)')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)

    path = pick_chapter(args.chapter, args.weakest)
    lines = _fsutil.read_lines(path)
    target = target_text(path, lines, args.section)
    context = reader_context(lines)
    prompt = build_prompt(target, context)

    try:
        reply = _llm.complete(prompt, scenario=TASK)
    except _llm.LLMError as exc:
        # the ledger keeps digests, not provider payloads: the cause goes to stderr, the
        # fact that this prompt was attempted and failed goes to the ledger
        _llm_contract.record(TASK, prompt, '', 'provider', ['model call failed'])
        print(f'模型调用失败：{exc}', file=sys.stderr)
        return 1
    raw = parse_findings(reply)
    if raw is None:
        _llm_contract.record(TASK, prompt, reply, 'provider', ['reply is not a findings array'])
        print('模型回稿不是 findings 数组，本次评审未产出（已记账）', file=sys.stderr)
        return 1

    kept, dropped = verify(raw, '\n'.join(lines))
    _llm_contract.record(TASK, prompt, reply, 'provider', [])
    written = write_review(target, kept, dropped, context, prompt)

    if args.json:
        print(json.dumps({**{key: target[key] for key in ('file', 'chapter', 'section')},
                          'findings': kept, 'dropped': dropped, 'output': written},
                         ensure_ascii=False))
        return 0
    print(f'评审完成：{target["file"]} · 《{target["section"]}》 · {len(kept)} 条 findings'
          f'（丢弃 {dropped} 条引用不到原文的）')
    print(f'  写到 {os.path.relpath(written, _config.BOOK_ROOT)}')
    print('  只作建议：手稿未改，任何门禁结论与基线未变')
    return 0


if __name__ == '__main__':
    sys.exit(_errors.run(main, sys.argv[1:]))
