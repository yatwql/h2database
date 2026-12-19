#!/usr/bin/env python3
"""One source-excerpt block, built from the tree instead of from memory.

Two callers need it: `manuscript/excerpt.py` prints one for a person to paste, and
`ingest/chapters.py` writes one into a generated chapter so a new book starts with real
quoted code instead of a description of it. The citation head, the fence language and the
line selection are therefore decided here, once.

The lines are read from the analysed tree (`[sources].src_main`), so a block this module
builds is, by construction, the span it cites — which is what `audit/content_depth.py`
re-checks afterwards.
"""

from __future__ import annotations

import os

from lib import _fsutil
from lib._lazy import config as _config

# What a fence is labelled when the book's `[sources].suffixes` map says nothing: the
# languages this toolchain ships adapters for.
BUILTIN_LANG = {
    ".java": "java",
    ".py": "python",
    ".rs": "rust",
    ".kt": "kotlin",
    ".go": "go",
    ".c": "c",
}
DEFAULT_LINES = 12
# Languages whose line comment is not `//`; the citation head is a comment in the
# quoted language, so a Python excerpt does not open with an invalid `//` line.
COMMENT_PREFIX = {"python": "#"}


def locate(name: str, root: str | None = None) -> str:
    """The source file for a citation: exact path first, then by basename.

    `root` is passed by a caller that resolves the tree itself (`manuscript/excerpt.py` does,
    so a test can point the tool at a directory); the default is this book's source tree.
    """
    base_dir: str = root or _config.source_tree("src_main")
    direct = os.path.join(base_dir, name)
    if os.path.isfile(direct):
        return direct
    base = os.path.basename(name)
    for folder, _dirs, files in os.walk(base_dir):
        if base in files:
            return os.path.join(folder, base)
    raise FileNotFoundError(name)


def lang_of(name: str, declared: dict[str, str] | None = None) -> str:
    """The fence language for a file, from the book's declared suffix map.

    `[sources].suffixes` is the config's answer, so a book that analyses a language this
    toolchain does not ship keeps working; the builtin map is only the fallback for a book
    that declares nothing. `declared` is the injection seam: labelling a fence is a pure
    decision, so it can be asked without a book on disk.
    """
    if declared is None:
        try:
            declared = dict(_config.SOURCES.get("suffixes") or {})
        except (_config.ConfigError, OSError):
            # labelling a fence is not a reason to fail: the builtin map answers it
            declared = {}
    suffix = os.path.splitext(name)[1]
    for lang, own in declared.items():
        if own == suffix:
            return str(lang)
    return BUILTIN_LANG.get(suffix, "")


def build(path: str, start: int, end: int | None = None) -> str:
    """A ready-to-paste excerpt block for one span of a file already located.

    `path` is the resolved source file: a caller that had to find it (the excerpt command
    reports the miss its own way) does not need this module to search the tree again, and a
    caller that did not (a generated chapter) starts from `block` below.
    """
    lines = _fsutil.read_lines(path)
    last = end or start
    if start < 1 or last < start or last > len(lines):
        return ""
    body = [line.rstrip() for line in lines[start - 1 : last]]
    language = lang_of(path)
    mark = COMMENT_PREFIX.get(language, "//")
    head = f"{mark} {os.path.basename(path)}:{start}-{last}"
    return "\n".join([f"```{language}", head, *body, "```"])


def block(name: str, start: int, end: int | None = None) -> str:
    """A ready-to-paste excerpt block for one span, or '' when it cannot be built."""
    try:
        path = locate(name)
    except FileNotFoundError:
        return ""
    return build(path, start, end)


def first_span(name: str, line: int, span: int = DEFAULT_LINES) -> tuple[int, int] | None:
    """A readable span starting at `line`, clamped to the file."""
    try:
        total = len(_fsutil.read_lines(locate(name)))
    except FileNotFoundError:
        return None
    if not 1 <= line <= total:
        return None
    start = max(1, min(line, total - span + 1)) if total > span else 1
    return start, min(total, start + span - 1)
