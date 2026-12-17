#!/usr/bin/env python3
"""Are the delivered artifacts the ones this manuscript produces?

`content_contract` judges the manuscript, `verify_pdf` and `verify_epub` judge an
artifact's shape — none of them asks whether the artifact in `dist/` was built from the
text on disk now. A delivery that stops halfway (a failing `verify_pdf`, an epub tool that
said no) leaves older files behind, and every later reading of those files describes a book
that no longer exists.

So a delivery records which manuscript it was built from: `--write` puts the manuscript's
digest and each artifact's size into `state/artifacts.json`, and `--check` says which
artifacts were built from other text. `make.py deliver` writes it last, so the record only
names a complete delivery.

The record is derived state about a delivery, not one of its products: it lives in
`state/` beside the other machine-maintained records, so `dist/` holds nothing but the
artifacts themselves and a cleared `dist/` does not take the record with it.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _fsutil

MANIFEST = "artifacts.json"
# The files a complete delivery leaves in `dist/`, by the suffix each carries.
ARTIFACTS = (".md", ".html", ".pdf", "-print.pdf", ".epub")


def manuscript_digest() -> str:
    """One hash over every manuscript file, path and content, in reading order."""
    digest = hashlib.sha256()
    for path in sorted(_config.chapter_files(include_cover=True)):
        digest.update(os.path.basename(path).encode())
        digest.update(_fsutil.read_text(path).encode())
    return digest.hexdigest()[:16]


def manifest_path() -> str:
    return _config.state_path(MANIFEST)


def delivered() -> dict[str, int]:
    """Each delivered artifact and its size; a missing one is simply absent."""
    found: dict[str, int] = {}
    if not os.path.isdir(_config.DIST_DIR):
        return found
    try:
        names = sorted(os.listdir(_config.DIST_DIR))
    except OSError:  # a dist directory that cannot be read has nothing to report
        return found
    for name in names:
        if name.endswith(ARTIFACTS):
            found[name] = os.path.getsize(os.path.join(_config.DIST_DIR, name))
    return found


def write() -> str:
    """Record the delivery: the manuscript it came from and what it produced."""
    payload = {
        "manuscript_digest": manuscript_digest(),
        "built_at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "artifacts": delivered(),
    }
    _fsutil.ensure_dir(manifest_path())
    _fsutil.write_text(manifest_path(), json.dumps(payload, ensure_ascii=False, indent=1) + "\n")
    return manifest_path()


def problems() -> list[str]:
    """Artifacts built from other text than the manuscript on disk now."""
    path = manifest_path()
    if not delivered():
        # 没有产物可判：记录活在 `state/`，清一次 `dist/` 之后它还在，判它就会红出
        # 一串「交付记录里有 X，dist/ 里没有」
        return []
    if not os.path.isfile(path):
        return [
            f"{os.path.relpath(path, _config.TOOLCHAIN_ROOT)}: 没有交付记录——"
            "无法判断 dist/ 里的产物是不是这一版正文生成的"
        ]
    try:
        recorded = json.loads(_fsutil.read_text(path))
    except ValueError:
        return [f"{os.path.relpath(path, _config.TOOLCHAIN_ROOT)}: 交付记录读不出，重新交付一次"]
    current = manuscript_digest()
    if recorded.get("manuscript_digest") != current:
        return [
            f"dist/ 里的产物由另一版正文生成（记录 {recorded.get('manuscript_digest')}，"
            f"当前 {current}，交付时间 {recorded.get('built_at')}）——重新交付一次"
        ]
    found = delivered()
    out: list[str] = []
    for name, size in (recorded.get("artifacts") or {}).items():
        if name not in found:
            out.append(f"交付记录里有 {name}，dist/ 里没有")
        elif found[name] != size:
            out.append(f"{name}: 记录 {size} 字节，磁盘上是 {found[name]}（记录之后又重建过）")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="产物与正文是否同一版")
    parser.add_argument("--write", action="store_true", help="记录这次交付")
    parser.add_argument("--check", action="store_true", help="比对正文摘要（默认动作）")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.write:
        print(f"交付记录 → {os.path.relpath(write(), _config.TOOLCHAIN_ROOT)}")
        return 0
    found = problems()
    if args.json:
        print(
            json.dumps(
                {"problems": found, "digest": manuscript_digest()}, ensure_ascii=False, indent=1
            )
        )
        return 1 if found else 0
    for line in found:
        print(f"  FAIL {line}")
    if not found:
        print(f"  ok 产物与正文同版（正文摘要 {manuscript_digest()}）")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
