"""One repeated Form XObject, referenced by every page that draws it.

The print profile dresses each chapter with the same banner, and the renderer emits that
decoration inside each chapter's own stream, so the merged file carries one copy of the
form per chapter (`docs/managements/review-findings.md` rf-132). What these cases pin is
the rule that makes the collapse safe rather than the collapse itself: only forms that
draw the same thing may become one object, and where the renderer numbered the resource
behind them differently the numbering must not be read as a difference.
"""

from __future__ import annotations

import importlib
import os
import tempfile
import unittest
from unittest import mock

import _fixture
import pikepdf

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

_shared = importlib.import_module("render.pdf_shared_forms")
_size = importlib.import_module("render.pdf_size")

_FORM = {
    "/Type": pikepdf.Name("/XObject"),
    "/Subtype": pikepdf.Name("/Form"),
    "/BBox": pikepdf.Array([0, 0, 10, 10]),
}


def soft_alpha(name: str, alpha: float) -> pikepdf.Dictionary:
    """A form resource naming one ExtGState, the way a renderer names its own."""
    return pikepdf.Dictionary(
        {
            "/ExtGState": pikepdf.Dictionary(
                {name: pikepdf.Dictionary({"/Type": pikepdf.Name("/ExtGState"), "/ca": alpha})}
            )
        }
    )


def write_pdf(path: str, pages: list[tuple[bytes, pikepdf.Dictionary | None]]) -> None:
    """One sheet per `(content, resources)`, each sheet drawing a form of its own."""
    document = pikepdf.Pdf.new()
    try:
        for content, resources in pages:
            page = document.add_blank_page(page_size=(200, 200))
            form = document.make_stream(content)
            for key, value in _FORM.items():
                form[key] = value
            if resources is not None:
                form["/Resources"] = resources
            page["/Resources"] = pikepdf.Dictionary({"/XObject": pikepdf.Dictionary({"/X1": form})})
            page["/Contents"] = document.make_stream(b"/X1 Do")
        document.save(path)
    finally:
        document.close()


def drawn_forms(path: str) -> list[tuple[int, ...]]:
    """The object identity of the form each page draws."""
    with pikepdf.open(path) as document:
        return [tuple(page["/Resources"]["/XObject"]["/X1"].objgen) for page in document.pages]


def form_contents(path: str) -> list[bytes]:
    with pikepdf.open(path) as document:
        return [
            bytes(page["/Resources"]["/XObject"]["/X1"].read_bytes()) for page in document.pages
        ]


class ShareTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pdf = os.path.join(self.tmp.name, "book.pdf")
        self.log = mock.MagicMock()
        patcher = mock.patch.object(_shared._log, "get_logger", return_value=self.log)
        patcher.start()
        self.addCleanup(patcher.stop)

    def share(self, pages):
        write_pdf(self.pdf, pages)
        self.before = os.path.getsize(self.pdf)
        with mock.patch.object(_size, "available", return_value="10.18.2"):
            return _shared.share(self.pdf)

    def test_two_pages_that_draw_the_same_form_end_up_sharing_one_object(self):
        outcome = self.share([(b"0 0 10 10 re f", None), (b"0 0 10 10 re f", None)])
        self.assertTrue(outcome["applied"])
        self.assertEqual((outcome["forms_before"], outcome["forms_after"]), (2, 1))
        self.assertEqual(outcome["shared"], 1)
        self.assertEqual(len(set(drawn_forms(self.pdf))), 1)
        self.assertEqual(form_contents(self.pdf), [b"0 0 10 10 re f"] * 2)

    def test_a_differently_numbered_resource_is_not_a_different_picture(self):
        # the renderer numbers the pattern behind each banner per page, so the same
        # gradient arrives as `/G1` on one page and `/G2` on the next
        outcome = self.share(
            [
                (b"/G1 gs 0 0 10 10 re f", soft_alpha("/G1", 0.5)),
                (b"/G2 gs 0 0 10 10 re f", soft_alpha("/G2", 0.5)),
            ]
        )
        self.assertTrue(outcome["applied"])
        self.assertEqual(outcome["shared"], 1)
        self.assertEqual(len(set(drawn_forms(self.pdf))), 1)

    def test_forms_whose_resources_differ_are_left_alone(self):
        # same stream, same names, different alpha: one object would change what a page
        # paints, which this pass may never do
        outcome = self.share(
            [
                (b"/G1 gs 0 0 10 10 re f", soft_alpha("/G1", 0.5)),
                (b"/G1 gs 0 0 10 10 re f", soft_alpha("/G1", 0.6)),
            ]
        )
        self.assertFalse(outcome["applied"])
        self.assertEqual(outcome["shared"], 0)
        self.assertEqual(len(set(drawn_forms(self.pdf))), 2)
        self.assertEqual(os.path.getsize(self.pdf), self.before)

    def test_forms_that_differ_in_size_are_left_alone(self):
        outcome = self.share([(b"0 0 10 10 re f", None), (b"0 0 20 20 re f", None)])
        self.assertFalse(outcome["applied"])
        self.assertEqual(len(set(drawn_forms(self.pdf))), 2)

    def test_a_file_without_duplicates_is_reported_and_not_rewritten(self):
        outcome = self.share([(b"0 0 10 10 re f", None)])
        self.assertFalse(outcome["applied"])
        self.assertEqual(outcome["forms_after"], 1)
        self.assertEqual(os.path.getsize(self.pdf), self.before)
        self.assertIn("没有可共享的 Form", self.log.info.call_args[0][0])

    def test_a_rewrite_that_loses_pages_is_declined(self):
        write_pdf(self.pdf, [(b"0 0 10 10 re f", None), (b"0 0 10 10 re f", None)])
        self.before = os.path.getsize(self.pdf)
        with (
            mock.patch.object(_size, "available", return_value="10.18.2"),
            mock.patch.object(_shared, "_pages", side_effect=[2, 1]),
        ):
            outcome = _shared.share(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertEqual(os.path.getsize(self.pdf), self.before)
        self.assertIn("装饰共享未采用", self.log.info.call_args[0][0])

    def test_a_failing_rewrite_leaves_the_file_alone_and_says_so(self):
        write_pdf(self.pdf, [(b"0 0 10 10 re f", None), (b"0 0 10 10 re f", None)])
        self.before = os.path.getsize(self.pdf)
        with (
            mock.patch.object(_size, "available", return_value="10.18.2"),
            mock.patch.object(pikepdf, "open", side_effect=RuntimeError("damaged")),
        ):
            outcome = _shared.share(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertEqual(os.path.getsize(self.pdf), self.before)
        self.assertIn("装饰共享失败", self.log.warning.call_args[0][0])

    def test_a_host_without_the_module_is_told_apart_from_a_pass_that_did_nothing(self):
        write_pdf(self.pdf, [(b"0 0 10 10 re f", None)])
        with mock.patch.object(_size, "available", return_value=None):
            outcome = _shared.share(self.pdf)
        self.assertFalse(outcome["applied"])
        self.assertIsNone(outcome["tool"])
        self.assertIn("未安装", self.log.info.call_args[0][0])


class DigestEdgeTest(unittest.TestCase):
    def test_a_stream_bytes_fall_back_to_the_raw_bytes(self):
        class Bad:
            def read_bytes(self):
                raise ValueError("undecodable")

            def read_raw_bytes(self):
                return b"raw"

        self.assertEqual(_shared._stream_bytes(pikepdf, Bad()), b"raw")

    def test_a_stream_is_hashed_with_its_decoded_bytes(self):
        document = pikepdf.Pdf.new()
        try:
            stream = document.make_stream(b"payload")
            digest = _shared._digest(stream)
        finally:
            document.close()
        self.assertRegex(digest, r"^[0-9a-f]{16}$")

    def test_a_cycle_is_hashed_by_where_it_closed(self):
        document = pikepdf.Pdf.new()
        try:
            stream = document.make_stream(b"payload")
            digest = _shared._digest(stream, (stream.objgen,))
        finally:
            document.close()
        self.assertTrue(digest.startswith("cycle:"))

    def test_a_name_pointing_at_two_objects_is_left_alone(self):
        document = pikepdf.Pdf.new()
        try:
            first = document.make_stream(b"one")
            second = document.make_stream(b"two")
            third = document.make_stream(b"three")
            resources = pikepdf.Dictionary(
                {
                    "/Font": pikepdf.Dictionary({"/X": first}),
                    "/XObject": pikepdf.Dictionary({"/X": second}),
                    "/ExtGState": pikepdf.Dictionary({"/X": third}),
                }
            )
            self.assertEqual(_shared._resource_labels(resources), {})
        finally:
            document.close()

    def test_a_reference_inside_an_array_is_repointed(self):
        document = pikepdf.Pdf.new()
        try:
            old = document.make_stream(b"old")
            new = document.make_stream(b"new")
            container = pikepdf.Array([old])
            changed = _shared._repoint(container, {old.objgen: new}, set())
            self.assertEqual(changed, 1)
            self.assertEqual(container[0].objgen, new.objgen)
        finally:
            document.close()

    def test_an_unreadable_rewrite_has_no_page_count(self):
        with mock.patch("pypdf.PdfReader", side_effect=ValueError("broken")):
            self.assertEqual(_shared._pages("/tmp/whatever.pdf"), 0)


class EntryPointTest(unittest.TestCase):
    def test_the_script_reports_a_missing_file_with_its_own_exit_code(self):
        path = os.path.join(tempfile.mkdtemp(), "absent.pdf")
        code = _shared._errors.run(_shared.main, [path])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
