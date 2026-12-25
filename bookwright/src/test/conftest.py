"""Make the unittest suite collectable by pytest, with markers from TAGS.

The tests are plain `unittest` cases that rely on a small bootstrap: the
toolchain layers must be importable as top-level modules and the offline network
guard must be installed before anything touches a socket.

Each module declares `TAGS = ('layer:<x>', 'tier:<fast|slow>', …)` (see
`_tags.py`). This file turns those labels into pytest markers, so the same suite
can be selected the way the CI runner does:

    pytest bookwright/src/test -m tier_fast
    pytest bookwright/src/test -m "layer_audit and not tier_slow"
    pytest bookwright/src/test -m scenario
"""

from __future__ import annotations

import importlib
import os
import sys

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
if TEST_DIR not in sys.path:
    sys.path.insert(0, TEST_DIR)

# imported through importlib so this file keeps no import after a statement
_fixture = importlib.import_module("_fixture")
_tags = importlib.import_module("_tags")
_isolation = importlib.import_module("_isolation")

_fixture.ensure_tools_path()


# Every label the suite may declare. Unknown labels fail the taxonomy test.
def pytest_runtest_setup(item) -> None:
    """Hand the next case a clean slate rather than the previous case's dead book.

    A case that binds a temporary book and does not hand `BOOK_ROOT` back leaves it
    naming a directory its own cleanup removes. The next case then reads config against
    a vanished tree, and a `lib._config` imported while the variable was stale keeps
    raising even after the variable is gone. Doing it here, before any case's own setup
    runs, means no case has to remember.
    """
    _fixture.drop_stale_book_env()
    _isolation.install_config_redirect()


MARKERS = [
    "scenario",
    "edge",
    "stability",
    *(f"layer_{layer}" for layer in _tags.LAYERS),
    *(f"tier_{tier}" for tier in _tags.TIERS),
]


def pytest_configure(config) -> None:
    for marker in MARKERS:
        config.addinivalue_line("markers", f"{marker}: declared in test TAGS")


def _markers_for(module) -> list[str]:
    labels: tuple[str, ...] = getattr(module, "TAGS", ())
    names = []
    for label in labels:
        key, _, value = label.partition(":")
        if key in ("layer", "tier"):
            names.append(f"{key}_{value}")
        elif key in ("scenario", "edge", "stability"):
            names.append(key)
    return names


def pytest_collection_modifyitems(items) -> None:
    """Apply each module's TAGS as markers on its test items."""
    try:
        pytest = importlib.import_module("pytest")  # only when pytest drives us
    except ImportError:  # pragma: no cover - unittest-only environments
        return

    for item in items:
        module = getattr(item, "module", None)
        if module is None:
            continue
        for name in _markers_for(module):
            marker = getattr(pytest.mark, name, None)
            if marker is not None:
                item.add_marker(marker)


# What the run must leave alone: the production log and the production artifacts. The
# guard in lib/_fsutil refuses known write paths; this measures the result, so a leak
# that bypasses the guard still fails the run it happened in.
BOOK_ROOT = _fixture.BOOK_ROOT
_TREE_ROOT = _fixture.TOOLCHAIN_ROOT
# The tree's log directory is production data too: the suite must not append to the
# run log or the perf history, so it joins the guarded set like the tree's tmp/state.
_TREE_PARTS = ("data/tmp", "data/snapshots", "data/archive", "data/state", "logs")
_BEFORE: dict[str, tuple[int, int]] = {}
_TREE_BEFORE: dict[str, tuple[int, int]] = {}


def pytest_sessionstart(session) -> None:
    global _BEFORE, _TREE_BEFORE
    # The suite never writes the production run log: point the logger at a throwaway
    # directory for the whole session, before anything can open the real file.
    import tempfile

    os.environ.setdefault(
        "BOOK_LOG_DIR", os.path.join(tempfile.mkdtemp(prefix="book-test-logs-"), "logs")
    )
    _BEFORE = _isolation.snapshot(BOOK_ROOT)
    _TREE_BEFORE = _isolation.snapshot(_TREE_ROOT, _TREE_PARTS)


def pytest_sessionfinish(session, exitstatus) -> None:
    if os.environ.get("BOOK_ALLOW_REPO_WRITES") == "1":
        return  # an operator debugging a leak, not a gate run
    diff = _isolation.changes(_BEFORE, _isolation.snapshot(BOOK_ROOT))
    for path, what in _isolation.changes(
        _TREE_BEFORE, _isolation.snapshot(_TREE_ROOT, _TREE_PARTS)
    ).items():
        diff[f"tree/{path}"] = what
    if os.environ.get("BOOK_LOG_DIR"):
        # A gate run writes its own log directory, and the runner also rotates the
        # shared run log while it works. Those lines are the gate reporting on itself,
        # not a case editing the book — the guard that matters (the manuscript, the
        # baselines, the artifacts) is untouched by this filter.
        # The gate's own report (`logs/gate/...`) is the runner reporting on itself, not
        # a case writing production data: filter the gate subdirectory only, so a case
        # touching the real run log or perf history still fails the run.
        gate_prefix = os.path.join("tree", "logs", "gate") + os.sep
        diff = {
            path: what
            for path, what in diff.items()
            if not path.startswith(gate_prefix)
            and not path.startswith(os.path.join("logs", "gate") + os.sep)
        }
    if not diff:
        return
    print("\nthe suite wrote into the production directories:")
    print(_isolation.report(diff))
    print("(guarded by lib/_fsutil; set BOOK_ALLOW_REPO_WRITES=1 only to debug)")
    session.exitstatus = 1
