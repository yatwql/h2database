#!/usr/bin/env python3
"""Reading-side validation of the delivered EPUB: what epubcheck says about it.

The structural gate (`render/verify_epub.py`) reads the container: mimetype first,
manifest and spine resolve, navigation targets exist. None of that says a reader can
follow the book — the targets can all exist and still point at the wrong place. That
is the question epubcheck answers: it parses the package, both navigation documents
and every content document against the specification and reports severity-graded
messages.

Two halves, one file:

  record(epub_path)   run the tool after the EPUB is written; summarise it into
                      `dist/epubcheck.json` (message count, severity counts, the first
                      messages, and the identity of the file it describes)
  judge(path)         the gate: read that summary, fail on `error` messages only

A summary speaks for one file. `record()` deletes the previous delivery's summary
before it starts, so a run that cannot produce one leaves none standing, and the one it
writes carries the EPUB's `mtime`+`size`. `judge()` compares that with the EPUB in hand:
a summary describing another file — an older delivery's reading — is not evidence about
this one, and says so instead of passing.

A missing tool is reported, not fatal, the same rule `pikepdf` and `playwright` follow:
an optional tool's absence must not stop a delivery. No summary then exists, and the
gate skips.

Where the tool is looked for: `EPUBCHECK_JAR` (a jar path, run with `java` from PATH)
first, then an `epubcheck` executable on PATH.

Usage:
    python epubcheck.py                 # judge dist/epubcheck.json
    python epubcheck.py --record        # run the tool on the delivered EPUB
    python epubcheck.py --json          # machine-readable verdict

Exit codes: 0 pass or skip, 1 the summary reports errors, 2 usage error.
"""

from __future__ import annotations

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import argparse
import contextlib
import datetime
import json
import os
import shutil
import subprocess
import sys

from lib import _config, _errors, _fsutil

SUMMARY_NAME = "epubcheck.json"
REPORT_NAME = "epubcheck-report.json"
FIRST_MESSAGES = 20
"""How many messages the summary keeps verbatim; the rest stay in the counts."""
TOOL_TIMEOUT_SECONDS = 600
"""epubcheck reads the whole container; a bound keeps a wedged JVM from hanging a build."""


NO_READING = "没有 epubcheck 读数（工具未安装或本次交付未产出）"
UNKNOWN_FILE = "epubcheck 读数没有记下它描述的是哪份 EPUB，无法确认属于本次交付"


def summary_path() -> str:
    """`dist/epubcheck.json` for the delivery tree in use (a preview gets its own)."""
    return _config.dist(SUMMARY_NAME)


def identity(path: str) -> dict[str, int] | None:
    """What tells two EPUBS apart without reading them: mtime and size.

    None when the file is not there — a summary that names no file cannot be matched
    against one, which is the same answer as a mismatch.
    """
    try:
        stat = _os.stat(path)
    except OSError:
        return None
    return {"mtime": int(stat.st_mtime), "size": stat.st_size}


def clear_summary() -> None:
    """Drop the previous delivery's summary; it describes an EPUB that is gone.

    Called first by `record()`: every path that cannot write a new summary (no tool, a
    failed run, an unreadable report) must leave no summary behind, or the delivery that
    follows inherits a reading of a file nobody delivered.
    """
    with contextlib.suppress(OSError):
        _os.remove(summary_path())


def command() -> list[str] | None:
    """How to run epubcheck on this host, or None when it is not installed."""
    jar = os.environ.get("EPUBCHECK_JAR", "").strip()
    if jar and os.path.isfile(jar):
        java = shutil.which("java")
        if java:
            return [java, "-jar", jar]
    exe = shutil.which("epubcheck")
    return [exe] if exe else None


def run_tool(cmd: list[str], epub_path: str, report_path: str) -> None:
    """Ask the tool for its JSON report; `report_path` is what the caller reads."""
    subprocess.run(
        [*cmd, "--json", report_path, epub_path],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=TOOL_TIMEOUT_SECONDS,
    )


def summarise(payload: dict, limit: int = FIRST_MESSAGES) -> dict:
    """Count the messages by severity and keep the first `limit` of them."""
    messages = payload.get("messages") if isinstance(payload, dict) else None
    counts = {"fatal": 0, "error": 0, "warning": 0, "info": 0, "usage": 0}
    first: list[dict] = []
    for message in messages or []:
        severity = str(message.get("severity") or "").lower()
        counts[severity] = counts.get(severity, 0) + 1
        if len(first) < limit:
            first.append(
                {
                    "severity": severity,
                    "id": str(message.get("ID") or ""),
                    "message": str(message.get("message") or "")[:200],
                }
            )
    return {"messages": len(messages or []), "severity": counts, "first": first}


