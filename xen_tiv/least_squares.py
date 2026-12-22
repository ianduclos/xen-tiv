"""Least squares in which no unknown may be negative (Lawson and Hanson 1974).

Written out here so that the program needs nothing but numpy, which lets it
also run inside a web browser. The tests compare it with SciPy's `nnls`.
"""

import numpy as np

ROUNDING = 1e-10        # smaller than this counts as zero


def non_negative_least_squares(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The x, none of it negative, that brings a @ x nearest to b.

    Unknowns start at zero. One at a time, the one that would help most is
    let free, and the free ones are solved for as in ordinary least squares.
    If that would make some of them negative, we go only as far as the first
    to reach zero, and it is held there again.
    """
    x = np.zeros(a.shape[1])
    free = np.zeros(a.shape[1], dtype=bool)
    scale = np.abs(a.T @ b).max()

    def solved() -> np.ndarray:
        wanted = np.zeros_like(x)
        wanted[free] = np.linalg.lstsq(a[:, free], b, rcond=None)[0]
        return wanted

    while not free.all():
        help_from = np.where(free, -np.inf, a.T @ (b - a @ x))
        best = int(help_from.argmax())
        if help_from[best] <= ROUNDING * scale:
            break
        free[best] = True
        wanted = solved()
        while (wanted[free] <= 0).any():
            sinking = free & (wanted <= 0)
            share = (x[sinking] / (x[sinking] - wanted[sinking])).min()
            x += share * (wanted - x)
            free &= x > ROUNDING * x.max()
            x[~free] = 0.0
            wanted = solved()
        x = wanted
    return x
