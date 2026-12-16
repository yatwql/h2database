#!/usr/bin/env python3
"""Plan coverage gate: no design directory without an owner, no item without a design.

``docs/plan/<topic>/`` holds one iteration's design and plan. ``plan.md`` is what
says whether that iteration is open (an item's 事实位) or finished and waiting to
be archived (the 已完成 table). Without this check the two drift silently: an item
disappears from the list while its design directory stays, or a design directory
appears and nobody schedules it.

What it enforces:

* every ``docs/plan/<topic>/`` is claimed exactly once — by one open item, or by
  one row of 已完成;
* every directory named by an item or by 已完成 exists;
* ``plan-N`` identifiers are unique and ``plan-next`` equals the largest one plus
  one, so the next item cannot collide;
* every open item carries 现状 / 动作 / 验收 / 事实位, in that order, and a 状态 line
  whose word says whether it has started (待办) or has work landed (进行中);
* the 概述 line "在办 N 项" and its per-tier breakdown match the items present.
"""

from __future__ import annotations

import glob
import os
import re
import subprocess
import sys

_sys = sys
_sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil  # noqa: E402

ITEM_RE = re.compile(r"^#### `plan-(\d+)` ([^\n]+)$", re.M)
BLOCKS = ("**现状**", "**动作**", "**验收**", "**事实位**")
TIER_RE = re.compile(r"^### P(\d) — ", re.M)
COUNT_RE = re.compile(r"在办 (\d+) 项：(.+)$", re.M)
NEXT_RE = re.compile(r"`plan-next = (\d+)`")
DIR_REF_RE = re.compile(r"`(docs/plan/[a-z0-9][a-z0-9-]*)(?:/[^`]*)?`")
PENDING_HEADING = "## 已完成"
STATUS_RE = re.compile(r"\*\*状态\*\*[:：]\s*([^\n]*)")
# The ledger's status words, as `docs/managements/review-findings.md` states them.
# The last cell of a row carries one of these: it is the status column of the 待处理
# tables, and the evidence cell of 已修复 (which opens with 「已修复」).
LEDGER_STATUSES = ("待处理", "进行中", "已修复", "归档")
LEDGER_CLOSED = ("已修复", "归档")
# The plan's own words: an item in 当前迭代待办 is either untouched or part-way, and a
# finished one leaves the table for 已完成.
PLAN_STATUSES = ("待办", "进行中", "已完成", "归档")
PLAN_OPEN = ("待办", "进行中")
GIT_TIMEOUT_S = 30
# Every live ledger's finished table: the rows record completion time by their order.
COMPLETED_SECTIONS = (
    ("plan.md", "## 已完成", r"^\| (plan-\d+) \|"),
    ("review-findings.md", "## 已修复", r"^\| (rf-\d+) \|"),
)


def plan_dir() -> str:
    return os.path.join(_config.DOCS_DIR, "plan")


def design_dirs(root: str | None = None) -> list[str]:
    """Iteration directories that exist on disk."""
    try:
        names = sorted(os.listdir(root or plan_dir()))
    except OSError:
        return []
    base = root or plan_dir()
    return [name for name in names if os.path.isdir(os.path.join(base, name))]


def as_int(value: str) -> int:
    """A regex-captured number; a malformed capture counts as zero rather than raising."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def own_section(text: str, heading: str) -> str:
    """Text of one ``## `` section (heading included), up to the next ``## ``."""
    match = re.search(rf"^{re.escape(heading)}[^\n]*\n", text, re.M)
    if not match:
        return ""
    following = re.search(r"^## ", text[match.end() :], re.M)
    end = match.end() + following.start() if following else len(text)
    return text[match.start() : end]


def open_items(text: str) -> dict[str, dict]:
    """plan-N -> {title, blocks, dirs}, taken from the 当前迭代待办 section."""
    section = own_section(text, "## 当前迭代待办")
    items: dict[str, dict] = {}
    matches = list(ITEM_RE.finditer(section))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(section)
        body = section[match.end() : end]
        items[f"plan-{match.group(1)}"] = {
            "title": match.group(2).strip(),
            "body": body,
            "dirs": sorted(set(DIR_REF_RE.findall(body))),
        }
    return items


def completed_dirs(text: str) -> list[str]:
    """Directories listed in the 已完成 table."""
    return DIR_REF_RE.findall(own_section(text, PENDING_HEADING))


def tier_counts(text: str) -> dict[str, int]:
    """P1..P4 -> number of items found under that heading."""
    section = own_section(text, "## 当前迭代待办")
    headings = list(TIER_RE.finditer(section))
    counts: dict[str, int] = {}
    for index, match in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(section)
        counts[f"P{match.group(1)}"] = len(ITEM_RE.findall(section[match.end() : end]))
    return counts


