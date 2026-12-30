#!/usr/bin/env python3
"""Rebuild the active book from the packaged defaults.

What a person chose about a book is kept: its title, directory name, source
repository/path, source languages and the clone under ``srcref``. Everything else
— configuration, templates, language pack, baseline seeds, ``book.toml`` chapter
mapping, manuscript, state, tmp, cache and dist — is removed and regenerated from
``lib/_defaults`` through ``core/scaffold.py``. The result is a fresh placeholder
book ready for ``analyze-llm`` (TUI ``1-1``).

The operation refuses without ``force`` and only acts on the active book. The
clone is moved aside before the rewrite and the old book is restored when any step
fails, so a broken rebuild never deletes the book.

Usage:
  python core/rebuild_book.py --force [--json]

Exit codes:
  0  the book was rebuilt
  2  refused, or the rebuild failed and the previous book was restored
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors

from core import scaffold

# Entries a single-book toolchain checkout keeps when the book root is the tree root:
# they are the toolchain or the repository, not book content. A book-private root
# (``books/<slug>/``) has none of these except VCS metadata, which is never removed.
TREE_ENTRIES = frozenset(
    {
        "src",
        "scripts",
        "docs",
        "books",
        "tools",
        "logs",
        "test-reports",
        "node_modules",
        ".git",
        ".github",
        ".githooks",
        ".venv",
        ".pytest_cache",
        ".ruff_cache",
        ".coverage",
        "README.md",
        "CLAUDE.md",
        "pyproject.toml",
        "pyrightconfig.json",
        "requirements.txt",
        "requirements-dev.txt",
        "data",
    }
)
PROTECTED_ALWAYS = frozenset({".git", ".github", ".githooks"})


class RebuildError(RuntimeError):
    """The rebuild request was refused or could not be completed safely."""


def _inside(path: str, root: str) -> bool:
    path = os.path.abspath(path)
    root = os.path.abspath(root)
    return path == root or path.startswith(root + os.sep)


def _remove_path(path: str) -> None:
    if os.path.islink(path) or os.path.isfile(path):
        os.unlink(path)
    elif os.path.isdir(path):
        shutil.rmtree(path)


def _collapse(paths: list[str], root: str) -> list[str]:
    """Drop descendants of another target and paths outside the book root."""
    ordered = sorted(
        {os.path.abspath(path) for path in paths if _inside(path, root) and path != root},
        key=len,
    )
    kept: list[str] = []
    for path in ordered:
        if any(path == parent or path.startswith(parent + os.sep) for parent in kept):
            continue
        kept.append(path)
    return kept


def _configured_path(cfg, root: str, key: str, default: str) -> str:
    rel = (cfg.cfg.get("paths") or {}).get(key) or default
    return os.path.abspath(os.path.join(root, str(rel)))


def _source_fields(cfg) -> tuple[str, str, list[str]]:
    repo = str(cfg.source_repo() or "").strip()
    src_main = str(cfg.sources.get("src_main") or "").strip()
    languages = [str(language) for language in cfg.source_languages()]
    return repo, src_main, languages


def _remove_targets(cfg, root: str, rel: dict[str, str], private: bool) -> list[str]:
    if private:
        return [
            os.path.join(root, name) for name in os.listdir(root) if name not in PROTECTED_ALWAYS
        ]
    targets = {
        cfg.book_dir(),
        cfg.manuscript_dir,
        cfg.baseline_dir(),
        cfg.template_dir(),
        cfg.templates_path,
        cfg.config_path("base.json"),
        cfg.config_path("style.json"),
        os.path.join(cfg.language_dir, f"{cfg.language_code}.json"),
        os.path.join(root, rel["baselines"]),
        os.path.join(root, "baselines"),
        os.path.join(root, "manuscript"),
        os.path.join(root, "meta"),
        os.path.join(root, "state"),
        os.path.join(root, "tmp"),
        os.path.join(root, "cache"),
        os.path.join(root, "dist"),
    }
    for key, default in (("state", "state"), ("tmp", "tmp"), ("cache", "cache"), ("dist", "dist")):
        targets.add(_configured_path(cfg, root, key, default))
    for name in os.listdir(root):
        if name not in TREE_ENTRIES:
            targets.add(os.path.join(root, name))
    return sorted(targets)


def _new_book_paths(root: str, rel: dict[str, str], language_code: str) -> set[str]:
    """Paths ``scaffold.scaffold`` may write into ``root``, for failure cleanup."""
    paths = {
        os.path.join(root, rel["book"]),
        os.path.join(root, rel["manuscript"]),
        os.path.join(root, rel["templates"]),
        os.path.join(root, rel["baselines"]),
        os.path.join(root, rel["config"], "base.json"),
        os.path.join(root, rel["config"], "style.json"),
        os.path.join(root, rel["language"], f"{language_code}.json"),
        os.path.join(root, "state"),
        os.path.join(root, "tmp"),
        os.path.join(root, "cache"),
        os.path.join(root, "dist"),
        os.path.join(root, "baselines"),
        os.path.join(root, "srcref"),
    }
    return {os.path.abspath(path) for path in paths}


def _restore_sources(root: str, repo: str, src_main: str, languages: list[str]) -> None:
    if repo:
        scaffold.set_source(root, repo)
    if src_main:
        if os.path.isabs(src_main):
            scaffold.set_source(root, src_main)
        else:
            scaffold.record_src_main(root, os.path.join(root, src_main))
    scaffold.set_languages(root, languages)


def _new_srcref_dir(root: str) -> str:
    try:
        return _config.Config(root).srcref_dir()
    except (_config.ConfigError, OSError):
        return os.path.join(root, "srcref")


def _restore_moved(moved: list[tuple[str, str]]) -> None:
    for original, backup in moved:
        if not os.path.exists(backup):
            continue
        os.makedirs(os.path.dirname(original), exist_ok=True)
        if os.path.exists(original):
            _remove_path(original)
        os.rename(backup, original)


def _rollback(
    root: str,
    moved: list[tuple[str, str]],
    cleanup: set[str],
    srcref_dir: str,
    srcref_dest: str,
    backup_srcref: str,
    language_path: str,
    language_outside: bool,
    backup_language: str,
) -> None:
    """Remove the partial new book, then put the old book and clone back."""
    for path in sorted(cleanup, key=len, reverse=True):
        if srcref_dest and (srcref_dest == path or _inside(srcref_dest, path)):
            continue
        if _inside(path, root) and os.path.exists(path):
            _remove_path(path)
    _restore_moved(moved)
    if os.path.exists(backup_srcref):
        if os.path.exists(srcref_dir):
            _remove_path(srcref_dir)
        os.makedirs(os.path.dirname(srcref_dir), exist_ok=True)
        os.rename(backup_srcref, srcref_dir)
    elif srcref_dest and os.path.exists(srcref_dest) and srcref_dest != srcref_dir:
        if os.path.exists(srcref_dir):
            _remove_path(srcref_dir)
        os.makedirs(os.path.dirname(srcref_dir), exist_ok=True)
        os.rename(srcref_dest, srcref_dir)
    if language_outside:
        if os.path.exists(language_path):
            _remove_path(language_path)
        if os.path.isfile(backup_language):
            os.makedirs(os.path.dirname(language_path), exist_ok=True)
            os.rename(backup_language, language_path)


def rebuild_book(root: str, force: bool = False) -> dict:
    """Rebuild the active book at ``root`` from packaged defaults.

    ``force`` is required because the rewrite removes the current manuscript and
    configuration. Raises ``RebuildError`` on a refusal and re-raises the failing
    step after restoring the previous book when the rebuild does not complete.
    """
    root = os.path.abspath(root)
    try:
        active = _config.current()
    except _config.ConfigError as exc:
        raise RebuildError(f"没有当前活动书籍：{exc}") from exc
    if os.path.abspath(active.root) != root:
        raise RebuildError(f"只能重建当前活动书籍：当前是 {active.root}，不是 {root}")
    if not force:
        raise RebuildError(
            "重建会清空当前书籍的配置、手稿、基线与状态并恢复打包默认；确认后加 --force"
        )
    title = active.title or os.path.basename(root)
    slug = os.path.basename(root.rstrip(os.sep)) or "book"
    repo, src_main, languages = _source_fields(active)
    language_code = active.language_code or "zh"
    rel = scaffold.rel_paths(root)
    srcref_dir = active.srcref_dir()
    language_path = os.path.join(active.language_dir, f"{language_code}.json")
    private = os.path.abspath(active.tree_root) != root or not os.path.isdir(
        os.path.join(root, "src", "python", "core")
    )
    targets = _collapse(_remove_targets(active, root, rel, private), root)
    holder = tempfile.mkdtemp(prefix=".book-rebuild-", dir=os.path.dirname(root) or ".")
    backup_tree = os.path.join(holder, "tree")
    backup_srcref = os.path.join(holder, "srcref")
    backup_language = os.path.join(holder, "language.json")
    moved: list[tuple[str, str]] = []
    cleanup = _new_book_paths(root, rel, language_code) | set(targets)
    language_outside = not _inside(language_path, root)
    srcref_dest = ""
    try:
        if os.path.exists(srcref_dir):
            os.rename(srcref_dir, backup_srcref)
        for path in targets:
            if not os.path.exists(path):
                continue
            dest = os.path.join(backup_tree, os.path.relpath(path, root))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            os.rename(path, dest)
            moved.append((path, dest))
        if language_outside and os.path.isfile(language_path):
            os.replace(language_path, backup_language)
        scaffold.scaffold(
            root, title, language_code, False, source_lang=languages[0] if languages else ""
        )
        _restore_sources(root, repo, src_main, languages)
        if os.path.exists(backup_srcref):
            srcref_dest = _new_srcref_dir(root)
            if os.path.exists(srcref_dest):
                _remove_path(srcref_dest)
            os.makedirs(os.path.dirname(srcref_dest), exist_ok=True)
            os.rename(backup_srcref, srcref_dest)
        active.refresh()
        summary = {
            "root": root,
            "title": title,
            "slug": slug,
            "repo": repo,
            "src_main": src_main,
            "languages": languages,
            "template_version": _config.template_version(),
            "next_step": "按 TUI 主菜单 1-1（analyze-llm）生成新书",
        }
    except BaseException:
        _rollback(
            root,
            moved,
            cleanup,
            srcref_dir,
            srcref_dest,
            backup_srcref,
            language_path,
            language_outside,
            backup_language,
        )
        shutil.rmtree(holder, ignore_errors=True)
        raise
    shutil.rmtree(holder, ignore_errors=True)
    return summary


def rebuild_current_book(force: bool = False) -> dict:
    """Rebuild the process's active book from packaged defaults."""
    return rebuild_book(_config.current().root, force=force)


