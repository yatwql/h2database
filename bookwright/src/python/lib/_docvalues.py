#!/usr/bin/env python3
"""The numbers a reference manual writes for configuration keys.

A manual is where a reader learns what a threshold means, and it restates the value in
prose while the value itself lives in configuration. That restatement is written by
hand, so it drifts: one global `0.9`→`0.9-dev` replacement rewrote two thresholds
(`epub_size_ratio` as `0.9-dev5`, `layout_body_min_ratio` as `0.9-dev`) and no gate
noticed. Mentioning a key is not the same as stating its value, so the value needs its
own comparison — this module is that comparison, and `audit/doc_drift.py` reports it.

Only two positions state a value, and both are read: a table row whose value column holds
nothing but code-font numbers (paired with the key column positionally), and a
`（默认 N）` parenthesis, the manual's wording for the packaged default. Every other
number on the line is a measurement, an example, a formula operand or a budget in other
units; guessing which key it belongs to would invent findings, so it is skipped.
"""

from __future__ import annotations

import glob
import json
import os
import re

from lib import _fsutil, _mdutil
from lib import layout as _layout
from lib._lazy import config as _config

# a number as the reader reads it: `0.85`, `90`, `2.5` — and the leading number of a
# token like `0.9-dev5`, which is what a global version replacement leaves behind
MANUAL_NUMBER_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)")
# "1 + ratio", "2×`layout_print_margin_min_mm`": the number is an operand of the
# expression the sentence builds, not the value the key holds
FORMULA_SUFFIX_RE = re.compile(r"^\s*[+×÷*/=]")
# "0.8–0.9", "14–16px", "10–40": the manual is naming an interval, so neither end is the
# single configured value
RANGE_SUFFIX_RE = re.compile(r"^\s*[–—~～-]\s*\d")
RANGE_PREFIX_RE = re.compile(r"\d\s*[–—~～-]\s*$")
# "~50s", "约 300 秒": a rough figure, not the resolved value
APPROX_PREFIX_RE = re.compile(r"[~≈约]\s*$")
# "300 秒", "16mm", "951 页": these measure something else (a step budget, a margin, a
# page count) instead of stating this key's value. `%` is the one exception: "85%"
# restates the ratio 0.85 and must match it rather than be dropped.
NUMBER_UNIT_RE = re.compile(r"^\s*(%|mm|cm|px|em|pt|ms|s|h|MB|KB|GB|秒|毫秒|页|行|列|个|处|张)")
# the manual writes a value in code font and attributes a packaged default to 默认;
# the code span itself is `lib/_mdutil`'s shape, read here rather than compiled again
CODE_NUMBER_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*(%?)")
VALUE_PAREN_RE = re.compile(r"（([^（）]*)）")
# keys that share one cell are written `a` / `b`; anything else between two of them is
# prose, which means the second mention is being explained, not given a value
KEY_SEPARATOR_RE = re.compile(r"^[\s/、,，`]*$")
# two decimals written in the manual and parsed from JSON compare equal, so the
# tolerance only absorbs binary-float noise from `value / 100`
VALUE_TOLERANCE = 1e-9


def manual_files(manual_dir: str | None = None) -> list[str]:
    """The reference manuals: the corpus where a threshold is restated as prose."""
    directory = manual_dir or os.path.join(_config.DOCS_DIR, "manuals")
    return sorted(glob.glob(os.path.join(directory, "**", "*.md"), recursive=True))


def manual_values() -> dict[str, tuple[float, float]]:
    """Every key that holds a number: (packaged default, effective value).

    Both layers are read, because the manual documents both: its 默认 column names the
    value shipped in `lib/_defaults/` and the layout profiles, and the config manual
    spells out that a book's `[toolchain]` (then `style.json`) overrides it key by key.
    Booleans and strings are switches and words, not thresholds, so they carry nothing
    to compare.
    """
    defaults: dict = dict(_layout.DEFAULTS)
    defaults.update(_layout.PRINT_DEFAULTS)
    try:
        packaged = json.loads(_fsutil.read_text_raw(_config.default_path("base.json")))
    except (OSError, ValueError):
        packaged = {}
    for key, value in (packaged.get("toolchain") or {}).items():
        defaults.setdefault(key, value)
    effective = {**defaults, **(_config.current().thresholds or {})}
    values: dict[str, tuple[float, float]] = {}
    for key, value in effective.items():
        default = defaults.get(key, value)
        if isinstance(value, bool) or isinstance(default, bool):
            continue
        if not isinstance(value, (int, float)):
            continue
        values[key] = (
            float(default) if isinstance(default, (int, float)) else float(value),
            float(value),
        )
    return values


def _code_tokens(text: str) -> list[tuple[int, int, str]]:
    """(start, end, name) for every backticked token: the manual's way to name a key."""
    return [
        (match.start(), match.end(), match.group(0)[1:-1].strip())
        for match in _mdutil.INLINE_CODE_RE.finditer(text)
    ]


