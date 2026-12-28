"""Turn the query results into the figures quoted in the README, report and Power BI dashboard.

    python -m src.findings        # writes data/results/findings.json
"""

from __future__ import annotations

import json
from itertools import pairwise
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.proportion import proportion_confint

from src import drivers
from src.stats import bootstrap_rate_gap, non_inferiority_size_per_arm, sample_size_per_arm

RESULTS = Path(__file__).resolve().parents[1] / "data" / "results"
CART_FIXED = "2020-11-26"  # first day of continuous add_to_cart logging
CLEAN_MONTHS = ["2020-12", "2021-01"]  # whole months after the fix
REVENUE_BROKE = "2021-01-26"
STEPS = ["sessions", "view_item", "add_to_cart", "begin_checkout", "purchase"]


def load(name: str) -> pd.DataFrame:
    return pd.read_csv(RESULTS / f"{name}.csv")


def step_rates(row: pd.Series, steps: list[str]) -> dict[str, float]:
    return {f"{a}_to_{b}": float(row[b] / row[a]) for a, b in pairwise(steps)}


def tracking() -> dict:
    d = load("05_event_coverage_daily")
    d["cart_rate"] = d["add_to_cart"] / d["view_item"]
    before, after = d[d["day"] < CART_FIXED], d[d["day"] >= CART_FIXED]
    k = load("01_daily_kpis")
    k["per_purchase"] = k["revenue"] / k["purchase_sessions"]
    ok, broken = k[k["day"] < REVENUE_BROKE], k[k["day"] >= REVENUE_BROKE]
    return {
        "days_before_fix": len(before),
        "days_before_fix_with_zero_carts": int((before["add_to_cart"] == 0).sum()),
        "days_before_fix_with_under_5_carts": int((before["add_to_cart"] < 5).sum()),
        "lowest_daily_carts_after_fix": int(after["add_to_cart"].min()),
        "checkouts_before_fix": int(before["begin_checkout"].sum()),
        "purchases_before_fix": int(before["purchase"].sum()),
        "no_cart_buyers_before": float(before["purchase_without_cart"].sum() / before["purchase"].sum()),
        "no_cart_buyers_after": float(after["purchase_without_cart"].sum() / after["purchase"].sum()),
        "no_cart_buyers_all": float(d["purchase_without_cart"].sum() / d["purchase"].sum()),
        "revenue_per_purchase_before_26_jan": float(ok["revenue"].sum() / ok["purchase_sessions"].sum()),
        "revenue_per_purchase_from_26_jan": float(broken["revenue"].sum() / broken["purchase_sessions"].sum()),
        "purchase_sessions_from_26_jan": int(broken["purchase_sessions"].sum()),
    }


def funnel() -> dict:
    shortcut = load("02_funnel").set_index("method").loc["any_order_user"]
    seg = load("03_funnel_by_segment")
    clean = seg[(seg["dimension"] == "month") & seg["segment"].isin(CLEAN_MONTHS)].sum(numeric_only=True)
    return {
        "shortcut_users": {s: int(shortcut[s]) for s in STEPS[1:]},
        "shortcut_rates": step_rates(shortcut, STEPS[1:]),
        "clean_sessions": {s: int(clean[s]) for s in STEPS},
        "clean_rates": step_rates(clean, STEPS),
        "clean_any_order_checkout": int(clean["any_checkout"]),
        "clean_any_order_checkout_per_cart_upper_bound": float(clean["any_checkout"] / clean["add_to_cart"]),
        "by_month": {
            r["segment"]: {**step_rates(r, STEPS), "view_to_any_purchase": r["any_purchase"] / r["view_item"]}
            for _, r in seg[seg["dimension"] == "month"].iterrows()
        },
    }


