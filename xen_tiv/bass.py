"""The bass note: the fundamental a chord implies.

Read as part of a harmonic stack, a chord points to a 1 that need not be one
of its notes: 10:12:15, a minor triad, points to a note a major third below
its root. That note, placed below the upper voices, is the bass. A chord with
no reading gets its lowest voice doubled instead.
"""

from xen_tiv.edo import N
from xen_tiv.stack import read
from xen_tiv.voicing import BASS, instances


def bass_step(pcs: tuple[int, ...], upper: tuple[int, ...], previous: int | None = None) -> int:
    """The bass for the chord `pcs` voiced as `upper`, near the bass before it when there is one."""
    reading = read(pcs)
    pc = min(upper) % N if reading is None else round(reading.fundamental_cents * N / 1200) % N
    options = instances(pc, *BASS)
    below = [s for s in options if s < min(upper)]
    if not below:
        return options[0]
    if previous is None:
        return below[-1]
    return min(below, key=lambda s: (abs(s - previous), s))
