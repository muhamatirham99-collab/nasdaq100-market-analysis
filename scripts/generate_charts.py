"""
generate_charts.py — Publication-grade vector analytics for the Nasdaq-100 repo.
Author: Muhammad Irham (muhamatirham99-collab)

Generates 10 SVG charts saved to assets/ and embedded in README:
    1.  top15_marketcap.svg     — Top 15 by Market Cap
    2.  sector_allocation.svg   — Sector share of total index market cap
    3.  valuation_vs_growth.svg — Forward P/E vs Revenue Growth scatter
    4.  quant_score_top20.svg   — Top 20 Composite Quant Score
    5.  fcf_leaders.svg         — Top 10 Free Cash Flow generators
    6.  dividend_yield.svg      — Top 10 Dividend payers
    7.  factor_heatmap.svg      — Top 15 factor pillar heatmap
    8.  quality_matrix.svg      — OCF/NI vs FCF margin (Equity-Check)
    9.  risk_return.svg         — 1Y return vs volatility
    10. dcf_range.svg           — DCF Bear/Base/Bull upside range (Top 10 picks)

Optional visual QA: set env CHART_PREVIEW_DIR to also write PNG previews.
"""

from pathlib import Path
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)
PREVIEW_DIR = os.environ.get("CHART_PREVIEW_DIR")
if PREVIEW_DIR:
    Path(PREVIEW_DIR).mkdir(parents=True, exist_ok=True)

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
    # Keep SVG text as real <text> (small files, selectable, no huge embedded glyph paths;
    # also keeps every chart safely under the 50 KB GitHub MCP file-content limit).
    "svg.fonttype": "none",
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
QUALITY_COLORS = {
    "Green": "#1A7F37",
    "Yellow": "#BF8700",
    "Red": "#CF222E",
    "Loss-making": "#8250DF",
    "N/A": "#8C959F",
}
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
    base = pd.read_csv(DATA / "nasdaq100_all_101_extended.csv")
    scores = pd.read_csv(DATA / "quant_scores.csv")
    quality = pd.read_csv(DATA / "quality_scores.csv")
    quality["Quality_Label"] = quality["Quality_Label"].fillna("N/A")
    dcf = pd.read_csv(DATA / "dcf_valuation.csv")
    dcf["DCF_Verdict"] = dcf["DCF_Verdict"].fillna("N/A")
    risk = pd.read_csv(DATA / "risk_momentum.csv")
    as_of = "N/A"
    mi = DATA / "market_inputs.csv"
    if mi.exists():
        row = pd.read_csv(mi)
        val = row.loc[row["Metric"] == "Market_Data_As_Of", "Value"]
        if len(val) and pd.notna(val.iloc[0]):
            as_of = str(val.iloc[0])
    return base, scores, quality, dcf, risk, as_of


def finish(fig, name, as_of, note="", rect=(0, 0.035, 1, 1)):
    fig.tight_layout(rect=rect)
    fig.text(0.01, 0.012, f"Source: Yahoo Finance · Data as of {as_of} · {note}",
             fontsize=8, color="#6E7781", ha="left")
    fig.savefig(ASSETS / f"{name}.svg", dpi=160, bbox_inches="tight")
    if PREVIEW_DIR:
        fig.savefig(Path(PREVIEW_DIR) / f"{name}.png", dpi=110, bbox_inches="tight")
    plt.close(fig)


