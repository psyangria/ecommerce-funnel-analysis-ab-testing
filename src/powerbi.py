"""Build the Power BI dashboard from the result files.

    python -m src.powerbi      # writes powerbi/Store Growth.pbip and its two folders

Every number shown comes from data/results/. Text that quotes a number is filled in from findings.py.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from src.findings import RESULTS, SOURCES, load, sessions_table
from src.pbip import Measure, Table, Visual, col, color, mea, props, write

OUT = Path(__file__).resolve().parents[1] / "powerbi"
NAME = "Store Growth"
CLEAN, EARLY = "December-January", "November (cart tag missing)"
BLUE, ORANGE, GREY, INK, MUTED = "#257DE0", "#F47230", "#A9A9A5", "#191919", "#666666"
THEME = {
    "name": "Store Growth", "dataColors": [BLUE, ORANGE, GREY, "#1B9E77", "#8A63D2", "#C4458A"],
    "background": "#FFFFFF", "foreground": INK, "tableAccent": BLUE,
    "textClasses": {"callout": {"fontSize": 24, "fontFace": "Segoe UI Semibold", "color": INK},
                    "title": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": INK},
                    "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": INK},
                    "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": "#4D4D4D"}},
}


# ---------------------------------------------------------------- data


def monday(days: pd.Series) -> pd.Series:
    return days - pd.to_timedelta(days.dt.weekday, unit="D")


def tables(f: dict) -> list[Table]:
    days = pd.Series(pd.date_range("2020-11-01", "2021-01-31"))
    date = pd.DataFrame({"Date": days, "Week": monday(days), "Month": days.dt.strftime("%b %Y"),
                         "Month number": days.dt.year * 100 + days.dt.month,
                         "Period": [CLEAN if d >= pd.Timestamp("2020-12-01") else EARLY for d in days]})

    c = load("13_funnel_cube")
    c["Source"], c["Visitor"], c["Date"] = c["first_touch_medium"].map(SOURCES), c["visitor"], pd.to_datetime(c["day"])
    names = {"sessions": "Session count", "any_view": "Saw products count", "any_checkout": "Checkout count",
             "any_purchase": "Purchase count", "add_to_cart": "Cart after view count",
             "begin_checkout": "Checkout after cart count", "purchase": "Purchase after all steps count",
             "revenue": "Revenue amount", "orders_with_value": "Orders with a value"}
    facts = c.groupby(["Date", "Visitor", "Source"], as_index=False)[list(names)].sum().rename(columns=names)
    facts["Revenue amount"] = facts["Revenue amount"].astype(float)

    e = load("05_event_coverage_daily")
    tracking = pd.DataFrame({"Date": pd.to_datetime(e["day"])} | {
        k: e[v] for k, v in (("Cart sessions", "add_to_cart"), ("Checkout sessions", "begin_checkout"))})
    r = load("08_revenue_checks").groupby("day", as_index=False)[["purchase_events", "usd_zero"]].sum()
    values = pd.DataFrame({"Date": pd.to_datetime(r["day"]), "No value": r["usd_zero"],
                           "Has value": r["purchase_events"] - r["usd_zero"]}).melt(
        "Date", var_name="Order value", value_name="Purchase events")

    s = sessions_table()
    top = f["january_drop"]["product"]
    s["Started on"] = s["start"].where(~(s["start"].eq("Product page") & s["at_view_page"].eq(top)), top)
    s["Started on"] = s["Started on"].replace("Product page", "Other product page")
    s["Date"] = pd.to_datetime(s["day"])
    starts = s.groupby(["Date", "Started on"], as_index=False).agg(
        **{"Start sessions": ("carted", "size"), "Start carts": ("carted", "sum")})

    p = f["page_check"]
    fired = pd.DataFrame([
        ("Single product pages", "Product view", p["views_on_named_product_pages"]),
        ("Single product pages", "Add to cart", p["carts_on_named_product_pages"])],
        columns=["Page type", "Event", "Events"])

    fields = pd.DataFrame([(k, v["groups"], v["lowest"], v["highest"], v["highest"] - v["lowest"],
                            "Yes" if v["p_value"] < 0.05 else "No sign of one")
                           for k, v in f["field_checks"].items() if "p_value" in v],
                          columns=["Field", "Groups", "Lowest cart rate", "Highest cart rate", "Spread",
                                   "Real difference?"])
    methods = pd.DataFrame([(m["method"], *list(m.values())[1:]) for m in f["counting_methods"]
                            if "26 Nov" not in m["method"]],
                           columns=["Counting method", "View to cart", "Cart to checkout", "Checkout to purchase"])

    bins = [0, 1, 2, 3, 5, 10, 20, 1e9]
    labels = ["Under 1", "1-2", "2-3", "3-5", "5-10", "10-20", "Over 20"]
    timing = []
    for step, column in (("Cart to checkout", "cart_to_checkout_seconds"),
                         ("Checkout to purchase", "checkout_to_purchase_seconds")):
        n = pd.cut(s[column].dropna() / 60, bins, labels=labels, right=False).value_counts()
        timing += [(step, label, i, int(n[label])) for i, label in enumerate(labels)]
    timing = pd.DataFrame(timing, columns=["Step", "Minutes", "Minutes order", "Timed sessions"])

    odds = pd.DataFrame([(o["factor"], o["sessions"], o["odds_ratio"], o["ci_low"], o["ci_high"],
                          "Clear" if o["p_holm"] < 0.05 else "Not clear") for o in f["drivers"]["odds"]],
                        columns=["Factor", "Sessions", "Odds ratio", "95% low", "95% high", "Effect"])
    models = pd.DataFrame([(m["model"].capitalize(), m["auc"], m["top_tenth_lift"]) for m in f["drivers"]["models"]],
                          columns=["Model", "AUC", "Top tenth lift"])

    k = load("06_retention")
    k = k[(k["population"] == "confirmed_new") & (k["week_n"] <= 6)]
    retention = pd.DataFrame({"First week": pd.to_datetime(k["cohort_week"]), "Weeks later": k["week_n"],
                              "New users": k["cohort_users"], "Returned users": k["active_users"]})

    i = load("15_items")
    i = i[(i["event_name"] == "purchase") & (i["item_category"] != "(not set)")]
    i["item_category"] = i["item_category"].fillna("No category")
    products = i.groupby(["item_category", "item_name"], as_index=False)[["quantity", "revenue"]].sum()
    products.columns = ["Category", "Product", "Units sold", "Product revenue"]
    products["Units sold"] = products["Units sold"].astype(int)
    products["Product revenue"] = products["Product revenue"].astype(float)
    pages = pd.DataFrame([(k, v["sessions"], round(v["sessions"] * v["rate"])) for k, v in f["listing_pages"].items()],
                         columns=["First listing page", "Page sessions", "Page checkouts"])

    d = f["test_design"]
    first, second = d["checkout"], d["listing page"]
    plan = pd.DataFrame([
        (1, "Checkout", "Purchase within 7 days", first["baseline"], first["sizes"]["10"]["users_per_group"],
         math.ceil(first["sizes"]["10"]["recruiting_weeks"]) + 1, "Designed, not run"),
        (2, "Listing pages", "Begin checkout within 7 days", second["baseline"],
         second["users_per_group_to_rule_out_10pct_purchase_drop"],
         math.ceil(second["recruiting_weeks_to_rule_out_10pct_purchase_drop"]) + 1, "Designed, not run")],
        columns=["Order", "Test", "Main measure", "Rate today", "Users per group", "Weeks in total", "Status"])
    steps = ["Visited", "Saw products", "Began checkout", "Purchased"]
    return [
        Table("Date", date, sort_by={"Month": "Month number"}, is_date=True, hidden={"Month number"},
              formats={"Month number": "0"}, note="One row per day. Related to every daily table."),
        Table("Visitor", pd.DataFrame({"Visitor": sorted(facts["Visitor"].unique())}), note="First or returning session."),
        Table("Source", pd.DataFrame({"Source": list(SOURCES.values())}),
              note="The first source that ever brought the visitor, not the last click."),
        Table("Funnel", facts, hidden={"Date", "Visitor", "Source", *names.values()},
              note="Daily sessions reaching each step, by visitor and source."),
        Table("Step", pd.DataFrame({"Step": steps, "Step order": range(1, 5)}), sort_by={"Step": "Step order"},
              hidden={"Step order"}, note="Labels for the funnel chart. Not related to other tables."),
        Table("Tracking", tracking, hidden=set(tracking), note="Sessions logging each event, by day."),
        Table("Order values", values, hidden={"Date", "Purchase events"}, note="Purchase events with and without a value."),
        Table("Session starts", starts, hidden={"Date", "Start sessions", "Start carts"},
              note="Where each session first saw products, December and January."),
        Table("Event pages", fired, hidden={"Events"}, note="Events on the most-seen single product pages."),
        Table("Field checks", fields, formats=dict.fromkeys(["Lowest cart rate", "Highest cart rate", "Spread"], "0.0%"),
              note="Which visitor fields show any difference in cart rate."),
        Table("Counting methods", methods,
              formats=dict.fromkeys(["View to cart", "Cart to checkout", "Checkout to purchase"], "0.0%"),
              note="The same data counted five ways."),
        Table("Step times", timing, sort_by={"Minutes": "Minutes order"}, hidden={"Minutes order", "Timed sessions"},
              note="Minutes between steps, December and January."),
        Table("Drivers", odds, formats=dict.fromkeys(["Odds ratio", "95% low", "95% high"], "0.00"),
              note="Logistic regression: what goes with reaching checkout. Association, not cause."),
        Table("Models", models, formats={"AUC": "0.000", "Top tenth lift": "0.0"},
              note="Models trained to 10 January and scored on 11-31 January."),
        Table("Retention", retention, hidden={"New users", "Returned users"}, note="Confirmed new users only."),
        Table("Products", products, hidden={"Units sold", "Product revenue"}, note="Items bought, December and January."),
        Table("Listing pages", pages, hidden={"Page sessions", "Page checkouts"},
              note="Sessions by the first listing page seen. Checkouts that follow a cart event."),
        Table("Test plan", plan, sort_by={"Test": "Order"}, hidden={"Order"},
              formats={"Rate today": "0.0%", "Weeks in total": "0"}, note="Proposed tests. None has been run."),
        Table("Assumptions", pd.DataFrame({"Users per checkout session": [first["users_per_session"]]}),
              hidden={"Users per checkout session"}, formats={"Users per checkout session": "0.000"},
              note="Turns sessions into users for test sizing."),
        Table("Improvement", dax='SELECTCOLUMNS(GENERATESERIES(5, 30, 1), "Value", DIVIDE([Value], 100))',
              note="Choices for the relative lift in checkout completion, 5% to 30%."),
    ]


LINKS = [("Funnel", "Date", "Date"), ("Funnel", "Visitor", "Visitor"), ("Funnel", "Source", "Source"),
         ("Tracking", "Date", "Date"), ("Order values", "Date", "Date"), ("Session starts", "Date", "Date")]


# ---------------------------------------------------------------- measures

JAN = "REMOVEFILTERS('Date'), 'Date'[Month number] = 202101"
MEASURES = [
    Measure("Sessions", "SUM(Funnel[Session count])", "#,0", "1 Funnel", "All visits"),
    Measure("Saw products", "SUM(Funnel[Saw products count])", "#,0", "1 Funnel", "Sessions with a product view of any kind"),
    Measure("Checkouts", "SUM(Funnel[Checkout count])", "#,0", "1 Funnel", "Sessions that began checkout"),
    Measure("Purchases", "SUM(Funnel[Purchase count])", "#,0", "1 Funnel", "Sessions with a purchase"),
    Measure("Purchase rate", "DIVIDE([Purchases], [Sessions])", "0.00%", "1 Funnel", "Purchases per session"),
    Measure("Checkout completion", "DIVIDE([Purchases], [Checkouts])", "0.0%", "1 Funnel", "Purchases per checkout session"),
    Measure("Share of purchases", "DIVIDE([Purchases], CALCULATE([Purchases], ALLSELECTED('Source')))", "0%", "1 Funnel",
            "Share of the purchases across all selected sources"),
    Measure("Sessions at step", """SWITCH(
    SELECTEDVALUE('Step'[Step order]),
    1, [Sessions],
    2, [Saw products],
    3, [Checkouts],
    4, [Purchases]
)""", "#,0", "1 Funnel", "Drives the funnel chart"),
    Measure("Revenue", "SUM(Funnel[Revenue amount])", "$#,0", "2 Revenue",
            "Recorded revenue. Most purchases from 26 January have no value"),
    Measure("Average order value", "DIVIDE([Revenue], SUM(Funnel[Orders with a value]))", "$#,0.00", "2 Revenue",
            "Uses only purchases with a recorded value"),
    Measure("Sessions with a cart event", "SUM(Tracking[Cart sessions])", "#,0", "3 Tracking", "Any order"),
    Measure("Sessions with a checkout event", "SUM(Tracking[Checkout sessions])", "#,0", "3 Tracking", "Any order"),
    Measure("Purchase events", "SUM('Order values'[Purchase events])", "#,0", "3 Tracking", "Events, not sessions"),
    Measure("Events sent", "SUM('Event pages'[Events])", "#,0", "3 Tracking", "Events on single product pages"),
    Measure("Checkouts with no earlier cart",
            "DIVIDE([Checkouts] - SUM(Funnel[Checkout after cart count]), [Checkouts])", "0%", "3 Tracking",
            "Share of checkout sessions with no cart event before checkout"),
    Measure("Starting sessions", "SUM('Session starts'[Start sessions])", "#,0", "3 Tracking",
            "Sessions by the page where they first saw products"),
    Measure("Cart rate", "DIVIDE(SUM('Session starts'[Start carts]), [Starting sessions])", "0.0%", "3 Tracking",
            "Share of product-viewing sessions with a cart event"),
    Measure("Cart rate without the Dino Tee",
            """CALCULATE([Cart rate], 'Session starts'[Started on] <> "Google Dino Game Tee")""", "0.0%", "3 Tracking",
            "Leaves out sessions that started on that one product page"),
    Measure("Share of timed sessions",
            "DIVIDE(SUM('Step times'[Timed sessions]), CALCULATE(SUM('Step times'[Timed sessions]), "
            "ALLSELECTED('Step times'[Minutes], 'Step times'[Minutes order])))", "0%", "4 Customers",
            "Share of the sessions that made this step"),
    Measure("Return rate", "DIVIDE(SUM(Retention[Returned users]), SUM(Retention[New users]))", "0.0%", "4 Customers",
            "New users active again that many weeks later"),
    Measure("Item revenue", "SUM(Products[Product revenue])", "$#,0", "5 Products", "December and January"),
    Measure("Units", "SUM(Products[Units sold])", "#,0", "5 Products", "December and January"),
    Measure("Revenue share", "DIVIDE([Item revenue], CALCULATE([Item revenue], ALLSELECTED(Products)))", "0%", "5 Products",
            "Share of the products selected"),
    Measure("Page checkout rate", "DIVIDE(SUM('Listing pages'[Page checkouts]), SUM('Listing pages'[Page sessions]))",
            "0.0%", "5 Products", "Sessions starting on this page that reach checkout after a cart event"),
    Measure("Sessions starting here", "SUM('Listing pages'[Page sessions])", "#,0", "5 Products", "December and January"),
    Measure("Chosen improvement", "SELECTEDVALUE(Improvement[Value], 0.1)", "0%", "6 Decision", "10% if nothing is selected"),
    Measure("January purchases", f"CALCULATE([Purchases], {JAN})", "#,0", "6 Decision", "The baseline month"),
    Measure("January completion", f"CALCULATE([Checkout completion], {JAN})", "0.0%", "6 Decision", "The baseline rate"),
    Measure("Completion after improvement", "[January completion] * (1 + [Chosen improvement])", "0.0%", "6 Decision",
            "If the improvement is real"),
    Measure("January revenue per purchase", """CALCULATE(
    DIVIDE([Revenue], [Purchases]),
    REMOVEFILTERS('Date'),
    'Date'[Date] >= DATE(2021, 1, 1) && 'Date'[Date] <= DATE(2021, 1, 25)
)""", "$#,0.00", "6 Decision", "1-25 January, before order values went missing"),
    Measure("Extra purchases a month", "[January purchases] * [Chosen improvement]", "#,0", "6 Decision",
            "A scenario, not a forecast"),
    Measure("Extra revenue a month", "[Extra purchases a month] * [January revenue per purchase]", "$#,0", "6 Decision",
            "A scenario, not a forecast. Revenue, not profit"),
    Measure("Users needed per group", """VAR OldRate = [January completion]
