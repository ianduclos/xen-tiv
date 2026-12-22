"""The chord tables: every 31-EDO chord shape with its TIV consonance.

Chords are ranked and chosen by the TIV alone. The harmonic reading beside it
is what just intonation and the bass are worked out from; it plays no part in
the ranking. Each table is worked out once and kept.
"""

from dataclasses import dataclass
from functools import cache

from xen_tiv import stack, tiv
from xen_tiv.scales import roots_inside
from xen_tiv.shapes import chord_shapes
from xen_tiv.weights import weights_31

SIZES = (3, 4, 5)       # how many different notes a chord may have


@dataclass(frozen=True)
class Row:
    shape: tuple[int, ...]
    tiv: float                      # TIV consonance, 0-1
    label: str                      # the stack reading, such as "4:5:6", or ""


@cache
def table(size: int) -> list[Row]:
    """Every chord shape of `size` pitch classes, scored."""
    weights = weights_31()
    rows = []
    for shape in chord_shapes(size):
        reading = stack.read(shape)
        rows.append(Row(shape, tiv.consonance(shape, weights), stack.label(reading, shape)))
    return rows


@cache
def _rows_by_shape(size: int) -> dict[tuple[int, ...], Row]:
    return {row.shape: row for row in table(size)}


def row_of(shape: tuple[int, ...]) -> Row | None:
    """The table row of a shape, or None if it is not a chord shape."""
    return _rows_by_shape(len(shape)).get(shape) if len(shape) in SIZES else None


def rank(row: Row) -> tuple:
    """The order of every ranked list: most consonant first, equals in order of shape.

    Mirror images, such as the major and minor triads, have the same TIV score,
    and computers differ in the last digits; without the rounding, those digits
    would decide the order, and a seed would not give the same progression
    everywhere.
    """
    return -round(row.tiv, 6), row.shape


def select(size: int, consonance: tuple[float, float] = (0.0, 1.0),
           scale: tuple[int, ...] | None = None) -> list[Row]:
    """The chord shapes whose TIV consonance lies in the range, most consonant first.

    `scale` keeps the shapes that fit somewhere inside it.
    """
    least, most = consonance
    inside = [row for row in table(size) if least <= row.tiv <= most and roots_inside(row.shape, scale)]
    return sorted(inside, key=rank)


def span(size: int) -> tuple[float, float]:
    """The least and the most consonant chord of this size."""
    scores = [row.tiv for row in table(size)]
    return min(scores), max(scores)


def same_share(consonance: tuple[float, float], before: int, after: int) -> tuple[float, float]:
    """The range that holds the same share of the chords of size `after` as `consonance` does of size `before`.

    The TIV scores larger chords lower, so a range chosen for one size means
    something else for another. The share does not: the most consonant fifth
    stays the most consonant fifth.
    """
    if before == after:
        return consonance
    old = sorted((row.tiv for row in table(before)), reverse=True)
    new = sorted((row.tiv for row in table(after)), reverse=True)
    above = sum(score > consonance[1] for score in old) / len(old)      # too consonant for the range
    upto = sum(score >= consonance[0] for score in old) / len(old)      # those, and the ones inside
    most = 1.0 if above == 0 else new[min(round(above * len(new)), len(new) - 1)]
    least = new[max(round(upto * len(new)) - 1, 0)]
    return min(least, most), most


def reach_into(consonance: tuple[float, float], size: int, scale: tuple[int, ...] | None,
               enough: int = 10) -> tuple[float, float]:
    """The range, its lower end moved down if need be until `enough` chords of the scale lie inside.

    Some modes, such as Pelog, hold no chord that is among the most consonant.
    """
    least, most = consonance
    if scale is None:
        return consonance
    inside = 0
    for row in select(size, (0.0, most), scale):
        inside += len(roots_inside(row.shape, scale))
        if inside >= enough:
            return min(least, row.tiv), most
    return 0.0, most