# ---------------- 1. Top 15 market cap ----------------
def chart_top15_marketcap(df, as_of):
    top = df.sort_values("MarketCap_B", ascending=False).head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 7))
    colors = [SECTOR_COLORS.get(s, "#8C959F") for s in top["Sector"]]
    bars = ax.barh(top["Ticker"], top["MarketCap_B"] / 1000, color=colors, height=0.72)
    for bar, v in zip(bars, top["MarketCap_B"] / 1000):
        ax.text(bar.get_width() + top["MarketCap_B"].max() / 1000 * 0.012,
                bar.get_y() + bar.get_height() / 2,
                f"${v:,.2f}T", va="center", fontsize=10, color="#1F2328", fontweight="bold")
    ax.set_xlabel("Market Capitalization (USD Trillions)")
    ax.set_title("Top 15 Nasdaq-100 Constituents by Market Capitalization")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"${x:.1f}T"))
    clean_ax(ax)
    present = [s for s in SECTOR_COLORS if s in set(top["Sector"])]
    handles = [plt.Rectangle((0, 0), 1, 1, color=SECTOR_COLORS[s]) for s in present]
    ax.legend(handles, present, loc="lower right", frameon=False, fontsize=8.5)
    ax.set_xlim(0, top["MarketCap_B"].max() / 1000 * 1.17)
    finish(fig, "top15_marketcap", as_of, "Market cap in USD.")


# ---------------- 2. Sector allocation ----------------
def chart_sector_allocation(df, as_of):
    sec = df.groupby("Sector")["MarketCap_B"].sum().sort_values(ascending=False) / 1000
    fig, ax = plt.subplots(figsize=(9.5, 7))
    colors = [SECTOR_COLORS.get(s, "#8C959F") for s in sec.index]
    wedges, _ = ax.pie(sec.values, colors=colors, startangle=120,
                       wedgeprops=dict(width=0.42, edgecolor="white", linewidth=2))
    total = sec.sum()
    ax.text(0, 0.06, f"${total:.1f}T", ha="center", va="center", fontsize=21, fontweight="bold", color="#1F2328")
    ax.text(0, -0.14, "Total Index\nMarket Cap", ha="center", va="center", fontsize=9.5, color="#57606A")
    legend_labels = [f"{s}  —  {v/total*100:.1f}%" for s, v in sec.items()]
    ax.legend(wedges, legend_labels, loc="center left", bbox_to_anchor=(0.92, 0.5),
              frameon=False, fontsize=9.5)
    sec_title = f"Nasdaq-100 Sector Allocation — ${total:.1f}T Market Cap"
    ax.set_title(sec_title, pad=18)
    finish(fig, "sector_allocation", as_of, "Sectors per Yahoo Finance classification.")


