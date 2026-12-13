#!/usr/bin/env python3
"""`diagram_form = "image"`: the picture reaches the merged document, the page and the archive.

The book ships `ascii` today, so nothing in a delivery shows what the other form produces:
`apply_diagram_form` keeps the fence and drops the picture, and every export is made of
fences. These cases build a two-figure book *in the image form* and read all three
outputs — the merged Markdown keeps the picture line and drops the fence, the HTML page
resolves it to an inlined `data:` URI (a `dist/` file that opens from disk with no asset
tree beside it), and the EPUB packages both files, declares them in the OPF and points
the chapter at the packed path.

The form is a book-level key, and the fixture states it where the real book does
(`[book] diagram_form`), so the switch is exercised without touching either config.
"""

from __future__ import annotations

import base64
import os
import posixpath
import re
import shutil
import unittest
import zipfile
from unittest import mock
from xml.etree import ElementTree

import _fixture
from _cases import SharedBookCase

TAGS = ("layer:render", "tier:slow")

_fixture.ensure_tools_path()

HAS_PANDOC = bool(shutil.which("pandoc"))

OPF_NS = {"opf": "http://www.idpf.org/2007/opf"}

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20">'
    '<rect width="40" height="20" fill="#1565C0"/></svg>'
)

# The switch lives in `[book]` of the book's own `book.toml`: `merge.py` reads that key
# first and only falls back to `[toolchain] diagram_form` in the policy file.
IMAGE_BOOK_TOML = _fixture.BOOK_TOML.replace("[book]\n", '[book]\ndiagram_form = "image"\n', 1)

# A figure in the form the manuscript writes it: the caption, then the picture, then the
# `<!-- ascii-fallback -->` marker and the drawing the other form prints instead.
CHAPTER = """# 第1章 测试章节

## 1.1 小节

正文一段。

**图 1-1: 展示组件 A 的连接方式**

![图 1-1: 展示组件 A 的连接方式](assets/diagrams/fig-1-1.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1:1-1 -->
┌──────┐
│ 组件A │
└──────┘
```

图 1-2 是第二张。

**图 1-2: 展示组件 B 的连接方式**

![图 1-2: 展示组件 B 的连接方式](assets/diagrams/fig-1-2.svg)
<!-- ascii-fallback -->
```text
<!-- 围栏 ch1:1-2 -->
┌──────┐
│ 组件B │
└──────┘
```
"""


def write(root: str, rel: str, text: str) -> str:
    """Write one fixture file, creating its directory, and answer with the path."""
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def image_form_book(root: str, figures: tuple[str, ...] = ("fig-1-1", "fig-1-2")) -> None:
    """Give the fixture book the image form, the two-figure chapter and its assets."""
    write(root, "data/book/book.toml", IMAGE_BOOK_TOML)
    write(root, "data/manuscript/ch1-test.md", CHAPTER)
    for name in figures:
        write(root, f"data/manuscript/assets/diagrams/{name}.svg", SVG)


