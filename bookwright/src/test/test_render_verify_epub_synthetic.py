#!/usr/bin/env python3
"""verify_epub: synthetic EPUB packages for every check it performs."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

CONTAINER = """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
"""

NAV = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
  <body><nav epub:type="toc"><ol>
    <li><a href="text/ch1.xhtml">第一章</a></li>
  </ol></nav></body>
</html>
"""


def opf(metadata: str = "", extra_manifest: str = "", spine: str = "", nav: bool = True) -> str:
    meta = metadata or (
        "<dc:title>T</dc:title><dc:creator>A</dc:creator>"
        + "<dc:language>zh</dc:language>"
        + '<dc:identifier id="id">urn:uuid:1</dc:identifier>'
    )
    nav_item = (
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
        if nav
        else ""
    )
    return f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">{meta}</metadata>
  <manifest>
    <item id="ch1" href="text/ch1.xhtml" media-type="application/xhtml+xml"/>
    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
    {nav_item}{extra_manifest}
  </manifest>
  <spine>{spine or '<itemref idref="ch1"/>'}</spine>
</package>
"""


def ncx(points: int = 1) -> str:
    body = "".join(
        f'<navPoint id="p{i}" playOrder="{i}"><navLabel><text>c</text>'
        f'</navLabel><content src="text/ch1.xhtml"/></navPoint>'
        for i in range(points)
    )
    return (
        '<?xml version="1.0"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" '
        f'version="2005-1"><navMap>{body}</navMap></ncx>'
    )


class EpubVerifySyntheticTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "verify_epub")
        # a synthetic package is not this book's output: the picture check counts
        # references in the merged document, and these packages carry none
        plain = os.path.join(self.tmp.name, "merged.md")
        with open(plain, "w", encoding="utf-8") as handle:
            handle.write("# 一\n\n正文。\n")
        patcher = mock.patch.object(self.mod._config, "merged_md", lambda: plain)
        patcher.start()
        self.addCleanup(patcher.stop)

    def build(
        self,
        *,
        mimetype: str | None = "application/epub+zip",
        container: str | None = CONTAINER,
        opf_text: str | None = None,
        nav: str | None = NAV,
        ncx_text: str | None = None,
        with_ch1: bool = True,
        first_entry: str = "mimetype",
        files: dict[str, str] | None = None,
    ) -> str:
        path = os.path.join(self.tmp.name, "book.epub")
        with zipfile.ZipFile(path, "w") as zf:

            def add(name: str, data: str, stored: bool = False) -> None:
                info = zipfile.ZipInfo(name)
                info.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
                zf.writestr(info, data)

            if mimetype is not None and first_entry == "mimetype":
                add("mimetype", mimetype, stored=True)
            if container is not None:
                add("META-INF/container.xml", container)
            add("OEBPS/content.opf", opf_text if opf_text is not None else opf())
            if with_ch1:
                add("OEBPS/text/ch1.xhtml", "<html><body><h1>c</h1></body></html>")
            if nav is not None:
                add("OEBPS/nav.xhtml", nav)
            for name, data in (files or {}).items():
                add(name, data)
            if ncx_text is not None:
                add("OEBPS/toc.ncx", ncx_text)
            if mimetype is not None and first_entry != "mimetype":
                add("mimetype", mimetype, stored=True)
        return path

    def check(self, report, name: str) -> tuple[bool, str]:
        for check_name, ok, detail in report.checks:
            if check_name == name:
                return ok, detail
        self.fail(f"{name} missing from {[c[0] for c in report.checks]}")

    def test_a_well_formed_epub_passes_every_check(self):
        report = self.mod.verify(self.build(ncx_text=ncx()))
        self.assertTrue(report.to_dict()["ok"], report.to_dict())

    def test_not_a_zip_is_reported(self):
        path = os.path.join(self.tmp.name, "broken.epub")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("not a zip")
        self.assertFalse(self.check(self.mod.verify(path), "ZIP")[0])

    def test_missing_mimetype_is_reported(self):
        report = self.mod.verify(self.build(mimetype=None))
        self.assertFalse(self.check(report, "MIMETYPE")[0])

    def test_wrong_mimetype_body_is_reported(self):
        report = self.mod.verify(self.build(mimetype="text/plain"))
        self.assertFalse(self.check(report, "MIMETYPE")[0])

    def test_mimetype_not_first_is_reported(self):
        report = self.mod.verify(self.build(first_entry="container"))
        self.assertFalse(self.check(report, "MIMETYPE")[0])

    def test_missing_container_is_reported(self):
        report = self.mod.verify(self.build(container=None))
        self.assertFalse(self.check(report, "CONTAINER")[0])

    def test_unparsable_opf_is_reported(self):
        report = self.mod.verify(self.build(opf_text="<package"))
        self.assertFalse(self.check(report, "OPF")[0])

    def test_missing_metadata_is_reported(self):
        report = self.mod.verify(self.build(opf_text=opf(metadata="<dc:title>T</dc:title>")))
        ok, detail = self.check(report, "METADATA")
        self.assertFalse(ok)
        self.assertIn("creator", detail)

    def test_missing_manifest_target_is_reported(self):
        report = self.mod.verify(self.build(with_ch1=False, nav=NAV, ncx_text=ncx()))
        self.assertFalse(self.check(report, "MANIFEST")[0])

    def test_dangling_spine_entry_is_reported(self):
        report = self.mod.verify(self.build(opf_text=opf(spine='<itemref idref="ghost"/>')))
        self.assertFalse(self.check(report, "SPINE")[0])

    def test_ncx_is_used_when_there_is_no_nav_document(self):
        report = self.mod.verify(self.build(opf_text=opf(nav=False), nav=None, ncx_text=ncx(2)))
        ok, detail = self.check(report, "NAV")
        self.assertTrue(ok, detail)
        self.assertIn("navPoints", detail)

    def test_epub_without_any_navigation_is_reported(self):
        report = self.mod.verify(self.build(opf_text=opf(nav=False), nav=None))
        self.assertFalse(self.check(report, "NAV")[0])

    def test_broken_nav_links_are_reported(self):
        broken = NAV.replace("text/ch1.xhtml", "text/missing.xhtml")
        report = self.mod.verify(self.build(nav=broken))
        ok, detail = self.check(report, "NAV")
        self.assertFalse(ok)
        self.assertIn("broken", detail)

    def test_an_empty_archive_is_reported_as_having_no_mimetype(self):
        path = os.path.join(self.tmp.name, "empty.epub")
        zipfile.ZipFile(path, "w").close()
        ok, detail = self.check(self.mod.verify(path), "MIMETYPE")
        self.assertFalse(ok)
        self.assertEqual(detail, "empty archive")

    def test_a_cover_image_in_the_manifest_satisfies_the_cover_check(self):
        cover_item = (
            '<item id="cover" href="cover.jpg" media-type="image/jpeg" properties="cover-image"/>'
        )
        report = self.mod.verify(
            self.build(
                opf_text=opf(extra_manifest=cover_item),
                files={"OEBPS/cover.jpg": "jpeg"},
                ncx_text=ncx(),
            )
        )
        ok, detail = self.check(report, "COVER")
        self.assertTrue(ok, detail)
        self.assertIn("declared", detail)

    def test_a_package_with_neither_nav_nor_ncx_is_reported(self):
        without_ncx = opf(nav=False).replace(
            '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>', ""
        )
        report = self.mod.verify(self.build(opf_text=without_ncx, nav=None))
        ok, detail = self.check(report, "NAV")
        self.assertFalse(ok)
        self.assertIn("no nav document", detail)

    def test_an_unparsable_nav_document_yields_no_targets(self):
        report = self.mod.verify(self.build(nav="<html><body><nav>"))
        ok, detail = self.check(report, "NAV")
        self.assertFalse(ok)
        self.assertIn("0 nav links", detail)

    def test_nav_links_outside_the_archive_are_ignored(self):
        nav = NAV.replace(
            '<li><a href="text/ch1.xhtml">第一章</a></li>',
            '<li><a href="text/ch1.xhtml">第一章</a></li>'
            '<li><a href="https://example.com/x">外链</a></li>'
            '<li><a href="">空</a></li>'
            '<li><a href="#anchor">锚点</a></li>',
        )
        report = self.mod.verify(self.build(nav=nav))
        ok, detail = self.check(report, "NAV")
        self.assertTrue(ok, detail)
        self.assertIn("1 nav links", detail)

    def test_main_reports_a_clean_package(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(["--epub", self.build(ncx_text=ncx())])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        self.assertIn("EPUB 结构校验通过", buffer.getvalue())


class ImageResourceTest(unittest.TestCase):
    """A picture the merged document references must be a file in the archive.

    Pandoc writes the reference and, without a resource path reaching the images, ships
    no file for it: the EPUB opens with a broken picture and every structural check
    still passes. Counting both sides is what catches that.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "verify_epub")

    def merged(self, refs: int) -> str:
        path = os.path.join(self.tmp.name, "merged.md")
        body = "".join(f"![图 1-{i}](assets/diagrams/fig-1-{i}.svg)\n\n" for i in range(refs))
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def manifest(self, images: int) -> dict:
        out = {"ch1": {"href": "text/ch1.xhtml", "media_type": "application/xhtml+xml"}}
        for index in range(images):
            out[f"img{index}"] = {
                "href": f"media/file{index}.svg",
                "media_type": "image/svg+xml",
            }
        return out

    def test_one_reference_one_resource_passes(self):
        names = ["OEBPS/media/file0.svg"]
        report = self.mod.Report()
        with mock.patch.object(self.mod._config, "merged_md", lambda: self.merged(1)):
            self.mod._check_images(report, names, self.manifest(1), "OEBPS")
        self.assertTrue(report.to_dict()["ok"], report.to_dict())

    def test_a_reference_without_a_resource_fails(self):
        report = self.mod.Report()
        with mock.patch.object(self.mod._config, "merged_md", lambda: self.merged(2)):
            self.mod._check_images(report, ["OEBPS/media/file0.svg"], self.manifest(1), "OEBPS")
        detail = report.to_dict()
        self.assertFalse(detail["ok"])
        self.assertIn("1 picture resource", str(detail))

    def test_a_resource_missing_from_the_archive_fails(self):
        report = self.mod.Report()
        with mock.patch.object(self.mod._config, "merged_md", lambda: self.merged(1)):
            self.mod._check_images(report, [], self.manifest(1), "OEBPS")
        self.assertFalse(report.to_dict()["ok"])

    def test_a_book_without_pictures_passes(self):
        report = self.mod.Report()
        with mock.patch.object(self.mod._config, "merged_md", lambda: self.merged(0)):
            self.mod._check_images(report, [], self.manifest(0), "OEBPS")
        self.assertTrue(report.to_dict()["ok"])


