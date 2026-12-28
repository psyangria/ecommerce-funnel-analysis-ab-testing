"""Check the Power BI project without Power BI: references, layout, and numbers rebuilt from the stored data."""

import json
import re
from itertools import combinations

import pandas as pd
import pytest

from src.findings import RESULTS
from src.pbip import MEASURE_TABLE, unpack
from src.powerbi import LINKS, MEASURES, NAME, OUT, build, expected, pages, tables
from src.stats import sample_size_per_arm

FINDINGS = json.loads((RESULTS / "findings.json").read_text())
TABLES = {t.name: t for t in tables(FINDINGS)}
COLUMNS = {(n, c) for n, t in TABLES.items() for c in (["Value"] if t.dax else t.data.columns)}
NAMES = {m.name for m in MEASURES}


def stored(name: str) -> pd.DataFrame:
    """A table as it is stored in the published model file."""
    text = (OUT / f"{NAME}.SemanticModel" / "definition" / "tables" / f"{name}.tmdl").read_text()
    df = pd.DataFrame(unpack(text), columns=TABLES[name].data.columns)
    return df.astype({c: t for c, t in TABLES[name].data.dtypes.items() if pd.api.types.is_numeric_dtype(t)})


def test_published_files_are_current(tmp_path):
    build(tmp_path)
    for part in ("SemanticModel", "Report"):
        new, old = tmp_path / f"{NAME}.{part}", OUT / f"{NAME}.{part}"
        files = {p.relative_to(new) for p in new.rglob("*") if p.is_file()}
        assert files == {p.relative_to(old) for p in old.rglob("*") if p.is_file()}
        assert all((new / p).read_bytes() == (old / p).read_bytes() for p in files)
    assert (OUT / "expected_values.csv").read_text() == (tmp_path / "expected_values.csv").read_text()


def test_names_are_accepted_by_power_bi():
    names = [*TABLES, MEASURE_TABLE]
    assert "measures" not in {n.lower() for n in names}
    assert len({n.lower() for n in names}) == len(names)
    for t in TABLES.values():
        columns = ["Value"] if t.dax else [c.lower() for c in t.data.columns]
        assert len(set(columns)) == len(columns)
    assert len({n.lower() for n in NAMES}) == len(NAMES)
    for t in TABLES.values():  # a sort column must have exactly one value for each label
        for label, order in t.sort_by.items():
            assert (t.data.groupby(label)[order].nunique() == 1).all()


def test_product_table_adds_up_to_the_reported_revenue():
    assert stored("Products")["Product revenue"].sum() == FINDINGS["categories"]["revenue"]


def test_only_the_date_table_has_a_key():
    folder = OUT / f"{NAME}.SemanticModel" / "definition" / "tables"
    keys = {p.stem: p.read_text().count("\tisKey") for p in folder.glob("*.tmdl")}
    assert {name: n for name, n in keys.items() if n} == {"Date": 1}


def test_every_measure_refers_to_things_that_exist():
    assert len(NAMES) == len(MEASURES)
    for m in MEASURES:
        found = re.findall(r"(?:'([^']+)'|\b([A-Za-z]+))?\[([^\]]+)\]", m.dax)
        assert found
        for quoted, plain, name in found:
            table = quoted or plain
            assert ((table, name) in COLUMNS) if table else (name in NAMES), (m.name, table, name)
        assert m.dax.count("(") == m.dax.count(")")


def test_every_visual_refers_to_things_that_exist():
    used = set()
    for _, visuals in pages(FINDINGS):
        for v in visuals:
            for field in [f for fs in v.roles.values() for f in fs] + ([v.sort[0]] if v.sort else []):
                table, name = field["queryRef"].split(".", 1)
                assert name in NAMES if table == MEASURE_TABLE else (table, name) in COLUMNS, field["queryRef"]
                used.add(name)
            if v.only or v.start:
                table, column, values = v.only or (*v.roles["Values"][0]["queryRef"].split(".", 1), [v.start])
                data = TABLES[table].data
                assert (values == [0.1]) if data is None else (set(values) <= set(data[column]))
    inner = {n for m in MEASURES for n in re.findall(r"(?<!['\w])\[([^\]]+)\]", m.dax)}
    assert NAMES <= used | inner, NAMES - used - inner


def test_nothing_overlaps_or_leaves_the_page():
    for title, visuals in pages(FINDINGS):
        for v in visuals:
            assert v.x >= 0 and v.y >= 0 and v.x + v.w <= 1280 and v.y + v.h <= 720, (title, v.title)
        for a, b in combinations(visuals, 2):
            apart = a.x + a.w <= b.x or b.x + b.w <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y
            assert apart, (title, a.title or a.alt[:30], b.title or b.alt[:30])


def test_relationships_have_unique_matching_keys():
    for many, column, one in LINKS:
        keys = TABLES[one].data[column]
        assert keys.is_unique
        assert set(TABLES[many].data[column]) <= set(keys)


def test_stored_data_gives_the_expected_values():
    """Repeats the DAX in pandas, starting from the rows inside the model files."""
    fact = stored("Funnel").merge(stored("Date")[["Date", "Month number", "Period"]], on="Date")
    clean = fact[fact["Period"] == "December-January"].sum(numeric_only=True)
    january = fact[fact["Month number"] == 202101]
    jan, early = january.sum(numeric_only=True), january[january["Date"] <= "2021-01-25"].sum(numeric_only=True)
    base = jan["Purchase count"] / jan["Checkout count"]
    size = sample_size_per_arm(base, 0.10)
    weekly = jan["Checkout count"] * 7 / 31 * stored("Assumptions").iloc[0, 0]
    extra = jan["Purchase count"] * 0.10
    got = {
        "Sessions": f"{clean['Session count']:,.0f}", "Purchases": f"{clean['Purchase count']:,.0f}",
        "Purchase rate": f"{clean['Purchase count'] / clean['Session count']:.2%}",
        "Checkout completion": f"{clean['Purchase count'] / clean['Checkout count']:.1%}",
        "Revenue": f"${clean['Revenue amount']:,.0f}",
        "Average order value": f"${clean['Revenue amount'] / clean['Orders with a value']:,.2f}",
        "Checkouts with no earlier cart": f"{1 - clean['Checkout after cart count'] / clean['Checkout count']:.0%}",
        "January completion": f"{base:.1%}", "Extra purchases a month": f"{extra:,.1f}",
        "Extra revenue a month": f"${extra * early['Revenue amount'] / early['Purchase count']:,.0f}",
        "Users needed per group": f"{size:,}", "Weeks of recruiting": f"{2 * size / weekly:.1f}",
    }
    assert got == expected().set_index("measure")["expected_value"].to_dict()


@pytest.mark.parametrize("name", [n for n, t in TABLES.items() if not t.dax])
def test_stored_rows_match_the_source(name):
    assert len(stored(name)) == len(TABLES[name].data) > 0
