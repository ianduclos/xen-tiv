"""The Tonal Interval Vector (Bernardes et al. 2016) for any steps per octave.

A chord's pattern (1 where a pitch class sounds), normalised to sum 1, goes
through a Fourier transform; coefficients 1 to n//2 are kept, each times a
weight. The vector's length over the weights' length is the consonance
(1 for a single note); the distance between two vectors is how far apart
two chords are.
"""

import numpy as np

from xen_tiv.edo import N

# The weights published for symbolic input, coefficients 1 to 6 of 12-EDO.
BERNARDES_SYMBOLIC = np.array([2, 11, 17, 16, 19, 7], dtype=float)

SAME_CHORD = 1e-6       # two chords closer than this are one chord; the rest is rounding


def vector(pcs: tuple[int, ...], weights: np.ndarray, n: int = N) -> np.ndarray:
    """The weighted TIV of a set of pitch classes (complex, length n//2)."""
    pattern = np.zeros(n)
    for p in pcs:
        pattern[p % n] = 1.0
    pattern /= pattern.sum()
    spectrum = np.fft.fft(pattern)
    return spectrum[1 : n // 2 + 1] * weights


def consonance(pcs: tuple[int, ...], weights: np.ndarray, n: int = N) -> float:
    """0 to 1: how consonant the chord is (1 is a single note)."""
    return float(np.linalg.norm(vector(pcs, weights, n)) / np.linalg.norm(weights))


def distance(a: tuple[int, ...], b: tuple[int, ...], weights: np.ndarray, n: int = N) -> float:
    """How far apart two chords are in the Tonal Interval Space."""
    return float(np.linalg.norm(vector(a, weights, n) - vector(b, weights, n)))


def transposed(vectors: np.ndarray, n: int = N) -> np.ndarray:
    """Every vector moved to each of the n roots: shape (vectors, n, coefficients).

    Transposing a chord only turns each coefficient round the circle; its
    length, and so the chord's consonance, stays the same.
    """
    k = np.arange(1, n // 2 + 1)
    roots = np.arange(n)[:, None]
    turns = np.exp(-2j * np.pi * k * roots / n)
    return vectors[:, None, :] * turns[None, :, :]
