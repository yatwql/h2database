#!/usr/bin/env python3
"""How many workers this machine may be asked for.

Reading a whole PDF's text layer (`lib/pdf_pages`) and running the test suite both ask
one question first: how much of this machine is really available to us. The answer is
not `os.cpu_count()` — that counts the host's cores, not the ones this process was
given — so the formula and the knob that overrides it (`0` for "adapt") live here, next
to the reason each bound is where it is.

The weak machine stays on the path it had before: a machine that cannot afford a second
worker reports 1, and 1 means the caller does the work in its own process.
"""

from __future__ import annotations

import os

# Under this, a second worker costs more than it saves: a worker process has to start
# the interpreter and import what the work needs before it does any of it.
MIN_PARALLEL_CPUS = 4
# Where per-page extraction stops paying: past four processes it is bound by the file
# read, and the extra readers hurt the machine it was meant to be gentle on.
PAGE_MAX_WORKERS = 4
# Where splitting the suite stops paying: past four processes each worker repeats the
# same toolchain imports, and four is the count this suite has been measured at.
TEST_MAX_WORKERS = 4
# A chunk smaller than this is not worth a process: ~0.4s of interpreter and pypdf
# import against the ~1.2s that 80 pages of this book's text take to extract.
PAGES_PER_WORKER = 80


def usable_cpus() -> int:
    """CPUs this process may actually run on.

    The affinity mask is the number the scheduler will honour; `os.cpu_count()` is the
    host's total, which on a container or under `taskset` is the wrong answer in the
    direction that hurts (it starts workers that then queue).
    """
    affinity = getattr(os, "sched_getaffinity", None)
    cpus = 0
    if affinity is not None:
        try:
            cpus = len(affinity(0))
        except OSError:  # the platform refuses to answer; fall back to the total
            cpus = 0
    return max(1, cpus or os.cpu_count() or 1)


def _adaptive_workers(setting: object, cap: int) -> int:
    """Workers a knob asks for: 0 adapts, a positive number is taken as given (capped)."""
    try:
        value = 0 if setting is None else int(setting)  # type: ignore[arg-type]
    except (TypeError, ValueError):  # a knob that is not a number asks for the default
        value = 0
    if value < 0:
        return 1
    if value > 0:
        return min(value, cap)
    cpus = usable_cpus()
    return 1 if cpus < MIN_PARALLEL_CPUS else min(cpus - 1, cap)


def windows() -> bool:
    """Whether this process is running on Windows, asked per call."""
    return os.name == "nt"


def page_workers(pages: int | None = None, setting: object = None) -> int:
    """Processes that may extract pages; 1 means "in this process, as before".

    `pdf_page_workers`: 0 (the default) adapts, a positive number is taken as given,
    a negative one is not a wish for less than one worker. Adapting means one worker
    below four usable CPUs and `min(cpus - 1, 4)` above them — leave a core for
    whoever is watching, and stop at four. Even when the machine allows more, `pages`
    has to hold a chunk worth starting per worker: below `PAGES_PER_WORKER` pages
    each, the count stays at 1.
    """
    if windows():
        # Windows' only start method is spawn, and a pool started from a module that
        # imports the toolchain re-imports it in every child: the page readers stay in
        # this process. Parallelism is a POSIX capability here, not a missing knob.
        return 1
    if os.environ.get("PYTEST_XDIST_WORKER"):
        # Inside an xdist worker there is already a process per shard, and starting a
        # pool from one deadlocks on a platform whose only start method is spawn
        # (Windows): the child re-imports the worker's module. One worker here means
        # "extract in this process", which is exactly what a shard wants.
        return 1
    workers = _adaptive_workers(setting, PAGE_MAX_WORKERS)
    if pages is not None:
        workers = min(workers, max(1, pages // PAGES_PER_WORKER))
    return max(1, workers)


def test_workers(setting: object = None) -> int:
    """Processes that may run the suite; 1 means "in this process, as before".

    `test_workers`: the same three answers as the page readers — 0 (the default)
    adapts, a positive number is taken as given, a negative one is not a wish for less
    than one worker. Adapting leaves a core for whoever is watching and stops at four;
    unlike pages there is no chunk to be worth a process, because the suite is always
    the whole selection.

    Windows runs the suite in one process: the shards there deadlock before the first
    line of output, and a sharded run that hangs costs more than a serial run that
    finishes.
    """
    if windows():
        return 1
    return _adaptive_workers(setting, TEST_MAX_WORKERS)
