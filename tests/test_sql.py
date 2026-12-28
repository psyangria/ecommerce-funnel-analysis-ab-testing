"""Run every BigQuery query on DuckDB against a tiny hand-made store with known answers.

The events below exist only to test the queries. No result in this project comes from them.
"""

import re
from datetime import UTC, date, datetime, timedelta

import duckdb
import pandas as pd
import pytest
import sqlglot

from src.sql_tools import SQL, TABLE, combine, query_files, split

START = date(2020, 11, 1)


def day(n, second=0):
    return datetime(2020, 11, 1, 12, tzinfo=UTC) + timedelta(days=n, seconds=second)


# user, session, session number, [(event, time)]
SESSIONS = [
    # u1 buys in the right order; cart and checkout share one timestamp (a GA4 batch)
    ("u1", 1, 1, [("first_visit", day(0)), ("view_item", day(0, 1)), ("add_to_cart", day(0, 5)),
                  ("begin_checkout", day(0, 5)), ("purchase", day(0, 9))]),
    # u2 buys and never logs a cart event
    ("u2", 1, 1, [("first_visit", day(0)), ("view_item", day(0, 1)), ("begin_checkout", day(0, 2)),
                  ("purchase", day(0, 3))]),
    # u3 adds to cart BEFORE viewing: any-order counts the cart, the ordered funnel must not
    ("u3", 1, 1, [("first_visit", day(0)), ("add_to_cart", day(0, 1)), ("view_item", day(0, 2))]),
    # u4 carts in one session and buys in the next, exactly 7 days later (= week 1)
    ("u4", 1, 1, [("first_visit", day(1)), ("view_item", day(1, 1)), ("add_to_cart", day(1, 2))]),
    ("u4", 2, 2, [("begin_checkout", day(8)), ("purchase", day(8, 1))]),
    # u5 is an existing customer (no first_visit) who returns on day 6 (still week 0)
    ("u5", 9, 9, [("session_start", day(0))]),
    ("u5", 10, 10, [("session_start", day(6))]),
    # u6 arrives in the last week: no complete week can be observed
    ("u6", 1, 1, [("first_visit", day(90)), ("view_item", day(90, 1))]),
]


def to_duckdb(sql):
    sql = sql.replace(TABLE, "events")
    # Test table stores these parameters as plain columns. DuckDB's quantile_cont stands in for
    # BigQuery's APPROX_QUANTILES, which has no direct equivalent.
    sql = re.sub(r"\(SELECT COALESCE.*?key = 'value' LIMIT 1\)", "value_param", sql, flags=re.DOTALL)
    sql = sql.replace("(SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'currency' LIMIT 1)", "currency")
    sql = re.sub(r"APPROX_QUANTILES\((IF\(.*?\)), 4\)\[SAFE_OFFSET\((\d)\)\]",
                 lambda m: f"PERCENTILE_CONT({m[1]}, 0.{25 * int(m[2])})", sql)
    sql = re.sub(r"\(SELECT value\.int_value FROM UNNEST\(event_params\) WHERE key = '(\w+)'\)", r"\1", sql)
    sql = sql.replace("(SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'medium')", "medium_param")
    sql = sql.replace("(SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'page_title')", "title_param")
    # "first non-empty value in time order": DuckDB's arg_min skips empty values
    sql = re.sub(r"ARRAY_AGG\(((?:[^()]|\([^()]*\))+?) IGNORE NULLS ORDER BY ([\w.]+) LIMIT 1\)\[SAFE_OFFSET\(0\)\]",
                 r"MIN_BY(\1, \2)", sql)
    return sqlglot.transpile(sql, read="bigquery", write="duckdb")[0]


def run(sessions, extra=()):
    """extra: (user, session, event) -> values that replace the defaults below, for the item and medium tests."""
    extra, rows = dict(extra), []
    for user, sid, number, events in sessions:
        for name, t in events:
            buy = name == "purchase"
            rows.append({
                "user_pseudo_id": user, "ga_session_id": sid, "ga_session_number": number,
                "event_name": name, "event_date": t.strftime("%Y%m%d"),
                "_TABLE_SUFFIX": t.strftime("%Y%m%d"), "event_timestamp": int(t.timestamp() * 1e6),
                "device": {"category": "mobile" if user == "u2" else "desktop", "operating_system": "Macintosh",
                           "web_info": {"browser": "Chrome"}},
                "geo": {"country": "United States" if user < "u" else "India"},
                "traffic_source": {"medium": "organic", "source": "google"}, "medium_param": None, "title_param": "Mug | Store",
                "items": [{"item_name": "Mug", "item_category": "Drinkware", "price_in_usd": 9.0, "quantity": 1,
                           "item_revenue_in_usd": 9.0 if buy else None}],
                "ecommerce": {"transaction_id": f"t{user}" if buy else None,
                              "purchase_revenue_in_usd": 10.0 if buy else None,
                              "purchase_revenue": 10.0 if buy else None},
                "value_param": 10.0 if buy else None, "currency": "USD" if buy else None,
                **extra.get((user, sid, name), {}),
            })
    frame = pd.DataFrame(rows)  # noqa: F841 (DuckDB reads it by name)
    con = duckdb.connect()
    con.execute("CREATE TABLE events AS SELECT * FROM frame")
    files = [*query_files(), SQL / "session_table.sql", SQL / "page_check.sql"]
    return {f.stem: con.execute(to_duckdb(f.read_text())).df() for f in files}


