#!/usr/bin/env python3
"""The print edition is the delivery renderer plus one print-only stylesheet.

What this pins down: the print edition goes through the split renderer (one page box,
one column, no scale of its own), the profile is injected into a staging file and
removed afterwards, and nothing in the pipeline decides a margin or a size on its own.
"""

from __future__ import annotations

import importlib
import importlib.util
import io
import os
import sys
import tempfile
import types
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from unittest import mock

import _fixture
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

_MISSING = object()

TAGS = ("layer:infra", "tier:fast")  # fake chromium engine, except where noted


def _browser_installed() -> bool:
    """Whether a Chromium build is present for the two cases that take the real path.

    `main()` also runs the print-grade render, which needs a browser: the `engine=`
    seam below covers the split renderer only. CI's fast job installs the package but
    not the browser, so those cases state the dependency instead of failing there.
    """
    if importlib.util.find_spec("playwright") is None:
        return False
    root = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if root and not os.path.isdir(root):
        return False
    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as playwright_api:
            browser = playwright_api.chromium.launch(headless=True)
            browser.close()
        return True
    except Exception:
        return False


HAS_BROWSER = _browser_installed()
BROWSER_SKIP = "needs an installed Chromium (playwright install chromium)"

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


def write_text_pdf(path: str, pages: list[list[str]]) -> None:
    """A4 pages carrying the given ASCII text lines."""
    writer = PdfWriter()
    font_ref = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
    )
    for lines in pages:
        page = writer.add_blank_page(width=595, height=842)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )
        stream = DecodedStreamObject()
        body = ["BT", "/F1 12 Tf", "14 TL", "40 800 Td"]
        for line in lines:
            escaped = line.replace("(", r"\(").replace(")", r"\)")
            body.append(f"({escaped}) Tj T*")
        body.append("ET")
        stream.set_data("\n".join(body).encode("utf-8"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    with open(path, "wb") as handle:
        writer.write(handle)


class SplitPage:
    """A browser page that answers the two scripts the splitter runs."""

    def __init__(self, target: str, parts: list[dict], headings: list[dict]):
        self.target = target
        self.parts = parts
        self.headings = headings
        self.viewport: dict = {}
        self.pdf_kwargs: dict = {}
        self.urls: list[str] = []

    def goto(self, url: str, **_kwargs) -> None:
        self.urls.append(url)

    def wait_for_timeout(self, _ms: int) -> None:
        return None

    def set_viewport_size(self, size: dict) -> None:
        self.viewport = size

    def emulate_media(self, **_kwargs) -> None:
        return None

    def evaluate(self, script: str, _payload=None):
        if "holder" in script:  # the splitter's chapter split
            return self.parts
        if "__CONTENT__" in script:  # the marker injection
            return self.headings
        return None

    def pdf(self, path: str | None = None, **kwargs) -> None:
        self.pdf_kwargs = kwargs
        write_text_pdf(path or self.target, [["__CONTENT__", "__hdr_0__Chapter One"]])


class FakeBrowser:
    def __init__(self, page):
        self._page = page
        self.closed = False

    def new_page(self):
        return self._page

    def close(self) -> None:
        self.closed = True


class FakeChromium:
    def __init__(self, page):
        self._page = page

    def launch(self, **_kwargs):
        return FakeBrowser(self._page)


class FakePlaywright:
    def __init__(self, page):
        self.chromium = FakeChromium(page)


def fake_engine(page):
    @contextmanager
    def engine():
        yield FakePlaywright(page)

    return engine


class PrintEditionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.module = _fixture.load_module(self.root, "print_pdf")
        self.profile = _fixture.load_module(self.root, "print_profile")
        self.layout = _fixture.load_module(self.root, "layout")
        self.html = os.path.join(self.tmp.name, "book.html")
        self.pdf = os.path.join(self.tmp.name, "print.pdf")
        with open(self.html, "w", encoding="utf-8") as handle:
            handle.write(
                '<html><head></head><body><div id="content">'
                '<h1 id="a">Chapter One</h1><p>text</p>'
                '<h1 id="b">Chapter Two</h1></div></body></html>'
            )
        # the geometric solver reads the faces' own advances; a host without a CJK face
        # measures 0 and the solver declines. Pin the measurement so the arithmetic is
        # what these cases test — `test_lib_fonts_policy` owns "a real face measures
        # something", and it skips when no face is installed.
        fonts = _fixture.load_module(self.root, "fonts")
        advance = mock.patch.object(fonts, "mean_advance_em", return_value=0.6)
        advance.start()
        self.addCleanup(advance.stop)
        self.parts = [
            {
                "html": '<h1 id="a">Chapter One</h1>',
                "headings": [{"level": 1, "text": "Chapter One"}],
            },
            {
                "html": '<h1 id="b">Chapter Two</h1>',
                "headings": [{"level": 1, "text": "Chapter Two"}],
            },
        ]
        self.headings = [{"index": 0, "id": "a", "level": 1, "text": "Chapter One"}]

    def test_the_profile_is_injected_once_before_the_head_closes(self):
        once = self.profile.inject("<head></head>")
        self.assertIn("print-grade-css", once)
        self.assertIn("@media print", once)
        self.assertEqual(self.profile.inject(once), once)

    def test_a_wider_face_solves_to_a_smaller_body(self):
        """Chars per line come from the set type, so the font decides the scale."""
        # a face whose line holds fewer characters than the reading measure wants is
        # set too large for the column, so the printed body shrinks; a narrower face
        # that already fits is left at the screen size (never enlarged)
        wide = self.profile.solve_print_type(
            {"chars_per_line": 30}, body_px=16, chars_per_line=40, lead_target=1.4
        )
        narrow = self.profile.solve_print_type(
            {"chars_per_line": 55}, body_px=16, chars_per_line=40, lead_target=1.4
        )
        self.assertEqual(wide["scale"], 0.8)  # floored: 30/40 would be 0.75
        self.assertEqual(wide["body_px"], 13)
        mid = self.profile.solve_print_type(
            {"chars_per_line": 34}, body_px=16, chars_per_line=40, lead_target=1.4
        )
        self.assertEqual(mid["scale"], 0.85)
        self.assertEqual(mid["body_px"], 14)
        self.assertEqual(narrow["body_px"], 16)
        self.assertEqual(narrow["scale"], 1.0)
        self.assertEqual(narrow["line_height"], 1.4)

    def test_a_measurement_that_says_nothing_keeps_the_screen_type(self):
        numbers = self.profile.solve_print_type({}, body_px=16, chars_per_line=40, lead_target=1.4)
        self.assertEqual(numbers["body_px"], 16)
        self.assertEqual(numbers["scale"], 1.0)

    def test_the_density_rule_only_applies_to_paper(self):
        numbers = self.profile.solve_print_type(
            {"chars_per_line": 50, "code_px": 9.5}, body_px=16, chars_per_line=40, lead_target=1.4
        )
        block = self.profile.inject("<head></head>", numbers)
        self.assertIn("@media print", block)
        self.assertIn(f"font-size: {numbers['body_px']}px", block)
        self.assertIn(f"line-height: {numbers['line_height']}", block)
        self.assertIn("font-size: 9.5px", block)

    def test_listings_get_their_own_leading(self):
        """A page of listings is set by its column, so its leading is its own knob."""
        numbers = self.profile.solve_print_type(
            {"chars_per_line": 40, "code_px": 9.5},
            body_px=16,
            chars_per_line=40,
            lead_target=1.4,
            code_lead_target=1.1,
        )
        self.assertEqual(numbers["line_height"], 1.4)
        self.assertEqual(numbers["code_line_height"], 1.1)
        block = self.profile.inject("<head></head>", numbers)
        self.assertIn("line-height: 1.4", block)
        self.assertIn("line-height: 1.1", block)

    def test_the_listing_lead_follows_the_prose_lead_when_unconfigured(self):
        numbers = self.profile.solve_print_type(
            {"chars_per_line": 40}, body_px=16, chars_per_line=40, lead_target=1.4
        )
        self.assertEqual(numbers["code_line_height"], 1.4)

    def test_the_profile_does_not_fix_type_in_pixels(self):
        block = self.profile.style_block()
        self.assertNotRegex(block, r"font-size:\s*[\d.]+px")
        self.assertNotRegex(block, r"(padding|margin)[^;]*\d+px")
        self.assertIn("em", block)

    def test_the_accent_comes_from_the_books_display_copy(self):
        # accent() resolves the config at call time, so patch the module it imports
        with mock.patch("lib._config.project", return_value="#123456"):
            self.assertIn("#123456", self.profile.style_block())

    def test_the_reference_measurement_reads_the_delivery_pdf(self):
        from pypdf import PdfWriter

        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with open(self.pdf, "wb") as handle:
            writer.write(handle)
        metrics = self.module.reference_metrics(self.pdf)
        self.assertIn("pages", metrics)
        self.assertEqual(self.module.reference_metrics(os.path.join(self.tmp.name, "nope.pdf")), {})

    def test_a_book_that_was_never_rendered_still_gets_numbers(self):
        # geometry is the primary input: a new book has no delivery PDF to measure, and
        # must not be printed at the screen type because of it
        numbers = self.module.adaptive_numbers("/nonexistent.pdf", recalibrate=True)
        self.assertIsNotNone(numbers)
        self.assertGreaterEqual(numbers["body_px"], 1)

    def test_the_measurement_is_the_fallback_when_the_faces_cannot_be_read(self):
        from pypdf import PdfWriter

        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with open(self.pdf, "wb") as handle:
            writer.write(handle)
        measured = {"chars_per_line": 14, "code_px": 9.0}
        with (
            mock.patch.object(self.module, "geometric_numbers", lambda: None),
            mock.patch.object(self.module, "reference_metrics", lambda _path=None, m=measured: m),
        ):
            numbers = self.module.adaptive_numbers(self.pdf, recalibrate=True)
        self.assertIsNotNone(numbers)

    def test_cached_numbers_missing_or_corrupt_is_none(self):
        missing = os.path.join(self.tmp.name, "missing-calibration.json")
        with mock.patch.object(self.module._config, "state_path", return_value=missing):
            self.assertIsNone(self.module.cached_numbers("k"))
        corrupt = os.path.join(self.tmp.name, "corrupt.json")
        with open(corrupt, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        with mock.patch.object(self.module._config, "state_path", return_value=corrupt):
            self.assertIsNone(self.module.cached_numbers("k"))

    def test_a_calibration_that_cannot_be_written_is_not_fatal(self):
        with mock.patch.object(self.module._fsutil, "ensure_dir", side_effect=OSError("ro")):
            self.assertIsNone(self.module.store_numbers("k", {"body_px": 1}, 1.0))

    def test_calibration_sample_falls_back_when_language_read_fails(self):
        with mock.patch.object(
            self.module._config, "language", side_effect=self.module._errors.ToolError("no")
        ):
            self.assertEqual(self.module.calibration_sample(), self.module.DEFAULT_SAMPLE)

    def test_geometry_declines_when_the_face_measures_nothing(self):
        fonts = importlib.import_module("lib.fonts")
        with mock.patch.object(fonts, "mean_advance_em", return_value=0.0):
            self.assertIsNone(self.module.geometric_numbers())

    def test_adaptive_numbers_reuses_the_recorded_solve(self):
        numbers = {"body_px": 13, "line_height": 1.4, "code_px": 9.0, "scale": 0.8}
        with (
            mock.patch.object(self.module, "cached_numbers", return_value=numbers),
            mock.patch.object(self.module, "geometric_numbers") as geometric,
        ):
            self.assertEqual(self.module.adaptive_numbers(), numbers)
        geometric.assert_not_called()

    def test_adaptive_numbers_without_a_measurement_is_none(self):
        with (
            mock.patch.object(self.module, "cached_numbers", return_value=None),
            mock.patch.object(self.module, "geometric_numbers", return_value=None),
        ):
            self.assertIsNone(
                self.module.adaptive_numbers(os.path.join(self.tmp.name, "nope.pdf"))
            )

    def test_adaptive_numbers_without_chars_per_line_is_none(self):
        with open(self.pdf, "wb") as handle:
            handle.write(b"%PDF-1.4")
        with (
            mock.patch.object(self.module, "cached_numbers", return_value=None),
            mock.patch.object(self.module, "geometric_numbers", return_value=None),
            mock.patch.object(self.module, "reference_metrics", return_value={"pages": 1}),
        ):
            self.assertIsNone(self.module.adaptive_numbers(self.pdf, recalibrate=True))

    def test_a_build_reports_text_layer_markers_and_missing_shared_tool(self):
        def capture(_path, target, **_kwargs):
            write_text_pdf(target, [["Chapter One"]])
            return 1

        text_layer = importlib.import_module("render.pdf_text_layer")
        marker_text = importlib.import_module("render.pdf_marker_text")
        layer = {"mapping": {"片": "片"}, "entries": 3, "notes": [], "missing_after": "字"}
        markers = {"markers": 2, "pages": 1, "undecodable": 0}
        shared = {"applied": False, "tool": None}
        out = io.StringIO()
        with (
            mock.patch.object(self.module.pdf_split, "render_html", side_effect=capture),
            mock.patch.object(self.module.pdf_split, "compress_artifact"),
            mock.patch.object(text_layer, "apply", return_value=layer),
            mock.patch.object(marker_text, "strip", return_value=markers),
            mock.patch.object(marker_text, "log_result"),
            mock.patch.object(self.module.pdf_shared_forms, "share", return_value=shared),
            redirect_stdout(out),
        ):
            self.module.build(self.html, self.pdf, linker=None)
        text = out.getvalue()
        self.assertIn("文本层修复：片→片", text)
        self.assertIn("文本层缺少字符：字", text)
        self.assertIn("标记剥离：2 个（1 页）", text)
        self.assertIn("装饰未共享", text)

    def test_the_printed_numbers_come_from_the_configuration(self):
        """The cells-per-line budget and both leadings are configuration, not defaults."""
        thresholds = {
            "layout_print_cells": 60,
            "layout_print_lead_target": 0.4,
            "layout_print_code_lead_target": 0.1,
        }
        with mock.patch.object(self.module._config, "THRESHOLDS", thresholds):
            numbers = self.module.geometric_numbers()
        self.assertEqual(numbers["line_height"], 1.4)
        self.assertEqual(numbers["code_line_height"], 1.1)
        # a bigger budget means more characters per line, i.e. smaller type
        with mock.patch.object(
            self.module._config, "THRESHOLDS", dict(thresholds, layout_print_cells=120)
        ):
            wider = self.module.geometric_numbers()
        self.assertLessEqual(wider["body_px"], numbers["body_px"])

    def test_a_calibration_from_another_profile_is_not_reused(self):
        """A profile switch moves every unset key at once, so the record must not answer."""
        numbers = {"body_px": 16, "line_height": 1.4, "code_px": 9.5, "scale": 1.0}
        with mock.patch.object(self.module._config, "THRESHOLDS", {"layout_profile": "reading"}):
            reading = self.module.calibration_key()
            self.module.store_numbers(reading, numbers, 60.0)
        with mock.patch.object(self.module._config, "THRESHOLDS", {"layout_profile": "compact"}):
            compact = self.module.calibration_key()
            self.assertNotEqual(compact, reading)
            self.assertIsNone(self.module.cached_numbers(compact))
        # the answer recorded under the first profile still answers for it
        self.assertEqual(self.module.cached_numbers(reading), numbers)

    def test_every_input_the_print_solve_reads_moves_the_calibration_key(self):
        """Each key the solver consumes has to invalidate the record, or the type is stale."""
        base = {"layout_profile": "reading", "layout_print_cells": 60}
        changes = {
            "layout_profile": "compact",
            "layout_body_min_px": 13,
            "layout_body_max_px": 14,
            "layout_body_min_ratio": 0.7,
            "layout_chars_per_line_max": 50,
            "layout_print_cells": 72,
            "layout_print_code_min_px": 7,
            "layout_print_mono_advance": 0.55,
        }
        with mock.patch.object(self.module._config, "THRESHOLDS", dict(base)):
            reference = self.module.calibration_key()
        for key, value in changes.items():
            with mock.patch.object(self.module._config, "THRESHOLDS", dict(base, **{key: value})):
                self.assertNotEqual(self.module.calibration_key(), reference, key)

    @unittest.skipUnless(HAS_BROWSER, BROWSER_SKIP)
    def test_the_adaptive_flag_hands_the_solver_to_build(self):
        page = SplitPage(self.pdf, self.parts, self.headings)
        numbers = {"body_px": 13, "line_height": 1.4, "code_px": 9.0, "scale": 0.8}
        out = io.StringIO()
        with (
            mock.patch.object(self.module, "adaptive_numbers", return_value=numbers),
            redirect_stdout(out),
        ):
            code = self.module.main(
                ["--skip-html", "--html", self.html, "--pdf", self.pdf, "--adaptive"],
                engine=fake_engine(page),
            )
        self.assertEqual(code, 0)
        self.assertIn("自适应印刷参数", out.getvalue())

    def test_build_renders_through_the_splitter(self):
        page = SplitPage(self.pdf, self.parts, self.headings)
        with redirect_stdout(io.StringIO()):
            count = self.module.build(self.html, self.pdf, fake_engine(page), linker=None)
        self.assertEqual(count, 3)  # front matter + one page per chapter part
        self.assertEqual(page.viewport, {"width": 794, "height": 1123})
        self.assertTrue(page.pdf_kwargs["prefer_css_page_size"])
        self.assertNotIn("scale", page.pdf_kwargs)  # no per-edition magnification
        self.assertTrue(os.path.exists(self.pdf))

    def test_the_staged_html_carries_the_profile_and_is_removed(self):
        seen: dict[str, str] = {}

        def capture(path: str, _target: str, **_kwargs) -> int:
            with open(path, encoding="utf-8") as handle:
                seen["html"] = handle.read()
            seen["path"] = path
            # the steps after the renderer read the artifact it wrote: give them one
            write_text_pdf(_target, [["Chapter One"], ["又一段"]])
            return 3

        with (
            mock.patch.object(self.module.pdf_split, "render_html", side_effect=capture),
            mock.patch.object(self.module.pdf_split, "compress_artifact"),
            redirect_stdout(io.StringIO()),
        ):
            count = self.module.build(self.html, self.pdf, linker=None)
        self.assertEqual(count, 3)
        self.assertIn("print-grade-css", seen["html"])
        self.assertFalse(os.path.exists(seen["path"]))

    def test_the_block_lists_a_reading_that_the_last_rewrite_outlived(self):
        """The shared-forms pass saves the file after the compression pass.

        The scale entry carries the artifact's size and mtime, so an entry stamped before
        that save describes bytes that no longer exist — `print` then listed nothing for
        a part the page transform says prints smaller.
        """
        stages = importlib.import_module("lib._stages")
        state = mock.patch.object(
            importlib.import_module("lib._config"),
            "state_path",
            side_effect=lambda name: os.path.join(self.tmp.name, name),
        )
        state.start()
        self.addCleanup(state.stop)
        folder = os.path.join(self.root, "dist")
        target = os.path.join(folder, "test-book-print.pdf")

        def split_render(_html: str, pdf: str, **_kwargs) -> int:
            write_text_pdf(pdf, [["__CONTENT__", "__hdr_0__Chapter One"]])
            stages.record_part_scales(
                pdf,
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
            return 1

        def rewrite(pdf: str) -> dict:
            """The pass writes the document anew: another size, another mtime."""
            write_text_pdf(pdf, [["__CONTENT__", "__hdr_0__Chapter One"], ["又一段"]])
            return {
                "tool": True,
                "applied": True,
                "forms_before": 2,
                "forms_after": 1,
                "references": 1,
                "objects_before": 4,
                "objects_after": 3,
                "before": 1024,
                "after": 900,
                "shared": 1,
            }

        with (
            mock.patch.object(self.module.pdf_split, "render_html", side_effect=split_render),
            mock.patch.object(self.module.pdf_shared_forms, "share", side_effect=rewrite),
            redirect_stdout(io.StringIO()),
        ):
            self.module.build(self.html, target, linker=None)

        self.assertEqual(
            stages.scale_lines("print", folder),
            ["缩放：第7章 SQL 执行全流程 0.667（66.7%，3 页）"],
        )

    def test_the_printed_toc_gets_its_link_targets_stamped(self):
        """Chromium's split render leaves TOC links without destinations."""
        seen: dict[str, object] = {}

        def capture(path: str, _target: str, **_kwargs) -> int:
            seen["html"] = path
            # the steps after the renderer read the artifact it wrote: give them one
            write_text_pdf(_target, [["Chapter One"], ["又一段"]])
            return 3

        def linker(**kwargs) -> None:
            seen["pdf"] = str(kwargs["pdf_path"])
            seen["linker_html"] = str(kwargs["html_path"])
            seen["html_existed"] = os.path.exists(kwargs["html_path"])

        with (
            mock.patch.object(self.module.pdf_split, "render_html", side_effect=capture),
            mock.patch.object(self.module.pdf_split, "compress_artifact"),
            redirect_stdout(io.StringIO()),
        ):
            self.module.build(self.html, self.pdf, linker=linker)
        self.assertEqual(seen["pdf"], self.pdf)
        self.assertEqual(seen["linker_html"], seen["html"])
        self.assertTrue(seen["html_existed"])

    def test_a_missing_browser_engine_only_skips_the_link_step(self):
        """A plain environment renders the PDF; the TOC links are the only casualty.

        The engine probe answers, so the case does not depend on whether an earlier case
        already imported the linker (an import that has succeeded cannot be made to fail).
        """
        page = SplitPage(self.pdf, self.parts, self.headings)
        out = io.StringIO()
        real_find_spec = importlib.util.find_spec

        def find_spec(name, *args, **kwargs):
            if name == "playwright":
                return None
            return real_find_spec(name, *args, **kwargs)

        with (
            mock.patch.object(importlib.util, "find_spec", find_spec),
            redirect_stdout(out),
        ):
            count = self.module.build(self.html, self.pdf, fake_engine(page))
        self.assertEqual(count, 3)
        self.assertIn("playwright 未安装", out.getvalue())

    def test_a_missing_source_is_reported_not_raised(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = self.module._errors.run(
                self.module.main,
                [
                    "--skip-html",
                    "--html",
                    os.path.join(self.tmp.name, "nope.html"),
                    "--pdf",
                    self.pdf,
                ],
            )
        self.assertEqual(code, 1)

    @unittest.skipUnless(HAS_BROWSER, BROWSER_SKIP)
    def test_main_returns_zero_on_success(self):
        page = SplitPage(self.pdf, self.parts, self.headings)
        with redirect_stdout(io.StringIO()):
            code = self.module.main(
                ["--skip-html", "--html", self.html, "--pdf", self.pdf], engine=fake_engine(page)
            )
        self.assertEqual(code, 0)

    def test_an_empty_content_area_is_a_loud_failure(self):
        page = SplitPage(self.pdf, [], self.headings)
        work = os.path.join(self.tmp.name, "split-work")
        os.makedirs(work)
        with self.assertRaises(RuntimeError) as caught:
            self.module.pdf_split.render_parts(page, work, {}, self.headings)
        self.assertEqual(str(caught.exception), "no chapters found in #content")
        self.assertEqual(os.listdir(work), [])  # nothing rendered before the raise

    def test_the_size_pass_runs_once_at_the_end_of_the_edition(self):
        # one compression per artifact, after the last writer: the merge and the
        # printed-TOC link step both rewrite the file, so neither may compress it
        with (
            mock.patch.object(self.module.pdf_split, "_optimize") as optimise,
            mock.patch.dict(self.module.pdf_split._config.THRESHOLDS, {"pdf_optimize": True}),
            redirect_stdout(io.StringIO()),
        ):
            self.module.build(
                self.html,
                self.pdf,
                engine=fake_engine(SplitPage(self.pdf, self.parts, self.headings)),
                linker=lambda **_kwargs: None,
            )
        self.assertEqual(optimise.call_count, 1)
        self.assertEqual(optimise.call_args[0][0], self.pdf)

    def test_the_size_knob_reaches_the_print_edition(self):
        # `pdf_optimize: false` has to reach this edition too, or the flag only ever
        # silenced the standard one; the knob is read where the decision is made
        with (
            mock.patch.object(self.module.pdf_split, "_optimize") as optimise,
            mock.patch.dict(self.module.pdf_split._config.THRESHOLDS, {"pdf_optimize": False}),
            redirect_stdout(io.StringIO()),
        ):
            self.module.build(
                self.html,
                self.pdf,
                engine=fake_engine(SplitPage(self.pdf, self.parts, self.headings)),
                linker=lambda **_kwargs: None,
            )
        optimise.assert_not_called()

    def test_merge_builds_nested_outline_levels(self):
        part = os.path.join(self.tmp.name, "part.pdf")
        write_text_pdf(part, [["Chapter"]])
        merged = os.path.join(self.tmp.name, "merged.pdf")
        entries = [
            {"level": 2, "text": "A", "page": 0},
            {"level": 1, "text": "B", "page": 0},
            {"level": 2, "text": "C", "page": 0},
        ]
        with mock.patch.object(
            self.module.pdf_split.pdf_font_merge, "enabled", return_value=False
        ):
            count = self.module.pdf_split.merge(
                [(part, [0], ["Chapter"])], merged, entries, []
            )
        self.assertEqual(count, 1)
        self.assertTrue(os.path.exists(merged))

    def test_render_html_imports_the_browser_engine_when_none_is_given(self):
        sync_api = types.ModuleType("playwright.sync_api")

        def sync_playwright():
            raise RuntimeError("stop")

        sync_api.sync_playwright = sync_playwright  # type: ignore[attr-defined]
        package = types.ModuleType("playwright")
        package.sync_api = sync_api  # type: ignore[attr-defined]
        with mock.patch.dict(
            sys.modules, {"playwright": package, "playwright.sync_api": sync_api}
        ):
            with self.assertRaises(RuntimeError):
                self.module.pdf_split.render_html(self.html, self.pdf)

    def test_the_merge_is_not_compressed(self):
        page = SplitPage(self.pdf, self.parts, self.headings)
        with (
            mock.patch.object(self.module.pdf_split, "_optimize") as optimise,
            redirect_stdout(io.StringIO()),
        ):
            count = self.module.pdf_split.render(page, self.pdf, {}, self.headings)
        optimise.assert_not_called()
        self.assertEqual(count, 3)
        self.assertTrue(os.path.exists(self.pdf))

    def test_a_failed_html_regeneration_is_reported(self):
        failure = mock.Mock(returncode=1, stdout="", stderr="pandoc missing")
        with (
            mock.patch.object(self.module.subprocess, "run", return_value=failure),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            code = self.module.main(["--html", self.html, "--pdf", self.pdf])
        self.assertEqual(code, 1)

    def test_a_broken_build_is_reported_not_raised(self):
        with (
            mock.patch.object(self.module, "build", side_effect=RuntimeError("boom")),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            code = self.module.main(["--skip-html", "--html", self.html, "--pdf", self.pdf])
        self.assertEqual(code, 1)


class EmptyEdgeTest(unittest.TestCase):
    """A part may not open or close with a sheet that carries nothing."""

    TAGS = ("layer:render", "tier:fast")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        sys.path.insert(0, TOOLS_DIR)
        self.split = importlib.import_module("render.pdf_split")

    def pdf(self, pages: list[list[str]]) -> str:
        path = os.path.join(self.tmp.name, f"part-{len(os.listdir(self.tmp.name))}.pdf")
        write_text_pdf(path, pages)
        return path

    def test_blank_sheets_are_dropped_wherever_they_sit(self):
        path = self.pdf([[], ["Chapter One"], [], ["Chapter Two"], []])
        self.assertEqual(self.split.kept_pages(path), [1, 3])

    def test_a_sheet_holding_only_a_marker_is_dropped(self):
        # the marker is invisible text: nothing to print, so it is a blank leaf
        path = self.pdf([["__CONTENT__", "__hdr_0__"], ["__hdr_0__Chapter One"]])
        self.assertEqual(self.split.kept_pages(path), [1])

    def test_a_sheet_with_content_is_never_dropped(self):
        path = self.pdf([["Chapter One"], ["Section"], ["Tail"]])
        self.assertEqual(self.split.kept_pages(path), [0, 1, 2])

    def test_a_dropped_sheet_does_not_shift_the_outline(self):
        """The outline points into the merged file, where kept sheets are consecutive.

        A sheet dropped before a heading moves that heading up by one page, so the
        entry has to carry the position among the kept sheets, not the page number in
        the part. Nothing else catches it: `verify_pdf` compares outline titles and
        compares the TOC links to the outline itself, so a uniformly shifted outline
        agrees with itself and with the links it produced.
        """

        class SplitPdf:
            def set_viewport_size(self, _size):
                pass

            def emulate_media(self, **_kwargs):
                pass

            def evaluate(self, script, _payload=None):
                return [{"html": "x"}] if "holder" in script else None

            def pdf(self, path=None, **_kwargs):
                target = str(path)
                # a blank leading sheet is the case the old per-part trim erased first
                pages = (
                    [["Front"]]
                    if target.endswith("part-000.pdf")
                    else [[], ["__hdr_1__Chapter One"]]
                )
                write_text_pdf(target, pages)

        keep = [
            {"index": 0, "level": 1, "text": "Front"},
            {"index": 1, "level": 1, "text": "Chapter One"},
        ]
        rendered, entries, tables, _shrunk = self.split.render_parts(
            SplitPdf(), self.tmp.name, {}, keep
        )
        merged = os.path.join(self.tmp.name, "merged.pdf")
        count = self.split.merge(rendered, merged, entries, tables)

        self.assertEqual(count, 2)  # front + the one kept chapter sheet
        by_text = {entry["text"]: entry["page"] for entry in entries}
        self.assertEqual(by_text["Chapter One"], 1)
        pages = list(self.split.PdfReader(merged).pages)
        self.assertIn("Chapter One", pages[by_text["Chapter One"]].extract_text())

    def test_the_weld_is_handed_the_page_text_the_split_already_took(self):
        """The before-side of the weld's text check costs no second pass.

        The render reads every page's text to decide which sheets a reader would turn
        past, and the merge writes exactly those sheets, page objects as they stand — so
        the merged file reads back the very strings the render handed over, and the weld
        does not have to extract the merged file again to know what it started from. The
        dropped sheet's text is not in the list: it is not a page of the merged file.
        """

        class SplitPdf:
            def set_viewport_size(self, _size):
                pass

            def emulate_media(self, **_kwargs):
                pass

            def evaluate(self, script, _payload=None):
                return [{"html": "x"}] if "holder" in script else None

            def pdf(self, path=None, **_kwargs):
                target = str(path)
                pages = [["Front"]] if target.endswith("part-000.pdf") else [[], ["Chapter One"]]
                write_text_pdf(target, pages)

        rendered, entries, tables, _shrunk = self.split.render_parts(
            SplitPdf(), self.tmp.name, {}, []
        )
        merged = os.path.join(self.tmp.name, "merged.pdf")
        with (
            mock.patch.object(self.split.pdf_font_merge, "enabled", return_value=True),
            mock.patch.object(self.split.pdf_font_merge, "merge_fonts") as weld,
        ):
            self.split.merge(rendered, merged, entries, tables)
        before = weld.call_args[0][2]
        written = [page.extract_text() or "" for page in self.split.PdfReader(merged).pages]
        self.assertEqual(before, written)
        self.assertEqual(len(before), 2)  # front + the one kept chapter sheet


if __name__ == "__main__":
    unittest.main()
