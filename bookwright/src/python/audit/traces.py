#!/usr/bin/env python3
"""Reject process/history traces in documentation and code comments.

One purpose: the repository may not narrate how it got here. No review rounds,
no "batch N", no dated iteration logs, no completed-work ledgers, no "migrated
from" notes, no account of which attempt worked, what was rolled back, or what the
numbers read before the change. Version history belongs to `changelog.md` and
nowhere else.

Scope is chosen per run, so one gate answers "where do we look?":

  --kind docs   docs/**/*.md, README.md, CLAUDE.md (changelog.md exempt)
  --kind code   every comment line under bookwright/src/, bookwright/scripts/, .githooks/,
                .github/ and the comment blocks of data/templates and data/config — a
                repository narrates itself in shell hooks and YAML too
  --kind all    both scopes (default)

Usage:
  python traces.py                 # both scopes
  python traces.py --kind docs     # documentation only
  python traces.py --kind code --json

Exit codes: 0 clean, 1 traces found, 2 usage error.
"""

from __future__ import annotations

import argparse
import ast
import glob
import io
import json
import os
import re
import sys
import tokenize

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _docfiles, _errors, _fsutil

# Files that legitimately carry history.
EXEMPT_DOCS = ("changelog.md",)

# Documentation patterns: the language of a process log.
DOC_TRACES: tuple[tuple[str, str], ...] = (
    ("review-round", r"第\s*\d+\s*轮|R\d+\s*[-－]\s*\d+|轮次"),
    ("retrospective", r"复盘|回顾会|评审记录|评审发现"),
    ("batch", r"第\s*\d+\s*批|批\s*\d+|batch\s*\d+"),
    ("dated-plan-ref", r"2026-\d{2}-\d{2}-\d{3}"),
    ("ledger", r"已完成清单|遗留问题|未闭环|TODO\s*[（(]历史"),
    ("relative-time", r"本次(?:迭代|改动|提交)|上一轮|本轮|目前已完成"),
    ("phase-label", r"Phase [A-H]\b|第[0-9一二三四五六七八九十]+轮|演进史|里程碑"),
    # What a ledger writes while working and a reader cannot act on: what was tried and
    # did not work, which draft came first, what it became afterwards. A ledger keeps the
    # verdict and today's reading; how many attempts it took is not part of either.
    (
        "trial-narrative",
        r"试过[^。；\n]{0,30}?(?:没用|不行|没成|失败)"
        r"|第一版(?:写法|版本|改写|草稿)"
        r"|初版"
        r"|后来(?:改成|改为|换成)",
    ),
    # A rollback note is history only when it names the state it went back to. Bare
    # 「回退到」 is also how a behaviour branch reads («取不到时才回退到默认值»), and that
    # sentence is today's state rather than a process, so the bare form is not judged:
    # eight live uses in this tree describe fallbacks and none of them is a trace.
    (
        "rollback-narrative",
        r"已回退|退回原写法|退回到?原写法"
        r"|回退到(?:原来|原先|原有|旧写法|旧版本|上一版|先前|此前|当初)",
    ),
    # Two readings belong together only when the sentence says so with the words
    # 改前/改后. A single reading (`long_lines 336 → 41`) is one number and is exactly
    # what a ledger is supposed to keep; the pair is a diff, which the reader cannot use
    # because it describes a state that no longer exists.
    (
        "reading-pair",
        r"改(?:动)?前\s*(?:→|->|—>|⇒)\s*改(?:动)?后"
        r"|改动前[^。\n]{0,25}?改动后",
    ),
    ("task-id", r"(?<![\w-])(?:rf|plan)-\d+"),
)

# A ledger's evidence column is where the process hides: the verdict reads fine, but the
# cell opens with a continuation («顺带…», «接着…») that only means something to a reader
# who saw the step before it. Prose that opens a paragraph with 「另外」 is ordinary
# writing, so this is judged on table cells of the work-tracking files only.
EVIDENCE_CONNECTOR = r"^\s*(?:另外|顺带|随后|接着)"

# Code patterns: comments explaining which round produced the code. The same three
# narrative classes apply, in a comment's register: a comment may not say which attempt
# worked, what it was rolled back from, or what the numbers read before the change. No
# English form is matched: `failed`/`first version` in a comment usually describe what
# the code does with a failure, which is the state the reader needs.
CODE_TRACES: tuple[tuple[str, str], ...] = (
    ("review-round", r"第\s*\d+\s*轮|round\s*\d+|R\d+\s*[-－]\s*\d+"),
    ("retrospective", r"复盘|评审记录|评审发现"),
    ("batch", r"第\s*\d+\s*批|batch\s*\d+"),
    ("relative-time", r"本次(?:迭代|改动|提交)|上一轮|本轮|新加的|临时绕过"),
    ("phase-label", r"Phase [A-H]\b|第[0-9一二三四五六七八九十]+轮"),
    ("migration-note", r"迁移自|由.{0,12}迁移|旧版本时|以前是"),
    (
        "trial-narrative",
        r"试过[^。；\n]{0,30}?(?:没用|不行|没成|失败)"
        r"|第一版(?:写法|版本|改写|草稿)"
        r"|初版"
        r"|后来(?:改成|改为|换成)",
    ),
    (
        "rollback-narrative",
        r"已回退|退回原写法|退回到?原写法"
        r"|回退到(?:原来|原先|原有|旧写法|旧版本|上一版|先前|此前|当初)",
    ),
    (
        "reading-pair",
        r"改(?:动)?前\s*(?:→|->|—>|⇒)\s*改(?:动)?后"
        r"|改动前[^。\n]{0,25}?改动后",
    ),
    ("task-id", r"(?<![\w-])(?:rf|plan)-\d+"),
)

