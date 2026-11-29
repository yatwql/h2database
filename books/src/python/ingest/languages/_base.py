#!/usr/bin/env python3
"""Language-agnostic contract for source digests.

An analyzer turns one source tree into the inventory shape the rest of the
pipeline consumes:

    {package/module: {path, summary, files, lines, depends_on,
                      failures: [{type, mode, reason, rel, line}],
                      invariants: [{kind, text, rel, line}],
                      classes: [{name, file, lines, public, kind, summary,
                                 public_methods, api}]}}

`failures` are what the package raises (a `throw` site or a declared `throws`) and
`invariants` are the statements and comments that pin a rule down. Both are empty for a
language that does not extract them: an empty list says "nothing recorded", and every
consumer renders it as an empty block instead of failing. `invariant_words` is the word
list the comment scan matched — the rows are what a keyword filter found, and the block
that prints them says so.

Analyzers only read the tree; parsing is per language and never shared.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

FIRST_SENTENCE = re.compile(r'(?<=[.!?])\s+')


def first_sentence(text: str, limit: int = 220) -> str:
    """First sentence of a doc comment, whitespace-normalised."""
    body = ' '.join(text.split())
    if not body:
        return ''
    return FIRST_SENTENCE.split(body)[0][:limit]


@dataclass
class Unit:
    """One declared type (class / struct / trait / enum)."""

    name: str
    file: str
    lines: int
    public: bool
    kind: str
    summary: str = ''
    api: list[str] = field(default_factory=list)
    api_lines: dict[str, int] = field(default_factory=dict)
    rel: str = ''

    def as_dict(self) -> dict:
        return {
            'name': self.name, 'file': self.file, 'rel': self.rel,
            'lines': self.lines, 'public': self.public, 'kind': self.kind,
            'summary': self.summary, 'public_methods': len(self.api),
            'api': sorted(set(self.api))[:24],
            'api_lines': dict(sorted(self.api_lines.items())[:24]),
        }


@dataclass
class Module:
    """One package (Java) or module directory (Python/Rust)."""

    package: str
    path: str
    summary: str = ''
    files: int = 0
    lines: int = 0
    depends_on: dict[str, int] = field(default_factory=dict)
    units: list[Unit] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)
    invariants: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        units = [u.as_dict() for u in sorted(self.units, key=lambda u: -u.lines)]
        return {
            'path': self.path, 'summary': self.summary, 'files': self.files,
            'lines': self.lines, 'depends_on': dict(sorted(self.depends_on.items(),
                                                            key=lambda kv: -kv[1])[:8]),
            'failures': self.failures,
            'invariants': self.invariants,
            'classes': units,
            'public_classes': [u['name'] for u in units if u['public']],
        }


def coordinate_path(root: str, rel: str) -> str:
    """A unit's path restated as a coordinate: relative to the analyzed root, `/`-separated.

    A coordinate cell in the book is `包路径/文件名:行号` (`a/b/Widget.java:12`), the shape
    FR-03 declares. The parsers hand back a path relative to the working directory, which
    names the checkout layout (`<repo>/src/main/a/b/...`) instead of the package — a path
    the reader cannot follow without knowing where the tree was mounted, and a fourth
    convention next to the two the manuscript already writes.
    """
    inside = os.path.relpath(os.path.abspath(rel), os.path.abspath(root))
    if inside.startswith(os.pardir):
        return rel.replace(os.sep, '/')
    return inside.replace(os.sep, '/')


def coordinates(root: str, rows: list[dict]) -> list[dict]:
    """Failure/invariant rows with `rel` restated as a coordinate path.

    The same rewrite a unit gets: a row's file is printed in the book as `文件:行号`, so
    it leaves the adapter in the convention the manuscript already reads.
    """
    return [{**row, 'rel': coordinate_path(root, row['rel'])} for row in rows]


class Analyzer:
    """Base analyzer: subclasses implement the language-specific hooks."""

    name = 'base'
    suffixes: tuple[str, ...] = ()
    # The words a comment scan matches to decide it states a rule, when the language
    # extracts comment invariants. The inventory carries them so the block that prints the
    # rows can say what they were selected by: a keyword filter is not a complete list of
    # the rules a source states, and a table that says "all" without saying "matched by
    # these words" claims more than the scan did. Empty for a language that has none.
    invariant_words: tuple[str, ...] = ()
    # The file whose doc comment speaks for the whole package or module, when the
    # language has one (Java's `package-info.java`). Naming it keeps a class doc from
    # standing in for its package: the package then says whatever that file says,
    # including nothing.
    module_doc_file = ''

    def package_of(self, root: str, path: str) -> str:
        """Package/module name for a file (default: its directory path)."""
        rel = os.path.dirname(os.path.relpath(path, root))
        return rel.replace(os.sep, '.') or 'root'

    def parse(self, path: str) -> Module:
        """Parse one file into a Module fragment."""
        raise NotImplementedError

    def analyze(self, root: str) -> dict:
        """Digest the whole tree into the inventory structure."""
        modules: dict[str, Module] = {}
        for path in self.discover(root):
            fragment = self.parse(path)
            # the package/module name is resolved against the analyzed root
            key = self.package_of(root, path) or fragment.package
            target = modules.setdefault(key, Module(package=key, path=fragment.path))
            speaks_for_module = (
                not self.module_doc_file or os.path.basename(path) == self.module_doc_file
            )
            if speaks_for_module:
                target.summary = target.summary or fragment.summary
            target.files += 1
            target.lines += fragment.lines
            # every `rel` leaves here as a coordinate path: the fact blocks and the
            # coordinate appendix print it verbatim as `文件:行号`
            for unit in fragment.units:
                unit.rel = coordinate_path(root, unit.rel)
            target.units.extend(fragment.units)
            target.failures.extend(coordinates(root, fragment.failures))
            target.invariants.extend(coordinates(root, fragment.invariants))
            for dep, count in fragment.depends_on.items():
                if dep != key:
                    target.depends_on[dep] = target.depends_on.get(dep, 0) + count
        return {
            'root': os.path.abspath(root),
            'language': self.name,
            'invariant_words': list(self.invariant_words),
            'totals': {'packages': len(modules),
                       'files': sum(m.files for m in modules.values()),
                       'lines': sum(m.lines for m in modules.values())},
            'packages': {name: module.as_dict() for name, module in sorted(modules.items())},
        }

    def discover(self, root: str) -> list[str]:
        """Every source file under ``root`` with a recognised suffix."""
        found: list[str] = []
        for dirpath, _dirs, files in os.walk(root):
            for name in files:
                if name.endswith(self.suffixes):
                    found.append(os.path.join(dirpath, name))
        return sorted(found)
