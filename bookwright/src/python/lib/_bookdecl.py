"""The three things one book declares that no toolchain file may spell out.

A chapter name, the sentence a template draws, a figure number: each is content, so the
only authority on it is this book's configuration and manuscript. The rules that read
them live beside them so `audit/check_architecture.py` stays a reader of rules instead of
the place every one of them accumulates, and so a caller that needs one pattern (a
rewrite asking which references are this book's) gets it without importing a gate.
"""

from __future__ import annotations

import functools
import glob
import os
import re

from lib._lazy import config as _config

from . import _errors, _fsutil, _mdutil

# What a source file writes instead of a chapter of this book, and instead of a figure
# number it has: the placeholder is the shape of the declaration, not a different literal.
CHAPTER_PLACEHOLDER = "ch1-topic.md"
FIGURE_PLACEHOLDER = "图 X-Y"


def book_vocabulary() -> tuple[str, ...]:
    """Words that belong to one book, declared by that book's own configuration.

    The toolchain must not know any book: a term that names this manuscript's subject
    (a type, a component, a product) is content, and content lives in the book's own
    files. The list is configured rather than inferred, so a false positive is a
    configuration edit, not a code change.
    """
    return _config.BOOK_VOCABULARY


def vocabulary_pattern(word: str) -> re.Pattern[str]:
    r"""A whole-word match for Latin terms, a plain substring for CJK ones.

    `\w` is Unicode-aware, so a word boundary would demand punctuation around a CJK
    term and miss it in ordinary prose ("数据库引擎的实现"). CJK terms are therefore
    matched literally, Latin identifiers keep their boundaries so `Store` does not hit
    `StoreHouse`.
    """
    if _mdutil.CJK_RE.search(word):
        return re.compile(re.escape(word))
    return re.compile(rf"(?<![\w]){re.escape(word)}(?![\w])")


def chapter_stems() -> tuple[str, ...]:
    """The chapter files this book declares, without their suffix.

    The cover is left out on purpose: it is the file the scaffold gives every book, so
    naming it is the toolchain's own convention rather than this book's content. What is
    left is the chapters, which only this book has.
    """
    try:
        paths = _config.current().chapter_files(include_cover=False)
    except (_config.ConfigError, KeyError, TypeError):
        return ()
    placeholder = os.path.splitext(CHAPTER_PLACEHOLDER)[0]
    return tuple(
        sorted(
            {
                os.path.splitext(os.path.basename(path))[0]
                for path in paths
                if os.path.splitext(os.path.basename(path))[0] != placeholder
            }
        )
    )


def template_phrases() -> tuple[str, ...]:
    """The sentences this book's template draws, as `book.toml [figures]` declares them."""
    try:
        declared = _config.current().book_section("figures").get("template_phrases") or []
    except (_config.ConfigError, KeyError, TypeError):
        return ()
    return tuple(str(phrase) for phrase in declared if str(phrase))


@functools.lru_cache(maxsize=4)
def manuscript_figure_ids(manuscript_dir: str) -> frozenset[str]:
    """The figure numbers the manuscript under `manuscript_dir` declares in its captions.

    Read from the book rather than guessed: a figure number is content, so the only
    authority on which ones this book has is the manuscript. Keyed by the directory, so
    the answer survives the many modules one run checks and still follows a book switch.
    """
    caption = _mdutil.figure_shapes()["caption"]
    found: set[str] = set()
    for path in glob.glob(os.path.join(manuscript_dir, "**", "*.md"), recursive=True):
        try:
            lines = _fsutil.read_text(path).split("\n")
        except (_errors.ToolError, OSError):
            continue
        for line in lines:
            match = caption.match(line.strip())
            if match:
                found.add(match.group(1))
    return frozenset(found)


def figure_mention_pattern() -> re.Pattern[str]:
    """A figure number as prose or an asset name writes it, the label being the book's.

    The label in front (`图`, `Figure`) comes from the language pack and the `fig-` stem is
    the toolchain's own asset naming, so neither is a literal by itself: only a number the
    manuscript actually carries is this book's.
    """
    labels = [_mdutil.figure_label(), "fig-", "fig_", "Figure ", "figure "]
    joined = "|".join(re.escape(label) for label in labels if label)
    return re.compile(rf"(?:{joined})\s*({_mdutil.FIGURE_ID})(?![\w-])")


def chapter_pattern(stem: str) -> re.Pattern[str]:
    """A chapter name as code writes it: bounded, so `intro` cannot hit inside a word."""
    return re.compile(rf"(?<![\w-]){re.escape(stem)}(?:\.md)?(?![\w-])")


def book_declaration_problems(rel: str, source: str, *, is_self: bool = False) -> list[str]:
    """Code and prose may not spell a chapter, a template sentence or a figure number.

    Three declarations of one book, one rule: a line that names a chapter file, carries the
    sentence the template draws, or cites a figure number the manuscript has, is a line
    whose meaning depends on which book this checkout serves. Each finding names the
    generic spelling to write instead, because the fix is never a different literal.

    `is_self` is the caller's answer to whether this file is the checker itself, whose
    prose quotes the placeholders it asks for.
    """
    if is_self:
        return []
    chapters = [(stem, chapter_pattern(stem)) for stem in chapter_stems()]
    phrases = [(phrase, vocabulary_pattern(phrase)) for phrase in template_phrases()]
    figures = figure_mention_pattern()
    known = manuscript_figure_ids(_config.MANUSCRIPT_DIR)
    problems: list[str] = []
    for index, line in enumerate(source.split("\n"), start=1):
        for stem, chapter in chapters:
            if chapter.search(line):
                problems.append(
                    f'{rel}:{index}: hardcodes a chapter of this book ("{stem}.md"); write a '
                    f"placeholder such as {CHAPTER_PLACEHOLDER} and read the name from `[chapters]`"
                )
        for phrase, declared in phrases:
            if declared.search(line):
                problems.append(
                    f'{rel}:{index}: hardcodes the sentence this book\'s template draws "{phrase}"'
                    "; read `[figures] template_phrases` instead"
                )
        for found in figures.finditer(line):
            if found.group(1) in known:
                problems.append(
                    f"{rel}:{index}: hardcodes a figure number of this book "
                    f'("{found.group(0)}"); write a placeholder such as {FIGURE_PLACEHOLDER}, '
                    "or read the number from its fence"
                )
    return problems
