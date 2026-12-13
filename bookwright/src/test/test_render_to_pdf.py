#!/usr/bin/env python3
"""`render/to_pdf.py` decides where the outline starts and what it can resolve.

The outline has two strategies: the markers the render injected (`__hdr_N__`), and — when
the text layer shows none — the heading texts themselves, with the printed TOC page found
by match density. These cases drive the script in this process with its seams injected
(the engine, the two renderers, the page reading, the printed-TOC stamp), because which
strategy ran and where it decided the content begins is only visible in what it prints and
in the outline it writes. The failures — a heading the PDF does not contain, a missing
engine, an HTML step that wrote nothing — are asserted the same way: one message, exit 1.
"""

from __future__ import annotations

import importlib
import json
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


HEADINGS = [(1 if index % 10 == 0 else 2, f"第{index}章主题{index}") for index in range(1, 31)]


def html_for(headings: list[tuple[int, str]]) -> str:
    rows = "\n".join(
        f'<h{level} id="h{index}">{text}</h{level}>' for index, (level, text) in enumerate(headings)
    )
    return rows + "\n"


def content_pages(headings: list[tuple[int, str]]) -> list[str]:
    """A printed TOC that lists every heading, then content pages holding two each."""
    toc = "目录" + "".join(text for _level, text in headings)
    pages = [toc]
    for start in range(0, len(headings), 2):
        pages.append("".join(text for _level, text in headings[start : start + 2]))
    return pages


class FakePage:
    """A Chromium page that answers the waits and writes the PDF the case declares."""

    def __init__(self, case: FakeBookBrowser) -> None:
        self.case = case

    def goto(self, _url: str, **_kwargs) -> None:
        return None

    def wait_for_timeout(self, _ms: int) -> None:
        return None

    def wait_for_selector(self, *_args, **_kwargs) -> None:
        if self.case.mermaid_fails:
            raise RuntimeError("no mermaid diagram in a text PDF")
        return None

    def pdf(self, **kwargs) -> None:
        test_pdf_build.write_text_pdf(kwargs["path"], [[text] for text in self.case.pages])


class FakeBrowser:
    def __init__(self, case: FakeBookBrowser) -> None:
        self.case = case

    def new_page(self) -> FakePage:
        return FakePage(self.case)

    def close(self) -> None:
        return None


class FakeChromium:
    def __init__(self, case: FakeBookBrowser) -> None:
        self.case = case

    def launch(self, **_kwargs) -> FakeBrowser:
        return FakeBrowser(self.case)


class FakeBookBrowser:
    """The engine, plus the one reading of the finished file the outline works from."""

    def __init__(self, pages: list[str], *, mermaid_fails: bool = False) -> None:
        self.pages = pages
        self.mermaid_fails = mermaid_fails
        self.chromium = FakeChromium(self)

    def __call__(self) -> FakeBookBrowser:
        return self

    def __enter__(self) -> FakeBookBrowser:
        return self

    def __exit__(self, *_exc) -> bool:
        return False


