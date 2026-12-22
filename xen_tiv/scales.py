"""Named modes of 31-EDO, for keeping chords inside one.

A mode is written as its steps from one note to the next, which add up to 31.

Modes that are the same notes begun elsewhere are listed once, because they
allow the same chords: Dorian on D is Diatonic from C, and Hijaz is harmonic
minor begun on its fifth note. Harmonic[8] is harmonics 8 to 15.

Rast, Bayati, Saba and Hijaz are 31-EDO's nearest shapes for maqam scales, with
neutral intervals of 4 and 9 steps. Pelog follows its description as a subset
of nine equal steps (Surjodiningrat et al. 1972, on Central Javanese gamelan),
and Slendro the average 0, 231, 474, 717, 955 cents that Sethares gives from
the same authors. Intonation differs between regions, players and gamelan, so
these are approximations and not a standard.

Orwell, Mothra and Miracle stack one interval: 7, 6 and 3 steps, close to 7/6,
8/7 and 15/14.
"""

from itertools import accumulate

from xen_tiv.edo import N
from xen_tiv.shapes import pitch_classes

SCALE_GROUPS: dict[str, dict[str, tuple[int, ...]]] = {
    "Diatonic and harmonic": {
        "Diatonic": (5, 5, 3, 5, 5, 5, 3),
        "Harmonic minor, Hijaz": (5, 3, 5, 5, 3, 7, 3),
        "Double harmonic, Hijazkar": (3, 7, 3, 5, 3, 7, 3),
        "Harmonic[8]": (5, 5, 4, 4, 4, 3, 3, 3),
    },
    "Neutral thirds": {
        "Rast": (5, 4, 4, 5, 5, 4, 4),
        "Bayati": (4, 4, 5, 5, 3, 5, 5),
        "Saba": (4, 4, 3, 7, 3, 5, 5),
        "Neutral[7]": (5, 4, 5, 4, 5, 4, 4),
    },
    "Gamelan and Japanese": {
        "Pelog": (3, 4, 7, 3, 4, 3, 7),
        "Slendro": (6, 6, 7, 6, 6),
        "Hirajoshi": (5, 3, 10, 3, 10),
    },
    "Xenharmonic": {
        "Orwell[9]": (4, 3, 4, 3, 4, 3, 4, 3, 3),
        "Mothra[6]": (6, 6, 6, 6, 6, 1),
        "Mothra[11]": (5, 1, 5, 1, 5, 1, 5, 1, 5, 1, 1),
        "Miracle[10]": (3, 3, 3, 3, 3, 3, 3, 3, 3, 4),
    },
}
SCALES: dict[str, tuple[int, ...]] = {name: steps for group in SCALE_GROUPS.values() for name, steps in group.items()}


def scale_notes(name: str, root: int) -> tuple[int, ...]:
    """The pitch classes of the named mode, rising from `root`."""
    steps = SCALES[name]
    return tuple((root + above) % N for above in accumulate(steps[:-1], initial=0))


def roots_inside(shape: tuple[int, ...], scale: tuple[int, ...] | None) -> list[int]:
    """Where the shape can start with all its notes in the scale, in the scale's order; anywhere if there is none."""
    if scale is None:
        return list(range(N))
    return [root for root in scale if set(pitch_classes(shape, root)) <= set(scale)]
