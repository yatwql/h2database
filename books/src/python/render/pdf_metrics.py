#!/usr/bin/env python3
"""Report the layout metrics of a built PDF, and compare two of them.

Calibrating a layout used to be guesswork ("set a margin, count pages"), which cannot
tell a book that is too dense from one with smaller type. These numbers can, and each
is producer-independent:

  * font size — normalised by the text matrix, because Chromium writes a 0.1 base
    transform plus a 10x restore, so the raw `/Tf` operand is not a point size;
  * line pitch — the distance between consecutive baselines, in points;
  * lines per page and characters per page — geometry and text only;
  * 文本宽度只作参考，不作为判据：文本被切成多段绘制时，宽度只能粗估。

Usage:
    python render/pdf_metrics.py <pdf> [<pdf> ...]
    python render/pdf_metrics.py --compare <reference.pdf> <built.pdf>
"""

from __future__ import annotations

import os
import re
import sys

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

# The measurement itself lives in `lib/pdf_layout`: the comparison report puts the same
# numbers beside the rest of a build, and one rule must not be spelled twice.
from lib import _config, _fsutil, pdf_layout  # noqa: E402

SAMPLE_PAGES = pdf_layout.SAMPLE_PAGES
_sample = pdf_layout.sample
_is_mono_font = pdf_layout.is_mono_font
measure = pdf_layout.measure


def describe(metrics: dict) -> str:
    name = os.path.basename(metrics["path"])
    return (
        f"{name[:34]:34s} {metrics['pages']:5d} 页 {metrics['mb']:6.2f} MB "
        f"| 正文 {metrics['body_pt']:4.1f}pt ({metrics['body_share']}%) "
        f"标题 {metrics['heading_pt']:5.1f}pt | 行距 {metrics['pitch_pt']:4.1f}pt "
        f"每页 {metrics['lines_per_page']:3d} 行 | 宽度 {metrics['text_width_pt']:5.1f}pt "
        f"| {metrics['chars_per_page']:5d} 字符/页"
    )


def compare(reference: dict, built: dict) -> str:
    """Line-per-metric delta, so a calibration run reads as a short list."""
    rows = [
        ("页数", "pages"),
        ("体积 MB", "mb"),
        ("字符/页", "chars_per_page"),
        ("正文字号 pt", "body_pt"),
        ("行距 pt", "pitch_pt"),
        ("每页行数", "lines_per_page"),
    ]
    out = []
    for label, key in rows:
        a, b = reference[key], built[key]
        delta = (b - a) / a * 100 if a else 0.0
        flag = "" if abs(delta) <= 3 else ("  ← 偏" + ("大" if delta > 0 else "小"))
        out.append(f"  {label:12s} {a:8.2f} → {b:8.2f}  ({delta:+.1f}%){flag}")
    return "\n".join(out)


def compare_targets(built: dict, targets: dict[str, float]) -> str:
    """Compare one measurement against numbers, for when there is no reference PDF."""
    out = []
    for key, want in targets.items():
        if key not in built:
            out.append(f"  {key:12s} 未知指标")
            continue
        have = float(built[key])
        delta = (have - want) / want * 100 if want else 0.0
        flag = "" if abs(delta) <= 3 else ("  ← 偏" + ("大" if delta > 0 else "小"))
        out.append(f"  {key:12s} {want:8.2f} → {have:8.2f}  ({delta:+.1f}%){flag}")
    return "\n".join(out)


def parse_targets(spec: str) -> dict[str, float]:
    """`pages=843,chars_per_page=1905` -> {'pages': 843.0, ...}."""
    targets: dict[str, float] = {}
    for part in spec.split(","):
        if not part.strip():
            continue
        key, _, value = part.partition("=")
        targets[key.strip()] = float(value)
    return targets


def write_back(config_path: str, key: str, value: float) -> None:
    """Persist a calibrated value into `[toolchain]` without disturbing the rest."""
    text = _fsutil.read_text(config_path)
    pattern = re.compile(rf'("{re.escape(key)}"\s*:\s*)[-\d.]+')
    if not pattern.search(text):
        raise SystemExit(f"{key} 不在 {config_path} 中")
    _fsutil.write_text(config_path, pattern.sub(rf"\g<1>{value}", text, count=1))


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("-")]
    if "--write-back" in argv:
        index = argv.index("--write-back")
        spec = parse_targets(argv[index + 1])
        knob, value = next(iter(spec.items()))
        config = _config.current().base_policy_path
        write_back(config, knob, value)
        print(f"  {knob} = {value} 已写入 {config}")
        return 0
    if "--target" in argv:
        index = argv.index("--target")
        if index + 1 < len(argv):
            spec = argv[index + 1]
            if spec in args:
                args.remove(spec)  # the target spec is not a file path
    if not args:
        print(__doc__)
        return 2
    if "--target" in argv:
        targets = parse_targets(argv[argv.index("--target") + 1])
        built = measure(args[0])
        print(describe(built))
        print(compare_targets(built, targets))
        return 0
    if "--compare" in argv:
        if len(args) < 2:
            print("--compare 需要两个 PDF")
            return 2
        reference, built = measure(args[0]), measure(args[1])
        print(describe(reference))
        print(describe(built))
        print(compare(reference, built))
        return 0
    for path in args:
        print(describe(measure(path)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