# ---------------- 3. Valuation vs growth ----------------
def chart_valuation_vs_growth(df, as_of):
    d = df[(df["ForwardPE"] > 0) & (df["ForwardPE"] < 500) &
           df["RevenueGrowth"].notna() & df["MarketCap_B"].notna()].copy()
    d["RevG"] = d["RevenueGrowth"] * 100
    d["Bubble"] = np.sqrt(d["MarketCap_B"]) * 5
    y_cut = 120.0
    d_plot = d[d["RevG"] <= y_cut].copy()
    d_high = d[d["RevG"] > y_cut].copy()

    fig, ax = plt.subplots(figsize=(11.5, 7))
    colors = [SECTOR_COLORS.get(s, "#8C959F") for s in d_plot["Sector"]]
    ax.scatter(d_plot["ForwardPE"], d_plot["RevG"], s=d_plot["Bubble"], c=colors, alpha=0.65,
               edgecolors="white", linewidth=1.0, zorder=3)
    if len(d_high):
        hc = [SECTOR_COLORS.get(s, "#8C959F") for s in d_high["Sector"]]
        ax.scatter(d_high["ForwardPE"], np.full(len(d_high), y_cut - 2), s=d_high["Bubble"],
                   c=hc, alpha=0.75, edgecolors="#1F2328", linewidth=0.7, marker="^", zorder=4)
        high_pos = {"SNDK": (-8, 12, "right"), "MU": (8, 12, "left"), "LITE": (0, 8, "center"),
                    "ALAB": (2, 22, "center"), "SPCX": (0, 8, "center")}
        for _, row in d_high.sort_values("ForwardPE").iterrows():
            dx, dy, ha = high_pos.get(row["Ticker"], (0, 10, "center"))
            ax.annotate(f"{row['Ticker']} ▲ +{row['RevG']:.0f}%",
                        (row["ForwardPE"], y_cut - 2), xytext=(dx, dy),
                        textcoords="offset points", ha=ha, fontsize=8.5,
                        fontweight="bold", color="#1F2328", zorder=5)
    ax.set_xscale("log")
    ax.set_xlim(1.5, 500)
    ax.set_ylim(-10, y_cut + 18)
    ax.axvline(20, color="#8C959F", linestyle="--", linewidth=1, alpha=0.7)
    ax.axhline(20, color="#8C959F", linestyle="--", linewidth=1, alpha=0.7)
    ax.text(21.5, 108, "Forward P/E = 20x", fontsize=9, color="#57606A")
    ax.text(1.58, 21.5, "Rev Growth = 20%", fontsize=9, color="#57606A")

    offsets = {
        "SNDK": (10, 10), "MU": (10, 8), "NVDA": (-14, 22), "AVGO": (14, 8),
        "AMAT": (10, 12), "LRCX": (-48, 8), "ASML": (12, 10), "AMD": (12, -22),
        "AAPL": (14, 8), "MSFT": (14, -16), "PLTR": (10, 8), "PANW": (10, 8),
        "TSLA": (-6, 18), "STX": (10, 6), "WDC": (-40, -2), "TER": (10, 8),
        "NFLX": (-32, 10), "COST": (10, 8), "LITE": (12, 8), "ALAB": (12, 8),
    }
    present = set(d_plot["Ticker"])
    # always label the top 10 quant scores if present and not already listed
    top10 = pd.read_csv(DATA / "quant_scores.csv").head(10)["Ticker"].tolist()
    for t in top10:
        if t in present and t not in offsets:
            offsets[t] = (10, 8)
    for _, row in d_plot.iterrows():
        if row["Ticker"] in offsets:
            dx, dy = offsets[row["Ticker"]]
            ax.annotate(row["Ticker"], (row["ForwardPE"], row["RevG"]),
                        xytext=(dx, dy), textcoords="offset points", fontsize=9,
                        fontweight="bold", color="#1F2328", zorder=6,
                        arrowprops=dict(arrowstyle="-", color="#8C959F", lw=0.7, shrinkA=0, shrinkB=2))
    ax.set_xticks([2, 5, 10, 20, 50, 100, 200, 500])
    ax.set_xticklabels(["2x", "5x", "10x", "20x", "50x", "100x", "200x", "500x"])
    ax.set_xlabel("Forward P/E (log scale)")
    ax.set_ylabel("Revenue Growth YoY (%)")
    ax.set_title("Valuation vs Growth Matrix — Bubble Size = Market Cap")
    clean_ax(ax)
    note = "Higher growth appears compressed above 120%; ▲ markers at the top show off-scale names."
    finish(fig, "valuation_vs_growth", as_of, note, rect=(0, 0.045, 1, 1))


# ---------------- 4. Quant score ranking ----------------
def chart_quant_score(scores, as_of):
    top = scores.dropna(subset=["Quant_Score"]).head(20).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 8))
    colors = [SIGNAL_COLORS.get(s, "#8C959F") for s in top["Signal"]]
    bars = ax.barh(top["Ticker"], top["Quant_Score"], color=colors, height=0.72)
    for bar, v in zip(bars, top["Quant_Score"]):
        ax.text(bar.get_width() + 0.8, bar.get_y() + bar.get_height() / 2,
                f"{v:.1f}", va="center", fontsize=10, fontweight="bold", color="#1F2328")
    ax.set_xlim(0, 110)
    ax.set_xlabel("Composite Quant Score (0–100, percentile-based across 7 pillars)")
    ax.set_title("Top 20 Nasdaq-100 Stocks — Multi-Factor Quant Ranking")
    clean_ax(ax)
    signals = ["Strong Buy", "Buy", "Hold", "Underweight", "Avoid"]
    handles = [plt.Rectangle((0, 0), 1, 1, color=SIGNAL_COLORS[s]) for s in signals]
    ax.legend(handles, signals, loc="lower right", frameon=False, fontsize=9, ncol=2)
    finish(fig, "quant_score_top20", as_of, "7 pillars: Value, Profitability, Growth, Cash Quality, Balance Sheet, Momentum, Sentiment.")


