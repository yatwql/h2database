#!/usr/bin/env python3
"""One commit, one domain: refuse a staged change set that straddles two of them.

A commit that mixes the toolchain's code with a book's manuscript cannot be reverted,
reviewed or blamed as a unit: rolling back the code takes the manuscript with it, and
`git log` stops answering "which commits touched the book". The domains are the directories
themselves, so this is a check on names and nothing else — no reading of the diff.

The split (also written in the toolchain's `CLAUDE.md`):

    toolchain code   src/python/, scripts/
    toolchain tests  src/test/
    toolchain config data/config/, data/language/, data/templates/, lib/_defaults/
    toolchain docs   docs/, README.md, CLAUDE.md
    book            books/<id>/ — its manuscript, config, baselines, state
    infrastructure   .githooks/, .github/, dependency manifests

`--check` judges the staged paths (what `git commit` is about to make), `--list` prints
them, and a bare run reports without failing. Bypass for a deliberate mixed commit with
`git commit --no-verify`.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config


# The first rule that matches wins, so the narrower directory has to come first: the
# config defaults live inside the code tree and belong to the config domain. Every prefix
# is computed from the configuration — this module is part of the toolchain and may not
# carry a checkout's own directory names.
def _relative(path: str) -> str:
    return os.path.relpath(path, _config.TOOLCHAIN_ROOT).replace(os.sep, "/") + "/"


def domains() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """(domain, its directories) in the order a path is tested."""
    config = _relative(os.path.dirname(_config.config_path("base.json")))
    defaults = _relative(os.path.dirname(_config.default_path("style.json")))
    language = _relative(os.path.dirname(_config.default_path("language", "zh.json")))
    templates = _relative(os.path.dirname(_config.default_path("templates.toml")))
    data_root = os.path.dirname(_config.CONFIG_DIR)
    tree_language = _relative(os.path.join(data_root, "language"))
    tree_templates = _relative(os.path.join(data_root, "templates"))
    return (
        (
            "工具链配置",
            (defaults, config, language, templates, tree_language, tree_templates),
        ),
        ("工具链测试", ("src/test/",)),
        ("工具链代码", ("src/python/", "scripts/", ".githooks/")),
        ("工具链文档", ("docs/", "README.md", "CLAUDE.md")),
        ("书籍", ("books/", "data/snapshots/")),
        ("基础设施", (".github/", "pyproject.toml", "requirements.txt", ".gitignore")),
    )


# Files that belong to a change wherever it lands: the changelog records every change and
# the folder map lists every file, so a commit may carry both without changing domain.
COMPANIONS = ("docs/managements/changelog.md", "docs/managements/folder.md")
# The checkout's git root holds the toolchain directory; a path arrives with that prefix.
PREFIX = os.path.basename(_config.TOOLCHAIN_ROOT.rstrip(os.sep)) + "/"
# `git diff --cached` is a local child process: a hung one must not hold a commit open.
GIT_TIMEOUT_S = 30


def relative(path: str) -> str:
    """The path as the domains are written: relative to the toolchain directory."""
    return path[len(PREFIX) :] if path.startswith(PREFIX) else path


def domain_of(path: str) -> str:
    """The one domain a path belongs to, or `其他` for a path no rule names."""
    rel = relative(path)
    for name, prefixes in domains():
        if rel.startswith(prefixes):
            return name
    return "其他"


def domains_of(paths: list[str]) -> dict[str, list[str]]:
    """Group staged paths by domain, keeping the order git gave them.

    A companion file (the changelog, the folder map) joins whichever domain the run is
    already in, and a commit of nothing but companions is no mix at all.
    """
    grouped: dict[str, list[str]] = {}
    for path in paths:
        if relative(path) in COMPANIONS:
            continue
        grouped.setdefault(domain_of(path), []).append(path)
    if not grouped:
        grouped["文档随行"] = list(paths)
    return grouped


def staged(repo_root: str = "") -> list[str]:
    """The paths `git commit` is about to record, relative to the repository root."""
    command = ["git", "-C", repo_root or os.getcwd(), "diff", "--cached", "--name-only"]
    found = subprocess.run(
        command, capture_output=True, text=True, check=False, timeout=GIT_TIMEOUT_S
    )
    if found.returncode != 0:
        return []
    return [line for line in found.stdout.splitlines() if line.strip()]


def problems(paths: list[str]) -> list[str]:
    """One message per domain past the first, naming the files that put it there."""
    grouped = domains_of(paths)
    if len(grouped) <= 1:
        return []
    out = [f"一次提交跨了 {len(grouped)} 个域：{'、'.join(grouped)}（按域拆成多次提交）"]
    for name, files in grouped.items():
        out.append(f"  {name}：{', '.join(files[:3])}{' 等' if len(files) > 3 else ''}")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="一次提交只落在一个域里")
    parser.add_argument("--check", action="store_true", help="跨域则非零退出")
    parser.add_argument("--list", action="store_true", help="打印每个暂存文件的域")
    parser.add_argument("--paths", nargs="*", default=None, help="judge these paths instead of git")
    args = parser.parse_args(argv)
    paths = args.paths if args.paths is not None else staged()

    if args.list:
        for name, files in domains_of(paths).items():
            print(f"{name}（{len(files)}）：{', '.join(files)}")
        return 0
    found = problems(paths)
    for line in found:
        print(line)
    return 1 if (found and args.check) else 0


if __name__ == "__main__":
    sys.exit(main())
