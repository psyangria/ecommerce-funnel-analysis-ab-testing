"""The written documents must quote the computed figures."""

import json
import math
from itertools import pairwise
from pathlib import Path

from src.findings import RESULTS, build
from src.powerbi import MEASURES, pages, tables

ROOT = Path(__file__).resolve().parents[1]
README, REPORT = (ROOT / "README.md").read_text(), (ROOT / "REPORT.md").read_text()
DESIGN, METHODS, CATS = ((ROOT / "docs" / f"{n}.md").read_text() for n in ("TEST_DESIGN", "METHODS", "COOKIE_CATS"))
F = build()


def p(x, digits=1):
    return f"{100 * x:.{digits}f}%"


def points(x, digits=2):
    return f"{'−' if x < 0 else '+'}{100 * abs(x):.{digits}f}"


def quoted(document, *texts):
    missing = [t for t in texts if t not in document]
    assert not missing, missing


def test_saved_findings_are_current():
    assert json.loads((RESULTS / "findings.json").read_text()) == json.loads(json.dumps(F))


def test_funnel():
    d = F["dependable_funnel"]
    steps = [d[k] for k in ("sessions", "saw_products", "checkout", "purchase")]
    quoted(REPORT, *(f"{n:,}" for n in steps), *(f"| {b:,} | {p(b / a)} |" for a, b in pairwise(steps)))
    quoted(README, p(d["purchase"] / d["sessions"], 2))
    quoted(REPORT, f"All but {d['purchases_with_no_checkout']} of the purchases")
    for m in F["counting_methods"]:
        if "26 Nov" not in m["method"]:
            quoted(REPORT, " | ".join(p(v) for k, v in m.items() if k != "method"))


def test_page_check():
    c = F["page_check"]
    assert c["carts_on_named_product_pages"] == 0
    for doc in (README, REPORT):
        quoted(doc, f"{c['named_product_pages']} most-viewed", f"{c['views_on_named_product_pages']:,} product views",
               p(c["share_of_checkouts_with_no_earlier_cart"], 0), p(c["start"]["Listing page"]["share"], 0))
    quoted(REPORT, f"{p(c['cart_events_with_6_or_more_products'], 0)} of cart events",
           f"{p(c['views_with_6_or_more_products'], 0)} of these events")
    quoted(METHODS, f"{c['carts_on_unnamed_pages']} cart events", f"{c['cart_events']:,}")


def test_january_drop():
    j = F["january_drop"]
    for doc in (README, REPORT):
        quoted(doc, p(j["rate_before"]), p(j["rate_after"]), p(j["rate_before_without_product"]),
               p(j["rate_after_without_product"]), f"from {j['product_sessions_before']} to {j['product_sessions_after']:,}",
               f"nly {j['product_carts']} ")
    quoted(REPORT, *(f"| {points(j[k], 1)} |" for k in ("change", "change_from_mix", "change_from_rate")))
    assert math.isclose(j["change"], j["change_from_mix"] + j["change_from_rate"])


def test_field_checks():
    for name, r in F["field_checks"].items():
        if "p_value" in r:
            quoted(REPORT, f"| {name} | {p(r['lowest'])} to {p(r['highest'])} | {'Yes' if r['p_value'] < 0.05 else 'No'} |")


def test_model():
    d = F["drivers"]
    quoted(REPORT, f"{d['sessions']:,} sessions", f"{p(d['models'][1]['predicted_rate'], 0)} against {p(d['test_rate'], 0)}")
    for m in d["models"]:
        quoted(REPORT, f"| {m['auc']:.3f} | {m['top_tenth_lift']:.1f}× |")
    clear = {o["factor"] for o in d["odds"] if o["p_holm"] < 0.05}
    assert clear == {"Returning visitor", "4+ pages before first products"}
    for o in d["odds"]:
        if o["factor"] in clear or o["factor"].endswith(("referral", "paid search")):
            quoted(REPORT, f"| {o['factor']} | {o['odds_ratio']:.2f} | {o['ci_low']:.2f} to {o['ci_high']:.2f} |")
    best = d["odds"][0]
    quoted(README, f"odds ratio {best['odds_ratio']:.2f}, 95% CI {best['ci_low']:.2f} to {best['ci_high']:.2f}")


def test_opportunity():
    o = F["opportunity"]
    quoted(REPORT, f"{o['checkouts']:,} checkout sessions", f"{o['purchases']:,} purchases", f"${o['revenue_per_purchase']:.0f}",
           f"({p(o['completion'])} to {p(o['completion'] * 1.1)})")
    for s in o["relative_scenarios"].values():
        quoted(REPORT, f"| {math.floor(s['purchases'] + 0.5)} | ${round(s['revenue'], -2):,.0f} | "
                       f"${round(s['revenue_if_new_shoppers_convert_half_as_well'], -2):,.0f} |")


