"""Reviewed acceptances for a gate's known findings.

A baseline is the escape hatch for a *known, reviewed* backlog: the gate keeps
failing on anything new while the recorded items stay visible in a diffable
JSON file. It is not a mute button — every file here is a list of keys, and an
item that disappears from the manuscript is reported as stale so the baseline
shrinks instead of rotting.

Keys are whatever identifies a finding locally (`file:figure-id`,
`file:line:code`); the gate decides. A payload may carry more than the keys —
the source-version a drift baseline was recorded against, for one — so
`load_at`/`save_at` hand the whole object back and the gate reads the fields it
knows. Recording is not the same as accepting: a coverage ratchet or a volume
ledger is a measurement, not a reviewed backlog, and those gates keep their own
files.
"""

from __future__ import annotations

import datetime
import json
import os
from collections.abc import Container, Iterable

from lib._lazy import config as _config

from . import _fsutil

DEFAULT_NOTE = "Reviewed backlog: these findings are accepted, new ones fail."

# Every baseline carries the same envelope, so one inventory command can describe all of
# them and one validator can check them: which gate owns the file, what shape it has, and
# what a key means. `accepted` lists reviewed findings; `counts` records per-file numbers;
# `records` keeps a measured series (timings, volume floors).
SCHEMA = 1
KINDS = ("accepted", "counts", "records")


def baseline_dir() -> str:
    """Directory holding this book's baseline files.

    Read per call, not at import: the toolchain serves several books, and a value
    captured at import would keep writing the first book's baselines no matter which
    one is active.
    """
    return _config.baseline_dir()


def path_for(name: str) -> str:
    """Baseline file for a gate, resolved through the active book.

    `base.json [baselines]` is authoritative and `Config.baseline_path` scopes the
    answer to the current edition; a gate without an entry falls back to
    `<name>-findings.json`, so adding a baseline stays a config decision rather
    than a code one.
    """
    key = name.replace("-", "_")
    if key in (_config.BASE_POLICY.get("baselines") or {}):
        return _config.current().baseline_path(key)
    return os.path.join(baseline_dir(), f"{name}.json")


def load(name: str) -> set[str]:
    """Accepted keys for a gate; empty when no baseline was recorded yet."""
    return {str(key) for key in (load_raw(name).get("accepted") or [])}


def load_at(path: str) -> dict:
    """The recorded payload at ``path``, or `{}` when absent or unreadable."""
    if not os.path.exists(path):
        return {}
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError):
        return {}  # a broken baseline must not crash the gate it protects
    if not isinstance(payload, dict):
        return {}
    # A scaffold seed carries the envelope and the `seeded` marker with no
    # measurement yet; gates must read it exactly like an absent file, not as a
    # recorded floor of zero.
    return {} if payload.get("seeded") else payload


def load_raw(name: str) -> dict:
    """The recorded payload for a gate, whole: keys plus whatever else it carries."""
    return load_at(path_for(name))


def load_accepted(path: str) -> set[str]:
    """Accepted keys recorded at ``path``; empty when none were recorded yet."""
    return {str(key) for key in (load_at(path).get("accepted") or [])}


def load_counts(name: str) -> dict[str, int] | None:
    """The per-key counts a ratchet recorded, `None` when it recorded nothing yet.

    `None` is not `{}`: a gate that has never been recorded has no floor to compare
    against and reports its reading only, while a recorded floor of zero is a floor that
    anything rises against. The gates keep that distinction; the file shape (`files`)
    is the same in all of them.
    """
    payload = load_raw(name)
    if not payload:
        return None
    return {str(key): int(count or 0) for key, count in (payload.get("files") or {}).items()}


def ratchet(rows: dict[str, int], base: dict[str, int]) -> tuple[list[str], list[str]]:
    """(keys past their recorded count, recorded keys that have since dropped).

    One judgement for every per-key ratchet — a stock that may only go down. A key the
    baseline never recorded has a recorded count of zero, so a new one is a rise: a file
    cannot pass by being absent from the ledger. The second list is advice, not a failure:
    fixing a finding before the ledger is tightened is the normal order of an edit. The
    numbers are rendered here so every ratchet prints the same sentence.
    """
    over = [
        f"{name}: {count} > 记录值 {base.get(name, 0)}"
        for name, count in sorted(rows.items())
        if count > base.get(name, 0)
    ]
    shrunk = [
        f"{name}: {rows.get(name, 0)} < 记录值 {count}"
        for name, count in sorted(base.items())
        if count > rows.get(name, 0)
    ]
    return over, shrunk


def drift_pct() -> float:
    """How far a reading may sit from its record before a gate names it for review."""
    from lib import _config as config_module  # noqa: PLC0415 - resolved per call

    try:
        return float(config_module.THRESHOLDS.get("baseline_drift_pct", 20))
    except (TypeError, ValueError):  # a mistyped knob is not a reason to lose the report
        return 20.0