class ToPdfCase(unittest.TestCase):
    """One in-process run of the delivery script with every seam it touches stubbed."""

    # the split renderer is on unless a case asks for the single-part branch, which is a
    # threshold of the book's own `base.json` rather than a seam the script can be handed
    SPLIT = True

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        _fixture.drop_stale_book_env()
        previous = _fixture._active_config()
        self.addCleanup(_fixture._restore_config, previous)
        policy = dict(_fixture.BASE_JSON)
        # `base.json [toolchain]` is where a budget lives; the style layer is merged on top
        policy["toolchain"] = {**policy.get("toolchain", {}), "pdf_split_by_chapter": self.SPLIT}
        self.root = _fixture.build_book(
            self.tmp.name,
            extra={"data/config/base.json": json.dumps(policy, ensure_ascii=False, indent=2)},
        )
        self.stages = importlib.import_module("lib._stages")
        self.pdf_split = importlib.import_module("render.pdf_split")
        self.pdf_toc_links = importlib.import_module("render.pdf_toc_links")
        self.toc_pages = importlib.import_module("render.toc_pages")
        self.pdf_text_layer = importlib.import_module("render.pdf_text_layer")
        self.pdf_pages = importlib.import_module("lib.pdf_pages")
        self.marker_text = importlib.import_module("render.pdf_marker_text")
        self.config = importlib.import_module("lib._config")

    def run_script(
        self,
        headings: list[tuple[int, str]],
        *,
        engine: FakeBookBrowser | None = None,
        pages: list[str] | None = None,
        stamps: int = 0,
        layer: dict | None = None,
        markers: dict | None = None,
        regenerate: str = "ok",
        no_engine: bool = False,
    ) -> tuple[int, str]:
        """Run `to_pdf.py` here; `regenerate` is 'ok', 'failed' or 'silent' (wrote nothing)."""
        browser = engine or FakeBookBrowser(pages or [])

        def write_html(*_args, **_kwargs) -> types.SimpleNamespace:
            if regenerate == "silent":
                return types.SimpleNamespace(returncode=0, stdout="", stderr="")
            # resolved inside the run: the script binds `_config` when it starts, and a
            # module imported before the run names the previous book
            path = importlib.import_module("lib._config").merged_html()
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(html_for(headings))
            return types.SimpleNamespace(
                returncode=1 if regenerate == "failed" else 0, stdout="", stderr="the HTML step"
            )

        def split_render(_page, path: str, _kwargs: dict, _headings: list) -> int:
            test_pdf_build.write_text_pdf(path, [[text] for text in pages or ["目录"]])
            return len(pages or [1])

        text_layer = layer or {"mapping": {}, "entries": 0, "notes": [], "missing_after": ""}
        marker_result = markers or {
            "skipped": "",
            "pages": 0,
            "runs": 0,
            "markers": 0,
            "undecodable": 0,
            "fonts": 0,
        }
        sync_api: types.ModuleType | None = types.ModuleType("playwright.sync_api")
        sync_api.sync_playwright = browser  # type: ignore[attr-defined]
        playwright = types.ModuleType("playwright")
        playwright.sync_api = sync_api  # type: ignore[attr-defined]
        if no_engine:  # the module is present but the reader is not installed
            playwright, sync_api = None, None  # type: ignore[assignment]
        injected = [
            {"index": index, "level": level, "text": text}
            for index, (level, text) in enumerate(headings)
        ]
        with (
            mock.patch.dict(
                sys.modules, {"playwright": playwright, "playwright.sync_api": sync_api}
            ),
            mock.patch("subprocess.run", side_effect=write_html),
            mock.patch.object(self.pdf_split, "inject_markers", lambda _page: injected),
            mock.patch.object(self.pdf_split, "render", side_effect=split_render),
            mock.patch.object(self.pdf_split, "compress_artifact", lambda *_a, **_k: None),
            mock.patch.object(
                self.pdf_pages,
                "cached_page_texts",
                lambda _path, workers=None: list(pages or []),
            ),
            mock.patch.object(self.toc_pages, "apply", lambda *_a, **_k: stamps),
            mock.patch.object(
                self.toc_pages, "save_map", lambda *_a, **_k: os.path.join(self.root, "toc.json")
            ),
            mock.patch.object(self.pdf_toc_links, "add_links", lambda **_kwargs: None),
            mock.patch.object(self.pdf_text_layer, "apply", lambda *_a, **_k: dict(text_layer)),
            mock.patch.object(self.marker_text, "strip", lambda _path: dict(marker_result)),
            mock.patch.object(self.marker_text, "log_result", lambda *_a, **_k: None),
            mock.patch.object(self.stages, "restamp_part_scales", lambda _path: None),
        ):
            return _fixture.run_inproc(self.root, "to_pdf.py")


