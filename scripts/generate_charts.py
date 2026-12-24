"""
generate_charts.py — Publication-grade visual analytics for the Nasdaq-100 repo.

Generates six high-resolution PNG charts saved to assets/ and embedded in README:
    1. top15_marketcap.png     — Top 15 by Market Cap
    2. sector_allocation.png   — Sector share of total index market cap
    3. valuation_vs_growth.png — Forward P/E vs Revenue Growth scatter
    4. quant_score_top20.png   — Top 20 Composite Quant Score
    5. fcf_leaders.png         — Top 10 Free Cash Flow generators
    6. dividend_yield.png      — Top 10 Dividend payers
"""

from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

# ---- Global styling ----
plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": "#D0D7DE",
    "axes.linewidth": 0.8,
    "axes.grid": True,
    "grid.color": "#E8ECF0",
    "grid.linewidth": 0.7,
    "font.family": "DejaVu Sans",
    "svg.fonttype": "path",
    "font.size": 11,
    "axes.titlesize": 15,
    "axes.titleweight": "bold",
    "axes.titlecolor": "#1F2328",
    "axes.labelcolor": "#57606A",
    "xtick.color": "#57606A",
    "ytick.color": "#57606A",
})

ACCENT = "#0969DA"
PALETTE = ["#0969DA", "#1A7F37", "#9A6700", "#CF222E", "#8250DF", "#BF8700"]
SIGNAL_COLORS = {
    "Strong Buy": "#1A7F37",
    "Buy": "#3FB950",
    "Hold": "#BF8700",
    "Underweight": "#F0883E",
    "Avoid": "#CF222E",
    "N/A": "#8C959F",
}

# Sector colors (consistent across charts)
SECTOR_COLORS = {
    "Technology": "#0969DA",
    "Communication Services": "#8250DF",
    "Consumer Cyclical": "#1A7F37",
    "Industrials": "#BF8700",
    "Consumer Defensive": "#0A7C8C",
    "Healthcare": "#CF222E",
    "Utilities": "#D4A72C",
    "Basic Materials": "#8C6D1F",
    "Energy": "#6E7781",
    "Financial Services": "#57606A",
}


def clean_ax(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#D0D7DE")
    ax.spines["bottom"].set_color("#D0D7DE")
    ax.tick_params(axis="both", length=0)


def load():
    df = pd.read_csv(DATA / "nasdaq100_all_101_extended.csv")
    scores = pd.read_csv(DATA / "quant_scores.csv")
    return df, scores


def chart_top15_marketcap(df):
    top = df.sort_values("MarketCap_B", ascending=False).head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 7))
    colors = [SECTOR_COLORS.get(s, "#8C959F") for s in top["Sector"]]
    bars = ax.barh(top["Ticker"], top["MarketCap_B"] / 1000, color=colors, height=0.72)
    for bar, v in zip(bars, top["MarketCap_B"] / 1000):
        ax.text(bar.get_width() + 0.03, bar.get_y() + bar.get_height() / 2,
                f"${v:,.2f}T", va="center", fontsize=10, color="#1F2328", fontweight="bold")
    ax.set_xlabel("Market Capitalization (USD Trillions)")
    ax.set_title("Top 15 Nasdaq-100 Constituents by Market Capitalization")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"${x:.1f}T"))
    clean_ax(ax)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in SECTOR_COLORS.values()]
    ax.legend(handles, SECTOR_COLORS.keys(), loc="lower right", frameon=False, fontsize=8.5)
    ax.set_xlim(0, top["MarketCap_B"].max() / 1000 * 1.16)
    fig.tight_layout()
    fig.savefig(ASSETS / "top15_marketcap.svg", dpi=160, bbox_inches="tight")
    plt.close(fig)


def chart_sector_allocation(df):
    sec = df.groupby("Sector")["MarketCap_B"].sum().sort_values(ascending=False) / 1000
    fig, ax = plt.subplots(figsize=(9, 7))
    colors = [SECTOR_COLORS.get(s, "#8C959F") for s in sec.index]
    wedges, _ = ax.pie(sec.values, colors=colors, startangle=120,
                       wedgeprops=dict(width=0.42, edgecolor="white", linewidth=2))
    total = sec.sum()
    ax.text(0, 0.06, f"${total:.1f}T", ha="center", va="center", fontsize=20, fontweight="bold", color="#1F2328")
    ax.text(0, -0.12, "Total Index\nMarket Cap", ha="center", va="center", fontsize=9.5, color="#57606A")
    legend_labels = [f"{s}  —  {v/total*100:.1f}%" for s, v in sec.items()]
    ax.legend(wedges, legend_labels, loc="center left", bbox_to_anchor=(0.92, 0.5),
              frameon=False, fontsize=9.5)
    ax.set_title("Nasdaq-100 Sector Allocation by Market Capitalization", pad=18)
    fig.tight_layout()
    fig.savefig(ASSETS / "sector_allocation.svg", dpi=160, bbox_inches="tight")
    plt.close(fig)


