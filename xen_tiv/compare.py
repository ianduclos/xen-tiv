"""The 12-tone comparison: weights derived from roughness beside Bernardes' published ones.

The same method that gives the 31-EDO weights is run on 12 tones, where there
are published weights to compare with, and the listeners' ratings those were
fitted to. Every assumption of the method is an argument, so it can be changed
and run again.
"""

import csv
from dataclasses import dataclass

import numpy as np

from xen_tiv.edo import N
from xen_tiv.roughness import FALLOFF, PARTIALS
from xen_tiv.tiv import BERNARDES_SYMBOLIC, consonance
from xen_tiv.weights import REFERENCE_HZ, SPREAD, fit_weights, interval_targets

INTERVALS_12 = ("m2", "M2", "m3", "M3", "P4", "TT")

# Listeners' consonance ratings of the six interval classes: the composite of three
# studies in Huron (1994), as given in Table 3 of Bernardes et al. (2016).
RATINGS_12 = np.array([-1.428, -0.582, 0.594, 0.386, 1.240, -0.453])


@dataclass(frozen=True)
class Assumptions:
    partials: int = PARTIALS
    falloff: float = FALLOFF
    spread: float = SPREAD
    reference_hz: float = REFERENCE_HZ


@dataclass(frozen=True)
class Fit:
    """Weights derived for n steps, and what they make of two-note chords."""
    n: int
    weights: np.ndarray             # coefficients 1 to n//2, unit length
    target: np.ndarray              # the consonance roughness asks for, interval classes 1 to n//2
    reached: np.ndarray             # the consonance the weights give

    @property
    def error(self) -> float:
        """The typical (root mean square) miss between target and reached."""
        return float(np.sqrt(np.mean((self.reached - self.target) ** 2)))


def two_note_consonances(weights: np.ndarray, n: int) -> np.ndarray:
    return np.array([consonance((0, i), weights, n) for i in range(1, n // 2 + 1)])


def fit(n: int, a: Assumptions) -> Fit:
    squared = interval_targets(n, a.reference_hz, a.spread, a.partials, a.falloff)
    weights = fit_weights(squared, n)
    return Fit(n, weights, np.sqrt(squared), two_note_consonances(weights, n))


def correlation(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.corrcoef(a, b)[0, 1])


def report(a: Assumptions = Assumptions(), steps: int = N) -> str:
    """The comparison as text."""
    twelve, other = fit(12, a), fit(steps, a)
    published = BERNARDES_SYMBOLIC / np.linalg.norm(BERNARDES_SYMBOLIC)
    published_two = two_note_consonances(BERNARDES_SYMBOLIC, 12)

    lines = [
        f"Assumed: {a.partials} partials at 1/k^{a.falloff:g}, spread {a.spread:g}, reference {a.reference_hz:g} Hz",
        "",
        "12-EDO weights, unit length",
        "   k   derived  Bernardes",
    ]
    lines += [f"  {k:>2}   {d:7.3f}  {b:9.3f}" for k, (d, b) in enumerate(zip(twelve.weights, published), start=1)]
    lines += [
        f"  correlation of the two sets of weights: {correlation(twelve.weights, published):.3f}",
        "",
        "12-EDO two-note consonance (target: what the roughness asks for; ratings: Huron 1994)",
        "       target  derived  Bernardes  ratings",
    ]
    lines += [f"  {name}   {t:6.3f}  {d:7.3f}  {b:9.3f}  {r:7.3f}" for name, t, d, b, r in
              zip(INTERVALS_12, twelve.target, twelve.reached, published_two, RATINGS_12)]
    lines += [
        f"  correlation with the ratings: derived {correlation(twelve.reached, RATINGS_12):.3f}, "
        f"Bernardes {correlation(published_two, RATINGS_12):.3f}",
        f"  derived against target, typical miss: {twelve.error:.3f}",
        "",
        f"{steps}-EDO weights, unit length, and two-note consonance",
        "   k   weight     steps  target  derived",
    ]
    lines += [f"  {k:>2}   {w:6.3f}     {k:>5}  {t:6.3f}  {d:7.3f}" for k, (w, t, d) in
              enumerate(zip(other.weights, other.target, other.reached), start=1)]
    lines.append(f"  derived against target, typical miss: {other.error:.3f}")
    return "\n".join(lines)


def write_csv(path: str, a: Assumptions = Assumptions(), steps: int = N) -> None:
    """The same numbers unrounded, one per row, with the assumptions repeated on every row so files can be joined."""
    twelve, other = fit(12, a), fit(steps, a)
    published = BERNARDES_SYMBOLIC / np.linalg.norm(BERNARDES_SYMBOLIC)
    series = [
        (12, "weight", "derived", twelve.weights),
        (12, "weight", "bernardes", published),
        (12, "two_note_consonance", "target", twelve.target),
        (12, "two_note_consonance", "derived", twelve.reached),
        (12, "two_note_consonance", "bernardes", two_note_consonances(BERNARDES_SYMBOLIC, 12)),
        (12, "two_note_consonance", "ratings", RATINGS_12),
    ]
    if steps != 12:
        series += [
            (steps, "weight", "derived", other.weights),
            (steps, "two_note_consonance", "target", other.target),
            (steps, "two_note_consonance", "derived", other.reached),
        ]
    with open(path, "w", newline="") as file:
        out = csv.writer(file)
        out.writerow(["steps_per_octave", "quantity", "source", "index", "value",
                      "partials", "falloff", "spread", "reference_hz"])
        for n, quantity, source, values in series:
            for index, value in enumerate(values, start=1):
                out.writerow([n, quantity, source, index, float(value),
                              a.partials, a.falloff, a.spread, a.reference_hz])
