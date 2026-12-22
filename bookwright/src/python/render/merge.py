#!/usr/bin/env python3
"""Rebuild the merged Markdown from chapter files.

Usage:
  python render/merge.py
  python render/merge.py --reader-copy <dest> [--source <manuscript-dir>]

The `--reader-copy` path writes the same reader-facing view as the merged delivery
(plain glyphs, configured diagram form, no internal refresh markers) per manuscript
file, which is the input blind-review packets should copy.
"""

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import glob
import os

from lib import _config, _facts, _fsutil, _mdfigures, figurequality
from lib._mdfigures import apply_diagram_form, strip_internal_markers  # noqa: F401

_fsutil.pin_stdout_utf8()

script_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.normpath(os.path.join(script_dir, "..", "..", "..", ".."))
docs_dir = _config.TOOLCHAIN_ROOT
src_dir = _config.MANUSCRIPT_DIR
dist_dir = _config.DIST_DIR

# Collect front matter (preface, copyright, reading guide)
front_dir = os.path.join(src_dir, "front")
front_matter = (
    sorted(glob.glob(os.path.join(front_dir, "*.md"))) if os.path.isdir(front_dir) else []
)

# Collect back matter (glossary, references, index)
back_dir = os.path.join(src_dir, "back")
back_matter = sorted(glob.glob(os.path.join(back_dir, "*.md"))) if os.path.isdir(back_dir) else []

chapters = front_matter + _config.chapter_files() + back_matter

# Tolerate the appendix file being absent during phased delivery: while U10/U11/
# U12 are mid-flight the file may not exist yet. Drop missing entries with a
# warning so pipeline runs that build only the merged doc still succeed.
existing_chapters = []
for path in chapters:
    if os.path.exists(path):
        existing_chapters.append(path)
    else:
        print(f"  [skip missing] {path}")
chapters = existing_chapters

output = _config.merged_md()

_fsutil.ensure_dir(output)

# The exercise-type markers are emoji, and no embeddable text font carries them:
# Chromium writes those glyphs as Type3 procedures (12 objects in the PDF) and an EPUB
# reader without an emoji font draws a box. The manuscript keeps the emoji — the author
# writes and reviews them in an editor — and the *delivery* copy says the same thing in
# words, so every export agrees and the PDF has no fallback face to draw.
TYPE_MARKS = {"🟢": "【理解】", "🔵": "【分析】", "🟠": "【动手】"}


# Circled digits (①..⑳) are the second glyph class with no embeddable coverage: they
# sit outside the CJK fallback's cmap, so Chromium draws them with its last-resort face
# and writes Type3 procedures (11 more objects). The derived copy says `(1)` instead, in
# the same place the emoji become words, so the manuscript keeps its typography.
CIRCLED = {chr(0x2460 + i): f"({i + 1})" for i in range(20)}


def plain_type_marks(text: str) -> str:
    """Replace the emoji markers and circled digits with text every font has."""
    for emoji, label in TYPE_MARKS.items():
        text = text.replace(emoji, label)
    for circled, plain in CIRCLED.items():
        text = text.replace(circled, plain)
    return text


def reader_view(text: str) -> str:
    """The reader-facing form of one manuscript file: same transforms as the merge."""
    plain = plain_type_marks(text)
    form = figurequality.configured_form()
    shaped, _counts = _mdfigures.apply_diagram_form(plain, form)
    return strip_internal_markers(_facts.fill(_facts.replace_contents(shaped)))


def write_reader_copy(dest: str, source: str | None = None) -> list[str]:
    """Materialize a reader-facing copy of every manuscript Markdown file under ``dest``."""
    src_root = os.path.abspath(source or _config.MANUSCRIPT_DIR)
    dest_root = os.path.abspath(dest)
    written: list[str] = []
    for root, dirs, files in os.walk(src_root):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(".md"):
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, src_root)
            target = os.path.join(dest_root, rel)
            _fsutil.ensure_dir(target)
            _fsutil.write_text(target, reader_view(_fsutil.read_text(path)))
            written.append(rel)
    return written


def _reader_copy_request(argv: list[str]) -> tuple[str, str | None] | None:
    """`--reader-copy DEST [--source DIR]` from a script invocation, or None."""
    if "--reader-copy" not in argv:
        return None
    index = argv.index("--reader-copy")
    dest = argv[index + 1] if index + 1 < len(argv) else ""
    if not dest:
        raise SystemExit("error: --reader-copy needs a destination directory")
    source = None
    if "--source" in argv:
        place = argv.index("--source")
        source = argv[place + 1] if place + 1 < len(argv) else ""
        if not source:
            raise SystemExit("error: --source needs a directory")
    return dest, source


_reader_request = _reader_copy_request(_sys.argv[1:]) if __name__ == "__main__" else None
if _reader_request:
    _dest, _source = _reader_request
    _written = write_reader_copy(_dest, _source)
    print(f"reader copy: {len(_written)} files → {os.path.abspath(_dest)}")
    raise SystemExit(0)

total_lines = 0
parts: list[str] = []
for ch_path in chapters:
    content = plain_type_marks(_fsutil.read_text(ch_path))
    parts.append(content)
    if not content.endswith("\n"):
        parts.append("\n")
    lines = content.count("\n")
    total_lines += lines
    print(f"{ch_path}: {lines} lines")
versions = _config.versions()
_edition = _config.current().edition or "main"
_language = _config.current().language_code
manifest = (
    f"<!-- versions: tool={versions['tool']} source={versions['source']} "
    f"doc={versions['doc']} edition={_edition} language={_language} -->\n\n"
)
# `{{source_version}}` and friends are resolved here, not in the manuscript: the
# source keeps the reference, the artifact carries the value (lib/_facts.py).
# The book decides: which reader its audience uses is a fact about the book, not about
# the tree it sits in (`book.toml [book] diagram_form`, default `ascii`).
_form = figurequality.configured_form()
_merged_text, _figure_counts = _mdfigures.apply_diagram_form("".join(parts), _form)
if _figure_counts["images"]:
    print(
        f"图源形态 [{_form}]：图片 {_figure_counts['images']} 个、"
        f"带 ASCII 回退 {_figure_counts['fallbacks']} 个"
        + (
            f"、无回退 {_figure_counts['without_fallback']} 个（照原样保留）"
            if _figure_counts["without_fallback"]
            else ""
        )
    )
_merged = strip_internal_markers(_facts.fill(_facts.replace_contents(_merged_text)))
_fsutil.write_text(output, manifest + _merged)

print(f"\nTotal: {total_lines} lines written to {output}")