VAR NewRate = [Completion after improvement]
VAR MidRate = (OldRate + NewRate) / 2
VAR SignificanceZ = NORM.S.INV(0.975)
VAR PowerZ = NORM.S.INV(0.8)
VAR Spread = SignificanceZ * SQRT(2 * MidRate * (1 - MidRate))
    + PowerZ * SQRT(OldRate * (1 - OldRate) + NewRate * (1 - NewRate))
RETURN
    ROUNDUP(DIVIDE(Spread, NewRate - OldRate) ^ 2, 0)""", "#,0", "6 Decision", "5% two-sided significance, 80% power"),
    Measure("Weeks of recruiting", f"""VAR UsersPerWeek = CALCULATE([Checkouts], {JAN}) * 7 / 31
    * MAX(Assumptions[Users per checkout session])
RETURN
    DIVIDE(2 * [Users needed per group], UsersPerWeek)""", "0.0", "6 Decision", "At January traffic, both groups"),
]


# ---------------------------------------------------------------- pages


def expected() -> pd.DataFrame:
    """What the main measures should show, worked out separately in pandas, to check the dashboard against."""
    f = json.loads((RESULTS / "findings.json").read_text())
    d, o = f["dependable_funnel"], f["opportunity"]
    first, c = f["test_design"]["checkout"]["sizes"]["10"], load("13_funnel_cube")
    c = c[c["day"] >= "2020-12-01"]
    rows = [
        ("1 Overview", "Sessions", f"{d['sessions']:,}"),
        ("1 Overview", "Purchases", f"{d['purchase']:,}"),
        ("1 Overview", "Purchase rate", f"{d['purchase'] / d['sessions']:.2%}"),
        ("1 Overview", "Checkout completion", f"{d['rates']['checkout_to_purchase']:.1%}"),
        ("1 Overview", "Revenue", f"${c['revenue'].sum():,.0f}"),
        ("1 Overview", "Average order value", f"${c['revenue'].sum() / c['orders_with_value'].sum():,.2f}"),
        ("2 Data checks", "Checkouts with no earlier cart",
         f"{f['page_check']['share_of_checkouts_with_no_earlier_cart']:.0%}"),
        ("6 Decision", "January completion", f"{o['completion']:.1%}"),
        ("6 Decision", "Extra purchases a month", f"{o['relative_scenarios']['10']['purchases']:,.1f}"),
        ("6 Decision", "Extra revenue a month", f"${o['relative_scenarios']['10']['revenue']:,.0f}"),
        ("6 Decision", "Users needed per group", f"{first['users_per_group']:,}"),
        ("6 Decision", "Weeks of recruiting", f"{first['recruiting_weeks']:.1f}"),
    ]
    return pd.DataFrame(rows, columns=["page", "measure", "expected_value"])


def words(x: int, y: int, w: int, h: int, *lines: tuple[str, int, bool, str], card: bool = False) -> Visual:
    runs = [{"textRuns": [{"value": text, "textStyle": {
        "fontSize": f"{size}pt", "fontWeight": "bold" if bold else "normal", "color": ink}}]}
        for text, size, bold, ink in lines]
    return Visual("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": runs}}]}, plain=not card,
                  alt=" ".join(line[0] for line in lines))


def heading(title: str, message: str, width: int = 1240) -> Visual:
    return words(20, 8, width, 72, (title, 18, True, INK), (message, 11, False, MUTED))


def note(x: int, y: int, w: int, h: int, title: str, *text: str) -> Visual:
    return words(x, y, w, h, (title, 12, True, INK), *((line, 10, False, "#333333") for line in text), card=True)


def kpi(x: int, name: str, w: int = 196, y: int = 88, label: str = "", ink: str = INK) -> Visual:
    return Visual("card", x, y, w, 88, {"Values": [mea(name)]}, title=label or name,
                  objects={"labels": [props(fontSize=24.0, color=color(ink), labelDisplayUnits=1.0)], "categoryLabels": [props(show=False)]})


def slicer(x: int, y: int, table: str, column: str, title: str, start: str = "", w: int = 200) -> Visual:
    return Visual("slicer", x, y, w, 64, {"Values": [col(table, column)]}, title=title, start=start, objects={
        "data": [props(mode="Dropdown")], "header": [props(show=False)]})


QUIET = {"categoryAxis": [props(showAxisTitle=False)], "valueAxis": [props(show=False, showAxisTitle=False, gridlineShow=False)],
         "labels": [props(show=True, fontSize=9.0, labelDisplayUnits=1.0)]}


def bars(kind: str, x: int, y: int, w: int, h: int, category: dict, value: dict, title: str, subtitle: str,
         series: dict | None = None, sort: tuple | None = None, only: tuple | None = None, ink: str = BLUE) -> Visual:
    roles = {"Category": [category], "Y": [value]} | ({"Series": [series]} if series else {})
    objects = QUIET | ({} if series else {"dataPoint": [props(fill=color(ink))]})
    return Visual(kind, x, y, w, h, roles, title, subtitle, objects, sort, only)


def lines(x: int, y: int, w: int, h: int, category: dict, values: list[dict], title: str, subtitle: str,
          only: tuple | None = None, whole: bool = False) -> Visual:
    axis = {"categoryAxis": [props(showAxisTitle=False)], "valueAxis": [props(showAxisTitle=False, start=0.0)],
            "legend": [props(show=len(values) > 1, position="Top")], "lineStyles": [props(strokeWidth=2)]}
    return Visual("lineChart", x, y, w, h, {"Category": [category], "Y": values}, title, subtitle, axis, only=only, ignore_slicers=whole)


def grid(x: int, y: int, w: int, h: int, columns: list[dict], title: str, subtitle: str = "",
         sort: tuple | None = None) -> Visual:
    return Visual("tableEx", x, y, w, h, {"Values": columns}, title, subtitle, {
        "total": [props(totals=False)], "grid": [props(textSize=9.0, rowPadding=2)]}, sort)


def pages(f: dict) -> list[tuple[str, list[Visual]]]:
    jan, p, o = f["january_drop"], f["page_check"], f["opportunity"]
    v, late = f["visitors"], f["revenue"]["late"]
    ten = f["test_design"]["checkout"]["sizes"]["10"]
    clean = ("Date", "Period", [CLEAN])
    week, revenue = col("Date", "Week"), mea("Item revenue")
    overview = [
        heading("Where does the store lose shoppers?",
                "Half of started checkouts aren't finished. Test that step first.", 600),
        slicer(640, 12, "Date", "Period", "Period", CLEAN), slicer(850, 12, "Visitor", "Visitor", "Visitor"),
        slicer(1060, 12, "Source", "Source", "First source"),
        *(kpi(20 + 209 * i, name, 195, label=label, ink=ORANGE if name == "Checkout completion" else INK)
          for i, (name, label) in enumerate((
              ("Sessions", ""), ("Purchases", ""), ("Purchase rate", ""), ("Checkout completion", ""),
              ("Revenue", "Recorded revenue"), ("Average order value", "")))),
        Visual("funnel", 20, 188, 400, 360, {"Category": [col("Step", "Step")], "Y": [mea("Sessions at step")]},
               "Sessions reaching each step", "The cart step is left out: its tracking is unreliable (page 2)",
               {"dataPoint": [props(fill=color(BLUE))], "labels": [props(show=True, fontSize=9.0, labelDisplayUnits=1.0)]},
               (col("Step", "Step"), "Ascending")),
        lines(432, 188, 400, 360, week, [mea("Checkout completion")], "Checkout completion by week",
              "Purchases as a share of checkout sessions"),
        bars("clusteredBarChart", 844, 188, 416, 360, col("Source", "Source"), mea("Purchases"), "Purchases by first source",
             "The first source that ever brought the visitor", sort=(mea("Purchases"), "Descending")),
        note(20, 560, 405, 146, "1. Fix the tracking",
             f"The add-to-cart event was never sent from the {p['named_product_pages']} most-viewed product pages.",
             "Until that is fixed, a cart rate can't be used to judge a change."),
        note(437, 560, 405, 146, "2. Test the checkout",
             "It is the one step with dependable events at both ends, and the result is a purchase.",
             f"A 10% better completion rate would be worth about {o['relative_scenarios']['10']['purchases']:.0f} "
             "purchases a month. That is a scenario, not a forecast."),
        note(854, 560, 406, 146, "3. Don't act on January's cart rate",
             f"One product page, the {jan['product']}, went from {jan['product_sessions_before']} to "
             f"{jan['product_sessions_after']:,} starting sessions between 4-17 and 18-31 January.",
             "Almost none of them added to cart. It explains the whole of that fall."),
    ]
    quality = [
        heading("Can the data be trusted?", "Not fully. Each fault below changes what can be concluded."),
        lines(20, 88, 612, 290, col("Date", "Date"),
              [mea("Sessions with a cart event", "Add to cart"), mea("Sessions with a checkout event", "Begin checkout")],
              "1. Add-to-cart is almost absent before 26 November", "Sessions logging each event, by day"),
        bars("clusteredColumnChart", 644, 88, 300, 290, col("Event pages", "Event"), mea("Events sent"),
             "2. Product pages never send it", f"Events on the {p['named_product_pages']} most-seen product pages",
             ink=ORANGE),
        kpi(956, "Checkouts with no earlier cart", 304, label="Checkouts with no earlier cart"),
        note(956, 188, 304, 190, "What this means",
             "Shoppers reach checkout by a route the cart event misses. So the cart step can't show where they leave."),
        bars("columnChart", 20, 390, 612, 314, week, mea("Purchase events"),
             "3. Order values go missing from 26 January",
             f"Purchase events by week. {late['zero']} of {late['events']} from 26 January have no value",
             col("Order values", "Order value")),
        grid(644, 390, 616, 314, [col("Field checks", c) for c in (
            "Field", "Lowest cart rate", "Highest cart rate", "Real difference?")],
            "Device, country and browser show no signal, so they are not used",
            "Google obscures parts of this sample. Real stores nearly always differ on these fields"),
    ]
    quality[3].only = clean
    funnel = [
        heading("How the funnel changes with the counting method",
                "Same data, very different answers. The standard funnel hides the tracking faults."),
        grid(20, 88, 612, 270, [col("Counting methods", c) for c in (
            "Counting method", "View to cart", "Cart to checkout", "Checkout to purchase")],
            "One dataset, five funnels", "Only checkout to purchase stays in a narrow range"),
        lines(644, 88, 616, 270, week, [mea("Cart rate", "All sessions"), mea("Cart rate without the Dino Tee", "Without the Dino Tee")],
              "One product explains the fall in late January", "Share of product-viewing sessions with a cart event", clean),
        bars("columnChart", 20, 370, 612, 334, week, mea("Starting sessions"), "Where sessions first see products",
             "Sessions a week, December and January", col("Session starts", "Started on"), only=clean),
        bars("clusteredColumnChart", 644, 370, 616, 334, col("Step times", "Minutes"), mea("Share of timed sessions"),
             "How long each step takes, in minutes", "Share of the sessions that made the step",
             col("Step times", "Step"), (col("Step times", "Minutes"), "Ascending")),
    ]
    first, back = v["First session"], v["Returning session"]
    customers = [
        heading("Who reaches checkout and buys?",
                f"Returning sessions finish {back['purchases_per_checkout']:.0%} of checkouts, first sessions "
                f"{first['purchases_per_checkout']:.0%}. This is association, not cause."),
        bars("clusteredColumnChart", 20, 88, 300, 290, col("Visitor", "Visitor"), mea("Checkout completion"),
             "Checkout completion", "By visitor type, December and January", only=clean),
        Visual("tableEx", 332, 88, 440, 290, {"Values": [
            col("Source", "Source"), mea("Sessions"), mea("Purchase rate"), mea("Checkout completion", "Completion"),
            mea("Share of purchases", "Purchases share")]}, "First source", "December and January",
            {"total": [props(totals=False)], "grid": [props(textSize=9.0, rowPadding=2)]},
            (mea("Purchase rate"), "Descending"), clean),
        Visual("pivotTable", 784, 88, 476, 290, {
            "Rows": [col("Retention", "First week")], "Columns": [col("Retention", "Weeks later")],
            "Values": [mea("Return rate")]}, "Few new visitors come back",
            "Share of confirmed new users active again, by weeks since their first visit",
            {"subTotals": [props(rowSubtotals=False, columnSubtotals=False)], "grid": [props(textSize=8.0, rowPadding=0)]}),
        grid(20, 390, 612, 314, [col("Drivers", c) for c in ("Factor", "Odds ratio", "95% low", "95% high", "Effect")],
             "What goes with reaching checkout", "Logistic regression with week controls. 1.00 means no difference",
             (col("Drivers", "Odds ratio"), "Descending")),
        grid(644, 390, 300, 314, [col("Models", c) for c in ("Model", "AUC", "Top tenth lift")],
             "Can it be predicted?", "Scored on later weeks the models had not seen"),
        note(956, 390, 304, 314, "How to read this",
             "An AUC of 0.5 is a coin toss and 1.0 is perfect. These models are weak.",
             "The complex model does no better than the simple one, so the simple one is kept.",
             "Too weak to target individual shoppers. Useful for showing that most visible differences, "
             "such as referral traffic, fade once visitor type is counted."),
    ]
    products = [
        heading("What sells, and which listing pages lead to checkout",
                f"Apparel brings in {f['categories']['categories']['Apparel']['share']:.0%} of item revenue.", 900),
        slicer(1060, 12, "Products", "Category", "Category"),
        bars("clusteredBarChart", 20, 88, 350, 616, col("Products", "Category"), revenue, "Item revenue by category",
             "Labels as recorded on the order, December and January", sort=(revenue, "Descending")),
        Visual("tableEx", 382, 88, 460, 616, {"Values": [
            col("Products", "Product"), mea("Units"), mea("Item revenue"), mea("Revenue share", "Share")]},
            "Products by revenue", "December and January", {"grid": [props(textSize=9.0, rowPadding=2)]},
            (revenue, "Descending")),
        Visual("tableEx", 854, 88, 406, 430, {"Values": [
            col("Listing pages", "First listing page"), mea("Sessions starting here"), mea("Page checkout rate")]},
            "Checkout rate by first listing page", "Pages with at least 500 starting sessions. Not affected by the filter",
            {"total": [props(totals=False)], "grid": [props(textSize=9.0, rowPadding=2)]},
            (mea("Page checkout rate"), "Descending")),
        note(854, 530, 406, 174, "Before acting on this",
             "Visitors choose the page they start on. A high rate may reflect what they came for, not a better page.",
             "Some products are filed under a collection such as New, so categories overlap."),
    ]
    decision = [
        heading("What is a better checkout worth, and how long is the test?",
                "Pick an improvement. Values are scenarios based on January 2021, not forecasts.", 900),
        Visual("slicer", 1000, 12, 260, 64, {"Values": [col("Improvement", "Value")]}, title="Relative improvement",
               start=0.1, objects={"data": [props(mode="Dropdown")], "header": [props(show=False)],
                                   "selection": [props(singleSelect=True)]}),
        *(kpi(20 + 250 * i, name, 238, 96, label) for i, (name, label) in enumerate((
            ("January completion", "Completion in January"), ("Completion after improvement", "After the improvement"),
            ("Extra purchases a month", ""), ("Extra revenue a month", ""), ("Weeks of recruiting", "Weeks to recruit a test")))),
        lines(20, 196, 612, 300, col("Improvement", "Value"), [mea("Extra revenue a month")],
              "Extra revenue a month by size of improvement", "At January's traffic and revenue per purchase", whole=True),
        lines(644, 196, 616, 300, col("Improvement", "Value"), [mea("Weeks of recruiting")],
              "Weeks of recruiting by size of improvement", "Small improvements take far longer to detect", whole=True),
        grid(20, 508, 800, 196, [col("Test plan", c) for c in (
            "Test", "Main measure", "Rate today", "Users per group", "Weeks in total", "Status")],
            "Proposed tests", "Weeks in total include seven days of follow-up. Neither test has been run",
            (col("Test plan", "Test"), "Ascending")),
        note(832, 508, 428, 196, "Decision",
             f"Run the checkout test first: {ten['users_per_group']:,} users per group, about "
             f"{math.ceil(ten['recruiting_weeks']) + 1} weeks in all, to detect a 10% improvement.",
             "Launch only if purchases rise clearly. Fix the cart event before testing listing pages."),
    ]
    return [("1 Overview", overview), ("2 Data checks", quality), ("3 Funnel", funnel), ("4 Customers", customers),
            ("5 Products", products), ("6 Decision", decision)]


def build(root: Path = OUT) -> None:
    f = json.loads((RESULTS / "findings.json").read_text())
    write(root, NAME, tables(f), MEASURES, LINKS, pages(f), THEME, OUT / "base_theme.json")
    expected().to_csv(root / "expected_values.csv", index=False)


if __name__ == "__main__":
    build()
    print(f"wrote {OUT / NAME}.pbip")
