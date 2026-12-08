#!/usr/bin/env python3
"""Read a drawing as boxes rather than as corner characters.

`readability` used to count `┌` against `┐` over a whole fence. A flow diagram with
three boxes on one row and two on the next is a correct drawing with unequal totals, so
that count reported 923 "defects" in a book whose corners, checked row by row, all pair.
What a reader actually sees is different: a box whose bottom edge is missing, or whose
walls sit at different columns than its top. This module answers that question — which
boxes exist, and does each one close where it opened — so a gate can be built on it.

Pairing is LIFO within a row (`┌─┌─┐─┐` opens an outer box around an inner one), and a
top edge closes at the first bottom edge below it that starts in the same column.

Two junction glyphs decide whether a row is a box edge at all, and they run in opposite
directions:

- `┌───┴───┐` carries a `┴`, so a stem arrives from above and splits into the two
  verticals below: the row is a fork, its `┌`/`┐` are elbows turning downward, and it opens
  no box unless a bottom edge below closes its own columns. Read as a top it pairs with
  whatever bottom sits further down in that column and reports a skewed box in a drawing
  that is correct; dropped outright, a box whose top carries an incoming stem and whose
  bottom disagrees with it is a real ragged border that would go unreported.
- `└───┬───┘` carrying a `┬` is a real bottom edge: the box closes and the `┬` is a stem
  leaving it downward towards the next stage. Such rows must stay bottoms — skipping them
  strips closed boxes of their own edge and mispairs the rest of the fence. A merge row
  (two branch verticals meeting an edge above) has the same glyphs, so it is not told
  apart by shape; it is told apart by which box owns it, see `_claimed`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

FORK = "┴"
TOPS = ("┌", "╔")
TOPS_RIGHT = ("┐", "╗")
BOTTOMS = ("└", "╚")
BOTTOMS_RIGHT = ("┘", "╝")


@dataclass
class Box:
    """One drawn box: where its edges sit, and whether the bottom was found."""

    top: int
    left: int
    right: int
    bottom: int = -1
    bottom_left: int = -1
    bottom_right: int = -1
    kind: str = "closed"
    children: list[Box] = field(default_factory=list)

    @property
    def closed(self) -> bool:
        """The bottom edge was found."""
        return self.bottom >= 0

    @property
    def aligned(self) -> bool:
        """The bottom edge starts and ends where the top edge does."""
        return self.closed and (self.bottom_left, self.bottom_right) == (self.left, self.right)


def _pairs(line: str, left: tuple[str, ...], right: tuple[str, ...]) -> list[tuple[int, int]]:
    """Every `left…right` pair on one row, innermost pairs closed first."""
    found: list[tuple[int, int]] = []
    pending: list[int] = []
    for column, char in enumerate(line):
        if char in left:
            pending.append(column)
        elif char in right and pending:
            found.append((pending.pop(), column))
    return found


def _claimed(tops: list[Box], box: Box, bottom: tuple[int, int, int]) -> bool:
    """Whether a nearer box's own edge is this bottom: that box closes here, not this one."""
    row, left, right = bottom
    return any(
        box.top < other.top < row and (other.left, other.right) == (left, right)
        for other in tops
        if other is not box
    )


def _bottom_edge(
    tops: list[Box], box: Box, bottoms: list[tuple[int, int, int]], *, fork: bool = False
) -> tuple[int, int, int] | None:
    """The bottom edge that closes this box, or None when its column carries none.

    A bottom edge at the top's own two columns is the box's own edge; only when no such
    edge exists is the nearest one below sharing its left column taken, which is what makes
    a genuinely ragged box visible instead of silently unpaired. An edge that is a nearer
    box's own bottom closes that nearer box, not this one; when the column carries nothing
    else, the nearest such edge is still reported, so a box that did not close in its own
    columns stays visible rather than vanishing from the count.

    A fork row stops one step short of that last fallback (`fork=True`): its corners turn
    down into columns that another box fills further down, so an edge a nearer box already
    owns is that box's bottom, and taking it reports a skewed box in a drawing that is
    correct. A fork whose own columns are closed still gets its edge, which is how a box
    that receives a stem and closes at a different column stays reported.

    The same ownership test applies to `own`: an elbow row whose two corners happen to sit
    on the columns of a box further down would otherwise read as closed on that box's
    bottom, and the elbow would stop looking like what it is.
    """
    own = [
        b
        for b in bottoms
        if b[0] > box.top and b[1] == box.left and b[2] == box.right and not _claimed(tops, box, b)
    ]
    column = [b for b in bottoms if b[0] > box.top and b[1] == box.left]
    unclaimed = [b for b in column if not _claimed(tops, box, b)]
    if fork:
        return (own or unclaimed or [None])[0]
    return (own or unclaimed or column or [None])[0]


def boxes(body: list[str]) -> list[Box]:
    """Every box a drawing opens, with its bottom edge matched where one exists."""
    tops: list[Box] = []
    forks: list[Box] = []
    for row, line in enumerate(body):
        for left, right in _pairs(line, TOPS, TOPS_RIGHT):
            box = Box(top=row, left=left, right=right)
            (forks if FORK in line[left + 1 : right] else tops).append(box)
    bottoms: list[tuple[int, int, int]] = [
        (row, left, right)
        for row, line in enumerate(body)
        for left, right in _pairs(line, BOTTOMS, BOTTOMS_RIGHT)
    ]
    for box in tops:
        _close(tops, box, bottoms, body)
    # a fork row opens a box only where a bottom edge below closes its own columns: the
    # branching row of a flow diagram owns none, while a top that receives a stem does
    kept: list[Box] = []
    for box in forks:
        if _close(tops, box, bottoms, body, fork=True):
            kept.append(box)
    tops.extend(kept)
    for box in tops:
        for other in tops:
            if (
                other is not box
                and box.top < other.top <= (box.bottom if box.closed else len(body))
                and box.left < other.left
                and other.right < box.right
            ):
                box.children.append(other)
    return tops


def _close(
    tops: list[Box],
    box: Box,
    bottoms: list[tuple[int, int, int]],
    body: list[str],
    fork: bool = False,
) -> bool:
    """Pair a top with the bottom edge that closes it; False when it owns no edge at all."""
    edge = _bottom_edge(tops, box, bottoms, fork=fork)
    if edge is None:
        if not _has_bottom_at(body, box):
            box.kind = "open"
        return False
    row, left, right = edge
    box.bottom, box.bottom_left, box.bottom_right = row, left, right
    box.kind = "closed" if box.aligned else "skewed"
    return True


def _has_bottom_at(body: list[str], box: Box) -> bool:
    """A bottom edge somewhere below in the same column, whatever its width."""
    return any(box.left < len(line) and line[box.left] in BOTTOMS for line in body[box.top + 1 :])


def defects(body: list[str]) -> list[Box]:
    """The boxes a reader would see as broken: open ones, and skewed ones."""
    return [box for box in boxes(body) if box.kind != "closed"]


def summary(body: list[str]) -> dict[str, int]:
    """How many boxes of each kind a drawing contains."""
    counts = {"closed": 0, "open": 0, "skewed": 0}
    for box in boxes(body):
        counts[box.kind] += 1
    return counts
