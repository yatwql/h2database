#!/usr/bin/env python3
"""ASCII diagram audit: scan scope, width and box warnings, baselines and image figures.

Each test materialises a miniature book (book.toml + manuscript/ + dist/) in a
temporary directory, points BOOK_ROOT at it, and asserts the script's real
behaviour. This is what catches path drift, config wiring mistakes and
regressions in the audits — the class of bug unit tests cannot see.
"""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture
from _cases import FixtureCase

TAGS = ("layer:audit", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
    for _sub in ("lib", "audit", "manuscript", "render", "ingest"):
        _path = os.path.join(TOOLS_DIR, _sub)
        if _path not in sys.path:
            sys.path.insert(0, _path)

from lib import _mdfigures  # noqa: E402


class TestAsciiScanScope(FixtureCase):
    """The file selection, the baseline writer and the report, in-process."""

    def manuscript(self, *parts: str) -> str:
        return os.path.join(self.root, "data", "manuscript", *parts)

    def diagrams(self):
        # `lib._baseline` keeps the config module of the book it was first imported
        # under; without dropping the package attribute the second book is read
        # through the first book's paths.
        lib = sys.modules.get("lib")
        if lib is not None and hasattr(lib, "_baseline"):
            delattr(lib, "_baseline")
        return _fixture.load_module(self.root, "diagrams")

    def test_a_pattern_selects_the_files_to_scan(self):
        diagrams = self.diagrams()
        self.assertEqual(
            [os.path.basename(p) for p in diagrams.target_files("ch2*.md")], ["ch2-test.md"]
        )

    def test_a_line_past_the_end_of_the_file_keys_on_an_empty_text(self):
        diagrams = self.diagrams()
        self.assertEqual(diagrams._line_text(self.manuscript("ch1-test.md"), 9999), "")

    def test_updating_the_baseline_accepts_the_violations_already_found(self):
        with open(self.manuscript("ch1-test.md"), "a", encoding="utf-8") as fh:
            fh.write("\n```text\n" + "x" * 130 + "\n```\n")
        diagrams = self.diagrams()
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = diagrams.main(["--update-baseline"])
        self.assertEqual(code, 0, buffer.getvalue())
        self.assertIn("baseline updated", buffer.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(diagrams.main([]), 0)
        # the envelope is what `manuscript/baselines.py --check` reads to name the owner
        with open(diagrams.baseline_path(), encoding="utf-8") as fh:
            payload = json.load(fh)
        self.assertEqual(payload["gate"], "ascii")
        self.assertEqual(payload["keyed_by"], "file::rule::content-hash")

    def test_the_report_says_how_many_violations_it_did_not_list(self):
        lines = "".join("```text\n" + "x" * 130 + "\n```\n" for _ in range(61))
        with open(self.manuscript("ch1-test.md"), "a", encoding="utf-8") as fh:
            fh.write("\n" + lines)
        diagrams = self.diagrams()
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = diagrams.main([])
        self.assertEqual(code, 1, buffer.getvalue()[-500:])
        self.assertIn("and 1 more", buffer.getvalue())


class TestAsciiAudit(FixtureCase):
    def test_a_clean_diagram_fixture_passes(self):
        result = _fixture.run(self.root, "diagrams.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_wide_diagram_fails(self):
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n```text\n" + "x" * 120 + "\n```\n")
        result = _fixture.run(self.root, "diagrams.py")
        self.assertEqual(result.returncode, 1)
        self.assertIn("WIDE_LINE", result.stdout)

    def test_baseline_absorbs_known_violation(self):
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n```text\n" + "x" * 120 + "\n```\n")
        self.assertEqual(_fixture.run(self.root, "diagrams.py", "--update-baseline").returncode, 0)
        self.assertEqual(_fixture.run(self.root, "diagrams.py").returncode, 0)


    def test_a_nested_indented_fence_inside_code_is_not_a_diagram(self):
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        body = (
            "\n```python\ndef f():\n"
            '    """\n'
            "    ```text\n"
            + "x" * 120
            + "\n    ```\n"
            '    """\n'
            "```\n"
        )
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(body)
        self.assertEqual(_fixture.run(self.root, "diagrams.py").returncode, 0)


class ImageFigureTest(unittest.TestCase):
    """A picture is a legal figure source this gate does not judge — and says so."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "diagrams")

    def write(self, body: str) -> str:
        path = os.path.join(self.tmp, "ch1.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)
        return path

    def test_an_image_figure_is_counted_separately(self):
        path = self.write("# 章\n\n![图 1-1 数据流](assets/diagrams/fig-1-1.svg)\n")
        self.assertEqual(self.mod.image_figures(path), [(path, 3)])

    def test_an_ascii_fence_is_not_an_image(self):
        path = self.write("# 章\n\n```text\n┌──┐\n└──┘\n```\n")
        self.assertEqual(self.mod.image_figures(path), [])

    def test_the_run_says_how_many_it_does_not_judge(self):
        self.write("# 章\n\n![图 1-1 数据流](assets/diagrams/fig-1-1.svg)\n")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.main(["--target", os.path.join(self.tmp, "*.md")])
        self.assertIn("图片型图源", buffer.getvalue())
        self.assertIn("门禁不受理", buffer.getvalue())


class MarkerPlacementTest(unittest.TestCase):
    """The pair form has one shape: picture, marker, fence — in that order.

    A marker anywhere else pairs a picture with the wrong fence; that is how one
    figure ended up drawing another figure's content.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "diagrams")

    def write(self, body: str) -> str:
        path = os.path.join(self.tmp, "ch1.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_a_well_placed_marker_is_clean(self):
        path = self.write(
            "**图 1-1: 甲**\n\n![图 1-1 甲](assets/diagrams/f.svg)\n"
            "<!-- ascii-fallback -->\n```text\n┌──┐\n└──┘\n```\n"
        )
        self.assertEqual(self.mod.misplaced_markers(path), [])

    def test_a_marker_with_prose_below_is_reported(self):
        path = self.write(
            "**图 1-1: 甲**\n\n![图 1-1 甲](assets/diagrams/f.svg)\n"
            "<!-- ascii-fallback -->\n\n如图所示。\n\n```text\n┌──┐\n```\n"
        )
        found = self.mod.misplaced_markers(path)
        self.assertEqual(len(found), 1)
        self.assertIn("不是 ```text 围栏", found[0][3])

    def test_a_marker_without_a_picture_above_is_reported(self):
        path = self.write("**图 1-1: 甲**\n\n<!-- ascii-fallback -->\n```text\n┌──┐\n```\n")
        found = self.mod.misplaced_markers(path)
        self.assertEqual(len(found), 1)
        self.assertIn("不是图片引用", found[0][3])


class StatementRowWidthTest(unittest.TestCase):
    """A figure's statement rows are annotations, so the width budget does not reach them.

    A `示意：`/`源：`/`省略：` row says something about the drawing; a 120-column one is
    not a wide picture, and failing it would push a writer to under-declare the figure
    rather than to redraw it. Every other check still applies to those rows.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "diagrams")

    def fence(self, *rows: str) -> str:
        path = os.path.join(self.tmp, "ch1.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(["```text", *rows, "```", ""]))
        return path

    def kinds(self, path: str) -> list[str]:
        return [kind for _p, _line, kind, _detail in self.mod.audit_file(path, 100)]

    def test_every_statement_row_form_is_exempt_from_the_width_budget(self):
        long = "跨" * 40
        for row in (
            f"<!-- 示意：{long} -->",
            _mdfigures.source_tag("pkg/Widget.java", 1, 2) + long,
            f"省略：{long}",
        ):
            with self.subTest(row=row[:8]):
                self.assertEqual(self.kinds(self.fence(row, "┌──┐", "└──┘")), [])

    def test_a_wide_drawing_line_in_the_same_fence_still_fails(self):
        path = self.fence("<!-- 示意：" + "跨" * 40 + " -->", "x" * 120)
        self.assertEqual(self.kinds(path), ["WIDE_LINE"])

    def test_a_statement_row_is_still_judged_for_whitespace_and_tabs(self):
        path = self.fence(_mdfigures.source_tag("pkg/Widget.java", 1, 2) + "\t ")
        self.assertEqual(sorted(self.kinds(path)), ["TAB_CHAR", "TRAILING_WS"])


if __name__ == "__main__":
    unittest.main()
