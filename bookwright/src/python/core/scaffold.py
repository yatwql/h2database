#!/usr/bin/env python3
"""Scaffold a new book (or a translation) from the current one's structure.

Creates a directory containing the four document-side files with the right
division of responsibility:

  data/book/book.toml   structure: identity, paths, chapter list, titles,
                     numbering, coverage, package mapping
  data/templates/templates.toml   prose: narrative templates (placeholders kept)
  data/language/<code>.json    labels: section names, exercise hints, term line
  data/config/style.json       rules: thresholds and vocabulary (starting point)
  data/config/base.json        infrastructure: language suffixes, logging, budgets

Usage:
  python core/scaffold.py ../my-book --title "My Book"
  python core/scaffold.py ../translation --lang en --title "My Book (EN)"
  python core/scaffold.py ../copy --from-manuscript   # also copy chapters
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil

BOOK_TOML_TEMPLATE_FILE = "book.toml.tmpl"
BASELINE_KINDS = ("accepted", "counts", "records")


# Tests patch this attribute to supply a template without touching the package;
# the packaged file itself is read lazily so a packaging hole fails where it is
# used, not while importing the scaffold module.
BOOK_TOML_TEMPLATE: str | None = None


def _read_book_template() -> str:
    """The generic book.toml template shipped in the default package."""
    path = _config.default_path(BOOK_TOML_TEMPLATE_FILE)
    try:
        return _fsutil.read_text(path)
    except (_errors.ToolError, OSError) as exc:
        raise SystemExit(f"error: cannot read book template {path}: {exc}") from exc


def book_toml_template() -> str:
    """The book.toml template in force: patched constant, else the packaged file."""
    if BOOK_TOML_TEMPLATE is not None:
        return BOOK_TOML_TEMPLATE
    return _read_book_template()


def baseline_manifest() -> dict:
    """The packaged baseline manifest: schema, note and seed definitions."""
    path = _config.default_path("baselines", "manifest.json")
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (_errors.ToolError, OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"error: invalid baseline manifest {path}: {exc}") from exc
    seeds = payload.get("seeds") if isinstance(payload, dict) else None
    if not isinstance(seeds, list) or payload.get("schema") != 1:
        raise SystemExit(f"error: invalid baseline manifest {path}: schema/seeds missing")
    for seed in seeds:
        if not _valid_seed(seed):
            raise SystemExit(f"error: invalid baseline manifest {path}: bad seed {seed!r}")
    return payload


def baseline_seeds() -> list[dict]:
    """Book-agnostic baseline seed definitions from the default package."""
    return list(baseline_manifest()["seeds"])


def _valid_seed(seed: object) -> bool:
    if not isinstance(seed, dict):
        return False
    name = str(seed.get("file") or "")
    data = seed.get("data")
    return bool(
        name.endswith(".json")
        and os.path.basename(name) == name
        and isinstance(seed.get("gate"), str)
        and seed.get("gate")
        and seed.get("kind") in BASELINE_KINDS
        and isinstance(seed.get("keyed_by"), str)
        and seed.get("keyed_by")
        and isinstance(data, dict)
        and all(value in ({}, [], "") for value in data.values())
    )


def _baseline_payload(manifest_note: str, seed: dict) -> str:
    payload = {
        "schema": 1,
        "gate": seed["gate"],
        "kind": seed["kind"],
        "keyed_by": seed["keyed_by"],
        "note": manifest_note,
        "seeded": True,
    }
    payload.update(seed.get("data") or {})
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


COVER_MD = """# {title}

> 版本 v0.1 · {date} · 0 行

**作者：**
**联系邮箱：**

## 源代码信息

| 项目 | 数据 |
|------|------|
| 源码版本 | {{{{source_version}}}} |
| 源文件数 | {{{{source_files}}}} |
| 源码行数 | {{{{source_lines}}}} |
| 测试文件数 | {{{{test_files}}}} |
| 测试行数 | {{{{test_lines}}}} |
| 代码总规模 | {{{{source_total}}}} |
| 源码变更 | {{{{source_changed}}}} |
"""

CHAPTER_MD = """<!-- scaffold:placeholder -->
# 第1章 {title} Overview