# ---------------- 5. FCF leaders ----------------
def chart_fcf_leaders(df, as_of):
    top = df.dropna(subset=["FreeCashflow_M"]).sort_values("FreeCashflow_M", ascending=False).head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 6.5))
    bars = ax.barh(top["Ticker"], top["FreeCashflow_M"] / 1000, color=ACCENT, height=0.7)
    for bar, v in zip(bars, top["FreeCashflow_M"] / 1000):
        ax.text(bar.get_width() + (top["FreeCashflow_M"].max() / 1000) * 0.012,
                bar.get_y() + bar.get_height() / 2,
                f"${v:,.1f}B", va="center", fontsize=10, fontweight="bold", color="#1F2328")
    ax.set_xlim(0, (top["FreeCashflow_M"].max() / 1000) * 1.18)
    ax.set_xlabel("Free Cash Flow — TTM (USD Billions)")
    ax.set_title("Top 10 Nasdaq-100 Free Cash Flow Generators (TTM)")
    clean_ax(ax)
    finish(fig, "fcf_leaders", as_of, "TTM free cash flow per Yahoo Finance; missing FCF excluded (N/A).")


# ---------------- 6. Dividend yield ----------------
def chart_dividend_yield(df, as_of):
    top = df[df["DividendYield"] > 0].sort_values("DividendYield", ascending=False).head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 6.5))
    bars = ax.barh(top["Ticker"], top["DividendYield"], color="#1A7F37", height=0.7)
    for bar, v in zip(bars, top["DividendYield"]):
        ax.text(bar.get_width() + top["DividendYield"].max() * 0.015,
                bar.get_y() + bar.get_height() / 2,
                f"{v:.2f}%", va="center", fontsize=10, fontweight="bold", color="#1F2328")
    ax.set_xlim(0, top["DividendYield"].max() * 1.22)
    ax.set_xlabel("Dividend Yield (%)")
    ax.set_title("Top 10 Nasdaq-100 Dividend Payers")
    clean_ax(ax)
    finish(fig, "dividend_yield", as_of, "Dividend yield in percent as reported by Yahoo Finance.")


# ---------------- 7. Factor heatmap ----------------
def chart_factor_heatmap(scores, as_of):
    cols = ["Score_Value", "Score_Profitability", "Score_Growth", "Score_CashQuality",
            "Score_BalanceSheet", "Score_Momentum", "Score_Sentiment"]
    labels = ["Value", "Profitability", "Growth", "Cash Quality", "Balance Sheet", "Momentum", "Sentiment"]
    top = scores.dropna(subset=["Quant_Score"]).head(15)
    mat = top[cols].to_numpy(dtype=float)
    n_rows, n_cols = mat.shape
    fig, ax = plt.subplots(figsize=(10.5, 8))
    cmap = plt.get_cmap("RdYlGn").copy()
    cmap.set_bad("#E5E7EB")
    im = ax.imshow(np.ma.masked_invalid(mat), aspect="auto", cmap=cmap, vmin=0, vmax=100)
    ax.grid(False)
    for i in range(n_rows):
        for j in range(n_cols):
            v = mat[i, j]
            txt = "N/A" if np.isnan(v) else f"{v:.0f}"
            color = "#FFFFFF" if (not np.isnan(v) and (v < 22 or v > 84)) else "#1F2328"
            ax.text(j, i, txt, ha="center", va="center", fontsize=9.5, fontweight="bold", color=color)
    ax.set_xticks(range(n_cols))
    ax.set_xticklabels(labels, rotation=22, ha="right", fontsize=9.5)
    ylabels = [f"{r.Ticker}  ({r.Quant_Score:.1f})" for r in top.itertuples()]
    ax.set_yticks(range(n_rows))
    ax.set_yticklabels(ylabels, fontsize=9.5)
    ax.set_title("Factor Profile — Top 15 Quant Scores (Pillar Percentiles 0–100)")
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cbar.set_label("Percentile score (0–100)", fontsize=9)
    cbar.ax.tick_params(labelsize=8)
    finish(fig, "factor_heatmap", as_of, "Green = favorable percentile within the 101-member universe.")


