#!/usr/bin/env python3
"""Every page's text layer, in page order, from as many processes as fit.

Whole-document text questions (`render/pdf_text_layer`, `render/verify_pdf`) read all
826 pages of this book's deliverable, and reading them is pure CPU: pypdf decodes each
page's content stream and font maps, and no page depends on another. The bound is the
page count, which is why the walk is the slowest part of the text-layer check and why
it may be split.

The split is invisible to the callers, and that is the whole contract: pages come back
in page order, so joining or counting them gives the bytes the serial walk gave.
Workers only ever see the PDF path and page indexes — they write nothing, so the test
isolation guard (`lib/_fsutil._guard_write`, `BOOK_TEST_GUARD`) holds across the fork:
the environment is inherited, and no page read names a guarded path.

One worker means this process and no pool at all (`lib/_parallel.page_workers`), which
is what a machine below four usable CPUs asks for; so does a fork-less platform, where
a pool would have to re-import the running script in every child.
"""

from __future__ import annotations

import multiprocessing
from concurrent.futures import ProcessPoolExecutor

from pypdf import PdfReader

from lib import _config, _parallel


def workers_for(pages: int) -> int:
    """How many processes may extract `pages` pages: the `pdf_page_workers` knob."""
    return _parallel.page_workers(pages, _config.THRESHOLDS.get("pdf_page_workers", 0))


def chunks(pages: int, workers: int) -> list[tuple[int, ...]]:
    """Contiguous page indexes per worker, so each reads its part of the file once."""
    size = pages // workers + (1 if pages % workers else 0)
    return [tuple(range(start, min(start + size, pages))) for start in range(0, pages, size)]


def _extract_chunk(payload: tuple[str, tuple[int, ...]]) -> list[str]:
    """One worker: open the file once, then extract the pages it was handed."""
    pdf_path, indexes = payload
    pages = PdfReader(pdf_path).pages
    return [pages[index].extract_text() or "" for index in indexes]


def _fork_context():
    """A fork context, or None where the platform has no fork."""
    try:
        return multiprocessing.get_context("fork")
    except ValueError:  # Windows: a pool child would re-import the running script
        return None


def page_texts(pdf_path: str, workers: int | None = None) -> list[str]:
    """Text of every page of `pdf_path`, in page order."""
    pages = PdfReader(pdf_path).pages
    budget = workers if workers is not None else workers_for(len(pages))
    context = _fork_context() if budget > 1 else None
    if context is None:
        return [page.extract_text() or "" for page in pages]
    groups = chunks(len(pages), budget)
    with ProcessPoolExecutor(max_workers=len(groups), mp_context=context) as pool:
        extracted = pool.map(_extract_chunk, [(pdf_path, group) for group in groups])
        return [text for group in extracted for text in group]