> **本章导读**：本章介绍……

## 1.1 模块版图

（分析后由 ingest/chapters.py 生成版图、坐标与阅读路径；此处可写导读。）

## 1.9 本章小结

## 1.10 常见误区

- **误区**：（读者容易先入为主的理解）
  **为什么**：（源码里的实际做法，附 `文件:行号` 或 `Class.method(`）

## 1.11 延伸思考

## 1.12 延展阅读
"""


def _language_pack(code: str) -> dict:
    # Packaged first: a new book must not inherit whatever the current tree happens
    # to have edited, or "which book was open" becomes part of the new book.
    source = _config.default_path("language", "zh.json")
    if not os.path.isfile(source):
        tree = os.path.dirname(os.path.dirname(policy_dir()))
        source = os.path.join(tree, "data", "language", "zh.json")
    try:
        pack = json.loads(_fsutil.read_text(source))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"error: invalid language pack {source}: {exc}") from exc
    pack["code"] = code
    return pack


def _rel(path: str) -> str:
    """Path of ``path`` relative to the book root (posix separators)."""
    return os.path.relpath(path, _config.TOOLCHAIN_ROOT).replace(os.sep, "/")


def rel_paths(target: str) -> dict[str, str]:
    """Where each part of a new book goes, relative to ``target``.

    A book in a container (`data/books/<name>/`) carries only what `[paths]` names:
    its configuration sits at `book/book.toml`, the manuscript next to it, and the
    policy, language packs and templates stay with the tree. Everywhere else the
    standard layout applies and the values follow the active book.
    """
    if _config.container_dir(_config.tree_root_of(target)).rstrip(os.sep) == os.path.dirname(
        os.path.abspath(target)
    ):
        shared = os.path.relpath(_config.tree_root_of(target), os.path.abspath(target))
        return {
            "manuscript": "manuscript",
            "book": "meta",
            "templates": os.path.join("meta", "templates"),
            "config": os.path.join("meta", "config"),
            "language": os.path.join(shared, "data", "language"),
            "docs": os.path.join(shared, "docs"),
            "library": "..",
            "baselines": "baselines",
        }
    return {
        "manuscript": _rel(_config.MANUSCRIPT_DIR),
        "book": _rel(os.path.dirname(_config.CONFIG_PATH)),
        "templates": _rel(_config.template_dir()),
        "config": _rel(os.path.dirname(_config.BASE_POLICY_PATH)),
        "language": _rel(_config.LANGUAGE_DIR),
        "docs": _rel(_config.DOCS_DIR),
        "library": "..",
        "baselines": "baselines",
    }


def policy_dir() -> str:
    """The tree's `data/config`, resolved without parsing the policy files.

    Reading `_config.config_path(...)` builds the active book's `Config`, which
    parses `base.json`/`style.json` — and the two refusals below exist precisely
    because one of them may be broken. The directory is a path question, not a
    policy question, so it is answered without the parse.
    """
    try:
        return os.path.dirname(_config.config_path("base.json"))
    except _config.ConfigError:
        tree = _config.tree_root_of(_config.resolve_book_root())
        return os.path.join(tree, "data", "config")


def template_source() -> str:
    """The prose template to copy into a new book, preferring the packaged default.

    Falls back to the tree copy when the packaged file is absent. Same reason as
    `policy_dir()`: the active book's `Config` is not built here, so a book whose
    policy file will not parse can still be reported by name instead of failing at
    an unrelated line.
    """
    packaged = _config.default_path("templates.toml")
    if os.path.isfile(packaged):
        return packaged
    candidate = os.path.join(os.path.dirname(policy_dir()), "templates", "templates.toml")
    return candidate if os.path.isfile(candidate) else packaged


def _base_config() -> dict:
    """Infrastructure config for the new book (paths, logging, budgets)."""
    source = _config.default_path("base.json")
    try:
        current = json.loads(_fsutil.read_text(source))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"error: invalid base config {source}: {exc}") from exc
    current["sources"] = {
        # Suffixes come from the packaged default so adding an adapter updates one table.
        "suffixes": dict((current.get("sources") or {}).get("suffixes") or {}),
    }
    current.setdefault("logging", {"level": "INFO", "dir": "logs", "retention_days": 14})
    return current


# Sentence-length anchors per script family. A translation needs its own numbers:
# what reads long in Chinese reads fine in English and vice versa.
PROSE_ANCHORS = {
    "cjk": {
        "avg_sentence_good": 28,
        "avg_sentence_bad": 45,
        "long_ratio_good": 9,
        "long_ratio_bad": 31,
        "bullet_good": 12,
        "bullet_bad": 60,
    },
    "latin": {
        "avg_sentence_good": 18,
        "avg_sentence_bad": 30,
        "long_ratio_good": 12,
        "long_ratio_bad": 36,
        "bullet_good": 18,
        "bullet_bad": 45,
    },
}
CJK_LANGS = ("zh", "ja", "ko")


def _script_family(lang: str) -> str:
    return "cjk" if lang.split("-")[0].lower() in CJK_LANGS else "latin"


def style_for(lang: str) -> dict:
    """A fresh style.json for the new book: same schema, no inherited vocabulary.

    Structure (sections, keys) comes from the packaged style.json so the schema gate
    keeps passing; everything book- or language-specific is reset: terminology, banned
    link text, phrase lists, per-book thresholds and the prose anchors for the target
    script family. Generic toolchain limits stay as packaged.
    """
    source = _config.default_path("style.json")
    try:
        style = json.loads(_fsutil.read_text(source))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"error: invalid style config {source}: {exc}") from exc

    style["_note"] = f"style.json for a new book ({lang}); thresholds are a starting point"
    family = _script_family(lang)
    prose = style.setdefault("prose", {})
    prose.update(PROSE_ANCHORS[family])

    rules = style.setdefault("style_rules", {})
    rules["terminology"] = []  # book-specific synonyms: start empty
    rules["banned_link_text"] = []
    if family != "cjk":
        # Phrase lists below were written for Chinese prose; an English book must
        # not inherit them or every caption would be flagged.
        for key in ("leading_verbs", "vague_trailing"):
            if isinstance(style.get("captions"), dict):
                style["captions"][key] = []
    depth = style.setdefault("content_depth", {})
    depth["glossary_ignore"] = []
    if isinstance(style.get("thresholds"), dict):
        style["thresholds"] = {}
    return style


def _write_baseline_files(write, rel) -> None:
    manifest = baseline_manifest()
    note = str(manifest.get("note") or "")
    folder = rel.get("baselines", "baselines")
    for seed in baseline_seeds():
        write(f"{folder}/{seed['file']}", _baseline_payload(note, seed))


def _write_book_files(
    write, rel, target, title, slug, lang, source_lang, base_config, style_config
) -> None:
    write(
        f"{rel['book']}/book.toml",
        book_toml_template().format(
            title=title,
            slug=slug,
            manuscript=rel["manuscript"],
            book=rel["book"],
            languages=json.dumps([source_lang] if source_lang else []),
            docs=rel.get("docs", "docs"),
            templates=rel.get("templates", "templates"),
            library=rel.get("library", ".."),
            template_version=_config.template_version(),
        ),
    )
    write(f"{rel['templates']}/templates.toml", _fsutil.read_text(template_source()))
    write(
        f"{rel['language']}/{lang}.json",
        json.dumps(_language_pack(lang), ensure_ascii=False, indent=2) + "\n",
    )
    write(f"{rel['book']}/content-process.md", content_process_text(target, slug))
    write(
        f"{rel['config']}/base.json", json.dumps(base_config, ensure_ascii=False, indent=2) + "\n"
    )
    write(
        f"{rel['config']}/style.json", json.dumps(style_config, ensure_ascii=False, indent=2) + "\n"
    )
    _write_baseline_files(write, rel)
    write(
        f"{rel['manuscript']}/cover.md",
        COVER_MD.format(title=title, date=__import__("datetime").date.today().isoformat()),
    )
    write(f"{rel['manuscript']}/ch1-topic.md", CHAPTER_MD.format(title=title))
    write(f"{rel['manuscript']}/front/.keep", "")
    write(
        f"{rel['manuscript']}/back/glossary.md",
        "# 术语表\n\n<!-- 章节生成后由源码清单补全条目；人工条目保留。 -->\n\n## A\n",
    )
    write(f"{rel['manuscript']}/back/index.md", "# 索引\n\n## A\n")


def scaffold(
    target: str, title: str, lang: str, copy_manuscript: bool, source_lang: str = ""
) -> list[str]:
    """Create the four document-side files (and optionally the chapters)."""
    target = os.path.abspath(target)
    created: list[str] = []
    slug = os.path.basename(target.rstrip(os.sep)) or "book"
    # The two refusals run first: they name the file that will not parse, and the
    # layout question below needs the active book's configuration to answer.
    base_config = _base_config()
    style_config = style_for(lang)
    rel = rel_paths(target)

    def write(rel: str, text: str) -> None:
        path = os.path.join(target, rel)
        _fsutil.ensure_dir(path)
        if os.path.exists(path):
            return
        _fsutil.write_text(path, text)
        created.append(rel)

    _write_book_files(write, rel, target, title, slug, lang, source_lang, base_config, style_config)
    for folder in ("baselines", "state", "tmp", "cache", "dist", "srcref"):
        _fsutil.ensure_dir(os.path.join(target, folder, "x"))

    if copy_manuscript:
        source_dir = _config.MANUSCRIPT_DIR
        try:
            names = sorted(os.listdir(source_dir))
        except OSError as exc:
            raise SystemExit(f"error: cannot list {source_dir}: {exc}") from exc
        for name in names:
            src = os.path.join(source_dir, name)
            dst = os.path.join(target, *rel["manuscript"].split("/"), name)
            if os.path.isfile(src) and not os.path.exists(dst):
                _fsutil.write_text(dst, _fsutil.read_text(src))
                created.append(f"{rel['manuscript']}/{name}")
    return created


def is_repository(source: str) -> bool:
    """Whether the source is a git URL rather than a directory."""
    text = source.strip()
    return "://" in text or text.startswith("git@")


def set_source(book_root: str, source: str) -> str:
    """Record what the new book analyses: a repository, or a directory.

    A repository is cloned into ``srcref`` later (``fetch_source.py``); a directory is
    referenced where it lives. Either way the value belongs in the book's own
    ``[sources]`` table, which is the file that makes this directory a book.
    """
    source = source.strip()
    if not source:
        return ""
    key = "repo" if is_repository(source) else "src_main"
    value = (
        source
        if is_repository(source)
        else os.path.abspath(os.path.join(_config.current().root, source))
        if not os.path.isabs(source)
        else source
    )
    rel = rel_paths(book_root)
    path = os.path.join(book_root, rel["book"], "book.toml")
    text = _fsutil.read_text(path)
    _fsutil.write_text(path, _with_source_line(text, key, f"{key} = {json.dumps(value)}"))
    return f"{key} = {value}"


def record_src_main(book_root: str, source_path: str) -> str:
    """Point an existing book's ``[sources].src_main`` at a tree (e.g. a clone)."""
    rel = rel_paths(book_root)
    path = os.path.join(book_root, rel["book"], "book.toml")
    value = os.path.relpath(os.path.abspath(source_path), os.path.abspath(book_root))
    text = _fsutil.read_text(path)
    _fsutil.write_text(path, _with_source_line(text, "src_main", f"src_main = {json.dumps(value)}"))
    return value


