#!/usr/bin/env python3
"""The whole-document page walk: same text, same order, from more than one process."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from importlib import import_module
from unittest import mock

import test_pdf_build
from pypdf import PdfWriter

TAGS = ("layer:lib", "tier:fast")  # it tests lib/pdf_pages.py, not a renderer

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

_parallel = import_module("lib._parallel")
pdf_pages = import_module("lib.pdf_pages")

PAGES = [["__hdr_0__", f"page {number}", "正文"] for number in range(5)]


class WorkerCountTest(unittest.TestCase):
    """`pdf_page_workers`: 0 adapts to the machine, 1 is the path there was before.

    These cases pin the arithmetic as POSIX computes it; Windows answers 1 by design and
    has its own case, so the platform is pinned here rather than inherited.
    """

    def setUp(self):
        # These cases are about the machine-based count. The suite itself runs under
        # xdist, where the answer is deliberately 1 (a shard must not start a pool),
        # so the ambient variable has to be removed for the question to be asked.
        patcher = mock.patch.dict(os.environ, {}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("PYTEST_XDIST_WORKER", None)
        platform = mock.patch.object(_parallel, "windows", return_value=False)
        platform.start()
        self.addCleanup(platform.stop)

    def cpus(self, count: int):
        return mock.patch.object(_parallel, "usable_cpus", return_value=count)

    def test_a_small_machine_gets_one_worker(self):
        for cpus in (1, 2, 3):
            with self.cpus(cpus):
                self.assertEqual(_parallel.page_workers(826, 0), 1)

    def test_a_large_machine_leaves_a_core_and_stops_at_four(self):
        with self.cpus(16):
            self.assertEqual(_parallel.page_workers(826, 0), 4)
        with self.cpus(5):
            self.assertEqual(_parallel.page_workers(826, 0), 4)
        with self.cpus(64):
            self.assertEqual(_parallel.page_workers(826, 0), 4)

    def test_an_explicit_count_is_taken_as_given_and_one_means_serial(self):
        with self.cpus(16):
            self.assertEqual(_parallel.page_workers(826, 1), 1)
            self.assertEqual(_parallel.page_workers(826, 2), 2)
            self.assertEqual(_parallel.page_workers(826, 9), 4)

    def test_a_chunk_has_to_be_worth_a_process(self):
        with self.cpus(16):
            self.assertEqual(_parallel.page_workers(10, 0), 1)
            self.assertEqual(_parallel.page_workers(pdf_pages._parallel.PAGES_PER_WORKER, 0), 1)
            self.assertEqual(_parallel.page_workers(pdf_pages._parallel.PAGES_PER_WORKER * 2, 0), 2)

    def test_a_negative_count_is_not_a_wish_for_no_worker(self):
        with self.cpus(16):
            self.assertEqual(_parallel.page_workers(826, -3), 1)

    def test_the_knob_is_read_from_the_configuration(self):
        settings = {"pdf_page_workers": 1}
        with mock.patch.dict(pdf_pages._config.THRESHOLDS, settings, clear=False):
            self.assertEqual(pdf_pages.workers_for(826), 1)


class XdistWorkerTest(unittest.TestCase):
    """A shard does not start its own pool.

    pytest-xdist already gives each shard a process; a `ProcessPoolExecutor` inside it
    deadlocks where the only start method is spawn (Windows), because the child
    re-imports the worker module. One worker here means "extract in this process".
    """

    def test_inside_a_worker_the_page_count_is_one(self):
        with mock.patch.dict(os.environ, {"PYTEST_XDIST_WORKER": "gw3"}):
            self.assertEqual(_parallel.page_workers(100000, 4), 1)

    def test_windows_never_starts_a_pool_from_this_process(self):
        """Only spawn exists there, and a pool re-imports the module in every child."""
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PYTEST_XDIST_WORKER", None)
            with (
                mock.patch.object(_parallel, "usable_cpus", return_value=16),
                mock.patch.object(_parallel, "windows", return_value=True),
            ):
                self.assertEqual(_parallel.page_workers(100000, 4), 1)

    def test_outside_a_worker_on_posix_the_machine_decides(self):
        with (
            mock.patch.dict(os.environ, {}, clear=False),
            mock.patch.object(_parallel, "usable_cpus", return_value=16),
            mock.patch.object(_parallel, "windows", return_value=False),
        ):
            os.environ.pop("PYTEST_XDIST_WORKER", None)
            self.assertEqual(_parallel.page_workers(100000, 4), 4)

    def test_outside_a_worker_the_machine_still_decides(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PYTEST_XDIST_WORKER", None)
            os.environ.pop("BOOK_TEST_WORKERS", None)
            with (
                mock.patch.object(_parallel, "usable_cpus", return_value=16),
                mock.patch.object(_parallel, "windows", return_value=False),
            ):
                self.assertEqual(_parallel.page_workers(100000, 4), 4)


class ChunkTest(unittest.TestCase):
    def test_every_page_is_handed_out_once_and_in_order(self):
        groups = pdf_pages.chunks(11, 3)
        self.assertEqual(groups, [tuple(range(4)), tuple(range(4, 8)), tuple(range(8, 11))])
        self.assertEqual([index for group in groups for index in group], list(range(11)))

    def test_one_worker_gets_everything(self):
        self.assertEqual(pdf_pages.chunks(3, 1), [(0, 1, 2)])


class PageTextsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pdf = test_pdf_build.write_text_pdf(os.path.join(self.tmp.name, "text.pdf"), PAGES)

    def test_the_serial_walk_reads_every_page_in_page_order(self):
        texts = pdf_pages.page_texts(self.pdf, 1)
        self.assertEqual(len(texts), len(PAGES))
        for index, text in enumerate(texts):
            self.assertIn(f"page {index}", text)

    def test_workers_return_the_same_pages_in_the_same_order(self):
        # the parallel walk has to be invisible: the same strings, in page order, so
        # the callers' joins and counts are the bytes the serial walk produced
        serial = pdf_pages.page_texts(self.pdf, 1)
        parallel = pdf_pages.page_texts(self.pdf, 2)
        self.assertEqual(parallel, serial)

    def test_a_single_worker_never_builds_a_pool(self):
        with mock.patch.object(pdf_pages, "ProcessPoolExecutor") as pool:
            pdf_pages.page_texts(self.pdf, 1)
        pool.assert_not_called()

    def test_one_worker_is_what_the_default_asks_for_on_a_small_machine(self):
        with mock.patch.object(_parallel, "usable_cpus", return_value=2):
            with mock.patch.object(pdf_pages, "ProcessPoolExecutor") as pool:
                pdf_pages.page_texts(self.pdf)
        pool.assert_not_called()

    def test_the_test_isolation_guard_is_inherited_by_the_workers(self):
        # the children only read, so the guard is not triggered; what this pins is that
        # forking does not lose the guard either — the environment crosses the fork
        guard = os.environ.get("BOOK_TEST_GUARD")
        if not guard:  # a bare pytest run without the suite's bootstrap
            self.skipTest("BOOK_TEST_GUARD is not set for this run")
        texts = pdf_pages.page_texts(self.pdf, 2)
        self.assertEqual(len(texts), len(PAGES))
        self.assertEqual(os.environ["BOOK_TEST_GUARD"], guard)

    def test_a_pdf_that_cannot_be_read_raises_instead_of_returning_half_a_book(self):
        with self.assertRaises(OSError):
            pdf_pages.page_texts(os.path.join(self.tmp.name, "missing.pdf"), 2)


class CachedTextsTest(unittest.TestCase):
    """One extraction per file version (rf-139): same key, same answer, no second read."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cache = os.path.join(self.tmp.name, "pdf-pages")
        patcher = mock.patch.object(pdf_pages, "cache_dir", return_value=self.cache)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.png = os.path.join(self.tmp.name, "book.pdf")
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with open(self.png, "wb") as handle:
            writer.write(handle)

    def cache_files(self) -> list[str]:
        folder = pdf_pages.cache_dir()
        return os.listdir(folder) if os.path.isdir(folder) else []

    def test_the_second_read_comes_from_the_cache(self):
        first = pdf_pages.cached_page_texts(self.png, workers=1)
        with mock.patch.object(pdf_pages, "page_texts", side_effect=AssertionError("re-read")):
            second = pdf_pages.cached_page_texts(self.png, workers=1)
        self.assertEqual(first, second)

    def test_a_rewritten_file_replaces_its_cached_entry(self):
        pdf_pages.cached_page_texts(self.png, workers=1)
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        writer.add_blank_page(width=595, height=842)
        with open(self.png, "wb") as handle:
            writer.write(handle)
        self.assertEqual(len(pdf_pages.cached_page_texts(self.png, workers=1)), 2)
        self.assertEqual(len(self.cache_files()), 1)

    def test_an_unwritable_cache_still_measures(self):
        with mock.patch.object(pdf_pages.os, "makedirs", side_effect=OSError("read-only")):
            self.assertEqual(len(pdf_pages.cached_page_texts(self.png, workers=1)), 1)

    def test_a_path_that_cannot_be_stat_ed_skips_the_cache(self):
        missing = os.path.join(self.tmp.name, "not-there.pdf")
        self.assertEqual(pdf_pages._cache_key(missing), "")
        with mock.patch.object(pdf_pages, "page_texts", return_value=["x"]):
            self.assertEqual(pdf_pages.cached_page_texts(missing, workers=1), ["x"])

    def test_an_unreadable_cache_file_is_recomputed(self):
        pdf_pages.cached_page_texts(self.png, workers=1)
        folder = pdf_pages.cache_dir()
        for name in os.listdir(folder):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write("{not json")
        self.assertEqual(len(pdf_pages.cached_page_texts(self.png, workers=1)), 1)


if __name__ == "__main__":
    unittest.main()
