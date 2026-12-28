"""Draw the three charts used in the README and report.

    python -m src.figures      # writes docs/img/*.png
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.dates import DateFormatter

from src.findings import RESULTS, load, sessions_table

OUT = Path(__file__).resolve().parents[1] / "docs" / "img"
BLUE, ORANGE, GREY, INK, MUTED = "#257DE0", "#F47230", "#A9A9A5", "#191919", "#666666"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#D5D5D1", "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "axes.grid.axis": "y", "grid.color": "#ECECE8", "axes.axisbelow": True, "ytick.left": False})


def start(title: str, subtitle: str, height: float = 3.6):
    fig, ax = plt.subplots(figsize=(8.4, height), dpi=150)
    fig.subplots_adjust(left=0.08, right=0.97, bottom=0.12, top=0.78)
    fig.text(0.03, 0.93, title, fontsize=12.5, fontweight="bold")
    fig.text(0.03, 0.865, subtitle, fontsize=9.5, color=MUTED)
    return fig, ax


def save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", metadata={"Software": None})
    plt.close(fig)


def funnel(f: dict) -> None:
    d = f["dependable_funnel"]
    names = ["Visited", "Saw products", "Began checkout", "Purchased"]
    values = [d[k] for k in ("sessions", "saw_products", "checkout", "purchase")]
    fig, ax = start("Half of the sessions that begin checkout don't finish",
                    "Sessions, December and January. The cart step is left out because its tracking is unreliable", 3.3)
    fig.subplots_adjust(left=0.17)
    ax.barh(names, values, color=[GREY, GREY, BLUE, ORANGE], height=0.6)
    ax.invert_yaxis()
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.set_xlim(0, values[0] * 1.24)
    for i, v in enumerate(values):
        share = "" if i == 0 else f"   {v / values[i - 1]:.1%} of the step before"
        ax.text(v + values[0] * 0.01, i, f"{v:,}{share}", va="center", fontsize=9.5)
    save(fig, "funnel")


def tracking() -> None:
    e = load("05_event_coverage_daily")
    days = pd.to_datetime(e["day"])
    fig, ax = start("Add-to-cart events are almost absent before 26 November",
                    "Sessions logging each event, by day. Checkouts carry on, so the store was still selling")
    ax.grid(True, axis="y")
    ax.plot(days, e["add_to_cart"], color=ORANGE, lw=2)
    ax.plot(days, e["begin_checkout"], color=BLUE, lw=2)
    peak = int(e["add_to_cart"].idxmax())
    ax.text(days[peak] + pd.Timedelta(days=4), e["add_to_cart"][peak], "Add to cart", va="center", fontweight="bold")
    ax.text(days[0], e["begin_checkout"][:12].max() + 30, "Checkout", fontweight="bold")
    ax.axvline(pd.Timestamp("2020-11-26"), color=MUTED, lw=1, ls=(0, (3, 3)))
    ax.xaxis.set_major_formatter(DateFormatter("%-d %b"))
    ax.set_ylim(0)
    save(fig, "tracking")


def one_product(f: dict) -> None:
    j, s = f["january_drop"], sessions_table()
    s["week"] = pd.to_datetime(s["day"]) - pd.to_timedelta(pd.to_datetime(s["day"]).dt.weekday, unit="D")
    rest = s[~(s["start"].eq("Product page") & s["at_view_page"].eq(j["product"]))]
    every, without = s.groupby("week")["carted"].mean() * 100, rest.groupby("week")["carted"].mean() * 100
    fig, ax = start("One product page explains the fall in late January",
                    "Share of product-viewing sessions with a cart event, by week")
    ax.grid(True, axis="y")
    ax.plot(without.index, without, color=BLUE, lw=2, marker="o", ms=5)
    ax.plot(every.index, every, color=ORANGE, lw=2, marker="o", ms=5)
    ax.set_ylim(0, 38)
    ax.set_xlim(every.index[0] - pd.Timedelta(days=3), every.index[-1] + pd.Timedelta(days=17))
    ax.text(every.index[-1] + pd.Timedelta(days=2), without.iloc[-1] + 0.6, "Without the\nDino Game Tee", va="bottom",
            fontsize=9, fontweight="bold")
    ax.text(every.index[-1] + pd.Timedelta(days=2), every.iloc[-1] - 0.6, "All sessions", va="top", fontsize=9,
            fontweight="bold")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.xaxis.set_major_formatter(DateFormatter("%-d %b"))
    save(fig, "one_product")


if __name__ == "__main__":
    findings = json.loads((RESULTS / "findings.json").read_text())
    funnel(findings)
    tracking()
    one_product(findings)
    print(f"wrote {OUT}")
