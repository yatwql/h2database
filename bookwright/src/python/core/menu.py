#!/usr/bin/env python3
"""Menu model and run reporting for the interactive channels.

The terminal UI renders what this module decides: which screens exist, which
entries they hold, which of them spend LLM tokens, which need confirmation,
where the cursor starts, and what a finished run reports back. Channels hold no
such rules themselves.

Two levels, and one rule for both: `0` goes back. On the main screen "back"
means leaving the program, which is what the main screen's own label says.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
from dataclasses import dataclass

from lib import _log, _perfhistory

BACK_KEY = "0"
BACK_ACTION = "@back"
QUIT_ACTION = "@quit"
OPEN_PREFIX = "@open:"
SETTINGS_SCREEN = "settings"
PROVIDERS_SCREEN = "providers"
BOOKS_SCREEN = "books"
BOOK_ACTION_PREFIX = "@book:"
NEW_BOOK_ACTION = "@new-book"
SOURCE_SCREEN = "source"
SNAPSHOTS_SCREEN = "snapshots"
ARCHIVES_SCREEN = "archives"
ARCHIVE_TRASH_SCREEN = "archives-trash"
SNAPSHOT_TRASH_SCREEN = "snapshots-trash"

# The snapshot screens emit these; the TUI renders their rows and `core/snapshots.py`
# does the work. Each one carries the label (or, for a creation, the kind) in the action
# itself, because a row is the whole request: no channel keeps a second selection.
SNAPSHOT_CREATE_PREFIX = "@snapshot-create:"
SNAPSHOT_DELETE_PREFIX = "@snapshot-delete:"
ARCHIVE_DELETE_PREFIX = "@archive-delete:"
ARCHIVE_RESTORE_PREFIX = "@archive-restore:"
SNAPSHOT_COMPARE_PREFIX = "@snapshot-compare:"
SNAPSHOT_RESTORE_PREFIX = "@snapshot-restore:"
SNAPSHOT_EMPTY_TRASH_ACTION = "@snapshot-empty-trash"
# The trash key is a letter, not a number: the snapshot rows are numbered by their
# position, and a fixed digit would collide with one of them once the list is long.
SNAPSHOT_TRASH_ROW = "t"
# Delete applies to the row under the cursor, so it needs no key of its own per row.
# `x` rather than `d`: the creation rows below take M/D/B (manuscript / dist / both), and
# one key cannot both freeze an artifact snapshot and delete the row under the cursor.
SNAPSHOT_DELETE_KEY = "x"

# Which kind of snapshot each creation row freezes, and the action table's name for it.
# The page-visible kind and the CLI action read one map, so the two cannot drift.
SNAPSHOT_KINDS: dict[str, str] = {
    "manuscript": "snapshot-manuscript",
    "artifacts": "snapshot-artifacts",
    "pair": "snapshot-pair",
}

# Letter shortcut -> the row key it stands for, per screen. Matching is
# case-insensitive, so S and s both run "1 源码 → 手稿".
LETTER_ALIASES: dict[str, dict[str, str]] = {
    "main": {
        "a": "1",
        "m": "2",
        "e": "3",
        "f": "4",
        "b": "5",
        "c": "6",
        "t": "7",
        "q": "0",
    },
    SOURCE_SCREEN: {"l": "1", "r": "2", "g": "2", "p": "3", "v": "4"},
    "library": {"s": "1", "n": "2", "b": "5"},
    # The three ways to freeze one, by the letter of what they freeze: the rows are
    # numbered by position as the list grows, so the letters are what stays addressable.
    # 字母跟着「冻结什么」走，不跟位置走：成对＝B 是第 1 行，只手稿＝M 是第 3 行。
    SNAPSHOTS_SCREEN: {"b": "1", "d": "2", "m": "3"},
}


def aliases(screen: str) -> dict[str, str]:
    """Letter shortcuts that apply to one screen."""
    return LETTER_ALIASES.get(screen, {})


def resolve(screen: str, key: str) -> str:
    """Map a pressed key onto the row key it means (letters are case-insensitive)."""
    lowered = key.lower()
    return aliases(screen).get(lowered, lowered)


def display_key(screen: str, key: str) -> str:
    """How a row's key is rendered: ``1/s`` when a letter shortcut exists."""
    letters = [letter for letter, target in aliases(screen).items() if target == key]
    return f"{key}/{letters[0].upper()}" if letters else key