def test_visitors_sources_and_products():
    for name, v in F["visitors"].items():
        quoted(REPORT, f"| {name} | {v['sessions']:,} | {p(v['sessions_with_checkout'])} | {p(v['purchases_per_checkout'])} |")
        quoted(README, p(v["purchases_per_checkout"], 0))
    for name, s in F["sources"].items():
        r = s["purchase_rate"]
        quoted(REPORT, f"| {name} | {s['sessions']:,} | {p(s['share_of_purchases'], 0)} | {p(r['rate'], 2)} | "
                       f"{p(r['ci_low'], 2)} to {p(r['ci_high'], 2)} |")
    c = F["categories"]
    quoted(REPORT, f"${c['categories']['Apparel']['revenue']:,.0f} of ${c['revenue']:,.0f}",
           f"top 50 of {c['products_sold']} products bring in {p(c['share_from_top_50'], 0)}")
    gap = F["segments"]["visitor"]["steps"]["begin_checkout_to_purchase"]
    quoted(REPORT, f"{points(gap['diff'], 1)} points (95% CI {points(gap['ci_low'], 1)} to {points(gap['ci_high'], 1)})")
    b = F["buyers"]
    quoted(REPORT, f"Of {b['buyers']:,} buyers, {b['bought_more_than_once']} ({p(b['share_more_than_once'])})",
           f"Only {p(b['share_of_returning_purchases_that_repeat'], 0)} of purchases",
           p(F["retention"]["overall"]["confirmed_new_week1"]))


def test_tracking_and_checkout_events():
    t, r, e = F["tracking"], F["revenue"], F["event_changes"]
    quoted(REPORT, f"{t['days_before_fix_with_zero_carts']} of {t['days_before_fix']} days", f"{t['checkouts_before_fix']:,}",
           f"at least {t['lowest_daily_carts_after_fix']} a day",
           f"{r['late']['zero']} of {r['late']['events']} purchase events ({p(r['late']['share_zero'], 0)})",
           f"against {p(r['before']['share_zero'], 0)} before",
           f"{r['days_since_12_nov_where_zero_revenue_equals_missing_id']} of the {r['days_since_12_nov']} days",
           f"On {e['days_checkout_equals_shipping_before_dec']} days in November",
           *(f"| {n:,} |" for n in F["checkout_events"].values()))
    assert (e["first_day_with_select_item"], e["days_checkout_equals_shipping_from_dec"]) == ("2020-11-23", 0)
    q = F["timing"]["checkout_to_purchase"]
    quoted(REPORT, f"under {q['p50'] / 60:.1f} minutes", f"under {q['p75'] / 60:.1f}.")


def test_test_designs():
    c, s = F["test_design"]["checkout"], F["test_design"]["listing page"]
    quoted(DESIGN, p(c["baseline"]), f"{c['users_per_week']:.0f} users a week", f"{c['users_per_session']:.3f}")
    for pct, size in c["sizes"].items():
        quoted(DESIGN, f"| {pct}% | {size['users_per_group']:,} | {size['recruiting_weeks']:.1f} |")
    safe, weeks = (s[f"{k}_to_rule_out_10pct_purchase_drop"] for k in ("users_per_group", "recruiting_weeks"))
    quoted(DESIGN, f"{p(s['baseline'])} | {safe:,} | {weeks:.1f} | {math.ceil(weeks) + 1} |", f"{s['users_per_group']:,}",
           f"{s['entrants_in_3_weeks']:,}", p(s["purchase_baseline"]))
    ten = c["sizes"]["10"]
    quoted(DESIGN, f"{ten['users_per_group']:,} | {ten['recruiting_weeks']:.1f} | {math.ceil(ten['recruiting_weeks']) + 1} |",
           f"recruit for {math.ceil(ten['recruiting_weeks'])} weeks", f"recruit for {math.ceil(weeks)} weeks")


def test_cookie_cats():
    c = json.loads((RESULTS / "cookie_cats.json").read_text())
    r = c["primary_retention_7"]
    quoted(CATS, p(r["rate_a"], 2), p(r["rate_b"], 2), points(r["diff"]), points(r["ci_low"]), points(r["ci_high"]),
           f"{r['p_value']:.4f}", points(c["secondary_retention_1"]["diff"]),
           points(c["checks"]["reached_30_rounds"]["ci_low"]))


def test_dashboard_size_is_described_correctly():
    quoted(README, f"{len(pages(F))} pages, {len(tables(F)) + 1} tables, {len(MEASURES)} measures")
