#!/usr/bin/env python3
"""The comparison command: measure against a snapshot, print it, then save the report.

`make.py compare` dispatches here; measuring and saving live together so the entry point
stays a dispatcher, the same shape `lib/_coverage.py` gives the coverage gate.

The measurement is `audit/compare.py`'s (a reader: it prints and decides nothing), and
the report lands in `[reports].dir` as markdown plus the same measurements as JSON. The
one decision this layer makes is `--side`: a snapshot that carries a single half is
compared on that half, and a side with nothing measurable on either end is refused
rather than reported as a table of zeros.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys

from lib import _fsutil, metrics
from lib._lazy import config as _config

# The directory the steps are launched from (`src/python`), one level above this file's
# own layer: `audit/compare.py` sits beside it, not inside it.
TOOLS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SIDE_TEXT = {"manuscript": "手稿", "artifacts": "产物"}
SIDES = ("both", "manuscript", "artifacts")


class NothingToMeasure(RuntimeError):
    """A side whose snapshot and current book both hold nothing — there is no reading."""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manuscript", metavar="SNAPSHOT")
    parser.add_argument("--artifacts", metavar="SNAPSHOT")
    parser.add_argument(
        "--side",
        choices=SIDES,
        default="both",
        help="只量这一侧（默认两侧都量）",
    )
    parser.add_argument(
        "--report",
        metavar="PATH",
        default="",
        help="报告的 markdown 路径（默认 <reports>/compare-<标签>.md，重跑覆盖同一份）",
    )
    parser.add_argument("--between", nargs=2, metavar=("BEFORE", "AFTER"))
    parser.add_argument(
        "--json", action="store_true", help="machine-readable batch readings (with --between)"
    )
    return parser


def _loader():
    """`audit/compare.py` as a module: the layer that measures, loaded by path."""
    path = os.path.join(TOOLS_DIR, "audit", "compare.py")
    spec = importlib.util.spec_from_file_location("_compare", path)
    if spec is None or spec.loader is None:  # pragma: no cover - readable file
        raise SystemExit(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _between(module, args) -> int:
    """The four readings two snapshots moved, as JSON or as the table rendered from it."""
    if args.json:
        print(json.dumps({"batch": module.batch_report(*args.between)}, ensure_ascii=False, indent=2))
    else:
        print(module.batch_table(*args.between))
    return 0


def _measures(side: dict, kind: str) -> bool:
    """Whether one side of a report has anything to measure at all.

    A manuscript side is readable when it saw at least one file; an artifacts side is
    its own table of measurable files, so an empty table is the whole answer.
    """
    if kind == "manuscript":
        return bool((side.get("manuscript") or {}).get("files"))
    return bool(side.get("artifacts"))


def _measured(module, args) -> tuple[dict, dict, str]:
    """(old, new, label) for the sides this run measures; a side nobody carries refuses."""
    old_manuscript = ""
    if args.side in ("both", "manuscript"):
        old_manuscript = (
            module.snapshot_root(args.manuscript, "manuscript")
            if args.manuscript
            else module._newest("manuscript")
        )
    old_artifacts = ""
    if args.side in ("both", "artifacts"):
        old_artifacts = (
            module.snapshot_root(args.artifacts, "artifacts")
            if args.artifacts
            else module._newest("artifacts")
        )
    old = module.measure_side(old_manuscript, old_artifacts)
    new = module.measure_side(
        _config.MANUSCRIPT_DIR if args.side in ("both", "manuscript") else "",
        _config.DIST_DIR if args.side in ("both", "artifacts") else "",
    )
    if args.side != "both" and not _measures(old, args.side) and not _measures(new, args.side):
        raise NothingToMeasure(
            f"这份快照的{SIDE_TEXT[args.side]}侧没有可比的读数——快照里没有，当前也没有"
        )
    label = args.manuscript or args.artifacts or _snapshot_name(old_manuscript or old_artifacts)
    return old, new, label


def _snapshot_name(root: str) -> str:
    """The snapshot's own name, from the directory that holds the measured half."""
    return os.path.basename(os.path.dirname(root)) if root else ""


def _report_label(label: str) -> str:
    """A snapshot label as a file-name part: a slug layout names one `<book>/<label>`."""
    return label.replace("/", "-").replace(os.sep, "-").strip() or "current"


def _save(target: str, text: str, old: dict, new: dict, label: str) -> int:
    """Write the markdown and its JSON; an unwritable directory is reported, not raised."""
    try:
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    except OSError as exc:
        print(f"\n报告未保存：{exc}", file=sys.stderr)
        return 1
    _fsutil.write_text(target, text)
    metrics.dump(
        {"labels": {"old": label}, "old": old, "new": new}, os.path.splitext(target)[0] + ".json"
    )
    print(f"\n报告已保存：{os.path.relpath(target, _config.TOOLCHAIN_ROOT)}")
    return 0


def compare(extra: list[str] | None = None) -> int:
    """Print the comparison and save it; the exit code says whether the report exists.

    `--between <before> <after>` is the other question: the four readings two snapshots
    moved, which is a batch's acceptance and needs no report file. Otherwise the report
    is written to `--report`, or to one file per label so a re-run replaces it.
    """
    parser = _parser()
    args = parser.parse_args(extra or [])
    if args.between:
        return _between(_loader(), args)
    if args.json:
        parser.error("--json 只与 --between 一起用；报告本身另存 JSON 到 [reports].dir")

    module = _loader()
    try:
        old, new, label = _measured(module, args)
    except NothingToMeasure as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = module.report(old, new, {"old": label})
    print(text)
    folder = _config.current().reports_dir()
    target = os.path.abspath(
        args.report or os.path.join(folder, f"compare-{_report_label(label)}.md")
    )
    return _save(target, text, old, new, label)
