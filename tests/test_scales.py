"""Keeping chords inside a named mode."""

from xen_tiv.describe import describe, keyboard_steps
from xen_tiv.next_chords import neighbours
from xen_tiv.progression import Settings, generate
from xen_tiv.scales import SCALES, roots_inside, scale_notes


def test_every_mode_fills_the_octave():
    for steps in SCALES.values():
        assert sum(steps) == 31


def test_no_mode_is_another_one_begun_elsewhere():
    shapes = {min(steps[i:] + steps[:i] for i in range(len(steps))) for steps in SCALES.values()}
    assert len(shapes) == len(SCALES)


def test_major_triads_of_a_major_scale():
    c_major = scale_notes("Diatonic", 0)
    assert c_major == (0, 5, 10, 13, 18, 23, 28)
    assert roots_inside((0, 10, 18), c_major) == [0, 13, 18]      # C, F and G


def test_a_progression_stays_in_its_mode():
    for name in ("Diatonic", "Rast"):
        scale = scale_notes(name, 5)
        made = generate(Settings(scale=scale), seed=3)
        assert all(set(chord.pcs) <= set(scale) for chord in made)
        assert all(set(d.mode) == set(scale) for d in describe(made, "equal", scale))


def test_the_next_chords_stay_in_the_mode():
    scale = scale_notes("Bayati", 0)
    found = neighbours((0, 8, 18), 3, (0.4, 0.64), (0.0, 1.0), scale)
    assert found
    for c in found:
        assert {(c.root + step) % 31 for step in c.row.shape} <= set(scale)


def test_the_keyboard_keeps_its_range():
    for name in SCALES:
        for root in range(31):
            keys = keyboard_steps(scale_notes(name, root))
            assert {s % 31 for s in keys} == set(scale_notes(name, root))
            assert list(keys) == sorted(keys) and keys[-1] == keys[0] + 31
            assert abs(keys[0] - 124) <= 5           # the first key stays near C4
