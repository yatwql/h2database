#!/usr/bin/env python3
"""The delivery render stamps its part scales at the last write, not at the merge.

`render/pdf_split.render` records each part's scale beside the artifact, stamped with the
file's size and mtime. `render/to_pdf` then rewrites that same path four more times
(outlines, TOC links, text layer, compression), so the entry ended up describing a file
that no longer existed and `audit/pdf_part_scale.py` reported the edition as 未判: every
shrunk part of the delivered PDF went unjudged.

What this pins: the stamp is taken again at the end of the pipeline, so the numbers in the
entry are the delivered file's. The pipeline runs here with its seams injected — an engine,
the split renderer, the passes that write the PDF, and a TOC-link pass that appends a byte
after the reading was recorded — because the failure is invisible to any single stage.
"""

from __future__ import annotations

import importlib
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

import _fixture
import test_pdf_build

TAGS = ("layer:render", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


class FakePage:
    """A Chromium page that answers the two waits and refuses the unsplit render."""

    def goto(self, _url: str, **_kwargs) -> None:
        return None

    def wait_for_timeout(self, _ms: int) -> None:
        return None

    def wait_for_selector(self, *_args, **_kwargs) -> None:
        raise RuntimeError("no mermaid diagram in a text PDF")

    def pdf(self, **_kwargs) -> None:
        raise AssertionError("this case stubs the split renderer; pdf_split_by_chapter is on")


class FakeBrowser:
    def new_page(self) -> FakePage:
        return FakePage()

    def close(self) -> None:
        return None


class FakeEngine:
    """Minimal stand-in for `sync_playwright`: `_browser.launch` asks it for chromium."""

    def __init__(self) -> None:
        self.chromium = FakeChromium()

    def __call__(self) -> FakeEngine:
        return self

    def __enter__(self) -> FakeEngine:
        return self

    def __exit__(self, *_exc) -> bool:
        return False


class FakeChromium:
    def launch(self, **_kwargs) -> FakeBrowser:
        return FakeBrowser()


class DeliveryPartScaleStampTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        _fixture.drop_stale_book_env()
        previous = _fixture._active_config()
        self.addCleanup(_fixture._restore_config, previous)
        self.root = _fixture.build_book(self.tmp.name)

    def test_the_entry_describes_the_pdf_after_the_last_write(self):
        stages = importlib.import_module("lib._stages")
        pdf_split = importlib.import_module("render.pdf_split")
        pdf_toc_links = importlib.import_module("render.pdf_toc_links")
        toc_pages = importlib.import_module("render.toc_pages")
        pdf_text_layer = importlib.import_module("render.pdf_text_layer")
        pdf_pages = importlib.import_module("lib.pdf_pages")

        paths: list[str] = []
        recorded: list[int] = []

        def regenerate(*_args, **_kwargs) -> types.SimpleNamespace:
            """The HTML step: the file it would write, without the process boundary."""
            path = importlib.import_module("lib._config").merged_html()
            with open(path, "w", encoding="utf-8") as handle:
                handle.write('<h1 id="ch1">第1章</h1>\n')
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")

        def split_render(_page, path: str, _kwargs: dict, _headings: list) -> int:
            """The split renderer's merge, plus the reading it records off the file."""
            test_pdf_build.write_text_pdf(path, [["目录"], ["__CONTENT__ __hdr_0__ 第1章"]])
            stages.record_part_scales(
                path,
                [
                    {
                        "name": "第7章 SQL 执行全流程",
                        "scale": 0.667,
                        "percent": 66.7,
                        "pages": 3,
                        "measured_from": stages.MEASURED_FROM,
                    }
                ],
            )
            paths.append(path)
            recorded.append(os.path.getsize(path))
            return 2

        def write_links(**_kwargs) -> None:
            """A pass that rewrites the artifact after the reading was recorded."""
            with open(paths[0], "ab") as handle:
                handle.write(b"\n")

        layer = {"mapping": {}, "entries": 0, "notes": [], "missing_after": ""}
        sync_api = types.ModuleType("playwright.sync_api")
        sync_api.sync_playwright = FakeEngine  # type: ignore[attr-defined]
        playwright = types.ModuleType("playwright")
        playwright.sync_api = sync_api  # type: ignore[attr-defined]

        with (
            mock.patch.dict(
                sys.modules, {"playwright": playwright, "playwright.sync_api": sync_api}
            ),
            mock.patch("subprocess.run", side_effect=regenerate),
            mock.patch.object(
                pdf_split,
                "inject_markers",
                lambda _page: [{"index": 0, "level": 1, "text": "第1章"}],
            ),
            mock.patch.object(pdf_split, "render", side_effect=split_render),
            mock.patch.object(pdf_split, "compress_artifact", lambda *_a, **_k: None),
            mock.patch.object(
                pdf_pages,
                "cached_page_texts",
                lambda _path, workers=None: ["目录", "__CONTENT__ __hdr_0__ 第1章"],
            ),
            mock.patch.object(toc_pages, "apply", lambda *_a, **_k: 0),
            mock.patch.object(pdf_toc_links, "add_links", side_effect=write_links),
            mock.patch.object(pdf_text_layer, "apply", lambda *_a, **_k: dict(layer)),
        ):
            code, out = _fixture.run_inproc(self.root, "to_pdf.py")

        self.assertEqual(code, 0, out[-600:])
        self.assertEqual(len(paths), 1, out[-600:])
        # the outline write and the TOC-link pass rewrote the file: the reading taken at
        # the merge alone describes bytes that no longer exist
        self.assertNotEqual(recorded[0], os.path.getsize(paths[0]))

        _fixture.refresh_config(self.root)
        self.assertEqual(
            stages.scale_lines("deliver", os.path.join(self.root, "dist")),
            ["缩放：第7章 SQL 执行全流程 0.667（66.7%，3 页）"],
        )