@pytest.fixture(scope="module")
def results():
    return run(SESSIONS)


def test_messy_sessions():
    """Repeats, a midnight crossing, a missing session ID, reused session IDs, a purchase with no checkout."""
    late = datetime(2020, 11, 1, 23, 59, 50, tzinfo=UTC)
    r = run([
        # repeated views and carts, and the session runs past midnight: still one of each, in order
        ("a", 1, 1, [("view_item", late), ("view_item", late), ("add_to_cart", late + timedelta(seconds=5)),
                     ("add_to_cart", late + timedelta(seconds=15)), ("begin_checkout", late + timedelta(seconds=20)),
                     ("begin_checkout", late + timedelta(seconds=25)), ("purchase", late + timedelta(seconds=30))]),
        # an early checkout before the cart must not hide the later, valid one
        ("b", 1, 1, [("view_item", day(1)), ("begin_checkout", day(1, 1)), ("add_to_cart", day(1, 2)),
                     ("begin_checkout", day(1, 3))]),
        # same session ID as "a" and "b", different user; purchase with no checkout
        ("c", 1, 1, [("view_item", day(1)), ("add_to_cart", day(1, 1)), ("purchase", day(1, 2))]),
        # no session ID: left out of the session funnel, still counted by the quality check
        ("d", None, None, [("view_item", day(1)), ("add_to_cart", day(1, 1))]),
    ])
    f = r["02_funnel"].set_index("method")
    steps = ["base", "view_item", "add_to_cart", "begin_checkout", "purchase"]
    assert f.loc["ordered_session", steps].tolist() == [3, 3, 3, 2, 1]
    assert f.loc["any_order_session", steps].tolist() == [3, 3, 3, 2, 2]
    assert r["00_data_quality"].set_index("check_name").loc["null_session_id", "n"] == 2
    assert len(r["05_event_coverage_daily"]) == 2  # the midnight session is counted once, on its first day


def test_funnel_counts_each_method(results):
    f = results["02_funnel"].set_index("method")
    steps = ["base", "view_item", "add_to_cart", "begin_checkout", "purchase"]
    assert f.loc["ordered_session", steps].tolist() == [8, 5, 2, 1, 1]
    # u1's cart and checkout share a timestamp, so the strict version drops that checkout
    assert f.loc["ordered_session_strict", steps].tolist() == [8, 5, 2, 0, 0]
    assert f.loc["any_order_session", steps].tolist() == [8, 5, 3, 3, 3]
    assert f.loc["any_order_user", steps].tolist() == [6, 5, 3, 3, 3]


def test_segments_add_up_to_the_total(results):
    seg = results["03_funnel_by_segment"]
    total = results["02_funnel"].set_index("method").loc["ordered_session"]
    for _, g in seg.groupby("dimension"):
        assert g["sessions"].sum() == total["base"]
        assert g["add_to_cart"].sum() == total["add_to_cart"]


def test_no_cart_buyers_are_split_by_earlier_cart(results):
    b = results["04_no_cart_buyers"]
    assert b["purchase_sessions"].sum() == 3
    none = b[b["any_cart"] == 0]
    assert none.groupby("cart_in_earlier_session")["purchase_sessions"].sum().to_dict() == {0: 1, 1: 1}


def test_daily_coverage_matches_funnel(results):
    d = results["05_event_coverage_daily"]
    assert d["purchase"].sum() == 3
    assert d["purchase_without_cart"].sum() == 2


def test_retention_uses_own_first_day_and_complete_weeks(results):
    r = results["06_retention"]
    r["cohort_week"] = pd.to_datetime(r["cohort_week"]).dt.date
    first = r[(r["cohort_week"] == START) & (r["week_n"] == 1)].set_index("population")
    assert first.loc["all_first_seen", ["cohort_users", "active_users"]].tolist() == [5, 1]
    assert first.loc["confirmed_new", ["cohort_users", "active_users"]].tolist() == [4, 1]
    # 1 Nov cohort: week 11 ends 30 Jan (kept), week 12 ends 6 Feb (dropped); last cohort has none
    assert r["week_n"].max() == 11
    assert set(r["cohort_week"]) == {START}


