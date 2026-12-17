#!/usr/bin/env python3
"""Snapshot service for the current book: list, create (three kinds), delete.

Every surface calls these functions — `core/actions.py` renders what they return and
names the actions, the TUI and the Web pages decide how a question is asked. Nothing
here prints a table or asks the operator anything.

Both halves of the work already exist and are not copied:

  * reading (layout, manifests) is `lib/_snapshot.py`, the one reader;
  * writing (hashing, manifest, link, verify) is `manuscript/snapshot.py`, the one writer.

Two decisions are this module's own:

  delete      moves a directory into `<snapshot root>/.trash/<name>-<YYYYmmdd-HHMMSS>/`.
              It never removes one: a snapshot is usually the only copy of a past
              edition, and the trash keeps it findable by hand.
  same label  is an error. `force=True` moves the old copy to the trash first and then
              writes the new one; `suffix=True` takes `<label>-2`, `<label>-3` … instead.
              Which of the two an operator wants is a question for the UI layers.

Scope is the current book (`_config.current()`): its `snapshots_dir()` is the root, and
only the snapshots that belong to its slug are listed or deleted.

The edition label names both halves the way `make.py snapshot` already writes them, so a
pair created here can be diffed against one created there: the manuscript half is stored
as `<label>-manuscript`, the artifacts half as `<label>`.
"""

from __future__ import annotations

import datetime
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _snapshot
from lib._errors import ToolError
from lib._fsutil import load_json
from lib._lazy import config as _config

TOOLS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WRITER = os.path.join("manuscript", "snapshot.py")

MANIFEST = _snapshot.MANIFEST

# The trash sits next to the book namespaces, not inside one: a delete never writes into
# a snapshot's own directory, and `_scoped` leaves the trash out of every listing.
TRASH = ".trash"

MANUSCRIPT_SUFFIX = "-manuscript"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")

# What one creation writes, in the order the pair has to be written: the manuscript
# manifest first, because the batch digest the pair shares is computed from both sides.
HALVES = {
    "manuscript": ("manuscript",),
    "artifacts": ("artifacts",),
    "pair": ("manuscript", "artifacts"),
}


# How a record reads to a person. `holds` and `batch_agrees` are this module's words, so
# every surface renders them from here instead of spelling a vocabulary of its own.
HOLDS_TEXT = {"manuscript": "手稿", "artifacts": "产物"}
BATCH_TEXT = {True: "同批", False: "不同批", None: "—"}


class SnapshotError(RuntimeError):
    """A refused snapshot operation, carrying the reason the operator needs."""


# ---- paths ----------------------------------------------------------------


def _root() -> str:
    """This book's snapshot root, asked of the config on every call (a book can switch)."""
    return _config.current().snapshots_dir()


def _slug() -> str:
    """The book namespace its snapshots live under (`<root>/<slug>/<name>`)."""
    return _config.current().merged_name


def _inside(base: str, path: str) -> bool:
    """Whether `path` is `base` or below it, after resolving `..` in both."""
    base = os.path.abspath(base)
    path = os.path.abspath(path)
    return path == base or path.startswith(base + os.sep)


def _manifest_of(path: str) -> dict:
    """One snapshot's manifest, or {} when it has none."""
    manifest_path = os.path.join(path, MANIFEST)
    if not os.path.isfile(manifest_path):
        return {}
    try:
        return load_json(manifest_path) or {}
    except ToolError:
        # a manifest cut short by an interrupted write answers nothing; the directory is
        # still a snapshot (the reader says so too), so it is listed with no facts
        return {}


def _manifest_slug(path: str) -> str:
    """The book slug an old flat snapshot names, or '' when it names none."""
    book = (_manifest_of(path).get("identity") or {}).get("book") or {}
    return str(book.get("slug") or "")


def _scoped(root: str) -> dict[str, str]:
    """name -> directory for the snapshots of this book only.

    `lib/_snapshot.paths` names a slug-layout snapshot `<slug>/<dir>`. Anything under
    another namespace — another book's, or `.trash` — is somebody else's, and a flat
    snapshot that names a different book in its manifest is too. A flat one with no
    identity block cannot name another book either, so it stays.
    """
    slug = _slug()
    kept: dict[str, str] = {}
    for name, path in _snapshot.paths(root).items():
        namespace, _, rest = name.partition("/")
        if rest:
            if namespace != slug:
                continue
        elif _manifest_slug(path) not in ("", slug):
            continue
        kept[name] = path
    return kept


# ---- records --------------------------------------------------------------


