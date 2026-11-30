#!/usr/bin/env python3
"""The suite runs offline and never touches the checked-out book."""

from __future__ import annotations

import importlib
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

import _fixture

TAGS = ('layer:infra', 'tier:fast')

BOOK_ROOT = os.path.dirname(os.path.dirname(_fixture.TOOLS_DIR))

TOOLS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'python'
)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
    for _sub in ('lib', 'audit', 'manuscript', 'render', 'ingest'):
        _path = os.path.join(TOOLS_DIR, _sub)
        if _path not in sys.path:
            sys.path.insert(0, _path)

class IsolationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fsutil = _fixture.load_module(BOOK_ROOT, '_fsutil')

    def test_the_guards_are_installed_on_import(self):
        self.assertTrue(os.environ.get('BOOK_TEST_GUARD'))
        self.assertEqual(os.environ.get('BOOK_LLM_OFFLINE'), '1')

    def test_writing_the_real_manuscript_is_refused(self):
        target = os.path.join(BOOK_ROOT, 'data', 'manuscript', 'ch1.md')
        with self.assertRaises(RuntimeError):
            self.fsutil.write_text(target, 'x')

    def test_writing_the_real_log_or_artifact_directory_is_refused(self):
        # the suite used to feed 919 `check p0` lines into books/logs/bookwright.log
        # next to six real deliveries, and could rebuild books/dist in place
        for part in (('logs', 'bookwright.log'), ('dist', 'merged.md')):
            with self.subTest(part=part[0]):
                with self.assertRaises(RuntimeError):
                    self.fsutil.write_text(os.path.join(BOOK_ROOT, *part), 'x')

    def test_a_real_book_log_cannot_be_reached_from_a_test_process(self):
        log = _fixture.load_module(BOOK_ROOT, '_log')
        with mock.patch.dict(os.environ, {'BOOK_LOG_DIR': os.path.join(BOOK_ROOT, 'logs')}), \
                mock.patch.object(log, '_CONFIGURED', False):
            self.assertFalse(log.log_dir().startswith(os.path.join(BOOK_ROOT, 'logs')))

    def test_regenerable_artifacts_may_be_rebuilt(self):
        target = os.path.join(self.tmp.name, 'dist', 'merged.md')
        os.makedirs(os.path.dirname(target), exist_ok=True)
        self.fsutil.write_text(target, 'x')
        with open(target, encoding='utf-8') as fh:
            self.assertEqual(fh.read(), 'x')

    def test_a_fixture_book_may_still_be_written(self):
        target = os.path.join(self.tmp.name, 'data', 'manuscript', 'ch1.md')
        os.makedirs(os.path.dirname(target), exist_ok=True)
        self.fsutil.write_text(target, 'x')
        with open(target, encoding='utf-8') as fh:
            self.assertEqual(fh.read(), 'x')

    def test_the_snapshot_names_a_file_the_run_wrote(self):
        iso = importlib.import_module('_isolation')
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, 'logs'), exist_ok=True)
        path = os.path.join(root, 'logs', 'bookwright.log')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write('a')
        before = iso.snapshot(root)
        time.sleep(0.01)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write('bb')
        with open(os.path.join(root, 'logs', 'perf-history.jsonl'), 'w', encoding='utf-8') as fh:
            fh.write('c')
        diff = iso.changes(before, iso.snapshot(root))
        self.assertEqual(diff['logs/bookwright.log'], 'rewritten')
        self.assertEqual(diff['logs/perf-history.jsonl'], 'added')

    def test_an_untouched_tree_compares_clean(self):
        iso = importlib.import_module('_isolation')
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, 'dist'), exist_ok=True)
        with open(os.path.join(root, 'dist', 'a.md'), 'w', encoding='utf-8') as fh:
            fh.write('x')
        before = iso.snapshot(root)
        self.assertEqual(iso.changes(before, iso.snapshot(root)), {})

    def test_a_fixture_book_logs_inside_its_own_root(self):
        # the suite runs under a gate that exports its own log directory; a fixture book
        # must still win, so the override is cleared the way a production process has none
        with mock.patch.dict(os.environ, {'BOOK_LOG_DIR': ''}):
            root = _fixture.build_book(tempfile.mkdtemp())
            log = _fixture.load_module(root, '_log')
            self.assertTrue(log.log_dir().startswith(root))

    def test_a_real_provider_cannot_reach_the_network(self):
        """The socket guard is the last line: a real provider attempt raises."""
        import socket

        import _netguard
        with self.assertRaises(_netguard.BlockedNetwork):
            socket.create_connection(('api.deepseek.com', 443), timeout=0.01)

    def test_a_mock_provider_still_answers(self):
        llm = _fixture.load_module(BOOK_ROOT, '_llm')
        provider = {'kind': 'mock', 'models': ['m']}
        with mock.patch.object(llm, 'providers', lambda: {'providers': {'p': provider}}), \
                mock.patch.object(llm, 'resolve',
                                  lambda *a, **k: {'provider': 'p', 'settings': {}}):
            self.assertIn('hello', llm.complete('hello', scenario='summary'))


if __name__ == '__main__':
    unittest.main()