def render_summary(summary: dict) -> str:
    """The operator's account of what was kept, what was refreshed and what is next."""
    source = summary["repo"] or summary["src_main"] or "(未配置)"
    src_main = summary["src_main"] or "-"
    languages = ", ".join(summary["languages"]) or "(未声明)"
    return (
        f"已重建：{summary['root']}\n"
        f"保留：书名={summary['title']}；目录={summary['slug']}；源码={source}；"
        f"src_main={src_main}；语言={languages}\n"
        f"刷新：配置、模板、语言包、基线种子、book.toml、占位手稿"
        f"（版本 0.1，模板版本 {summary['template_version']}）\n"
        f"下一步：{summary['next_step']}\n"
    )


def action(force: bool = False, **_: object) -> tuple[int, str]:
    """Action-channel wrapper: ``(exit code, rendered summary or error text)``."""
    try:
        summary = rebuild_current_book(force=force)
    except (RebuildError, _errors.ToolError, SystemExit, OSError, ValueError) as exc:
        return 2, f"error: {exc}\n"
    return 0, render_summary(summary)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--force", action="store_true", help="confirm deleting the book content")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        summary = rebuild_current_book(force=bool(args.force))
    except (RebuildError, _errors.ToolError, SystemExit, OSError, ValueError) as exc:
        if args.json:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        sys.stdout.write(render_summary(summary))
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))


