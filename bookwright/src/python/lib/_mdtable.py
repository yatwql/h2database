#!/usr/bin/env python3
"""Table column widths: adaptive to the content, bounded by the configuration.

A 5-column table laid out by the browser's default rule gives the widest cell whatever
it asks for and squeezes its neighbours to one character per line. The shares below are
weighted by the widest cell in each column (East-Asian wide characters count two) and
clamped to the band `style.json [quality]` declares, so no single cell can take the
page and no column can waste a quarter of it. A 2-column table is a key/value pair and
gets no strategy at all.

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

    Weighted by the widest cell in the column (East-Asian wide characters count two),
    then clamped: a column may not take less than `low` or more than `high` percent, so
    one long cell cannot squeeze its neighbours to one character per line and a short
    column cannot waste a quarter of the page. The clamps are re-applied after the
    normalisation step, and the remainder goes to the columns that still have room.
    """
    if not columns:
        return []
    weights = [
        max(1, max((_mdutil.display_width(cell) for cell in column), default=1))
        for column in columns
    ]
    total = sum(weights) or 1
    # A band that cannot sum to 100 is not a band: two columns may not both stop at
    # 45%, and thirteen may not each demand 8%. Per table, widen or narrow it to what
    # the column count can actually reach, then clamp — the configured numbers still
    # bound every table that can honour them.
    count = len(weights)
    low_eff = min(low, 100.0 / count)
    high_eff = high if count * high >= 100.0 else 100.0 - low_eff * (count - 1)
    shares = [max(low_eff, min(high_eff, 100.0 * weight / total)) for weight in weights]
    # One redistribution pass, then one more if it overshot: clamped columns hand the
    # surplus to the ones with headroom, in proportion to that headroom. Two passes are
    # enough because each one moves the total towards 100 and never crosses a clamp.
    for _ in range(2):
        drift = 100.0 - sum(shares)
        if abs(drift) < 0.01:
            break
        room = [
            index
            for index, share in enumerate(shares)
            if (share < high_eff if drift > 0 else share > low_eff)
        ]
        headroom = sum(
            (high_eff - shares[index]) if drift > 0 else (shares[index] - low_eff) for index in room
        )
        if not room or headroom <= 1e-9:
            break
        step = min(abs(drift), headroom)
        for index in room:
            share = (high_eff if drift > 0 else low_eff) - shares[index]
            shares[index] += step * (share / headroom) * (1 if drift > 0 else -1)
    if abs(100.0 - sum(shares)) > 0.05:
        # the band cannot hold 100% (12 columns × an 8% floor): spread evenly instead
        return [round(100.0 / len(shares), 1) for _ in shares]
    return [round(share, 1) for share in shares]


def shares_for(columns: list[list[str]]) -> list[float]:
    """The shares this table is laid out by, or `[]` when it needs no strategy.

    A two-column key/value table and a table below the configured column count are laid
    out by the browser, and the renderer reads the empty list as "no colgroup, no fit":
    there is no share to check a printed table against, so it keeps the behaviour it has.
    """
    low, high, fixed_from = table_knobs()
    if fixed_from <= 0 or len(columns) < fixed_from:
        return []
    return column_shares(columns, low, high)


def _widest_column(columns: list[list[str]], shares: list[float]) -> tuple[float, float]:
    """(how wide the table is in cells, the share of the column that decides it).

    Both numbers come from one pass so the fit and the box it charges are read off the
    same column: `fit_cells` scales the run by `100 / share`, and `fit_box_px` has to
    scale the cell's fixed box by the same factor.
    """
    widest = 0.0
    deciding = 100.0
    for column, share in zip(columns, shares, strict=False):
        run = max((_mdutil.unbreakable_width(cell) for cell in column), default=1)
        need = run * 100.0 / max(0.1, share)
        if need > widest:
            widest, deciding = need, share
    return widest, deciding


def fit_cells(columns: list[list[str]], shares: list[float]) -> float:
    """How wide the table is in cells of the printed column, judged by its shares.

    A column gets its share of the column, so a run that cannot break inside it needs
    `run * 100 / share` cells of the whole table to stay on one line; the table is as
    narrow as its greediest column asks for. The same number serves a listing's fit —
    `cells * advance * size <= column` — so a table shrinks by the one rule a listing
    does. This is the text only: the cell box the stylesheet adds is `fit_box_px`, and
    the fit charges the two together.
    """
    return _widest_column(columns, shares)[0]


def fit_box_px(columns: list[list[str]], shares: list[float], cell_box_px: float) -> float:
    """The fixed pixels the table spends on the column that decides the fit.

    A padded cell is `run * advance * size + box` wide inside its share, so the table
    needs `(run * advance * size + box) * 100 / share`; the box therefore reaches the
    whole table's width scaled exactly as the cells are. Without it a table whose text
    fills the column still overflowed by its padding — the fit said it fitted and the
    cell left the page.
    """
    widest, share = _widest_column(columns, shares)
    if not widest:
        return 0.0
    return float(cell_box_px) * 100.0 / max(0.1, share)


def colgroup(columns: list[list[str]]) -> str:
    """`<colgroup>` hints, or '' when the table is too narrow to need a strategy."""
    shares = shares_for(columns)
    if not shares:
        return ""
    cols = "".join(f'<col style="width:{share}%">' for share in shares)
    return f"<colgroup>{cols}</colgroup>"
