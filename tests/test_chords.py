"""Voice leading, bass, modes, tunings, next chords and progressions, against frozen numbers."""

import math

import numpy as np

from xen_tiv.chord import sequence
from xen_tiv.describe import describe
from xen_tiv.mode import consonant_mode
from xen_tiv.next_chords import neighbours
from xen_tiv.progression import NoProgression, Settings, generate
from xen_tiv.shapes import pitch_classes
from xen_tiv.tunings import tune
from xen_tiv.voice_leading import lead

MAJOR, MINOR = (0, 10, 18), (0, 8, 18)
FIRST = [
    (17, (0, 5, 18), (128, 141, 146), 79), (17, (0, 6, 18), (128, 141, 147), 54),
    (17, (0, 7, 18), (128, 141, 148), 61), (17, (0, 9, 18), (128, 141, 150), 74),
    (4, (0, 12, 18), (128, 140, 146), 66), (4, (0, 11, 18), (128, 139, 146), 72),
    (4, (0, 10, 18), (128, 138, 146), 66), (4, (0, 9, 18), (128, 137, 146), 61),
]


def _cents(a, b):
    return 1200 * math.log2(a / b)


def test_a_progression():
    made = generate(Settings(bass=True), seed=1)
    assert [(c.root, c.shape, c.voices, c.bass) for c in made] == FIRST
    last = describe(made, "just")[-1]
    assert np.allclose(last.tuned.hz, [287.963, 351.9548, 431.9446, 63.9918], atol=1e-3)


def test_a_progression_keeps_its_limits():
    s = Settings(length=6, size=4, consonance=(0.45, 0.55), distance=(0.3, 0.6))
    made = describe(generate(s, seed=4), "equal")
    assert len(made) == 6 and made[0].chord.pcs != made[-1].chord.pcs
    assert all(0.45 <= d.row.tiv <= 0.55 for d in made)
    assert all(0.3 <= d.distance <= 0.6 for d in made[1:])
    for a, b in zip(made, made[1:]):
        assert max(abs(x - y) for x, y in zip(a.chord.voices, b.chord.voices)) <= s.max_move


def test_an_impossible_progression_says_why():
    assert isinstance(generate(Settings(consonance=(0.9, 1.0)), 1), NoProgression)
    stuck = generate(Settings(distance=(0.0, 0.01)), 1)
    assert "position 2" in stuck.reason and "0.01" in stuck.reason


def test_bass_is_the_implied_fundamental():
    major, minor = sequence([(0, MAJOR)], 3, bass=True)[0], sequence([(0, MINOR)], 3, bass=True)[0]
    assert major.bass % 31 == 0
    assert minor.bass % 31 == 21            # C minor, 10:12:15, points to Ab


def test_just_ratios_are_exact():
    chord = sequence([(0, MAJOR)], 3)[0]
    tuned = tune(chord, "just")
    by_class = {step % 31: hz for step, hz in zip(chord.voices, tuned.hz)}
    assert abs(_cents(by_class[10], by_class[0]) % 1200 - _cents(5, 4)) < 1e-6
    assert abs(_cents(by_class[18], by_class[0]) % 1200 - _cents(3, 2)) < 1e-6


def test_without_a_bass_the_upper_voices_are_centred_on_their_own():
    """Switching the bass off must leave no trace of it: the upper voices alone average zero cents."""
    choices = [(0, MAJOR), (23, MINOR), (5, (0, 8, 14)), (18, (0, 8, 15, 21))]
    moved = False
    for off, on in zip(sequence(choices, 4), sequence(choices, 4, bass=True)):
        assert off.bass is None and off.voices == on.voices and off.steps == off.voices
        alone, together = tune(off, "just"), tune(on, "just")
        assert len(alone.hz) == 4 and len(together.hz) == 5
        assert abs(sum(alone.cents)) < 1e-9 and abs(sum(together.cents)) < 1e-9
        shifts = [x - y for x, y in zip(alone.cents, together.cents)]
        assert max(shifts) - min(shifts) < 1e-9                 # the same ratios, placed differently
        moved = moved or abs(shifts[0]) > 0.1
    assert moved


def test_a_chord_sounds_the_same_whatever_came_before():
    first, *_, last = (tune(c, "just") for c in
                       sequence([(0, MAJOR), (23, MINOR), (5, MINOR), (18, MAJOR), (0, MAJOR)], 3))
    assert np.allclose(sorted(hz / 2 ** round(math.log2(hz / 300)) for hz in first.hz),
                       sorted(hz / 2 ** round(math.log2(hz / 300)) for hz in last.hz))


def test_modes():
    assert consonant_mode(MAJOR) == (0, 5, 10, 13, 18, 23, 26)
    assert consonant_mode(MINOR) == (0, 3, 8, 13, 18, 21, 26)
    assert consonant_mode((0, 8, 13, 21, 22)) is None       # three gaps wider than 7 steps, two notes to add


def test_next_chords_are_in_both_ranges_and_in_order():
    found = neighbours(MAJOR, 4, (0.5, 0.64), (0.2, 0.6))
    assert found and all(0.5 <= c.row.tiv <= 0.64 and 0.2 <= c.distance <= 0.6 for c in found)
    assert all(a.distance <= b.distance + 1e-8 for a, b in zip(found, found[1:]))
    everything = neighbours(MAJOR, 3, (0.0, 1.0), (0.0, 1.1))
    assert MAJOR not in [pitch_classes(c.row.shape, c.root) for c in everything]


def test_every_seed_gives_a_progression_as_the_page_opens():
    assert not any(isinstance(generate(Settings(), seed), NoProgression) for seed in range(30))


def test_a_loop_is_smooth():
    for seed in range(20):
        made = generate(Settings(), seed)
        assert len({c.pcs for c in made}) == len(made) == 8                 # eight different chords
        assert lead(made[-1].voices, made[0].pcs)[0] == made[0].voices      # and home to the same voicing
        assert all(max(abs(x - y) for x, y in zip(a.voices, b.voices)) <= 8 for a, b in zip([made[-1]] + made, made))


def test_voice_leading_makes_the_biggest_jump_as_small_as_possible():
    voices = (124, 134, 142)                                     # C major, close
    moved, total = lead(voices, pitch_classes((0, 10, 18), 13))     # to F major: C held, E to F, G to A
    assert (moved, total) == ((124, 137, 147), 8)
