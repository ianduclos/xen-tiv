"""Writing a progression: a beam search over the chord tables.

The candidates are chord shapes inside the consonance range, from all 31
roots, or only those inside a chosen mode. A step from one chord to the next is allowed when its distance lies
inside the distance range and no voice has to move too far. Among allowed
steps, the search prefers those that follow a tension curve: a chord's tension
is the mean of its dissonance and its distance from the chord before. The
cheapest partial progressions are kept at each position. The result is a loop:
the search goes one step further than the last chord, back to the first, so
that this step is as good as the others. A seed makes the result repeatable.
"""

from dataclasses import dataclass
from functools import cache

import numpy as np

from xen_tiv import tiv
from xen_tiv.chord import Chord, Choice, sequence
from xen_tiv.edo import N
from xen_tiv.scales import roots_inside
from xen_tiv.shapes import pitch_classes
from xen_tiv.tables import Row, rank, row_of, select
from xen_tiv.voice_leading import largest_move, lead, out_of_reach
from xen_tiv.voicing import close_voicing
from xen_tiv.weights import weights_31

CHILDREN = 12                   # chords tried after each partial progression, per position
JITTER = 0.02                   # the seed's share in each step's cost
VOICE_LEADING_WEIGHT = 0.01     # what one step of voice movement costs


@dataclass(frozen=True)
class Settings:
    length: int = 8
    size: int = 3                                   # notes in a chord
    consonance: tuple[float, float] = (0.6, 1.0)    # the least and most consonant chord allowed
    distance: tuple[float, float] = (0.12, 0.7)     # the nearest and furthest step between neighbours, as TIV distance
    bass: bool = False                              # add the implied fundamental below the voices
    max_move: int = 8                               # the furthest any voice may move, in steps
    scale: tuple[int, ...] | None = None            # keep every chord inside these pitch classes
    tension: tuple[float, ...] = (0.2, 0.3, 0.45, 0.6, 0.7, 0.55, 0.35, 0.2)   # stretched over the length
    beam: int = 40                                  # partial progressions kept at each position
    most_shapes: int = 60                       # at most this many shapes are tried   
    tries: int = 12                                 # first chords tried, when a start finds no way back to itself
    repeat_cost: float = 0.1                        # what it costs to come back to a chord already heard, each time
    come_home: bool = True                          # come back to the first chord's own voicing if possible
    spread: bool = True                             # take those shapes evenly from the range; False: only its most consonant


@dataclass(frozen=True)
class NoProgression:
    reason: str


@dataclass(frozen=True)
class Candidate:
    root: int
    row: Row
    pcs: tuple[int, ...]


@dataclass(frozen=True)
class Pool:
    candidates: list[Candidate]
    vectors: np.ndarray             # one TIV per candidate
    consonance: np.ndarray
    widest: float                   # the largest distance between two of its shapes, which scales distance to tension


def _chosen_rows(s: Settings) -> list[Row]:
    """The shapes the search may use, most consonant first."""
    rows = select(s.size, s.consonance, s.scale)
    if len(rows) <= s.most_shapes or not s.spread:
        return rows[: s.most_shapes]
    return [rows[i] for i in np.linspace(0, len(rows) - 1, s.most_shapes).round().astype(int)]


@cache
def _pool(s: Settings) -> Pool | None:
    """The candidate chords for these settings, or None if no chord fits them."""
    rows = _chosen_rows(s)
    if not rows:
        return None
    candidates = [Candidate(root, row, pitch_classes(row.shape, root))
                  for row in rows for root in roots_inside(row.shape, s.scale)]
    vectors = np.array([tiv.vector(c.pcs, weights_31()) for c in candidates])
    from_zero = np.array([tiv.vector(row.shape, weights_31()) for row in rows])
    widest = np.linalg.norm(from_zero[:, None, :] - from_zero[None, :, :], axis=2).max()
    return Pool(candidates, vectors, np.array([c.row.tiv for c in candidates]), float(widest) or 1.0)


def _only(pool: Pool, k: int) -> Pool:
    """A pool holding one chord: the last position must return to the first chord."""
    return Pool([pool.candidates[k]], pool.vectors[k : k + 1], pool.consonance[k : k + 1], pool.widest)


def _tension(consonance, distance, widest: float):
    """How tense a chord is: the mean of its dissonance and its distance from the chord before, each 0 to 1."""
    return ((1.0 - consonance) + distance / widest) / 2.0


def tensions(s: Settings, chords: list[Chord]) -> list[float | None]:
    """The tension of each chord of a loop: the first comes after the last."""
    pool = _pool(s)
    if pool is None:
        return [None] * len(chords)
    weights = weights_31()
    return [float(_tension(row_of(b.shape).tiv, tiv.distance(a.pcs, b.pcs, weights), pool.widest))
                     for a, b in zip([chords[-1]] + chords, chords)]


