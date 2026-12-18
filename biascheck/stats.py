"""Small, dependency-free statistics used to grade the evidence behind a finding.

The main tool is the one-sided Mann-Whitney U test (Mann & Whitney, 1947):
"do values in group A tend to be larger than values in group B?". It is
rank-based, so a single extreme trade cannot drive the result, and it makes
no normality assumption about P&L, holding times or position sizes.

For small samples the exact permutation distribution of the rank sum is
enumerated; for larger ones the normal approximation with tie and continuity
corrections is used.
"""

from __future__ import annotations

from itertools import combinations
from math import comb, erfc, sqrt

EXACT_LIMIT = 20_000  # enumerate the exact distribution when C(n1+n2, n1) is at most this

# Confidence that a pattern is real rather than chance, from a one-sided p-value.
P_HIGH = 0.05
P_MEDIUM = 0.20


def _midranks(values: list[float]) -> tuple[list[float], float]:
    """Ranks (1-based, ties get the average rank) and the tie-correction term sum(t^3 - t)."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    tie_term = 0.0
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        t = j - i + 1
        tie_term += t**3 - t
        i = j + 1
    return ranks, tie_term


def mann_whitney_greater(a: list[float], b: list[float]) -> float | None:
    """One-sided p-value for H1: values in `a` tend to be larger than values in `b`.

    Returns None when either group is empty.
    """
    n1, n2 = len(a), len(b)
    if n1 == 0 or n2 == 0:
        return None
    ranks, tie_term = _midranks(list(a) + list(b))
    r1 = sum(ranks[:n1])
    n = n1 + n2

    if comb(n, n1) <= EXACT_LIMIT:
        # Exact permutation test on the (mid)rank sum, conditional on the observed ties.
        eps = 1e-9
        hits = total = 0
        for idx in combinations(range(n), n1):
            total += 1
            if sum(ranks[i] for i in idx) >= r1 - eps:
                hits += 1
        return hits / total

    u1 = r1 - n1 * (n1 + 1) / 2
    mu = n1 * n2 / 2
    var = n1 * n2 / 12 * ((n + 1) - tie_term / (n * (n - 1)))
    if var <= 0:
        return 1.0
    z = (u1 - mu - 0.5) / sqrt(var)
    return 0.5 * erfc(z / sqrt(2))


def confidence_from_p(p: float | None) -> str:
    if p is None:
        return "low"
    if p < P_HIGH:
        return "high"
    if p < P_MEDIUM:
        return "medium"
    return "low"


def confidence_from_count(n: int) -> str:
    """For directly observed rule breaks (no chance model): more occurrences, more confidence."""
    return "high" if n >= 3 else "medium" if n == 2 else "low"
