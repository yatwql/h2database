#!/usr/bin/env python3
"""
Index builder: scans the book's chapter files for index entries.

Scans all chapter files and extracts:
1. H3/H4 headings as potential index entries
2. Bold terms and source file references
3. Maps each entry to its chapter and section

Outputs a draft index.md that can be edited and refined.

Flags:
  --coverage          Show per-chapter entry density report from chapter files.
  --hierarchy-check   Audit the existing index.md for main/sub-entry depth and
                      report counts (main, sub, see-also). Exits 1 when the
                      counts fall below the book's configured minimums
                      (`index_main_min`, `index_sub_min`, `index_see_also_min`,
                      `index_total_min`).
"""

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import os
import re
import sys

from lib import _config, _errors, _fsutil

_fsutil.pin_stdout_utf8()


def chapter_files() -> list[str]:
    """Chapter files of the book being indexed, read when the build runs.

    Membership and order come from `book.toml [chapters].files`, not from a filename
    pattern: an index entry belongs to a chapter the book declared, not to one whose name
    happens to start with `ch`.
    """
    return _config.chapter_files(include_cover=False)


# Check for --coverage flag
show_coverage = "--coverage" in sys.argv
hierarchy_check = "--hierarchy-check" in sys.argv

# ---- Hierarchy check mode: inspect the existing index.md ----

if hierarchy_check:
    index_path = os.path.join(_config.MANUSCRIPT_DIR, "back", "index.md")
    if not os.path.exists(index_path):
        raise _errors.ToolError(f"ERROR: index not found at {index_path}")

    main_count = 0
    sub_count = 0
    see_also_count = 0
    section_count = 0
    main_with_subs = 0
    last_main_had_sub = False

    label = _config.current().term("see_also_label", "参见") + "："
    for raw in _fsutil.read_lines(index_path):
        if raw.startswith("## "):
            section_count += 1
            continue
        if raw.strip().startswith(label):
            see_also_count += 1
            continue
        if raw.strip().startswith("- ") and raw.startswith("  "):
            sub_count += 1
            if not last_main_had_sub:
                main_with_subs += 1
                last_main_had_sub = True
            continue
        if raw.startswith("- "):
            main_count += 1
            last_main_had_sub = False
            continue

    print("=== Index Hierarchy Report ===")
    print(f"  sections (## headings):  {section_count}")
    print(f"  main entries:            {main_count}")
    print(f"  sub-entries:             {sub_count}")
    print(f"  see-also lines:          {see_also_count}")
    print(f"  main entries w/ subs:    {main_with_subs}")
    print(f"  total entries:           {main_count + sub_count}")

    # Floor values keep a bulk deletion from passing as an edit. They are read from
    # the book's thresholds, because the floor of this index is a property of this
    # book: the numbers in the defaults are only what a book that declares none gets.
    floors = {
        "main": int(_config.THRESHOLDS.get("index_main_min", 150)),
        "sub": int(_config.THRESHOLDS.get("index_sub_min", 50)),
        "see_also": int(_config.THRESHOLDS.get("index_see_also_min", 30)),
        "total": int(_config.THRESHOLDS.get("index_total_min", 120)),
    }
    fails: list[str] = []
    if main_count < floors["main"]:
        fails.append(f"main {main_count} < {floors['main']}")
    if sub_count < floors["sub"]:
        fails.append(f"sub-entries {sub_count} < {floors['sub']}")
    if see_also_count < floors["see_also"]:
        fails.append(f"see-also {see_also_count} < {floors['see_also']}")
    if (main_count + sub_count) < floors["total"]:
        fails.append(f"total {main_count + sub_count} < {floors['total']}")

    if fails:
        raise _errors.ToolError(f"FAIL: hierarchy below the configured floor ({'; '.join(fails)})")
    print(
        "\nOK: hierarchy meets the configured floor "
        f"(main>={floors['main']}, sub>={floors['sub']}, "
        f"see_also>={floors['see_also']}, total>={floors['total']})"
    )
    sys.exit(0)

# Track section numbering across files
current_ch = 0
current_sections = []  # stack of (level, number, title)

entries = []  # (term, chapter, section_ref, type)

