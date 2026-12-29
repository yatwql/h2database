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
# A complete declaration/method is preferred over a fixed line window; this bounds how
# far a span scan may run before giving up rather than returning an unclosed fragment.
MAX_COMPLETE_LINES = 240
# Languages whose line comment is not `//`; the citation head is a comment in the
# quoted language, so a Python excerpt does not open with an invalid `//` line.
COMMENT_PREFIX = {"python": "#"}


def citation_path(path: str, root: str | None = None) -> str:
    """The file path a citation head carries: tree-relative when inside the source root.

    A bare basename is ambiguous as soon as two files share it, and the gates resolve a
    head by the path it names. Files outside the tree (a caller quoting a pasted path or
    a test fixture) keep the basename form.
    """
    if not os.path.isabs(path):
        return path.replace("\\", "/")
    try:
        base_dir = root or _config.source_tree("src_main")
    except (_config.ConfigError, OSError):
        return os.path.basename(path)
    try:
        rel = os.path.relpath(path, base_dir)
    except ValueError:
        return os.path.basename(path)
    if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel):
        return os.path.basename(path)
    return rel.replace(os.sep, "/")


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
    while body and not body[-1].strip():
        body.pop()
    if not body:
        return ""
    last = start + len(body) - 1
    language = lang_of(path)
    mark = COMMENT_PREFIX.get(language, "//")
    head = f"{mark} {citation_path(path)}:{start}-{last}"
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


def _strip_code_line(line: str) -> str:
    """Remove comments and quoted strings so brace counting sees code only."""
    out: list[str] = []
    quote = ""
    escaped = False
    index = 0
    while index < len(line):
        char = line[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
            index += 1
            continue
        if char in ('"', "'", "`"):
            quote = char
            index += 1
            continue
        if line.startswith("//", index):
            break
        if char == "#":
            # Python comments; harmless for C preprocessor lines, which start with #
            break
        out.append(char)
        index += 1
    return "".join(out)


def _python_span(lines: list[str], start_index: int) -> tuple[int, int] | None:
    base = len(lines[start_index]) - len(lines[start_index].lstrip())
    end = start_index
    saw_body = False
    for index in range(start_index + 1, min(len(lines), start_index + MAX_COMPLETE_LINES)):
        raw = lines[index]
        if not raw.strip():
            end = index
            continue
        indent = len(raw) - len(raw.lstrip())
        if indent <= base:
            break
        saw_body = True
        end = index
    if not saw_body:
        return None
    return start_index + 1, end + 1


def _brace_span(lines: list[str], start_index: int) -> tuple[int, int] | None:
    depth = 0
    opened = False
    limit = min(len(lines), start_index + MAX_COMPLETE_LINES)
    for index in range(start_index, limit):
        code = _strip_code_line(lines[index])
        for char in code:
            if char == "{":
                depth += 1
                opened = True
            elif char == "}":
                depth -= 1
                if opened and depth == 0:
                    return start_index + 1, index + 1
        if not opened and index >= start_index + 8:
            # No body within reach: a declaration/alias/abstract member is one line.
            return start_index + 1, start_index + 1
        if not opened and ";" in code:
            return start_index + 1, start_index + 1
    if opened:
        return None  # never hand out an unclosed brace fragment
    return start_index + 1, start_index + 1


def complete_span(
    name: str, line: int, *, max_lines: int = MAX_COMPLETE_LINES, root: str | None = None
) -> tuple[int, int] | None:
    """Line span of the complete declaration/method starting at ``line``.

    Python blocks follow indentation; brace languages balance braces (ignoring comments
    and string literals) and return None rather than an unclosed fragment. A missing
    file or out-of-range line returns None.
    """
    try:
        path = locate(name, root=root)
        lines = _fsutil.read_lines(path)
    except (FileNotFoundError, OSError):
        return None
    if not 1 <= int(line) <= len(lines):
        return None
    start = int(line) - 1
    if path.endswith(".py"):
        span = _python_span(lines, start)
    else:
        span = _brace_span(lines, start)
    if span is None:
        return None
    if span[1] - span[0] + 1 > max_lines:
        return None
    return span


def complete_text(
    name: str, line: int, *, max_lines: int = MAX_COMPLETE_LINES, root: str | None = None
) -> str:
    """Raw source text of the complete declaration/method at ``line``, or ''."""
    try:
        path = locate(name, root=root)
        lines = _fsutil.read_lines(path)
    except (FileNotFoundError, OSError):
        return ""
    span = complete_span(name, line, max_lines=max_lines, root=root)
    if span is None:
        return ""
    # `read_lines` keeps each line's newline; joining with one more would double every
    # blank line and shift every body-analysis anchor by its line index.
    return "\n".join(source.rstrip("\r\n") for source in lines[span[0] - 1 : span[1]])


def complete_block(
    name: str, line: int, *, max_lines: int = MAX_COMPLETE_LINES, root: str | None = None
) -> str:
    """A ready-to-paste fenced excerpt of the complete declaration/method."""
    try:
        path = locate(name, root=root)
        lines = _fsutil.read_lines(path)
    except (FileNotFoundError, OSError):
        return ""
    span = complete_span(name, line, max_lines=max_lines, root=root)
    if span is None:
        return ""
    body = [line.rstrip() for line in lines[span[0] - 1 : span[1]]]
    while body and not body[-1].strip():
        body.pop()
    if not body:
        return ""
    last = span[0] + len(body) - 1
    language = lang_of(path)
    mark = COMMENT_PREFIX.get(language, "//")
    head = f"{mark} {citation_path(path, root)}:{span[0]}-{last}"
    return "\n".join([f"```{language}", head, *body, "```"])
