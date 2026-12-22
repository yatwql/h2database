#!/usr/bin/env python3
"""Generic production-vs-auxiliary classification for package and source paths.

A package or directory that lives under a test, example, documentation, benchmark,
fixture, demo, sample or tooling-script path segment is not part of the library's
public production surface. The rule is deliberately language/repository-agnostic:
it reads path segments only and names no real tree.

Kept in `lib` so both `ingest` (source model, chapter planning, outline) and
`audit` (coverage matrix, book score) ask one definition.
"""

from __future__ import annotations

import os
import re

NON_PRODUCTION_SEGMENTS = frozenset(
    {
        "test",
        "tests",
        "testing",
        "__tests__",
        "spec",
        "specs",
        "testdata",
        "benches",
        "examples",
        "docs",
        "docs_src",
        "benchmark",
        "benchmarks",
        "fixture",
        "fixtures",
        "demo",
        "demos",
        "samples",
        "scripts",
    }
)
NON_PRODUCTION_PREFIXES = ("test_", "test-", "examples_")
NON_PRODUCTION_SUFFIXES = (
    "_test",
    "-test",
    "_tests",
    "-tests",
    "_testing",
    "-testing",
)
SPLIT_RE = re.compile(r"[/.\\]+")
TEST_FILE_RE = re.compile(r"(_test\.|\.test\.|\.spec\.|_spec\.|^(?:test|tests)\.)")
# Java's CamelCase test naming is case-sensitive; lowercasing first would make a
# name such as `Latest` look like it ends with the test suffix.
JAVA_TEST_FILE_RE = re.compile(r"(?:Test|Tests|IT|Spec)\.java$")

# Directories that hold generated output, dependencies or caches rather than the
# project's own sources. Hidden directories (VCS state, virtualenvs, tool caches) are
# skipped as well, so a walk never reads a local `.venv` or a build copy as source.
ARTIFACT_DIRS = frozenset(
    {
        "__pycache__",
        "build",
        "dist",
        "generated",
        "generated-sources",
        "generated-test-sources",
        "htmlcov",
        "node_modules",
        "out",
        "pip-wheel-metadata",
        "site-packages",
        "target",
        "vendor",
        "venv",
    }
)
ARTIFACT_DIR_SUFFIXES = (".egg-info", ".dist-info")


def is_artifact_dir(name: object) -> bool:
    """Whether a directory name is dependency, cache or build output."""
    lowered = str(name or "").strip().lower()
    if not lowered:
        return False
    if lowered.startswith("."):
        return True
    if lowered in ARTIFACT_DIRS:
        return True
    return lowered.endswith(ARTIFACT_DIR_SUFFIXES)


def _segment_is_nonproduction(segment: str) -> bool:
    lowered = segment.strip().lower()
    if not lowered:
        return False
    return (
        lowered in NON_PRODUCTION_SEGMENTS
        or lowered.startswith(NON_PRODUCTION_PREFIXES)
        or lowered.endswith(NON_PRODUCTION_SUFFIXES)
    )


def _segments(value: object) -> list[str]:
    return [part for part in SPLIT_RE.split(str(value or "").strip()) if part]


def non_production_segment(name: object, path: object = "") -> str:
    """First non-production segment in a package name or path, '' when production."""
    for segment in [*_segments(name), *_segments(path)]:
        if _segment_is_nonproduction(segment):
            return segment
    return ""


def is_nonproduction_package(name: object, path: object = "") -> bool:
    """Whether a package name or its declared source path is auxiliary, not production."""
    return bool(non_production_segment(name, path))


def is_nonproduction_path(path: object) -> bool:
    """Whether a source path's directory segments mark auxiliary code (not its filename)."""
    rel = str(path or "").replace("\\", "/")
    directory = os.path.dirname(rel)
    if not directory:
        return False
    return bool(non_production_segment(directory))


def is_test_filename(name: object) -> bool:
    """Whether a file's basename follows a common test-file naming convention.

    A leading `test_` is deliberately not enough on its own: path segments decide
    whether a module lives under a test tree, so production modules such as
    `test_report.py` or `audit/test_redundancy.py` stay in the production inventory.
    """
    raw = os.path.basename(str(name or "").replace("\\", "/"))
    base = raw.lower()
    return bool(base) and bool(TEST_FILE_RE.search(base) or JAVA_TEST_FILE_RE.search(raw))
