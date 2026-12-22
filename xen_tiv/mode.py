"""The most consonant seven-note mode that holds a chord.

Every seven-note set of 31-EDO that can be played as a scale (no step smaller
than 2 of the 31, none wider than 7) is scored by roughness: the beating of
each pair of its notes, summed. Of the sets that contain all the chord's notes
the least rough wins; among sets nearly as smooth, the one keeping most notes
of the mode before.

A chord with two notes one step apart is tried again allowing steps of 1.
Some five-note chords have more wide gaps than their two added notes can fill;
those have no mode.

Here the partials are weighted by the ear's sensitivity (the A curve), which
the roughness behind the TIV weights is not.
"""

from collections.abc import Iterator
from functools import cache, lru_cache

import numpy as np

from xen_tiv.edo import N
from xen_tiv.roughness import ear_weighted, harmonic_tone, roughness_between

DEGREES = 7
MIN_STEP = 2            # no two notes of the scale closer than this
MAX_STEP = 7            # and no gap wider than this
NEAR = 1.02             # sets within 2% of the smoothest count as equally smooth: the mode before decides among them
MIDDLE_C_HZ = 261.626   # the pairs are heard in the octave from middle C


def _step_patterns(total: int, parts: int, low: int, high: int) -> Iterator[tuple[int, ...]]:
    """Every ordered way to write `total` as `parts` steps from `low` to `high`."""
    if parts == 1:
        if low <= total <= high:
            yield (total,)
        return
    for first in range(low, high + 1):
        for rest in _step_patterns(total - first, parts - 1, low, high):
            yield (first,) + rest


@cache
def interval_roughness() -> np.ndarray:
    """How rough two notes are, by how many steps apart they sit round the circle (0 to 15).

    A scale is played over several octaves, so a pair is heard both ways up:
    the interval and what is left of the octave, averaged.
    """
    def heard(steps: int) -> float:
        low = ear_weighted(harmonic_tone(MIDDLE_C_HZ))
        high = ear_weighted(harmonic_tone(MIDDLE_C_HZ * 2.0 ** (steps / N)))
        return roughness_between(low, high)

    return np.array([0.0] + [(heard(i) + heard(N - i)) / 2 for i in range(1, N // 2 + 1)])


@cache
def _scales(low: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Every playable scale from every root: its notes (rows of 7), the same as a bit mask, and its roughness."""
    families = sorted({min(steps[r:] + steps[:r] for r in range(DEGREES))
                       for steps in _step_patterns(N, DEGREES, low, MAX_STEP)})
    from_zero = np.cumsum([(0,) + steps[:-1] for steps in families], axis=1)
    i, j = np.triu_indices(DEGREES, k=1)
    apart = from_zero[:, j] - from_zero[:, i]
    family_roughness = interval_roughness()[np.minimum(apart, N - apart)].sum(axis=1)

    notes = ((from_zero[:, None, :] + np.arange(N)[None, :, None]) % N).reshape(-1, DEGREES)
    masks = (np.int64(1) << notes.astype(np.int64)).sum(axis=1)
    return notes, masks, np.repeat(family_roughness, N)


def _mask(pcs: tuple[int, ...]) -> int:
    return sum(1 << (p % N) for p in set(pcs))


@lru_cache(maxsize=10_000)
def consonant_mode(chord: tuple[int, ...], previous: tuple[int, ...] | None = None) -> tuple[int, ...] | None:
    """Seven pitch classes, rising, that hold the chord; None if no playable scale can.

    `previous` is the mode of the chord before, if there is one.
    """
    wanted, before = _mask(chord), _mask(previous or ())
    for low in (MIN_STEP, 1):
        notes, masks, rough = _scales(low)
        holds = np.flatnonzero((masks & wanted) == wanted)
        if not len(holds):
            continue
        smooth = holds[rough[holds] <= rough[holds].min() * NEAR + 1e-12]
        kept = {k: (int(masks[k]) & before).bit_count() for k in smooth}
        # Rounded, so that equals (mirror images) are settled by their notes and not by the last digits.
        best = min(smooth, key=lambda k: (-kept[k], round(rough[k], 6), tuple(sorted(notes[k]))))
        return tuple(sorted(int(p) for p in notes[best]))
    return None
