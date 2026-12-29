#!/usr/bin/env python3
"""Digest a source tree into a machine-readable inventory.

The tree may be any language the registry under ``ingest/languages/`` registers.
Languages come from the book's ``book.toml [sources].languages``; with more than
one language the package keys are prefixed with the language
(``<language>:<package>``) and ``by_language`` carries the per-language totals.

Produces ``state/source-inventory.json`` in the book's state for the later stages
(outline planning, chapter rendering, coverage audits).

``source_digest`` is the content identity of what this run read
(`lib/_source_digest.py`): ``source_version`` is the tree's own label and stays put
while its files change, that value does not.

Usage:
  python digest.py                       # digest the configured tree
  python digest.py --language <name>     # force one language
  python digest.py --root ../x --out /tmp/inv.json
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import languages
from lib import _config, _errors, _fsutil, _log, _source_digest, _source_state

LOG = _log.get_logger("ingest")
ACTIVITY_LOG_LIMIT = 200
GIT_TIMEOUT_S = 20


def _relative_path(value: object) -> str:
    """Normalise a package or changed-file path to a root-relative POSIX form."""
    text = str(value or "").replace("\\", "/").strip()
    while text.startswith("./"):
        text = text[2:]
    text = text.strip("/")
    return "" if text in ("", ".") else text


def _run_git(args: list[str]) -> str | None:
    """Run git and return stdout, or None when git is missing or refuses the tree."""
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            check=False,
            timeout=GIT_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout or ""


def _packages_for_file(path: str, packages: dict) -> list[str]:
    """Inventory package keys whose declared path is the longest prefix of ``path``."""
    best = -1
    matched: list[str] = []
    for key in sorted(packages):
        info = packages[key] if isinstance(packages[key], dict) else {}
        prefix = _relative_path(info.get("path"))
        if prefix and path != prefix and not path.startswith(prefix + "/"):
            continue
        depth = len(prefix)
        if depth > best:
            best = depth
            matched = [key]
        elif depth == best:
            matched.append(key)
    return matched


def collect_activity(
    root: str,
    packages: dict,
    *,
    runner=None,
    limit: int = ACTIVITY_LOG_LIMIT,
) -> dict[str, dict]:
    """Recent commit counts and last-change dates per inventory package.

    The history read is bounded to the last ``limit`` commits and only touches files
    under ``root``. A tree that is not a git work tree, a missing git binary or a
    failing command all yield an empty mapping so the inventory stays unchanged.
    """
    args = [
        "git",
        "-C",
        os.path.abspath(root),
        "log",
        f"-n{int(limit)}",
        "--relative",
        "--name-only",
        "--format=%x1f%ct",
    ]
    output = runner(args) if runner is not None else _run_git(args)
    if not output:
        return {}
    commits: dict[str, set[int]] = {}
    last_change: dict[str, datetime.date] = {}
    for index, chunk in enumerate(output.split("\x1f")):
        lines = chunk.splitlines()
        if not lines:
            continue
        stamp = lines[0].strip().split(" ", 1)[0]
        try:
            seconds = int(stamp)
        except ValueError:
            continue
        changed = [_relative_path(line) for line in lines[1:] if line.strip()]
        changed = [path for path in changed if path]
        if not changed:
            continue
        day = datetime.datetime.fromtimestamp(seconds, datetime.UTC).date()
        touched: set[str] = set()
        for path in sorted(set(changed)):
            touched.update(_packages_for_file(path, packages))
        for key in sorted(touched):
            commits.setdefault(key, set()).add(index)
            if key not in last_change or day > last_change[key]:
                last_change[key] = day
    return {
        key: {"commits": len(commits[key]), "last_change": last_change[key].isoformat()}
        for key in sorted(commits)
    }


def _words(lists: list[list[str]]) -> list[str]:
    """The word lists in one ordered, duplicate-free list.

    A book with one language gets that adapter's list, which is what the invariant block
    quotes; with several, the block still has to say where its comment rows came from, so
    the union is the honest answer.
    """
    seen: list[str] = []
    for words in lists:
        for word in words:
            if word not in seen:
                seen.append(word)
    return seen


def source_identity(root: str | None = None, langs: list[str] | None = None) -> str:
    """Content identity of the current source tree without running a full digest.

    Reads the same file set as :func:`digest` (every configured language's
    ``discover``) and hashes it with the same implementation, so a preview can
    tell whether the stored inventory is stale before re-analysis starts.
    """
    base: str = str(root or _config.source_tree("src_main"))
    selected = langs or _config.source_languages()
    read: set[str] = set()
    for lang in selected:
        read.update(languages.get(lang).discover(base))
    return _source_digest.tree_digest(base, read)


def digest(root: str, selected: list[str] | None = None) -> dict:
    """Analyze ``root`` for every configured language and merge the result."""
    langs = selected or _config.source_languages()
    merged: dict = {
        "root": os.path.abspath(root),
        "source_version": _config.source_version(root),
        "source_digest": "",
        "updated_at": datetime.date.today().isoformat(),
        "tool_version": _config.tool_version(),
        "languages": langs,
        "invariant_words": [],
        "totals": {"packages": 0, "files": 0, "lines": 0},
        "test_totals": {"files": 0, "lines": 0},
        "by_language": {},
        "packages": {},
    }
    multi = len(langs) > 1
    # what the analyzers below actually read: two languages never share a suffix, and
    # the set keeps one file from entering the identity twice if they ever do
    read: set[str] = set()
    for lang in langs:
        analyzer = languages.get(lang)
        inventory = analyzer.analyze(root)
        read.update(analyzer.discover(root))
        merged["by_language"][lang] = inventory["totals"]
        merged["invariant_words"] = _words(
            [merged["invariant_words"], inventory.get("invariant_words") or []]
        )
        for name, package in inventory["packages"].items():
            key = f"{lang}:{name}" if multi else name
            package["language"] = lang
            merged["packages"][key] = package
        for field in ("packages", "files", "lines"):
            merged["totals"][field] += inventory["totals"][field]
        test_totals = inventory.get("test_totals") or {}
        for field in ("files", "lines"):
            merged["test_totals"][field] += int(test_totals.get(field) or 0)
        LOG.info(
            "digest %s: %d packages, %d files, %d lines",
            lang,
            inventory["totals"]["packages"],
            inventory["totals"]["files"],
            inventory["totals"]["lines"],
        )
    merged["source_digest"] = _source_digest.tree_digest(root, read)
    activity = collect_activity(merged["root"], merged["packages"])
    for key in sorted(activity):
        package = merged["packages"].get(key)
        if isinstance(package, dict):
            package["activity"] = activity[key]
    return merged


def merge_roots(per_root: list[tuple[str, dict]]) -> dict:
    """Combine several source trees, keeping every package under its root label.

    Packages are keyed ``<label>:<name>``: two trees may hold the same class name,
    and silently collapsing them would make the coordinate gates check one and
    report the other.
    """
    merged: dict = {
        "updated_at": datetime.date.today().isoformat(),
        "roots": {},
        "languages": sorted(
            {lang for _label, inv in per_root for lang in (inv.get("languages") or [])}
        ),
        "invariant_words": _words([inv.get("invariant_words") or [] for _label, inv in per_root]),
        "totals": {"packages": 0, "files": 0, "lines": 0},
        "test_totals": {"files": 0, "lines": 0},
        "by_root": {},
        "packages": {},
    }
    for label, inventory in per_root:
        merged["roots"][label] = inventory
        merged["by_root"][label] = dict(inventory.get("totals") or {})
        for name, package in (inventory.get("packages") or {}).items():
            merged["packages"][f"{label}:{name}"] = {**package, "root": label}
        for field, value in (inventory.get("totals") or {}).items():
            merged["totals"][field] = merged["totals"].get(field, 0) + int(value)
        for field, value in (inventory.get("test_totals") or {}).items():
            merged["test_totals"][field] = merged["test_totals"].get(field, 0) + int(value)
    return merged


def _identity_output(args) -> int:
    roots = _config.current().source_roots()
    if args.root or len(roots) == 1:
        print(source_identity(args.root or _config.source_tree("src_main"), args.language))
    else:
        print(
            ",".join(
                f"{entry['label']}:{source_identity(_config.source_tree(entry['label']), args.language)}"
                for entry in roots
            )
        )
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", default=None, help="source root (default: policy)")
    parser.add_argument("--out", default=None, help="inventory path (default: data/state)")
    parser.add_argument(
        "--language",
        action="append",
        choices=sorted(languages.ANALYZERS),
        help="restrict to one language (repeatable)",
    )
    parser.add_argument("--json", action="store_true", help="print a summary only")
    parser.add_argument("--identity", action="store_true", help="print source identity only")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.identity:
        return _identity_output(args)

    roots = _config.current().source_roots()
    out = args.out or _config.state_path("source-inventory.json")
    if args.root or len(roots) == 1:
        root = args.root or _config.source_tree("src_main")
        inventory = digest(root, args.language)
    else:
        inventory = merge_roots(
            [
                (entry["label"], digest(_config.source_tree(entry["label"]), args.language))
                for entry in roots
            ]
        )

    if args.json:
        print(
            json.dumps(
                {
                    "root": inventory["root"],
                    "languages": inventory["languages"],
                    "totals": inventory["totals"],
                    "by_language": inventory["by_language"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    _fsutil.ensure_dir(out)
    if os.path.isfile(out):
        # keep the previous result so the renderer can say whether the source
        # tree actually moved, instead of asking the operator to remember.
        _fsutil.write_text(_config.state_path("source-inventory.prev.json"), _fsutil.read_text(out))
    _fsutil.write_text(out, json.dumps(inventory, ensure_ascii=False, indent=2) + "\n")
    totals = inventory["totals"]
    print(f"inventory -> {os.path.relpath(out, _config.TOOLCHAIN_ROOT)}")
    print(f"  {_source_state.change_line(*_source_state.state_paths())[0]}")
    print(
        f"  languages {', '.join(inventory['languages'])}  "
        f"packages {totals['packages']}  files {totals['files']}  "
        f"lines {totals['lines']:,}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
