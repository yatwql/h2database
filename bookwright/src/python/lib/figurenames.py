#!/usr/bin/env python3
"""The names a drawing points at, and the source tree that answers for them.

Three callers ask two questions of one tree. `audit/figure_members.py` asks whether every
name a drawing asserts exists here at all; `audit/figure_facts.py` asks which *types* a
drawing names and which files declare them, so a `源：` row can be judged as speaking for
the drawing; and `manuscript/diagram_assets.py --regenerate` asks both *before* it writes
a figure, so a name nobody could have read in the source never reaches the manuscript.
The questions need the same two walks of the tree, so they live here — the one layer all
three may import.

Which names a drawing asserts is not a question about the tree: that is
`_mdfigures.asserted_names`, beside the other shapes a figure is made of.
"""

from __future__ import annotations

import os
import re

from lib import _fsutil, _mdfigures
from lib._lazy import config as _config

DECLARED_CLASS = re.compile(r"\b(?:class|interface|enum|record)\s+([A-Z]\w*)")
# a declaration line ends in one of these after its name
FIELD = re.compile(r"^\s*(?:@\w+\s*)*(?:[\w<>\[\],.?\s]+?)\s+([A-Za-z_]\w*)\s*(?:=|;)")
METHOD = re.compile(r"^\s*(?:@\w+\s*)*(?:[\w<>\[\],.?\s]+?)\s+([A-Za-z_]\w*)\s*\(")
KEYWORDS = {
    "if",
    "for",
    "while",
    "switch",
    "catch",
    "return",
    "new",
    "else",
    "try",
    "synchronized",
    "assert",
    "throw",
    "case",
    "do",
    "super",
    "this",
}


def declarations(lines: list[str]) -> set[str]:
    """Field and method names declared in a range of source lines."""
    names: set[str] = set()
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "*", "/*", "#")):
            continue
        found = DECLARED_CLASS.search(stripped)
        if found:
            names.add(found.group(1))
        for pattern in (METHOD, FIELD):
            m = pattern.match(stripped)
            if m and m.group(1) not in KEYWORDS and not m.group(1).startswith(("0", "1")):
                names.add(m.group(1))
                break
    return names


def source_names(roots: list[str]) -> set[str]:
    """Every identifier the source tree spells anywhere: declarations, calls, imports.

    The vocabulary, not the declaration table. A drawing naming `FileChannel` is claiming
    the book's code uses it, and the code does — the question here is whether a name
    exists in this tree at all, not where it is declared.

    Which files are source files is what `[sources]` says: the suffixes of the languages
    the book declares, read here rather than assumed. A module that decided one suffix was
    *the* source suffix would read nothing in a tree of any other language, and an empty
    vocabulary calls every name a drawing asserts absent.
    """
    suffixes = tuple(_config.source_suffixes())
    names: set[str] = set()
    for root in roots:
        for folder, _dirs, files in os.walk(root):
            for name in files:
                if not name.endswith(suffixes):
                    continue
                path = os.path.join(folder, name)
                try:
                    with open(path, encoding="utf-8", errors="replace") as handle:
                        text = handle.read()
                except OSError:
                    continue
                names |= set(_mdfigures.WORD_RE.findall(text))
                names |= declarations(text.split("\n"))
    return names


def file_index(roots: list[str]) -> dict[str, list[str]]:
    """Basename -> every file one of the source roots carries under it.

    A tag names a file the way the prose does (`Plan:22`), so a reader of a tag has
    to turn that name into a path; the walk happens once per run because every untraced
    figure would otherwise repeat it. The same index answers the other half of the
    question — which type a name is and what file declares it (`named_types`) — because
    two walks of one tree are two chances to disagree about it.
    """
    index: dict[str, list[str]] = {}
    for root in roots:
        for folder, _dirs, files in os.walk(root):
            for name in files:
                index.setdefault(name, []).append(os.path.join(folder, name))
    return index