def replace_chord(s: Settings, chords: list[Chord], place: int, target: float) -> Choice | NoProgression:
    """Another chord for one place, as near the target tension as the settings allow. The others stay.

    The new chord must suit both neighbours: inside the distance range from
    each, and with no voice moving too far on either side.
    """
    pool = _pool(s)
    if pool is None:
        return NoProgression("No chord fits these settings.")
    before, after = chords[place - 1], chords[(place + 1) % len(chords)]
    from_before, to_after = (np.linalg.norm(pool.vectors - tiv.vector(c.pcs, weights_31()), axis=1)
                             for c in (before, after))
    near = np.ones(len(pool.candidates), dtype=bool)
    for distance in (from_before, to_after):
        near &= (distance >= max(s.distance[0], tiv.SAME_CHORD)) & (distance <= s.distance[1])
    miss = (_tension(pool.consonance, from_before, pool.widest) - target) ** 2
    for k in np.argsort(np.round(miss, 9), kind="stable"):
        if not near[k]:
            continue
        pcs = pool.candidates[k].pcs
        if out_of_reach(before.voices, pcs, s.max_move) or out_of_reach(pcs, after.pcs, s.max_move):
            continue
        voices, _ = lead(before.voices, pcs)
        voices_after = after.voices if place == len(chords) - 1 else lead(voices, after.pcs)[0]
        if max(largest_move(before.voices, voices), largest_move(voices, voices_after)) <= s.max_move:
            return pool.candidates[k].root, pool.candidates[k].row.shape
    return NoProgression("No other chord fits between its two neighbours. Widen a range and make the progression again.")


def _no_chord(position: int, s: Settings, any_near: bool, last: bool) -> NoProgression:
    """Say which limit left nothing to choose."""
    what = (f"a voice would have to move more than {s.max_move} steps" if any_near else
            f"no candidate is between {s.distance[0]:g} and {s.distance[1]:g} away from the chord before")
    home = " (the way back to the first chord)" if last else ""
    return NoProgression(f"No chord fits at position {position + 1}: {what}{home}. "
                         "Widen a range, or try another seed.")


def generate(s: Settings, seed: int) -> list[Chord] | NoProgression:
    """A voice-led loop of `length` chords, or the reason there is none."""
    pool = _pool(s)
    if pool is None:
        return NoProgression("No chord fits these settings. Widen the consonance range.")
    reason = None
    for attempt in range(s.tries):
        rng = np.random.default_rng([seed, attempt] if attempt else seed)
        found = _search(s, pool, rng)
        if not isinstance(found, NoProgression):
            return found
        reason = reason or found
    return reason


def _search(s: Settings, pool: Pool, rng: np.random.Generator) -> list[Chord] | NoProgression:
    """One search, from a first chord drawn by `rng`."""
    voice_count = s.size
    targets = np.interp(np.linspace(0, 1, s.length), np.linspace(0, 1, len(s.tension)), s.tension)

    # The first chord is drawn from the most consonant tenth of the pool.
    by_consonance = sorted(range(len(pool.candidates)), key=lambda k: rank(pool.candidates[k].row))
    top = by_consonance[: max(1, len(by_consonance) // 10)]
    first = top[int(rng.integers(len(top)))]
    home = _only(pool, first)

    # A partial progression: (cost, its chords as pool positions, its last voicing).
    start = close_voicing(pool.candidates[first].pcs, voice_count)
    beam = [(0.0, (first,), start)]
    for position in range(1, s.length + 1):
        last = position == s.length             # the return to the first chord, which is not written twice
        here = home if last else pool
        any_near = False
        longer = []
        for cost, chords, voices in beam:
            distance = np.linalg.norm(here.vectors - pool.vectors[chords[-1]], axis=1)
            near = (distance >= max(s.distance[0], tiv.SAME_CHORD)) & (distance <= s.distance[1])
            any_near = any_near or bool(near.any())
            tension = _tension(here.consonance, distance, pool.widest)
            step_cost = (tension - targets[position % s.length]) ** 2 + rng.random(len(distance)) * JITTER
            accepted = 0
            for k in np.argsort(step_cost, kind="stable"):
                if not near[k]:
                    continue
                if out_of_reach(voices, here.candidates[k].pcs, s.max_move):
                    continue
                next_voices, movement = lead(voices, here.candidates[k].pcs)
                if largest_move(voices, next_voices) > s.max_move:
                    continue
                heard = 0 if last else chords.count(int(k))
                total = cost + float(step_cost[k]) + VOICE_LEADING_WEIGHT * movement + s.repeat_cost * heard
                longer.append((total, chords + (first if last else int(k),), next_voices))
                accepted += 1
                if accepted == CHILDREN:
                    break
        if not longer:
            return _no_chord(position, s, any_near, last)
        longer.sort(key=lambda p: (p[0], p[1]))
        beam = longer[: s.beam]

    if s.come_home:
        longer.sort(key=lambda p: (largest_move(p[2], start), p[0], p[1]))
        beam = longer
    best = [pool.candidates[k] for k in beam[0][1][:-1]]
    return sequence([(c.root, c.row.shape) for c in best], voice_count, s.bass)
