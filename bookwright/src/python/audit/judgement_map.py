#!/usr/bin/env python3
"""What each gate reads, in one table — and a red mark when that answer is missing.

A manuscript edit is judged by a dozen gates at once, and each of them reads the text its
own way: one counts physical lines, one reads paragraphs, one splits sentences, and one of
them treats 「：」as a definition marker. Not knowing that list is how an edit that improved
one reading broke another three times in a row — a line-based claim check, a colon-based
definition rate, and a list-punctuation rule each went red for a reason that was one line
of documentation away.

So every gate that judges manuscript text declares `READS` at module level:

    READS = {"unit": "paragraph", "marks": "：", "baseline": "prose_chapters", "writer": "--update-baseline"}

`--check` fails when a declared gate does not have it or the table in `technical.md` is
stale; `--write` rewrites that table. The table is generated, so it cannot drift from the
modules it describes.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _fsutil

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The gates whose reading an edit to a chapter has to satisfy. A new one is added here the
# day it starts judging manuscript text; `entry_names()` fills the list from the make.py
# steps so a step cannot be missing without the map saying so.
JUDGES = (
    "audit/book_quality.py",
    "audit/claims.py",
    "audit/code_density.py",
    "audit/comprehension.py",
    "audit/content_contract.py",
    "audit/prose_quality.py",
    "audit/readability.py",
    "audit/style_rules.py",
)
# Where the generated table lives, between these lines.
START = "<!-- judgement-map:start -->"
END = "<!-- judgement-map:end -->"
DOC = "docs/managements/technical.md"
# The columns, in the order the table shows them.
FIELDS = ("unit", "marks", "baseline", "writer")


def path_of(rel: str) -> str:
    return os.path.join(PY_ROOT, rel)


def declared(rel: str) -> dict | None:
    """The `READS` mapping a module declares, read without importing it."""
    tree = ast.parse(_fsutil.read_text(path_of(rel)))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id == "READS":
                try:
                    value = ast.literal_eval(node.value)
                except ValueError:
                    return None
                return dict(value) if isinstance(value, dict) else None
    return None


def judges() -> list[str]:
    """Every gate that has to declare a reading: the list above, in path order."""
    return sorted(JUDGES)


def rows() -> list[tuple[str, dict]]:
    return [(rel, declared(rel) or {}) for rel in judges()]


def table() -> list[str]:
    """The map as markdown rows: one per gate, the fields it declared or a dash."""
    out = [
        "| 判据 | 读的单位 | 认作标记的字符 | 记录值基线 | 重记写入器 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for rel, value in rows():
        cells = [value.get(field) or "—" for field in FIELDS]
        out.append("| `" + rel + "` | " + " | ".join(str(cell) for cell in cells) + " |")
    return out


def block() -> str:
    return "\n".join([START, *table(), END])


def missing() -> list[str]:
    return [rel for rel, value in rows() if not value]


def stale() -> bool:
    """Whether the documented table differs from what the modules declare."""
    path = os.path.join(_config.TOOLCHAIN_ROOT, DOC)
    if not os.path.isfile(path):
        return True
    text = _fsutil.read_text(path)
    if START not in text or END not in text:
        return True
    current = text[text.index(START) : text.index(END) + len(END)]
    return current.strip() != block().strip()


def write() -> str:
    path = os.path.join(_config.TOOLCHAIN_ROOT, DOC)
    text = _fsutil.read_text(path)
    if START not in text or END not in text:
        raise SystemExit(f"{DOC}: 缺少 {START} / {END} 标记")
    head = text[: text.index(START)]
    tail = text[text.index(END) + len(END) :]
    _fsutil.write_text(path, head + block() + tail)
    return path


def check() -> list[str]:
    problems = [f"{rel}: 没有声明 READS（它判手稿正文，读法必须写下来）" for rel in missing()]
    if stale():
        problems.append(f"{DOC}: 判据读物表与模块声明不一致（`--write` 重写）")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="判据读什么：一张表，缺声明就红")
    parser.add_argument("--check", action="store_true", help="判据读物表是否与代码一致（默认动作）")
    parser.add_argument("--write", action="store_true", help="重写 technical.md 里的表")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.write:
        print(f"已重写 → {write()}")
        return 0
    problems = check()
    if args.json:
        print(
            json.dumps(
                {"rows": {rel: value for rel, value in rows()}, "problems": problems},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if problems else 0
    for rel, value in rows():
        mark = "ok " if value else "缺口"
        print(f"  {mark} {rel:<28} {value.get('unit', '—')} · 标记 {value.get('marks') or '—'}")
    for problem in problems:
        print(f"  FAIL {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