# screen -> [(key, action, label)]; `@open:<screen>` and `@back` are navigation
SCREENS: dict[str, list[tuple[str, str, str]]] = {
    "main": [
        ("1", OPEN_PREFIX + SOURCE_SCREEN, "源码 → 手稿"),
        ("2", "build", "手稿 → Markdown + HTML"),
        ("3", "deliver", "手稿 → EPUB + PDF"),
        # The print edition has no row of its own: `5` renders every artifact, the print
        # PDF included, and `bookctl print` still builds it alone for the CLI. A second
        # row for one of the five artifacts only asked the operator to choose between
        # two runs that produce the same file.
        ("4", "deliver-all", "手稿 → Markdown + HTML + EPUB + 全版PDF"),
        ("5", OPEN_PREFIX + "library", "书籍管理：切换 / 新增 / 快照"),
        ("6", OPEN_PREFIX + "config", "配置：状态、配置项与 LLM"),
        ("7", OPEN_PREFIX + "quality", "质量：本书内容与产物"),
        (BACK_KEY, QUIT_ACTION, "退出"),
    ],
    # The three ways to turn a source tree into a manuscript are one row on the main
    # screen: all three run digest → outline → chapters, and the difference between them
    # is what they may overwrite. Grouping them here keeps the everyday action one key
    # away instead of three, and keeps the main screen inside the digits 1–9.
    SOURCE_SCREEN: [
        # 三个口：LLM 增强（新书首建自动规划，旧书确认后整篇重写润色）、确定性更新、旧书重规划。
        ("1", "analyze-llm", "LLM 增强（新书规划生成；旧书确认重写）"),
        ("2", "analyze", "更新书稿（事实块 + 补缺章，正文不动）"),
        ("3", "replan-chapters", "重规划章节（LLM 重写映射与骨架，先备份）"),
        ("4", "plan-chapters", "预览章节规划（LLM 规划但不写入）"),
        (BACK_KEY, BACK_ACTION, "返回主菜单"),
    ],
    "library": [
        ("1", OPEN_PREFIX + BOOKS_SCREEN, "切换书籍"),
        ("2", NEW_BOOK_ACTION, "新增书籍"),
        ("3", OPEN_PREFIX + SNAPSHOTS_SCREEN, "快照管理"),
        ("4", OPEN_PREFIX + ARCHIVES_SCREEN, "书籍归档文件管理"),
        ("5", "rebuild-book", "重建当前书籍（保留书名/目录/源码，刷新配置与占位稿）"),
        (BACK_KEY, BACK_ACTION, "返回主菜单"),
    ],
    # 这一屏判「这本书」，不判工具链：工具链自己的健康度由 scripts/check-*.sh 与交付
    # 流程负责，把它放进作者面前的菜单，等于让作者为工具的发布签字。
    "quality": [
        ("1", "content-audit", "检查手稿中图的编号与引用"),
        ("2", "content-check", "检查手稿中全文内容"),
        ("3", "longform-review", "LLM 长文审稿（计费）"),
        ("4", "artifact-check", "核对产物是否过期（不重建）"),
        # 比对是这一屏唯一借自快照的动作：它出的是读数，不是新副本。选哪一份仍由
        # 快照屏那几行决定，所以这里只把人送过去，不复制那一层的标签规则。
        ("5", OPEN_PREFIX + SNAPSHOTS_SCREEN, "与快照比对（在快照屏选一份）"),
        ("6", "content-report", "产物与手稿全维度分析"),
        (BACK_KEY, BACK_ACTION, "返回主菜单"),
    ],
    "config": [
        ("1", "status", "查看书籍、配置与 LLM 状态"),
        ("2", "llm-ask", "向 LLM 提一个问题（计入用量）"),
        ("3", OPEN_PREFIX + SETTINGS_SCREEN, "修改配置项（书名、版本、目录、语言、日志、LLM 开关）"),
        ("4", OPEN_PREFIX + PROVIDERS_SCREEN, "LLM provider：先用哪一家"),
        ("5", "doctor", "检查依赖与环境"),
        ("6", "sync-templates", "同步模板与默认配置（补齐缺失项）"),
        (BACK_KEY, BACK_ACTION, "返回主菜单"),
    ],
}

