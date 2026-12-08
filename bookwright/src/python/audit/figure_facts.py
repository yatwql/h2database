#!/usr/bin/env python3
"""Does a figure still show what its source declares?

A figure is a rendering of declarations that live in the source tree, and every
rendering is lossy in the same way: a column of annotations, a field, a method.
Shape gates cannot see that — they check where the figure sits, not what it says —
so a figure can lose half its source and still pass every check. This one answers
the content question:

    <!-- 源：pkg/Type.java:1234-1290 -->

The tag names the exact line range the figure renders. Every field and method
declared in that range must appear in the figure text, or be listed on an
``省略：`` line inside the same figure (a deliberate omission is a decision someone
made and can be reviewed; a silent one is the defect this gate exists for).

The provenance tag is what makes the check possible, so a figure without one is
reported as untraced rather than silently passed. Which chapters must carry one is the
book's decision, taken one chapter at a time: `book.toml [figures].provenance_required`
names them, and `--require-provenance` fails only for those.

A tag is also a claim that the range has something to do with the drawing, and that is a
second question. `UNRELATED_RANGE` reports two ways it can be false: nothing the range
declares is named by the fence (the range could belong to any figure), and the drawing
spans declared types from two or more files while the tag claims one file's range — a
responsibility map across classes renders no range of the source, and `示意：` is what says
so. A drawing that only *mentions* another type (a signature it prints) is one drawing,
not two. Counts of accepted tags live in `baselines/figure-ranges.json`: a count may fall
and never rise, and the reading is printed either way.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _fsutil, _mdfigures
from lib._lazy import config as _config

TOOLCHAIN = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

DECLARED_CLASS = re.compile(r"\b(?:class|interface|enum|record)\s+([A-Z]\w*)")
# a declaration line ends in one of these after its name
FIELD = re.compile(r"^\s*(?:@\w+\s*)*(?:[\w<>\[\],.?\s]+?)\s+([A-Za-z_]\w*)\s*(?:=|;)")
METHOD = re.compile(r"^\s*(?:@\w+\s*)*(?:[\w<>\[\],.?\s]+?)\s+([A-Za-z_]\w*)\s*\(")
KEYWORDS = {
    "if",
    "for",
    "while",
    "switch",
    "catch",
    "return",
    "new",
    "else",
    "try",
    "synchronized",
    "assert",
    "throw",
    "case",
    "do",
    "super",
    "this",
}


def declarations(lines: list[str]) -> set[str]:
    """Field and method names declared in a range of source lines."""
    names: set[str] = set()
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "*", "/*", "#")):
            continue
        found = DECLARED_CLASS.search(stripped)
        if found:
            names.add(found.group(1))
        for pattern in (METHOD, FIELD):
            m = pattern.match(stripped)
            if m and m.group(1) not in KEYWORDS and not m.group(1).startswith(("0", "1")):
                names.add(m.group(1))
                break
    return names


def figures(text: str, path: str) -> list[dict]:
    """Every captioned figure block in one manuscript file, with its source tag.

    The pairing is `_mdfigures.figure_blocks`, the same one the provenance campaign
    writes into, and the tag is `_mdfigures.provenance_row`: a writer and a gate that
    read different shapes of the same row would report a traced figure as untraced.
    """
    out: list[dict] = []
    for block in _mdfigures.figure_blocks(text.split("\n")):
        declared = _mdfigures.provenance_row(block["body"])
        out.append(
            {
                "figure": block["figure"],
                "path": path,
                "line": block["fence"] + 1,
                "body": "\n".join(block["body"]),
                "rows": block["body"],
                "source": declared[0] if declared else None,
                "range": (declared[1], declared[2]) if declared else None,
            }
        )
    return out


def omissions(body: str) -> str:
    """The text of the figure's 省略 line, which names what it chose to leave out."""
    for line in body.split("\n"):
        if _mdfigures.carries_omission(line):
            return line.strip()[len(_mdfigures.OMISSION_MARK) :].lstrip("：: ").strip()
    return ""