def _label(name: str, path: str, manifest: dict) -> str:
    """The label a person types: the manifest's own, else the directory's name."""
    return str(manifest.get("label") or os.path.basename(path) or name)


def _date(name: str, manifest: dict) -> str:
    """`YYYY-MM-DD` from the manifest, else from the directory name, else ''."""
    recorded = str(manifest.get("date") or "")
    if recorded:
        return recorded
    found = DATE_RE.match(name.rsplit("/", 1)[-1])
    return found.group(0) if found else ""


def _holds(manifest: dict, path: str) -> str:
    """What one snapshot directory contains: 'manuscript' or 'artifacts'.

    A snapshot that lost its manifest still shows what it holds: the content directory is
    right there, and calling an artifacts snapshot a manuscript one would be worse than
    the missing totals.
    """
    if manifest.get("kind") == "artifacts":
        return "artifacts"
    if not manifest and os.path.isdir(os.path.join(path, "artifacts")):
        return "artifacts"
    return "manuscript"


def _batch_agrees(manifest: dict, by_label: dict[str, dict]) -> bool | None:
    """Whether this snapshot's batch block is the one its companions carry.

    None when there is nothing to compare — a one-sided snapshot records no batch, and
    neither does a pair whose artifacts held no merged markdown. False when a companion
    was deleted or moved on to another batch: that is the "重新构建过" case the block
    exists to make visible.
    """
    batch = manifest.get("batch") or {}
    companions = [str(name) for name in manifest.get("companions") or []]
    if not batch or not companions:
        return None
    others = [by_label[name] for name in companions if name in by_label]
    if len(others) != len(companions):
        return False
    return all((other.get("batch") or {}).get("id") == batch.get("id") for other in others)


def _record(name: str, path: str, manifest: dict, by_label: dict[str, dict]) -> dict:
    """One snapshot directory in the shape every surface reads.

    label         what a person types to name it
    path          absolute directory
    date          `YYYY-MM-DD`
    kind          "manuscript" | "artifacts" | "pair" (a half of a linked edition)
    holds         "manuscript" | "artifacts" — what this directory itself contains
    companions    labels of the other half ([] when it stands alone)
    batch_agrees  True / False / None, see `_batch_agrees`
    files, bytes  the manifest's totals
    """
    companions = [str(name) for name in manifest.get("companions") or []]
    totals = manifest.get("totals") or {}
    return {
        "label": _label(name, path, manifest),
        "path": path,
        "date": _date(name, manifest),
        "kind": "pair" if companions else _holds(manifest, path),
        "holds": _holds(manifest, path),
        "companions": companions,
        "batch_agrees": _batch_agrees(manifest, by_label),
        "files": int(totals.get("files") or 0),
        "bytes": int(totals.get("bytes") or 0),
    }


def list_snapshots() -> list[dict]:
    """Every snapshot of the current book, oldest name first.

    The records are built in two passes because a batch is a fact about a pair: the
    second pass compares each snapshot with the manifests its companions name.
    """
    root = _root()
    entries = [(name, path, _manifest_of(path)) for name, path in _scoped(root).items()]
    by_label = {_label(name, path, manifest): manifest for name, path, manifest in entries}
    return [
        _record(name, path, manifest, by_label)
        for name, path, manifest in sorted(entries, key=lambda entry: entry[1])
    ]


# ---- creation -------------------------------------------------------------


def _child_env() -> dict[str, str]:
    """The environment that names this book to `manuscript/snapshot.py`.

    The writer is run as a child, the way `make.py` runs it, and for the same reason: it
    reads its book when it is imported, and the console entry chain may not import a
    module that reads the configuration at import (`check_architecture`). The book
    travels in the environment, exactly as it does for every other child.
    """
    env = dict(os.environ)
    env["BOOK_ROOT"] = _config.current().root
    edition = _config.current().edition
    if edition:
        env["BOOK_EDITION"] = edition
    else:
        env.pop("BOOK_EDITION", None)
    return env


def _run_tool(*argv: str) -> tuple[int, str]:
    """Run one step of the snapshot writer against this book: (exit code, output)."""
    command = [sys.executable, os.path.join(TOOLS_DIR, WRITER), *argv]
    done = subprocess.run(command, capture_output=True, text=True, check=False, env=_child_env())
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def _prefix(label: str, day: str) -> str:
    """The edition label: what the caller typed, `YYYY-MM-DD` by default.

    A trailing `-manuscript` is dropped, because the manuscript half is stored under
    exactly that name: `2026-12-13` and `2026-12-13-manuscript` name the same snapshot.
    """
    base = (label or "").strip() or day
    if base.endswith(MANUSCRIPT_SUFFIX):
        base = base[: -len(MANUSCRIPT_SUFFIX)]
    # the label becomes a directory name in the snapshot root; the Web layer will hand
    # this whatever a request carries, so a path is refused here, once
    if base != os.path.basename(base) or base in (".", "..", TRASH):
        raise SnapshotError(f"快照标签只能是一个名字，不能带路径：{base!r}")
    return base


