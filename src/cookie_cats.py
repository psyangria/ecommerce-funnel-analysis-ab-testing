"""Cookie Cats: did moving the first gate from level 30 to level 40 change retention?

Real experiment data (90,189 players). Usage:

    python -m src.cookie_cats path/to/cookie_cats.csv
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from src.stats import detectable_difference, split_check, two_proportion_test

OUT = Path(__file__).resolve().parents[1] / "data" / "results" / "cookie_cats.json"
GATE = 30  # a player needs about 30 rounds to reach the earlier gate


def _compare(df: pd.DataFrame, flag: pd.Series) -> dict:
    a, b = df["version"] == "gate_30", df["version"] == "gate_40"
    t = two_proportion_test(flag[a].sum(), a.sum(), flag[b].sum(), b.sum())
    return {"n_30": int(a.sum()), "n_40": int(b.sum()), **{k: float(v) for k, v in vars(t).items()}}


def missing_player_break_even(df: pd.DataFrame) -> dict:
    """If the smaller group is short because players went missing, how rarely would those players
    have to return for the 7-day result to stop being significant at 5%?"""
    a, b = df[df["version"] == "gate_30"], df[df["version"] == "gate_40"]
    missing = len(b) - len(a)
    x_a, x_b = int(a["retention_7"].sum()), int(b["retention_7"].sum())

    def p(rate: float) -> float:
        return two_proportion_test(x_a + missing * rate, len(b), x_b, len(b)).p_value

    lo, hi = 0.0, x_a / len(a)
    worst = p(0.0)
    if worst < 0.05:
        return {"missing_players": missing, "p_if_none_return": worst, "break_even_rate": None}
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if p(mid) >= 0.05 else (lo, mid)
    return {"missing_players": missing, "p_if_none_return": worst, "break_even_rate": hi}


def analyse(df: pd.DataFrame) -> dict:
    n = df["version"].value_counts()
    rounds = df["sum_gamerounds"]
    d7, d1 = _compare(df, df["retention_7"]), _compare(df, df["retention_1"])
    reachers = _compare(df[rounds >= GATE], df.loc[rounds >= GATE, "retention_7"])
    share = (rounds >= GATE).mean()
    return {
        "players": len(df),
        "duplicate_players": int(df["userid"].duplicated().sum()),
        "missing_values": int(df.isna().sum().sum()),
        "max_rounds": int(rounds.max()),
        "split": {"gate_30": int(n["gate_30"]), "gate_40": int(n["gate_40"]),
                  "p_value": split_check(int(n["gate_30"]), int(n["gate_40"]))},
        # The result: everyone, in the group they were assigned to (intention to treat).
        "primary_retention_7": {
            **d7,
            "relative_change": d7["diff"] / d7["rate_a"],
            # Bonferroni across the two retention outcomes
            "p_value_adjusted": min(1.0, 2 * d7["p_value"]),
            "detectable_difference": detectable_difference(d7["rate_a"], d7["n_30"], d7["n_40"]),
        },
        "secondary_retention_1": d1,
        # Exploratory checks. None of them replaces the result above.
        "checks": {
            "missing_players": missing_player_break_even(df),
            # The gate should not change whether someone plays k rounds when k is below 30.
            "before_the_gate": {str(k): _compare(df, rounds >= k) for k in (1, 5, 10, 15, 20, 25)},
            # Chosen on behaviour after assignment, so this is not a causal estimate.
            "reached_30_rounds": {
                **reachers,
                "share_of_players": float(share),
                "difference_needed_if_gate_explains_all": d7["diff"] / share,
            },
        },
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    res = analyse(pd.read_csv(sys.argv[1]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))