class ImageFormPipelineTest(SharedBookCase):
    """One build of an image-form book; every case reads an output from disk."""

    @classmethod
    def setUpClass(cls) -> None:
        if not HAS_PANDOC:
            raise unittest.SkipTest("pandoc not on PATH")
        super().setUpClass()
        image_form_book(cls.root)
        for step in ("merge.py", "to_html.py", "to_epub.py"):
            cls.render(step)

    @classmethod
    def epub(cls) -> str:
        return os.path.join(cls.root, "dist", "test-book.epub")

    def test_the_merged_markdown_keeps_the_picture_and_drops_the_fence(self):
        merged = self.read("dist", "test-book.md")
        self.assertIn("![图 1-1: 展示组件 A 的连接方式](assets/diagrams/fig-1-1.svg)", merged)
        self.assertIn("![图 1-2: 展示组件 B 的连接方式](assets/diagrams/fig-1-2.svg)", merged)
        # the other branch is what ships today: neither the marker nor the drawing is left
        self.assertNotIn("<!-- ascii-fallback -->", merged)
        self.assertNotIn("组件A", merged)

    def test_the_page_resolves_each_picture_to_an_inlined_svg(self):
        page = self.read("dist", "test-book.html")
        sources = re.findall(r'<img src="([^"]+)"', page)
        self.assertEqual(len(sources), 2, page.count("<img"))
        self.assertNotIn("缺图", page)
        for src in sources:
            self.assertTrue(src.startswith("data:image/svg+xml;base64,"), src[:48])
        # the bytes are the asset's, so opening the file from disk shows the figure with
        # no asset tree beside it: that is the point of inlining rather than copying
        payload = base64.b64decode(sources[0].split(",", 1)[1]).decode("utf-8")
        self.assertEqual(payload, SVG)
        self.assertNotRegex(page, r'src="assets/')

    def test_the_epub_packages_the_pictures_and_the_chapter_uses_them(self):
        with zipfile.ZipFile(self.epub()) as archive:
            names = archive.namelist()
            media = [name for name in names if name.endswith(".svg")]
            self.assertEqual(len(media), 2, names)

            container = archive.read("META-INF/container.xml").decode("utf-8")
            found = re.search(r'full-path="([^"]+)"', container)
            self.assertIsNotNone(found, container)
            opf_path = found.group(1) if found else ""
            manifest = {
                str(item.get("href") or ""): str(item.get("media-type") or "")
                for item in ElementTree.fromstring(archive.read(opf_path)).findall(
                    ".//opf:item", OPF_NS
                )
            }
            declared = sorted(
                posixpath.basename(href)
                for href, media_type in manifest.items()
                if href and media_type.startswith("image/")
            )
            self.assertEqual(declared, sorted(posixpath.basename(name) for name in media))

            # every `<img>` the book carries, resolved against the document that shows it
            shown = [
                posixpath.normpath(posixpath.join(posixpath.dirname(name), src))
                for name in names
                if name.endswith(".xhtml")
                for src in re.findall(r'<img[^>]+src="([^"]+)"', archive.read(name).decode("utf-8"))
            ]
            self.assertEqual(sorted(shown), sorted(media))

    def test_the_structural_gate_passes_with_the_pictures_in(self):
        report = _fixture.load_module(self.root, "verify_epub").verify(self.epub())
        self.assertTrue(report.to_dict()["ok"], report.to_dict())
        checks = {name: (ok, detail) for name, ok, detail in report.checks}
        ok, detail = checks["PAGE_IMAGES"]
        self.assertTrue(ok, detail)
        self.assertIn("2 picture(s)", detail)
        ok, detail = checks["IMAGES"]
        self.assertTrue(ok, detail)
        self.assertIn("2 picture(s)", detail)


class UnpackagablePictureTest(SharedBookCase):
    """A figure whose asset is not in the tree stops the delivery instead of shipping a hole.

    Pandoc answers an unfetchable picture with a warning and writes the *reference* into
    the chapter, so the reader is shown a path relative to the chapter's own directory
    that names nothing in the zip. The build refuses before that: a book that has
    pictures must not depend on a warning somebody reads.
    """

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        image_form_book(cls.root, figures=("fig-1-1",))

    def test_the_build_refuses_and_names_the_picture(self):
        # pandoc is never reached: the reference is checked before the conversion, so the
        # case states pandoc's presence instead of depending on the machine having it
        with mock.patch.object(shutil, "which", return_value="/usr/bin/pandoc"):
            code, out = _fixture.run_inproc(self.root, "to_epub.py")
        self.assertEqual(code, 1, out[-600:])
        self.assertIn("EPUB not built", out)
        self.assertIn("assets/diagrams/fig-1-2.svg", out)
        self.assertFalse(os.path.exists(os.path.join(self.root, "dist", "test-book.epub")))


class ExternalPictureTest(SharedBookCase):
    """A reference this tree does not hold is left to the reader, not refused.

    `pictures()` refuses a reference that names a missing file, because pandoc would write
    the dead path into the chapter. An `https://` reference is not a file the tree
    promises to carry — fetching it is not the EPUB step's job — so the same pass skips it
    and the build goes through.
    """

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        image_form_book(cls.root, figures=("fig-1-2",))
        write(
            cls.root,
            "data/manuscript/ch1-test.md",
            CHAPTER.replace(
                "](assets/diagrams/fig-1-1.svg)", "](https://example.com/fig-1-1.svg)"
            ),
        )

    def test_an_off_tree_reference_is_skipped_rather_than_refused(self):
        with mock.patch.object(shutil, "which", return_value="/usr/bin/pandoc"):
            code, out = _fixture.run_inproc(self.root, "to_epub.py")
        # the step that matters is the pre-check: an off-tree reference is counted as
        # skipped, not refused. Whether pandoc then runs is a different test's business.
        self.assertIn("Pictures packaged: 1", out)
        self.assertNotIn("EPUB not built", out)


if __name__ == "__main__":
    unittest.main()