def counting_methods() -> list[dict]:
    """The same funnel counted five ways, changing one choice at a time."""
    whole, daily = load("02_funnel").set_index("method"), load("05_event_coverage_daily")
    seg = load("03_funnel_by_segment")
    clean = seg[(seg["dimension"] == "month") & seg["segment"].isin(CLEAN_MONTHS)].sum(numeric_only=True)
    from_fix = daily[daily["day"] >= CART_FIXED].sum(numeric_only=True)
    dec_jan = daily[daily["day"] >= "2020-12-01"].sum(numeric_only=True)
    rows = [
        ("Users, any order, all dates", whole.loc["any_order_user"]),
        ("Sessions, any order, all dates", whole.loc["any_order_session"]),
        ("Sessions, any order, 26 Nov on", from_fix),
        ("Sessions, any order, Dec-Jan", dec_jan),
        ("Sessions, in order, all dates", whole.loc["ordered_session"]),
        ("Sessions, in order, Dec-Jan", clean),
    ]
    return [{"method": name, **step_rates(r, STEPS[1:])} for name, r in rows]


def sessions_table() -> pd.DataFrame:
    """One row per session that viewed products in December or January."""
    s = pd.read_csv(RESULTS / "sessions.csv.gz")
    named = s["at_view_products"].fillna(0) > 0
    s["start"] = np.where(named, "Listing page", "Product page")
    return s


def cube() -> pd.DataFrame:
    c = load("13_funnel_cube")
    return c[c["day"] >= "2020-12-01"]


def page_check() -> dict:
    """Which pages send the product-view and add-to-cart events?

    Views with products attached come from pages that list products. Views with none come from a
    single product's page: every such view on a commonly seen page has a product name as its title.
    """
    p = load("page_check")
    named = p[~p["page_title"].isin(["(other pages)", "(no title)"])]
    product_titles = set(named.loc[(named["event_name"] == "view_item") & (named["products_attached"] == "0"),
                                   "page_title"])
    v, c = p[p["event_name"] == "view_item"], p[p["event_name"] == "add_to_cart"]
    s = sessions_table()
    start = s.groupby("start")["carted"].agg(["size", "sum"])
    x = cube().sum(numeric_only=True)
    return {
        "view_events": int(v["events"].sum()),
        "views_with_6_or_more_products": float(v.loc[v["products_attached"] == "6+", "events"].sum() / v["events"].sum()),
        "cart_events": int(c["events"].sum()),
        "cart_events_with_no_product": int(c.loc[c["products_attached"] == "0", "events"].sum()),
        "cart_events_with_6_or_more_products": float(
            c.loc[c["products_attached"] == "6+", "events"].sum() / c["events"].sum()),
        "named_product_pages": len(product_titles),
        "views_on_named_product_pages": int(v.loc[v["page_title"].isin(product_titles), "events"].sum()),
        "carts_on_named_product_pages": int(c.loc[c["page_title"].isin(product_titles), "events"].sum()),
        "carts_on_unnamed_pages": int(c.loc[c["page_title"].isin(["(other pages)", "(no title)"]), "events"].sum()),
        "start": {k: {"sessions": int(r["size"]), "share": float(r["size"] / len(s)), "carted": int(r["sum"]),
                      "cart_rate": float(r["sum"] / r["size"])} for k, r in start.iterrows()},
        "checkout_sessions": int(x["any_checkout"]),
        "checkout_sessions_after_a_cart": int(x["begin_checkout"]),
        "share_of_checkouts_with_no_earlier_cart": float(1 - x["begin_checkout"] / x["any_checkout"]),
    }


def dependable_funnel() -> dict:
    """The funnel without the cart step. Checkout → purchase is the only step logged well at both ends."""
    m = load("03_funnel_by_segment").set_index("segment").loc[CLEAN_MONTHS].sum(numeric_only=True)
    steps = {"sessions": "sessions", "saw_products": "view_item", "checkout": "any_checkout",
             "purchase": "any_purchase"}
    out = {k: int(m[v]) for k, v in steps.items()}
    rates = {f"{a}_to_{b}": out[b] / out[a] for a, b in pairwise(out)}
    return out | {"rates": rates, "purchases_with_no_checkout": int(m["any_purchase"] - m["any_checkout_and_purchase"])}


