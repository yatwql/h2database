#!/usr/bin/env python3
"""Artifact stability: did any output move without the content explaining it?

Every artifact is measured the same way twice — a build and the baseline recorded from
the previous accepted build — and a metric that leaves its band is reported. The band is
deliberate: a page count is a *derived* quantity (typography, table shape, calibration),
so a change of a few percent is normal, while the same manuscript landing 60 pages away
is a decision nobody took.

  pages   PDF page count, ±`stability_page_ratio` (default 3%)
  bytes   file size, ±`stability_bytes_ratio` (default 8%)
  chars   text volume, ±`stability_chars_ratio` (default 3%)

Nothing here names a book: the keys are artifact kinds, and the metrics come from
`lib/metrics`, the same measurer the comparison report uses.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys

_sys = sys
_sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _artifacts, _baseline, _config, _errors, metrics  # noqa: E402

BASELINE = "stability.json"
GIT_TIMEOUT = 10
# Pages, bytes, text volume, and — for a PDF — the typography that decides them: a
# page count moves when the body size or the leading moves, and a build that quietly
# loosens both (measured on this book: 738 → 831 pages while the prose went 5.7 → 9.7 pt)
# would otherwise read as "pages changed, nobody knows why".
TRACKED = ("pages", "bytes", "chars", "cjk", "lines", "prose_pt", "pitch")
DEFAULT_RATIOS = {
    "pages": 0.03,
    "bytes": 0.08,
    "chars": 0.03,
    "cjk": 0.03,
    "lines": 0.05,
    "prose_pt": 0.05,
    "pitch": 0.05,
}


def _ratio(metric: str) -> float:
    key = f"stability_{metric}_ratio"
    try:
        return float(_config.THRESHOLDS.get(key, DEFAULT_RATIOS[metric]))
    except (TypeError, ValueError):
        return DEFAULT_RATIOS[metric]


def _pdf_row(path: str) -> dict:
    """Pages, bytes and a sampled character count: reading every page here costs 16s.

    A gate that runs on every check cannot afford the full text extraction a comparison
    report pays for; the sampled density is the same signal at a tenth of the price.
    """
    from lib import pdf_layout  # noqa: PLC0415 - only needed for a PDF artifact
    from pypdf import PdfReader  # noqa: PLC0415 - only needed for a PDF artifact

    pages = len(PdfReader(path).pages)
    layout = pdf_layout.measure(path)
    return {
        "pages": pages,
        "bytes": os.path.getsize(path),
        "chars": int(layout.get("chars_per_page") or 0) * pages,
        "cjk": 0,  # not sampled: the text layer is judged by `verify_pdf`, not here
        "lines": round(float(layout.get("lines_per_page") or 0), 2),
        "prose_pt": round(float(layout.get("prose_body_pt") or 0), 2),
        "pitch": round(float(layout.get("prose_pitch_ratio") or 0), 2),
    }


def _stamp(path: str) -> tuple[int, int] | None:
    """Size and modification time, or None when the file vanished mid-measure.

    A delivery replaces its artifact by rename, so a file can disappear between the
    listing and the two readings taken around it. Answering None keeps that a fact the
    caller can skip on, rather than an exception thrown out of a helper whose only job is
    to report a shape.
    """
    try:
        info = os.stat(path)
    except OSError:
        return None
    return info.st_size, info.st_mtime_ns


def measure(moving: list[str] | None = None) -> dict[str, dict]:
    """Each artifact in dist, keyed by kind, with the metrics this gate tracks.

    An artifact that changes while it is being measured is left out and named in
    `moving`: a half-written PDF reads as a shape that left its band, which is a
    measurement race, not a regression. The push hook builds and checks in parallel, so
    this is the normal way to meet a file that is being written.
    """
    found: dict[str, dict] = {}
    try:
        names = sorted(os.listdir(_config.DIST_DIR))
    except OSError:  # nothing has been built yet: nothing to compare, not a failure
        return found
    for name in names:
        path = os.path.join(_config.DIST_DIR, name)
        extension = os.path.splitext(name)[1].lower()
        if not os.path.isfile(path) or extension not in (".pdf", ".md", ".html", ".epub"):
            continue
        kind = _artifacts.artifact_kind(name, extension.lstrip("."))
        try:
            before = _stamp(path)
            if before is None:
                continue
            if extension == ".pdf":
                row = _pdf_row(path)
            else:
                row = metrics.artifact(path)
                row = {metric: round(float(row.get(metric) or 0), 2) for metric in TRACKED}
            after = _stamp(path)
        except OSError:
            # the artifact a delivery was replacing is gone: there is nothing to measure,
            # and calling that a drift would fail a build for finishing its own write
            continue
        if after is None or after != before:
            if moving is not None:
                moving.append(kind)
            continue
        found[kind] = row
    return found


def baseline_path() -> str:
    return os.path.join(_config.current().baseline_dir(), BASELINE)


def read_baseline() -> dict[str, dict]:
    """The recorded shapes by artifact kind, from either the envelope or the old flat file."""
    try:
        with open(baseline_path(), encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(payload, dict):
        return {}
    recorded = payload.get("artifacts")
    return recorded if isinstance(recorded, dict) else payload


def compare(current: dict[str, dict], recorded: dict[str, dict]) -> list[str]:
    """Artifacts whose metrics left their band, one line each."""
    problems: list[str] = []
    for kind, values in sorted(current.items()):
        before = recorded.get(kind)
        if not before:
            problems.append(
                f'{kind}: 基线里没有这一项，先 --update-baseline --reason "..." 记录一次'
            )
            continue
        moved = []
        for metric in TRACKED:
            # floats: a body size of 9.7 pt or a leading ratio of 1.46 is the reading,
            # and truncating it to an int throws the signal away
            old, new = float(before.get(metric) or 0), float(values.get(metric) or 0)
            # 0 on the current side means "this kind does not measure that metric"
            # (a PDF's cjk comes from the text layer, which `verify_pdf` judges)
            if not old or not new or old == new:
                continue
            change = abs(new - old) / old
            if change > _ratio(metric):
                moved.append(
                    f"{metric} {old:g}→{new:g}（{change:+.1%}，容差 {_ratio(metric):.0%}）"
                )
        if moved:
            problems.append(f"{kind}: " + "；".join(moved))
    return problems


def _git(*args: str) -> str:
    """A read-only git reading, or '' when git or the answer is not there.

    Naming the reviewer and the commit is what makes a re-recording auditable later, but
    it is not the point of the flag: a checkout without git (a shipped copy, a container)
    still records a shape, it just records one without provenance.
    """
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=_config.TOOLCHAIN_ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=GIT_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):  # no git: record without provenance
        return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _reviewed(reason: str) -> dict:
    """Who accepted the new shape, when, on what commit, and why.

    `--update-baseline` is a review decision: a tolerance band that was left is being
    re-drawn, and the next reader of this file has to be able to tell a deliberate
    re-drawing (a batch of figures, a font decision) from a regression someone waved
    through. The reason is the only field that carries that judgement, so it is required
    rather than optional.
    """
    return {
        "by": _git("config", "user.name"),
        "at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": _git("rev-parse", "--short", "HEAD"),
        "reason": reason,
    }


def write_baseline(current: dict[str, dict], reason: str = "") -> str:
    """Record the shapes under the shared envelope, so the baseline inventory can read it."""
    path = baseline_path()
    payload: dict = {"artifacts": current}
    if reason:
        payload["reviewed"] = _reviewed(reason)
    _baseline.save_at(
        path,
        payload,
        gate="stability",
        kind="records",
        keyed_by="artifact-kind",
        note="Artifact shapes (pages/bytes/chars/cjk) of the last accepted build. `chars` and "
        "`cjk` count the rendered text character by character with fenced blocks (figures and "
        "code) included, so a batch of figures moves them and the volume genuinely grows; to "
        "judge whether the prose itself grew, read the prose-only `prose_chars` of the `.md` "
        "measurement instead. A metric that leaves its band is reported; `--update-baseline "
        "--reason ...` accepts a new shape and records why.",
    )
    return path


def reason_problem(update: bool, reason: str) -> str:
    """Why this pair of arguments cannot run, or '' when they can.

    `--reason` has exactly one destination: the `reviewed` block that a re-recording
    writes. Given alone it would print nothing and record nothing, and the person who
    typed it would go on believing the judgement is on file. Missing, a re-recording is
    indistinguishable from a regression someone waved through: the next reader sees only
    a number that moved.
    """
    if reason and not update:
        return (
            "--reason 只能与 --update-baseline 一起用："
            "理由写进重记基线的 reviewed 块，只读比对不写任何东西。"
        )
    if update and not reason:
        return (
            '--update-baseline 需要 --reason "<为什么这次形变是有意的>"：'
            "重记基线是一次评审动作，记录里要写明形变来自哪次内容决定，"
            "否则下一次读基线的人分不清「有意重画」与「放过的退化」。"
        )
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--update-baseline", action="store_true")
    parser.add_argument(
        "--reason",
        default="",
        help="with --update-baseline: why this shape is the accepted one (recorded in the file)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    problem = reason_problem(args.update_baseline, args.reason.strip())
    if problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2

    moving: list[str] = []
    current = measure(moving)
    recorded = read_baseline()
    if moving:
        print(f"注意：{('、'.join(sorted(moving)))} 在测量期间仍在变化，本轮跳过（不是漂移）")
    if args.update_baseline or not recorded:
        # a book that has never recorded a shape has nothing to be judged against: the
        # first run records one, so a new book is never blocked for being new
        path = write_baseline(current, args.reason.strip())
        state = "更新" if recorded else "记录"
        print(f"stability baseline {state} → {path}")
        if args.reason.strip():
            print(f"  理由：{args.reason.strip()}")
        return 0
    problems = compare(current, read_baseline())
    if args.json:
        print(
            json.dumps({"artifacts": current, "problems": problems}, ensure_ascii=False, indent=1)
        )
        return 1 if problems else 0
    if not problems:
        print("✅ 产物指标都在容差内（" + "、".join(sorted(current)) + "）")
        return 0
    print(f"产物漂移 {len(problems)} 处：")
    for line in problems:
        print(f"  - {line}")
    # a band that fails has to say how to accept the new shape: the person meeting it has
    # the numbers and nothing else, and the flag is not guessable from the reading — nor is
    # the reason it now asks for
    print(
        f"  若形变是有意的：{sys.executable} {os.path.abspath(__file__)} "
        '--update-baseline --reason "<这次形变来自哪次内容决定>"'
    )
    return 1


if __name__ == "__main__":
    _sys.exit(_errors.run(main, _sys.argv[1:]))
