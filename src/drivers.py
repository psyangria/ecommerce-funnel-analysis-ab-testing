"""Which facts known when a session first sees products go with reaching checkout?

Used by src/findings.py. These are associations, not causes.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import brier_score_loss, roc_auc_score
from statsmodels.stats.multitest import multipletests

TEST_FROM = "2021-01-11"  # train on the six weeks before, test on the three weeks after
LABELS = {
    "returning": "Returning visitor",
    "searched": "Used site search first",
    "promo": "Clicked a promotion first",
    "home": "First saw products on the home page",
    "search_page": "First saw products in search results",
    "sale": "First saw products on the Sale page",
    "deep": "4+ pages before first products",
    "src_referral": "First came from a referral",
    "src_direct": "First came direct",
    "src_paid": "First came from paid search",
    "mobile": "On mobile",
}


def features(s: pd.DataFrame) -> pd.DataFrame:
    page, medium = s["at_view_page"].fillna(""), s["first_touch_medium"].fillna("")
    return pd.DataFrame({
        "returning": s["session_number"] > 1,
        "searched": s["at_view_searches"] > 0,
        "promo": s["at_view_promos"] > 0,
        "home": page == "Home",
        "search_page": page == "Store search results",
        "sale": page.str.startswith("Sale |"),
        "deep": s["at_view_pages"] >= 4,
        "src_referral": medium == "referral",
        "src_direct": medium == "(none)",
        "src_paid": medium == "cpc",
        "mobile": s["device"] == "mobile",
    }).astype(float)


def top_tenth(y: np.ndarray, score: np.ndarray) -> float:
    """Checkout rate among the tenth of sessions scored highest, divided by the overall rate.

    Sessions with equal scores share their average outcome, so ties are not broken by row order.
    """
    shared = pd.Series(y).groupby(np.round(score, 12)).transform("mean").to_numpy()
    best = np.argsort(-score, kind="stable")[: len(y) // 10]
    return float(shared[best].mean() / y.mean())


def analyse(sessions: pd.DataFrame) -> dict:
    """Sessions that start on a page listing products, where cart events are logged."""
    s = sessions[sessions["at_view_products"].fillna(0) > 0].reset_index(drop=True)
    x, y = features(s), s["checked_out"].to_numpy()
    late = (s["day"] >= TEST_FROM).to_numpy()

    simple = x[["returning"]]
    scores = {
        "returning or not": sm.Logit(y[~late], sm.add_constant(simple[~late])).fit(disp=0).predict(
            sm.add_constant(simple[late])),
        "logistic regression": sm.Logit(y[~late], sm.add_constant(x[~late])).fit(disp=0).predict(
            sm.add_constant(x[late])),
        "gradient boosting": HistGradientBoostingClassifier(
            max_iter=150, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=200, random_state=0
        ).fit(x[~late], y[~late]).predict_proba(x[late])[:, 1],
    }
    flat = np.full(late.sum(), y[~late].mean())
    models = [{"model": name, "auc": float(roc_auc_score(y[late], p)), "brier": float(brier_score_loss(y[late], p)),
               "top_tenth_lift": top_tenth(y[late], np.asarray(p)), "predicted_rate": float(np.mean(p))}
              for name, p in scores.items()]

    # Weekly dummies stop the holiday season from being mistaken for a visitor effect.
    week = pd.get_dummies(pd.to_datetime(s["day"]).dt.to_period("W").astype(str), drop_first=True, dtype=float)
    fit = sm.Logit(y, sm.add_constant(pd.concat([x, week], axis=1))).fit(
        disp=0, cov_type="cluster", cov_kwds={"groups": s["user_id"]})
    ci, names = fit.conf_int(), list(LABELS)
    adjusted = multipletests(fit.pvalues[names], method="holm")[1]
    odds = [{"factor": LABELS[n], "sessions": int(x[n].sum()), "odds_ratio": float(np.exp(fit.params[n])),
             "ci_low": float(np.exp(ci.loc[n, 0])), "ci_high": float(np.exp(ci.loc[n, 1])), "p_holm": float(p)}
            for n, p in zip(names, adjusted, strict=True)]
    return {"sessions": len(s), "checkouts": int(y.sum()), "train_sessions": int((~late).sum()),
            "test_sessions": int(late.sum()), "test_rate": float(y[late].mean()),
            "constant_brier": float(brier_score_loss(y[late], flat)), "models": models,
            "odds": sorted(odds, key=lambda r: -r["odds_ratio"])}
