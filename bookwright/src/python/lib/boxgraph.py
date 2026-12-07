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
"""

from __future__ import annotations

from dataclasses import dataclass, field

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


def boxes(body: list[str]) -> list[Box]:
    """Every box a drawing opens, with its bottom edge matched where one exists."""
    tops: list[Box] = []
    for row, line in enumerate(body):
        for left, right in _pairs(line, TOPS, TOPS_RIGHT):
            tops.append(Box(top=row, left=left, right=right))
    bottoms: list[tuple[int, int, int]] = [
        (row, left, right)
        for row, line in enumerate(body)
        for left, right in _pairs(line, BOTTOMS, BOTTOMS_RIGHT)
    ]
    for box in tops:
        # a bottom edge at the top's own two columns is this box's own edge; only when
        # no such edge exists is the nearest one sharing its left column taken, which is
        # what makes a genuinely ragged box visible instead of silently mispaired
        same = [b for b in bottoms if b[0] > box.top and b[1] == box.left and b[2] == box.right]
        below = same or [b for b in bottoms if b[0] > box.top and b[1] == box.left]
        if below:
            row, left, right = below[0]
            box.bottom, box.bottom_left, box.bottom_right = row, left, right
            box.kind = "closed" if box.aligned else "skewed"
        elif not _has_bottom_at(body, box):
            box.kind = "open"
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