def set_languages(book_root: str, languages: list[str]) -> str:
    """Record the source languages a book analyses in ``[sources].languages``."""
    rel = rel_paths(book_root)
    path = os.path.join(book_root, rel["book"], "book.toml")
    value = json.dumps([str(language) for language in languages], ensure_ascii=False)
    text = _fsutil.read_text(path)
    _fsutil.write_text(path, _with_source_line(text, "languages", f"languages = {value}"))
    return value


def set_package_prefix(book_root: str, prefix: str) -> str:
    """Record the package prefix the analysed tree declares in ``[sources]``."""
    rel = rel_paths(book_root)
    path = os.path.join(book_root, rel["book"], "book.toml")
    value = json.dumps(str(prefix or "").strip(), ensure_ascii=False)
    text = _fsutil.read_text(path)
    _fsutil.write_text(path, _with_source_line(text, "package_prefix", f"package_prefix = {value}"))
    return value


def _with_source_line(text: str, key: str, line: str) -> str:
    """Set one key inside `[sources]`, replacing a placeholder rather than doubling it.

    The scaffold writes `[sources]` with empty values, and TOML refuses the same key
    twice, so recording a tree has to overwrite the line that is already there.
    """
    lines = text.splitlines()
    header = next((i for i, row in enumerate(lines) if row.strip() == "[sources]"), -1)
    if header < 0:
        return text.rstrip("\n") + f"\n\n[sources]\n{line}\n"
    end = next(
        (i for i in range(header + 1, len(lines)) if lines[i].lstrip().startswith("[")),
        len(lines),
    )
    for index in range(header + 1, end):
        if lines[index].split("=", 1)[0].strip() == key:
            lines[index] = line
            break
    else:
        lines.insert(header + 1, line)
    return "\n".join(lines) + "\n"


