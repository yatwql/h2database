#!/usr/bin/env python3
"""Table column widths: adaptive to the content, bounded by the configuration.

A 5-column table laid out by the browser's default rule gives the widest cell whatever
it asks for and squeezes its neighbours to one character per line. The shares below are
weighted by the widest cell in each column (East-Asian wide characters count two) and
clamped to the band `style.json [quality]` declares, so a long cell takes the room its
paths need and a column of 3s does not take a quarter of the page. The renderer writes
them into a `<colgroup>` and sets `table-layout: fixed`, which is what makes the shares
the column widths; the cells then break inside a run rather than widen the sheet
(`render/html_shell.py`). A 2-column table is a key/value pair and gets no strategy.

Nothing here names a book or a source tree: the band and the threshold are configuration,
and the weights are measured from the table being rendered.
"""

from __future__ import annotations

from lib import _config, _mdutil


def table_knobs() -> tuple[float, float, int]:
    """(min share, max share, column count from which the layout is fixed).

    Read from `style.json [quality]`, so a book tunes them and the toolchain keeps no
    opinion of its own; the defaults are the ones this book measured with.
    """
    quality = (
        (_config.STYLE_POLICY.get("quality") or {}) if hasattr(_config, "STYLE_POLICY") else {}
    )
    try:
        low = float(quality.get("table_col_min_pct", 8))
        high = float(quality.get("table_col_max_pct", 45))
        fixed_from = int(quality.get("table_fixed_from_cols", 0))
    except (TypeError, ValueError):
        return 8.0, 45.0, 0
    if not 0 < low < high <= 100:
        return 8.0, 45.0, 0
    return low, high, max(0, fixed_from)


def column_shares(columns: list[list[str]], low: float, high: float) -> list[float]:
    """Each column's share of the table width, in percent, summing to 100.

    Weighted by the widest cell in the column (East-Asian wide characters count two), so
    a column carrying paths is given the room they need and a column of single digits is
    not. The ceiling comes first: a column the weights would push past `high` takes
    `high`, and the rest of the 100% is shared among the columns still free, in
    proportion to their weights. The floor comes second: a column the weights leave under
    `low` is raised to it, and the room comes from the columns above the floor in
    proportion to the headroom they have — so a table with one narrow column does not
    trade an even split for its proportions.
    """
    if not columns:
        return []
    weights = [
        max(1, max((_mdutil.display_width(cell) for cell in column), default=1))
        for column in columns
    ]
    # A band that cannot sum to 100 is not a band: two columns may not both stop at
    # 45%, and thirteen may not each demand 8%. Per table, widen or narrow it to what
    # the column count can actually reach, then clamp — the configured numbers still
    # bound every table that can honour them.
    count = len(weights)
    low_eff = min(low, 100.0 / count)
    high_eff = high if count * high >= 100.0 else 100.0 - low_eff * (count - 1)
    shares = _capped_to(weights, high_eff)
    _raise_to_floor(shares, low_eff)
    if abs(100.0 - sum(shares)) > 0.05:
        # the band cannot hold 100% (12 columns × an 8% floor): spread evenly instead
        return _at_one_decimal([100.0 / count] * count, low_eff, high_eff)
    return _at_one_decimal(shares, low_eff, high_eff)


def _capped_to(weights: list[int], high: float) -> list[float]:
    """The shares the weights ask for, with every column held at `high` or below.

    A column whose proportional share would pass the ceiling takes the ceiling and leaves
    the budget; the columns still free then split what is left by their weights, so one
    clamped column does not turn the rest of the table into an even split.
    """
    shares = [0.0] * len(weights)
    free = list(range(len(weights)))
    budget = 100.0
    while free:
        weight = sum(weights[index] for index in free) or 1
        capped = [index for index in free if budget * weights[index] / weight > high]
        if not capped:
            for index in free:
                shares[index] = budget * weights[index] / weight
            break
        for index in capped:
            shares[index] = high
            budget -= high
            free.remove(index)
    return shares


def _raise_to_floor(shares: list[float], low: float) -> None:
    """Lift every column under `low` to it, paid for by the columns above it.

    The floor is where a column stops being a column — a cell per line — so a table that
    would leave one that narrow takes room back from its neighbours in proportion to the
    room they have above the floor. A table whose neighbours have nothing to give keeps
    what it can and is evened out by the caller.
    """
    short = [index for index, share in enumerate(shares) if share < low - 1e-9]
    donors = [index for index, share in enumerate(shares) if share > low + 1e-9]
    deficit = sum(low - shares[index] for index in short)
    headroom = sum(shares[index] - low for index in donors)
    if not short or not donors or headroom <= 1e-9:
        return
    take = min(deficit, headroom)
    for index in donors:
        shares[index] -= take * (shares[index] - low) / headroom
    for index in short:
        shares[index] += take * (low - shares[index]) / deficit


def _at_one_decimal(shares: list[float], low: float, high: float) -> list[float]:
    """The shares at the precision the stylesheet reads, still summing to 100.

    Rounding four shares down can leave the colgroup 0.1% short of the table, and the
    last column is stretched to fill it rather than leaving a sliver the browser sizes by
    its own rule — a column already sitting on a bound is not the one to stretch.
    """
    rounded = [round(share, 1) for share in shares]
    residue = round(100.0 - sum(rounded), 1)
    if residue:
        room = [index for index, share in enumerate(rounded) if low < share < high]
        rounded[(room or list(range(len(rounded))))[-1]] = round(
            rounded[(room or list(range(len(rounded))))[-1]] + residue, 1
        )
    return rounded


def shares_for(columns: list[list[str]]) -> list[float]:
    """The shares this table is laid out by, or `[]` when it needs no strategy.

    A two-column key/value table and a table below the configured column count are laid
    out by the browser, and the renderer reads the empty list as "no colgroup": there is
    no share for a table to be held to, so it keeps the layout it has.
    """
    low, high, fixed_from = table_knobs()
    if fixed_from <= 0 or len(columns) < fixed_from:
        return []
    return column_shares(columns, low, high)


def colgroup(columns: list[list[str]]) -> str:
    """`<colgroup>` hints, or '' when the table is too narrow to need a strategy."""
    shares = shares_for(columns)
    if not shares:
        return ""
    cols = "".join(f'<col style="width:{share}%">' for share in shares)
    return f"<colgroup>{cols}</colgroup>"