class Archive:
    """The one thing the page check reads an archive for: a named document's bytes."""

    def __init__(self, documents: dict[str, str]) -> None:
        self.documents = documents

    def read(self, name: str) -> bytes:
        return self.documents[name].encode("utf-8")


class PageImageTest(unittest.TestCase):
    """A page must point at the picture the archive actually holds.

    Counting references against resources cannot see this: a reference pandoc could not
    fetch is written into the chapter verbatim, so the chapter shows a path relative to
    its own directory that names nothing in the zip. One resource, one reference, and a
    hole on the page.
    """

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "verify_epub")

    def manifest(self, **extra: str) -> dict:
        out = {
            "ch1": {"href": "text/ch1.xhtml", "media_type": "application/xhtml+xml"},
            "img0": {"href": "media/file0.svg", "media_type": "image/svg+xml"},
        }
        for key, href in extra.items():
            out[key] = {"href": href, "media_type": "application/xhtml+xml"}
        return out

    def check(self, page: str, names: list[str], manifest: dict | None = None) -> tuple[bool, str]:
        report = self.mod.Report()
        self.mod._check_page_images(
            report,
            Archive({"OEBPS/text/ch1.xhtml": page}),
            names,
            manifest if manifest is not None else self.manifest(),
            "OEBPS",
        )
        for name, ok, detail in report.checks:
            if name == "PAGE_IMAGES":
                return ok, detail
        self.fail(f"PAGE_IMAGES missing from {[c[0] for c in report.checks]}")

    def test_a_page_showing_a_packaged_picture_passes(self):
        ok, detail = self.check(
            '<html><body><img src="../media/file0.svg" alt="图 1-1"/></body></html>',
            ["OEBPS/media/file0.svg"],
        )
        self.assertTrue(ok, detail)
        self.assertIn("1 picture(s)", detail)

    def test_a_page_showing_a_picture_the_archive_lacks_fails(self):
        ok, detail = self.check(
            '<html><body><img src="../assets/diagrams/fig-1-2.svg"/></body></html>',
            ["OEBPS/media/file0.svg"],
        )
        self.assertFalse(ok)
        self.assertIn("ch1.xhtml shows ../assets/diagrams/fig-1-2.svg", detail)

    def test_a_picture_in_the_archive_but_not_in_the_manifest_fails(self):
        ok, detail = self.check(
            '<html><body><img src="../media/undeclared.svg"/></body></html>',
            ["OEBPS/media/undeclared.svg"],
        )
        self.assertFalse(ok)
        self.assertIn("undeclared.svg", detail)

    def test_an_inlined_data_uri_is_not_a_file_to_resolve(self):
        ok, detail = self.check(
            '<html><body><img src="data:image/svg+xml;base64,PHN2Zy8+"/></body></html>', []
        )
        self.assertTrue(ok, detail)
        self.assertIn("no picture", detail)

    def test_a_page_that_was_not_packaged_is_left_to_the_manifest_check(self):
        report = self.mod.Report()
        self.mod._check_page_images(report, Archive({}), [], self.manifest(), "OEBPS")
        self.assertTrue(report.to_dict()["ok"], report.to_dict())


if __name__ == "__main__":
    unittest.main()