CONTENT_WORKFLOW = """# One book's content gates, in its own job.
#
# Separate from the toolchain's own workflow on purpose: its release is judged by the
# toolchain's own gates, and a book that reads badly must not block it. This job is
# scoped to one book's files and runs `scripts/check-book.sh`, the same command a writer
# runs locally \u2014 so a red here says something about this manuscript and nothing else.
name: Book content ({slug})

on:
  push:
    branches: [master, dev]
    paths:
      - "{tool}/books/{slug}/**"
      - "{tool}/src/python/audit/**"
      - "{tool}/src/python/manuscript/**"
      - "{tool}/src/python/lib/**"
      - "{tool}/src/python/core/**"
      - "{tool}/data/config/**"
  pull_request:
    paths:
      - "{tool}/books/{slug}/**"
      - "{tool}/src/python/audit/**"
      - "{tool}/src/python/manuscript/**"
      - "{tool}/src/python/lib/**"
      - "{tool}/src/python/core/**"
      - "{tool}/data/config/**"
  workflow_dispatch:

concurrency:
  group: content-{slug}-${{{{ github.ref }}}}
  cancel-in-progress: false

jobs:
  content:
    name: Content gates
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      BOOK_ALLOW_SYSTEM_PYTHON: \"1\"
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: \"3.13\"
          cache: pip
          cache-dependency-path: {tool}/requirements-dev.txt
      - run: python -m pip install -r {tool}/requirements-dev.txt
      - name: declared source tree
        # A book whose source is a remote repo clones it here; a local-tree book is a no-op.
        working-directory: {tool}
        run: python src/python/core/fetch_source.py --if-configured
      - name: content gates
        working-directory: {tool}
        run: ./scripts/check-book.sh
"""


