"""A sequence of chords with everything worth knowing about each: pitches, deviations, scores, mode.

This is what the page shows, and what the exports write.
"""

from dataclasses import dataclass
from itertools import combinations

from xen_tiv.chord import Chord
from xen_tiv.edo import N, equal_hz
from xen_tiv.mode import consonant_mode
from xen_tiv.roughness import harmonic_tone, roughness_between
from xen_tiv.tables import Row, row_of
from xen_tiv.tiv import distance, vector
from xen_tiv.tunings import TUNINGS, Tuned, tune
from xen_tiv.weights import weights_31

SCALE_OCTAVE = 4        # a mode is played upward from the chord's root in this octave
KEYS_FROM = 4 * N       # the keyboard's first key sits near C4, whatever the chord


@dataclass(frozen=True)
class Described:
    chord: Chord
    row: Row
    tuned: Tuned
    mode: tuple[int, ...] | None            # the pitch classes, rising from the chord's root
    mode_hz: tuple[float, ...]              # the mode as a scale, the octave included
    keys: tuple[int, ...]                   # the mode as steps on the keyboard, the octave included
    keys_hz: tuple[float, ...]
    roughness: dict[str, float]             # of the notes played, in each tuning
    vector: tuple[complex, ...]             # the chord's TIV
    distance: float | None                  # from the chord before


def _scale(chord: Chord, mode: tuple[int, ...]) -> tuple[int, ...]:
    """The mode's steps, rising through one octave from the chord's root."""
    steps = [SCALE_OCTAVE * N + chord.root + (pc - chord.root) % N for pc in mode]
    return tuple(steps + [steps[0] + N])


def keyboard_steps(mode: tuple[int, ...]) -> tuple[int, ...]:
    """The mode's steps on keys that keep their place.

    The keys are spread evenly over the octave from C4. The mode starts on
    whichever of its notes puts every key nearest its place. So the range
    stays put from chord to chord, and what is heard to change is the mode.
    """
    places = [KEYS_FROM + i * N / len(mode) for i in range(len(mode))]
    rising = sorted(mode)
    # Every way of laying the mode upward, begun on each of its notes in the octave around C4.
    turns = [[pc + KEYS_FROM + N * octave for pc in rising[i:]] + [pc + KEYS_FROM + N * (octave + 1) for pc in rising[:i]]
             for i in range(len(rising)) for octave in (-1, 0)]
    best = min(turns, key=lambda keys: (sum(abs(k - p) for k, p in zip(keys, places)), keys))
    return tuple(best + [best[0] + N])


def _heard(steps: tuple[int, ...], chord: Chord, tuned: Tuned) -> tuple[float, ...]:
    """Steps in Hz: the chord's own notes as they sound in the chord, the others at their 31-EDO pitch."""
    moved = {step % N: cents for step, cents in zip(chord.voices, tuned.cents)}
    return tuple(equal_hz(s) * 2.0 ** (moved.get(s % N, 0.0) / 1200.0) for s in steps)


def chord_roughness(hz: tuple[float, ...]) -> float:
    """The beating between every two notes, summed. Unlike the TIV, it hears the tuning."""
    return sum(roughness_between(a, b) for a, b in combinations([harmonic_tone(f) for f in hz], 2))


def describe(chords: list[Chord], tuning: str, scale: tuple[int, ...] | None = None) -> list[Described]:
    """Every chord of the sequence, tuned, and with its mode.

    The mode is the most consonant one that holds the chord, close to the mode
    before. When a `scale` was chosen, it is that scale.
    """
    out: list[Described] = []
    held_mode = None                        # the mode before, as a set to stay close to
    for i, chord in enumerate(chords):
        tuned = tune(chord, tuning)
        held_mode = scale or consonant_mode(chord.pcs, held_mode)
        mode = tuple(sorted(held_mode, key=lambda pc: (pc - chord.root) % N)) if held_mode else None
        step = distance(chords[i - 1].pcs, chord.pcs, weights_31()) if i else None
        scale_steps, keys = (_scale(chord, mode), keyboard_steps(mode)) if mode else ((), ())
        out.append(Described(chord, row_of(chord.shape), tuned, mode, _heard(scale_steps, chord, tuned),
                             keys, _heard(keys, chord, tuned),
                             {name: chord_roughness(tune(chord, name).hz) for name in TUNINGS},
                             tuple(vector(chord.pcs, weights_31())), step))
    return out