def january_drop() -> dict:
    """How much of the fall in cart rate comes from a different mix of starting pages?

    Each group's change is split into mix (share moved) and rate (behaviour moved).
    """
    s = sessions_table()
    top = s.loc[s["start"] == "Product page", "at_view_page"].value_counts().index[0]
    s["group"] = np.where(s["at_view_page"].eq(top) & s["start"].eq("Product page"), top, s["start"])
    late = s["day"] >= "2021-01-18"
    early = s["day"].between("2021-01-04", "2021-01-17")
    a, b = (s[k].groupby("group")["carted"].agg(["size", "mean"]) for k in (early, late))
    a = a.reindex(b.index).fillna(0)
    wa, wb = a["size"] / a["size"].sum(), b["size"] / b["size"].sum()
    ra, rb = float((wa * a["mean"]).sum()), float((wb * b["mean"]).sum())
    mix = float(((wb - wa) * (a["mean"] + b["mean"]) / 2).sum())
    without = s[s["group"] != top]
    return {
        "product": top, "rate_before": ra, "rate_after": rb, "change": rb - ra, "change_from_mix": mix,
        "change_from_rate": rb - ra - mix,
        "product_sessions_before": int(a.loc[top, "size"]), "product_sessions_after": int(b.loc[top, "size"]),
        "product_carts": int(s.loc[s["group"] == top, "carted"].sum()),
        "rate_before_without_product": float(without.loc[early, "carted"].mean()),
        "rate_after_without_product": float(without.loc[late, "carted"].mean()),
    }


def field_checks() -> dict:
    """Do device, browser and similar fields carry any signal?

    Real stores nearly always differ on these. A chi-square test per field asks whether the rate of
    cart events differs between its values more than chance. Fields with no signal are not interpreted.
    """
    s = sessions_table()
    seg = load("14_segments").rename(columns={"view_item": "size", "add_to_cart": "sum"})
    tables = {"Device": s.groupby("device")["carted"].agg(["size", "sum"]),
              "Country is the US": s.groupby("in_us")["carted"].agg(["size", "sum"]),
              "First source": s.groupby("first_touch_medium")["carted"].agg(["size", "sum"]),
              "First or returning visit": s.groupby(s["session_number"] > 1)["carted"].agg(["size", "sum"])}
    for name in ("browser", "operating_system"):
        rows = seg[(seg["dimension"] == name) & (seg["size"] >= 100)]
        tables[name.replace("_", " ").capitalize()] = rows[["size", "sum"]]
    out = {}
    for name, t in tables.items():
        counts = np.c_[t["sum"], t["size"] - t["sum"]]
        test = stats.chi2_contingency(counts, correction=False)
        rates = t["sum"] / t["size"]
        out[name] = {"groups": len(t), "lowest": float(rates.min()), "highest": float(rates.max()),
                     "p_value": float(test.pvalue)}
    country = seg[seg["dimension"] == "country"].set_index("segment")
    out["cart_rate_by_country"] = {k: float(country.loc[k, "sum"] / country.loc[k, "size"])
                                   for k in ("United States", "India", "Canada")}
    return out


SOURCES = {"organic": "Organic search", "(none)": "Direct", "referral": "Referral", "<Other>": "Other (masked)",
           "cpc": "Paid search", "(data deleted)": "Deleted by Google"}


def with_interval(hits: int, n: int) -> dict:
    low, high = proportion_confint(hits, n, method="wilson")
    return {"rate": float(hits / n), "ci_low": float(low), "ci_high": float(high)}


def sources() -> dict:
    """First source that ever brought the visitor. Uses checkout and purchase, not the cart event."""
    c = cube().groupby("first_touch_medium").sum(numeric_only=True)
    return {SOURCES[k]: {
        "sessions": int(r["sessions"]), "saw_products": int(r["any_view"]), "checkouts": int(r["any_checkout"]),
        "purchases": int(r["any_purchase"]), "revenue": float(r["revenue"]),
        "share_of_purchases": float(r["any_purchase"] / c["any_purchase"].sum()),
        "purchase_rate": with_interval(int(r["any_purchase"]), int(r["sessions"])),
    } for k, r in c.sort_values("any_purchase", ascending=False).iterrows()}


def visitors() -> dict:
    c = cube().groupby("visitor").sum(numeric_only=True)
    return {k: {"sessions": int(r["sessions"]), "checkouts": int(r["any_checkout"]), "purchases": int(r["any_purchase"]),
                "sessions_with_checkout": float(r["any_checkout"] / r["sessions"]),
                "purchases_per_checkout": float(r["any_purchase"] / r["any_checkout"])} for k, r in c.iterrows()}


