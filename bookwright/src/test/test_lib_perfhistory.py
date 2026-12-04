"""The timing history is a file format: one JSON line per run, newest last.

Two readers depend on it — the perf gate and the menu's estimate — so the parsing and
the windowing are pinned here rather than through either of them.
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ('layer:lib', 'tier:fast')

_fixture.ensure_tools_path()

_history = __import__('lib._perfhistory', fromlist=['history', 'path'])


class PathTest(unittest.TestCase):
    def test_the_file_sits_under_the_active_books_logs(self):
        path = _history.path()
        self.assertTrue(path.endswith(os.path.join('logs', 'perf-history.jsonl')))
        self.assertTrue(os.path.isabs(path))


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, 'perf.jsonl')

    def write(self, *lines: str) -> None:
        with open(self.path, 'w', encoding='utf-8') as handle:
            handle.write('\n'.join(lines) + '\n')

    def test_a_missing_file_has_no_history(self):
        self.assertEqual(_history.history(10, self.path), [])

    def test_the_newest_runs_are_kept(self):
        runs = [json.dumps({'mode': 'p0', 'seconds': value}) for value in (1, 2, 3)]
        self.write(*runs)
        kept = _history.history(2, self.path)
        self.assertEqual([run['seconds'] for run in kept], [2, 3])

    def test_blank_and_malformed_lines_are_skipped(self):
        self.write(json.dumps({'mode': 'p0', 'seconds': 1}), '', '{not json',
                   json.dumps({'mode': 'p1', 'seconds': 2}))
        kept = _history.history(10, self.path)
        self.assertEqual([run['seconds'] for run in kept], [1, 2])

    def test_a_zero_window_returns_nothing(self):
        self.write(json.dumps({'mode': 'p0', 'seconds': 1}))
        self.assertEqual(_history.history(0, self.path), [])

    def test_an_unreadable_file_is_treated_as_no_history(self):
        self.write(json.dumps({'mode': 'p0', 'seconds': 1}))
        with mock.patch('builtins.open', side_effect=OSError('denied')):
            self.assertEqual(_history.history(5, self.path), [])


class RecordTest(unittest.TestCase):
    """The one writer for this format: a delivery run and a gate run use it alike."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, 'perf-history.jsonl')

    def read(self):
        with open(self.path, encoding='utf-8') as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def test_a_run_is_appended_in_the_format_the_readers_expect(self):
        _history.record('deliver', 169.5, [{'step': 'deliver.to_pdf', 'seconds': 153.05}], target=self.path)
        run = self.read()[0]
        self.assertEqual(run['mode'], 'deliver')
        self.assertEqual(run['seconds'], 169.5)
        self.assertEqual(run['steps'][0]['step'], 'deliver.to_pdf')

    def test_a_second_run_is_appended_not_replaced(self):
        _history.record('p0', 26.0, [], target=self.path)
        _history.record('print', 127.5, [], target=self.path)
        self.assertEqual([run['mode'] for run in self.read()], ['p0', 'print'])

    def test_a_bare_filename_needs_no_directory(self):
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, cwd)
        _history.record('p0', 2.0, [], target='bare.jsonl')
        self.assertTrue(os.path.isfile(os.path.join(self.tmp.name, 'bare.jsonl')))

    def test_the_directory_is_created_on_demand(self):
        nested = os.path.join(self.tmp.name, 'a', 'b', 'perf.jsonl')
        _history.record('p0', 1.0, [], target=nested)
        self.assertTrue(os.path.isfile(nested))

    def test_without_a_target_it_writes_to_the_log_the_reader_reads(self):
        with mock.patch.object(_history, 'path', return_value=self.path):
            _history.record('p0', 26.0, [])
        self.assertEqual(self.read()[0]['seconds'], 26.0)

    def test_an_unwritable_target_is_not_an_error(self):
        _history.record('p0', 1.0, [], target=os.path.join(self.tmp.name, 'missing', 'x.jsonl'))
        with mock.patch('builtins.open', side_effect=OSError('denied')):
            self.assertEqual(_history.record('p0', 1.0, [], target=self.path), self.path)


class ContextTest(unittest.TestCase):
    """The machine reading beside a timing (rf-157): three ways it can be unavailable."""

    def setUp(self):
        self._history = __import__("lib._perfhistory", fromlist=["context", "other_builds"])

    def test_a_platform_without_a_load_average_reads_as_zeros(self):
        with mock.patch.object(self._history.os, "getloadavg", side_effect=AttributeError("no")):
            self.assertEqual(self._history._load_averages(), (0.0, 0.0, 0.0))

    def test_a_host_without_proc_says_it_cannot_tell(self):
        with mock.patch.object(self._history.os, "listdir", side_effect=OSError("no /proc")):
            self.assertIsNone(self._history.other_builds("/proc"))

    def test_our_own_process_is_not_another_build(self):
        with tempfile.TemporaryDirectory() as root:
            own = os.path.join(root, str(os.getpid()))
            os.makedirs(own, exist_ok=True)
            with open(os.path.join(own, "cmdline"), "wb") as handle:
                handle.write(b"python make.py")
            self.assertEqual(self._history.other_builds(root), 0)

    def test_a_process_whose_command_line_cannot_be_read_is_skipped(self):
        with tempfile.TemporaryDirectory() as root:
            ghost = os.path.join(root, "999999")
            os.makedirs(ghost, exist_ok=True)  # a pid with no readable cmdline
            self.assertEqual(self._history.other_builds(root), 0)

    def test_a_context_becomes_one_sentence(self):
        note = self._history.context_note({"load": [1.0, 2.0, 3.0], "cpus": 8, "other_builds": 1})
        self.assertIn("8", note)
        self.assertEqual(self._history.context_note(None), "")


if __name__ == '__main__':
    unittest.main()