def preserved_settings_paths(root: str) -> list[str]:
    cfg = _config.Config(root)
    paths = [
        cfg.book_toml,
        cfg.template_dir(),
        cfg.base_policy_path,
        cfg.style_policy_path,
        cfg.language_dir,
        os.path.join(cfg.root, "baselines"),
        os.path.join(cfg.root, "meta", "baselines"),
    ]
    return list(dict.fromkeys(path for path in paths if path))



SettingsSnapshot = tuple[str, list[tuple[str, str | None, str]]]


def snapshot_book_settings(root: str) -> SettingsSnapshot:
    """Keep book-level declarations intact across a destructive rebuild."""
    tmp = tempfile.mkdtemp(prefix="book-bench-settings-")
    records: list[tuple[str, str | None, str]] = []
    for idx, src in enumerate(preserved_settings_paths(root)):
        rel = f"item-{idx}"
        if os.path.isdir(src):
            kind = "dir"
            shutil.copytree(src, os.path.join(tmp, rel))
        elif os.path.isfile(src):
            kind = "file"
            os.makedirs(os.path.dirname(os.path.join(tmp, rel)), exist_ok=True)
            shutil.copy2(src, os.path.join(tmp, rel))
        else:
            kind = None
        records.append((src, kind, rel))
    return tmp, records


def restore_book_settings(root: str, snapshot: SettingsSnapshot) -> None:
    tmp, records = snapshot
    try:
        for dst, kind, rel in records:
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            elif os.path.exists(dst):
                os.remove(dst)
            if kind == "dir":
                shutil.copytree(os.path.join(tmp, rel), dst)
            elif kind == "file":
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(os.path.join(tmp, rel), dst)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