def file_index(roots: list[str]) -> dict[str, list[str]]:
    """Basename -> every file one of the source roots carries under it.

    A tag names a file the way the prose does (`Plan.java:22`), so the gate has to turn
    that name into a path; the walk happens once per run because every untraced figure
    would otherwise repeat it. The same index answers the other half of the question —
    which type a name is and what file declares it (`named_types`) — because two walks of
    one tree are two chances to disagree about it.
    """
    index: dict[str, list[str]] = {}
    for root in roots:
        for folder, _dirs, files in os.walk(root):
            for name in files:
                index.setdefault(name, []).append(os.path.join(folder, name))
    return index


def named_types(
    body: list[str],
    index: dict[str, list[str]],
    suffixes: tuple[str, ...],
    cache: dict[str, str],
) -> dict[str, set[str]]:
    """The declared types a fence names, and the files that declare each one.

    A fence names a type by writing it in one of the shapes `_mdfigures.asserted_names`
    collects — a call, a qualified `Type.member`, a backticked camelCase name — and the
    declaration index says whether the name is a type at all: `Widget` is looked up as
    `Widget.java` in the index, and that file is read for its
    `class`/`interface`/`enum`/`record` line. A name with no such file, or one whose file
    declares something else, is not a declared type: a page label, a column header and an
    example object are not, and counting them would invent a finding. A type that is only
    *mentioned* — `TableFilter[] filters` in a rendered signature — is not one of those
    shapes either, which is the difference between a drawing that spans two types and a
    drawing of one type that cites another.

    `cache` holds file text across figures: one tree, one read.
    """
    out: dict[str, set[str]] = {}
    for found in _mdfigures.asserted_names(body):
        for suffix in suffixes:
            for path in index.get(f"{found}{suffix}") or []:
                text = cache.get(path)
                if text is None:
                    text = cache[path] = _fsutil.read_text(path)
                if any(match.group(1) == found for match in DECLARED_CLASS.finditer(text)):
                    out.setdefault(found, set()).add(path)
    return out


# Why a `源：` row does not speak for the drawing. Two ways, and the words are the report's.
TAG_IS_ANOTHER_FIGURE = "区间里没有一个是图里点到的成员"
TAG_SPANS_TYPES = "画出多个类型，出处声明只能是其中一个文件的一段；跨类型的图请写 示意："


def unrelated_tag(fig: dict, declared: set[str], types: dict[str, set[str]]) -> str:
    """Why the declared range has nothing to do with the drawing, or "" when it has.

    A tag earns its place two ways. The floor: something the range declares must be named
    by the fence, or the range could belong to any other figure. The stronger one, and the
    one this check was added for: a drawing that spans several types from different files
    renders no single file's range, and a tag that picks one of them states a fact about
    one box while reading as a fact about the figure — `示意：` is what says otherwise
    (`_mdfigures.carries_conceptual` writes that claim, and a fence carrying it is not
    judged here at all). A fence naming no declared type cannot be judged this way: silence
    is the honest answer, and a judgement invented from it is not.

    The multi-type reason comes first because it names the fix: a reader who wrote one
    range on a responsibility map needs to hear that the map has no range, not that this
    particular one missed.
    """
    files = {path for paths in types.values() for path in paths}
    if len(files) > 1:
        return TAG_SPANS_TYPES
    if not any(name in fig["body"] for name in declared):
        return TAG_IS_ANOTHER_FIGURE
    return ""


def locate(source: str, roots: list[str], index: dict[str, list[str]]) -> str | None:
    """The file a tag names, or None when the name does not pick exactly one out.

    A path from a source root wins. Failing that, a basename is accepted when exactly one
    file in the roots carries it: the tag is written the way the surrounding prose cites
    the same declaration, and a gate that demanded a package path would be asking the
    writer to resolve the tree instead. Two files with that name is not a guess the gate
    may make — the tag is reported unreadable, not checked against the wrong file.
    """
    for root in roots:
        candidate = os.path.join(root, source)
        if os.path.isfile(candidate):
            return candidate
    found = index.get(os.path.basename(source)) or []
    return found[0] if len(found) == 1 else None