def drift(measured: dict[str, float], recorded: dict[str, float], *, pct: float) -> list[str]:
    """Recorded values today's reading has moved away from, past `pct` percent.

    A ratchet answers one question — did a number rise past its record — and stays silent
    about the opposite: a record the book has drifted far below. That silence is how a
    stale baseline looks exactly like a held one, and the copies that go stale are the
    ones nobody re-records (`comprehension.json` once sat many readings behind). This is
    a prompt, never a verdict: a recorded value is a review decision, so the answer says
    "look at this one", and re-recording stays something a person does with `--update-baseline`.
    """
    found: list[str] = []
    for name, record in sorted(recorded.items()):
        reading = measured.get(name)
        if reading is None or not record:
            continue
        off = 100 * (float(reading) - float(record)) / float(record)
        if abs(off) >= pct:
            found.append(f"{name}: 记录 {record:g} → 实测 {reading:g}（{off:+.0f}%）")
    return found


def unrecorded(current: Iterable[str], recorded: Container[str]) -> list[str]:
    """Names `current` holds that `recorded` does not, in `current`'s own order.

    A baseline is a floor someone accepted, so a name it never recorded has no floor: the
    gate that skips it lets the name through exactly like one that held its floor, and the
    report is the only place that can tell the two apart. One answer for all three
    readings -- an element a recorded row carries no count for, a chapter with no depth
    row, a chapter with no ratio -- so they cannot drift into three spellings of "not
    recorded yet".

    The order is the caller's: `current` decides it, and a set has none to preserve. An
    empty answer means there is nothing to name, which is why the callers stay silent.
    """
    return [name for name in current if name not in recorded]


def save(name: str, keys: set[str], note: str = "") -> str:
    return save_at(
        path_for(name),
        {"accepted": sorted(keys)},
        note,
        gate=name,
        kind="accepted",
        keyed_by="free-form key",
    )


# A baseline is a floor someone accepted, so it names *who* accepted it. Automation
# may produce the numbers; the responsible party is a person. These are the names that
# only ever mean "a robot wrote this", and they are checked, not discouraged in prose.
MACHINE_REVIEWERS = frozenset(
    {"worker", "bot", "agent", "ci", "automation", "machine", "github-actions", "runner"}
)


def reviewer_problem(name: str) -> str:
    """Why ``name`` cannot be the accountable reviewer, or '' when it can.

    One home for the rule: every baseline writer asks this, so a new gate cannot
    quietly accept an unattributed floor. Being strict here is the point — a floor
    nobody signed cannot be re-reviewed later.
    """
    person = (name or "").strip()
    if not person:
        return "没有评审人：基线必须写承接责任的人"
    if person.lower() in MACHINE_REVIEWERS or person.lower().endswith("[bot]"):
        return f"评审人是机器名 {person!r}：机器请写在 generated_by，reviewed_by 必须是承接责任的人"
    return ""


def save_at(
    path: str,
    payload: dict,
    note: str = "",
    gate: str = "",
    kind: str = "accepted",
    keyed_by: str = "",
    generated_by: str = "",
) -> str:
    """Write a baseline under the shared envelope.

    `gate`/`kind`/`keyed_by` describe the file rather than the findings: which gate owns
    it, what shape it stores, and what a key means. A counts or records baseline passes
    its own body through the same writer, so the directory has one format to read.

    A gate that keeps two readings names them: `readability.warnings` for the file with
    the box-closure counts and `readability.edge_alignment` for the one with the wall
    columns. The dotted form is what `split_gate` reads, and it is what keeps two files
    of one gate apart.
    """
    _fsutil.ensure_dir(path)
    body = {
        "schema": SCHEMA,
        "gate": gate or str(payload.get("gate") or ""),
        "kind": kind if kind in KINDS else "accepted",
        "keyed_by": keyed_by or str(payload.get("keyed_by") or ""),
        "updated": datetime.date.today().isoformat(),
        "note": note or payload.get("note") or DEFAULT_NOTE,
    }
    if generated_by:
        body["generated_by"] = generated_by
    skip = ("schema", "gate", "kind", "keyed_by", "updated", "note")
    body.update({key: value for key, value in payload.items() if key not in skip})
    _fsutil.dump_json(path, body)
    return path


def split_gate(payload: dict) -> tuple[str, str]:
    """(gate, reading) from a baseline's recorded identity.

    One gate can keep two files with two readings; the `gate` field is dotted to say
    which reading a file holds, so a bare name means a gate with a single reading and
    an empty field means a writer that names no gate at all.
    """
    gate, _dot, reading = str(payload.get("gate") or "").partition(".")
    return gate, reading


def kind_of(payload: dict) -> str:
    """The shape of a baseline, including files written before the envelope existed."""
    kind = str(payload.get("kind") or "")
    if kind in KINDS:
        return kind
    if "accepted" in payload:
        return "accepted"
    if "files" in payload:
        return "counts"
    return "records"


def split(name: str, keys: set[str], normalise=None) -> tuple[set[str], set[str]]:
    """(new, stale) relative to the recorded baseline.

    `normalise` is applied to the recorded entries before the diff: a gate whose
    identity carries a reading that legitimately moves (a use count, a ratio) would
    otherwise report one stale entry plus one new one every time that reading changed.
    """
    accepted = load(name)
    if normalise is not None:
        accepted = {normalise(entry) for entry in accepted}
    return keys - accepted, accepted - keys