def chart_valuation_vs_growth(df):
    d = df[(df["ForwardPE"] > 0) & (df["ForwardPE"] < 500) &
           df["RevenueGrowth"].notna() & df["MarketCap_B"].notna()].copy()
    d["RevG"] = d["RevenueGrowth"] * 100
    d["Bubble"] = np.sqrt(d["MarketCap_B"]) * 5
    fig, ax = plt.subplots(figsize=(11, 7))
    colors = [SECTOR_COLORS.get(s, "#8C959F") for s in d["Sector"]]
    ax.scatter(d["ForwardPE"], d["RevG"], s=d["Bubble"], c=colors, alpha=0.65,
               edgecolors="white", linewidth=1.0, zorder=3)
    ax.set_xscale("log")
    ax.set_xlim(2, 500)
    ax.axvline(20, color="#8C959F", linestyle="--", linewidth=1, alpha=0.7)
    ax.axhline(20, color="#8C959F", linestyle="--", linewidth=1, alpha=0.7)
    ax.text(21.5, ax.get_ylim()[1] * 0.92, "Forward P/E = 20x", fontsize=9, color="#57606A")
    ax.text(2.15, 22, "Rev Growth = 20%", fontsize=9, color="#57606A")
    # Label a curated set with manual offsets to avoid overlap
    offsets = {
        "SNDK": (10, 20), "MU": (10, 10), "NVDA": (-14, 20), "AVGO": (14, 8),
        "AMAT": (10, 16), "LRCX": (-50, 16), "ASML": (12, 10), "AMD": (12, -22),
        "AAPL": (14, 8), "MSFT": (14, -18), "META": (-44, -12), "GOOGL": (10, -26),
        "PLTR": (10, 8), "PANW": (10, 8), "TSLA": (-6, 18),
    }
    for _, row in d.iterrows():
        if row["Ticker"] in offsets:
            dx, dy = offsets[row["Ticker"]]
            ax.annotate(row["Ticker"], (row["ForwardPE"], row["RevG"]),
                        xytext=(dx, dy), textcoords="offset points", fontsize=9,
                        fontweight="bold", color="#1F2328", zorder=4,
                        arrowprops=dict(arrowstyle="-", color="#8C959F", lw=0.7, shrinkA=0, shrinkB=2))
    ax.set_xticks([2, 5, 10, 20, 50, 100, 200, 500])
    ax.set_xticklabels(["2x", "5x", "10x", "20x", "50x", "100x", "200x", "500x"])
    ax.set_xlabel("Forward P/E (log scale)")
    ax.set_ylabel("Revenue Growth YoY (%)")
    ax.set_title("Valuation vs Growth Matrix — Bubble Size = Market Cap")
    clean_ax(ax)
    fig.tight_layout()
    fig.savefig(ASSETS / "valuation_vs_growth.svg", dpi=160, bbox_inches="tight")
    plt.close(fig)


def chart_quant_score(scores):
    top = scores.head(20).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 8))
    colors = [SIGNAL_COLORS.get(s, "#8C959F") for s in top["Signal"]]
    bars = ax.barh(top["Ticker"], top["Quant_Score"], color=colors, height=0.72)
    for bar, v in zip(bars, top["Quant_Score"]):
        ax.text(bar.get_width() + 0.8, bar.get_y() + bar.get_height() / 2,
                f"{v:.1f}", va="center", fontsize=10, fontweight="bold", color="#1F2328")
    ax.set_xlim(0, 110)
    ax.set_xlabel("Composite Quantitative Score (0–100 percentile-based)")
    ax.set_title("Top 20 Nasdaq-100 Stocks — Multi-Factor Quant Ranking")
    clean_ax(ax)
    handles = [plt.Rectangle((0, 0), 1, 1, color=SIGNAL_COLORS[s]) for s in ["Strong Buy", "Buy", "Hold", "Underweight", "Avoid"]]
    ax.legend(handles, ["Strong Buy", "Buy", "Hold", "Underweight", "Avoid"],
              loc="lower right", frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(ASSETS / "quant_score_top20.svg", dpi=160, bbox_inches="tight")
    plt.close(fig)


def chart_fcf_leaders(df):
    top = df.sort_values("FreeCashflow_M", ascending=False).head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 6.5))
    bars = ax.barh(top["Ticker"], top["FreeCashflow_M"] / 1000, color=ACCENT, height=0.7)
    for bar, v in zip(bars, top["FreeCashflow_M"] / 1000):
        ax.text(bar.get_width() + 0.8, bar.get_y() + bar.get_height() / 2,
                f"${v:,.1f}B", va="center", fontsize=10, fontweight="bold", color="#1F2328")
    ax.set_xlim(0, (top["FreeCashflow_M"].max() / 1000) * 1.18)
    ax.set_xlabel("Free Cash Flow (USD Billions)")
    ax.set_title("Top 10 Nasdaq-100 Free Cash Flow Generators")
    clean_ax(ax)
    fig.tight_layout()
    fig.savefig(ASSETS / "fcf_leaders.svg", dpi=160, bbox_inches="tight")
    plt.close(fig)


def chart_dividend_yield(df):
    top = df[df["DividendYield"] > 0].sort_values("DividendYield", ascending=False).head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 6.5))
    bars = ax.barh(top["Ticker"], top["DividendYield"], color="#1A7F37", height=0.7)
    for bar, v in zip(bars, top["DividendYield"]):
        ax.text(bar.get_width() + 0.07, bar.get_y() + bar.get_height() / 2,
                f"{v:.2f}%", va="center", fontsize=10, fontweight="bold", color="#1F2328")
    ax.set_xlim(0, top["DividendYield"].max() * 1.2)
    ax.set_xlabel("Dividend Yield (%)")
    ax.set_title("Top 10 Nasdaq-100 Dividend Payers")
    clean_ax(ax)
    fig.tight_layout()
    fig.savefig(ASSETS / "dividend_yield.svg", dpi=160, bbox_inches="tight")
    plt.close(fig)


def main():
    df, scores = load()
    chart_top15_marketcap(df)
    chart_sector_allocation(df)
    chart_valuation_vs_growth(df)
    chart_quant_score(scores)
    chart_fcf_leaders(df)
    chart_dividend_yield(df)
    print("Generated charts:", sorted(p.name for p in ASSETS.glob("*.svg")))


if __name__ == "__main__":
    main()