def check(roots: list[str], manuscripts: list[str]) -> dict:
    traced: list[dict] = []
    missing: list[dict] = []
    untraced: list[dict] = []
    unreadable: list[dict] = []
    sketches: list[dict] = []
    unrelated: list[dict] = []
    index = file_index(roots)
    suffixes = tuple(_config.source_suffixes())
    cache: dict[str, str] = {}
    total = 0
    for path in manuscripts:
        for fig in figures(_fsutil.read_text(path), os.path.basename(path)):
            total += 1
            if _mdfigures.conceptual_row(fig["rows"]) is not None:
                sketches.append({"figure": fig["figure"], "path": fig["path"]})
                continue
            if not fig["source"]:
                untraced.append({"figure": fig["figure"], "path": fig["path"], "line": fig["line"]})
                continue
            located = locate(fig["source"], roots, index)
            if not located:
                unreadable.append(
                    {"figure": fig["figure"], "path": fig["path"], "source": fig["source"]}
                )
                continue
            start, end = fig["range"]
            lines = _fsutil.read_text(located).split("\n")[start - 1 : end]
            declared = declarations(lines)
            absent = sorted(
                name
                for name in declared
                if name not in fig["body"] and name not in omissions(fig["body"])
            )
            traced.append({"figure": fig["figure"], "path": fig["path"], "members": len(absent)})
            if absent:
                missing.append(
                    {
                        "figure": fig["figure"],
                        "path": fig["path"],
                        "line": fig["line"],
                        "source": fig["source"],
                        "missing": absent,
                    }
                )
            types = named_types(fig["rows"], index, suffixes, cache)
            reason = unrelated_tag(fig, declared, types)
            if reason:
                unrelated.append(
                    {
                        "kind": "UNRELATED_RANGE",
                        "figure": fig["figure"],
                        "path": fig["path"],
                        "line": fig["line"],
                        "source": fig["source"],
                        "types": sorted(types),
                        "reason": reason,
                    }
                )
    return {
        "figures": total,
        "traced": traced,
        "missing": missing,
        "untraced": untraced,
        "unreadable": unreadable,
        "unrelated": unrelated,
        "sketches": sketches,
    }


# The accepted multi-type tags. A drawing that spans several types has to state that it is
# a sketch (`示意：`), which is a content pass, not a gate run — so the count is what is
# accepted, a chapter at a time, in `baselines/figure-ranges.json` (the shape
# `readability.json` uses). A count may fall and never rise: the only way the acceptance
# shrinks is a reviewed pass lowering the number, and the reading is printed either way, so
# the backlog stays on screen instead of turning into a green light.
RANGE_BASELINE = "figure-ranges"


def range_counts(rows: list[dict]) -> dict[str, int]:
    """Multi-type tags per manuscript file: the key the baseline records."""
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["path"]] = counts.get(row["path"], 0) + 1
    return counts


def accepted_ranges() -> dict[str, int]:
    """The multi-type tags this book has accepted, per manuscript file."""
    files = _baseline.load_raw(RANGE_BASELINE).get("files") or {}
    return {str(name): int(count) for name, count in files.items()}


def accepted_range_figures() -> set[str]:
    """The figures the baseline was written from: what a new one is measured against."""
    return {str(item) for item in _baseline.load_raw(RANGE_BASELINE).get("figures") or []}


def range_rises(counts: dict[str, int], accepted: dict[str, int]) -> list[str]:
    """Files whose multi-type tags exceed what was accepted: a rise fails, a fall passes."""
    return [
        f"{name} {count} 张 > 已接受 {accepted.get(name, 0)} 张"
        for name, count in sorted(counts.items())
        if count > accepted.get(name, 0)
    ]


def required_chapters() -> list[str]:
    """The chapters whose figures must carry a provenance row, as the book lists them.

    The ratchet is per chapter because tagging a manuscript of hundreds of drawings is
    not one edit: each chapter opens its gate when its own figures are filled, and one
    that has not been reached yet cannot fail a run. The list is configuration, so a
    book that has not started says nothing and nothing is required.
    """
    return _config.provenance_required_chapters()


