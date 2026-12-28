import numpy as np
import pandas as pd
import pytest
from statsmodels.stats.proportion import proportions_ztest

from src.cookie_cats import analyse
from src.stats import (
    bootstrap_rate_gap,
    non_inferiority_size_per_arm,
    sample_size_per_arm,
    split_check,
    two_proportion_test,
)


def test_z_test_matches_statsmodels():
    ours = two_proportion_test(8502, 44700, 8279, 45489)
    z, p = proportions_ztest([8279, 8502], [45489, 44700])
    assert ours.z == pytest.approx(z)
    assert ours.p_value == pytest.approx(p)


def test_split_check():
    assert split_check(5000, 5000) == 1
    assert split_check(5000, 5500) < 0.001


def test_sample_size_gives_the_promised_power():
    n, rng = sample_size_per_arm(0.2, 0.1), np.random.default_rng(0)
    a, b = rng.binomial(n, 0.20, 4000), rng.binomial(n, 0.22, 4000)
    wins = np.mean([two_proportion_test(x, n, y, n).p_value < 0.05 for x, y in zip(a, b, strict=True)])
    assert wins == pytest.approx(0.8, abs=0.03)


@pytest.fixture(scope="module")
def players():
    rng, n = np.random.default_rng(1), 4000
    return pd.DataFrame({
        "userid": range(n), "version": rng.choice(["gate_30", "gate_40"], n),
        "sum_gamerounds": rng.geometric(0.03, n), "retention_1": rng.random(n) < 0.4,
        "retention_7": rng.random(n) < 0.2,
    })


def test_primary_result_uses_every_player(players):
    r = analyse(players)["primary_retention_7"]
    assert r["n_30"] + r["n_40"] == len(players)


def test_bootstrap_matches_the_formula_when_groups_do_not_overlap():
    # 4,000 people in each group, one session each, at 30% and 33%
    users = np.array([1200, 2800, 1320, 2680])
    low, high = bootstrap_rate_gap(users, *(np.array(a) for a in ([1, 1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 1], [0, 0, 1, 0])))
    t = two_proportion_test(1200, 4000, 1320, 4000)
    assert (low, high) == pytest.approx((t.ci_low, t.ci_high), abs=0.001)


def test_bootstrap_uses_the_overlap():
    # Everyone is in both groups with the same outcome, so the gap is always exactly zero
    one, y = np.array([1, 1]), np.array([1, 0])
    assert bootstrap_rate_gap(np.array([300, 700]), one, y, one, y) == (0, 0)


def test_non_inferiority_size_gives_the_promised_power():
    n, rng, margin = non_inferiority_size_per_arm(0.2, 0.1), np.random.default_rng(0), 0.02
    a, b = rng.binomial(n, 0.2, 4000) / n, rng.binomial(n, 0.2, 4000) / n
    lower = (b - a) - 1.645 * np.sqrt(a * (1 - a) / n + b * (1 - b) / n)
    assert np.mean(lower > -margin) == pytest.approx(0.8, abs=0.03)
