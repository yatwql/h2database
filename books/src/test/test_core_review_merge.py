#!/usr/bin/env python3
"""Merging a review with the gates: what both sides flag is the must-fix list."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ('layer:core', 'tier:fast')

_fixture.ensure_tools_path()

CHAPTER = """# 第1章 测试章节

> **本章导读**: 这是一个测试章节。

## 1.1 小节

正文一段。这是全书唯一一处直接写死阈值的地方，没有给出坐标。

正文引用 `MVStore.java:10` 与 `MVStore.bumpChunk()`。

## 1.2 小节

这一段的论述从背景直接跳到结论，中间没有交代前提。

## 1.9 本章小结

小结。
"""

# What the review says about its own section: one finding whose quote is in the chapter,
# one that quotes a sentence nobody wrote.
IN_LEAD = {'section': '1.1 小节', 'quote': '正文一段。',
           'reason': '断言没有解释，读者不知道阈值从哪来', 'evidence': '可补一句源码坐标'}
SYNTHETIC = {'section': '1.2 小节', 'quote': '这一段的论述从背景直接跳到结论',
             'reason': '缺少前提', 'evidence': '先交代触发条件'}
STALE = {'section': '1.2 小节', 'quote': '这句话正文里早就没有了。',
         'reason': '过期的引用', 'evidence': ''}


class ReviewMergeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name, extra={
            'data/manuscript/ch1-test.md': CHAPTER,
        })
        self.mod = _fixture.load_module(self.root, 'review_merge')
        self.manuscript = os.path.join(self.root, 'data', 'manuscript', 'ch1-test.md')
        self.commands: list[list[str]] = []

    # -- helpers ---------------------------------------------------------
    def line_of(self, needle: str) -> int:
        """1-based line of the first line of the chapter that contains `needle`."""
        for number, line in enumerate(CHAPTER.splitlines(), 1):
            if needle in line:
                return number
        raise AssertionError(needle)

    def claims(self, *lines: int) -> dict:
        return {'counts': {'files': {'ch1-test.md': len(lines)}}, 'regressions': [],
                'findings': {'ch1-test.md': [{'line': line, 'text': f'第 {line} 行的强断言'}
                                             for line in lines]}}

    def depth(self, *lines: int) -> dict:
        return {'count': len(lines), 'by_kind': {'EXCERPT': len(lines)}, 'new': 0,
                'stale': [],
                'findings': [{'file': 'ch1-test.md', 'line': line, 'kind': 'EXCERPT',
                              'detail': f'第 {line} 行的摘录漂移'} for line in lines]}

    def write_review(self, findings: list[dict], *, name: str = 'ch1-test.json',
                     file: str = 'ch1-test.md') -> str:
        path = os.path.join(self.root, 'data', 'tmp', 'llm', 'review', name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload = {'file': file, 'chapter': '第1章 测试章节', 'section': '第1章 测试章节',
                   'findings': findings}
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, ensure_ascii=False)
        return path

    def merge(self, *args: str, claims: dict | None = None,
              depth: dict | None = None) -> tuple[int, str]:
        payloads = {'claims.py': claims if claims is not None else self.claims(),
                    'content_depth.py': depth if depth is not None else self.depth()}

        def fake_run(command, **_kwargs):
            self.commands.append(list(command))
            script = next((part for part in command if part.endswith('.py')), '')
            body = payloads.get(os.path.basename(script), {})
            return mock.Mock(stdout=json.dumps(body, ensure_ascii=False))

        buffer = io.StringIO()
        with mock.patch.object(self.mod.subprocess, 'run', side_effect=fake_run), \
                redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def merged(self) -> dict:
        path = os.path.join(self.root, 'data', 'tmp', 'llm', 'review', 'ch1-test.merged.json')
        self.assertTrue(os.path.isfile(path), path)
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)

    def status_of(self, report: dict, section: str) -> str:
        for item in report['sections']:
            if item['section'] == section:
                return item['status']
        raise AssertionError(f'{section} is not in {report["sections"]}')

    # -- classification --------------------------------------------------
    def test_a_section_flagged_by_both_sides_is_the_intersection(self):
        self.write_review([IN_LEAD])
        code, out = self.merge('--chapter', 'ch1-test.md',
                               claims=self.claims(self.line_of('正文引用')))
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report['counts']['intersection'], 1)
        self.assertEqual(self.status_of(report, '1.1 小节'), 'intersection')
        row = next(item for item in report['sections'] if item['section'] == '1.1 小节')
        self.assertEqual(row['script'][0]['gate'], 'claims')
        self.assertEqual(row['model'][0]['quote'], IN_LEAD['quote'])

    def test_a_section_only_the_review_names_is_advisory(self):
        self.write_review([SYNTHETIC])
        code, out = self.merge('--chapter', 'ch1-test.md')
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report['counts'], {'intersection': 0, 'model_only': 1,
                                            'script_only': 0})
        self.assertEqual(self.status_of(report, '1.2 小节'), 'model_only')

    def test_a_section_only_the_gates_name_is_advisory(self):
        self.write_review([])
        code, out = self.merge('--chapter', 'ch1-test.md',
                               depth=self.depth(self.line_of('小结。')))
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report['counts']['script_only'], 1)
        self.assertEqual(self.status_of(report, '1.9 本章小结'), 'script_only')
        self.assertEqual(report['sections'][0]['script'][0]['kind'], 'EXCERPT')

    def test_a_gate_line_is_mapped_to_the_section_above_it(self):
        self.write_review([])
        code, out = self.merge('--chapter', 'ch1-test.md',
                               claims=self.claims(self.line_of('这一段的论述')))
        self.assertEqual(code, 0, out[-300:])
        self.assertEqual(self.status_of(self.merged(), '1.2 小节'), 'script_only')

    def test_the_report_lists_the_intersection_first(self):
        self.write_review([SYNTHETIC, IN_LEAD])
        code, out = self.merge('--chapter', 'ch1-test.md',
                               claims=self.claims(self.line_of('正文引用')))
        self.assertEqual(code, 0, out[-300:])
        statuses = [row['status'] for row in self.merged()['sections']]
        self.assertEqual(statuses, ['intersection', 'model_only'])
        self.assertLess(out.index('交集'), out.index('仅评审'))

    def test_a_quote_no_longer_in_the_chapter_is_dropped(self):
        self.write_review([IN_LEAD, STALE])
        code, out = self.merge('--chapter', 'ch1-test.md')
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report['dropped'], 1)
        self.assertEqual([row['section'] for row in report['sections']], ['1.1 小节'])

    def test_both_gates_run_as_child_processes_with_json(self):
        self.write_review([IN_LEAD])
        self.merge('--chapter', 'ch1-test.md')
        scripts = [os.path.basename(command[1]) for command in self.commands]
        self.assertEqual(scripts, ['claims.py', 'content_depth.py'])
        self.assertTrue(all('--json' in command for command in self.commands), self.commands)

    def test_a_gate_that_prints_nothing_is_reported_not_raised(self):
        self.write_review([IN_LEAD])

        def silent_run(command, **_kwargs):
            if command[1].endswith('claims.py'):
                return mock.Mock(stdout='Traceback (most recent call last)')
            body = json.dumps(self.depth(self.line_of('小结。')), ensure_ascii=False)
            return mock.Mock(stdout=body)

        buffer = io.StringIO()
        with mock.patch.object(self.mod.subprocess, 'run', side_effect=silent_run), \
                redirect_stdout(buffer):
            code = self.mod.main(['--chapter', 'ch1-test.md'])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        report = self.merged()
        self.assertEqual(report['unavailable'], ['claims'])
        self.assertIn('claims', buffer.getvalue())

    # -- files and safety ------------------------------------------------
    def test_the_manuscript_is_byte_identical_afterwards(self):
        before = _fixture.digest(self.manuscript)
        self.write_review([IN_LEAD])
        code, out = self.merge('--chapter', 'ch1-test.md')
        self.assertEqual(code, 0, out[-300:])
        self.assertEqual(_fixture.digest(self.manuscript), before)

    def test_only_the_merge_report_is_written(self):
        self.write_review([IN_LEAD])
        folder = os.path.join(self.root, 'data', 'tmp', 'llm', 'review')
        before = sorted(os.listdir(folder))
        code, out = self.merge('--chapter', 'ch1-test.md')
        self.assertEqual(code, 0, out[-300:])
        self.assertEqual(sorted(os.listdir(folder)), sorted([*before, 'ch1-test.merged.json']))

    def test_the_newest_review_is_used_and_a_report_is_never_one(self):
        older = self.write_review([STALE], name='ch1-test-old.json')
        newer = self.write_review([IN_LEAD], name='ch1-test-new.json')
        self.write_review([SYNTHETIC], name='ch1-test-z.merged.json')
        os.utime(older, (1_000_000, 1_000_000))
        os.utime(newer, (2_000_000, 2_000_000))
        code, out = self.merge('--chapter', 'ch1-test.md')
        self.assertEqual(code, 0, out[-300:])
        report = self.merged()
        self.assertEqual(report['review'], os.path.relpath(newer, self.root))
        self.assertEqual(report['dropped'], 0)

    def test_json_output_carries_the_counts_and_the_written_path(self):
        self.write_review([IN_LEAD])
        code, out = self.merge('--chapter', 'ch1-test.md', '--json',
                               claims=self.claims(self.line_of('正文引用')))
        self.assertEqual(code, 0, out[-300:])
        payload = json.loads(out)
        self.assertEqual(payload['counts']['intersection'], 1)
        self.assertTrue(os.path.isfile(os.path.join(self.root, payload['output'])))

    # -- usage and unreadable input --------------------------------------
    def test_a_missing_chapter_is_a_usage_error(self):
        code, out = _fixture.run_inproc(self.root, 'core/review_merge.py',
                                        '--chapter', 'ch9-missing.md')
        self.assertEqual(code, 2)
        self.assertIn('no manuscript file', out)

    def test_no_target_is_a_usage_error(self):
        code, out = _fixture.run_inproc(self.root, 'core/review_merge.py')
        self.assertEqual(code, 2)
        self.assertIn('--chapter', out)

    def test_no_review_file_is_a_usage_error(self):
        code, out = _fixture.run_inproc(self.root, 'core/review_merge.py',
                                        '--chapter', 'ch1-test.md')
        self.assertEqual(code, 2)
        self.assertIn('no review of ch1-test', out)

    def test_a_named_review_that_is_missing_is_a_usage_error(self):
        code, out = _fixture.run_inproc(self.root, 'core/review_merge.py',
                                        '--chapter', 'ch1-test.md',
                                        '--review', os.path.join(self.root, 'nope.json'))
        self.assertEqual(code, 2)
        self.assertIn('no review file', out)

    def test_a_review_of_another_chapter_is_refused(self):
        self.write_review([IN_LEAD], name='ch1-test.json', file='ch2-test.md')
        code, out = _fixture.run_inproc(self.root, 'core/review_merge.py',
                                        '--chapter', 'ch1-test.md')
        self.assertEqual(code, 2)
        self.assertIn('reviews ch2-test.md', out)

    def test_a_review_without_findings_is_unreadable(self):
        path = os.path.join(self.root, 'data', 'tmp', 'llm', 'review', 'ch1-test.json')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write('{"file": "ch1-test.md"}')
        code, out = _fixture.run_inproc(self.root, 'core/review_merge.py',
                                        '--chapter', 'ch1-test.md')
        self.assertEqual(code, 1)
        self.assertIn('not a review file', out)

    def test_nothing_readable_exits_one_without_writing(self):
        self.write_review([])

        buffer = io.StringIO()
        with mock.patch.object(self.mod.subprocess, 'run',
                               return_value=mock.Mock(stdout='not json')), \
                redirect_stdout(buffer):
            code = self.mod.main(['--chapter', 'ch1-test.md', '--json'])
        self.assertEqual(code, 1)
        payload = json.loads(buffer.getvalue())
        self.assertIsNone(payload['sections'])
        self.assertIn('没有可读的输入', payload['reason'])
        path = os.path.join(self.root, 'data', 'tmp', 'llm', 'review', 'ch1-test.merged.json')
        self.assertFalse(os.path.isfile(path))


class SemanticReviewAdvisoryTest(unittest.TestCase):
    """The scorecard reads the merge reports, prints them, and is not moved by them."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name,
                                        extra={'README.md': '# 测试之书\n'})
        self.card = _fixture.load_module(self.root, 'scorecard')
        self.path = os.path.join(self.root, 'data', 'tmp', 'llm', 'review',
                                 'ch1-test.merged.json')
        os.makedirs(os.path.dirname(self.path), exist_ok=True)

    def write_merge(self, intersection: int, model_only: int, script_only: int) -> None:
        payload = {'file': 'ch1-test.md', 'chapter': '第1章 测试章节',
                   'counts': {'intersection': intersection, 'model_only': model_only,
                              'script_only': script_only},
                   'sections': [], 'dropped': 0, 'elsewhere': 0, 'unavailable': []}
        with open(self.path, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, ensure_ascii=False)

    def run_card(self) -> tuple[int, dict]:
        buffer = io.StringIO()
        with mock.patch.object(self.card, '_run', return_value=(0, 'Ran 250 tests')), \
                redirect_stdout(buffer):
            code = self.card.main(['--json'])
        return code, json.loads(buffer.getvalue())

    def test_the_advisory_counts_appear_and_leave_the_total_alone(self):
        before_code, before = self.run_card()
        self.write_merge(2, 1, 3)
        after_code, after = self.run_card()
        self.assertEqual((before_code, after_code), (0, 0))
        self.assertEqual(before['total'], after['total'])
        self.assertEqual(len(after['dimensions']), len(self.card.DIMENSIONS))
        advisory = after['advisory']['semantic_review']
        self.assertEqual(advisory['counts'], {'intersection': 2, 'model_only': 1,
                                              'script_only': 3})
        self.assertEqual([row['chapter'] for row in advisory['chapters']], ['ch1-test.md'])
        self.assertEqual(before['advisory']['semantic_review']['counts'],
                         {'intersection': 0, 'model_only': 0, 'script_only': 0})

    def test_the_human_scorecard_prints_the_advisory_line(self):
        self.write_merge(1, 0, 0)
        buffer = io.StringIO()
        with mock.patch.object(self.card, '_run', return_value=(0, 'Ran 250 tests')), \
                redirect_stdout(buffer):
            code = self.card.main([])
        self.assertEqual(code, 0)
        self.assertIn('语义评审（非门禁）', buffer.getvalue())
        self.assertIn('交集 1', buffer.getvalue())

    def test_an_unreadable_merge_report_is_ignored(self):
        with open(self.path, 'w', encoding='utf-8') as fh:
            fh.write('not json')
        self.assertEqual(self.card.semantic_review()['chapters'], [])


if __name__ == '__main__':
    unittest.main()
