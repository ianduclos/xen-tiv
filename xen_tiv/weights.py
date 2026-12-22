"""Deriving TIV weights for any steps per octave from roughness.

The published 12-tone weights were fitted to listeners' ratings. No such
ratings exist for 31 steps, so here the target is computed: the roughness of
two harmonic tones at each interval.

For two notes an interval i apart, the squared TIV consonance is

    sum over k of  u_k cos^2(pi k i / n),   with u_k = w_k^2 / sum(w^2),

which is linear in the u_k. So the weights that bring every two-note interval
as near as possible to its target are one small least-squares solve in which
no u_k may be negative.

The target: roughness of the interval and of its inversion, averaged, since
the TIV ignores octaves. It is turned into a squared consonance by a straight
line: no roughness gives 1, the roughest interval gives 1 - spread.
"""

from functools import cache

import numpy as np

from xen_tiv.edo import N
from xen_tiv.least_squares import non_negative_least_squares
from xen_tiv.roughness import FALLOFF, PARTIALS, harmonic_tone, roughness

REFERENCE_HZ = 261.63       # the lower note of every interval: middle C
SPREAD = 0.7                # how much squared consonance the roughest interval loses


def _interval_roughness(steps: int, n: int, reference_hz: float, partials: int, falloff: float) -> float:
    """The roughness of two tones `steps` apart, sounding together."""
    low_freqs, low_amps = harmonic_tone(reference_hz, partials, falloff)
    high_freqs, high_amps = harmonic_tone(reference_hz * 2.0 ** (steps / n), partials, falloff)
    return roughness((np.concatenate([low_freqs, high_freqs]), np.concatenate([low_amps, high_amps])))


def interval_targets(n: int, reference_hz: float = REFERENCE_HZ, spread: float = SPREAD,
                     partials: int = PARTIALS, falloff: float = FALLOFF) -> np.ndarray:
    """The squared consonance wanted for each interval class, 1 to n//2 steps."""
    tone = (reference_hz, partials, falloff)
    r = np.array([(_interval_roughness(i, n, *tone) + _interval_roughness(n - i, n, *tone)) / 2.0
                  for i in range(1, n // 2 + 1)])
    return 1.0 - spread * r / r.max()


def fit_weights(targets: np.ndarray, n: int) -> np.ndarray:
    """Weights (none negative, unit length) whose two-note squared consonances come nearest the targets."""
    k = np.arange(1, n // 2 + 1)
    i = np.arange(1, n // 2 + 1)[:, None]
    rows = np.cos(np.pi * k * i / n) ** 2
    # One extra, heavily counted row asks the u_k to sum to 1.
    sum_row = 100.0 * np.ones((1, n // 2))
    a = np.vstack([rows, sum_row])
    b = np.concatenate([np.asarray(targets, dtype=float), [100.0]])
    w = np.sqrt(non_negative_least_squares(a, b))
    return w / np.linalg.norm(w)


@cache
def weights_31() -> np.ndarray:
    """The weights the program uses: 31-EDO, coefficients 1 to 15."""
    return fit_weights(interval_targets(N), N)
