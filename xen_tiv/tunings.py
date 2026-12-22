"""The tunings: how a chord's steps become Hz.

equal: every step at its 31-EDO pitch.
just:  adaptive just intonation. Each chord takes the exact ratios of its
       harmonic-stack reading, placed so its notes sit on average where 31-EDO
       puts them. "Adaptive" because a note's pitch depends on the chord it is
       in; the same chord always sounds the same.

A chord with no reading has no ratios to take: it is played in 31-EDO.

Everything is worked in cents away from the 31-EDO pitch of each note.
"""

from dataclasses import dataclass

from xen_tiv.chord import Chord
from xen_tiv.edo import N, cents, equal_hz
from xen_tiv.stack import ODDS, Reading, odd_cents, pc_distance, read

TUNINGS = ("equal", "just")
BASS_TOLERANCE = 25.0       # cents: how far a bass note outside the chord may be from a stack member


@dataclass(frozen=True)
class Tuned:
    hz: tuple[float, ...]           # the upper voices, then the bass if there is one
    cents: tuple[float, ...]        # each note's deviation from its 31-EDO pitch
    has_ratios: bool                # False when just intonation found no reading to take ratios from


def _wrap(c: float) -> float:
    """Into -600..600 cents."""
    return (c + 600.0) % 1200.0 - 600.0


def _member_of(pc: int, chord: Chord, reading: Reading) -> int | None:
    """The stack member a pitch class plays; None for a bass that matches none."""
    if pc in chord.pcs:
        return reading.odds[chord.pcs.index(pc)]

    def off(odd: int) -> float:
        return pc_distance(odd_cents(odd) + reading.fundamental_cents, cents(pc))

    nearest = min(ODDS, key=off)
    return nearest if off(nearest) <= BASS_TOLERANCE else None


def _just_deviations(chord: Chord, reading: Reading) -> list[float]:
    """How far each note moves from 31-EDO, so that the ratios are exact and the moves average zero."""
    moves = []
    for step in chord.steps:
        member = _member_of(step % N, chord, reading)
        moves.append(None if member is None else
                     _wrap(reading.fundamental_cents + odd_cents(member) - cents(step % N)))
    # Counted from the first note's own move, so that the average does not depend on where the reading was placed.
    moves = [None if m is None else _wrap(m - moves[0]) for m in moves]
    known = [m for m in moves if m is not None]
    centre = sum(known) / len(known)
    return [0.0 if m is None else m - centre for m in moves]


def tune(chord: Chord, tuning: str) -> Tuned:
    """The chord in Hz."""
    if tuning not in TUNINGS:
        raise ValueError(f"tuning must be one of {', '.join(TUNINGS)}")
    reading = read(chord.pcs) if tuning == "just" else None
    deviations = _just_deviations(chord, reading) if reading else [0.0] * len(chord.steps)
    hz = tuple(equal_hz(step) * 2.0 ** (d / 1200.0) for step, d in zip(chord.steps, deviations))
    return Tuned(hz, tuple(deviations), tuning == "equal" or reading is not None)