PREREQ_RE = re.compile(r"\*\*前置\*\*[:：]([^\n]*)")


def _tier_of(text: str) -> dict[str, str]:
    """plan-N -> the P tier its heading sits under."""
    section = own_section(text, "## 当前迭代待办")
    out: dict[str, str] = {}
    tier = ""
    for line in section.split("\n"):
        heading = re.match(r"^### (P\d) — ", line)
        if heading:
            tier = heading.group(1)
        item = ITEM_RE.match(line)
        if item:
            out[f"plan-{item.group(1)}"] = tier
    return out


def _dependency_problems(text: str, items: dict) -> list[str]:
    """A P1 item may not wait on work filed under a later tier.

    The tiers are a schedule, and a schedule whose first row waits for its third row
    is not a schedule: the work sits in P1 looking urgent and cannot start. Each item
    states its prerequisite in a 前置 line for exactly this check.
    """
    problems: list[str] = []
    tiers = _tier_of(text)
    for name, item in items.items():
        found = PREREQ_RE.search(item["body"])
        if not found:
            problems.append(f"{name}：缺少「前置」行")
            continue
        if tiers.get(name) != "P1":
            continue
        for other in re.findall(r"plan-\d+", found.group(1)):
            if other in tiers and tiers[other] != "P1":
                problems.append(f"{name}：排在 P1，前置 {other} 却在 {tiers[other]}")
    return problems


def _item_status(text: str) -> str:
    """The status word an item declares, or ``""`` when the line is missing or unreadable."""
    found = STATUS_RE.search(text)
    if not found:
        return ""
    cell = found.group(1).strip().strip("*").strip()
    for status in PLAN_STATUSES:
        if cell.startswith(status):
            return status
    return ""


def _status_problems(items: dict) -> list[str]:
    """An item says where it stands, and a finished one does not stay in the queue.

    A tier list is a schedule, so every row in it is work still to do — but "still to
    do" covers two very different states, and the reader who asks "is this open?" gets
    a wrong answer from either silent reading: 待办 means nothing has started, 进行中
    means part of it has landed. The status line is what separates them, and the failure
    it prevents is the one that already happened — a row read as untouched while half of
    it was done. The same rule as the ledger's: a row that says 已完成 while it sits in
    the queue has not been moved out of it.
    """
    problems: list[str] = []
    for name, item in items.items():
        status = _item_status(item["body"])
        if not status:
            problems.append(f"{name}：缺少「状态」行（{'／'.join(PLAN_OPEN)}）")
        elif status not in PLAN_OPEN:
            problems.append(f"{name}：在待办表里写「{status}」——把这一项移进已完成")
    return problems


def _item_problems(items: dict, on_disk: list[str]):
    """One entry per plan item: it points at a directory, and has the four blocks."""
    problems: list[str] = []
    claimed: dict[str, str] = {}
    for name, item in items.items():
        if not item["dirs"]:
            problems.append(f"{name}：事实位没有指向 docs/plan/<主题>/")
        for directory in item["dirs"]:
            topic = directory.rsplit("/", 1)[-1]
            if topic in claimed:
                problems.append(f"{topic}：被 {claimed[topic]} 与 {name} 同时认领")
            claimed[topic] = name
            if topic not in on_disk:
                problems.append(f"{name}：事实位指向不存在的目录 {directory}/")
        positions = [item["body"].find(block) for block in BLOCKS]
        if any(position < 0 for position in positions):
            missing = [b for b, p in zip(BLOCKS, positions, strict=True) if p < 0]
            problems.append(f"{name}：缺少 {'、'.join(missing)}")
        elif positions != sorted(positions):
            problems.append(f"{name}：现状/动作/验收/事实位的顺序不规范")
    return problems, claimed


def _completed_problems(
    completed: list[str], claimed: dict[str, str], on_disk: list[str]
) -> list[str]:
    """The 已完成 table claims directories no plan item owns."""
    problems: list[str] = []
    for directory in completed:
        topic = directory.rsplit("/", 1)[-1]
        if topic in claimed:
            problems.append(f"{topic}：被 {claimed[topic]} 与已完成同时认领")
        claimed[topic] = PENDING_HEADING
        if topic not in on_disk:
            problems.append(f"已完成：指向不存在的目录 {directory}/")
    return problems


def _unclaimed_problems(on_disk: list[str], claimed: dict[str, str]) -> list[str]:
    return [
        f"docs/plan/{topic}/：没有计划项认领，也不在已完成"
        for topic in on_disk
        if topic not in claimed
    ]