# Files whose job is to track work: they own the ids and may cite them.
ID_OWNERS = ("plan.md", "review-findings.md")


# The live document set: one implementation in `lib/_docfiles`, which both audit
# modules may import; each used to carry a verbatim copy of it.
doc_files = _docfiles.doc_files


def code_patterns() -> tuple[str, ...]:
    """Sources, configuration and launchers; paths come from the config."""
    book_dir = os.path.dirname(_config.CONFIG_PATH)
    return (
        os.path.join(_config.TOOLCHAIN_ROOT, "src", "**", "*.py"),
        os.path.join(_config.TOOLCHAIN_ROOT, "scripts", "*.sh"),
        os.path.join(_config.TOOLCHAIN_ROOT, "scripts", "*.ps1"),
        os.path.join(book_dir, "*.toml"),
        os.path.join(_config.template_dir(), "*.toml"),
        os.path.join(_config.CONFIG_DIR, "*.json"),
    )


def code_files() -> list[str]:
    """Sources and configuration, plus the hooks and CI that govern them."""
    files: list[str] = []
    for pattern in code_patterns():
        files += glob.glob(pattern, recursive=True)
    repo_root = os.path.dirname(_config.TOOLCHAIN_ROOT)
    for pattern in (".githooks/*", ".github/workflows/*"):
        files += glob.glob(os.path.join(repo_root, pattern))
    return sorted(set(files))


def comment_lines(text: str) -> list[tuple[int, str]]:
    """(line number, stripped text) for every comment and docstring line.

    A docstring is prose about the code, and the sentence in it is as permanent as a
    comment: reading only lines that start with `#` or contain a quote character missed
    every docstring body, which is where most of this repository's prose lives. The
    tokenizer answers for comments (a `#` inside a string is not one) and the tree for
    docstrings, the two halves `check_architecture` reads for the same reason.
    """
    out: list[tuple[int, str]] = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        tree = None
    if tree is not None:
        for node in ast.walk(tree):
            if not isinstance(
                node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
            ):
                continue
            body = node.body
            first = body[0] if body else None
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                start = first.lineno
                for offset, line in enumerate(first.value.value.split("\n")):
                    out.append((start + offset, line.strip()))
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                out.append((token.start[0], token.string.strip()))
    except (tokenize.TokenError, IndentationError):
        pass  # a half-written file is a syntax error elsewhere; read what it does have
    return out


def evidence_cell(line: str) -> str | None:
    """The table cell that opens with a process connector, or None.

    Split on the row's own pipes and look only at the cells between them, so a paragraph
    that starts with 「另外」 is not a table cell and stays clean.
    """
    if "|" not in line:
        return None
    for cell in line.split("|")[1:-1]:
        if re.match(EVIDENCE_CONNECTOR, cell):
            return cell.strip()
    return None


def scan_docs() -> list[dict]:
    findings = []
    for path in doc_files():
        if any(path.endswith(name) for name in EXEMPT_DOCS):
            continue
        owner = os.path.basename(path) in ID_OWNERS
        for lineno, line in enumerate(_fsutil.read_lines(path), start=1):
            for kind, pattern in DOC_TRACES:
                if kind == "task-id" and owner:
                    continue
                if re.search(pattern, line):
                    findings.append(_finding(path, lineno, kind, line))
            if owner:
                cell = evidence_cell(line)
                if cell:
                    findings.append(_finding(path, lineno, "evidence-connector", cell))
    return findings


def config_notes(path: str) -> list[tuple[int, str]]:
    """Comment-equivalent lines of a JSON config: the `_note`/`_comment` values."""
    notes: list[tuple[int, str]] = []
    raw = _fsutil.read_lines(path)
    for lineno, line in enumerate(raw, start=1):
        stripped = line.strip()
        if stripped.startswith(('"_note"', '"_comment"')):
            notes.append((lineno, stripped))
    return notes


def scan_code() -> list[dict]:
    findings = []
    for path in code_files():
        if path.endswith(".json"):
            for lineno, line in config_notes(path):
                for kind, pattern in CODE_TRACES:
                    if re.search(pattern, line):
                        findings.append(_finding(path, lineno, kind, line))
            continue
        fixture = os.sep + "test" + os.sep in path
        for lineno, line in comment_lines(_fsutil.read_text(path)):
            for kind, pattern in CODE_TRACES:
                if kind == "task-id" and fixture:
                    continue  # tests cite ids on purpose: they are the fixtures
                if re.search(pattern, line):
                    findings.append(_finding(path, lineno, kind, line))
    return findings


def _finding(path: str, lineno: int, kind: str, text: str) -> dict:
    return {
        "file": os.path.relpath(path, os.path.join(_config.TOOLCHAIN_ROOT, "..")),
        "line": lineno,
        "kind": kind,
        "text": text.strip()[:120],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--kind",
        choices=("docs", "code", "all"),
        default="all",
        help="which scope to scan (default: all)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    findings: list[dict] = []
    if args.kind in ("docs", "all"):
        findings += scan_docs()
    if args.kind in ("code", "all"):
        findings += scan_code()

    if args.json:
        print(
            json.dumps(
                {"kind": args.kind, "count": len(findings), "findings": findings},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not findings else 1

    label = {"docs": "文档", "code": "代码注释", "all": "文档与代码"}[args.kind]
    if not findings:
        print(f"✅ {label}无历史痕迹")
        return 0
    print(f"{label}历史痕迹 {len(findings)} 处：")
    for item in findings[:40]:
        print(f"  {item['file']}:{item['line']}  [{item['kind']}] {item['text']}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