def timing() -> dict:
    s = sessions_table()
    return {name: {f"p{q}": float(s[column].quantile(q / 100)) for q in (25, 50, 75, 90)}
            for name, column in (("cart_to_checkout", "cart_to_checkout_seconds"),
                                 ("checkout_to_purchase", "checkout_to_purchase_seconds"))}


def categories() -> dict:
    """Revenue by the category recorded on the order. Only checkout and purchase events name the right products."""
    items = load("15_items")
    b = items[items["event_name"] == "purchase"]
    known = b[b["item_category"] != "(not set)"].groupby("item_category")[["quantity", "revenue"]].sum()
    products = b.groupby("item_name")["revenue"].sum().sort_values(ascending=False)
    total = float(b["revenue"].sum())
    return {
        "revenue": total,
        "categories": {k: {"units": int(r["quantity"]), "revenue": float(r["revenue"]), "share": float(r["revenue"] / total)}
                       for k, r in known.sort_values("revenue", ascending=False).iterrows()},
        "products_sold": int((products > 0).sum()),
        "share_from_top_50": float(products.head(50).sum() / total),
        "top_products": {k: float(v) for k, v in products.head(10).items()},
    }


def listing_pages() -> dict:
    """Outcomes by the first page where the session saw products."""
    s = sessions_table()
    s = s[s["start"] == "Listing page"]
    s["page"] = s["at_view_page"].str.split(" | ", regex=False).str[0]
    t = s.groupby("page")[["carted", "checked_out", "purchased"]].agg("sum")
    t["sessions"] = s.groupby("page").size()
    t = t[t["sessions"] >= 500].sort_values("sessions", ascending=False)
    return {k: {"sessions": int(r["sessions"]), **with_interval(int(r["checked_out"]), int(r["sessions"]))}
            for k, r in t.iterrows()}


def opportunity() -> dict:
    """What a better rate at one step would be worth in a month like January 2021.

    Assumes later steps keep their current rates, so these are upper-end scenarios, not forecasts.
    """
    m = load("03_funnel_by_segment").set_index("segment").loc["2021-01"]
    c = cube()
    c = c[(c["day"] >= "2021-01-01") & (c["day"] < REVENUE_BROKE)]
    value = float(c["revenue"].sum() / c["any_purchase"].sum())
    n, buys = int(m["any_checkout"]), int(m["any_checkout_and_purchase"])
    return {
        "month": "2021-01", "sessions": int(m["sessions"]), "saw_products": int(m["view_item"]), "checkouts": n,
        "purchases": buys, "completion": buys / n, "revenue_per_purchase": value,
        "relative_scenarios": {str(pct): {
            "purchases": buys * pct / 100, "revenue": buys * pct / 100 * value,
            "revenue_if_new_shoppers_convert_half_as_well": buys * pct / 200 * value} for pct in (5, 10, 20)},
    }


def no_cart_buyers() -> dict:
    b = load("04_no_cart_buyers")
    c = b[b["month"].isin(CLEAN_MONTHS)]
    none = c[c["any_cart"] == 0]
    n = c["purchase_sessions"].sum()
    earlier = none.loc[none["cart_in_earlier_session"] == 1, "purchase_sessions"].sum()
    missing = none["purchase_sessions"].sum()
    return {
        "purchase_sessions": int(n),
        "without_cart": int(missing),
        "share_without_cart": float(missing / n),
        "cart_in_earlier_session": int(earlier),
        "never_carted": int(missing - earlier),
        "share_never_carted": float((missing - earlier) / n),
    }


