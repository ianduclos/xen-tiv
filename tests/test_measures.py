"""The measures: weights, consonance, distance, readings and tables, against frozen numbers."""

import numpy as np
from scipy.optimize import nnls

from xen_tiv import stack, tiv
from xen_tiv.compare import RATINGS_12, Assumptions, correlation, fit, two_note_consonances
from xen_tiv.scales import scale_notes
from xen_tiv.least_squares import non_negative_least_squares
from xen_tiv.shapes import chord_shapes, pitch_classes
from xen_tiv.tables import reach_into, same_share, select, table
from xen_tiv.weights import fit_weights, weights_31

WEIGHTS_31 = [0.0, 0.114553, 0.281523, 0.306869, 0.346567, 0.268972, 0.348153, 0.256284,
              0.279193, 0.275275, 0.17649, 0.312063, 0.159279, 0.246828, 0.256039]


def test_weights_for_31():
    assert np.allclose(weights_31(), WEIGHTS_31, atol=1e-6)


def test_fitting_recovers_known_weights():
    """Targets made from the published weights give the published weights back."""
    published = tiv.BERNARDES_SYMBOLIC / np.linalg.norm(tiv.BERNARDES_SYMBOLIC)
    assert np.allclose(fit_weights(two_note_consonances(published, 12) ** 2, 12), published, atol=1e-6)


def test_the_twelve_tone_comparison():
    derived = fit(12, Assumptions())
    assert np.allclose(derived.weights, [0.0, 0.434, 0.445, 0.459, 0.561, 0.295], atol=5e-4)
    assert round(correlation(derived.weights, tiv.BERNARDES_SYMBOLIC), 3) == 0.933
    assert round(correlation(derived.reached, RATINGS_12), 3) == 0.890


def test_published_weights_agree_with_the_ratings_as_the_paper_says():
    """Bernardes et al. (2016), section 7: a linear correlation above 0.995."""
    assert correlation(two_note_consonances(tiv.BERNARDES_SYMBOLIC, 12), RATINGS_12) > 0.995


def test_consonance_and_distance():
    w = weights_31()
    assert abs(tiv.consonance((4,), w) - 1.0) < 1e-12
    assert abs(tiv.consonance((0, 10, 18), w) - tiv.consonance((3, 13, 21), w)) < 1e-12
    assert round(tiv.consonance((0, 10, 18), w), 3) == 0.632
    assert round(tiv.distance((0, 10, 18), (5, 13, 23), w), 6) == 0.866127


def test_transposing_vectors_equals_transposing_chords():
    w, shape = weights_31(), (0, 7, 15, 21)
    turned = tiv.transposed(tiv.vector(shape, w)[None, :])[0]
    for root in range(31):
        assert np.allclose(turned[root], tiv.vector(pitch_classes(shape, root), w))


def test_readings():
    assert stack.label(stack.read((0, 10, 18)), (0, 10, 18)) == "4:5:6"
    assert stack.label(stack.read((0, 8, 18)), (0, 8, 18)) == "10:12:15"
    assert stack.read((0, 1, 2)) is None


def test_shapes_and_tables():
    assert [len(chord_shapes(size)) for size in (3, 4, 5)] == [145, 1015, 5481]
    assert [(r.shape, r.label) for r in select(3)[:3]] \
        == [((0, 5, 18), "8:9:12"), ((0, 8, 18), "10:12:15"), ((0, 10, 18), "4:5:6")]
    assert len(table(4)) == 1015


def test_a_chords_consonance_is_made_of_its_intervals_alone():
    """The squared TIV consonance is the average, over all pairs of notes, of what each interval adds."""
    from itertools import combinations
    weights = weights_31()
    for shape in ((0, 10, 18), (0, 8, 18), (0, 10, 18, 25), (0, 4, 9, 15, 22)):
        pairs = [2 * tiv.consonance((0, b - a), weights) ** 2 - 1 for a, b in combinations(shape, 2)]
        size = len(shape)
        assert abs(((size + 2 * sum(pairs)) / size**2) ** 0.5 - tiv.consonance(shape, weights)) < 1e-12


def test_another_size_keeps_the_share_of_chords():
    share = len(select(3, (0.57, 1.0))) / len(table(3))
    for size in (4, 5):
        assert abs(len(select(size, same_share((0.57, 1.0), 3, size))) / len(table(size)) - share) < 0.01


def test_a_mode_with_few_consonant_chords_gets_a_longer_range():
    pelog, diatonic = scale_notes("Pelog", 0), scale_notes("Diatonic", 0)
    assert reach_into((0.6, 1.0), 3, diatonic) == (0.6, 1.0)
    least, most = reach_into((0.6, 1.0), 3, pelog)
    assert 0.5 < least < 0.6 and most == 1.0


def test_our_least_squares_agrees_with_scipys():
    rng = np.random.default_rng(0)
    for rows, columns in ((8, 3), (16, 15), (30, 12)):
        for _ in range(40):
            a, b = rng.normal(size=(rows, columns)), rng.normal(size=rows)
            assert np.allclose(non_negative_least_squares(a, b), nnls(a, b)[0], atol=1e-9)
