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
                      summary=summary, lines=lines, depends_on=deps, units=units)
