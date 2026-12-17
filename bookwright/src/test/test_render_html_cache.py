#!/usr/bin/env python3
"""Chapter-fragment cache: only changed chapters re-render, bytes never change."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()


class ChunkAndKeyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.cache = _fixture.load_module(self.root, "html_cache")

    def test_chunks_split_at_top_level_headings(self):
        chunks = self.cache.chunk_lines(["# 第1章", "text", "## 1.1", "# 第2章", "more"])
        self.assertEqual([chunk[0] for chunk in chunks], ["# 第1章", "# 第2章"])

    def test_a_heading_inside_a_fence_does_not_split(self):
        chunks = self.cache.chunk_lines(
            ["# 第1章", "```java", "# not a heading", "```", "# 第2章", "text"]
        )
        self.assertEqual(len(chunks), 2)
        self.assertIn("# not a heading", chunks[0])

    def test_an_unclosed_fence_keeps_the_rest_in_one_chunk(self):
        chunks = self.cache.chunk_lines(["# 第1章", "```", "# 第2章", "text"])
        self.assertEqual(len(chunks), 1)

    def test_empty_input_yields_no_chunk(self):
        self.assertEqual(self.cache.chunk_lines([]), [])

    def test_the_key_follows_content_and_renderer(self):
        first = self.cache.key_for(["a"], "v1")
        self.assertNotEqual(first, self.cache.key_for(["b"], "v1"))
        self.assertNotEqual(first, self.cache.key_for(["a"], "v2"))
        self.assertEqual(first, self.cache.key_for(["a"], "v1"))

    def test_store_load_and_prune_round_trip(self):
        self.cache.store("keep", {"html": "<p>x</p>", "fences": 0, "unclosed": False})
        self.cache.store("drop", {"html": "<p>y</p>", "fences": 0, "unclosed": False})
        self.assertEqual(self.cache.load("keep")["html"], "<p>x</p>")
        self.assertEqual(self.cache.prune({"keep"}), 1)
        self.assertIsNone(self.cache.load("drop"))

    def test_a_corrupt_entry_is_a_miss(self):
        self.cache.store("bad", {"html": "x"})
        path = os.path.join(self.cache.cache_root(), "bad.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        self.assertIsNone(self.cache.load("bad"))


class FragmentReuseTest(unittest.TestCase):
    """The renderer reuses fragments and still writes byte-identical HTML."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def build(self, *extra: str) -> str:
        code, out = _fixture.run_inproc(self.root, "render/merge.py")
        self.assertEqual(code, 0, out[-400:])
        code, out = _fixture.run_inproc(self.root, "render/to_html.py", *extra)
        self.assertEqual(code, 0, out[-400:])
        return out

    def html(self) -> bytes:
        path = os.path.join(self.root, "dist", "test-book.html")
        with open(path, "rb") as fh:
            return fh.read()

    def counts(self, out: str) -> tuple[int, int]:
        line = [ln for ln in out.splitlines() if "Chapter fragments" in ln][-1]
        parts = line.split("Chapter fragments: ")[1].split()
        return int(parts[0]), int(parts[3])

    def test_the_second_build_reuses_every_fragment(self):
        first = self.build()
        self.assertEqual(self.counts(first)[0], 0)
        self.assertGreater(self.counts(first)[1], 0)
        cached_bytes = self.html()

        second = self.build()
        self.assertEqual(self.counts(second)[1], 0)
        self.assertEqual(self.html(), cached_bytes)

    def test_full_rebuild_matches_the_cached_output(self):
        self.build()
        cached_bytes = self.html()
        out = self.build("--full")
        self.assertEqual(self.counts(out)[0], 0)
        self.assertEqual(self.html(), cached_bytes)

    def test_one_changed_chapter_renders_one_fragment(self):
        self.build()
        before = self.html()
        path = os.path.join(self.root, "data", "manuscript", "ch2-test.md")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text + "\n新增的一段正文。\n")

        out = self.build()
        self.assertEqual(self.counts(out)[1], 1)
        self.assertGreater(self.counts(out)[0], 0)
        self.assertNotEqual(self.html(), before)

    def test_the_cache_lives_under_the_gitignored_cache_directory(self):
        self.build()
        folder = os.path.join(self.root, "data", "cache", "html-cache")
        entries = [name for name in os.listdir(folder) if name.endswith(".json")]
        self.assertTrue(entries)
        with open(os.path.join(folder, entries[0]), encoding="utf-8") as fh:
            self.assertIn("html", json.load(fh))