def content_workflow_path(book_root: str) -> str:
    """Where a book's content job lives: the repository's workflow directory.

    A book outside a repository has no workflow directory, and then there is nothing to
    write: the file would be a YAML nobody runs.
    """
    probe = os.path.abspath(book_root)
    while True:
        candidate = os.path.join(probe, ".github", "workflows")
        if os.path.isdir(candidate):
            return os.path.join(candidate, f"book-{os.path.basename(book_root)}-content.yml")
        parent = os.path.dirname(probe)
        if parent == probe:
            return ""
        probe = parent


def content_process_text(book_root: str, slug: str) -> str:
    """The book's own process note, from the default template.

    The toolchain never writes a book's process into its own documents: how that book is
    edited and which gates it runs is the book's business, and a checkout serving a
    different book must not carry this one's rules. The template states the generic order
    (read the judgement map, run the four questions, then the book's gates) and names the
    two files it can: the content entry point and this book's workflow.
    """
    workflow = content_workflow_path(book_root)
    named = os.path.basename(workflow) if workflow else "（这本书还没有自己的 workflow）"
    text = _fsutil.read_text(_config.default_path("content-process.md"))
    return text.replace("{content_workflow}", named)


def write_content_workflow(book_root: str) -> str:
    """Give a new book its own content job; returns the path written, '' when none.

    Written once and never overwritten: the job is the book's own file to edit, and a
    scaffold run must not throw away the paths someone narrowed by hand.
    """
    slug = os.path.basename(os.path.abspath(book_root))
    path = content_workflow_path(book_root)
    if not path or os.path.exists(path):
        return ""
    _fsutil.ensure_dir(path)
    # the toolchain's own directory name, never a literal: the same template scaffolds a
    # checkout that renamed it
    tool = os.path.basename(_config.TOOLCHAIN_ROOT.rstrip(os.sep))
    _fsutil.write_text(path, CONTENT_WORKFLOW.format(slug=slug, tool=tool))
    return path