def test_later_queries():
    """December and January dates, two purchases by one user, and a checkout in a later session."""
    r = run([
        ("a", 1, 1, [("view_item", day(63)), ("add_to_cart", day(63, 1)), ("begin_checkout", day(63, 2)),
                     ("purchase", day(63, 3))]),
        ("a", 2, 2, [("view_item", day(65)), ("purchase", day(65, 1))]),
        ("b", 1, 1, [("add_to_cart", day(64)), ("view_item", day(64, 1))]),
        ("b", 2, 2, [("begin_checkout", day(66))]),
        ("c", 1, 1, [("view_item", day(27))]),  # 28 November: only in the longer period
    ])
    w = r["07_funnel_reliable_window"].groupby("period").sum(numeric_only=True)
    assert w.loc["Dec-Jan", ["view_item", "add_to_cart", "begin_checkout", "purchase"]].tolist() == [3, 1, 1, 1]
    assert w.loc["from 26 Nov", "view_item"] == 4
    rev = r["08_revenue_checks"]
    assert rev[["purchase_events", "usd_total", "usd_median"]].values.tolist() == [[1, 10, 10], [1, 10, 10]]
    e = r["09_event_volume_daily"]
    assert e.loc[e["event_name"] == "view_item", "events"].sum() == 4
    b = r["10_repeat_buyers"].set_index("purchase_sessions_capped_at_3")["users"]
    assert b.to_dict() == {0: 1, 2: 1} or b.groupby(level=0).sum().to_dict() == {0: 2, 2: 1}
    t = r["11_test_traffic"].set_index("test")
    # Entry opens on 4 January. a's first session is on the 3rd, so a enters at the second one, which
    # has a view and a purchase but no cart. b carts just before viewing, then checks out two days later.
    assert t.loc["product page", ["users", "carted", "checked_out", "purchased"]].tolist() == [2, 0, 1, 1]
    assert t.loc["cart", ["users", "carted", "checked_out", "purchased"]].tolist() == [1, 1, 1, 0]
    # a's first session and returning session sit in one row: one user in both visitor groups
    u = r["12_user_patterns"].set_index("dimension")
    both = u.loc["visitor"].query("v1 == 1 and v2 == 1")
    assert both[["c1", "b1", "p1", "c2", "users"]].values.tolist() == [[1, 1, 1, 0, 1]]
    assert (u["users"] * (u["v1"] + u["v2"])).groupby(level=0).sum().to_dict() == {"device": 3, "visitor": 3}


def test_every_entrant_is_followed_for_seven_days():
    def shopper(name, entry, checkout_after_seconds):
        return (name, 1, 1, [("add_to_cart", day(entry)), ("begin_checkout", day(entry, checkout_after_seconds))])

    week = 7 * 24 * 3600
    r = run([
        shopper("inside", 70, week - 1),
        shopper("outside", 70, week),
        shopper("last_day", 84, week - 1),  # enters on 24 January and is still followed for a full week
        shopper("too_late", 85, 5),  # enters on 25 January, when a full week can no longer be observed
    ])
    cart = r["11_test_traffic"].set_index("test").loc["cart"]
    assert cart[["users", "checked_out"]].tolist() == [3, 2]


def test_missing_session_number_is_unknown_not_returning():
    r = run([("a", 1, None, [("view_item", day(63))]), ("b", 1, 2, [("view_item", day(63))])])
    w = r["07_funnel_reliable_window"]
    assert w.loc[w["period"] == "Dec-Jan"].groupby("visitor")["sessions"].sum().to_dict() == {
        "(unknown)": 1, "returning session": 1}


def test_cube_adds_up_to_the_funnel(results):
    cube, total = results["13_funnel_cube"].sum(numeric_only=True), results["02_funnel"].set_index("method")
    steps = ["view_item", "add_to_cart", "begin_checkout", "purchase"]
    assert cube[["sessions", *steps]].tolist() == total.loc["ordered_session", ["base", *steps]].tolist()
    assert cube[["any_view", "any_cart", "any_checkout", "any_purchase"]].tolist() == \
        total.loc["any_order_session", steps].tolist()
    assert cube[["revenue", "orders_with_value"]].tolist() == [30, 3]