class CacheFailureTest(unittest.TestCase):
    """A cache that cannot be read, written or pruned must not fail a render."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.cache = _fixture.load_module(self.root, "html_cache")

    def test_a_definition_without_readable_source_hashes_a_stable_fallback(self):
        self.assertEqual(self.cache.fingerprint(len), self.cache.fingerprint(sorted))
        self.assertRegex(self.cache.fingerprint(len), r"^[0-9a-f]{16}$")

    def test_a_renderer_fingerprint_covers_the_whole_file(self):
        # hashing two named functions left every helper out: a change to the table or
        # list renderer produced new output under an unchanged key
        first = os.path.join(self.tmp.name, "a.py")
        second = os.path.join(self.tmp.name, "b.py")
        with open(first, "w", encoding="utf-8") as handle:
            handle.write("def helper(): return 1\n")
        with open(second, "w", encoding="utf-8") as handle:
            handle.write("def helper(): return 2\n")
        self.assertNotEqual(self.cache.file_digest(first), self.cache.file_digest(second))
        # stability across calls: two reads of one file agree (and look like a digest)
        self.assertEqual(self.cache.file_digest(first), self.cache.file_digest(first))
        self.assertRegex(self.cache.file_digest(first), r"^[0-9a-f]{16}$")

    def test_the_input_fingerprint_covers_a_setting_the_fragment_is_built_from(self):
        # the column strategy comes from `[quality] table_*`, which lives in config, not in
        # the renderer: a key over the file alone served the old fragments
        path = os.path.join(self.tmp.name, "a.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("def helper(): return 1\n")
        quiet = self.cache.input_fingerprint([path], {"table_fixed_from_cols": 0})
        loud = self.cache.input_fingerprint([path], {"table_fixed_from_cols": 5})
        self.assertNotEqual(quiet, loud)
        self.assertEqual(quiet, self.cache.input_fingerprint([path], {"table_fixed_from_cols": 0}))
        self.assertRegex(quiet, r"^[0-9a-f]{16}$")

    def test_a_second_input_file_is_part_of_the_key(self):
        first = os.path.join(self.tmp.name, "a.py")
        second = os.path.join(self.tmp.name, "b.py")
        for path, body in ((first, "one"), (second, "two")):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(body)
        self.assertNotEqual(
            self.cache.input_fingerprint([first], {}), self.cache.input_fingerprint([second], {})
        )

    def test_an_unreadable_entry_reads_as_a_miss(self):
        folder = self.cache.cache_root()
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "deadbeef.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        self.assertIsNone(self.cache.load("deadbeef"))

    def test_a_writable_failure_is_not_fatal(self):
        with mock.patch.object(self.cache.os, "makedirs", side_effect=OSError("ro")):
            self.assertIsNone(self.cache.store("key", {"html": "<p>x</p>"}))
            self.assertIsNone(self.cache.load("key"))

    def test_pruning_survives_an_unreadable_directory(self):
        with mock.patch.object(self.cache.os, "listdir", side_effect=OSError("ro")):
            self.assertEqual(self.cache.prune(set()), 0)

    def test_pruning_an_existing_directory_it_cannot_list_removes_nothing(self):
        folder = self.cache.cache_root()
        os.makedirs(folder, exist_ok=True)
        stale = os.path.join(folder, "stale.json")
        with open(stale, "w", encoding="utf-8") as handle:
            handle.write("{}")
        with mock.patch.object(self.cache.os, "listdir", side_effect=OSError("ro")):
            self.assertEqual(self.cache.prune(set()), 0)
        self.assertTrue(os.path.exists(stale))  # unlisted, so never a candidate

    def test_pruning_survives_a_file_it_cannot_remove(self):
        folder = self.cache.cache_root()
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "stale.json"), "w", encoding="utf-8") as handle:
            handle.write("{}")
        with mock.patch.object(self.cache.os, "remove", side_effect=OSError("ro")):
            self.assertEqual(self.cache.prune(set()), 0)

    def test_a_missing_renderer_file_hashes_a_stable_constant(self):
        fallback = hashlib.sha256(b"v1").hexdigest()[:16]
        self.assertEqual(self.cache.file_digest(os.path.join(self.tmp.name, "gone.py")), fallback)

    def test_the_asset_digest_moves_the_fragment_key(self):
        plain = self.cache.key_for(["x\n"], "renderer")
        with_assets = self.cache.key_for(["x\n"], "renderer", "abc123")
        self.assertNotEqual(plain, with_assets)


class TableKnobCacheTest(unittest.TestCase):
    """The table knobs are an input of every fragment, so editing them must miss the cache."""

    TABLE = "\n| 列一 | 列二 | 列三 |\n| --- | --- | --- |\n| a | b | c |\n| d | e | f |\n"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        chapter = os.path.join(self.root, "data", "manuscript", "ch2-test.md")
        with open(chapter, encoding="utf-8") as handle:
            text = handle.read()
        with open(chapter, "w", encoding="utf-8") as handle:
            handle.write(text + self.TABLE)

    def build(self) -> str:
        """Run the renderer in its own process, the way a build reads the book's config."""
        out = ""
        for script in ("render/merge.py", "render/to_html.py"):
            done = _fixture.run(self.root, script)
            self.assertEqual(done.returncode, 0, done.stdout[-400:] + done.stderr[-400:])
            out = done.stdout
        return out

    def html(self) -> str:
        path = os.path.join(self.root, "dist", "test-book.html")
        with open(path, encoding="utf-8") as handle:
            return handle.read()

    def set_threshold(self, value: int) -> None:
        """Declare the column threshold in the fixture book, the way a book would."""
        path = os.path.join(self.root, "data", "config", "style.json")
        with open(path, encoding="utf-8") as handle:
            style = json.load(handle)
        style["quality"]["table_fixed_from_cols"] = value
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(style, handle, ensure_ascii=False, indent=2)

    def rendered(self, out: str) -> int:
        line = [ln for ln in out.splitlines() if "Chapter fragments" in ln][-1]
        return int(line.split("/ ")[1].split()[0])

    def test_declaring_the_threshold_re_renders_and_the_fragments_carry_colgroups(self):
        self.build()
        self.assertNotIn("<colgroup>", self.html())

        self.set_threshold(2)
        out = self.build()

        # served from the cache, the old HTML would come back without a single colgroup
        self.assertGreater(self.rendered(out), 0)
        self.assertIn("<colgroup>", self.html())

    def test_a_chunk_with_many_listings_fits_them_in_their_own_list(self):
        """The fit tag is written into the chunk's own list, not the page's.

        `render_body` builds one list per chunk while the module keeps another for the
        assembled page; writing a chunk index into the page list raised IndexError as
        soon as a chunk opened more listings than the page had accumulated, and the
        delivery build stopped. Three wide listings in one chunk pin it.
        """
        # the fixture book asks for per-block fitting, then `to_html` renders the merged
        # page at import, so the merged file comes first
        base = os.path.join(self.root, "data", "config", "base.json")
        with open(base, encoding="utf-8") as handle:
            policy = json.load(handle)
        policy.setdefault("toolchain", {})["layout_print_fit_blocks"] = 1
        with open(base, "w", encoding="utf-8") as handle:
            json.dump(policy, handle, ensure_ascii=False, indent=2)
        config = _fixture.load_module(self.root, "_config")
        merged = config.merged_md()
        os.makedirs(os.path.dirname(merged), exist_ok=True)
        with open(merged, "w", encoding="utf-8") as handle:
            handle.write("# 试书\n\n正文。\n")
        to_html = _fixture.load_module(self.root, "to_html")
        wide = "┌" + "─" * 96 + "┐"
        chunk = []
        for _ in range(3):
            chunk += ["```text", wide, "```", ""]
        html, _fences, _unclosed = to_html.render_body(chunk)
        self.assertEqual(html.count("data-print-fit"), 3)

    def test_editing_the_markdown_helper_invalidates_every_fragment(self):
        """`_mdutil` builds the heading ids, the slugs and the table cells of a fragment.

        The key is taken over the sources a fragment is built from, so this case reads the
        list the renderer actually passes and shows that an edited copy of that file is a
        different key: served from the cache, the old HTML would come back unchanged.
        """
        cache = _fixture.load_module(self.root, "html_cache")
        seen: dict = {}
        real = cache.input_fingerprint

        def capture(paths, settings):
            seen["paths"] = list(paths)
            seen["settings"] = dict(settings)
            return real(paths, settings)

        # the in-process run switches books and drops every module that caches one; this
        # module is already bound to this book, and dropping it would hide the patch
        stale = _fixture.stale_modules()

        def stale_without_the_cache() -> tuple[str, ...]:
            return tuple(name for name in stale if name != "html_cache")

        with (
            mock.patch.object(cache, "input_fingerprint", side_effect=capture),
            mock.patch.object(_fixture, "stale_modules", side_effect=stale_without_the_cache),
        ):
            for script in ("render/merge.py", "render/to_html.py"):
                code, out = _fixture.run_inproc(self.root, script)
                self.assertEqual(code, 0, out[-400:])

        helper = next(path for path in seen["paths"] if os.path.basename(path) == "_mdutil.py")
        edited = os.path.join(self.tmp.name, "_mdutil.py")
        with open(helper, "rb") as handle:
            source = handle.read()
        with open(edited, "wb") as handle:
            handle.write(source + b"\n# a heading id spelled differently\n")

        self.assertNotEqual(
            cache.input_fingerprint(seen["paths"], seen["settings"]),
            cache.input_fingerprint(
                [edited if path == helper else path for path in seen["paths"]],
                seen["settings"],
            ),
        )

    def test_the_new_fragment_replaces_the_cached_one_rather_than_sitting_beside_it(self):
        self.build()
        folder = os.path.join(self.root, "data", "cache", "html-cache")
        before = len([name for name in os.listdir(folder) if name.endswith(".json")])

        self.set_threshold(2)
        self.build()

        after = len([name for name in os.listdir(folder) if name.endswith(".json")])
        self.assertEqual(after, before)  # pruned: one live key per chapter, not two


if __name__ == "__main__":
    unittest.main()