def named_types(
    body: list[str],
    index: dict[str, list[str]],
    suffixes: tuple[str, ...],
    cache: dict[str, str],
) -> dict[str, set[str]]:
    """The declared types a fence names, and the files that declare each one.

    A fence names a type by writing it in one of the shapes `_mdfigures.asserted_names`
    collects — a call, a qualified `Type.member`, a backticked camelCase name — and the
    declaration index says whether the name is a type at all: `Widget` is looked up as
    that identifier plus one of the tree's suffixes, and the file carrying it is read for
    its `class`/`interface`/`enum`/`record` line. A name with no such file, or one whose
    file declares something else, is not a declared type: a page label, a column header and
    an example object are not, and counting them would invent a finding. A type that is only
    *mentioned* — `TableFilter[] filters` in a rendered signature — is not one of those
    shapes either, which is the difference between a drawing that spans two types and a
    drawing of one type that cites another.

    `cache` holds file text across figures: one tree, one read.
    """
    out: dict[str, set[str]] = {}
    for found in _mdfigures.asserted_names(body):
        for suffix in suffixes:
            for path in index.get(f"{found}{suffix}") or []:
                text = cache.get(path)
                if text is None:
                    text = cache[path] = _fsutil.read_text(path)
                if any(match.group(1) == found for match in DECLARED_CLASS.finditer(text)):
                    out.setdefault(found, set()).add(path)
    return out


class SourceTree:
    """One book's source tree, read once: the names it spells, the files it is made of.

    Two walks, because two questions: `names` answers *does this name exist here*, `index`
    answers *which file declares this type*. Both are needed by the writer (`absent`,
    `spans_types`) and one each by the two gates, so a run that reads the tree twice would
    be reading it twice for nothing.
    """

    def __init__(self, roots: list[str]) -> None:
        self.roots = roots
        self.names = source_names(roots)
        self.index = file_index(roots)
        self.suffixes = tuple(_config.source_suffixes())
        self.cache: dict[str, str] = {}

    @classmethod
    def of_book(cls) -> SourceTree | None:
        """The tree this book declares, or None when there is none this run can read.

        A book that declares no `[sources]` — and every fixture book — has nothing to
        check a name against, and an empty vocabulary would call every name absent. `None`
        says "no tree": each caller reports that in its own words instead of accusing the
        drawing of naming something that is not there.

        A tree whose files the declared languages cannot read is the same case: it names
        nothing, so there is nothing to check against. Returning it would let a `[sources]`
        that matches no file accuse the manuscript of naming members the tree lacks.
        """
        try:
            roots = [
                _config.source_tree(root["label"])
                for root in _config.source_roots()
                if root.get("path")
            ]
        except (_config.ConfigError, KeyError, TypeError):
            return None
        readable = [root for root in roots if os.path.isdir(root)]
        if not readable:
            return None
        tree = cls(readable)
        return tree if tree.names else None

    def absent(self, body: list[str]) -> list[str]:
        """The names a drawing asserts that this tree never spells, in order.

        A fence that states it is a sketch (`示意：`) is exempt, exactly as it is in
        `audit/figure_members.py`: an example value in a sketch drawn to explain an idea
        (`Alice`, `IDX_B`) claims nothing about the tree, and a writer that refused it
        would refuse the figures the gate passes.
        """
        if _mdfigures.conceptual_row(body) is not None:
            return []
        return sorted(_mdfigures.asserted_names(body) - self.names)

    def spans_types(self, body: list[str]) -> bool:
        """Whether the drawing names declared types living in two or more files.

        Such a drawing renders no single file's range — a map across classes is not a
        rendering of one — which is why the writer states it as a sketch and the gate
        reports a `源：` row on it (`audit/figure_facts.py`, `UNRELATED_RANGE`).
        """
        types = named_types(body, self.index, self.suffixes, self.cache)
        return len({path for paths in types.values() for path in paths}) > 1