def record(epub_path: str, runner=None) -> dict | None:
    """Run epubcheck and write the summary; None when this host cannot.

    `runner` is the invocation seam (`run_tool` by default), so the record path can be
    proven without a jar: the test hands in something that writes the report the tool
    would have written.
    """
    clear_summary()
    cmd = command()
    if not cmd:
        print(
            f"[skip] epubcheck 未安装（{os.path.basename(epub_path)} 未做阅读侧校验）", flush=True
        )
        return None
    report_path = os.path.join(_config.tmp_dir(), REPORT_NAME)
    invoke = runner or run_tool
    try:
        _fsutil.ensure_dir(report_path)
        invoke(cmd, epub_path, report_path)
        with open(report_path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError, subprocess.SubprocessError, _errors.ToolError) as exc:
        # the tool ran but said nothing a reader can use: reported, never fatal
        print(f"[skip] epubcheck 未产出可读报告：{exc}", flush=True)
        return None
    finally:
        with contextlib.suppress(OSError):
            os.remove(report_path)
    summary = {
        "checked": datetime.datetime.now().isoformat(timespec="seconds"),
        "file": os.path.basename(epub_path),
        "epub": identity(epub_path),
        "tool": " ".join(cmd),
        **summarise(payload),
    }
    path = summary_path()
    try:
        _fsutil.dump_json(path, summary)
    except _errors.ToolError as exc:
        print(f"[skip] epubcheck 读数未写入 {path}：{exc}", flush=True)
        return None
    errors = summary["severity"]["error"] + summary["severity"]["fatal"]
    print(
        f"  epubcheck: {summary['messages']} 条消息（error {errors}）→ "
        f"{os.path.relpath(path, _config.TOOLCHAIN_ROOT)}",
        flush=True,
    )
    return summary


def described_path(path: str, payload: dict) -> str:
    """The file a summary claims to describe: the name it recorded, beside the summary.

    A summary sits in the delivery tree next to the EPUB it is about, so its own `file`
    field is the answer — following the name rather than assuming today's merged name
    also keeps a renamed book honest: the described file either is there or it is not.
    """
    name = os.path.basename(str(payload.get("file") or ""))
    return os.path.join(os.path.dirname(path), name) if name else _config.merged_epub()


def stale_reason(path: str, payload: dict) -> str | None:
    """Why this summary is not a reading of the EPUB it sits beside, or None when it is.

    The two skips are told apart on purpose: a summary without an identity was written
    by a version of the tool that did not record one, while a mismatched identity says
    another delivery's reading is standing where this one's should be.
    """
    described = payload.get("epub")
    if not isinstance(described, dict) or not described:
        return UNKNOWN_FILE
    beside = described_path(path, payload)
    current = identity(beside)
    if described == current:
        return None
    now = f"{current.get('size')} B" if current else "文件已不在"
    return (
        f"epubcheck 读数描述的是另一份 EPUB（{payload.get('checked', '?')} 记录的 "
        f"{os.path.basename(beside)} {described.get('size')} B，当前 {now}），按没有读数跳过"
    )


def judge(path: str) -> tuple[bool, str]:
    """(may this edition be delivered, what to say about it).

    A missing or unreadable summary is a skip: the tool is optional, and the delivery
    says so itself when it could not run. So is a summary that describes a different
    EPUB — the two skips read differently, because "never ran" and "ran on another
    file" are different facts about this delivery. Only reported errors fail — a
    warning about a vendor-specific CSS property is not a reading defect.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return True, NO_READING
    if not isinstance(payload, dict):
        # a summary that is valid JSON but not an object is a reading we cannot use;
        # crashing the step on it would turn "unreadable" into "the delivery is broken"
        return True, NO_READING
    stale = stale_reason(path, payload)
    if stale:
        return True, stale
    severity = payload.get("severity") or {}
    errors = int(severity.get("error") or 0) + int(severity.get("fatal") or 0)
    if not errors:
        return True, f"{payload.get('messages', 0)} 条消息，没有 error"
    first = next(
        (
            message
            for message in payload.get("first") or []
            if str(message.get("severity")) in ("error", "fatal")
        ),
        {},
    )
    return (
        False,
        f"{errors} 条 error；首条：{first.get('id', '')} {first.get('message', '')}".strip(),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--record", action="store_true", help="run epubcheck on the delivered EPUB and record"
    )
    parser.add_argument("--json", action="store_true", help="machine-readable verdict")
    args = parser.parse_args(argv)

    if args.record:
        record(_config.merged_epub())
        return 0
    ok, detail = judge(summary_path())
    if args.json:
        print(json.dumps({"ok": ok, "detail": detail}, ensure_ascii=False, indent=2))
        return 0 if ok else 1
    if ok:
        print(f"✅ EPUB 阅读侧校验通过（{detail}）")
        return 0
    print(f"EPUB 阅读侧校验未通过：{detail}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