def archived_plan_numbers(archive_root: str) -> set[str]:
    """`plan-N` identifiers the archived ledgers already hold, for this docs tree."""
    pattern = os.path.join(archive_root, "v*", "archived_plan.*.md")
    found: set[str] = set()
    for path in sorted(glob.glob(pattern)):
        found.update(re.findall(r"plan-(\d+)", _fsutil.read_text(path)))
    return found


def _numbering_problems(text: str, archive_root: str) -> list[str]:
    """plan-N is unique and plan-next is the largest spent number plus one."""
    raw = own_section(text, "## 当前迭代待办")
    numbers = [as_int(number) for number, _title in ITEM_RE.findall(raw)]
    # A completed item leaves the todo table but keeps its number: the identifier
    # is never reused, so the 已完成 rows that cite it still count for the baseline.
    numbers += [
        as_int(number) for number in re.findall(r"plan-(\d+)", own_section(text, PENDING_HEADING))
    ]
    # the archive spends numbers too: a released plan keeps its identifier, so a
    # marker that only clears the live document falls behind what the archive holds.
    # The uniqueness rule still applies to the live document alone — an open item may
    # not repeat another open item, while its number is expected to be new.
    spent = set(numbers) | {as_int(number) for number in archived_plan_numbers(archive_root)}
    problems: list[str] = []
    if len(set(numbers)) != len(numbers):
        problems.append("plan-N 编号重复")
    nexts = NEXT_RE.search(text)
    if not nexts:
        problems.append("缺少 `plan-next` 编号源")
    elif spent and as_int(nexts.group(1)) != max(spent) + 1:
        problems.append(f"`plan-next = {nexts.group(1)}` 应为 {max(spent) + 1}（最大编号 + 1）")
    return problems


def _count_problems(text: str, items: dict) -> list[str]:
    """The tier totals and the 概述 line must match the items actually present."""
    problems: list[str] = []
    counts = tier_counts(text)
    total = sum(counts.values())
    if total != len(items):
        problems.append(f"P1–P4 下的计划项共 {total} 项，与实际 {len(items)} 项不符")
    claim = COUNT_RE.search(text)
    if not claim:
        return problems + ["缺少「在办 N 项」概述行"]
    if as_int(claim.group(1)) != len(items):
        problems.append(f"概述写「在办 {claim.group(1)} 项」，实际 {len(items)} 项")
    stated = {tier: as_int(count) for tier, count in re.findall(r"(P\d) (\d+) 项", claim.group(2))}
    actual = {tier: count for tier, count in counts.items() if count}
    if stated != actual:
        problems.append(f"概述的分档数字 {stated} 与实际 {actual} 不符")
    return problems


def _cell_text(cell: str) -> str:
    """A cell's leading word, with the bold markers around it dropped.

    The status is written both ways — `已修复` and `**已修复**` — and a reader that knows
    only one spelling reports the other as declaring nothing.
    """
    return cell.strip().strip("*").strip()


def _declared_status(cell: str) -> str:
    """The status word this cell declares, or ``""`` when it declares none."""
    text = _cell_text(cell)
    for status in LEDGER_STATUSES:
        if text.startswith(status):
            return status
    return ""


def _ledger_status_problems(docs: str) -> list[str]:
    """A row's own words must agree with the section it sits in.

    The failure this catches is the one that keeps happening: work is done, the cell
    is rewritten to 「已修复」, and the row stays under 待处理 — so the queue says
    the debt is still open while the row says it is closed. Both directions are
    errors, and the fix is always the same: move the row. The status is read from
    both places it can hide: the problem description as well as the row's status
    column, because a row can be closed in the column and still read as open in its
    text — and a queue that trusts only one of the two reports a finished item as
    outstanding work.
    """
    path = os.path.join(docs, "managements", "review-findings.md")
    if not os.path.isfile(path):
        return []
    problems: list[str] = []
    section = ""
    for line in _fsutil.read_lines(path):
        stripped = line.strip()
        if stripped.startswith("### H") or stripped.startswith("## 已修复"):
            section = "open" if stripped.startswith("### H") else "fixed"
            continue
        if not stripped.startswith("| rf-") or section == "":
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 2:
            continue
        identifier, question = cells[0], cells[1]
        status = _declared_status(cells[-1])
        if section == "open":
            if _cell_text(question).startswith(("已修复", "已核销")):
                problems.append(
                    f"review-findings.md: {identifier} 在待处理里，正文却写「已修复／已核销」——把这一行移进已修复"
                )
            elif status in LEDGER_CLOSED:
                problems.append(
                    f"review-findings.md: {identifier} 在待处理里，状态栏却写「{status}」——把这一行移进已修复"
                )
        if section == "fixed":
            # the evidence lives in the row's last cell ("修复与证据"), not in the
            # problem description: it has to say what landed
            evidence = cells[-1]
            if "已修" not in evidence and "已核销" not in evidence:
                problems.append(
                    f"review-findings.md: {identifier} 已移进已修复，但证据栏没有写「已修复／已核销」"
                )
    return problems