# The main screen reads as three groups: what turns source into a book, what
# manages books, and what configures the toolchain. Group order is reading
# order; rows keep the order they have in SCREENS. Rows not named here (退出)
# render after the last group, so the exit key never sits inside a group.
MENU_GROUPS: list[tuple[str, tuple[str, ...]]] = [
    ("源码成书", ("1", "2", "3", "4")),
    ("书籍管理", ("5",)),
    ("配置与管理", ("6", "7")),
]


def groups_for(screen: str) -> list[tuple[str, tuple[str, ...]]]:
    """Group headings and their row keys for one screen (empty = ungrouped)."""
    return MENU_GROUPS if screen == "main" else []


# screens whose rows come from live data instead of SCREENS

PARENT: dict[str, str] = dict.fromkeys(
    (SOURCE_SCREEN, "quality", "config", ARCHIVES_SCREEN), "main"
)
PARENT.update(
    {
        "library": "main",
        SNAPSHOTS_SCREEN: "library",
        SNAPSHOT_TRASH_SCREEN: SNAPSHOTS_SCREEN,
        SETTINGS_SCREEN: "config",
        PROVIDERS_SCREEN: "config",
        BOOKS_SCREEN: "library",
        ARCHIVES_SCREEN: "library",
        ARCHIVE_TRASH_SCREEN: ARCHIVES_SCREEN,
    }
)

TITLES: dict[str, str] = {
    "main": "主菜单",
    SOURCE_SCREEN: "源码 → 手稿",
    "quality": "质量",
    "config": "配置与状态",
    "library": "书籍管理",
    "books": "书籍",
    SNAPSHOTS_SCREEN: "快照",
    ARCHIVES_SCREEN: "归档副本",
    ARCHIVE_TRASH_SCREEN: "归档回收站",
    SNAPSHOT_TRASH_SCREEN: "快照回收站",
    SETTINGS_SCREEN: "配置项",
    PROVIDERS_SCREEN: "LLM provider 优先级",
}


# Entries whose output depends on the provider (badge/confirmation).
# Resolved lazily so importing `core.menu` stays lib-only and startup-cheap;
# tests can still read `menu.LLM_ACTIONS` (PEP 562 module attribute).
def _llm_actions() -> frozenset[str]:
    from core import actions

    return actions.LLM_ACTIONS


def __getattr__(name: str):
    if name == "LLM_ACTIONS":
        return _llm_actions()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# Actions that rewrite many artifacts and take minutes.
CONFIRM_ACTIONS = frozenset({"deliver", "deliver-all", "print", "rebuild-book"})

# The main screen's four write rows (`3`–`6`): pressing the key *is* the decision, so their
# confirmation opens on "yes" — the prompt still lists what it overwrites, and Enter goes.
# Everything else keeps the safe default of "no".
DEFAULT_YES_ACTIONS = frozenset({"build", "deliver", "deliver-all", "print"})

# What each action rewrites, in the words the prompts use. The menu labels stay short;
# a confirmation and a progress line have to say exactly which artifacts are about to
# be replaced, otherwise "重建产物" leaves the user guessing what will change.
ARTIFACTS: dict[str, str] = {
    "analyze": "手稿（本书 manuscript 的章节骨架）",
    "analyze-llm": "手稿（导读/小结的措辞）",
    "replan-chapters": "手稿（章节映射与全文骨架）",
    "analyze-refresh": "手稿里的事实块（包表、类型表、源码坐标）",
    "build": "合并 Markdown 与 HTML（dist/<book>.md、dist/<book>.html）",
    "deliver": "EPUB 与标准版 PDF（dist/<book>.epub、dist/<book>.pdf）",
    "deliver-all": "Markdown、HTML、EPUB、标准版 PDF、印刷版 PDF（dist/ 下五份产物）",
    "print": "印刷版 PDF（dist/<book>-print.pdf）",
    "rebuild-book": "本书的配置、模板、语言包、基线、状态、缓存、产物与占位手稿（保留书名、目录、源码与 srcref）",
}


