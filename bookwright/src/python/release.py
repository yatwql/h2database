#!/usr/bin/env python3
"""Release flow: check the tree, build the artifacts, record what shipped.

Modelled on investor-review's release entry: each step is its own subcommand, the
runner stops on the first failure, and the exit code states the reason.

  python release.py status            # three versions + which artifacts exist
  python release.py gate              # P2 tier (gates + slow suite + deliver)
  python release.py publish --title "…"   # gate, then write the manifest
  python release.py manifest              # rewrite the manifest from current artifacts

The toolchain is a general method: it does not know which book it is building, and a
release of it must not be named after one. What is released is the **toolchain**, and it
is named after `TOOL_VERSION` only. The
book a release was built against is context, not identity: the manifest records the
book's version and the analysed source's version under `context`, and nothing in the
record's name, title or tag ever depends on them. A toolchain that released itself as
`release-6.6.json` and advised `git tag v6.6` was shipping a book's name for a tool.

Exit codes: 0 ok, 1 a step failed, 2 precondition not met (dirty tree, no tag,
missing artifact).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import _config, _errors, _fsutil, _log

SUBCOMMAND_TIMEOUT = 20


PY = sys.executable
PY_ROOT = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.path.join(PY_ROOT, "check_runner.py")
LOG = _log.get_logger("release")


def book_root() -> str:
    """The book being released, resolved when a step runs (never at import)."""
    return _config.TOOLCHAIN_ROOT


def repo_root() -> str:
    """The checkout that holds the book."""
    return os.path.dirname(book_root())


def artifacts() -> tuple[str, ...]:
    """Delivery artifacts by basename, derived from the configured book name."""
    paths = (
        _config.merged_md(),
        _config.merged_html(),
        _config.merged_pdf(),
        _config.merged_print_pdf(),
        _config.merged_epub(),
    )
    return tuple(os.path.basename(path) for path in paths)


def status() -> dict:
    """Versions and artifact presence, as one dict (also the manifest skeleton)."""
    versions = _config.versions()
    dist = _config.DIST_DIR
    present = {}
    for name in artifacts():
        path = os.path.join(dist, name)
        present[name] = os.path.getsize(path) if os.path.isfile(path) else 0
    return {
        "versions": versions,
        "artifacts": present,
        "dist": os.path.relpath(dist, repo_root()),
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
    }


def git(*args: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=repo_root(),
            capture_output=True,
            text=True,
            timeout=SUBCOMMAND_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    # a failed command's stdout is not an answer: `git status` failing must not
    # read as a dirty tree, and `rev-parse` failing must not yield garbage
    return (result.stdout or "").strip() if result.returncode == 0 else ""


def tree_is_dirty() -> bool:
    return bool(git("status", "--porcelain"))


def sha256(path: str) -> str:
    """SHA-256 of one artifact; empty string when it cannot be read."""
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                digest.update(chunk)
    except OSError as exc:
        print(f"  [warn] cannot hash {path}: {exc}", file=sys.stderr)
        return ""
    return digest.hexdigest()


DEV_SUFFIX = "-dev"


def declared_version() -> str:
    """`TOOL_VERSION` exactly as the tree declares it, `-dev` suffix included."""
    version = _config.versions().get("tool") or ""
    if not version:
        raise _errors.ToolError("无法确定工具链版本：lib/_version.py 里的 TOOL_VERSION 为空")
    return str(version).replace("/", "-")


def release_version() -> str:
    """The version this release is named after — the tree's own declaration.

    Stripping the `-dev` suffix is part of the release commit (dev keeps `X.Y-dev`,
    master carries `X.Y`), so by the time publish runs on master there is nothing to
    strip, and a manifest always records the version its tree declares.
    """
    return declared_version()


# Release records are evidence, not deliverables: `dist/` is regenerable and gitignored,
# `logs/` is rotated away by retention, so the manifest lives with the book's data and is
# committed. The name stays the toolchain's own (`release-<TOOL_VERSION>.json`).
RELEASES_REL = os.path.join("data", "releases")


def releases_dir() -> str:
    """Where release manifests are kept: `data/releases/` (created by the writer)."""
    return os.path.join(_config.TOOLCHAIN_ROOT, RELEASES_REL)


def manifest_path() -> str:
    """`data/releases/release-<TOOL_VERSION>.json` — a record, not a deliverable.

    Querying the path creates nothing: only `write_manifest` makes the directory.
    """
    return os.path.join(releases_dir(), f"release-{release_version()}.json")


def missing_artifacts() -> list[str]:
    """Delivery artifacts that are not in `dist/`, in the table's order.

    `write_manifest` used to skip a missing name, so a manifest could describe a release
    whose delivery never happened. A record that silently omits what it cannot see is
    worse than no record: the next reader believes it.
    """
    dist = _config.DIST_DIR
    return [name for name in artifacts() if not os.path.isfile(os.path.join(dist, name))]


def write_manifest(title: str = "") -> str:
    """Record versions, artifact sizes/hashes and the commit that produced them.

    Raises rather than skipping what it cannot see: a manifest that silently omits a
    missing artifact describes a release whose delivery did not happen, and the next
    reader believes it.
    """
    missing = missing_artifacts()
    if missing:
        # a precondition, not a step failure: nothing is recorded, exit code 2
        raise _errors.ToolError(
            f"the delivery is incomplete, refusing to record it: {', '.join(missing)}", 2
        )
    snapshot = status()
    files = {}
    for name, size in snapshot["artifacts"].items():
        if not size:
            continue
        path = os.path.join(_config.DIST_DIR, name)
        files[name] = {"bytes": size, "sha256": sha256(path)}
    # the versions are context: what shipped is the toolchain at `release_version`, and
    # the book it was exercised against belongs in a field a reader can ignore
    payload = {
        "title": title,
        "release_version": release_version(),
        "context": snapshot["versions"],
        "commit": git("rev-parse", "--short", "HEAD"),
        "generated": snapshot["generated"],
        "artifacts": files,
    }
    target = manifest_path()
    _fsutil.ensure_dir(target)
    _fsutil.write_text(target, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return target


def run_runner(mode: str) -> int:
    """Delegate to the tier runner so release and CI share one orchestration."""
    proc = subprocess.run([PY, RUNNER, "--mode", mode], cwd=repo_root(), check=False)
    return proc.returncode


def cmd_status(_args: argparse.Namespace) -> int:
    snapshot = status()
    print("versions :", ", ".join(f"{k}={v}" for k, v in snapshot["versions"].items()))
    print("dist     :", snapshot["dist"])
    for name, size in snapshot["artifacts"].items():
        print(f"  {name:44s} {'missing' if not size else f'{size / 1024:.0f} KiB'}")
    print("commit   :", git("rev-parse", "--short", "HEAD") or "(not a git checkout)")
    return 0


def cmd_gate(_args: argparse.Namespace) -> int:
    return run_runner("p2")


def cmd_manifest(args: argparse.Namespace) -> int:
    target = write_manifest(args.title)
    print("manifest :", os.path.relpath(target, repo_root()))
    return 0


def current_branch() -> str:
    """The branch this checkout is on, '' when it is not a git checkout."""
    try:
        return git("rev-parse", "--abbrev-ref", "HEAD").strip()
    except _errors.ToolError:
        return ""


def version_problems(branch: str, version: str) -> list[str]:
    """The release naming rule, enforced where the release happens.

    `dev` carries the next version with a `-dev` suffix and `master` carries the release
    without it, so a build from dev can never be mistaken for the released one. The rule
    lives in a script because a rule that only lives in a document is a rule nobody runs.
    """
    problems: list[str] = []
    if branch == "dev" and not version.endswith(DEV_SUFFIX):
        problems.append(
            f"dev 分支的 TOOL_VERSION 必须是下一版的 {version}-dev 形式；发布时去掉 -dev 再合并到 master"
        )
    if branch == "master" and version.endswith(DEV_SUFFIX):
        problems.append(f"master 分支的 TOOL_VERSION 不能带 {DEV_SUFFIX}（{version}）")
    return problems


ARCHIVE_SCRIPT = os.path.join("core", "docs_archive.py")


def changelog_section(version: str) -> bool:
    """Whether the changelog carries the `## [X.Y]` section archiving will file away."""
    path = os.path.join(_config.DOCS_DIR, "managements", "changelog.md")
    try:
        text = _fsutil.read_text(path)
    except (_errors.ToolError, OSError):
        return False
    return f"## [{version}]" in text


def archive_release(version: str) -> int:
    """File the released version's ledger, plans and changelog into docs/archive.

    A release that leaves them in the live documents is half done: the next cycle reads
    a backlog that has already shipped. The step is part of publish, not a note in a
    manual, because a step that only exists in a manual is a step that gets skipped.
    """
    script = os.path.join(_config.TOOLCHAIN_ROOT, "src", "python", ARCHIVE_SCRIPT)
    proc = subprocess.run(
        [PY, script, "--version", version], cwd=repo_root(), check=False
    )
    return proc.returncode


def cmd_publish(args: argparse.Namespace) -> int:
    if tree_is_dirty() and not args.allow_dirty:
        print("error: working tree is dirty; commit first or pass --allow-dirty", file=sys.stderr)
        return 2
    problems = version_problems(current_branch(), declared_version())
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 2
    code = run_runner("p2")
    if code != 0:
        print("error: the release gate failed; nothing was recorded", file=sys.stderr)
        return code
    version = release_version()
    if not changelog_section(version):
        print(
            f"error: 变更日志缺少 `## [{version}]` 段；归档无从迁出，先写发布说明", file=sys.stderr
        )
        return 2
    target = write_manifest(args.title)
    print(f"manifest : {os.path.relpath(target, repo_root())}")
    if archive_release(version) != 0:
        print("error: 归档失败；标签提示不给，免得台账留在在办", file=sys.stderr)
        return 1
    print('archived : docs/archive/')
    print(f'next     : git tag -a v{version} -m "{args.title or "release"}" && git push --tags')
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="versions and artifact presence")
    sub.add_parser("gate", help="run the P2 tier (gates + slow suite + deliver)")
    manifest = sub.add_parser("manifest", help="rewrite the release manifest")
    manifest.add_argument("--title", default="", help="release title")
    publish = sub.add_parser("publish", help="gate, then write the manifest")
    publish.add_argument("--title", default="", help="release title")
    publish.add_argument(
        "--allow-dirty", action="store_true", help="publish from a dirty tree (not recommended)"
    )
    args = parser.parse_args(argv)

    handlers = {
        "status": cmd_status,
        "gate": cmd_gate,
        "manifest": cmd_manifest,
        "publish": cmd_publish,
    }
    LOG.info("release %s start", args.command)
    code = handlers[args.command](args)
    LOG.info("release %s done rc=%s", args.command, code)
    return code


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