def _cells(row: str) -> int:
    """How many cells a table row holds, counting what sits between the pipes."""
    return row.strip().strip("|").count("|") + 1


def table_shape_problems(base: str) -> list[str]:
    """Rows whose cell count differs from their table's header, in the two ledgers.

    A row edited by hand or by a script that guessed the column count silently changes
    meaning: the evidence lands in the status column and the gate that reads statuses
    stops seeing the item. Counting cells is a millisecond and catches it where it landed.
    """
    found: list[str] = []
    for name in ("review-findings.md", "plan.md"):
        path = os.path.join(base, "managements", name)
        if not os.path.isfile(path):
            continue
        header = 0
        for number, line in enumerate(_fsutil.read_text(path).split("\n"), 1):
            stripped = line.strip()
            if not stripped.startswith("|"):
                header = 0
                continue
            if not header:
                header = _cells(stripped)
                continue
            if set(stripped.replace("|", "").replace("-", "").replace(":", "").strip()) == set():
                continue  # the separator row
            if _cells(stripped) != header:
                found.append(
                    f"{name}:{number}: {_cells(stripped)} 个单元格，与表头的 {header} 个不一致"
                    "（多半是把内容写进了相邻那一列）"
                )
    return found


# The ledgers a row-shape check reads, and the tables whose header defines the shape.
def completed_ids(text: str, heading: str, pattern: str) -> list[str]:
    """Identifiers of a ledger's finished rows, in the order the table lists them."""
    return re.findall(pattern, own_section(text, heading), re.M)


def append_only_problems(name: str, old: list[str], new: list[str]) -> list[str]:
    """Finished rows may leave the table or join its tail, never its middle.

    The row order is the record of completion time (there is no date column): a row is
    written when the work finishes, so a reorder rewrites history and a middle insert
    hides when the item actually closed.
    """
    survivors = [ident for ident in new if ident in old]
    kept = [ident for ident in old if ident in set(new)]
    if survivors != kept:
        return [f"{name}：已完成行的相对顺序被改动（只许在表尾追加）"]
    if new[: len(survivors)] != survivors:
        return [f"{name}：新行插在已完成表中间（只许追加到表尾）"]
    return []


def committed_text(path: str) -> str | None:
    """The HEAD version of a ledger, or None when git cannot answer."""
    root = os.path.dirname(_config.TOOLCHAIN_ROOT)
    relative = os.path.relpath(path, root).replace(os.sep, "/")
    if relative.startswith("../"):
        return None
    try:
        found = subprocess.run(
            ["git", "-C", root, "show", f"HEAD:{relative}"],
            capture_output=True,
            text=True,
            check=False,
            timeout=GIT_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if found.returncode != 0:
        return None
    return found.stdout


def ledger_order_problems(base: str, previous: dict[str, str] | None = None) -> list[str]:
    """The finished tables keep their order across an edit and only grow at the tail.

    ``previous`` injects the committed text; without it git HEAD is read, and a tree
    outside the repository (a test fixture) is skipped instead of failing.
    """
    problems: list[str] = []
    for name, heading, pattern in COMPLETED_SECTIONS:
        path = os.path.join(base, "managements", name)
        if not os.path.isfile(path):
            continue
        before = previous.get(name) if previous is not None else committed_text(path)
        if before is None:
            continue
        problems += append_only_problems(
            name,
            completed_ids(before, heading, pattern),
            completed_ids(_fsutil.read_text(path), heading, pattern),
        )
    return problems


def check(docs: str | None = None) -> list[str]:
    base: str = docs if docs else str(_config.DOCS_DIR)
    text = _fsutil.read_text(os.path.join(base, "managements", "plan.md"))
    items = open_items(text)
    completed = completed_dirs(text)
    on_disk = design_dirs(os.path.join(base, "plan"))

    problems, claimed = _item_problems(items, on_disk)
    problems += _completed_problems(completed, claimed, on_disk)
    problems += _unclaimed_problems(on_disk, claimed)
    problems += _numbering_problems(text, os.path.join(base, "archive"))
    problems += _count_problems(text, items)
    problems += _status_problems(items)
    problems += _ledger_status_problems(base)
    problems += _dependency_problems(text, items)
    problems += table_shape_problems(base)
    problems += ledger_order_problems(base)
    return problems


def main() -> int:
    _fsutil.pin_stdout_utf8()
    problems = check()
    if problems:
        print(f"计划覆盖问题 {len(problems)} 处：")
        for problem in problems:
            print(f"  {problem}")
        return 1
    print("计划覆盖正常")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main))