def segments() -> dict:
    """First and returning sessions on the reliable months, with steps in order.

    Intervals resample whole users, so someone with both a first and a returning session
    moves both sides of the comparison together.
    """
    w = load("07_funnel_reliable_window")
    dec_jan = w[w["period"] == "Dec-Jan"]
    patterns = load("12_user_patterns")
    short = dict(zip(STEPS[1:], "vcbp", strict=True))
    out: dict = {"unknown_visitor_sessions": int(dec_jan.loc[dec_jan["visitor"] == "(unknown)", "sessions"].sum())}
    for dim, first, second in (("visitor", "first session", "returning session"),):
        total = dec_jan[dec_jan[dim].isin([first, second])]
        u = patterns[patterns["dimension"] == dim]
        users = u["users"].to_numpy()
        overlap = int(u.loc[(u["v1"] > 0) & (u["v2"] > 0), "users"].sum())
        out[dim] = {"steps": {}, "viewers": int(users.sum()), "viewers_in_both_groups": overlap}
        for group in (first, second):
            rows = dec_jan[dec_jan[dim] == group]
            out[dim][group] = {
                "sessions": int(rows["sessions"].sum()),
                "purchases": int(rows["purchase"].sum()),
                "share_of_sessions": float(rows["sessions"].sum() / total["sessions"].sum()),
                "share_of_purchases": float(rows["purchase"].sum() / total["purchase"].sum()),
            }
        for a, b in pairwise(STEPS[1:]):
            x1, y1, x2, y2 = (u[f"{short[step]}{g}"].to_numpy() for g in (1, 2) for step in (a, b))
            r1, r2 = (float((users @ y) / (users @ x)) for x, y in ((x1, y1), (x2, y2)))
            low, high = bootstrap_rate_gap(users, x1, y1, x2, y2)
            out[dim]["steps"][f"{a}_to_{b}"] = {
                first: r1, second: r2, f"entering_{first}": int(users @ x1), f"entering_{second}": int(users @ x2),
                "diff": r2 - r1, "ci_low": low, "ci_high": high,
            }
    n = w.groupby("period").sum(numeric_only=True).loc["from 26 Nov"]
    out["from_26_nov"] = step_rates(n, STEPS[1:])
    strict = load("02_funnel").set_index("method")
    out["shared_timestamps"] = {m: step_rates(strict.loc[m], STEPS[1:])
                                for m in ("ordered_session", "ordered_session_strict")}
    return out


def revenue() -> dict:
    r = load("08_revenue_checks")
    late = r["day"] >= REVENUE_BROKE
    ids_logged = r["day"] >= "2020-11-12"  # transaction IDs were not logged for the first days
    out = {
        "currencies": sorted(r["currency"].unique()),
        "null_revenue": int(r["usd_missing"].sum()),
        "recoverable_from_value_param": int((r["value_param_present"] - r["local_present"]).clip(lower=0).sum()),
        "days_since_12_nov_where_zero_revenue_equals_missing_id": int(
            (r["usd_zero"] == r["transaction_id_missing"])[ids_logged].sum()),
        "days_since_12_nov": int(ids_logged.sum()),
    }
    for name, rows in (("before", r[~late]), ("late", r[late])):
        t = rows.sum(numeric_only=True)
        good = t["purchase_events"] - t["usd_zero"]
        out[name] = {"events": int(t["purchase_events"]), "zero": int(t["usd_zero"]),
                     "share_zero": float(t["usd_zero"] / t["purchase_events"]), "average_when_recorded": float(
                         t["usd_total"] / good)}
    return out


def event_changes() -> dict:
    e = load("09_event_volume_daily").pivot_table(index="day", columns="event_name", values="events", fill_value=0)
    select = e.index[e["select_item"] > 0]
    same = e["begin_checkout"] == e["add_shipping_info"]
    return {
        "first_day_with_select_item": select.min(),
        "days_checkout_equals_shipping_before_dec": int(same[e.index < "2020-12-01"].sum()),
        "days_checkout_equals_shipping_from_dec": int(same[e.index >= "2020-12-01"].sum()),
        "days_with_no_funnel_event_from_26_nov": int(
            (e.loc[e.index >= CART_FIXED, STEPS[1:]] == 0).any(axis=1).sum()),
    }


def checkout_events() -> dict:
    """Events inside checkout, December and January. Events, not sessions: one session can send several."""
    e = load("09_event_volume_daily")
    n = e[e["day"] >= "2020-12-01"].groupby("event_name")["events"].sum()
    return {k: int(n[k]) for k in ("begin_checkout", "add_shipping_info", "add_payment_info", "purchase")}


