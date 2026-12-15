#!/usr/bin/env python3
"""`render/to_pdf.py` decides where the outline starts and what it can resolve.

The outline has two strategies: the markers the render injected (`__hdr_N__`), and — when
the text layer shows none — the heading texts themselves, with the printed TOC page found
by match density. These cases drive the script in this process with its seams injected
(the engine, the two renderers, the page reading, the printed-TOC stamp), because which
strategy ran and where it decided the content begins is only visible in what it prints and
in the outline it writes. The failures — a heading the PDF does not contain, a missing
engine, an HTML step that wrote nothing — are asserted the same way: one message, exit 1.
What the run handed the engine and what the file it leaves behind holds are the only
things a case may assert: the values this module injects through a seam prove nothing.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import types
import unittest
from unittest import mock

import _cases
import _fixture
import test_pdf_build
from pypdf import PdfReader

TAGS = ("layer:render", "tier:fast")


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


Outline = list[tuple[str, int, list]]


def read_outline(path: str) -> Outline:
    """The outline the file stores: `(title, page index, children)` per entry.

    pypdf hands a destination and, when it has children, their list right after it, so a
    parent is only recognisable through the list that follows it.
    """
    reader = PdfReader(path)

    def nodes(entries: list) -> Outline:
        out: Outline = []
        for entry in entries:
            if isinstance(entry, list):
                if out:
                    title, page, _children = out[-1]
                    out[-1] = (title, page, nodes(entry))
                continue
            page = reader.get_destination_page_number(entry)
            # an entry without a page cannot be navigated, and the script never writes one
            assert page is not None, f"outline entry {entry.title!r} has no destination page"
            out.append((entry.title, page, []))
        return out

    return nodes(reader.outline)


def flatten_outline(nodes: Outline) -> list[tuple[str, int]]:
    """Every entry in document order — a parent before the children that follow it."""
    flat: list[tuple[str, int]] = []
    for title, page, children in nodes:
        flat.append((title, page))
        flat.extend(flatten_outline(children))
    return flat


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
        self.case.pdf_calls.append(kwargs)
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
        # what Chromium was asked to print: the header/footer flags only reach the file
        # this way, and a case that ignored them would pass without them
        self.pdf_calls: list[dict] = []
        self.chromium = FakeChromium(self)

    def __call__(self) -> FakeBookBrowser:
        return self

    def __enter__(self) -> FakeBookBrowser:
        return self

    def __exit__(self, *_exc) -> bool:
        return False


class ToPdfCase(_cases.Base):
    """One in-process run of the delivery script with every seam it touches stubbed."""

    # the split renderer is on unless a case asks for the single-part branch, which is a
    # threshold of the book's own `base.json` rather than a seam the script can be handed
    SPLIT = True

    def setUp(self):
        super().setUp()
        policy = dict(_fixture.BASE_JSON)
        # `base.json [toolchain]` is where a budget lives; the style layer is merged on top
        policy["toolchain"] = {**policy.get("toolchain", {}), "pdf_split_by_chapter": self.SPLIT}
        self.write("data/config/base.json", json.dumps(policy, ensure_ascii=False, indent=2))
        _fixture.refresh_config(self.root)
        self.stages = importlib.import_module("lib._stages")
        self.pdf_split = importlib.import_module("render.pdf_split")
        self.pdf_toc_links = importlib.import_module("render.pdf_toc_links")
        self.toc_pages = importlib.import_module("render.toc_pages")
        self.pdf_text_layer = importlib.import_module("render.pdf_text_layer")
        self.pdf_pages = importlib.import_module("lib.pdf_pages")
        self.marker_text = importlib.import_module("render.pdf_marker_text")
        self.config = importlib.import_module("lib._config")
        # `toc_pages.apply(html, keys, pages)` as this run called it: the printed TOC's
        # page numbers are an argument, and only their content can be judged
        self.toc_apply_calls: list[tuple[str, list, list]] = []

    def pdf_path(self) -> str:
        """The artifact this run leaves in the fixture book's `dist/`."""
        return os.path.join(self.root, "dist", "test-book.pdf")

    def run_to_pdf(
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
        render_error: bool = False,
        link_error: bool = False,
        split_static: bytes | None = None,
    ) -> tuple[int, str]:
        """Run `to_pdf.py` here; `regenerate` is 'ok', 'failed' or 'silent' (wrote nothing)."""
        browser = engine or FakeBookBrowser(pages or [])
        # what the engine was handed: a case reads the header/footer arguments off it
        self.engine = browser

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
            if render_error:
                raise RuntimeError("boom")
            if split_static is not None:
                with open(path, "wb") as handle:
                    handle.write(split_static)
                return len(pages or [1])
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

        def record_toc_apply(html_file: str, keys: list, pages: list) -> int:
            self.toc_apply_calls.append((html_file, keys, pages))
            return stamps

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
        link_kwargs: dict[str, object] = (
            {"side_effect": RuntimeError("boom")} if link_error else {"return_value": None}
        )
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
            mock.patch.object(self.toc_pages, "apply", side_effect=record_toc_apply),
            mock.patch.object(
                self.toc_pages, "save_map", lambda *_a, **_k: os.path.join(self.root, "toc.json")
            ),
            mock.patch.object(self.pdf_toc_links, "add_links", **link_kwargs),  # type: ignore[arg-type]
            mock.patch.object(self.pdf_text_layer, "apply", lambda *_a, **_k: dict(text_layer)),
            mock.patch.object(self.marker_text, "strip", lambda _path: dict(marker_result)),
            mock.patch.object(self.marker_text, "log_result", lambda *_a, **_k: None),
            mock.patch.object(self.stages, "restamp_part_scales", lambda _path: None),
        ):
            return _fixture.run_inproc(self.root, "to_pdf.py")


