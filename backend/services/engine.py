"""The capacity model shared by gap analysis, simulator, optimiser and copilot.

For one market x category x day x time slot:
  demand served  D ~ Poisson(forecast x (1 - cancellation rate))
  capacity       c = partners who show up x jobs each can do in the slot
  partners who show up ~ Binomial(rostered partners, show-up rate)
  expected fulfilled = E[min(D, c)]
Adding partners therefore has diminishing returns, with no hand-picked uplift.
"""
import math
from functools import lru_cache

from .config import CATEGORIES, SHOW_UP, SLOT_MINUTES


def jobs_per_slot(category: str) -> int:
    c = CATEGORIES[category]
    return SLOT_MINUTES // (c["job"] + c["travel"])


@lru_cache(maxsize=100_000)
def _expected_min(lam: float, cap: int) -> float:
    """E[min(Poisson(lam), cap)] = sum over k < cap of P(D > k)."""
    pmf, cdf, total = math.exp(-lam), 0.0, 0.0
    for k in range(cap):
        cdf += pmf
        total += max(0.0, 1.0 - cdf)
        pmf *= lam / (k + 1)
    return total


@lru_cache(maxsize=100_000)
def _fulfilled_whole(lam: float, rostered: int, jps: int) -> float:
    return sum(math.comb(rostered, k) * SHOW_UP ** k * (1 - SHOW_UP) ** (rostered - k) * _expected_min(lam, k * jps)
               for k in range(rostered + 1))


def expected_fulfilled(lam: float, rostered: float, category: str) -> float:
    """Expected jobs completed. `rostered` may be fractional (interpolated)."""
    lam, jps = round(float(lam), 3), jobs_per_slot(category)
    lo = int(math.floor(rostered + 1e-9))
    frac = max(0.0, rostered - lo)
    value = _fulfilled_whole(lam, lo, jps)
    if frac > 1e-9:
        value += frac * (_fulfilled_whole(lam, lo + 1, jps) - value)
    return value