def default_library_dir() -> str:
    """The active book's library directory, or the checkout container without one."""
    try:
        return _config.Config().library_dir()
    except _config.ConfigError:
        from lib import _books

        from core import book_choice

        return _books.container_dir(book_choice.tree_root())


def known_languages() -> list[str]:
    """Source languages the tree declares suffix rules for."""
    return sorted((_base_config().get("sources") or {}).get("suffixes", {}))


def slug_for(name: str) -> str:
    """Directory-name default derived from a book title."""
    slug = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in name.strip().lower())
    return slug.strip("-") or "book"


def _encodable(label: str, value: str) -> None:
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError(f"{label}包含无法识别的字符，请重新输入") from exc


def _new_book_identity(name: str, slug: str, source_lang: str) -> tuple[str, str, str]:
    name = name.strip()
    if not name:
        raise ValueError("书名不能为空")
    _encodable("书名", name)
    slug = slug.strip() if slug.strip() else slug_for(name)
    _encodable("目录名", slug)
    if os.sep in slug or (os.altsep and os.altsep in slug) or slug in (".", ".."):
        raise ValueError(f"非法目录名：{slug}")
    languages = known_languages()
    if source_lang:
        source_lang = source_lang.strip().lower()
        _encodable("编程语言", source_lang)
        if source_lang not in languages:
            raise ValueError(f"未知编程语言：{source_lang}（可选 {', '.join(languages)}）")
    return name, slug, source_lang


def create_book(
    name: str,
    source: str = "",
    base_dir: str = "",
    slug: str = "",
    source_lang: str = "",
) -> tuple[str, list[str]]:
    """Create a sibling book under the active book's library; returns (root, created).

    The default base is the library (`books/`), never the active book's own
    directory: a new book is its own directory, not a child of the current one.
    """
    name, slug, source_lang = _new_book_identity(name, slug, source_lang)
    if source:
        _encodable("源码路径", source)
    base = base_dir or default_library_dir()
    target = os.path.abspath(os.path.join(base, slug))
    if os.path.exists(target):
        raise ValueError(f"目录已存在：{target}")
    try:
        created = scaffold(target, name, "zh", copy_manuscript=False, source_lang=source_lang)
        workflow = write_content_workflow(target)
        if workflow:
            created.append(workflow)
        recorded = set_source(target, source)
        if recorded:
            created.append(recorded)
    except Exception:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return target, created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("target", help="directory for the new book")
    parser.add_argument("--title", default="New Book", help="book title")
    parser.add_argument("--lang", default="zh", help="language code for the pack")
    parser.add_argument(
        "--from-manuscript",
        action="store_true",
        help="also copy the current chapters as a starting point",
    )
    args = parser.parse_args(argv)

    created = scaffold(args.target, args.title, args.lang, args.from_manuscript)
    if not created:
        print(f"{args.target}: nothing created (files already exist)")
        return 0
    print(f"created {len(created)} file(s) under {args.target}:")
    for name in created:
        print(f"  {name}")
    print(
        "\nnext: point book.toml [sources].src_main at your source tree, then run bookctl analyze"
    )
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