# The confirmation line is read at a glance before a multi-minute run; the progress
# line and the outcome carry the paths, so the question only names the shapes.
SHORT_ARTIFACTS: dict[str, str] = {
    "analyze": "手稿骨架",
    "analyze-llm": "手稿措辞",
    "replan-chapters": "章节结构",
    "analyze-refresh": "手稿事实块",
    "build": "Markdown 与 HTML",
    "deliver": "EPUB 与标准 PDF",
    "deliver-all": "5 份产物（MD / HTML / EPUB / 标准 PDF / 印刷 PDF）",
    "print": "印刷版 PDF",
    "rebuild-book": "整本书（保留书名/目录/源码）",
}


# The order the artifacts appear in, for the line shown before a multi-artifact run.
# Shared steps (the PDF pipeline) still belong to one artifact each, so the list reads
# as five deliverables rather than as a list of scripts.
ORDERED_ARTIFACTS: dict[str, tuple[str, ...]] = {
    "build": ("Markdown", "HTML"),
    "deliver": ("EPUB", "标准版 PDF"),
    "print": ("印刷版 PDF",),
    "deliver-all": ("Markdown", "HTML", "EPUB", "标准版 PDF", "印刷版 PDF"),
}


def plan(action: str) -> str:
    """`Markdown → HTML → EPUB → …`: what the run produces, in order."""
    return " → ".join(ORDERED_ARTIFACTS.get(action, ()))


def short_artifacts(action: str) -> str:
    """A one-glance name for what an action rewrites, for the confirmation line."""
    return SHORT_ARTIFACTS.get(action, artifacts(action))


def artifacts(action: str) -> str:
    """What an action rewrites, for confirmations and progress lines."""
    return ARTIFACTS.get(action, "")


# Order-of-magnitude durations, in seconds, for the actions that make the operator
# wait. They are a fallback: once the perf history has samples for the same mode, the
# estimate is narrowed to that median instead of a guess.
ESTIMATES: dict[str, tuple[int, int]] = {
    "analyze": (10, 120),
    "analyze-llm": (60, 300),
    "analyze-refresh": (2, 20),
    "build": (2, 15),
    "deliver": (60, 150),
    "deliver-all": (100, 240),
    # measured 43 s for the print edition on this book; the range leaves room for a
    # slower machine without pretending the render is instant
    "print": (30, 90),
    "check": (8, 40),
    "test": (30, 90),
    "status": (1, 5),
    "doctor": (1, 10),
    "llm-ask": (5, 60),
    "longform-review": (30, 300),
}

# which perf-history mode a shortcut's duration can be read from
_ESTIMATE_MODES = {"build": "build", "deliver": "deliver", "check": "check", "test": "test"}


def _mode_samples(mode: str, window: int = 50) -> list[float]:
    """Recorded durations for one mode, sorted; empty when there is no history."""
    values: list[float] = []
    for run in _perfhistory.history(window):
        if run.get("mode") != mode:
            continue
        try:
            seconds = float(run.get("seconds") or 0.0)
        except (TypeError, ValueError):
            continue
        if seconds > 0:
            values.append(seconds)
    values.sort()
    return values


def _quantile(values: list[float], fraction: float) -> float:
    """The value at `fraction` of a sorted sample, without interpolating."""
    if not values:
        return 0.0
    index = min(len(values) - 1, max(0, round(fraction * (len(values) - 1))))
    return values[index]


