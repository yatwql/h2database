#!/usr/bin/env python3
"""Recency scoring from source-inventory activity metadata.

Bounded bonus from recent commit volume and how recently a package changed; missing or
unparseable activity scores zero, keeping the model deterministic for one inventory.
"""

from __future__ import annotations

import datetime
import math

ACTIVITY_COMMIT_WEIGHT = 0.3
ACTIVITY_RECENCY_WEIGHT = 0.6
ACTIVITY_RECENCY_DAYS = 180.0
ACTIVITY_COMMIT_CAP = 200


def _activity_date(activity: object) -> datetime.date | None:
    if not isinstance(activity, dict):
        return None
    raw = str(activity.get("last_change") or "").strip()[:10]
    if not raw:
        return None
    try:
        return datetime.date.fromisoformat(raw)
    except ValueError:
        return None


def activity_score(activity: object, *, latest: datetime.date | None = None) -> float:
    """Bounded bonus from recent commit volume and recency; missing activity is 0.

    Recency is measured against the newest change among the model's packages when
    ``latest`` is supplied, keeping the score deterministic for a given inventory.
    """
    if not isinstance(activity, dict):
        return 0.0
    try:
        commits = max(0, int(activity.get("commits") or 0))
    except (TypeError, ValueError):
        commits = 0
    if commits <= 0:
        return 0.0
    bonus = ACTIVITY_COMMIT_WEIGHT * math.log2(min(commits, ACTIVITY_COMMIT_CAP) + 1)
    changed = _activity_date(activity)
    if changed is not None:
        reference = latest if isinstance(latest, datetime.date) else changed
        age_days = max(0, (reference - changed).days)
        bonus += ACTIVITY_RECENCY_WEIGHT * math.exp(-age_days / ACTIVITY_RECENCY_DAYS)
    return bonus
