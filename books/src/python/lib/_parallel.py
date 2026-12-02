#!/usr/bin/env python3
"""How many page-extraction workers this machine may be asked for.

Reading a whole PDF's text layer (`lib/pdf_pages`) asks one question first: how much
of this machine is really available to us. The answer is not `os.cpu_count()` — that
counts the host's cores, not the ones this process was given — so the formula and the
knob that overrides it (`0` for "adapt") live here, next to the reason each bound is
where it is.

The weak machine stays on the path it had before: a machine that cannot afford a second
worker reports 1, and 1 means the caller walks the pages in its own process.
"""

from __future__ import annotations

import os

# Under this, a second worker costs more than it saves: a worker process has to import
# pypdf and parse the file before it extracts its first page.
PAGE_MIN_PARALLEL_CPUS = 4
# Where per-page extraction stops paying: past four processes it is bound by the file
# read, and the extra readers hurt the machine it was meant to be gentle on.
PAGE_MAX_WORKERS = 4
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


def page_workers(pages: int | None = None, setting: object = None) -> int:
    """Processes that may extract pages; 1 means "in this process, as before".

    `pdf_page_workers`: 0 (the default) adapts, a positive number is taken as given,
    a negative one is not a wish for less than one worker. Adapting means one worker
    below four usable CPUs and `min(cpus - 1, 4)` above them — leave a core for
    whoever is watching, and stop at four. Even when the machine allows more, `pages`
    has to hold a chunk worth starting per worker: below `PAGES_PER_WORKER` pages
    each, the count stays at 1.
    """
    try:
        value = 0 if setting is None else int(setting)  # type: ignore[arg-type]
    except (TypeError, ValueError):  # a knob that is not a number asks for the default
        value = 0
    if value < 0:
        return 1
    if value > 0:
        workers = min(value, PAGE_MAX_WORKERS)
    else:
        cpus = usable_cpus()
        workers = 1 if cpus < PAGE_MIN_PARALLEL_CPUS else min(cpus - 1, PAGE_MAX_WORKERS)
    if pages is not None:
        workers = min(workers, max(1, pages // PAGES_PER_WORKER))
    return max(1, workers)
