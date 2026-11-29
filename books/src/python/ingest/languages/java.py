#!/usr/bin/env python3
"""Java analyzer: package structure, Javadoc summaries, public API surface."""
from __future__ import annotations

import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from lib import _fsutil

PACKAGE_RE = re.compile(r'^\s*package\s+([\w.]+)\s*;', re.MULTILINE)
IMPORT_RE = re.compile(r'^\s*import\s+(?:static\s+)?(org\.h2\.[\w.]+?)(?:\.\w+)?\s*;', re.MULTILINE)
TYPE_RE = re.compile(r'^\s*public\s+(?:final\s+|abstract\s+|sealed\s+|non-sealed\s+)*'
                     r'(?:class|interface|enum|record)\s+(\w+)', re.MULTILINE)
ANY_TYPE_RE = re.compile(r'^\s*(?:public\s+)?(?:final\s+|abstract\s+)*'
                         r'(?:class|interface|enum|record)\s+(\w+)', re.MULTILINE)
METHOD_RE = re.compile(r'^\s*public\s+(?:static\s+|final\s+|synchronized\s+|native\s+|'
                       r'default\s+|abstract\s+)*[\w<>\[\],.?\s]+\s+(\w+)\s*\(', re.MULTILINE)
# A Javadoc block. Which one speaks for the file depends on the file: `package-info.java`
# carries the package's own doc (the first block), while an ordinary type file carries the
# doc of its declared type — which is the last block *before* that declaration, not the
# first in the file (a constant or field often comes first and would otherwise stand in).
DOC_RE = re.compile(r'/\*\*([\s\S]*?)\*/')
TAG_RE = re.compile(r'<[^>]+>')
# What a package raises: a `throw` statement names its type (`throw new X(…)`,
# `throw X.get(…)`), and a declaration adds a `throws` clause. A bare `throw e;` re-throws a
# variable whose type this scan does not know, so it records nothing rather than guessing.
THROW_RE = re.compile(r'\bthrow\s+(?:new\s+)?([A-Z][\w]*(?:\.[A-Z][\w]*)*)')
THROWS_RE = re.compile(r'(?<![@\w])throws\s+((?:[a-z_\w]*\.)*[A-Z][\w]*'
                       r'(?:\s*,\s*(?:[a-z_\w]*\.)*[A-Z][\w]*)*)')
ERROR_CODE_RE = re.compile(r'ErrorCode\.([A-Z][A-Z0-9_]*)')
FACTORY_RE = re.compile(r'\s*\.\s*(\w+)\s*\(')
MESSAGE_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')
# An invariant is a rule the code states: an `assert`, or a comment line carrying one of
# these words. The words live in the adapter and not in the book's language pack because
# they are the *analysed* language's comment idioms — the book's own vocabulary
# (style.json `claims.markers`) answers a different question about the manuscript.
INVARIANT_WORDS = ('never', 'always', 'must', '必须', '绝不', '只会')
INVARIANT_LIMIT = 96
REASON_LIMIT = 48
ASSERT_RE = re.compile(r'^\s*assert\b\s*(.*)$')
COMMENT_PREFIXES = ('//', '/*', '*')
# `{@code NULL}` reads as `NULL` in a table cell; the markup is javadoc's, not the rule's.
JAVADOC_TAG_RE = re.compile(r'\{@[\w-]+\s+([^}]*)\}')