# ---------------- 8. Earnings quality matrix ----------------
def chart_quality_matrix(quality, scores, as_of):
    q = quality.merge(scores[["Ticker", "Rank", "Quant_Score"]], on="Ticker", how="left")
    q["Quality_Label"] = q["Quality_Label"].fillna("N/A")
    pos = q[(q["NetIncome_M"] > 0) & q["OCF_NI"].notna() & q["FCF_Margin"].notna()].copy()
    d = pos[(pos["OCF_NI"] > 0) & (pos["FCF_Margin"] >= -0.25) & (pos["FCF_Margin"] <= 0.50)].copy()
    d["FCF_Margin_Pct"] = d["FCF_Margin"] * 100
    excluded = len(pos) - len(d)

    fig, ax = plt.subplots(figsize=(11, 7.5))
    for label in ["Green", "Yellow", "Red"]:
        sub = d[d["Quality_Label"] == label]
        if len(sub):
            ax.scatter(sub["OCF_NI"], sub["FCF_Margin_Pct"], s=55, alpha=0.72,
                       color=QUALITY_COLORS[label], edgecolors="white", linewidth=0.8,
                       label=f"{label} (n={len(sub)})", zorder=3)
    ax.set_xscale("log")
    ax.set_xlim(0.12, 60)
    ax.set_ylim(-26, 52)
    ax.axvline(1.0, color="#57606A", linestyle="--", linewidth=1.1, alpha=0.8)
    ax.axhline(10, color="#57606A", linestyle="--", linewidth=1.1, alpha=0.8)
    ax.set_xticks([0.25, 0.5, 1, 2, 5, 10, 25, 50])
    ax.set_xticklabels(["0.25x", "0.5x", "1x", "2x", "5x", "10x", "25x", "50x"])
    ax.set_xlabel("Operating Cash Flow / Net Income (log scale)")
    ax.set_ylabel("Free Cash Flow Margin (%)")
    ax.set_title("Earnings Quality Matrix — Cash Conversion vs. FCF Margin (TTM)")
    ax.text(54, 49.5, "Green zone → OCF/NI ≥ 1.0x & FCF margin ≥ 10%", fontsize=8.8, color="#1A7F37",
            ha="right", va="top", fontweight="bold")
    clean_ax(ax)
    ax.legend(loc="upper left", frameon=False, fontsize=8.8, ncol=1, bbox_to_anchor=(0.0, 0.98))

    label_names = ["SNDK", "MU", "NVDA", "WDC", "ASML", "FANG", "CRWD", "PANW"]
    offsets = {
        "SNDK": (-6, 14), "MU": (-52, 2), "NVDA": (-64, 16), "WDC": (-40, 2),
        "ASML": (10, 8), "FANG": (10, 8), "CRWD": (-42, 12), "PANW": (-44, 10),
    }
    plotted = set(d["Ticker"])
    for _, row in d.iterrows():
        t = row["Ticker"]
        if t in label_names and t in plotted:
            dx, dy = offsets.get(t, (8, 8))
            ax.annotate(t, (row["OCF_NI"], row["FCF_Margin_Pct"]), xytext=(dx, dy),
                        textcoords="offset points", fontsize=8.5, fontweight="bold",
                        color="#1F2328", zorder=5,
                        arrowprops=dict(arrowstyle="-", color="#8C959F", lw=0.6, shrinkA=0, shrinkB=2))
    note = (f"Positive net income & OCF only (n={len(d)}); loss-making (9) excluded; "
            f"{excluded} outliers outside FCF margin −25%..+50% not shown.")
    finish(fig, "quality_matrix", as_of, note, rect=(0, 0.045, 1, 1))


