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
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _fsutil, _mdfigures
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
    would otherwise repeat it.
    """
    index: dict[str, list[str]] = {}
    for root in roots:
        for folder, _dirs, files in os.walk(root):
            for name in files:
                index.setdefault(name, []).append(os.path.join(folder, name))
    return index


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
    index = file_index(roots)
    total = 0
    for path in manuscripts:
        for fig in figures(_fsutil.read_text(path), os.path.basename(path)):
            total += 1
            if _mdfigures.conceptual_row(fig["body"]) is not None:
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
            absent = sorted(
                name
                for name in declarations(lines)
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
    return {
        "figures": total,
        "traced": traced,
        "missing": missing,
        "untraced": untraced,
        "unreadable": unreadable,
        "sketches": sketches,
    }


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
    failed = bool(report["missing"] or report["unreadable"] or stale)
    if args.require_provenance and failing:
        failed = True
    report.update({"required": required, "required_untraced": failing, "stale_chapters": stale})
    if args.json:
        print(json.dumps({**report, "ok": not failed}, ensure_ascii=False, indent=2))
    else:
        print(
            f"图 {report['figures']} 张 · 有出处 {len(report['traced'])} · 无出处 {len(report['untraced'])}"
        )
        if required:
            print(f"  出处必填章节：{'、'.join(sorted(required))}")
        for row in report["missing"][:10]:
            print(f"  丢内容 {row['path']}:{row['line']} 图 {row['figure']} 缺 {row['missing']}")
        for row in report["unreadable"][:5]:
            print(f"  源不可读 {row['path']} 图 {row['figure']}: {row['source']}")
        for name in stale:
            print(f"  配置的章节不在手稿里：{name}")
        if failing:
            counts: dict[str, int] = {}
            for row in failing:
                counts[row["path"]] = counts.get(row["path"], 0) + 1
            for name, count in sorted(counts.items()):
                print(f"  未标出处（要求）：{name} {count} 张")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
