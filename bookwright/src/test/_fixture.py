#!/usr/bin/env python3
"""Build a miniature but structurally complete book for integration tests.

The fixture mirrors the real layout (book.toml + manuscript/ + dist/) so the
delivery scripts can be exercised end-to-end without touching the real
manuscript.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

import _netguard

_netguard.install()

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")

TOOLCHAIN_ROOT = os.path.dirname(os.path.dirname(TOOLS_DIR))


def _books_module():
    """`lib._books` with the toolchain on the path (this module imports early)."""
    if TOOLS_DIR not in sys.path:
        sys.path.insert(0, TOOLS_DIR)
    from lib import _books

    return _books


def _tracked_books() -> list[str]:
    """Container books recorded in the checkout's git index: the test fixtures."""
    _books = _books_module()
    repo = os.path.dirname(TOOLCHAIN_ROOT)
    try:
        done = subprocess.run(
            [
                "git",
                "-C",
                repo,
                "ls-files",
                "--",
                "bookwright/books/*/meta/book.toml",
                "bookwright/books/*/book.toml",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    roots: list[str] = []
    for rel in done.stdout.splitlines():
        root = os.path.dirname(os.path.dirname(os.path.join(repo, rel.strip())))
        if _books.config_file_of(root) and root not in roots:
            roots.append(os.path.abspath(root))
    return sorted(roots, key=lambda root: (_first_tracked(root, repo), root))


def _first_tracked(root: str, repo: str) -> int:
    """When a book entered the index: the original book is the fixture's first choice."""
    rel = os.path.relpath(root, repo).replace(os.sep, "/")
    try:
        done = subprocess.run(
            [
                "git",
                "-C",
                repo,
                "log",
                "--diff-filter=A",
                "--reverse",
                "--format=%ct",
                "--",
                f"{rel}/meta/book.toml",
                f"{rel}/book.toml",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return 0
    stamps = [line.strip() for line in done.stdout.splitlines() if line.strip().isdigit()]
    return int(stamps[0]) if stamps else 0


def _book_root() -> str:
    """The book this checkout runs on: `BOOK_ROOT`, else the checked-in book.

    Tests never read the operator's production ``books/.active`` marker: a test run
    must not change meaning with whichever book the operator selected last, and an
    untracked generated book in the container must not become the fixture either.
    """
    _books = _books_module()

    override = os.environ.get("BOOK_ROOT")
    if override and _books.config_file_of(override):
        return os.path.abspath(override)
    tracked = _tracked_books()
    if tracked:
        return tracked[0]
    books = _books.container_books(TOOLCHAIN_ROOT)
    if len(books) == 1:
        return books[0]
    return TOOLCHAIN_ROOT


# The book this checkout runs on, and the tree that holds the toolchain. They used
# to be one directory; a case that means the tree must say TOOLCHAIN_ROOT.
BOOK_ROOT = _book_root()
BOOK_DIR = BOOK_ROOT


def isolate() -> None:
    """Keep the suite out of the checked-out book, the network and the ledger.

    Guards installed at import so unittest and pytest behave alike: writes into any
    production output/log/state/tmp path raise (in this process and in child Python
    processes), logs go to a session temp dir, and a non-mock LLM provider refuses
    to run at all.
    """
    global _ISOLATION_DIR
    if _ISOLATION_DIR is not None:
        return
    _ISOLATION_DIR = tempfile.mkdtemp(prefix="book-isolation-")
    os.environ["BOOK_TEST_GUARD"] = TOOLCHAIN_ROOT
    os.environ["BOOK_TEST_TOOLS_DIR"] = TOOLS_DIR
    os.environ["BOOK_TEST_ISOLATION_FILE"] = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "_isolation.py"
    )
    _redirect = os.path.join(_ISOLATION_DIR, "mirror")
    os.environ["BOOK_TEST_REDIRECT"] = _redirect
    # Seed the mirror with the real book's derived state/cache/scratch so read-only
    # tests see today's numbers while any test write lands in the mirror copy.
    try:
        source_book = _book_root()
        for sub in ("state", "cache", "tmp"):
            source = os.path.join(source_book, sub)
            target = os.path.join(_redirect, os.path.relpath(source, TOOLCHAIN_ROOT))
            if os.path.isdir(source):
                shutil.copytree(source, target, dirs_exist_ok=True)
    except (OSError, shutil.Error):
        pass
    os.environ["BOOK_LOG_DIR"] = os.path.join(_ISOLATION_DIR, "logs")
    os.environ["BOOK_LLM_OFFLINE"] = "1"
    active_file = os.path.join(_ISOLATION_DIR, "active-book")
    with open(active_file, "w", encoding="utf-8") as fh:
        fh.write(os.path.basename(BOOK_ROOT) + "\n")
    os.environ["BOOK_ACTIVE_FILE"] = active_file
    # Python children inherit the guard through a generated sitecustomize.
    shim = os.path.join(_ISOLATION_DIR, "shim")
    os.makedirs(shim, exist_ok=True)
    with open(os.path.join(shim, "sitecustomize.py"), "w", encoding="utf-8") as fh:
        fh.write(
            "import importlib.util, os, sys\n"
            "root = os.environ.get('BOOK_TEST_GUARD')\n"
            "tools = os.environ.get('BOOK_TEST_TOOLS_DIR')\n"
            "guard_file = os.environ.get('BOOK_TEST_ISOLATION_FILE')\n"
            "if root and tools and guard_file and os.path.isfile(guard_file):\n"
            "    if tools not in sys.path:\n"
            "        sys.path.append(tools)\n"
            "    spec = importlib.util.spec_from_file_location('_book_test_isolation', guard_file)\n"
            "    module = importlib.util.module_from_spec(spec)\n"
            "    spec.loader.exec_module(module)\n"
            "    module.install_write_guard()\n"
            "    module.install_config_redirect()\n"
        )
    previous = os.environ.get("PYTHONPATH", "")
    os.environ["PYTHONPATH"] = shim + (os.pathsep + previous if previous else "")
    # Install the audit hook now; also cover a unittest run that imports no conftest.
    try:
        import _isolation

        _isolation.install_write_guard()
        if TOOLS_DIR not in sys.path:
            sys.path.insert(0, TOOLS_DIR)
        _isolation.install_config_redirect()
    except ImportError:
        pass
    # fixture books already log into their own root; the ledger of an LLM run
    # only ever lands there too, so no repo log is touched by a fixture test.


_ISOLATION_DIR: str | None = None
isolate()

_LAYERS = ("lib", "audit", "manuscript", "render", "ingest")


def ensure_tools_path() -> None:
    """Put the toolchain and its layers on sys.path, idempotently.

    Delivery scripts import their siblings as top-level modules (``terms``,
    ``captions``), so every layer must be present; gating the whole block on
    TOOLS_DIR alone leaves them out when the path is only partly prepared.
    """
    for path in (TOOLS_DIR, *(os.path.join(TOOLS_DIR, sub) for sub in _LAYERS)):
        if path not in sys.path:
            sys.path.insert(0, path)


BOOK_TOML = """[book]
title = "测试之书"
version = "0.1"
merged_name = "test-book"

[paths]
manuscript = "data/manuscript"
dist = "dist"
docs = "docs"
tools = "tools"

[chapters]
files = [
    "cover.md",
    "ch1-test.md",
    "ch2-test.md",
]
front_glob = "front/*.md"
back_glob = "back/*.md"

[chapters.titles]
"ch1-test.md" = ["示例总览"]
"ch2-test.md" = ["核心模块"]

[chapters.numbering]
"ch1-test.md" = [1]
"ch2-test.md" = [2]

[chapters.coverage]
"ch1-test.md" = [1]
"ch2-test.md" = [2]

[chapters.packages]
"ch1-test.md" = ["org.example"]
"ch2-test.md" = ["org.example.core"]

[sections]
per_chapter = ["summary", "exercises"]

[llm]

[sources]
root = "../h2/src/main"
"""

COVER_MD = """# 测试之书

> 版本 v0.1 · 2026-01-01 · 1,000 行

副标题：集成测试用样本。
"""

FRONT_MD = """# 阅读指南

本书用于测试。
"""

CHAPTER_1 = """# 第1章 测试章节

> **本章导读**: 这是一个测试章节。

## 1.1 小节

正文一段。详见第2章《测试章节》。

```text
+--------+
| 组件 A |
+--------+
```

**图 1-1: 展示组件 A 的连接方式**

正文引用 `MVStore.java:10` 与 `MVStore.bumpChunk()`。

## 1.9 本章小结

小结。

## 1.10 延伸思考

1. 练习一
   - 难度：⭐
   - 提示：看 §1.1

2. 练习二
   - 难度：⭐⭐
   - 提示：看 §1.1

## 1.11 延展阅读

- 参考
"""

CHAPTER_2 = """# 第2章 测试章节

## 2.1 小节

另一个章节。详见第1章《测试章节》。

**图 2-1: 对比两个组件的差异**

## 2.9 本章小结

小结。

## 2.10 延伸思考

1. 练习三
   - 难度：⭐
   - 提示：看 §2.1

2. 练习四
   - 难度：⭐⭐
   - 提示：看 §2.1

## 2.11 延展阅读

- 参考
"""

GLOSSARY_MD = """# 术语表

## A

- **ACID**: 事务特性。
  **章节**：第1章 §1.1
  **相关**：[[MVStore]]

## M

- **MVStore**: 存储引擎。
  **章节**：第2章 §2.1
  **相关**：[[ACID]]
"""

INDEX_MD = """# 索引

## A

- ACID —— §1.1
  - 与 MVStore 的关系 —— §2.1
  参见： MVStore

## M

- MVStore —— §2.1
"""

BASE_JSON = {
    "sources": {
        "src_main": "../h2/src/main",
        "pom_root": "../h2/pom.xml",
        # the fixture declares what it analyses, like a real book: the toolchain has no
        # default language to fall back to
        "languages": ["java"],
        "suffixes": {"java": ".java"},
        "package_prefix": "org.h2",
    },
    "baselines": {
        "ascii": "data/baselines/ascii-baseline.json",
        "source_symbol": "data/baselines/source-symbol-baseline.json",
    },
    "toolchain": {
        "coverage_fail_under": 0,
        "pdf_max_mb": 12,
        "epub_max_mb": 10,
        "ascii_max_cols": 100,
        "max_style_warnings": 99,
        "layout_print_code_min_px": 6,
    },
}

STYLE_JSON = {
    "captions": {
        "leading_verbs": ["展示", "对比", "拆解", "标注", "追踪", "说明"],
        "vague_trailing": ["过程", "示例", "架构", "图", "机制", "流程"],
        "presets": {
            "strict": {"min_chars": 8, "max_chars": 30, "fail_at": 0},
            "normal": {"min_chars": 6, "max_chars": 35, "fail_at": 30},
            "loose": {"min_chars": 4, "max_chars": 45, "fail_at": 80},
        },
    },
    "diagrams": {"markers": ["┌", "└", "├", "│", "▼", "▲", "→"]},
    "thresholds": {
        "exercises_min_per_chapter": 0,
        "exercises_min_total": 2,
        "index_main_min": 2,
        "index_sub_min": 1,
        "index_see_also_min": 1,
        "glossary_min_entries": 2,
        "chapters_min_cross_refs": 1,
    },
    "quality": {
        "max_avg_sentence": 80,
        "max_long_lines": 200,
        "min_coords_per_chapter": 0,
        "min_chapter_lines": 1,
        "max_chapter_lines": 5000,
        "max_table_rows": 200,
        "min_terms_per_chapter": 0,
        "min_mechanism_depth_pct": 80,
        "max_template_line_ratio": 20.0,
        "max_cross_chapter_template_lines": 0,
        "max_reader_markers": 0,
    },
    "proxy": {
        "overall_min": 80.0,
        "dimension_min": 2.0,
        "architecture_min": 3.0,
        "coverage_min": 3.0,
        "boilerplate_min": 3.0,
        "consistency_violations_max": 0,
        "quality_problems_max": 0,
        "placeholders_max": 0,
        "reader_markers_max": 0,
        "coverage_percent_min": 100.0,
        "book_score_min": 80.0,
        "weight_architecture": 20.0,
        "weight_coverage": 20.0,
        "weight_diagrams": 15.0,
        "weight_traceability": 15.0,
        "weight_depth": 10.0,
        "weight_readability": 10.0,
        "weight_boilerplate": 5.0,
    },
    "generation": {
        "max_packages_per_table": 12,
        "max_classes_per_package": 4,
        "max_api_rows": 20,
        "exercises_per_chapter": 4,
        "checklist_items": 5,
    },
}

LLM_PROVIDER = {
    "providers": {"mock": {"kind": "mock"}},
    "default_provider": "mock",
    "routing": {"scenario": {"summary": "mock"}, "book": {}, "chapter": {}},
}

LLM_SETTINGS = {
    "defaults": {"temperature": 0.3, "max_tokens": 512, "timeout_s": 10, "retries": 0},
    "scenarios": {"summary": {"max_tokens": 256}},
    "books": {},
    "chapters": {},
}

LANGUAGE_JSON = {
    "code": "zh",
    "sections": {
        "guide": "本章导读",
        "summary": "本章小结",
        "exercises": "延伸思考",
        "further": "延展阅读",
    },
    "prompts": {
        "lead": (
            "用一到两句中文写本章导读：本章由源码清单汇总而成，覆盖 {pkgs} 个包、"
            "{lines} 行实现，章节标题为《{title}》。只输出连贯句子，不要列表、标题或代码。"
        ),
        "summary": (
            "用一到两句中文写本章小结：本章覆盖 {pkgs} 个包、{lines} 行，"
            "主要包是 {top}。只输出连贯句子，不要列表、标题或代码。"
        ),
    },
    "exercise": {"hint_prefix": "提示", "review_prefix": "回顾"},
    "terms": {
        "reference_line": "术语参考",
        "glossary_title": "术语表",
        "glossary_link": "back/glossary.md",
    },
    "style": {"sentence_endings": "。！？；", "fullwidth_punctuation": True},
}

CASE_STUDIES_TOML = """
[scenarios.select]
[[scenarios.select.steps]]
component = "入口"
anchor = "§1.1"
decision = "从入口进入示例模块"

[scenarios.commit]
[[scenarios.commit.steps]]
component = "写入"
anchor = "§2.1"
decision = "提交路径的选择"

[scenarios.recover]
[[scenarios.recover.steps]]
component = "恢复"
anchor = "§2.1"
decision = "崩溃后的恢复点"

[headers.select]
heading = "## A.1 案例 A：示例查询"
opening = "示例查询经过的组件。"
figure_prefix = "A"
figure_start = 1

[headers.commit]
heading = "## A.2 案例 B：示例提交流程"
opening = "示例提交流程经过的组件。"
figure_prefix = "A"
figure_start = 7

[headers.recover]
heading = "## A.3 案例 C：示例恢复"
opening = "示例恢复经过的组件。"
figure_prefix = "A"
figure_start = 12
"""

GLOSSARY_TOML = """
skip = ["核心文件", "延展阅读", "待补充"]

[aliases]
"写放大" = "Write Amplification"
"""

CONFIG_JSON = {
    "thresholds": {
        "ascii_max_cols": 100,
        "pdf_max_mb": 12,
        "epub_max_mb": 10,
        "max_style_warnings": 99,
        "coverage_fail_under": 0,
        "exercises_min_per_chapter": 1,
        "exercises_min_total": 2,
        "index_main_min": 2,
        "index_sub_min": 1,
        "index_see_also_min": 1,
        "glossary_min_entries": 2,
        "chapters_min_cross_refs": 1,
    },
    "captions": {
        "leading_verbs": ["展示", "对比", "拆解", "标注", "追踪", "说明"],
        "vague_trailing": ["过程", "示例", "架构", "图", "机制", "流程"],
        "presets": {
            "strict": {"min_chars": 8, "max_chars": 30, "fail_at": 0},
            "normal": {"min_chars": 6, "max_chars": 35, "fail_at": 30},
            "loose": {"min_chars": 4, "max_chars": 45, "fail_at": 80},
        },
    },
    "diagrams": {"markers": ["┌", "└", "├", "│", "▼", "▲", "→"]},
    "sources": {
        "src_main": "../h2/src/main",
        "pom_root": "../h2/pom.xml",
        "languages": ["java"],
        "suffixes": {"java": ".java"},
    },
    "baselines": {
        "ascii": "data/baselines/ascii-baseline.json",
        "source_symbol": "data/baselines/source-symbol-baseline.json",
    },
}

# A new book copies this file verbatim (`core/scaffold.scaffold`), so a fixture
# that scaffolds needs one of its own.
TEMPLATES_TOML = """# 文体模板：章节骨架的文案
map_intro = "第{num}章覆盖 {pkgs} 个包（{sig}）、{lines} 行实现。"

types_intro = "下表每包取前 {take} 个类型。"

types_intro_single = "下表列出 `{top}` 的前 {take} 个类型。"
"""

FILES = {
    "data/templates/templates.toml": TEMPLATES_TOML,
    "data/manuscript/cover.md": COVER_MD,
    "data/manuscript/front/reading-guide.md": FRONT_MD,
    "data/manuscript/ch1-test.md": CHAPTER_1,
    "data/manuscript/ch2-test.md": CHAPTER_2,
    "data/manuscript/back/glossary.md": GLOSSARY_MD,
    "data/manuscript/back/index.md": INDEX_MD,
}


SUBDIRS = ("", "lib", "audit", "manuscript", "render", "ingest", "app", "core")


def resolve_script(script: str, sub: str | None = None) -> str:
    """Locate a delivery script by basename under bookwright/src/python.

    An absolute path is taken as it is: a case that copies a script elsewhere
    runs that copy, since the script resolves its own neighbours from
    ``__file__`` and the copy must not reach back into the repository.

    `sub` names the one package directory to look in. Two scripts share a basename
    (`figures.py` is in both `audit/` and `manuscript/`), and the first match wins, so a
    case that means one of them has to say which.
    """
    if os.path.isabs(script):
        return script
    for name in SUBDIRS if sub is None else (sub,):
        candidate = os.path.join(TOOLS_DIR, name, script)
        if os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError(f"script not found: {script}")


# The lib modules that hold a `_config` (or a `_log`) they read at import time: dropping
# them from `sys.modules` is not enough, because `from lib import _config` answers with the
# package attribute, and that copy still points at the book in force when it was imported.
# `lib._volume` and `lib._source_state` have both shipped that bug (rf-77, rf-80).
BOOK_STATE_MODULES = (
    "_config",
    "_docfiles",
    "_log",
    "_volume",
    "_source_state",
    "_facts",
    "_config_schema",
    "reader",
    "_llm_contract",
    "_baseline",
    "_browser",
    "_editorial",
    "_excerpt",
    "_snapshot",
    "figurequality",
    "metrics",
    "status",
)

# Modules that keep no `_config` of their own but cache something of the book: the channels
# build theirs while importing, the caches key on a book path.
OTHER_STALE_MODULES = (
    "_fsutil",
    "_errors",
    "app",
    "app.cli",
    "app.tui",
    "app.web",
    "app.keys",
    "core",
    "core.actions",
    "core.settings",
    "html_cache",
    "factblocks",
    "epubcheck",
    "render.epubcheck",
)


def stale_modules() -> tuple[str, ...]:
    """Every `sys.modules` key a book switch drops, derived from the one list above.

    Each module is cached under two keys — the bare name a script imports by and the
    `lib.`-prefixed one the package uses — so both are derived, never listed twice.
    """
    keys = {name for module in BOOK_STATE_MODULES for name in (module, f"lib.{module}")}
    return tuple(sorted(keys | set(OTHER_STALE_MODULES)))


# Every `lib._config` module object ever imported in this process. Modules that did
# `from lib import _config` hold one of these; replacing the module in sys.modules
# leaves them bound to a root that may be a deleted fixture. Rebind all generations.
_CONFIG_GENERATIONS: list = []


def _remember_config(module) -> None:
    if module is not None and all(item is not module for item in _CONFIG_GENERATIONS):
        _CONFIG_GENERATIONS.append(module)


def _rebind_generations(root: str) -> None:
    for module in _CONFIG_GENERATIONS:
        try:
            vars(module)["_IMPORT_ROOT"] = root
            vars(module)["_ACTIVE"] = None
        except TypeError:  # pragma: no cover - a non-module stub in a test
            continue


def refresh_config(root: str) -> None:
    """Point lib._config at ``root`` and drop every cached config module."""
    # One substitution, and only for the toolchain tree: a case that hands the loader
    # the tree is asking about *this checkout's book*, because it has no other way to
    # name it. Anything else is taken at its word — a case that hands a directory with
    # no book.toml is asking about an unconfigured book, and the gate must say so
    # rather than silently read production content.
    if os.path.abspath(root) == os.path.abspath(TOOLCHAIN_ROOT):
        root = _book_root()
    _remember_config(sys.modules.get("lib._config"))
    os.environ["BOOK_ROOT"] = root
    for key in stale_modules():
        sys.modules.pop(key, None)
    # `from lib import _config` returns the *attribute*, not the module found in
    # sys.modules: dropping the cache without dropping the attribute hands the next
    # module the copy bound to the previous book (rf-77 and rf-80 both came from this).
    lib = sys.modules.get("lib")
    if lib is not None:
        for attribute in BOOK_STATE_MODULES:
            if hasattr(lib, attribute):
                delattr(lib, attribute)
    # Re-import the config *here*, while `BOOK_ROOT` still names this book: a module that
    # resolves `lib._config` on use rather than at import (`lib._lazy`) would otherwise
    # import it after the caller restores the environment, binding the checkout instead.
    module = importlib.import_module("lib._config")
    _remember_config(module)
    _rebind_generations(vars(module)["_IMPORT_ROOT"])
    try:
        import _isolation

        _isolation.install_config_redirect(module)
        for old in _CONFIG_GENERATIONS:
            _isolation.install_config_redirect(old)
    except ImportError:  # pragma: no cover - helper always present in src/test
        pass


def drop_stale_book_env() -> None:
    """Forget a `BOOK_ROOT` — and the config cached against it — when it names no book.

    Every fixture book lives in a temporary directory, and a case that leaks the
    variable (or its own book) leaves the next case pointing at a removed tree. A
    value that does not name a book is not a selection, so it is dropped rather than
    carried into the next case. The cached `lib._config` goes with it: its
    `_IMPORT_ROOT` is frozen at import, so a module imported while the variable was
    stale re-raises on every later `current()` even after the variable is gone.
    """
    root = os.environ.get("BOOK_ROOT") or ""
    books = _books_module()
    if root and not books.config_file_of(root):
        os.environ.pop("BOOK_ROOT", None)
    module = sys.modules.get("lib._config")
    _remember_config(module)
    bound = getattr(module, "_IMPORT_ROOT", "")
    if module is not None and bound and not books.config_file_of(bound):
        # Clearing every generation of the module in place makes the next `current()`
        # rediscover instead of re-raising for a removed tree, including modules that
        # imported an older generation by name.
        discovered = vars(module)["discover_root"]()
        vars(module)["_ACTIVE"] = None
        vars(module)["_IMPORT_ROOT"] = discovered
        _rebind_generations(discovered)
        sys.modules.pop("lib._config", None)
        lib = sys.modules.get("lib")
        if lib is not None and hasattr(lib, "_config"):
            delattr(lib, "_config")


def build_book(root: str, *, extra: dict[str, str] | None = None) -> str:
    """Materialise the fixture book under ``root`` and return the root path."""
    os.makedirs(os.path.join(root, "dist"), exist_ok=True)
    os.makedirs(os.path.join(root, "docs", "managements"), exist_ok=True)
    os.makedirs(os.path.join(root, "tools"), exist_ok=True)
    config_dir = os.path.join(root, "data", "book")
    os.makedirs(config_dir, exist_ok=True)
    with open(os.path.join(config_dir, "book.toml"), "w", encoding="utf-8") as fh:
        fh.write(BOOK_TOML)
    policy_dir = os.path.join(root, "data", "config")
    os.makedirs(policy_dir, exist_ok=True)
    for name, payload in (("base.json", BASE_JSON), ("style.json", STYLE_JSON)):
        with open(os.path.join(policy_dir, name), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
    for name, payload in (("llm_provider.json", LLM_PROVIDER), ("llm_settings.json", LLM_SETTINGS)):
        with open(os.path.join(policy_dir, name), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
    language_dir = os.path.join(root, "data", "language")
    os.makedirs(language_dir, exist_ok=True)
    with open(os.path.join(language_dir, "zh.json"), "w", encoding="utf-8") as fh:
        json.dump(LANGUAGE_JSON, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(config_dir, "case-studies.toml"), "w", encoding="utf-8") as fh:
        fh.write(CASE_STUDIES_TOML)
    with open(os.path.join(config_dir, "glossary.toml"), "w", encoding="utf-8") as fh:
        fh.write(GLOSSARY_TOML)
    for rel, text in {**FILES, **(extra or {})}.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    return root


def child_env(root: str) -> dict:
    """Environment for a fixture run: its own book, its own log directory.

    Tests exercise error paths, and those paths write to the log. Pointing the log at
    the fixture book keeps the repository's log file to what production runs wrote,
    while still letting a test assert that a line was written at all.
    """
    return {**os.environ, "BOOK_ROOT": root, "BOOK_LOG_DIR": os.path.join(root, "logs")}


def run(root: str, script: str, *args: str) -> subprocess.CompletedProcess:
    """Run a delivery script against the fixture book."""
    env = child_env(root)
    return subprocess.run(
        [sys.executable, resolve_script(script), *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=root,
        check=False,
    )


def run_inproc(root: str, script: str, *args: str) -> tuple[int, str]:
    """Run a delivery script in this process (coverage-friendly).

    Returns ``(exit_code, captured_output)``. Module-level path constants are
    re-read by clearing ``_config`` from ``sys.modules`` first.
    """
    import contextlib
    import io
    import runpy

    ensure_tools_path()

    # every `BOOK_*` variable an in-process run might set is restored afterwards: a
    # script run as __main__ sets its own (a gate run names its log directory), and a
    # variable that survives would redirect the next case's logging
    previous_env = {k: v for k, v in os.environ.items() if k.startswith("BOOK_")}
    previous_root = os.environ.get("BOOK_ROOT")
    previous_log = os.environ.get("BOOK_LOG_DIR")
    # in-process runs share this process's log settings, so point them at the
    # fixture book as well or the case writes into the repository's log
    os.environ["BOOK_LOG_DIR"] = os.path.join(root, "logs")
    previous_argv = sys.argv[:]
    refresh_config(root)
    sys.argv = [script, *args]
    buffer = io.StringIO()
    code = 0
    try:
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
            runpy.run_path(resolve_script(script), run_name="__main__")
    except SystemExit as exc:
        # `sys.exit("error: ...")` carries its message in the code; a subprocess
        # would have printed it to stderr, so print it here too — otherwise the
        # message is lost and the case can only assert "non-zero".
        if isinstance(exc.code, str):
            buffer.write(exc.code + "\n")
        code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    finally:
        for key in [k for k in os.environ if k.startswith("BOOK_") and k not in previous_env]:
            os.environ.pop(key, None)
        for key, value in previous_env.items():
            os.environ[key] = value
        sys.argv = previous_argv
        if previous_root is None:
            os.environ.pop("BOOK_ROOT", None)
        else:
            os.environ["BOOK_ROOT"] = previous_root
        if previous_log is None:
            os.environ.pop("BOOK_LOG_DIR", None)
        else:
            os.environ["BOOK_LOG_DIR"] = previous_log
        for key in (
            "_config",
            "lib._config",
            "lib._log",
            "_log",
            "app",
            "app.cli",
            "app.tui",
            "app.web",
            "app.keys",
            "core",
            "core.actions",
            "core.settings",
        ):
            sys.modules.pop(key, None)
        lib_mod = sys.modules.get("lib")
        if lib_mod is not None and hasattr(lib_mod, "_config"):
            delattr(lib_mod, "_config")
        _rebind_generations(
            vars(_CONFIG_GENERATIONS[-1])["discover_root"]() if _CONFIG_GENERATIONS else ""
        )
    return code, buffer.getvalue()


def _active_config():
    """The process config in force, or None when no book can be resolved yet."""
    try:
        return __import__("lib._config", fromlist=["current"]).current()
    except Exception:
        return None


def _restore_config(previous) -> None:
    """Rebind the active book, best effort: restoring is not worth a test error.

    The log directory follows: with the repository book active again, the next log line
    would land in `bookwright/logs/` and the suite's own isolation check reports that as a
    write into production.
    """
    if previous is None:
        return
    try:
        __import__("lib._config", fromlist=["reset"]).reset(previous)
        os.environ["BOOK_LOG_DIR"] = os.path.join(_ISOLATION_DIR or tempfile.mkdtemp(), "logs")
    except Exception:
        pass


def load_module(root: str, name: str, sub: str | None = None):
    """Import (or re-import) a delivery module with BOOK_ROOT pointed at root.

    `sub` is `resolve_script`'s: the directory the module has to come from, for the
    basename two scripts share.
    """
    ensure_tools_path()
    previous_root = os.environ.get("BOOK_ROOT")
    previous_log = os.environ.get("BOOK_LOG_DIR")
    os.environ["BOOK_LOG_DIR"] = os.path.join(root, "logs")
    refresh_config(root)
    try:
        sys.modules.pop(name, None)
        module_path = resolve_script(name + ".py", sub)
        spec = importlib.util.spec_from_file_location(name, module_path)
        if spec is None or spec.loader is None:  # pragma: no cover - unreadable file
            raise ImportError(f"cannot load {name} from {module_path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except SystemExit:
            # a delivery script runs its gate at import time; loading it to reach a
            # helper must not turn the gate's verdict into a test error
            pass
        try:
            import _isolation

            _isolation.install_check_runner_redirect(module)
        except ImportError:  # pragma: no cover - helper always present in src/test
            pass
        return module
    finally:
        if previous_root is None:
            os.environ.pop("BOOK_ROOT", None)
        else:
            os.environ["BOOK_ROOT"] = previous_root
        if previous_log is None:
            os.environ.pop("BOOK_LOG_DIR", None)
        else:
            os.environ["BOOK_LOG_DIR"] = previous_log


def cleanup(root: str) -> None:
    shutil.rmtree(root, ignore_errors=True)


def digest(path: str) -> str:
    """sha256 of a file, for asserting a run left it byte-identical."""
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()
