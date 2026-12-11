#!/usr/bin/env python3
"""The print edition: the delivery renderer plus `print_profile`'s typography.

Why this is thin: the print edition and the delivery PDF must agree on the page
box, the column, the code size and the pagination, so both go through
`render.pdf_split`. What a printed page may add — chapter banners, TOC dot leaders —
lives in `render.print_profile`, in `em` and behind `@media print`. Nothing here
sets a scale or a margin: those belong to `lib.layout`, and a second copy of them is
what let the print edition run its text 642pt wide on a 595pt sheet.

Steps (each callable, engine injectable, so tests need no browser):

  build(html_path, pdf_path, engine)   inject the profile, split-render, report
  main(argv, engine)                   CLI: regenerate the HTML, then build
"""

from __future__ import annotations

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import argparse
import contextlib
import datetime
import hashlib
import importlib.util
import json
import os
import subprocess
from typing import Any

from lib import _config, _errors, _fsutil, _stages
from lib import layout as _layout
from render import (
    pdf_font_merge,
    pdf_marker_text,
    pdf_shared_forms,
    pdf_split,
    print_profile,
)

_fsutil.pin_stdout_utf8()

script_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.normpath(os.path.join(script_dir, "..", "..", "..", ".."))
generate_script = os.path.join(script_dir, "to_html.py")


_DEFAULT_LINKER = object()


def reference_metrics(pdf_path: str | None = None) -> dict:
    """Measure the delivery edition: same font, column and text as the print one.

    The print edition is the same markup set the same way, so the delivery PDF is
    the cheapest sample of "how many characters does a line hold with this face" —
    no extra render, and the answer moves when the book's font changes.
    """
    from render import pdf_metrics  # noqa: PLC0415 - only needed for adaptation

    source = pdf_path or _config.merged_pdf()
    if not os.path.exists(source):
        return {}
    return pdf_metrics.measure(source)


CALIBRATION_NAME = "print-calibration.json"
# every layout key, then the three that are not layout keys but move the solve: the
# list comes from `lib/_defaults/layout.json`, so a key added there invalidates the
# recorded answer instead of being solved against stale numbers
CALIBRATION_KEYS = (
    *_layout.KEYS,
    "ascii_max_cols",
    "font_stack_sans",
    "font_stack_mono",
)