def buyers() -> dict:
    b = load("10_repeat_buyers")
    b = b[b["purchase_sessions"] > 0]
    users, repeat = int(b["users"].sum()), int(b.loc[b["purchase_sessions_capped_at_3"] > 1, "users"].sum())
    seg = load("03_funnel_by_segment").set_index("segment")
    later = int(b["purchase_sessions"].sum()) - users
    returning = int(seg.loc["returning session", "any_purchase"])
    return {"buyers": users, "bought_more_than_once": repeat, "share_more_than_once": repeat / users,
            "purchases_after_an_earlier_one": later, "purchases_in_returning_sessions": returning,
            "share_of_returning_purchases_that_repeat": later / returning}


def retention() -> dict:
    r = load("06_retention")
    r["period"] = r["cohort_week"].map(lambda d: "november" if d < "2020-12-01" else "december_january")
    w1 = r[r["week_n"] == 1].groupby(["population", "period"]).sum(numeric_only=True)
    rate = w1["active_users"] / w1["cohort_users"]
    first = r[(r["week_n"] == 1) & (r["cohort_week"] == "2020-11-01")].set_index("population")
    allw = r[r["week_n"].isin([1, 4])].groupby(["population", "week_n"]).sum(numeric_only=True)
    return {
        "week1": {p: {q: float(rate[p, q]) for q in ("november", "december_january")}
                  for p in ("all_first_seen", "confirmed_new")},
        "first_cohort_week1": (first["active_users"] / first["cohort_users"]).to_dict(),
        "first_cohort_existing_share": float(
            1 - first.loc["confirmed_new", "cohort_users"] / first.loc["all_first_seen", "cohort_users"]),
        "overall": {f"{p}_week{n}": float(v) for (p, n), v in
                    (allw["active_users"] / allw["cohort_users"]).items()},
    }


def test_design() -> dict:
    """Sizes for the two proposed tests. Neither has been run.

    Checkout: January's rate and traffic. The 13 queries count sessions, so sessions are turned into
    users with the ratio seen among checkout sessions in the session table.
    Listing pages: users entering on 4-24 January, each followed for exactly 7 days.
    """
    m = load("03_funnel_by_segment").set_index("segment").loc["2021-01"]
    s = sessions_table()
    done = s[s["checked_out"] == 1]
    users_per_session = done["user_id"].nunique() / len(done)
    rate, weekly = m["any_checkout_and_purchase"] / m["any_checkout"], m["any_checkout"] * 7 / 31 * users_per_session
    checkout = {"baseline": float(rate), "users_per_session": users_per_session, "users_per_week": float(weekly),
                "sizes": {str(pct): {"users_per_group": sample_size_per_arm(rate, pct / 100),
                                     "recruiting_weeks": float(2 * sample_size_per_arm(rate, pct / 100) / weekly)}
                          for pct in (5, 10, 15, 20)}}

    r = load("11_test_traffic").set_index("test").loc["product page"]
    users, weekly = int(r["users"]), float(r["users"] / 3)
    base, buy = r["checked_out"] / users, r["purchased"] / users
    n, safe = sample_size_per_arm(base, 0.10), non_inferiority_size_per_arm(buy, 0.10)
    listing = {"entrants_in_3_weeks": users, "users_per_week": weekly, "baseline": float(base),
               "purchase_baseline": float(buy), "users_per_group": n, "recruiting_weeks": 2 * n / weekly,
               "users_per_group_to_rule_out_10pct_purchase_drop": safe,
               "recruiting_weeks_to_rule_out_10pct_purchase_drop": 2 * safe / weekly}
    return {"checkout": checkout, "listing page": listing}


def build() -> dict:
    return {"page_check": page_check(), "dependable_funnel": dependable_funnel(), "tracking": tracking(),
            "funnel": funnel(), "counting_methods": counting_methods(), "january_drop": january_drop(),
            "field_checks": field_checks(), "sources": sources(), "visitors": visitors(), "timing": timing(),
            "categories": categories(), "listing_pages": listing_pages(), "drivers": drivers.analyse(sessions_table()),
            "opportunity": opportunity(), "no_cart_buyers": no_cart_buyers(),
            "segments": segments(), "revenue": revenue(), "event_changes": event_changes(), "checkout_events": checkout_events(),
            "buyers": buyers(), "retention": retention(), "test_design": test_design()}


if __name__ == "__main__":
    text = json.dumps(build(), indent=2)
    (RESULTS / "findings.json").write_text(text + "\n")
    print(text)