class OutlineStrategyTest(ToPdfCase):
    def test_without_markers_the_content_start_comes_from_the_match_density(self):
        """A TOC page matches all 30 sampled headings; the first content page matches two."""
        code, out = self.run_script(HEADINGS, pages=content_pages(HEADINGS), stamps=30)

        self.assertEqual(code, 0, out[-800:])
        self.assertIn("Markers not found in PDF text layer", out)
        self.assertIn("Content start detected at page 1", out)
        self.assertIn("Created 30 / 30 PDF outline entries", out)
        self.assertIn("Page numbers added to HTML TOC (30 entries)", out)

    def test_a_heading_the_pdf_does_not_contain_fails_the_render_by_name(self):
        # the content marker sits on a page after the printed TOC, which is the only
        # reading that names page 1 as the first content page
        pages = ["目录", "__CONTENT__ __hdr_0__ 第1章"]
        headings = [(1, "第1章"), (2, "第2章")]
        code, out = self.run_script(headings, pages=pages)

        self.assertEqual(code, 1, out[-800:])
        self.assertIn("1 headings not found in PDF", out)
        self.assertIn("Outline generation FAILED (RuntimeError)", out)

    def test_the_report_carries_the_text_layer_and_marker_readings(self):
        layer = {
            "mapping": {"片": "片"},
            "entries": 3,
            "notes": ["a note"],
            "missing_after": "字",
        }
        markers = {
            "skipped": "",
            "pages": 1,
            "runs": 2,
            "markers": 7,
            "undecodable": 1,
            "fonts": 1,
        }
        code, out = self.run_script(
            [(1, "第1章")],
            pages=["目录", "__content__ __hdr_0__ 第1章"],
            layer=layer,
            markers=markers,
        )

        self.assertEqual(code, 0, out[-800:])
        self.assertIn("文本层修复：片→片", out)
        self.assertIn("[note] a note", out)
        self.assertIn("文本层缺少字符：字", out)
        self.assertIn("标记剥离：7 个（1 页）", out)
        self.assertIn("1 条文字串字体不可解码", out)

    def test_a_heading_only_its_first_twenty_characters_reach_is_still_placed(self):
        """The long title is not in the text layer whole; the outline falls back to its head."""
        long_title = "第1章一条很长的标题超过二十个字符用来匹配前缀"
        headings = [(1, long_title)] + [(2, f"第{n}章主题{n}") for n in range(2, 31)]
        pages = content_pages(headings)
        pages[1] = long_title[:20] + headings[1][1]

        code, out = self.run_script(headings, pages=pages)

        self.assertEqual(code, 0, out[-800:])
        self.assertIn("Created 30 / 30 PDF outline entries", out)

    def test_density_that_never_drops_falls_back_to_the_second_page(self):
        "A document whose pages all match alike names no transition; page 2 is the guess."
        headings = [(1, "第1章"), (2, "第2章"), (3, "第3章")]
        code, out = self.run_script(headings, pages=["目录 第1章", "第1章第2章第3章"])

        self.assertEqual(code, 1, out[-800:])
        self.assertIn("Content start detected at page 2", out)
        self.assertIn("headings not found in PDF", out)


class SinglePartRenderTest(ToPdfCase):
    """`pdf_split_by_chapter = false`: one `page.pdf` call, with the printed header/footer."""

    SPLIT = False

    def test_the_unsplit_render_prints_its_own_headers_and_outlines(self):
        code, out = self.run_script([(1, "第1章")], pages=["目录", "__CONTENT__ __hdr_0__ 第1章"])

        self.assertEqual(code, 0, out[-800:])
        self.assertIn("Mermaid diagrams rendered successfully", out)
        self.assertIn("Content start detected at page 1 (marker mode)", out)
        self.assertIn("Outlines written OK", out)


class FailureTest(ToPdfCase):
    def test_a_missing_engine_stops_the_render_instead_of_reusing_a_pdf(self):
        code, out = self.run_script([(1, "第1章")], pages=[], no_engine=True)

        self.assertEqual(code, 1, out[-800:])
        self.assertIn("Playwright not installed", out)

    def test_an_html_step_that_fails_is_named_in_the_message(self):
        code, out = self.run_script([(1, "第1章")], pages=[], regenerate="failed")

        self.assertEqual(code, 1, out[-800:])
        self.assertIn("HTML generation FAILED", out)

    def test_an_html_step_that_wrote_no_file_is_refused(self):
        code, out = self.run_script([(1, "第1章")], pages=[], regenerate="silent")

        self.assertEqual(code, 1, out[-800:])
        self.assertIn("HTML file not found", out)


if __name__ == "__main__":
    unittest.main()
