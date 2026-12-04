"""A second book is a configuration and a manuscript — no code change.

This builds a throwaway book from the repository's own scaffolding plus two short
chapters, then runs the real renderers against it. If any path, font stack, or
chapter split depended on this particular book, this test would fail while the
first book kept working.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
import zipfile

import _fixture

TAGS = ("layer:render", "tier:slow")

_fixture.ensure_tools_path()

# the book this checkout runs on (the toolchain tree is a different directory now)
BOOKS = _fixture.BOOK_ROOT
REPO_BOOK = BOOKS
PYTHON = (
    os.path.join(REPO_BOOK, ".venv", "bin", "python")
    if os.path.exists(os.path.join(REPO_BOOK, ".venv", "bin", "python"))
    else "python3"
)

CHAPTER_ONE = """# 第一章 起头

这是一个只有两百来个字的小书，用来证明换一本书不需要改代码。

## 1.1 小节

正文若干行，足够让排版引擎产生一页。

**图 1-1: 一个文本图**
============================================================

```
┌──────┐
│ 方块 │
└──────┘
```
"""

CHAPTER_TWO = """# 第二章 收尾

## 2.1 小节

第二章的内容同样短小，但足以成为一个独立文件。
"""


def _scaffold(root: str) -> None:
    """Copy this book's skeleton, then replace the text with two short chapters.

    A second book means: the shared half from the tree (`data/config`,
    `data/language`), the book's own half from `meta/` and `manuscript/`, then this
    fixture's own chapter wiring. Leaving the copy's other chapters in place made the
    merged document a mixture of two books — which is what this case exists to catch.
    """
    for base, relative in (
        (_fixture.TOOLCHAIN_ROOT, 'data/config'),
        (_fixture.TOOLCHAIN_ROOT, 'data/language'),
        (BOOKS, 'meta'),
        (BOOKS, 'manuscript'),
    ):
        shutil.copytree(os.path.join(base, relative), os.path.join(root, relative))

    manuscript = os.path.join(root, 'manuscript')
    for name in sorted(os.listdir(manuscript)):
        if name.endswith('.md') and name != 'cover.md':
            os.remove(os.path.join(manuscript, name))
    for part in ('front', 'back'):
        folder = os.path.join(manuscript, part)
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if name.endswith('.md'):
                os.remove(os.path.join(folder, name))
    for name, body in (('ch1.md', CHAPTER_ONE), ('ch2.md', CHAPTER_TWO)):
        with open(os.path.join(manuscript, name), 'w', encoding='utf-8') as handle:
            handle.write(body)

    book = os.path.join(root, 'meta', 'book.toml')
    with open(book, encoding='utf-8') as handle:
        text = handle.read()
    # `partition`, not a block regex: the copy's `[chapters]` section is replaced
    # wholesale, and the rest of the file (comments, `[sections]`, `[llm_tasks]`) is
    # kept as it stands. A regex that swallowed the following table produced a book
    # with no chapters at all, which the merge then rendered as an empty document.
    head, marker, _tail = text.partition('\n[chapters]')
    if not marker:
        raise AssertionError("the copied book.toml has no [chapters] table")
    head = re.sub(
        r'^(manuscript|dist|docs|tmp|state|templates|book|baselines|library)\s*=\s*.*$',
        lambda m: {
            'manuscript': 'manuscript = "manuscript"',
            'dist': 'dist = "dist"',
            'docs': 'docs = "docs"',
            'tmp': 'tmp = "tmp"',
            'state': 'state = "state"',
            'templates': 'templates = "data/templates"',
            'book': 'book = "meta"',
            'baselines': 'baselines = "baselines"',
            'library': 'library = ".."',
        }[m.group(1)],
        head,
        flags=re.M,
    )
    # a second book needs its own source tree: the copy's `[sources]` points at the
    # real repository, and a path outside the temporary tree is not this fixture's
    source = os.path.join(root, 'src-tree', 'org', 'example')
    os.makedirs(source, exist_ok=True)
    with open(os.path.join(source, 'Thing.java'), 'w', encoding='utf-8') as handle:
        handle.write('package org.example;\n\npublic class Thing {}\n')
    with open(book, 'w', encoding='utf-8') as handle:
        handle.write(
            head.replace('[sources]', '[sources]\nsrc_main = "src-tree"', 1)
            if '[sources]' in head
            else head + '\n[sources]\nsrc_main = "src-tree"\n'
        )
        handle.write('\n' + _chapters())


def _chapters() -> str:
    """The chapter tables a two-chapter book needs, in the order the merge reads them."""
    return (
        '[chapters]\nfiles = ["cover.md", "ch1.md", "ch2.md"]\n'
        'front_glob = "front/*.md"\nback_glob = "back/*.md"\n\n'
        '[chapters.titles]\n"ch1.md" = ["第一章 起头"]\n"ch2.md" = ["第二章 收尾"]\n\n'
        '[chapters.numbering]\n"ch1.md" = [1]\n"ch2.md" = [2]\n\n'
        '[chapters.coverage]\n"ch1.md" = [1]\n"ch2.md" = [2]\n\n'
        '[chapters.packages]\n"ch1.md" = []\n"ch2.md" = []\n\n'
        '[chapters.blurbs]\n"ch1.md" = ""\n"ch2.md" = ""\n'
    )


def _run(root: str, script: str) -> subprocess.CompletedProcess:
    """Merge the manuscript first: both renderers consume the merged markdown."""
    env = dict(os.environ, BOOK_ROOT=root)
    merged = subprocess.run(
        [PYTHON, os.path.join(_fixture.TOOLCHAIN_ROOT, "src", "python", "render", "merge.py")],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )
    if merged.returncode != 0:
        return merged
    return subprocess.run(
        [PYTHON, os.path.join(_fixture.TOOLCHAIN_ROOT, "src", "python", script)],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )


class SecondBookTest(unittest.TestCase):
    def test_the_epub_builds_for_a_different_book(self):
        with tempfile.TemporaryDirectory() as root:
            _scaffold(root)
            result = _run(root, "render/to_epub.py")
            self.assertEqual(result.returncode, 0, result.stderr[-800:])
            epub = os.path.join(root, "dist", "h2-source-code-analysis.epub")
            self.assertTrue(os.path.exists(epub))
            with zipfile.ZipFile(epub) as archive:
                bodies = sorted(
                    n for n in archive.namelist() if "/ch" in n and n.endswith(".xhtml")
                )
                text = "".join(archive.read(n).decode("utf-8", "ignore") for n in bodies)
            # cover + title page + the two chapters; the caption's underline must
            # not add a file of its own, which is what this count pins
            self.assertIn("第一章 起头", text)
            self.assertIn("第二章 收尾", text)
            self.assertEqual(len(bodies), 4, bodies)

    def test_the_pdf_builds_for_a_different_book(self):
        with tempfile.TemporaryDirectory() as root:
            _scaffold(root)
            result = _run(root, "render/to_pdf.py")
            self.assertEqual(result.returncode, 0, result.stderr[-800:])
            pdf = os.path.join(root, "dist", "h2-source-code-analysis.pdf")
            self.assertTrue(os.path.exists(pdf))
            from pypdf import PdfReader

            self.assertGreater(len(PdfReader(pdf).pages), 0)


if __name__ == "__main__":
    unittest.main()
