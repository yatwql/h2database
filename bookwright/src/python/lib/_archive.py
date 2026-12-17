"""Where a book's archive copies live, and what one of them holds — one reader, every layer.

`data/archive/<book>/<YYYY-MM-DD>/` is a safety net: one directory per run date, holding
the manuscript and/or `dist/` as they stood that day, plus a manifest. Nothing reads it
back as build input, so the only questions anyone asks of it are "what is in there" and
"how much space does it take" — and the second question is why the manager exists.

The writer (`manuscript/archive.py`) and the manager (`core/archives.py`) are different
layers and may not import each other, so the policy and the directory walk live here:

    settings()      the archive policy: which directory, how many days are kept
    root()          this book's archive directory
    date_dirs()     (date, path) for each dated directory, oldest first
    entries()       one record per dated directory: what it holds, files, bytes
    trash_root()    where a deleted archive waits before it is gone for good

Deleting moves the directory into `.trash/` rather than removing it: the same rule the
snapshots follow, for the same reason — a wrong key should cost a `mv`, not a rebuild.
"""

from __future__ import annotations

import datetime
import os
import shutil

from lib._lazy import config as _config

DATE_FMT = "%Y-%m-%d"
TRASH = ".trash"
# What a dated directory may hold. `kinds` is read from the directories present, so a
# future kind shows up in the listing without a change here; this names the two that
# exist today and is what the column means.
KINDS = ("manuscript", "dist")


def settings() -> dict:
    """Archive policy from ``base.json [archive]``, with the conservative defaults."""
    raw = _config.POLICY.get("archive") or {}
    try:
        days = int(raw.get("retention_days", 45))
    except (TypeError, ValueError):
        days = 45
    configured = str(raw.get("dir") or "data/archive")
    return {"dir": configured, "retention_days": max(1, days)}


def book_slug() -> str:
    """Directory name for this book, including the edition when one is selected."""
    name = (_config.MERGED_NAME or "").strip() or _config.TITLE or "book"
    safe = "".join(ch if ch.isalnum() or ch in "-_." else "-" for ch in name)
    edition = _config.current().edition
    return f"{safe}-{edition}" if edition else safe


def root(book_dir: str | None = None) -> str:
    """This book's archive directory: ``<archive dir>/<slug>``."""
    if book_dir:
        return book_dir
    return os.path.join(_config.archive_dir(), book_slug())


def trash_root(base: str | None = None) -> str:
    """Where deleted archives wait, beside the dated directories and never inside one."""
    return os.path.join(root(base), TRASH)


def date_dirs(book_dir: str) -> list[tuple[datetime.date, str]]:
    """(date, path) for every ``YYYY-MM-DD`` directory of one book, oldest first."""
    found: list[tuple[datetime.date, str]] = []
    try:
        names = sorted(os.listdir(book_dir))
    except OSError:
        return found
    for name in names:
        path = os.path.join(book_dir, name)
        if name == TRASH or not os.path.isdir(path):
            continue
        try:
            found.append((datetime.datetime.strptime(name, DATE_FMT).date(), path))
        except ValueError:
            continue
    return sorted(found)


def _size(path: str) -> tuple[int, int]:
    """(files, bytes) under one directory, read once."""
    files = total = 0
    for folder, _dirs, names in os.walk(path):
        for name in names:
            try:
                total += os.path.getsize(os.path.join(folder, name))
            except OSError:  # a file that vanished mid-walk is not a listing failure
                continue
            files += 1
    return files, total


def entry(day: datetime.date, path: str) -> dict:
    """One dated directory as a record: what it holds, how many files, how many bytes."""
    try:
        present = sorted(
            name for name in os.listdir(path) if os.path.isdir(os.path.join(path, name))
        )
    except OSError:
        present = []
    files, size = _size(path)
    return {
        "date": day.strftime(DATE_FMT),
        "path": path,
        "kinds": present,
        "files": files,
        "bytes": size,
        "retention_days": settings()["retention_days"],
    }


def entries(book_dir: str | None = None) -> list[dict]:
    """Every dated directory of this book, oldest first — the snapshot list's order.

    One ordering for both lists: a snapshot screen and an archive screen sit side by side
    under 书籍管理, and reading one bottom-up after the other is a rule nobody should
    have to remember. The trash stays newest first, as the snapshot trash does.
    """
    found = [entry(day, path) for day, path in date_dirs(root(book_dir))]
    return sorted(found, key=lambda item: item["date"])


def find(date: str, book_dir: str | None = None) -> dict | None:
    """The one entry for ``YYYY-MM-DD``, or None — never a guess between two."""
    for item in entries(book_dir):
        if item["date"] == date:
            return item
    return None


def trash_entries(book_dir: str | None = None) -> list[dict]:
    """Deleted archives, newest first: ``<date>-<timestamp>`` directories."""
    base = trash_root(book_dir)
    try:
        names = sorted(os.listdir(base), reverse=True)
    except OSError:
        return []
    out: list[dict] = []
    for name in names:
        path = os.path.join(base, name)
        if not os.path.isdir(path):
            continue
        files, size = _size(path)
        out.append({"entry": name, "path": path, "date": name[:10], "files": files, "bytes": size})
    return out


def restore(entry: str, book_dir: str | None = None) -> str:
    """Put a trashed archive back under its own date; refuses a date already taken."""
    base = trash_root(book_dir)
    path = os.path.join(base, entry)
    if not os.path.isdir(path):
        raise FileNotFoundError(f"回收站里没有 {entry}")
    date = entry[:10]
    target = os.path.join(root(book_dir), date)
    if os.path.exists(target):
        raise ValueError(f"{date} 这一份已经在了；要留旧的，先把现有的移走")
    try:
        os.rename(path, target)
    except OSError as exc:
        raise OSError(f"无法恢复 {entry}：{exc}") from exc
    return target


def empty_trash(book_dir: str | None = None) -> list[str]:
    """Remove every trashed archive for good and return the entries that went.

    This is the only place this module deletes anything: the trash is where an archive
    waits after a delete, and emptying it is the operator saying the copy is not needed.
    """
    base = trash_root(book_dir)
    gone: list[str] = []
    for record in trash_entries(book_dir):
        path = record["path"]
        if os.path.dirname(os.path.abspath(path)) != os.path.abspath(base):
            raise ValueError(f"拒绝删除回收站之外的路径：{path}")
        try:
            shutil.rmtree(path)
        except OSError as exc:
            raise OSError(f"无法删除 {path}：{exc}") from exc
        gone.append(record["entry"])
    return gone


def to_trash(date: str, book_dir: str | None = None) -> str:
    """Move one dated directory into the trash and return where it went.

    Refuses a directory that is not a plain dated child of this book's archive: the
    manager deletes archives, never anything else that happens to be named like one.
    """
    found = find(date, book_dir)
    if found is None:
        raise FileNotFoundError(f"没有 {date} 这一份归档")
    base = root(book_dir)
    if os.path.dirname(found["path"]) != base:
        raise ValueError(f"拒绝删除归档目录之外的路径：{found['path']}")
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = os.path.join(trash_root(book_dir), f"{date}-{stamp}")
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.rename(found["path"], target)
    except OSError as exc:
        raise OSError(f"无法把 {date} 移进回收站：{exc}") from exc
    return target
