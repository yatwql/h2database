#!/usr/bin/env python3
"""`to_epub` refuses a picture the tree does not hold, and skips one it never promised.

Pandoc answers an unfetchable picture with a warning and writes the *reference* into the
chapter, so the reader meets a path that names nothing in the zip while the step still
exits 0. `pictures()` is the check that stops that, and it draws one line: a reference
this tree should carry (a missing file) fails the build; a reference no tree carries
(`https://…`, `data:`) is not this step's promise and is left to the reader.

Both answers are decided before pandoc runs, so this module stays in the fast tier: it
states pandoc's presence instead of requiring the machine to have it, and never asks for
a conversion. The real end-to-end forms live in `test_render_image_form_pipeline.py`.
"""

from __future__ import annotations

import shutil
import unittest
from unittest import mock

import _fixture
from _cases import SharedBookCase
from test_render_image_form_pipeline import CHAPTER, image_form_book, write

TAGS = ("layer:render", "tier:fast")


class _PictureCheckCase(SharedBookCase):
    """One image-form fixture book; each case rewrites the chapter, then runs the check."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        image_form_book(cls.root, figures=("fig-1-2",))

    def run_epub(self) -> tuple[int, str]:
        with mock.patch.object(shutil, "which", return_value="/usr/bin/pandoc"):
            return _fixture.run_inproc(self.root, "to_epub.py")

    def write_chapter(self, text: str) -> None:
        write(self.root, "data/manuscript/ch1-test.md", text)


class OffTreePictureTest(_PictureCheckCase):
    """An `https://` reference is counted as skipped, so the build goes on."""

    def test_an_off_tree_reference_is_skipped_rather_than_refused(self):
        self.write_chapter(
            CHAPTER.replace(
                "](assets/diagrams/fig-1-1.svg)", "](https://example.com/fig-1-1.svg)"
            )
        )
        _code, out = self.run_epub()
        self.assertIn("Pictures packaged: 1", out)
        self.assertNotIn("EPUB not built", out)


class MissingPictureTest(_PictureCheckCase):
    """A reference whose file is missing stops the build and names the reference."""

    def test_a_missing_asset_stops_the_build_and_names_it(self):
        self.write_chapter(
            CHAPTER.replace(
                "](assets/diagrams/fig-1-1.svg)", "](assets/diagrams/not-there.svg)"
            )
        )
        code, out = self.run_epub()
        self.assertEqual(code, 1, out[-600:])
        self.assertIn("EPUB not built", out)
        self.assertIn("assets/diagrams/not-there.svg", out)


if __name__ == "__main__":
    unittest.main()
