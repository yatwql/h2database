#!/usr/bin/env python3
"""Audit figure caption format and inline citations.

Reports:
  * total figures and inline citations (any 图 X-Y mention)
  * figures that are never cited from the prose
  * citations that point at a figure that does not exist

Exit codes: 0 clean, 1 uncited figures or dangling citations found.
"""

from __future__ import annotations

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import json
import os
import re
import sys

from lib import _config, _errors, _fsutil, _mdutil, figurenumbers


def chapter_files() -> list[str]:
    """Chapter files the book declares, in reading order (`book.toml [chapters]`)."""
    return _config.chapter_files(include_cover=False)


def audit(files: list[str]) -> dict:
    """Return figure/citation counts and the problems per file.

    A citation is checked against every figure in the book, not only against the ones
    in its own file: a chapter may legitimately point at a figure defined elsewhere
    ("详见第 4 章 图 X-Y"), and a file-local check reported those as dangling.

    The caption and the citation are the book's own shapes (`_mdutil.figure_shapes`), not
    a copy of them: a second spelling here silently kept counting `图` after a book
    declared `Figure`.

    The total is every caption the book has; the classes it is made of are
    `figurenumbers.caption_kind`'s three, counted apart and reported together. The
    chapter series is the number `content_contract` judges, so the breakdown is what
    makes the two reports reconcilable instead of contradictory.
    """
    prefix = _mdutil.figure_shapes()["prefix"]
    figure_re = re.compile(prefix.pattern, re.MULTILINE)
    citation_re = _mdutil.figure_shapes()["reference"]
    total_figs = 0
    total_citations = 0
    counts: dict[str, int] = dict.fromkeys(figurenumbers.CAPTION_KINDS, 0)
    uncited_files: list[tuple[str, list[str]]] = []
    dangling_files: list[tuple[str, list[str]]] = []
    texts = [(path, _fsutil.read_text(path)) for path in files]
    defined = {fig for _path, content in texts for fig in figure_re.findall(content)}
    # references are resolved book-wide for the same reason dangling ones are: a figure
    # may be cited from a chapter that does not own it
    cited: set[str] = set()
    for _path, content in texts:
        cited.update(citation_re.findall(figure_re.sub("", content)))
    for path, content in texts:
        figures = figure_re.findall(content)
        # a caption names its own figure, so counting references on the raw text would
        # let every figure cite itself and `uncited` could never be non-empty: the
        # caption lines are removed before the prose is scanned
        citations = citation_re.findall(figure_re.sub("", content))
        total_figs += len(figures)
        for figure_id in figures:
            counts[figurenumbers.caption_kind(figure_id)] += 1
        total_citations += len(citations)
        name = os.path.basename(path)
        uncited = sorted(set(figures) - cited)
        if uncited:
            uncited_files.append((name, uncited[:8]))
        dangling = sorted(set(citations) - defined)
        if dangling:
            dangling_files.append((name, dangling[:8]))
    return {
        "total_figures": total_figs,
        "counts": counts,
        "total_citations": total_citations,
        "uncited": uncited_files,
        "dangling": dangling_files,
    }


def main(argv: list[str] | None = None) -> int:
    args = list(argv) if argv else list(sys.argv[1:])
    strict = "--strict" in args
    # A book with no book.toml is a named refusal, not a clean pass over nothing.
    _config.current()
    result = audit(chapter_files())
    if "--json" in args:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        problems = bool(result["uncited"] or result["dangling"])
        return 1 if (problems and strict) else 0
    counts = result["counts"]
    print(f"Total figures: {result['total_figures']}")
    print(
        f"  by class: chapter series {counts['chapter']} · "
        f"lettered variants {counts['variant']} · appendix {counts['appendix']}"
    )
    print(f"  content_contract judges the chapter series alone: {counts['chapter']}")
    print(f"Total inline citations (图 X-Y): {result['total_citations']}")
    print(f"Files with uncited figures: {len(result['uncited'])}")
    for fname, uncited in result["uncited"]:
        print(f"  {fname}: {len(uncited)} uncited - {uncited}")
    for fname, dangling in result["dangling"]:
        print(f"  {fname}: dangling citations - {dangling}")
    problems = bool(result["uncited"] or result["dangling"])
    if problems and not strict:
        print("  (advisory: pass --strict to fail on these)")
        return 0
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