def calibration_key() -> str:
    """What the print type depends on: the layout and font configuration.

    Deliberately *not* the manuscript: how many characters a line holds at body size B
    in this column with this face is a property of the layout and the font. Keying the
    solve on content made the printed page count follow whichever chapter happened to
    hold more prose, so a rebuild of the same text could land on a different page count.

    `layout_profile` names the table the other `layout_*` keys fall back to, so a book that
    switches profile moves all of them at once without writing any of them down: leaving
    it out let the print edition keep the type solved for the previous profile while the
    standard edition followed the new one, and no gate sees it (DENSITY and CODE_LEAD are
    ratios). The `rule` token is the cache generation: bump it when the solve changes.
    """
    payload = json.dumps(
        [("rule", "geometry-3")]
        + [(key, str(_config.THRESHOLDS.get(key))) for key in CALIBRATION_KEYS]
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def cached_numbers(key: str) -> dict | None:
    """The solved numbers recorded for this configuration, or None."""
    path = _config.state_path(CALIBRATION_NAME)
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None
    if payload.get("key") != key or not isinstance(payload.get("numbers"), dict):
        return None
    return payload["numbers"]


def store_numbers(key: str, numbers: dict, measured: float) -> None:
    """Record the solve so the next build of this configuration reuses it."""
    path = _config.state_path(CALIBRATION_NAME)
    payload = {
        "key": key,
        "numbers": numbers,
        "measured_chars_per_line": measured,
        "solved": datetime.date.today().isoformat(),
    }
    try:
        _fsutil.ensure_dir(path)
        _fsutil.dump_json(path, payload)
    except (OSError, _errors.ToolError):  # a read-only tree still builds, it just re-solves
        pass


DEFAULT_SAMPLE = "这是一个用于标定字宽的样本句子，包含中文与 English words 以及 code_123。"


def calibration_sample() -> str:
    """The prose the calibration measures: the language's own sample, never the book's.

    A new book has no rendered PDF and no history, and a book with history must not have
    its type decided by which chapter happens to hold more prose. Both get the same
    answer from the same sample.
    """
    try:
        text = str(_config.language().get("calibration_sample") or "")
    except (_errors.ToolError, OSError, KeyError, AttributeError):
        text = ""
    return text or DEFAULT_SAMPLE


def print_families() -> tuple[str, ...]:
    """The faces the printed page may name: the configured stack, minus what cannot embed."""
    from lib import fonts  # noqa: PLC0415 - only needed when calibrating

    configured = _config.THRESHOLDS.get("font_stack_sans")
    candidates = (
        tuple(configured) if isinstance(configured, (list, tuple)) else tuple(fonts.DEFAULT_SANS)
    )
    usable = tuple(name for name in candidates if fonts.is_print_embeddable(name))
    return usable or tuple(candidates)


def geometric_numbers() -> dict | None:
    """Print type solved from geometry: the column, the target cells, and the faces.

    The inputs are all properties of the layout and the font stack — printable width,
    the cells-per-line budget, and the mean advance of the language's sample. No PDF is
    read, so a book that has never been built calibrates the same way as one with a
    hundred builds behind it.
    """
    from lib import fonts  # noqa: PLC0415 - only needed when calibrating

    layout, _problems = _layout.Layout.from_mapping(_config.THRESHOLDS or {})
    advance = fonts.mean_advance_em(print_families(), calibration_sample())
    if not advance:
        return None
    target = float(layout.print_cells)
    body = min(layout.printable_width_px() / (advance * target), float(layout.body_size_px()))
    body_px = max(1, int(round(body)))
    columns = int(float(str(_config.THRESHOLDS.get("ascii_max_cols", 100))))
    lead = 1.0 + float(_layout.print_knob(_config.THRESHOLDS, "layout_print_lead_target"))
    code_target = _layout.print_knob(_config.THRESHOLDS, "layout_print_code_lead_target")
    return print_profile.solve_print_type(
        {"chars_per_line": int(target), "code_px": layout.print_code_px(columns)},
        body_px=body_px,
        chars_per_line=int(target),
        lead_target=lead,
        code_lead_target=None if code_target is None else 1.0 + float(code_target),
    )


def adaptive_numbers(pdf_path: str | None = None, recalibrate: bool = False) -> dict | None:
    """Print type solved from the measurement, or None when there is nothing to read."""
    # geometry first: it answers for a book that has never been rendered, and it cannot
    # be moved by which chapter happens to hold more prose. `--recalibrate` means "do not
    # reuse the recorded answer", not "ignore geometry".
    key = calibration_key()
    if not recalibrate:
        cached = cached_numbers(key)
        if cached:
            return cached
    geometric = geometric_numbers()
    if geometric:
        store_numbers(key, geometric, float(geometric.get("scale") or 0.0))
        return geometric
    # the measurement stays as the fallback for a host whose faces cannot be read
    if not os.path.exists(pdf_path or _config.merged_pdf()):
        return None
    metrics = reference_metrics(pdf_path)
    # solve against running text, not the whole page: a listing's size is set by the
    # column width, so letting it into the average would move the prose type for a
    # reason that has nothing to do with the prose
    chars = metrics.get("prose_chars_per_line") or metrics.get("chars_per_line")
    if not chars:
        return None
    metrics = dict(metrics, chars_per_line=chars)
    layout, _problems = _layout.Layout.from_mapping(_config.THRESHOLDS or {})
    target = float(_layout.print_knob(_config.THRESHOLDS, "layout_print_lead_target"))
    lead_target = 1.0 + target
    # listings keep their own leading: the page is mostly listings, so the value is
    # a print decision of its own rather than a copy of the prose one
    code_target = _layout.print_knob(_config.THRESHOLDS, "layout_print_code_lead_target")
    code_lead_target = None if code_target is None else 1.0 + float(code_target)
    # the code size is width-driven (it must fit the widest listing), so it is passed
    # in rather than derived from the body: shrinking or enlarging it would change the
    # page count without improving legibility
    metrics = dict(metrics)
    metrics["code_px"] = layout.print_code_px(
        int(float(str(_config.THRESHOLDS.get("ascii_max_cols", 100))))
    )
    numbers = print_profile.solve_print_type(
        metrics,
        body_px=layout.body_size_px(),
        chars_per_line=layout.print_chars_per_line,
        lead_target=lead_target,
        code_lead_target=code_lead_target,
    )
    # the solve is kept: same configuration, same numbers, same page count
    store_numbers(key, numbers, float(chars))
    return numbers


def build(
    html_path: str | None = None,
    pdf_path: str | None = None,
    engine: Any = None,
    linker: Any = _DEFAULT_LINKER,
    probe: Any = None,
) -> int:
    """Render the print edition; returns the page count.

    The printed TOC needs its link targets stamped after rendering, exactly as the
    delivery edition does (`pdf_toc_links`), otherwise Chromium's split render
    leaves every TOC entry as a link annotation with no destination.
    """
    source = html_path or _config.merged_html()
    target = pdf_path or _config.merged_print_pdf()
    timer = _stages.Timer()
    html = _fsutil.read_text(source)
    print(
        f"  读取 {os.path.basename(source)}（{os.path.getsize(source) / 1048576:.2f} MB）",
        flush=True,
    )
    print(f"  {print_profile.describe()}")

    numbers = probe() if probe is not None else None
    if numbers:
        print(
            f"  自适应印刷参数：body={numbers['body_px']}px "
            f"lead={numbers['line_height']}/{numbers.get('code_line_height', numbers['line_height'])} "
            f"code={numbers['code_px']}px "
            f"(scale {numbers['scale']})",
            flush=True,
        )
    # A build artefact that nobody delivers belongs in `data/tmp`, not in `dist`:
    # `dist/` holds what ships, and a staging file left behind by a killed build
    # (`SIGKILL` skips the `finally`) reads as one more deliverable to anyone listing
    # the directory. Chromium only needs to read the file, and the injected HTML is
    # self-contained, so its location is free.
    staging = os.path.join(_config.tmp_dir(), f"{_config.MERGED_NAME}-print.html")
    _fsutil.ensure_dir(staging)
    _fsutil.write_text(staging, print_profile.inject(html, numbers))
    timer.step("staging")
    try:
        print("  Chromium 分章渲染中（与标准版同一页框）…", flush=True)
        # the split renderer marks its own phases (browser, parts, merge, weld): this
        # timer stands aside so the two sets of lines add up instead of overlapping
        with timer.paused():
            count = pdf_split.render_html(
                staging,
                target,
                engine=engine,
            )
        if linker is _DEFAULT_LINKER:
            # Availability is asked of the environment, not inferred from an import
            # failing: once anything imported the submodule, the import answers from
            # sys.modules and a plain environment would look equipped.
            if importlib.util.find_spec("playwright") is None:
                # a plain environment has no browser engine; the PDF is still usable,
                # the printed TOC just keeps clickable rectangles without targets
                print("  [WARN] 目录链接未写回（playwright 未安装）", flush=True)
                linker = None
            else:
                from render import pdf_toc_links  # noqa: PLC0415 - playwright only here

                linker = pdf_toc_links.add_links
        if linker is not None:
            print("  印刷目录链接写回 PDF 目标…", flush=True)
            linker(pdf_path=target, html_path=staging)
        timer.step("toc-links")
    finally:
        with contextlib.suppress(OSError):
            os.remove(staging)
    from render import pdf_text_layer  # noqa: PLC0415 - only needed for the text layer

    layer = pdf_text_layer.apply(target, _config.merged_md())
    timer.step("text-layer")
    if layer["mapping"]:
        pairs = "、".join(f"{bad}→{good}" for bad, good in layer["mapping"].items())
        print(f"  文本层修复：{pairs}（{layer['entries']} 条 ToUnicode）")
    if layer["missing_after"]:
        print(f"  [WARN] 文本层缺少字符：{''.join(layer['missing_after'][:12])}")
    # the markers the printed TOC's links were read from are litter in the text layer now;
    # the split renderer left them where the outline needed them and nowhere else
    markers = pdf_marker_text.strip(target)
    pdf_marker_text.log_result(target, markers)
    timer.step("pdf-markers")
    if markers["markers"]:
        print(f"  标记剥离：{markers['markers']} 个（{markers['pages']} 页）")
    if markers["undecodable"]:
        print(f"  [WARN] 标记剥离：{markers['undecodable']} 条文字串字体不可解码")
    # the one compression pass, after the writers whose rewrites would undo it: a patched
    # text layer skips it because ghostscript rebuilds `/ToUnicode` from the glyph and
    # would undo the repair
    pdf_split.compress_artifact(target, bool(layer["entries"]))
    timer.step("compress")
    # the decorations are drawn once per chapter by the renderer; one object each is what
    # the format intends, and this is where the copies become references
    shared = pdf_shared_forms.share(target)
    timer.step("shared-forms")
    if shared["applied"]:
        print(
            f"  装饰共享：Form {shared['forms_before']} → {shared['forms_after']} 个"
            f"（{shared['references']} 处引用改指向），"
            f"对象 {shared['objects_before']} → {shared['objects_after']} 个，"
            f"{shared['before']} → {shared['after']} B",
            flush=True,
        )
    elif not shared["tool"]:
        print("  [WARN] 装饰未共享（pikepdf 未安装）", flush=True)
    # the summaries beside the artifact carry its size and mtime, and this pass rewrote the
    # file after the compression pass re-dated them: the stamps are taken again here,
    # because nothing below writes the artifact and a stamp taken earlier describes bytes
    # that no longer exist
    pdf_font_merge.restamp(target)
    _stages.restamp_part_scales(target)
    print(f"  Rendered: {target}（{count} 页）")
    return count


def main(argv: list[str] | None = None, engine: Any = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--html", help="source HTML (default: merged HTML)")
    parser.add_argument("--pdf", help="target PDF (default: print-grade PDF)")
    parser.add_argument(
        "--skip-html", action="store_true", help="do not regenerate the HTML before printing"
    )
    parser.add_argument(
        "--adaptive",
        action="store_true",
        help="solve the printed type from the delivery PDF (font-aware)",
    )
    parser.add_argument(
        "--recalibrate",
        action="store_true",
        help="solve the printed type again instead of reusing the recorded calibration",
    )
    parser.add_argument(
        "--no-adaptive",
        action="store_true",
        help="keep the screen type even when the config asks for adaptation",
    )
    args = parser.parse_args(argv)

    if not args.skip_html and os.path.exists(generate_script):
        result = subprocess.run(
            [_sys.executable, generate_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=repo_root,
            check=False,
        )
        print(result.stdout)
        if result.returncode != 0:
            print("HTML generation FAILED:", result.stderr, file=_sys.stderr)
            return 1
    wants = args.adaptive or (
        bool(_layout.print_knob(_config.THRESHOLDS, "layout_print_adaptive"))
        and not args.no_adaptive
    )
    probe = (lambda: adaptive_numbers(recalibrate=args.recalibrate)) if wants else None
    try:
        build(args.html, args.pdf, engine, probe=probe)
    except Exception as exc:
        print(f"  print-grade PDF FAILED: {exc}", file=_sys.stderr)
        return 1
    print(f"Print-grade PDF: {args.pdf or _config.merged_print_pdf()}")
    return 0


if __name__ == "__main__":
    _sys.exit(_errors.run(main, _sys.argv[1:]))
