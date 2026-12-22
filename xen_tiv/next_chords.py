"""Which chords can follow this one: ranked by distance in the Tonal Interval Space.

Every chord shape inside the consonance range is tried from all 31 roots. The
ones whose distance from the current chord lies inside the distance range are
listed, nearest first.
"""

from dataclasses import dataclass
from functools import cache

import numpy as np

from xen_tiv import tiv
from xen_tiv.scales import roots_inside
from xen_tiv.shapes import pitch_classes
from xen_tiv.tables import Row, rank, select, table
from xen_tiv.weights import weights_31


@dataclass(frozen=True)
class Neighbour:
    root: int
    row: Row
    distance: float
    shared: int                     # how many pitch classes it has in common with the current chord


@cache
def _vectors(size: int) -> dict[tuple[int, ...], np.ndarray]:
    """The TIV of every shape of this size, from root 0."""
    return {row.shape: tiv.vector(row.shape, weights_31()) for row in table(size)}


def neighbours(pcs: tuple[int, ...], size: int, consonance: tuple[float, float],
               distance: tuple[float, float], scale: tuple[int, ...] | None = None) -> list[Neighbour]:
    """Every chord inside both ranges, nearest first; at the same distance, the more consonant first."""
    rows = select(size, consonance, scale)
    if not rows:
        return []
    vectors = np.array([_vectors(len(row.shape))[row.shape] for row in rows])
    here = tiv.vector(pcs, weights_31())
    apart = np.linalg.norm(tiv.transposed(vectors) - here, axis=2)      # one row per shape, one column per root

    found = []
    for i, root in np.argwhere((apart >= max(distance[0], tiv.SAME_CHORD)) & (apart <= distance[1])):
        row, root = rows[i], int(root)
        if root not in roots_inside(row.shape, scale):
            continue
        shared = len(set(pcs) & set(pitch_classes(row.shape, root)))
        found.append(Neighbour(root, row, float(apart[i, root]), shared))
    found.sort(key=lambda c: (round(c.distance, 6), rank(c.row), c.root))
    return found
