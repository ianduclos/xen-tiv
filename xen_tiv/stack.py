"""Reading a chord as part of one harmonic stack.

A harmonic stack is 1, 2, 3, 4... times a base frequency. Octaves aside,
each member is known by its odd part (5, 10 and 20 are all "5"). A chord
reads as the odd parts whose pitch classes match its notes within a
tolerance, choosing the reading whose largest odd part (its "limit") is
smallest: a major triad is 1, 5, 3 (4:5:6), limit 5; a minor triad is
5, 3, 15 (10:12:15), limit 15.

The reading does two jobs: it gives the exact ratios for just intonation, and
its 1 is the bass note. It has no say in which chords are chosen.
"""

import math
from dataclasses import dataclass

from xen_tiv.edo import N, cents

# The odd numbers below 32 with no prime factor above 11: the members a reading may use.
ODDS = (1, 3, 5, 7, 9, 11, 15, 21, 25, 27)


@dataclass(frozen=True)
class Reading:
    odds: tuple[int, ...]           # one per note, in the chord's order
    limit: int                      # the largest odd part
    fundamental_cents: float        # the stack's 1, as a pitch class 0-1200
    errors: tuple[float, ...]       # each note's distance from its member, cents


def odd_cents(odd: int) -> float:
    """Where a stack member sits above the stack's 1, octaves aside."""
    return (1200.0 * math.log2(odd)) % 1200.0


def pc_distance(a: float, b: float) -> float:
    """The distance between two pitch classes in cents, the short way round."""
    d = abs(a - b) % 1200.0
    return min(d, 1200.0 - d)


def _reading_from(fundamental: float, note_cents: list[float], tolerance: float) -> Reading | None:
    """The chord read with its 1 at `fundamental`, or None if a note matches no member."""
    odds, errors = [], []
    for c in note_cents:
        above = (c - fundamental) % 1200.0
        match = next((o for o in ODDS if pc_distance(odd_cents(o), above) <= tolerance), None)
        if match is None:
            return None
        odds.append(match)
        errors.append(pc_distance(odd_cents(match), above))
    return Reading(tuple(odds), max(odds), fundamental % 1200.0, tuple(errors))


def read(pcs: tuple[int, ...], n: int = N, tolerance: float = 12.0) -> Reading | None:
    """The simplest harmonic-stack reading of the chord, or None if it has none."""
    note_cents = [cents(p, n) % 1200.0 for p in pcs]
    best = None
    for c in note_cents:
        for odd in ODDS:                # suppose this note is that member
            reading = _reading_from(c - odd_cents(odd), note_cents, tolerance)
            if reading is None:
                continue
            if best is None or (reading.limit, sum(reading.errors)) < (best.limit, sum(best.errors)):
                best = reading
    return best


def members(reading: Reading, pcs: tuple[int, ...], n: int = N) -> list[int]:
    """The stack members of the chord's notes, in its order, in lowest terms: [4, 5, 6]."""
    lowest = reading.odds[0] * 2**10
    out = [lowest]
    for p, odd in zip(pcs[1:], reading.odds[1:]):
        above = cents(p - pcs[0], n)
        octaves = round(math.log2(lowest * 2.0 ** (above / 1200.0) / odd))
        out.append(odd * 2**octaves)
    divisor = math.gcd(*out)
    return [m // divisor for m in out]


def label(reading: Reading | None, pcs: tuple[int, ...], n: int = N) -> str:
    """The reading as text, such as "4:5:6"; empty when there is none."""
    if reading is None:
        return ""
    return ":".join(str(m) for m in members(reading, pcs, n))