def test_session_table_uses_only_earlier_information():
    mug, cap = ([{"item_name": n, "item_category": "x", "price_in_usd": c, "quantity": 1, "item_revenue_in_usd": None}]
                for n, c in (("Mug", 9.0), ("Cap", 20.0)))
    r = run([
        ("a", 1, 1, [("page_view", day(40)), ("view_item", day(40, 30)), ("add_to_cart", day(40, 90)),
                     ("begin_checkout", day(40, 100)), ("purchase", day(40, 160))]),
        # second session: one earlier view session and one earlier purchase, but nothing from later sessions
        ("a", 2, 2, [("page_view", day(45)), ("page_view", day(45, 5)), ("view_item", day(45, 10)),
                     ("page_view", day(45, 20)), ("view_search_results", day(45, 21))]),
        ("a", 3, 3, [("view_item", day(50)), ("purchase", day(50, 5))]),
        ("b", 1, 1, [("page_view", day(41))]),  # never viewed a product, so not in the table
    ], {("a", 2, "view_item"): {"items": cap}, ("a", 1, "view_item"): {"items": mug}, ("a", 3, "view_item"): {"items": []}})
    t = r["session_table"].set_index("session_number")
    assert t.index.tolist() == [1, 2, 3]
    assert t["before_purchase_sessions"].tolist() == [0, 1, 1]
    assert t["before_view_sessions"].tolist() == [0, 1, 2]
    assert t["at_view_pages"].tolist() == [1, 2, 0]  # the page viewed after the product does not count
    assert t.loc[2, "at_view_searches"] == 0  # the search came after the product view
    assert t["at_view_item"].fillna("none").tolist() == ["Mug", "Cap", "none"]
    seconds = ["at_view_seconds", "at_cart_seconds", "cart_to_checkout_seconds", "checkout_to_purchase_seconds"]
    assert t.loc[1, seconds].tolist() == [30, 60, 10, 60]
    assert t[["carted", "checked_out", "purchased"]].values.tolist() == [[1, 1, 1], [0, 0, 0], [0, 0, 0]]
    assert t["in_us"].tolist() == [1, 1, 1]
    assert t["at_view_products"].fillna(0).tolist() == [1, 1, 0]
    assert t["named_view_delay_seconds"].isna().tolist() == [False, False, True]
    page = r["page_check"].query("event_name == 'view_item'").groupby("products_attached")["events"].sum()
    assert page.to_dict() == {"0": 1, "1": 2}


def test_segments_and_items():
    r = run([("a", 1, 1, [("view_item", day(40)), ("add_to_cart", day(40, 5)), ("purchase", day(40, 9))]),
             ("u", 1, 1, [("view_item", day(41))])], {("a", 1, "add_to_cart"): {"medium_param": "cpc"}})
    s = r["14_segments"].set_index(["dimension", "segment"])
    assert s.loc[("country", "United States"), ["sessions", "add_to_cart"]].tolist() == [1, 1]
    assert s.loc[("session_medium", "cpc"), "sessions"] == 1
    assert s.loc[("session_medium", "(blank)"), "sessions"] == 1
    assert (s.groupby(level=0)["sessions"].sum() == 2).all()
    i = r["15_items"].set_index("event_name")
    assert (i.loc["view_item", "sessions"], i.loc["purchase", "revenue"]) == (2, 9)


def test_quality_and_kpis(results):
    q = results["00_data_quality"].set_index("check_name")["n"]
    assert q["distinct_users"] == 6
    assert q["purchase_events"] == 3
    assert q["purchase_missing_transaction_id"] == 0
    assert results["01_daily_kpis"]["revenue"].sum() == 30


def test_funnel_queries_share_identical_session_logic():
    blocks = {
        f.read_text().split("WITH ev AS", 1)[1].split("LEFT JOIN s4", 1)[0]
        for f in query_files() if "s4 AS (" in f.read_text()
    }
    assert len(blocks) == 1


def test_combined_script_is_valid_bigquery_and_current():
    assert (SQL / "run_all.sql").read_text() == combine()
    assert sqlglot.parse_one(combine(), read="bigquery")


def test_split_restores_each_table(results, tmp_path):
    results = {k: v for k, v in results.items() if k not in ("session_table", "page_check")}
    # the small store has no shoppers in the test-traffic weeks, so give that table a row
    results = {name: t if len(t) else pd.DataFrame({"any_column": [1]}) for name, t in results.items()}
    export = pd.concat([
        pd.DataFrame({"query": name, "row_json": [r.to_json(date_format="iso") for _, r in t.iterrows()]})
        for name, t in results.items()
    ])
    export.to_csv(tmp_path / "e.csv", index=False)
    counts = split(tmp_path / "e.csv", tmp_path / "out")
    assert counts == {name: len(t) for name, t in results.items()}