class JavaAnalyzer(Analyzer):
    """Digest a Java tree (packages from the package declaration)."""

    name = 'java'
    suffixes = ('.java',)
    module_doc_file = 'package-info.java'

    def package_of(self, root: str, path: str) -> str:
        text = _fsutil.read_text_raw(path)
        match = PACKAGE_RE.search(text)
        return match.group(1) if match else 'default'

    def own_doc(self, text: str, path: str) -> str:
        """The Javadoc that speaks for this file, or '' when it has none.

        `package-info.java` documents its package, so the first block is the answer. Any
        other file documents its declared type, and that doc is the last block *before*
        the declaration: taking the first block would attribute a constant's comment
        ("A keyword.") to a class that has no doc of its own — a claim about the source
        that the extraction never made.

        The declaration searched for is the first one of *any* visibility: a file whose
        top-level type is package-private must not let a public nested type's doc stand
        for it.
        """
        if os.path.basename(path) == self.module_doc_file:
            first = DOC_RE.search(text)
            return first.group(1) if first else ''
        declared = ANY_TYPE_RE.search(text)
        limit = declared.start() if declared else len(text)
        found = ''
        for match in DOC_RE.finditer(text, 0, limit):
            found = match.group(1)
        return found

    def parse(self, path: str) -> Module:
        text = _fsutil.read_text_raw(path)
        package = self.package_of('', path)
        lines = text.count('\n') + 1
        doc = self.own_doc(text, path)
        summary = first_sentence(TAG_RE.sub(' ', doc.replace('*', ' '))) if doc else ''
        names = TYPE_RE.findall(text) or ANY_TYPE_RE.findall(text)
        api = METHOD_RE.findall(text)
        api_lines: dict[str, int] = {}
        for lineno, line in enumerate(text.split('\n'), start=1):
            match = METHOD_RE.match(line)
            if match:
                api_lines.setdefault(match.group(1), lineno)
        rel = os.path.relpath(path)
        units = [Unit(name=name, file=os.path.basename(path), lines=lines,
                      public=bool(TYPE_RE.findall(text)), kind='type',
                      summary=summary, api=api, api_lines=api_lines, rel=rel)
                 for name in names[:1]]
        deps: dict[str, int] = {}
        for target in IMPORT_RE.findall(text):
            parent = target.rsplit('.', 1)[0]
            deps[parent] = deps.get(parent, 0) + 1
        return Module(package=package, path=os.path.dirname(os.path.relpath(path)).replace(os.sep, '/'),
                      summary=summary, lines=lines, depends_on=deps, units=units,
                      failures=self.failures_in(text, rel),
                      invariants=self.invariants_in(text, rel))

    def failures_in(self, text: str, rel: str) -> list[dict]:
        """Every throw site and every declared `throws`, in source order.

        `reason` is what the source states about the trigger: the `ErrorCode` constant when
        the throw names one, else a message literal, else nothing — the block prints a dash
        rather than inventing a cause.
        """
        rows: list[dict] = []
        for lineno, line in enumerate(text.split('\n'), start=1):
            thrown = THROW_RE.search(line)
            if thrown:
                rows.append({'type': self._simple(thrown.group(1)), 'mode': 'throw',
                             'reason': self._reason(line, thrown), 'rel': rel, 'line': lineno})
            declared = THROWS_RE.search(line)
            if declared:
                for name in declared.group(1).split(','):
                    rows.append({'type': self._simple(name.strip()), 'mode': 'throws',
                                 'reason': '', 'rel': rel, 'line': lineno})
        return rows

    def invariants_in(self, text: str, rel: str) -> list[dict]:
        """Every `assert` statement and every rule-stating comment line, in source order.

        Only a line that *begins* a comment counts: a trailing `// …` after code would need
        the scan to know whether the `//` sits inside a string literal, and guessing there
        trades a few rows for comments read out of string bodies.
        """
        rows: list[dict] = []
        for lineno, line in enumerate(text.split('\n'), start=1):
            assertion = ASSERT_RE.match(line)
            if assertion:
                rows.append({'kind': 'assert',
                             'text': assertion.group(1).strip().rstrip(';')[:INVARIANT_LIMIT],
                             'rel': rel, 'line': lineno})
                continue
            comment = self._comment(line)
            if comment and self._states_a_rule(comment):
                rows.append({'kind': 'comment', 'text': comment[:INVARIANT_LIMIT],
                             'rel': rel, 'line': lineno})
        return rows

    @staticmethod
    def _simple(name: str) -> str:
        """`H2.DbException` -> its last segment: the type as the reader names it."""
        return name.rsplit('.', 1)[-1]

    @staticmethod
    def _reason(line: str, thrown: re.Match) -> str:
        """What the line states about the trigger, or '' when it states nothing.

        An `ErrorCode` constant names the failure exactly; a factory call names the check
        that failed (`Store.getInvalidExpressionTypeException`); a message literal is what
        the reader ends up seeing. In that order, because the first two survive string
        concatenation and the message may not.
        """
        code = ERROR_CODE_RE.search(line)
        if code:
            return code.group(1)
        factory = FACTORY_RE.match(line, thrown.end())
        if factory:
            return factory.group(1)
        message = MESSAGE_RE.search(line)
        return ' '.join(message.group(1).split())[:REASON_LIMIT] if message else ''

    @staticmethod
    def _comment(line: str) -> str:
        """The body of a line that begins a comment, else ''."""
        stripped = line.strip()
        if not stripped.startswith(COMMENT_PREFIXES):
            return ''
        body = stripped.lstrip('/*').strip().rstrip('*/').strip()
        return JAVADOC_TAG_RE.sub(r'\1', body)

    @staticmethod
    def _states_a_rule(text: str) -> bool:
        """Whether a comment states a rule, by the words in `INVARIANT_WORDS`."""
        lowered = text.lower()
        return any(re.search(rf'\b{word}\b', lowered) if word.isascii() else word in text
                   for word in INVARIANT_WORDS)