# ---------------- 9. Risk vs return ----------------
def chart_risk_return(base, risk, scores, as_of):
    d = base[["Ticker", "Company", "Sector", "MarketCap_B"]].merge(
        risk[["Ticker", "Return_1Y_Pct", "Volatility_1Y_Pct", "Max_Drawdown_1Y_Pct"]], on="Ticker", how="left"
    )
    d = d.dropna(subset=["Return_1Y_Pct", "Volatility_1Y_Pct", "MarketCap_B"])
    x_cut, y_cut = 125.0, 210.0
    off = d[(d["Volatility_1Y_Pct"] > x_cut) | (d["Return_1Y_Pct"] > y_cut)]
    plot = d[~d["Ticker"].isin(off["Ticker"])].copy()
    fig, ax = plt.subplots(figsize=(11, 7.5))
    colors = [SECTOR_COLORS.get(s, "#8C959F") for s in plot["Sector"]]
    ax.scatter(plot["Volatility_1Y_Pct"], plot["Return_1Y_Pct"],
               s=np.sqrt(plot["MarketCap_B"]) * 5, c=colors, alpha=0.68,
               edgecolors="white", linewidth=1.0, zorder=3)
    ax.axhline(0, color="#57606A", linewidth=0.9, alpha=0.6)
    ax.set_xlim(0, x_cut + 5)
    ax.set_ylim(plot["Return_1Y_Pct"].min() - 15, y_cut)

    label_tickers = ["SNDK", "MU", "PANW", "FTNT", "NVDA", "AAPL", "MSFT", "MSTR", "INTU", "ADBE", "TSLA"]
    offsets = {
        "SNDK": (10, 6), "MU": (10, -14), "PANW": (-46, 8), "FTNT": (10, 4),
        "NVDA": (10, -12), "AAPL": (-14, 14), "MSFT": (10, -14), "MSTR": (-48, 8),
        "INTU": (10, -12), "ADBE": (10, 6), "TSLA": (-36, 10),
    }
    for _, row in plot.iterrows():
        t = row["Ticker"]
        if t in label_tickers and t not in off["Ticker"].tolist():
            dx, dy = offsets.get(t, (8, 8))
            ax.annotate(t, (row["Volatility_1Y_Pct"], row["Return_1Y_Pct"]), xytext=(dx, dy),
                        textcoords="offset points", fontsize=9, fontweight="bold",
                        color="#1F2328", zorder=5,
                        arrowprops=dict(arrowstyle="-", color="#8C959F", lw=0.6, shrinkA=0, shrinkB=2))
    if len(off):
        txt = "Off-scale: " + "; ".join(
            f"{r.Ticker} ({r.Volatility_1Y_Pct:.0f}% vol, {r.Return_1Y_Pct:+.0f}% return)" for r in off.itertuples()
        )
        ax.text(0.99, 0.03, txt, transform=ax.transAxes, ha="right", va="bottom",
                fontsize=8.5, color="#57606A",
                bbox=dict(boxstyle="round,pad=0.35", facecolor="#F6F8FA", edgecolor="#D0D7DE"))
    ax.set_xlabel("Annualized Volatility — 1Y (%)")
    ax.set_ylabel("1Y Price Return (%)")
    ax.set_title("Risk vs. Return — 1Y Price Return vs. Annualized Volatility")
    clean_ax(ax)
    present = [s for s in SECTOR_COLORS if s in set(plot["Sector"])]
    handles = [plt.Line2D([0], [0], marker="o", color="w", markerfacecolor=SECTOR_COLORS[s],
                          markersize=8) for s in present]
    ax.legend(handles, present, loc="upper left", frameon=False, fontsize=8.5, ncol=2)
    note = "1Y price returns (auto-adjusted close, dividends excluded); bubble size = market cap. " + (
        "MRNA shown in callout above." if "MRNA" in off["Ticker"].tolist() else ""
    )
    finish(fig, "risk_return", as_of, note, rect=(0, 0.045, 1, 1))