for fpath in chapter_files():
    fname = os.path.basename(fpath)
    lines = _fsutil.read_lines(fpath)

    # Track section numbers per file
    section_counters = [0, 0, 0, 0]  # H1, H2, H3, H4

    for line in lines:
        # Track chapter change
        cm = re.match(r"^# 第(\d+)章\s+(.*)", line)
        if cm:
            current_ch = int(cm.group(1))
            section_counters = [current_ch, 0, 0, 0]
            # Add chapter as index entry
            ch_title = cm.group(2).strip()
            entries.append((ch_title, current_ch, f"第{current_ch}章", "heading"))
            continue

        # Track H2/H3/H4 headings
        hm = re.match(r"^(#{2,4})\s+(.+)", line)
        if hm:
            level = len(hm.group(1))
            title = hm.group(2).strip()
            section_counters[level - 1] += 1
            # Reset lower-level counters
            for i in range(level, 4):
                section_counters[i] = 0

            # Build section reference like "§2.3"
            if level == 2:
                section_ref = f"§{current_ch}.{section_counters[1]}"
            elif level == 3:
                section_ref = f"§{current_ch}.{section_counters[1]}.{section_counters[2]}"
            else:  # the heading regex only admits #{2,4}, so level 4 is the last case
                section_ref = f"§{current_ch}.{section_counters[1]}.{section_counters[2]}.{section_counters[3]}"

            entries.append((title, current_ch, section_ref, "heading"))
            continue

        # Extract bold terms as index candidates
        for m in re.finditer(r"\*\*([^*]+)\*\*", line):
            term = m.group(1).strip()
            if len(term) < 3:
                continue
            # Skip figure captions
            if term.startswith("图 ") and ":" in term:
                continue
            # Skip metadata markers
            if term in ("注意", "说明", "提示", "警告", "参考", "核心文件", "源码位置"):
                continue
            # Build current section number
            if section_counters[1] > 0:
                sec = f"§{current_ch}.{section_counters[1]}"
                if section_counters[2] > 0:
                    sec += f".{section_counters[2]}"
            else:
                sec = f"第{current_ch}章"
            entries.append((term, current_ch, sec, "term"))

# Deduplicate and sort entries
seen = set()
unique_entries = []
for term, ch, sec, etype in entries:
    key = (term.lower(), ch)
    if key not in seen:
        seen.add(key)
        unique_entries.append((term, ch, sec, etype))

# Sort: alphabetical by term, then by chapter
sorted_entries = sorted(unique_entries, key=lambda e: (e[0].lower(), e[1]))

# --coverage mode: print per-chapter density report and exit
if show_coverage:
    per_chapter = {}
    for term, ch, sec, etype in sorted_entries:
        per_chapter.setdefault(ch, []).append((term, sec, etype))

    print("# 索引覆盖率报告")
    print()
    total = len(sorted_entries)
    all_ok = True
    for ch in sorted(per_chapter):
        cnt = len(per_chapter[ch])
        status = "OK" if cnt >= 5 else "LOW"
        if cnt < 5:
            all_ok = False
        print(f"| 第{ch}章 | {cnt:2d} 条 | {status} |")
        for term, sec, etype in sorted(per_chapter[ch], key=lambda x: x[0].lower()):
            marker = "#" if etype == "heading" else "*"
            print(f"|   | {marker} {term} ({sec}) |")
        print()

    print("---")
    print(f"总计: {total} 条候选条目")
    print(f"零覆盖率章节: {'无' if all_ok else '存在'}")
    print()
    if all_ok:
        print("**结论**: 所有章节均有≥5条候选条目，覆盖率合格。")
    else:
        print("**警告**: 存在低于5条候选项的章节，建议补充。")
    sys.exit(0)

# Normal mode: output the index draft
print("# 概念索引（自动生成草稿）")
print()
print("> 关键概念和术语的章节位置索引。条目按字母顺序排列。")
print("> **注意**: 本文件由 index.py 自动生成，需要人工审核和精简。")
print()

current_letter = ""
for term, _ch, sec, etype in sorted_entries:
    first_letter = term[0].upper()
    if first_letter != current_letter:
        current_letter = first_letter
        print(f"## {current_letter}")
        print()

    if etype == "heading":
        print(f"- **{term}** — {sec}")
    else:
        print(f"- **{term}** — {sec}")
    print()
