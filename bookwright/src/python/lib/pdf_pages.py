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

import hashlib
import json
import multiprocessing
import os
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


def _text_of(page) -> str:
    """One page's text; a page the extractor cannot read counts as empty, not fatal.

    A build must not die on the input it is judging: one unreadable page in a
    849-page artifact would otherwise abort the whole measurement.
    """
    try:
        return page.extract_text() or ""
    except Exception:  # the extractor raises library-specific errors
        return ""


def _extract_chunk(payload: tuple[str, tuple[int, ...]]) -> list[str]:
    """One worker: open the file once, then extract the pages it was handed."""
    pdf_path, indexes = payload
    pages = PdfReader(pdf_path).pages
    return [_text_of(pages[index]) for index in indexes]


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
        return [_text_of(page) for page in pages]
    groups = chunks(len(pages), budget)
    with ProcessPoolExecutor(max_workers=len(groups), mp_context=context) as pool:
        extracted = pool.map(_extract_chunk, [(pdf_path, group) for group in groups])
        return [text for group in extracted for text in group]


def cache_dir() -> str:
    """Where one file version's page texts are kept between steps."""
    return os.path.join(_config.tmp_dir(), "pdf-pages")


def _cache_key(pdf_path: str) -> str:
    """Path + mtime + size: a rewritten file gets a new version, so the cache cannot lie."""
    try:
        stat = os.stat(pdf_path)
    except OSError:
        return ""
    raw = f"{os.path.abspath(pdf_path)}|{stat.st_mtime_ns}|{stat.st_size}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]


def _cache_name(pdf_path: str) -> str:
    """One stable cache file per PDF path, so old versions are replaced not accumulated."""
    return hashlib.sha256(os.path.abspath(pdf_path).encode("utf-8")).hexdigest()[:20]


def cached_page_texts(pdf_path: str, workers: int | None = None) -> list[str]:
    """`page_texts`, but the same file version is extracted once per build.

    Three steps read every page of the same artifact — the text-layer repair, then
    `verify_pdf` in two editions — and each extraction costs ~6 s on this book's 849
    pages. The filename is stable per PDF path and the payload carries the file's
    identity (path, mtime, size): a rewritten file replaces its own entry instead of
    accumulating stale versions, and a stale reading can never be mistaken for fresh.
    """
    key = _cache_key(pdf_path)
    if not key:
        return page_texts(pdf_path, workers)
    folder = cache_dir()
    path = os.path.join(folder, _cache_name(pdf_path) + ".json")
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
        texts = payload.get("texts") if isinstance(payload, dict) else None
        if isinstance(payload, dict) and payload.get("key") == key and isinstance(texts, list):
            return [str(item) for item in texts]
    # 页文本转储读不出就当没有，回退到重新读 PDF
    except (OSError, ValueError):
        pass
    texts = page_texts(pdf_path, workers)
    try:
        os.makedirs(folder, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "key": key,
                    "source": os.path.abspath(pdf_path),
                    "pages": len(texts),
                    "texts": texts,
                },
                handle,
                ensure_ascii=False,
            )
    # 缓存写失败只让下次重读一次
    except OSError:
        pass  # a read-only checkout still measures; it just measures twice
    return texts