# ---------------- 10. DCF range ----------------
def chart_dcf_range(dcf, as_of):
    top10 = dcf.sort_values("Quant_Rank").head(10).copy()
    missing = top10[top10["DCF_Base"].isna()]
    d = top10.dropna(subset=["Upside_Base_Pct", "Upside_Bull_Pct", "Upside_Bear_Pct"]).copy()
    d = d.sort_values("Upside_Base_Pct")
    fig, ax = plt.subplots(figsize=(10.5, 6.8))
    y = np.arange(len(d))
    colors = []
    for v in d["Upside_Base_Pct"]:
        colors.append("#1A7F37" if v > 15 else ("#CF222E" if v < -15 else "#BF8700"))
    for i, (_, row) in enumerate(d.iterrows()):
        lo, hi, base = row["Upside_Bear_Pct"], row["Upside_Bull_Pct"], row["Upside_Base_Pct"]
        ax.plot([lo, hi], [i, i], color="#8C959F", lw=3.2, solid_capstyle="round", alpha=0.7, zorder=2)
        ax.scatter([lo, hi], [i, i], color="#8C959F", s=22, zorder=3)
        ax.scatter([base], [i], color=colors[i], s=95, zorder=4, edgecolors="white", linewidth=1)
        ax.text(hi + 3, i, f"{base:+.1f}%", va="center", fontsize=9.5,
                fontweight="bold", color="#1F2328")
    ax.axvline(0, color="#1F2328", linewidth=1.1, linestyle="--", alpha=0.8)
    ax.set_yticks(y)
    ax.set_yticklabels([f"{r.Ticker} (#{int(r.Quant_Rank)})" for r in d.itertuples()], fontsize=9.5)
    xmin = min(d["Upside_Bear_Pct"].min(), -20) - 12
    xmax = max(d["Upside_Bull_Pct"].max(), 20) + 25
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(-0.8, len(d) - 0.2)
    ax.set_xlabel("Upside / Downside vs. Current Price (%) — DCF Scenario Range")
    ax.set_title("DCF Valuation Range — Top 10 Quant Picks (Bear · Base · Bull)")
    clean_ax(ax)
    ax.grid(axis="x", color="#E8ECF0", linewidth=0.7)
    ax.grid(axis="y", visible=False)
    handles = [plt.Line2D([0], [0], marker="o", color="w", markerfacecolor=c, markersize=9) for c in
               ["#1A7F37", "#BF8700", "#CF222E"]]
    ax.legend(handles, ["Undervalued (> +15%)", "Fair (−15% to +15%)", "Overvalued (< −15%)"],
              loc="lower right", frameon=False, fontsize=8.5)
    note = "USD only; model output, not a price target. Assumptions: ERP 4.5%, Rf 10Y UST, terminal g 2.5%."
    if len(missing):
        note += " N/A (not plotted): " + ", ".join(missing["Ticker"].tolist()) + "."
    finish(fig, "dcf_range", as_of, note, rect=(0, 0.045, 1, 1))


def main():
    base, scores, quality, dcf, risk, as_of = load()
    chart_top15_marketcap(base, as_of)
    chart_sector_allocation(base, as_of)
    chart_valuation_vs_growth(base, as_of)
    chart_quant_score(scores, as_of)
    chart_fcf_leaders(base, as_of)
    chart_dividend_yield(base, as_of)
    chart_factor_heatmap(scores, as_of)
    chart_quality_matrix(quality, scores, as_of)
    chart_risk_return(base, risk, scores, as_of)
    chart_dcf_range(dcf, as_of)
    print(f"Generated {len(list(ASSETS.glob('*.svg')))} charts -> {ASSETS}")
    print(sorted(p.name for p in ASSETS.glob("*.svg")))


if __name__ == "__main__":
    main()