def _skip_number(text: str, start: int, end: int) -> bool:
    """Whether this span is a number no reader would take as the key's value."""
    rest = text[end:]
    before = text[:start]
    unit = NUMBER_UNIT_RE.match(rest)
    return bool(
        FORMULA_SUFFIX_RE.match(rest)
        or RANGE_SUFFIX_RE.match(rest)
        or RANGE_PREFIX_RE.search(before)
        or APPROX_PREFIX_RE.search(before)
        or (unit and unit.group(1) != "%")
    )


def _numbers(text: str) -> list[float]:
    """The numbers in this text a reader would read as a stated value."""
    out = []
    for match in MANUAL_NUMBER_RE.finditer(text):
        if _skip_number(text, match.start(), match.end()):
            continue
        value = float(match.group(1))
        unit = NUMBER_UNIT_RE.match(text[match.end() :])
        out.append(value / 100.0 if unit and unit.group(1) == "%" else value)
    return out


def _key_runs(text: str, known: dict[str, tuple[float, float]]) -> list[list[str]]:
    """Key names written next to each other; prose between two of them starts a run."""
    runs: list[list[str]] = []
    previous = 0
    for start, end, name in _code_tokens(text):
        if name not in known:
            continue
        if runs and KEY_SEPARATOR_RE.match(text[previous:start]):
            runs[-1].append(name)
        else:
            runs.append([name])
        previous = end
    return runs


def _value_cell(cell: str) -> list[float]:
    """The numbers a table's value column states, if that is all the cell holds.

    `| `0.9` / `0.85` |` is a value column; `未配置（只报数）` and a sentence with a
    reading in it are not, and pairing their numbers with the key would invent a
    mismatch the manual never wrote.
    """
    tokens = [name for _, _, name in _code_tokens(cell)]
    if not tokens or _mdutil.INLINE_CODE_RE.sub("", cell).strip(" \t`/、,，") != "":
        return []
    values = []
    for token in tokens:
        text = token.strip()
        match = CODE_NUMBER_RE.match(text)
        if match is None or _skip_number(text, 0, match.end()):
            return []
        value = float(match.group(1))
        values.append(value / 100.0 if match.group(2) == "%" else value)
    return values


def stated_values(line: str, known: dict[str, tuple[float, float]]):
    """(key, number, attributed to the default) for every value the line states.

    Two forms state one: a table row whose value column holds nothing but code-font
    numbers (paired with the key column positionally), and a `（默认 N）` parenthesis,
    which is the manual's wording for the packaged default. A number outside both is a
    measurement, an example or an expression, and guessing which key it belongs to would
    trade a real check for invented findings.
    """
    stated: list[tuple[str, float, bool]] = []
    if line.lstrip().startswith("|"):
        cells = line.split("|")
        for index, cell in enumerate(cells[:-1]):
            runs = _key_runs(cell, known)
            # several separate mentions in one cell: the value column cannot say which
            # of them it belongs to, so the row is left alone rather than half-guessed
            if len(runs) != 1:
                continue
            values = _value_cell(cells[index + 1])
            # a column that states fewer numbers than it names keys leaves the rest
            # unstated; `zip` stops there instead of inventing a pairing
            stated += [(name, value, False) for name, value in zip(runs[0], values, strict=False)]
    for paren in VALUE_PAREN_RE.finditer(line):
        inner = paren.group(1)
        where = inner.find("默认")
        if where < 0:
            continue
        values = _numbers(inner[where + len("默认") :])
        owner = ""
        for _, _, name in _code_tokens(line[: paren.start()]):
            if name in known:
                owner = name
        if owner and values:
            stated.append((owner, values[0], True))
    return stated


def tree_values() -> dict[str, float]:
    """Thresholds from the checkout's tree configuration, ignoring a book's override.

    The repository's manual describes the toolchain tree; an operator may select a
    book whose local ``meta/config/base.json`` narrows a threshold, and that override
    must not turn the tree manual red.
    """
    tree = os.path.join(_config.TOOLCHAIN_ROOT, "data", "config", "base.json")
    try:
        payload = json.loads(_fsutil.read_text_raw(tree))
    except (OSError, ValueError):
        return {}
    return {
        key: float(value)
        for key, value in (payload.get("toolchain") or {}).items()
        if isinstance(value, (int, float)) and not isinstance(value, bool)
    }


def mismatches(
    files: list[str] | None = None, values: dict[str, tuple[float, float]] | None = None
):
    """(path, line, key, written, effective) for every number that names no real value.

    A number that matches either the packaged default or the effective value passes: the
    manual's 默认 column is a true statement about the packaged layer, and the config
    manual documents the book's override on top of it. A number that matches neither
    names two different values for one key, which is the defect.
    """
    known = values if values is not None else manual_values()
    if not known:
        return
    tree = tree_values() if values is None else {}
    for path in files if files is not None else manual_files():
        for lineno, line in enumerate(_fsutil.read_lines(path), start=1):
            for name, written, attributed in stated_values(line, known):
                default, effective = known[name]
                if abs(written - effective) <= VALUE_TOLERANCE:
                    continue
                if attributed and abs(written - default) <= VALUE_TOLERANCE:
                    continue
                if name in tree and abs(written - tree[name]) <= VALUE_TOLERANCE:
                    continue
                yield path, lineno, name, written, effective
