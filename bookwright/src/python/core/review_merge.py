#!/usr/bin/env python3
"""Put the model's findings next to the gates' findings for one chapter.

The gates answer "is it there, is it big enough, can it be checked"; the review asks
"does the argument hold". Neither sees the other's verdict, and the difference is what
this tool exists for: a section both sides name is the must-fix list, while a section
only one side names is advice — the gates cannot read a paragraph and the model cannot
count one.

It is read-only toward everything it reads. The line-anchored gates run as child
processes (the audit layer is downstream of this one, and its `--json` output is the
seam, not an import); each of their findings has its line turned into the section that
line sits under; the review's findings are re-verified against the chapter, because a
review may be older than the text it reviewed. `content_depth --json` cuts its `findings`
at 120 rows while `count` keeps the untruncated total, so a short list there is a cut
list, not an empty one.

The result is written to `data/tmp/llm/review/<file>.<chapter>.merged.json` — no
manuscript, no baseline, no gate verdict:

  intersection  a gate and the review name the same section — must fix
  model_only    only the review named it — a semantic judgement, advisory
  script_only   only the gates named it — a counted property, advisory

One report per chapter, keyed on the file and the chapter: a file may hold several H1
chapters, and keying on the file alone made the second merge overwrite the first
chapter's report. When the chapter the review names is not the one the caller picked,
the report says so (`chapter_source`, `requested`) and the summary prints one line: the
review is the narrower statement, because it names what was actually read.

Usage:
  python core/review_merge.py --weakest
  python core/review_merge.py --chapter ch6-3-query-algorithms.md
  python core/review_merge.py --chapter ch6-3-query-algorithms.md --review <path>

Exit codes: 0 the report was written (an empty merge is a valid answer), 1 nothing could
be read (the review file is not a review, or no gate printed JSON and the review held no
finding), 2 usage error (no target, both targets, no such manuscript, no review file).
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _llm_contract, _mdutil, reader

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The gates whose findings carry a line, so a line can become a section. A gate that
# reports only per-file counts has nothing to join on.
GATES = ("claims", "content_depth")
# Strongest first: a section in both lists is the one to fix, the rest is advice.
STATUSES = ("intersection", "model_only", "script_only")

_fsutil.pin_stdout_utf8()


def gate_payload(gate: str) -> dict | None:
    """One gate's `--json` payload, or None when it printed nothing readable.

    The gate runs as a child process rather than being imported: the dependency matrix
    makes audit the layer that judges this one, and a subprocess keeps that direction
    intact while still letting this tool read the same numbers the gate reports.

    Its exit code is deliberately ignored. For these gates a non-zero code means
    "findings", not "broken": the payload decides whether there is something to merge,
    and a gate that crashed is reported as unavailable instead of taking the run down.
    """
    script = os.path.join(PY_ROOT, "audit", f"{gate}.py")
    proc = subprocess.run(
        [sys.executable, script, "--json"], capture_output=True, text=True, check=False
    )
    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


def gate_findings(gate: str, payload: dict, name: str) -> list[dict]:
    """One file's findings from a gate payload, as (line, kind, detail) rows.

    The two gates grew their own report shapes — one keys findings by file, the other
    carries the file in every row — so each shape is read where it is. This is a reader
    of gate output, not a second implementation of a gate.
    """
    found = payload.get("findings")
    if isinstance(found, dict):
        items = [{**item, "file": name} for item in found.get(name) or [] if isinstance(item, dict)]
        detail = "text"
    elif isinstance(found, list):
        items = [item for item in found if isinstance(item, dict)]
        detail = "detail"
    else:
        return []
    return [
        {
            "gate": gate,
            "line": int(item.get("line") or 0),
            "kind": str(item.get("kind") or ""),
            "detail": str(item.get(detail) or ""),
        }
        for item in items
        if item.get("file") == name
    ]


def reviewed_chapter(lines: list[str], chapter: str, review: dict) -> tuple[str, str]:
    """(chapter to merge against, who chose it): the review's own when it names an H1.

    `--chapter` names a file and a file may hold more than one H1, so the caller and the
    review can disagree about which chapter is being merged. The review is the narrower
    statement — it says what was actually read — so its `chapter` wins when the file has
    an H1 by that name; a name no H1 answers is a call to fix, because falling back would
    merge the review against a chapter it never read.

    The second element is `'review'` only when that chapter overrode the requested one: a
    caller that picked the weakest chapter of a file and got a sibling merged was otherwise
    told nothing, and a machine consumer of the report could not tell which chapter the
    counts belong to.
    """
    named = str(review.get("chapter") or "")
    titles = [title for title, _start, _end in reader.chapter_span(lines)]
    if not named:
        return chapter, "requested"
    if named not in titles:
        raise _errors.ToolError(
            f"error: the review names {named!r}, which is not a chapter of this file", 2
        )
    return named, ("review" if named != chapter else "requested")


def chapter_bounds(lines: list[str], chapter: str) -> tuple[int, int]:
    """The 0-based `[start, end)` of the chapter `chapter` names; the whole file if unnamed.

    A file may hold more than one H1 chapter, and the gates report lines against the file:
    the range is what tells this chapter's findings from a sibling's.
    """
    if chapter:
        for title, start, end in reader.chapter_span(lines):
            if title == chapter:
                return start, end
    return 0, len(lines)


def section_titles(lines: list[str], chapter: str) -> list[tuple[int, str]]:
    """(1-based line, title) of every heading inside the chapter, in reading order.

    The chapter heading is in the list on purpose: a gate finding above the first
    subsection belongs to the chapter itself, and a review that read the whole chapter
    names it in its findings.
    """
    start, end = chapter_bounds(lines, chapter)
    return [
        (line + 1, title)
        for line, _level, title in _mdutil.heading_lines(lines)
        if start <= line < end
    ]


def section_for_line(headings: list[tuple[int, str]], line: int) -> str:
    """The last heading at or above a 1-based line, or '' above the first heading."""
    title = ""
    for start, heading in headings:
        if start > line:
            break
        title = heading
    return title


def resolve_section(name: str, titles: list[str]) -> str:
    """The heading a review's `section` names, else the name as written.

    A review writes its section in prose, so it may add a paragraph number or a
    parenthetical to the title: the exact title wins, then the first heading either side
    contains the other. A name no heading answers stays as it is — only the review saw
    that section, which is exactly what `model_only` says.
    """
    wanted = (name or "").strip()
    if not wanted or wanted in titles:
        return wanted
    for title in titles:
        if title and (wanted in title or title in wanted):
            return title
    return wanted


def classify(script_rows: list[dict], model_rows: list[dict], titles: list[str]) -> list[dict]:
    """One row per section either side named, the intersection first.

    The section is the join key: a gate finding carries a line, a review finding carries
    a title, and a line is only comparable to a title once it has been mapped to one. Both
    sides stay in the row (`script`, `model`), so a reader sees what each said without
    opening either source file.
    """
    rows: dict[str, dict] = {}
    for side, items in (("script", script_rows), ("model", model_rows)):
        for item in items:
            row = rows.setdefault(
                item["section"], {"section": item["section"], "script": [], "model": []}
            )
            row[side].append({key: value for key, value in item.items() if key != "section"})
    for row in rows.values():
        if row["script"] and row["model"]:
            row["status"] = STATUSES[0]
        else:
            row["status"] = STATUSES[1] if row["model"] else STATUSES[2]
    order = {title: index for index, title in enumerate(titles)}
    return sorted(
        rows.values(),
        key=lambda row: (STATUSES.index(row["status"]), order.get(row["section"], len(titles))),
    )


def review_dir() -> str:
    """Where review files live: scratch space, never the manuscript."""
    return os.path.join(_config.tmp_dir(), "llm", "review")


def default_review(path: str) -> str:
    """The newest review of this manuscript file, or a usage exit saying there is none.

    A merge report is not a review: picking the newest `*.json` would otherwise feed last
    run's own output back in as the model's findings.
    """
    folder = review_dir()
    stem = os.path.splitext(os.path.basename(path))[0]
    candidates = [
        item
        for item in glob.glob(os.path.join(folder, f"{stem}*.json"))
        if not item.endswith(".merged.json")
    ]
    if not candidates:
        raise _errors.ToolError(
            f"error: no review of {stem} under {_rel(folder)}; run core/review_paragraph.py first",
            2,
        )
    return max(candidates, key=os.path.getmtime)


def merged_path(path: str, chapter: str) -> str:
    """Where the report goes: beside the review, keyed by the file and the chapter.

    A file may hold more than one H1 chapter, so the chapter is in the name: keyed on the
    file alone, merging the second chapter overwrote the first chapter's report and the
    scorecard's advisory counted one of them. A file without an H1 holds one chapter and
    keeps the plain `<file>.merged.json`, which is also the name reports written before the
    chapter was part of it carry — those stay readable.
    """
    stem = os.path.splitext(os.path.basename(path))[0]
    slug = _mdutil.slugify(chapter)
    return os.path.join(
        review_dir(), f"{stem}.{slug}.merged.json" if slug else f"{stem}.merged.json"
    )


def load_review(path: str, name: str) -> dict:
    """The review file, refusing what is not a review of this manuscript.

    A review of another chapter would merge against the wrong text, so the file's own
    `file` field is checked here when it carries one. Its `chapter` field names a chapter
    rather than a file, and which H1s the file holds is only known once the text is read,
    so `merge` adopts it there (`reviewed_chapter`). Every refusal is a usage error: the
    input is named by the caller, and naming the wrong input is a call to fix.
    """
    if not os.path.isfile(path):
        raise _errors.ToolError(f"error: no review file at {path}", 2)
    try:
        payload = json.loads(_fsutil.read_text(path))
    except ValueError as exc:
        raise _errors.ToolError(f"error: {path} is not valid JSON: {exc}", 1) from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("findings"), list):
        raise _errors.ToolError(f"error: {path} is not a review file (no findings list)", 1)
    reviewed = payload.get("file")
    if reviewed and reviewed != name:
        raise _errors.ToolError(f"error: {path} reviews {reviewed}, not {name}", 2)
    return payload


def merge(
    path: str, chapter: str, review: dict, payloads: dict[str, dict | None], review_path: str
) -> dict:
    """The merged view: the merged chapter's gate findings beside the review's, by section.

    The chapter is the review's own when it names one (`reviewed_chapter`): the caller
    only names a file, and a file may hold several chapters. Both names travel in the
    report — the one that was adopted, the one that was requested, and which of the two
    decided — so a disagreement between `--weakest` and the review is readable.
    """
    lines = _fsutil.read_lines(path)
    name = os.path.basename(path)
    requested = chapter
    chapter, source = reviewed_chapter(lines, chapter, review)
    start, end = chapter_bounds(lines, chapter)
    headings = section_titles(lines, chapter)
    script_rows: list[dict] = []
    elsewhere = 0
    for gate in GATES:
        for row in gate_findings(gate, payloads.get(gate) or {}, name):
            if not start < row["line"] <= end:
                elsewhere += 1
                continue
            script_rows.append({**row, "section": section_for_line(headings, row["line"])})
    titles = [title for _line, title in headings]
    kept, dropped = _llm_contract.verify_quotes(review["findings"], "\n".join(lines[start:end]))
    model_rows = [{**item, "section": resolve_section(item["section"], titles)} for item in kept]
    sections = classify(script_rows, model_rows, titles)
    counts = {status: sum(1 for row in sections if row["status"] == status) for status in STATUSES}
    return {
        "file": name,
        "chapter": chapter,
        "requested": requested,
        "chapter_source": source,
        "review": _rel(review_path),
        "counts": counts,
        "sections": sections,
        "dropped": dropped,
        "elsewhere": elsewhere,
        "unavailable": [gate for gate in GATES if payloads.get(gate) is None],
    }


def render(report: dict) -> list[str]:
    """The human summary: the intersection first, then what only one side saw."""
    labels = {
        "intersection": "交集（两边都判，必修）",
        "model_only": "仅评审（语义判断，非门禁）",
        "script_only": "仅脚本（计数属性，非门禁）",
    }
    lines = [f"合并视图：{report['file']} · 《{report['chapter']}》 · 评审 {report['review']}"]
    if report["chapter_source"] == "review":
        lines.append(
            f"  按评审声明的章合并：选章时给出的是《{report['requested']}》，"
            f"评审读的是《{report['chapter']}》，门禁行号按后者切"
        )
    for status in STATUSES:
        rows = [row for row in report["sections"] if row["status"] == status]
        if not rows:
            continue
        lines.append(f"  {labels[status]}：{report['counts'][status]} 节")
        for row in rows:
            lines.append(
                f"    · {row['section'] or '（章首）'}"
                f" · 脚本 {len(row['script'])} 条 · 评审 {len(row['model'])} 条"
            )
    if report["dropped"]:
        lines.append(f"  丢弃 {report['dropped']} 条引用已不在正文里的 finding")
    if report["elsewhere"]:
        lines.append(f"  {report['elsewhere']} 条脚本 finding 属于同一文件的别章，未计入")
    if report["unavailable"]:
        lines.append(f"  未读到 JSON 的判据：{'、'.join(report['unavailable'])}")
    lines.append(f"  写到 {report['output']}")
    lines.append("  只作建议：手稿未改，任何门禁结论与基线未变")
    return lines


def _rel(path: str) -> str:
    """The path relative to the book, or as given when it lives outside it."""
    relative = os.path.relpath(path, _config.TOOLCHAIN_ROOT)
    return path if relative.startswith("..") else relative


def _unusable(machine: bool, message: str) -> int:
    """Report a merge that read nothing: one JSON object for `--json`, else stderr."""
    if machine:
        print(json.dumps({"sections": None, "reason": message}, ensure_ascii=False))
    else:
        print(message, file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--chapter", help="manuscript file name to merge")
    parser.add_argument("--weakest", action="store_true", help="merge the weakest chapter")
    parser.add_argument("--review", help="review file (default: the newest one for the chapter)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    path, chapter = reader.chapter_target(args.chapter, args.weakest)
    name = os.path.basename(path)
    review_path = args.review or default_review(path)
    review = load_review(review_path, name)
    payloads = {gate: gate_payload(gate) for gate in GATES}
    report = merge(path, chapter, review, payloads, review_path)
    written = merged_path(path, report["chapter"])
    report["output"] = _rel(written)
    if not report["sections"] and len(report["unavailable"]) == len(GATES):
        return _unusable(
            args.json, "没有可读的输入：两个判据都没有输出 JSON，评审文件里也没有 finding"
        )
    _fsutil.ensure_dir(written)
    _fsutil.dump_json(written, report)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print("\n".join(render(report)))
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