def blame(report: dict, required: list[str]) -> list[dict]:
    """Untraced figures that a configured chapter makes a failure."""
    wanted = set(required)
    return [row for row in report["untraced"] if row["path"] in wanted]


def stale_chapters(required: list[str], manuscripts: list[str]) -> list[str]:
    """Configured chapters that are not manuscripts here: a gate nothing can reach."""
    seen = {os.path.basename(path) for path in manuscripts}
    return sorted(name for name in required if name not in seen)


def report_lines(report: dict, failing: list[dict], stale: list[str]) -> list[str]:
    """The reading a person gets: what the figures are, and every defect by its kind."""
    out = [
        f"图 {report['figures']} 张 · 有出处 {len(report['traced'])} · "
        f"无出处 {len(report['untraced'])}"
    ]
    if report["required"]:
        out.append(f"  出处必填章节：{'、'.join(sorted(report['required']))}")
    for row in report["missing"][:10]:
        out.append(f"  丢内容 {row['path']}:{row['line']} 图 {row['figure']} 缺 {row['missing']}")
    for row in report["unreadable"][:5]:
        out.append(f"  源不可读 {row['path']} 图 {row['figure']}: {row['source']}")
    for row in report["unrelated"][:10]:
        out.append(f"  出处无关 {row['path']}:{row['line']} 图 {row['figure']}: {row['reason']}")
    if report["unrelated"]:
        accepted = report["accepted_ranges"]
        out.append(
            f"  多类型出处 {len(report['unrelated'])} 张"
            f"（已接受 {sum(accepted.values())} 张，分章见 baselines/figure-ranges.json）"
        )
        new = sorted(
            {row["figure"] for row in report["unrelated"]} - set(report["accepted_figures"])
        )
        if new:
            out.append(f"  这轮新出现的多类型出处：{'、'.join(new[:10])}")
        for name in report["range_rises"]:
            out.append(f"  多类型出处超出已接受：{name}")
    for name in stale:
        out.append(f"  配置的章节不在手稿里：{name}")
    counts: dict[str, int] = {}
    for row in failing:
        counts[row["path"]] = counts.get(row["path"], 0) + 1
    for name, count in sorted(counts.items()):
        out.append(f"  未标出处（要求）：{name} {count} 张")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="图的内容是否仍等于它声称的源码声明")
    parser.add_argument("--root", metavar="DIR", help="工具链目录，默认由本文件位置推出")
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--require-provenance",
        action="store_true",
        help="只判 book.toml [figures].provenance_required 列出的章：这些章里没有出处标记的图"
        "算失败；清单为空或没有该表时没有章被判，仍逐图核对已有出处的图",
    )
    args = parser.parse_args(argv)
    root = os.path.abspath(args.root or TOOLCHAIN)
    roots = [
        os.path.abspath(os.path.join(root, entry.get("path") or ""))
        for entry in _config.source_roots()
        if entry.get("path")
    ]

    books = os.path.join(root, "books")
    manuscripts: list[str] = []
    try:
        entries = sorted(os.listdir(books)) if os.path.isdir(books) else []
    except OSError:
        entries = []
    for name in entries:
        folder = os.path.join(books, name, "manuscript")
        if not os.path.isdir(folder):
            continue
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        manuscripts += [os.path.join(folder, f) for f in names if f.endswith(".md")]

    required = required_chapters()
    report = check(roots, manuscripts)
    failing = blame(report, required)
    stale = stale_chapters(required, manuscripts)
    rises = range_rises(range_counts(report["unrelated"]), accepted_ranges())
    failed = bool(report["missing"] or report["unreadable"] or rises or stale)
    if args.require_provenance and failing:
        failed = True
    report.update(
        {
            "required": required,
            "required_untraced": failing,
            "stale_chapters": stale,
            "range_rises": rises,
            "accepted_ranges": accepted_ranges(),
            "accepted_figures": sorted(accepted_range_figures()),
        }
    )
    if args.json:
        print(json.dumps({**report, "ok": not failed}, ensure_ascii=False, indent=2))
    else:
        print("\n".join(report_lines(report, failing, stale)))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
