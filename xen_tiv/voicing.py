"""Placing a chord's pitch classes as actual notes, one per voice.

The upper voices sit between G3 and C6, each in its own window of an octave
and a half; the windows overlap. The bass sits between C1 and G2.
"""

from xen_tiv.edo import N

UPPER = (111, 186)      # G3 to C6
BASS = (31, 80)         # C1 to G2
VOICE_WIDTH = 46        # each voice may roam 1.5 octaves


def voice_ranges(count: int) -> list[tuple[int, int]]:
    """`count` overlapping windows, lowest first, spread over the upper range."""
    if count == 1:
        return [UPPER]
    room = UPPER[1] - UPPER[0] - VOICE_WIDTH
    starts = [UPPER[0] + round(i * room / (count - 1)) for i in range(count)]
    return [(s, s + VOICE_WIDTH) for s in starts]


def instances(pc: int, lo: int, hi: int) -> list[int]:
    """Every step with pitch class `pc` inside [lo, hi]."""
    first = lo + (pc - lo) % N
    return list(range(first, hi + 1, N))


def close_voicing(pcs: tuple[int, ...], count: int) -> tuple[int, ...]:
    """A first chord, with nothing before it to lead from: one step per voice, ascending.

    The lowest voice takes the first pitch class; the rest are stacked upward
    as closely as their ranges allow. A chord with fewer notes than there are
    voices starts again from its first note, doubled higher up.
    """
    ranges = voice_ranges(count)
    voices = [instances(pcs[0], *ranges[0])[0]]
    for i in range(1, count):
        options = instances(pcs[i % len(pcs)], *ranges[i])
        above = [s for s in options if s > voices[-1]]
        voices.append(above[0] if above else options[-1])
    return tuple(voices)