def _half_label(prefix: str, role: str) -> str:
    """The directory label of one half: the manuscript half carries the suffix."""
    return f"{prefix}{MANUSCRIPT_SUFFIX}" if role == "manuscript" else prefix


def _dated(day: str, base: str) -> str:
    """`snapshot_dir`'s rule for a directory name, applied to the label itself.

    The writer prepends the date to the directory and to nothing else, so a label of
    `june` would live in `2026-06-15-june/` while its manifest said `june` — and the
    companions a link records come from the manifest. Every snapshot already in the tree
    carries the date, so the label does too and the two never disagree.
    """
    return base if base == day or base.startswith(f"{day}-") else f"{day}-{base}"


def _trash(path: str) -> str:
    """Move a snapshot directory into the trash and return where it now sits.

    The name carries the moment, so two deletes in the same second still get their own
    directory; nothing already in the trash is ever overwritten.
    """
    root = _root()
    trash = os.path.join(root, TRASH)
    try:
        os.makedirs(trash, exist_ok=True)
    except OSError as exc:
        raise SnapshotError(f"无法建立回收站 {trash}：{exc}") from exc
    name = os.path.basename(path)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = os.path.join(trash, f"{name}-{stamp}")
    number = 2
    while os.path.exists(target):
        target = os.path.join(trash, f"{name}-{stamp}-{number}")
        number += 1
    try:
        shutil.move(path, target)
    except OSError as exc:
        raise SnapshotError(f"无法把 {path} 移进回收站：{exc}") from exc
    return target


def _choose(base: str, kind: str, force: bool, suffix: bool) -> dict[str, str]:
    """role -> label for a label that is free; the taken ones are trashed when `force`.

    `suffix` and `force` differ in what survives: the first keeps the old snapshot and
    writes the new one under the next number, the second keeps both too — in the trash.
    With both set the explicit `force` wins, because it says the same directory name on
    purpose.
    """
    known = {record["label"]: record for record in list_snapshots()}
    attempt, number = base, 1
    while True:
        labels = {role: _half_label(attempt, role) for role in HALVES[kind]}
        taken = [known[label] for label in labels.values() if label in known]
        if not taken:
            return labels
        if force:
            for record in taken:
                _trash(record["path"])
            return labels
        if suffix:
            number += 1
            attempt = f"{base}-{number}"
            continue
        raise SnapshotError(
            f"快照 {taken[0]['label']} 已经存在；同名不覆盖："
            f"force 覆盖（旧的先移进回收站）、suffix 另起 {base}-2，或换一个标签"
        )


def _drop_half_written(label: str) -> None:
    """Remove the directory this call created for `label` and the run then refused.

    Safe to remove with no further condition: the label was free when the call started
    (`_choose`), and under `force` the older copy is already in the trash — so whatever
    sits under that name now was written by this call. Leaving it would make the label
    look taken, and the operator could not even retry.
    """
    for path in _scoped(_root()).values():
        if os.path.basename(path) == label:
            shutil.rmtree(path, ignore_errors=True)


def _files_of(label: str) -> int:
    """How many files the snapshot under this label holds, as the listing sees it."""
    for record in list_snapshots():
        if record["label"] == label:
            return record["files"]
    return 0


def _write(day: str, labels: dict[str, str], kind: str) -> None:
    """Write the halves of one creation and, for a pair, link and verify them.

    A creation that is refused takes its own directories with it: what a failure must not
    leave behind is a snapshot nobody asked for, holding this run's half-copied files.
    """
    if "manuscript" in labels:
        code, _text = _run_tool(
            "import", _config.MANUSCRIPT_DIR, labels["manuscript"], "--date", day
        )
        if code:
            _drop_half_written(labels["manuscript"])
            raise SnapshotError(f"手稿快照没有建成：{_config.MANUSCRIPT_DIR} 里没有可冻结的手稿")
    if "artifacts" in labels:
        code, _text = _run_tool(
            "import-artifacts", _config.DIST_DIR, labels["artifacts"], "--date", day
        )
        # an artifacts snapshot of nothing freezes nothing: the writer accepts an empty
        # directory, and a record with no file in it answers no question anybody asks
        if not code and not _files_of(labels["artifacts"]):
            code = 1
        if code:
            _drop_half_written(labels["artifacts"])
            raise SnapshotError(f"产物快照没有建成：{_config.DIST_DIR} 里没有可冻结的产物")
    if kind != "pair":
        return
    if _run_tool("link", labels["manuscript"], labels["artifacts"])[0]:
        _drop_written(labels)
        raise SnapshotError("两个快照没有连成一对：批次记录没有写进两边的 manifest")
    for role in ("manuscript", "artifacts"):
        if _run_tool("verify", labels[role])[0]:
            _drop_written(labels)
            raise SnapshotError(f"快照 {labels[role]} 建好后没能通过自校验")


