#!/usr/bin/env python3
"""Shrink a finished PDF's structure without redrawing anything on the page.

Ghostscript is not the tool for this book: it rebuilds each font's `/ToUnicode` from
the glyph it knows, and one pass put 838 wrong characters into a clean 849-page file
(`render/pdf_split.compress_artifact` records the measurement). What is left is a
compactor that rewrites the object graph, packs the dictionaries into compressed object
streams, re-deflates the content streams and carries every font program through
untouched — qpdf's `--object-streams=generate`, reached here through pikepdf so no
external binary is needed. Measured on this book's deliverable: 9.21 → 8.61 MiB (−6.5%)
in about a second, with the text layer identical character for character.

Two rules make the pass safe to leave on:

  * a rewrite is accepted only when it is smaller *and* has the same page count; a
    "compression" that drops or adds pages is a different document;
  * nothing here re-verifies the text layer. `verify_pdf` reads the delivered file and
    its `TEXT_LAYER` check compares every character against the merged document, so a
    pass that damaged a CMap would be caught by the gate that already exists.

Without the module the pass reports what it found and changes nothing: a silent no-op
reads exactly like a pass that bought nothing.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys

_sys = sys
_sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _log  # noqa: E402

MODULE = "pikepdf"


def available() -> str | None:
    """The compactor's version, or None when this host does not have it."""
    try:
        spec = importlib.util.find_spec(MODULE)
    except (ImportError, ValueError):
        return None
    if spec is None:
        return None
    import pikepdf  # noqa: PLC0415 - only needed once the pass actually runs

    return str(pikepdf.__version__)


def _pages(path: str) -> int:
    from pypdf import PdfReader

    try:
        return len(PdfReader(path).pages)
    except Exception:  # an unreadable rewrite is a rejected rewrite
        return 0


def shrink(pdf_path: str) -> dict:
    """Rewrite the file's structure through qpdf; keep the result only when it is sound.

    Returns what happened, whether or not it applied: the caller prints it, and a book
    whose toolchain lacks the module gets a line saying so instead of silence.
    """
    result = {
        "tool": available(),
        "before": os.path.getsize(pdf_path),
        "after": 0,
        "applied": False,
    }
    log = _log.get_logger("render.pdf_size")
    if not result["tool"]:
        log.info("未安装 %s，跳过程序结构压缩：%s", MODULE, os.path.basename(pdf_path))
        return result
    import pikepdf  # noqa: PLC0415 - only needed once the pass actually runs

    before_pages = _pages(pdf_path)
    tmp = pdf_path + ".size.tmp"
    try:
        with pikepdf.open(pdf_path) as document:
            document.save(
                tmp,
                object_stream_mode=pikepdf.ObjectStreamMode.generate,
                compress_streams=True,
                recompress_flate=True,
                stream_decode_level=pikepdf.StreamDecodeLevel.generalized,
            )
        result["after"] = os.path.getsize(tmp)
        sound = result["after"] < result["before"] and _pages(tmp) == before_pages
        if sound:
            os.replace(tmp, pdf_path)
            result["applied"] = True
        else:
            log.info(
                "结构压缩未采用：%s %d → %d B，页数 %d → %d",
                os.path.basename(pdf_path),
                result["before"],
                result["after"],
                before_pages,
                _pages(tmp),
            )
    except Exception as error:  # reported, not raised: a size pass never fails a build
        log.warning("结构压缩失败：%s（%s）", os.path.basename(pdf_path), error)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Shrink a finished PDF's structure in place.")
    parser.add_argument("pdf", nargs="?", default=None, help="PDF to rewrite (default: the book's)")
    args = parser.parse_args(argv)
    path = args.pdf or _config.merged_pdf()
    if not os.path.exists(path):
        raise _errors.ToolError(f"找不到 PDF：{path}")
    outcome = shrink(path)
    if not outcome["tool"]:
        print(f"{MODULE} 未安装，未做任何改写")
    elif outcome["applied"]:
        change = 100 * (outcome["after"] - outcome["before"]) / outcome["before"]
        print(f"{outcome['before']} → {outcome['after']} B（{change:+.1f}%）")
    else:
        print("未采用改写（更大或页数变了），文件保持原样")
    return 0


if __name__ == "__main__":
    raise SystemExit(_errors.run(main))