def _mode_range(mode: str, window: int = 50) -> tuple[int, int] | None:
    """The range this machine actually took for one mode, or None without history.

    The bounds are the recorded 10th and 90th percentiles, so they tighten as the
    history grows: a fixed multiplier on the median never shrinks, and told the
    operator a two-minute delivery could take four.
    """
    values = _mode_samples(mode, window)
    if not values:
        return None
    low = max(1, int(round(_quantile(values, 0.1))))
    high = int(round(_quantile(values, 0.9)))
    if high <= low:
        # A range that is one number is a guess again: when every recorded run took
        # the same time the spread is zero, and the operator loses the "could be a
        # fifth longer" half of the promise. Widen by a fifth instead of pretending.
        high = low + max(1, int(round(low * 0.2)))
    return low, high


def estimate(action: str) -> tuple[int, int] | None:
    """Rough (low, high) seconds for an action, from history when it exists.

    A confirmation that says "this takes a few minutes" is not a plan; a range the
    operator can compare against the clock is — and one that narrows with each run,
    because the recorded spread is what it is built from.
    """
    mode = _ESTIMATE_MODES.get(action)
    if mode:
        measured = _mode_range(mode)
        if measured:
            return measured
    if action == "deliver-all":
        delivery = _mode_range("deliver")
        printing = _mode_range("print")
        if delivery and printing:
            return delivery[0] + printing[0], delivery[1] + printing[1]
    return ESTIMATES.get(action)


# Where the cursor starts on each screen: the everyday next step, not ingest.
DEFAULT_ENTRY_KEY = {"main": "4", SOURCE_SCREEN: "1", "quality": "1", "config": "1"}

TAIL_LINES = 15


def entries(screen: str = "main") -> list[tuple[str, str, str]]:
    """Rows of a static screen (dynamic screens are rendered from data)."""
    return SCREENS.get(screen, [])


def parent_of(screen: str) -> str:
    """Screen that `0` returns to; the main screen has none."""
    return PARENT.get(screen, "main")


def default_cursor(screen: str = "main") -> int:
    """Index of the screen's default entry (0 when the key is missing)."""
    wanted = DEFAULT_ENTRY_KEY.get(screen)
    for index, entry in enumerate(entries(screen)):
        if entry[0] == wanted:
            return index
    return 0


def index_of(screen: str, key: str) -> int:
    """Row index for a shortcut key on one screen, or -1 when absent."""
    for index, entry in enumerate(entries(screen)):
        if entry[0] == key:
            return index
    return -1


def opens_screen(action: str) -> str | None:
    """Screen a navigation action leads to (None for back and quit)."""
    return action[len(OPEN_PREFIX) :] if action.startswith(OPEN_PREFIX) else None


def needs_confirmation(action: str) -> bool:
    return action in CONFIRM_ACTIONS


def default_yes(action: str) -> bool:
    """Whether this action's confirmation opens on "yes" rather than "no"."""
    return action in DEFAULT_YES_ACTIONS


def is_llm(action: str) -> bool:
    return action in _llm_actions()


@dataclass(frozen=True)
class Outcome:
    """What a finished action reports back to the operator."""

    action: str
    label: str
    code: int
    output_lines: int
    tail: str
    elapsed: float

    @property
    def ok(self) -> bool:
        return self.code == 0


def tail_of(text: str, limit: int = TAIL_LINES) -> str:
    """Last ``limit`` non-empty lines, with a note when earlier lines were cut."""
    lines = [line for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    shown = lines[-limit:]
    prefix = f"…（前 {len(lines) - len(shown)} 行略）\n" if len(lines) > len(shown) else ""
    return prefix + "\n".join(shown)


def run_report(action: str, label: str, on_progress=None, **kwargs) -> Outcome:
    """Run one action and summarise it (timing, exit code, output size, tail)."""
    from core import actions  # resolved per call: channels patch this module

    started = time.perf_counter()
    if on_progress is not None:
        kwargs["on_progress"] = on_progress
    code, text = actions.run(action, **kwargs)
    elapsed = time.perf_counter() - started
    counted = len([line for line in (text or "").splitlines() if line.strip()])
    return Outcome(
        action=action,
        label=label,
        code=code,
        output_lines=counted,
        tail=tail_of(text),
        elapsed=elapsed,
    )


def log_location() -> str:
    """Where the full log lives, for the operator's next step."""
    return _log.log_dir()
