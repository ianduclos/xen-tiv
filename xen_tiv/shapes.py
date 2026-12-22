"""Chord shapes: sets of pitch classes, each counted once for all transpositions.

A shape is written starting at 0, in ascending order, in its most compact
form: the rotation spanning the fewest steps, ties broken by the smallest
tuple. That is close position, so (0, 10, 18) stands for every major triad
in 31-EDO.
"""

from functools import cache
from itertools import combinations

from xen_tiv.edo import N


def _rotations(shape: tuple[int, ...], n: int) -> list[tuple[int, ...]]:
    """The shape written from each of its notes in turn."""
    return [tuple(sorted((p - base) % n for p in shape)) for base in shape]


@cache
def chord_shapes(size: int, n: int = N) -> list[tuple[int, ...]]:
    """Every chord shape with `size` pitch classes in n steps."""
    shapes = []
    for rest in combinations(range(1, n), size - 1):
        shape = (0,) + rest
        if shape == min(_rotations(shape, n), key=lambda r: (r[-1], r)):
            shapes.append(shape)
    return shapes


def pitch_classes(shape: tuple[int, ...], root: int, n: int = N) -> tuple[int, ...]:
    """The shape moved up to `root`, as sorted pitch classes."""
    return tuple(sorted((root + p) % n for p in shape))
