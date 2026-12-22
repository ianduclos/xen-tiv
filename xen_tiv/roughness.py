"""Sensory roughness: the beating between the overtones of sounding notes.

Sethares' parameterisation of Plomp and Levelt's curve, with the constants
from his published code (`dissmeasure`). Each pair of partials adds a bump
that is largest when they are a fraction of a critical band apart.

Everything roughness is measured on, and everything the program plays, is the
same plain tone: overtone k at k times the note, with amplitude 1 / k**FALLOFF.
"""

import numpy as np

PARTIALS = 12       # how many overtones a note has, its fundamental included
FALLOFF = 1.0       # overtone k has amplitude 1 / k**FALLOFF

# Sethares' constants.
D_STAR = 0.24
S1 = 0.0207
S2 = 18.96
C1 = 5.0
C2 = -5.0
A1 = -3.51
A2 = -5.75

Tone = tuple[np.ndarray, np.ndarray]        # the partials' frequencies in Hz, and their amplitudes


def harmonic_tone(hz: float, partials: int = PARTIALS, falloff: float = FALLOFF) -> Tone:
    """One note: partials at hz, 2 hz, 3 hz..., getting weaker as they rise."""
    k = np.arange(1, partials + 1)
    return hz * k, 1.0 / k**falloff


def ear_weighted(tone: Tone) -> Tone:
    """The tone with each partial weighted by the A curve: how loud the ear takes that frequency."""
    freqs, amps = tone
    f2 = freqs**2
    gain = (12194.0**2 * f2**2) / (
        (f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194.0**2))
    return freqs, amps * (gain * 1.2589)


def _pair_roughness(f1, a1, f2, a2):
    """The roughness of partials f1 against partials f2, elementwise."""
    s = D_STAR / (S1 * np.minimum(f1, f2) + S2)
    apart = np.abs(f2 - f1)
    return np.minimum(a1, a2) * (C1 * np.exp(A1 * s * apart) + C2 * np.exp(A2 * s * apart))


def roughness(tone: Tone) -> float:
    """The total roughness of a set of partials, summed over every pair."""
    freqs, amps = tone
    i, j = np.triu_indices(len(freqs), k=1)
    return float(_pair_roughness(freqs[i], amps[i], freqs[j], amps[j]).sum())


def roughness_between(a: Tone, b: Tone) -> float:
    """The roughness two notes make with each other: every partial of one against every partial of the other.

    The roughness inside each note is left out: it does not change when the
    notes move against each other.
    """
    freqs_a, amps_a = a
    freqs_b, amps_b = b
    return float(_pair_roughness(freqs_a[:, None], amps_a[:, None], freqs_b[None, :], amps_b[None, :]).sum())
