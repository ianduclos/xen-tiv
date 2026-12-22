"""Voice leading: the inversion that makes the biggest jump as small as possible.

Voice i of the old chord becomes voice i of the new one. Every way of giving
the new notes to the voices is tried (each note used at least once), which
includes every inversion; a voice takes the octave nearest to where it was,
inside its range. Ways that make two voices meet or cross are avoided. Of the
others, the one whose biggest jump is smallest wins, then the one that moves
least in all.
"""

from functools import lru_cache
from itertools import combinations, permutations, product

from xen_tiv.edo import N
from xen_tiv.voicing import instances, voice_ranges


def largest_move(a: tuple[int, ...], b: tuple[int, ...]) -> int:
    """The furthest any voice moves, in steps."""
    return max(abs(x - y) for x, y in zip(a, b))


def _nearest(old: int, pc: int, window: tuple[int, int]) -> int:
    """The step of pitch class `pc` nearest to where the voice was; the lower one on a tie."""
    return min(instances(pc, *window), key=lambda s: (abs(s - old), s))


def _crossings(voices: tuple[int, ...]) -> int:
    """How many pairs of voices are out of order or on the same step."""
    return sum(lower >= higher for lower, higher in combinations(voices, 2))


def out_of_reach(voices: tuple[int, ...], pcs: tuple[int, ...], furthest: int) -> bool:
    """A quick test that saves working out the voice leading: True if some voice must move more than `furthest`.

    That is so when a voice has no note of the chord nearby in any octave, or
    a note has no voice nearby. False promises nothing.
    """
    apart = [[min((voice - pc) % N, (pc - voice) % N) for pc in pcs] for voice in voices]
    return max(map(min, apart)) > furthest or max(map(min, zip(*apart))) > furthest


@lru_cache(maxsize=100_000)
def lead(previous: tuple[int, ...], pcs: tuple[int, ...]) -> tuple[tuple[int, ...], int]:
    """The next voicing for the pitch classes `pcs`, and how many steps the voices move in all."""
    landing = [{pc: _nearest(old, pc, window) for pc in pcs}
               for old, window in zip(previous, voice_ranges(len(previous)))]
    if len(previous) == len(pcs):
        assignments = permutations(pcs)
    else:               # some notes are doubled, but none may be left out
        assignments = (one for one in product(pcs, repeat=len(previous)) if len(set(one)) == len(pcs))
    best = None
    for assignment in assignments:
        voices = tuple(landing[i][pc] for i, pc in enumerate(assignment))
        unison = len(set(voices)) < len(voices)         # two voices on one step sound as one
        moved = sum(abs(new - old) for new, old in zip(voices, previous))
        key = (unison, _crossings(voices), largest_move(previous, voices), moved, voices)
        if best is None or key < best:
            best = key
    return best[4], best[3]
