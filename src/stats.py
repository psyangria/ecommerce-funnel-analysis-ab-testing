"""The statistics used in this project, written out so each formula can be read."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class ProportionTest:
    rate_a: float
    rate_b: float
    diff: float
    z: float
    p_value: float
    ci_low: float
    ci_high: float


def two_proportion_test(x_a: float, n_a: float, x_b: float, n_b: float, alpha: float = 0.05) -> ProportionTest:
    """Two-sided z-test for rate_b - rate_a (pooled SE), with an unpooled confidence interval."""
    a, b = x_a / n_a, x_b / n_b
    pooled = (x_a + x_b) / (n_a + n_b)
    z = (b - a) / math.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    half = stats.norm.ppf(1 - alpha / 2) * math.sqrt(a * (1 - a) / n_a + b * (1 - b) / n_b)
    return ProportionTest(a, b, b - a, z, float(2 * stats.norm.sf(abs(z))), b - a - half, b - a + half)


def split_check(n_a: int, n_b: int) -> float:
    """p-value for the hypothesis that players were really assigned 50/50 (sample ratio mismatch)."""
    return float(stats.chisquare([n_a, n_b]).pvalue)


def sample_size_per_arm(base: float, relative_lift: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Users per arm needed to detect `relative_lift` on a `base` rate, two-sided."""
    new = base * (1 + relative_lift)
    mid = (base + new) / 2
    z_a, z_b = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(power)
    top = z_a * math.sqrt(2 * mid * (1 - mid)) + z_b * math.sqrt(base * (1 - base) + new * (1 - new))
    return math.ceil((top / (new - base)) ** 2)


def detectable_difference(base: float, n_a: int, n_b: int, alpha: float = 0.05, power: float = 0.8) -> float:
    """Smallest absolute difference a test of this size would usually catch."""
    z = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    return z * math.sqrt(base * (1 - base) * (1 / n_a + 1 / n_b))


def non_inferiority_size_per_arm(base: float, relative_margin: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Users per arm needed to rule out a drop bigger than `relative_margin`, if there is truly no change."""
    z = stats.norm.ppf(1 - alpha) + stats.norm.ppf(power)
    return math.ceil(2 * base * (1 - base) * (z / (base * relative_margin)) ** 2)


def bootstrap_rate_gap(
    users: np.ndarray, x1: np.ndarray, y1: np.ndarray, x2: np.ndarray, y2: np.ndarray, draws: int = 10_000, seed: int = 0
) -> tuple[float, float]:
    """95% interval for sum(y2)/sum(x2) - sum(y1)/sum(x1), resampling whole users.

    Rows are patterns shared by `users` people. Drawing from the patterns in proportion to their
    counts is the same as drawing individual users, so someone in both groups moves both rates.
    """
    counts = np.random.default_rng(seed).multinomial(users.sum(), users / users.sum(), size=draws)
    gap = (counts @ y2) / (counts @ x2) - (counts @ y1) / (counts @ x1)
    low, high = np.percentile(gap, [2.5, 97.5])
    return float(low), float(high)