def _drop_written(labels: dict[str, str]) -> None:
    """Remove both halves of a pair creation that could not be completed."""
    for label in labels.values():
        _drop_half_written(label)


def _created(labels: dict[str, str]) -> list[dict]:
    """The records of the snapshots just written, in the order they were written."""
    wanted = list(labels.values())
    found = {record["label"]: record for record in list_snapshots()}
    return [found[label] for label in wanted if label in found]


def _create(
    kind: str, label: str = "", date: str = "", force: bool = False, suffix: bool = False
) -> list[dict]:
    """Freeze this book's manuscript, its artifacts, or both, as one label's worth."""
    day = date or datetime.date.today().isoformat()
    base = _dated(day, _prefix(label, day))
    labels = _choose(base, kind, force, suffix)
    _write(day, labels, kind)
    return _created(labels)


def create_manuscript(
    label: str = "", date: str = "", force: bool = False, suffix: bool = False
) -> list[dict]:
    """Freeze the current manuscript as `<label>-manuscript` (one record back)."""
    return _create("manuscript", label=label, date=date, force=force, suffix=suffix)


def create_artifacts(
    label: str = "", date: str = "", force: bool = False, suffix: bool = False
) -> list[dict]:
    """Freeze the built artifacts as `<label>` (one record back)."""
    return _create("artifacts", label=label, date=date, force=force, suffix=suffix)


def create_pair(
    label: str = "", date: str = "", force: bool = False, suffix: bool = False
) -> list[dict]:
    """Freeze manuscript and artifacts as one linked pair (two records back).

    Two directories, one edition: each manifest names the other in `companions` and both
    carry the same `batch` block, so a rebuild between the two halves stays visible.
    """
    return _create("pair", label=label, date=date, force=force, suffix=suffix)


# ---- deletion -------------------------------------------------------------


def find(label: str) -> dict:
    """The one snapshot a label names, or a refusal naming the ones there are.

    A full label matches itself; a bare one matches the end of a label, so `june` names
    `2026-12-13-june` — the same leniency the reader offers. Only this book's snapshots
    are searched: after one delete the root also holds the trashed copy, and a second
    lookup that saw the trash would move the same directory twice.
    """
    name = (label or "").strip()
    if not name:
        raise SnapshotError("没有指定快照标签")
    records = list_snapshots()
    exact = [record for record in records if record["label"] == name]
    if len(exact) == 1:
        return exact[0]
    ending = [record for record in records if record["label"].endswith(f"-{name}")]
    if len(ending) == 1:
        return ending[0]
    if len(ending) > 1:
        names = "、".join(record["label"] for record in ending)
        raise SnapshotError(f"{name} 同时对上 {len(ending)} 份快照：{names}；请写完整标签")
    known = "、".join(record["label"] for record in records) or "（还没有快照）"
    raise SnapshotError(f"没有名为 {name} 的快照；这本书有：{known}")


def delete(label: str) -> str:
    """Move one snapshot of this book into the trash and return its new directory.

    Deleting one half of a pair leaves the other pointing at a companion that is gone;
    `manuscript/snapshot.py verify` then says so, which is the true state and not
    something to paper over by editing the surviving manifest.
    """
    if not (label or "").strip():
        raise SnapshotError("没有指定要删除的快照标签")
    found = find(label)["path"]
    root = _root()
    if not _inside(root, found):
        raise SnapshotError(f"拒绝移动快照根目录之外的路径：{found}")
    return _trash(found)


# ---- the trash ------------------------------------------------------------

TRASHED_RE = re.compile(r"^(?P<name>.+)-(?P<stamp>[0-9]{8}-[0-9]{6})(?:-(?P<serial>[0-9]+))?$")


def _trash_root() -> str:
    return os.path.join(_root(), TRASH)