class OutlineStrategyTest(ToPdfCase):
    def test_without_markers_the_content_start_comes_from_the_match_density(self):
        """A TOC page matches all 30 sampled headings; the first content page matches two."""
        code, out = self.run_to_pdf(HEADINGS, pages=content_pages(HEADINGS), stamps=30)

        self.assertEqual(code, 0, out[-800:])
        self.assertIn("Markers not found in PDF text layer", out)
        self.assertIn("Content start detected at page 1", out)

        # the outline is judged by what the file holds, not by what this case handed the
        # script: one entry per heading, in document order, none of them on the TOC page
        outline = flatten_outline(read_outline(self.pdf_path()))
        self.assertEqual([title for title, _page in outline], [text for _lvl, text in HEADINGS])
        pages = [page for _title, page in outline]
        self.assertEqual(pages, sorted(pages))
        self.assertGreaterEqual(min(pages), 1, "the printed TOC page numbered itself")

        # the printed TOC is numbered from the same read the outline is built from, so the
        # argument it was handed has to agree entry for entry — a TOC numbered off a guess
        # would still print its count and prove nothing
        self.assertIn("Page numbers added to HTML TOC", out)
        self.assertEqual(len(self.toc_apply_calls), 1)
        _html_file, keys, stamped = self.toc_apply_calls[0]
        self.assertEqual([text for _lvl, text, _key in keys], [text for _lvl, text in HEADINGS])
        self.assertEqual(stamped, pages)

    def test_a_heading_the_pdf_does_not_contain_fails_the_render_by_name(self):
        # the content marker sits on a page after the printed TOC, which is the only
        # reading that names page 1 as the first content page
        pages = ["目录", "__CONTENT__ __hdr_0__ 第1章"]
        headings = [(1, "第1章"), (2, "第2章")]
        code, out = self.run_to_pdf(headings, pages=pages)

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
        code, out = self.run_to_pdf(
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

        code, out = self.run_to_pdf(headings, pages=pages)

        self.assertEqual(code, 0, out[-800:])
        # the file names the full title, placed on page 1: that page carries only the title's
        # twenty-character head, so the fallback — not the full text — put it there
        outline = flatten_outline(read_outline(self.pdf_path()))
        self.assertEqual(outline[0], (long_title, 1))

    def test_the_outline_keeps_subheadings_under_their_chapter(self):
        """A level-2 heading is a child of the nearest level-1 heading above it."""
        # twelve headings, because the density reading only names the transition when the
        # TOC page matches ten or more: a shorter document never leaves the TOC page
        headings = (
            [(1, "第1章")]
            + [(2, f"第1章第{n}节") for n in range(1, 6)]
            + [(1, "第2章")]
            + [(2, f"第2章第{n}节") for n in range(1, 6)]
        )
        code, out = self.run_to_pdf(headings, pages=content_pages(headings))

        self.assertEqual(code, 0, out[-800:])
        tree = [
            (title, [child for child, _page, _kids in children])
            for title, _page, children in read_outline(self.pdf_path())
        ]
        self.assertEqual(
            tree,
            [
                ("第1章", [f"第1章第{n}节" for n in range(1, 6)]),
                ("第2章", [f"第2章第{n}节" for n in range(1, 6)]),
            ],
        )

    def test_density_that_never_drops_falls_back_to_the_second_page(self):
        "A document whose pages all match alike names no transition; page 2 is the guess."
        headings = [(1, "第1章"), (2, "第2章"), (3, "第3章")]
        code, out = self.run_to_pdf(headings, pages=["目录 第1章", "第1章第2章第3章"])

        self.assertEqual(code, 1, out[-800:])
        self.assertIn("Content start detected at page 2", out)
        self.assertIn("headings not found in PDF", out)


class SinglePartRenderTest(ToPdfCase):
    """`pdf_split_by_chapter = false`: one `page.pdf` call, with the printed header/footer."""

    SPLIT = False
    RUNNING_HEAD = "测试页眉"

    def setUp(self):
        super().setUp()
        # the printed header is the book's own running head, so the fixture book gets one: a
        # book without it could only show that *a* template was sent
        self.append_book_toml(f'[project]\nrunning_head = "{self.RUNNING_HEAD}"')

    def test_the_unsplit_render_prints_its_own_headers_and_outlines(self):
        code, out = self.run_to_pdf([(1, "第1章")], pages=["目录", "__CONTENT__ __hdr_0__ 第1章"])

        self.assertEqual(code, 0, out[-800:])
        self.assertIn("Mermaid diagrams rendered successfully", out)
        self.assertIn("Content start detected at page 1 (marker mode)", out)
        self.assertIn("Outlines written OK", out)

        # Chromium prints a header and a footer only when it is asked to and handed the
        # templates: the running head above, the two page counters below. A page that
        # ignores these arguments still writes a PDF and still reads back as delivered.
        self.assertEqual(len(self.engine.pdf_calls), 1)
        printed = self.engine.pdf_calls[0]
        self.assertTrue(printed.get("display_header_footer"), printed)
        self.assertIn(self.RUNNING_HEAD, printed.get("header_template", ""))
        for placeholder in ("pageNumber", "totalPages"):
            self.assertIn(placeholder, printed.get("footer_template", ""))


class FailureTest(ToPdfCase):
    def test_a_missing_engine_stops_the_render_instead_of_reusing_a_pdf(self):
        code, out = self.run_to_pdf([(1, "第1章")], pages=[], no_engine=True)

        self.assertEqual(code, 1, out[-800:])
        self.assertIn("Playwright not installed", out)

    def test_an_html_step_that_fails_is_named_in_the_message(self):
        code, out = self.run_to_pdf([(1, "第1章")], pages=[], regenerate="failed")

        self.assertEqual(code, 1, out[-800:])
        self.assertIn("HTML generation FAILED", out)

    def test_an_html_step_that_wrote_no_file_is_refused(self):
        code, out = self.run_to_pdf([(1, "第1章")], pages=[], regenerate="silent")

        self.assertEqual(code, 1, out[-800:])
        self.assertIn("HTML file not found", out)

    def test_an_output_directory_that_cannot_be_created_is_a_tool_error(self):
        with mock.patch("os.makedirs", side_effect=OSError("ro")):
            code, out = _fixture.run_inproc(self.root, "to_pdf.py")
        self.assertEqual(code, 1)
        self.assertIn("cannot create output directory", out)

    def test_an_existing_html_is_reused_when_the_generator_is_absent(self):
        html_path = os.path.join(self.root, "dist", "test-book.html")
        os.makedirs(os.path.dirname(html_path), exist_ok=True)
        with open(html_path, "w", encoding="utf-8") as handle:
            handle.write(html_for([(1, "第1章")]))
        real_exists = os.path.exists

        def exists(path):
            if str(path).endswith(os.path.join("render", "to_html.py")):
                return False
            return real_exists(path)

        with mock.patch("os.path.exists", side_effect=exists):
            code, out = self.run_to_pdf(
                [(1, "第1章")], pages=["目录", "__CONTENT__ __hdr_0__ 第1章"]
            )
        self.assertEqual(code, 0, out[-500:])
        self.assertIn("Using existing HTML", out)

    def test_an_unreadable_html_is_reported_as_a_tool_error(self):
        html_path = os.path.join(self.root, "dist", "test-book.html")
        real_open = open

        def fake_open(file, *args, **kwargs):
            mode = args[0] if args else kwargs.get("mode", "r")
            if str(file) == html_path and "w" not in mode:
                raise OSError("denied")
            return real_open(file, *args, **kwargs)

        with mock.patch("builtins.open", side_effect=fake_open):
            code, out = self.run_to_pdf(
                [(1, "第1章")], pages=["目录", "__CONTENT__ __hdr_0__ 第1章"]
            )
        self.assertEqual(code, 1)
        self.assertIn("cannot read", out)

    def test_a_rendering_failure_names_playwright(self):
        code, out = self.run_to_pdf([(1, "第1章")], render_error=True)
        self.assertEqual(code, 1)
        self.assertIn("Playwright rendering FAILED", out)

    def test_marker_fallback_uses_the_two_page_default(self):
        code, out = self.run_to_pdf([(1, "第1章")], pages=["__hdr_0__ 第1章"])
        self.assertEqual(code, 1)
        self.assertIn("Content start detected at page 1 (marker mode)", out)

    def test_a_failed_toc_link_step_is_named(self):
        code, out = self.run_to_pdf(
            [(1, "第1章")], pages=["目录", "__CONTENT__ __hdr_0__ 第1章"], link_error=True
        )
        self.assertEqual(code, 1)
        self.assertIn("TOC link step FAILED", out)

    def test_a_host_without_pypdf_is_told_so(self):
        source_pdf = os.path.join(self.tmp.name, "static.pdf")
        test_pdf_build.write_text_pdf(source_pdf, [["__CONTENT__ __hdr_0__ 第1章"]])
        with open(source_pdf, "rb") as handle:
            payload = handle.read()
        with mock.patch.dict(sys.modules, {"pypdf": None}):
            code, out = self.run_to_pdf(
                [(1, "第1章")],
                pages=["__CONTENT__ __hdr_0__ 第1章"],
                split_static=payload,
            )
        self.assertEqual(code, 1, out[-500:])
        self.assertIn("pypdf not installed", out)


class BranchToPdfTest(ToPdfCase):
    def test_no_headings_takes_no_marker_strategy(self):
        code, out = self.run_to_pdf([], pages=["目录"])
        self.assertEqual(code, 0, out[-500:])
        self.assertIn("Content start", out)

    def test_a_marker_on_the_second_page_is_found(self):
        code, out = self.run_to_pdf(
            [(1, "第1章")], pages=["目录", "__hdr_0__ 第1章"]
        )
        self.assertEqual(code, 0, out[-500:])

    def test_a_one_character_heading_falls_back_to_text_matching(self):
        code, out = self.run_to_pdf([(1, "A")], pages=["目录"])
        self.assertEqual(code, 1, out[-500:])

    def test_a_long_title_matches_a_truncated_key_after_a_miss(self):
        long_title = "第1章一条很长的标题超过二十个字符用来匹配前缀"
        pages = ["目录", "__CONTENT__", "x", long_title[:20]]
        code, out = self.run_to_pdf([(1, long_title)], pages=pages)
        self.assertEqual(code, 0, out[-500:])


if __name__ == "__main__":
    unittest.main()