def list_trash() -> list[dict]:
    """Every snapshot in the trash, newest first.

    entry        the directory name inside the trash (`<label>-<YYYYmmdd-HHMMSS>`)
    label        the label the snapshot had before it was deleted
    path         absolute directory, so a person can also recover it by hand
    deleted_at   `YYYY-MM-DDTHH:MM:SS` read from the entry's own name
    files, bytes the manifest's totals when it is still readable, else 0
    """
    trash = _trash_root()
    if not os.path.isdir(trash):
        return []
    records = []
    try:
        entries = sorted(os.listdir(trash))
    except OSError as exc:
        raise SnapshotError(f"无法读取回收站 {trash}：{exc}") from exc
    for entry in entries:
        path = os.path.join(trash, entry)
        if not os.path.isdir(path):
            continue
        match = TRASHED_RE.match(entry)
        stamp = match.group("stamp") if match else ""
        # the directory name it had before the delete, and the label that name encodes
        name = match.group("name") if match else entry
        manifest = _manifest_of(path)
        totals = manifest.get("totals") or {}
        records.append(
            {
                "entry": entry,
                "name": name,
                "label": _label(name, path, manifest),
                "path": path,
                "deleted_at": (
                    f"{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}T{stamp[9:11]}:{stamp[11:13]}:{stamp[13:15]}"
                    if stamp
                    else ""
                ),
                "kind": "pair" if manifest.get("companions") else _holds(manifest, path),
                "files": int(totals.get("files") or 0),
                "bytes": int(totals.get("bytes") or 0),
            }
        )
    return sorted(records, key=lambda record: (record["deleted_at"], record["entry"]), reverse=True)


def _trash_entry(name: str) -> dict:
    """The one trashed snapshot an entry name or a label names, or a refusal."""
    wanted = (name or "").strip()
    if not wanted:
        raise SnapshotError("没有指定要恢复的快照")
    entries = list_trash()
    exact = [record for record in entries if record["entry"] == wanted]
    if len(exact) == 1:
        return exact[0]
    by_label = [record for record in entries if record["label"] == wanted]
    if not by_label:
        # the same leniency `find` offers: `june` names `2026-06-15-june`
        by_label = [record for record in entries if record["label"].endswith(f"-{wanted}")]
    if len(by_label) == 1:
        return by_label[0]
    if len(by_label) > 1:
        names = ", ".join(record["entry"] for record in by_label)
        raise SnapshotError(
            f"回收站里有 {len(by_label)} 份名为 {wanted} 的快照：{names}；请用整条目录名"
        )
    known = ", ".join(record["entry"] for record in entries) or "（回收站是空的）"
    raise SnapshotError(f"回收站里没有 {wanted}；现有：{known}")


def restore(name: str, force: bool = False) -> str:
    """Move one trashed snapshot back and return where it now sits.

    The label it carried is the directory name it gets back; when a snapshot of that
    label exists again, `force=True` moves the current one to the trash first, so the
    restore never overwrites a live snapshot by accident.
    """
    record = _trash_entry(name)
    # a book's snapshots live under its own namespace (`<root>/<slug>/<name>`); the
    # trash sits next to the namespaces, so the restore has to put the directory back
    # into the namespace it came from, not into the root
    namespace = os.path.join(_root(), _slug())
    target = os.path.join(namespace, record["name"])
    if os.path.exists(target):
        if not force:
            raise SnapshotError(
                f"快照 {record['name']} 已经在书里；force 会把现在这份移进回收站再恢复"
            )
        _trash(target)
    if not _inside(namespace, target):
        raise SnapshotError(f"拒绝恢复到快照目录之外：{target}")
    try:
        os.makedirs(namespace, exist_ok=True)
        shutil.move(record["path"], target)
    except OSError as exc:
        raise SnapshotError(f"无法把 {record['path']} 恢复回 {target}：{exc}") from exc
    return target


def empty_trash() -> list[str]:
    """Remove every trashed snapshot for good and return the entries that went.

    This is the only place this module deletes anything: the trash is where a snapshot
    waits after a delete, and emptying it is the operator saying the past copy is no
    longer needed.
    """
    entries = [record["entry"] for record in list_trash()]
    for record in list_trash():
        path = record["path"]
        if not _inside(_trash_root(), path):
            raise SnapshotError(f"拒绝删除回收站之外的路径：{path}")
        try:
            shutil.rmtree(path)
        except OSError as exc:
            raise SnapshotError(f"无法删除 {path}：{exc}") from exc
    return entries
