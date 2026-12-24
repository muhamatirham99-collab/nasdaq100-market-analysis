"""
dashboard.py — Interactive Nasdaq-100 Quant Research Terminal (Streamlit)
Author: Muhammad Irham (muhamatirham99-collab)

Run locally:
    streamlit run app/dashboard.py

Tabs
----
1. Overview        — market snapshot, signal distribution, sector mix, valuation vs growth
2. Screener        — filterable factor/quality table with CSV download
3. Factor Profile  — 7-pillar radar + factor heatmap for any ticker
4. Equity Check    — earnings-quality matrix, labels, red flags
5. DCF Valuation   — Bear/Base/Bull range, Reverse DCF, assumptions
6. Risk & Momentum — risk/return scatter, momentum, drawdown
7. Tearsheets      — read the generated Equity-Check / DCF research tearsheets
8. Data Audit      — automated data-quality report

All numbers come from data/*.csv; missing values display as N/A and are never
coerced to zero. Not investment advice.
"""

from pathlib import Path
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DOCS = ROOT / "docs"

SIGNAL_ORDER = ["Strong Buy", "Buy", "Hold", "Underweight", "Avoid", "N/A"]
SIGNAL_COLORS = {
    "Strong Buy": "#1A7F37", "Buy": "#3FB950", "Hold": "#BF8700",
    "Underweight": "#F0883E", "Avoid": "#CF222E", "N/A": "#8C959F",
}
QUALITY_ORDER = ["Green", "Yellow", "Red", "Loss-making", "N/A"]
QUALITY_COLORS = {
    "Green": "#1A7F37", "Yellow": "#BF8700", "Red": "#CF222E",
    "Loss-making": "#8250DF", "N/A": "#8C959F",
}
PILLARS = [
    ("Score_Value", "Value", 0.20),
    ("Score_Profitability", "Profitability", 0.20),
    ("Score_Growth", "Growth", 0.15),
    ("Score_CashQuality", "Cash Quality", 0.15),
    ("Score_BalanceSheet", "Balance Sheet", 0.10),
    ("Score_Momentum", "Momentum", 0.10),
    ("Score_Sentiment", "Sentiment", 0.10),
]

st.set_page_config(page_title="Nasdaq-100 Quant Terminal", page_icon="📈", layout="wide")

# ----------------------------------------------------------------------------
# Data loading
# ----------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def load_data():
    def rd(name):
        p = DATA / name
        return pd.read_csv(p) if p.exists() else pd.DataFrame()

    base = rd("nasdaq100_all_101_extended.csv")
    scores = rd("quant_scores.csv")
    quality = rd("quality_scores.csv")
    dcf = rd("dcf_valuation.csv")
    risk = rd("risk_momentum.csv")
    inputs = rd("market_inputs.csv")
    latest = rd("nasdaq100_latest.csv")

    df = base.merge(
        scores[[c for c in [
            "Ticker", "Quant_Score", "Signal", "Rank", "Factor_Coverage_Pct",
            "EV_EBITDA", "GrossMargins", "OCF_NI", "FCF_NI", "FCF_Margin",
            "NetCash_MC_pct", "FCF_Yield_Pct", "Upside_Pct", "Rule_of_40",
            "Momentum_12_1_Pct", "Score_Value", "Score_Profitability", "Score_Growth",
            "Score_CashQuality", "Score_BalanceSheet", "Score_Momentum", "Score_Sentiment",
            "Financial_Currency",
        ] if c in scores.columns]],
        on="Ticker", how="left",
    )
    if not quality.empty:
        df = df.merge(
            quality[[c for c in [
                "Ticker", "Quality_Label", "RedFlags", "Pctl_OCF_NI", "Pctl_FCF_Margin",
                "Pctl_Rule40", "Pctl_ROE", "Pctl_RevGrowth", "CurrentRatio", "DebtToEquity",
            ] if c in quality.columns]],
            on="Ticker", how="left",
        )
    if not dcf.empty:
        df = df.merge(
            dcf[[c for c in [
                "Ticker", "DCF_Verdict", "DCF_Bear", "DCF_Base", "DCF_Bull",
                "Upside_Bear_Pct", "Upside_Base_Pct", "Upside_Bull_Pct",
                "WACC_Base_Pct", "Reverse_DCF_Growth_Pct", "DCF_Note",
            ] if c in dcf.columns]],
            on="Ticker", how="left",
        )
    if not risk.empty:
        keep = [c for c in ["Ticker", "Return_1M_Pct", "Return_3M_Pct", "Return_6M_Pct",
                            "Return_1Y_Pct", "Volatility_1Y_Pct", "Max_Drawdown_1Y_Pct",
                            "Beta_QQQ", "Sharpe_1Y"] if c in risk.columns]
        df = df.merge(risk[keep], on="Ticker", how="left")

    df["Quality_Label"] = df.get("Quality_Label", pd.Series(index=df.index, dtype=object)).fillna("N/A")
    df["Signal"] = df.get("Signal", pd.Series(index=df.index, dtype=object)).fillna("N/A")
    if "DCF_Verdict" in df.columns:
        df["DCF_Verdict"] = df["DCF_Verdict"].fillna("N/A")

    as_of = "N/A"
    if not latest.empty and "Date" in latest.columns:
        as_of = str(latest["Date"].dropna().max())
    rf, qqq = np.nan, np.nan
    if not inputs.empty and {"Metric", "Value"}.issubset(inputs.columns):
        mi = inputs.set_index("Metric")["Value"]
        rf = pd.to_numeric(pd.Series([mi.get("Risk_Free_Rate_Pct")]), errors="coerce").iloc[0]
        qqq = pd.to_numeric(pd.Series([mi.get("QQQ_Return_1Y_Pct")]), errors="coerce").iloc[0]
    return df, as_of, rf, qqq


df, as_of, rf, qqq = load_data()

st.title("📈 Nasdaq-100 Quantitative Research Terminal")
st.caption(
    f"101 constituents · 7-pillar multi-factor model · Earnings-quality diagnostics · "
    f"Scenario DCF · Risk & momentum · **Data as of {as_of}** (Yahoo Finance via yfinance)"
)

# ----------------------------------------------------------------------------
# Sidebar filters
# ----------------------------------------------------------------------------
st.sidebar.header("🔎 Filters")
sectors = st.sidebar.multiselect("Sector", sorted(df["Sector"].dropna().unique()))
sig_options = [s for s in SIGNAL_ORDER if s in set(df["Signal"].unique())]
signals = st.sidebar.multiselect("Quant signal", sig_options, default=sig_options)
q_options = [q for q in QUALITY_ORDER if q in set(df["Quality_Label"].unique())]
qualities = st.sidebar.multiselect("Earnings quality", q_options, default=q_options)
min_cap = st.sidebar.slider("Min market cap ($B)", 0, int(np.ceil(df["MarketCap_B"].max() / 50) * 50), 0, 10)
min_score = st.sidebar.slider("Min Quant Score", 0, 100, 0, 1)

st.sidebar.markdown("---")
st.sidebar.caption(
    "N/A = not reported by source or deliberately suppressed for cross-currency ratios "
    "(non-USD statements: ASML, CCEP, FER, PDD)."
)

f = df.copy()
if sectors:
    f = f[f["Sector"].isin(sectors)]
if signals:
    f = f[f["Signal"].isin(signals)] if signals else f
if qualities:
    f = f[f["Quality_Label"].isin(qualities)]
f = f[pd.to_numeric(f["MarketCap_B"], errors="coerce") >= min_cap]
if min_score > 0:
    f = f[pd.to_numeric(f["Quant_Score"], errors="coerce") >= min_score]

st.sidebar.metric("Constituents shown", f"{len(f)} / {len(df)}")

if f.empty:
    st.warning("No constituents match the current filters. Widen the sidebar filters to see results.")
    st.stop()

# ----------------------------------------------------------------------------
# Tabs
# ----------------------------------------------------------------------------
tab_overview, tab_screener, tab_factor, tab_quality, tab_dcf, tab_risk, tab_tear, tab_audit = st.tabs(
    ["Overview", "Screener", "Factor Profile", "Equity Check", "DCF Valuation",
     "Risk & Momentum", "Tearsheets", "Data Audit"],
    on_change="rerun",
    key="main_tabs",
)

# ============================ OVERVIEW ======================================
if tab_overview.open:
    with tab_overview:
        c1, c2, c3, c4, c5, c6 = st.columns(6)
        c1.metric("Constituents", len(f))
        c2.metric("Aggregate Market Cap", f"${f['MarketCap_B'].sum() / 1000:,.2f}T")
        med_pe = pd.to_numeric(f["ForwardPE"], errors="coerce")
        c3.metric("Median Fwd P/E", f"{med_pe[med_pe > 0].median():.1f}x" if (med_pe > 0).any() else "N/A")
        qs = pd.to_numeric(f["Quant_Score"], errors="coerce")
        c4.metric("Avg Quant Score", f"{qs.mean():.1f}" if qs.notna().any() else "N/A")
        c5.metric("10Y UST (^TNX)", f"{rf:.2f}%" if pd.notna(rf) else "N/A")
        c6.metric("QQQ 1Y Return", f"{qqq:+.1f}%" if pd.notna(qqq) else "N/A")

        col1, col2 = st.columns([1.05, 1])
        with col1:
            st.subheader("Quant Signal Distribution")
            sc = f["Signal"].value_counts().reindex(SIGNAL_ORDER).dropna().reset_index()
            sc.columns = ["Signal", "Count"]
            fig = px.bar(sc, x="Signal", y="Count", color="Signal", text="Count",
                         color_discrete_map=SIGNAL_COLORS)
            fig.update_traces(textposition="outside")
            fig.update_layout(showlegend=False, yaxis_title="Constituents", xaxis_title="")
            st.plotly_chart(fig, width="stretch")
        with col2:
            st.subheader("Sector Allocation — Market Cap")
            sec = f.groupby("Sector")["MarketCap_B"].sum().reset_index().sort_values("MarketCap_B", ascending=False)
            fig = px.pie(sec, names="Sector", values="MarketCap_B", hole=0.45)
            fig.update_traces(textinfo="percent", hovertemplate="%{label}<br>$%{value:,.0f}B<extra></extra>")
            st.plotly_chart(fig, width="stretch")

        st.subheader("Valuation vs Revenue Growth (bubble = market cap)")
        vg = f[(f["ForwardPE"] > 0) & f["RevenueGrowth"].notna()].copy()
        if len(vg):
            vg["RevG_Pct"] = vg["RevenueGrowth"] * 100
            vg = vg[vg["ForwardPE"] < 500]
            fig = px.scatter(
                vg, x="ForwardPE", y="RevG_Pct", size="MarketCap_B", color="Sector",
                hover_name="Ticker",
                hover_data={"Company": True, "MarketCap_B": ":.1f", "RevenueGrowth": ":.1%",
                            "ForwardPE": ":.1f", "Quant_Score": ":.1f", "Signal": True},
                labels={"ForwardPE": "Forward P/E", "RevG_Pct": "Revenue Growth YoY (%)"},
                log_x=True,
            )
            fig.add_vline(x=20, line_dash="dash", line_color="#8C959F")
            fig.add_hline(y=20, line_dash="dash", line_color="#8C959F")
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("No positive Forward P/E observations available in the filtered universe.")

        st.subheader("Top 15 Composite Quant Score")
        top = f.dropna(subset=["Quant_Score"]).nlargest(15, "Quant_Score").sort_values("Quant_Score")
        fig = px.bar(
            top, x="Quant_Score", y="Ticker", orientation="h", color="Signal", text="Quant_Score",
            color_discrete_map=SIGNAL_COLORS,
            hover_name="Company",
            hover_data={"Quant_Score": ":.2f", "Signal": True, "Factor_Coverage_Pct": ":.1f"},
        )
        fig.update_traces(texttemplate="%{text:.1f}", textposition="outside")
        fig.update_layout(xaxis_title="Composite Quant Score (0–100)", yaxis_title="",
                          xaxis_range=[0, 108], showlegend=False)
        st.plotly_chart(fig, width="stretch")

# ============================ SCREENER ======================================
FRACTIONS = ["ProfitMargins", "OperationMargins", "OperatingMargins", "ReturnOnEquity", "ReturnOnAssets",
             "RevenueGrowth", "EarningsGrowth", "GrossMargins", "FCF_Margin", "PayoutRatio"]
POINTS = ["Upside_Pct", "FCF_Yield_Pct", "NetCash_MC_pct", "Momentum_12_1_Pct",
          "Return_1Y_Pct", "Volatility_1Y_Pct", "DividendYield"]


def pct_cols(frame):
    """Return a copy with fraction columns converted to % units (for cell display)."""
    d = frame.copy()
    for c in FRACTIONS:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce") * 100
    return d


if tab_screener.open:
    with tab_screener:
        st.subheader("Full Screener Table")
        st.caption("Percent columns are shown as % units; `N/A` = not reported / suppressed cross-currency.")
        show_cols = [c for c in [
            "Rank", "Ticker", "Company", "Sector", "MarketCap_B", "Close", "ForwardPE", "TrailingPE",
            "ProfitMargins", "GrossMargins", "ReturnOnEquity", "RevenueGrowth", "OCF_NI", "FCF_Margin",
            "Rule_of_40", "FCF_Yield_Pct", "NetCash_MC_pct", "Momentum_12_1_Pct", "Quant_Score",
            "Factor_Coverage_Pct", "Signal", "Quality_Label", "DCF_Verdict",
        ] if c in f.columns]
        d = pct_cols(f[show_cols]).sort_values("Quant_Score", ascending=False, na_position="last")

        fmt = {
            "MarketCap_B": st.column_config.NumberColumn("Mkt Cap ($B)", format="%.1f"),
            "Close": st.column_config.NumberColumn("Price ($)", format="%.2f"),
            "ForwardPE": st.column_config.NumberColumn("Fwd P/E", format="%.1f"),
            "TrailingPE": st.column_config.NumberColumn("Trail P/E", format="%.1f"),
            "ProfitMargins": st.column_config.NumberColumn("Net Margin (%)", format="%.1f"),
            "GrossMargins": st.column_config.NumberColumn("Gross Margin (%)", format="%.1f"),
            "ReturnOnEquity": st.column_config.NumberColumn("ROE (%)", format="%.1f"),
            "RevenueGrowth": st.column_config.NumberColumn("Rev Growth (%)", format="%.1f"),
            "OCF_NI": st.column_config.NumberColumn("OCF/NI (x)", format="%.2f"),
            "FCF_Margin": st.column_config.NumberColumn("FCF Margin (%)", format="%.1f"),
            "Rule_of_40": st.column_config.NumberColumn("Rule of 40", format="%.1f"),
            "FCF_Yield_Pct": st.column_config.NumberColumn("FCF Yield (%)", format="%.2f"),
            "NetCash_MC_pct": st.column_config.NumberColumn("Net Cash / MCap (%)", format="%.1f"),
            "Momentum_12_1_Pct": st.column_config.NumberColumn("Mom 12-1 (%)", format="%.1f"),
            "Quant_Score": st.column_config.NumberColumn("Quant Score", format="%.1f"),
            "Factor_Coverage_Pct": st.column_config.NumberColumn("Factor Coverage (%)", format="%.0f"),
        }
        st.dataframe(d, width="stretch", height=540,
                     column_config={k: v for k, v in fmt.items() if k in show_cols},
                     hide_index=True)
        st.download_button(
            "⬇️ Download filtered screener (CSV)",
            data=d.to_csv(index=False).encode("utf-8"),
            file_name=f"nasdaq100_screener_{as_of}.csv",
            mime="text/csv",
        )

# ============================ FACTOR PROFILE =================================
if tab_factor.open:
    with tab_factor:
        st.subheader("7-Pillar Factor Profile")
        tickers = f.sort_values("Quant_Score", ascending=False)["Ticker"].tolist()
        left, right = st.columns([1, 1.35])
        with left:
            tkr = st.selectbox("Select ticker", tickers, key="factor_ticker")
            row = f[f["Ticker"] == tkr].iloc[0]
            vals, labels = [], []
            for col, label, w in PILLARS:
                v = row.get(col)
                vals.append(0.0 if pd.isna(v) else float(v))
                labels.append(label)
            fig = go.Figure(go.Scatterpolar(
                r=vals + vals[:1], theta=labels + labels[:1], fill="toself",
                name=tkr, line_color="#0969DA", fillcolor="rgba(9,105,218,0.18)",
            ))
            fig.update_layout(
                polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
                showlegend=False, margin=dict(l=40, r=40, t=30, b=30), height=420,
            )
            st.plotly_chart(fig, width="stretch")
            qlabel = row.get("Quality_Label", "N/A")
            st.markdown(
                f"**{tkr} — {row['Company']}** · {row['Sector']}  \n"
                f"Quant Score **{row['Quant_Score']:.1f}** (`{row['Signal']}`, rank #{int(row['Rank'])}) · "
                f"Quality `{qlabel}` · DCF `{row.get('DCF_Verdict', 'N/A')}`"
            )
            missing = [label for (col, label, _), v in zip(PILLARS, vals) if pd.isna(row.get(col))]
            if missing:
                st.caption("Factor N/A (re-normalized in composite): " + ", ".join(missing))
        with right:
            st.markdown("**Factor Heatmap — Top 15 by Quant Score**")
            top15 = f.dropna(subset=["Quant_Score"]).nlargest(15, "Quant_Score")
            cols = [c for c, _, _ in PILLARS]
            labels = [l for _, l, _ in PILLARS]
            mat = top15[cols].to_numpy(dtype=float)
            fig = go.Figure(go.Heatmap(
                z=mat, x=labels, y=top15["Ticker"], colorscale="RdYlGn", zmin=0, zmax=100,
                text=np.where(np.isnan(mat), "N/A", np.vectorize(lambda x: f"{x:.0f}")(np.nan_to_num(mat))),
                texttemplate="%{text}", textfont={"size": 10},
                hovertemplate="%{y} · %{x}: %{z:.1f}<extra></extra>",
                colorbar=dict(title="Percentile"),
            ))
            fig.update_layout(height=430, margin=dict(l=10, r=10, t=10, b=10), yaxis=dict(autorange="reversed"))
            st.plotly_chart(fig, width="stretch")

        st.markdown("**Pillar definitions**")
        st.dataframe(pd.DataFrame([
            {"Pillar": l, "Weight": f"{w:.0%}", "Column": f"`{c}`"} for c, l, w in PILLARS
        ]), hide_index=True, width="stretch")

        st.markdown("**All constituents — pillar scores**")
        pcols = ["Ticker", "Company", "Sector", "Quant_Score", "Signal"] + [c for c, _, _ in PILLARS] + ["Factor_Coverage_Pct"]
        pd_disp = f[[c for c in pcols if c in f.columns]].sort_values("Quant_Score", ascending=False, na_position="last")
        st.dataframe(
            pd_disp, width="stretch", height=360, hide_index=True,
            column_config={
                "Quant_Score": st.column_config.NumberColumn("Quant Score", format="%.1f"),
                **{c: st.column_config.NumberColumn(l, format="%.0f") for c, l, _ in PILLARS},
                "Factor_Coverage_Pct": st.column_config.ProgressColumn("Coverage", min_value=0, max_value=100, format="%.0f%%"),
            },
        )

# ============================ EQUITY CHECK ==================================
if tab_quality.open:
    with tab_quality:
        st.subheader("🩺 Quality of Earnings — Equity-Check Diagnostics")
        st.markdown(
            "**Green** = OCF/NI ≥ 1.0x **and** FCF margin ≥ 10% · **Yellow** = OCF/NI ≥ 0.8x · "
            "**Red** = OCF/NI < 0.8x · **Loss-making** = TTM net income ≤ 0 · **N/A** = insufficient data. "
            "Interpretation is separated from facts; peer percentiles are computed across the 101-member universe."
        )
        qc = f["Quality_Label"].value_counts().reindex(QUALITY_ORDER).dropna().reset_index()
        qc.columns = ["Quality_Label", "Count"]
        if len(qc):
            fig = px.bar(qc, x="Quality_Label", y="Count", color="Quality_Label", text="Count",
                         color_discrete_map=QUALITY_COLORS)
            fig.update_traces(textposition="outside")
            fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Constituents", height=300)
            st.plotly_chart(fig, width="stretch")

        qd = f[(f["OCF_NI"].notna()) & (f["FCF_Margin"].notna()) & (f["OCF_NI"] > 0)].copy()
        if len(qd):
            qd["FCF_Margin_Pct"] = qd["FCF_Margin"] * 100
            fig = px.scatter(
                qd, x="OCF_NI", y="FCF_Margin_Pct", color="Quality_Label",
                color_discrete_map=QUALITY_COLORS, hover_name="Ticker",
                hover_data={"Company": True, "OCF_NI": ":.2f", "FCF_Margin_Pct": ":.1f",
                            "Rule_of_40": ":.1f", "Quant_Score": ":.1f", "RedFlags": True},
                labels={"OCF_NI": "Operating Cash Flow / Net Income (log scale)",
                        "FCF_Margin_Pct": "FCF Margin (%)", "Quality_Label": "Quality label"},
                log_x=True,
            )
            fig.add_vline(x=1.0, line_dash="dash", line_color="#57606A")
            fig.add_hline(y=10, line_dash="dash", line_color="#57606A")
            fig.update_layout(height=480)
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("No positive-net-income names with OCF/NI and FCF margin in the current filter.")

        st.markdown("**Quality metrics by constituent**")
        qcols = [c for c in [
            "Ticker", "Company", "Sector", "Quality_Label", "OCF_NI", "FCF_NI", "FCF_Margin",
            "Gross_Margin", "Net_Margin", "Rule_of_40", "CurrentRatio", "DebtToEquity",
            "NetCash_MC_pct", "Pctl_OCF_NI", "Pctl_FCF_Margin", "Pctl_Rule40", "RedFlags",
            "Quant_Score", "Signal",
        ] if c in f.columns]
        qtab = pct_cols(f[qcols]).sort_values("Quant_Score", ascending=False, na_position="last")
        st.dataframe(
            qtab, width="stretch", height=420, hide_index=True,
            column_config={
                "OCF_NI": st.column_config.NumberColumn("OCF/NI (x)", format="%.2f"),
                "FCF_NI": st.column_config.NumberColumn("FCF/NI (x)", format="%.2f"),
                "FCF_Margin": st.column_config.NumberColumn("FCF Margin (%)", format="%.1f"),
                "Gross_Margin": st.column_config.NumberColumn("Gross Margin (%)", format="%.1f"),
                "Net_Margin": st.column_config.NumberColumn("Net Margin (%)", format="%.1f"),
                "Rule_of_40": st.column_config.NumberColumn("Rule of 40", format="%.1f"),
                "CurrentRatio": st.column_config.NumberColumn("Current Ratio (x)", format="%.2f"),
                "DebtToEquity": st.column_config.NumberColumn("Debt/Equity", format="%.1f"),
                "NetCash_MC_pct": st.column_config.NumberColumn("Net Cash / MCap (%)", format="%.1f"),
                "Pctl_OCF_NI": st.column_config.NumberColumn("OCF/NI pctl", format="%.0f"),
                "Pctl_FCF_Margin": st.column_config.NumberColumn("FCF Margin pctl", format="%.0f"),
                "Pctl_Rule40": st.column_config.NumberColumn("Rule40 pctl", format="%.0f"),
                "Quant_Score": st.column_config.NumberColumn("Quant Score", format="%.1f"),
            },
        )
        st.caption("Full per-ticker Equity-Check tearsheets: `docs/tearsheets/` (Top 10) — view them in the **Tearsheets** tab.")

# ============================ DCF VALUATION =================================
if tab_dcf.open:
    with tab_dcf:
        st.subheader("💰 DCF Valuation — Base / Bull / Bear")
        st.markdown(
            "5-year FCF projection fading to terminal growth, discounted at a CAPM WACC. "
            "**USD-only gate:** non-USD financial statements, non-positive/missing FCF or missing core inputs are marked `N/A` "
            "(never forced). Model output — **not a price target**."
        )
        with st.expander("Model assumptions & formulas"):
            st.markdown(
                "- **Equity risk premium:** 4.5% · **Credit spread:** 1.5% · **Tax rate:** 21%\n"
                "- **WACC** = `E/V·(Rf + β·ERP) + D/V·(Rf + spread)·(1 − tax)`; beta = Yahoo beta or fallback `Beta_QQQ`\n"
                "- **Terminal growth:** Base 2.5% · Bull 3.0% · Bear 1.5%\n"
                "- **Initial FCF growth (Y1):** Base = clamp(revenue growth, 0–25%); Bull +10pp (cap 35%); Bear −10pp (floor 0%)\n"
                "- **Scenario WACC:** Bull −0.5pp · Bear +0.5pp (uses unrounded WACC)\n"
                "- **Reverse DCF:** solves Y1 FCF growth that equates DCF value to today's price at Base WACC & terminal g\n"
                "- **Verdict:** Undervalued > +15% vs price · Fair −15%…+15% · Overvalued < −15% · N/A = not computed"
            )
        d = f.dropna(subset=["DCF_Base", "DCF_Bear", "DCF_Bull"]).sort_values("Upside_Base_Pct", ascending=False)
        col1, col2 = st.columns([1.25, 1])
        with col1:
            st.markdown("**Fair value vs current price (computed names)**")
            if len(d):
                dd = d.sort_values("Upside_Base_Pct").copy()
                fig = go.Figure()
                range_x = [
                    value
                    for bear, bull in zip(dd["Upside_Bear_Pct"], dd["Upside_Bull_Pct"])
                    for value in (bear, bull, None)
                ]
                range_y = [value for ticker in dd["Ticker"] for value in (ticker, ticker, None)]
                fig.add_trace(go.Scatter(
                    x=range_x, y=range_y, mode="lines",
                    line=dict(color="#B6BEC7", width=5), showlegend=False, hoverinfo="skip",
                ))
                fig.add_trace(go.Scatter(
                    x=dd["Upside_Bear_Pct"], y=dd["Ticker"], mode="markers", name="Bear",
                    marker=dict(color="#8C959F", size=7),
                    hovertemplate="Bear: %{x:.1f}%<extra></extra>",
                ))
                fig.add_trace(go.Scatter(
                    x=dd["Upside_Bull_Pct"], y=dd["Ticker"], mode="markers", name="Bull",
                    marker=dict(color="#8C959F", size=7),
                    hovertemplate="Bull: %{x:.1f}%<extra></extra>",
                ))
                fig.add_trace(go.Scatter(
                    x=dd["Upside_Base_Pct"], y=dd["Ticker"], mode="markers", name="Base",
                    marker=dict(
                        color=["#1A7F37" if v > 15 else ("#CF222E" if v < -15 else "#BF8700") for v in dd["Upside_Base_Pct"]],
                        size=11, line=dict(color="white", width=1),
                    ),
                    customdata=dd[["DCF_Base", "DCF_Bear", "DCF_Bull", "DCF_Verdict"]],
                    hovertemplate="Base upside: %{x:.1f}%<br>Fair value Base: $%{customdata[0]:.2f}"
                                  "<br>Bear: $%{customdata[1]:.2f} · Bull: $%{customdata[2]:.2f}"
                                  "<br>Verdict: %{customdata[3]}<extra></extra>",
                ))
                fig.add_vline(x=0, line_dash="dash", line_color="#1F2328")
                fig.update_layout(height=max(360, 26 * len(dd) + 90), xaxis_title="Upside / downside vs price (%)",
                                  legend=dict(orientation="h", y=1.02), margin=dict(t=40, b=40))
                st.plotly_chart(fig, width="stretch")
            else:
                st.info("No DCF values computed for the filtered names (all N/A).")
        with col2:
            st.markdown("**Verdict distribution (filtered)**")
            vc = f["DCF_Verdict"].value_counts().reset_index()
            vc.columns = ["Verdict", "Count"]
            fig = px.bar(vc, x="Verdict", y="Count", color="Verdict", text="Count",
                         color_discrete_map={"Undervalued": "#1A7F37", "Fair": "#BF8700",
                                             "Overvalued": "#CF222E", "N/A": "#8C959F"})
            fig.update_traces(textposition="outside")
            fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Constituents", height=330)
            st.plotly_chart(fig, width="stretch")
            if pd.notna(rf):
                st.caption(f"Risk-free rate: {rf:.2f}% (10Y UST, ^TNX) · Data as of {as_of}")

        st.markdown("**Scenario DCF table**")
        dcols = [c for c in [
            "Ticker", "Company", "Sector", "Close", "DCF_Bear", "DCF_Base", "DCF_Bull",
            "Upside_Bear_Pct", "Upside_Base_Pct", "Upside_Bull_Pct", "WACC_Base_Pct",
            "Reverse_DCF_Growth_Pct", "DCF_Verdict", "DCF_Note",
        ] if c in f.columns]
        dtab = f[dcols].sort_values("Upside_Base_Pct", ascending=False, na_position="last")
        st.dataframe(
            dtab, width="stretch", height=420, hide_index=True,
            column_config={
                "Close": st.column_config.NumberColumn("Price ($)", format="%.2f"),
                "DCF_Bear": st.column_config.NumberColumn("Bear ($)", format="%.2f"),
                "DCF_Base": st.column_config.NumberColumn("Base ($)", format="%.2f"),
                "DCF_Bull": st.column_config.NumberColumn("Bull ($)", format="%.2f"),
                "Upside_Bear_Pct": st.column_config.NumberColumn("Bear Upside (%)", format="%.1f"),
                "Upside_Base_Pct": st.column_config.NumberColumn("Base Upside (%)", format="%.1f"),
                "Upside_Bull_Pct": st.column_config.NumberColumn("Bull Upside (%)", format="%.1f"),
                "WACC_Base_Pct": st.column_config.NumberColumn("WACC (%)", format="%.2f"),
                "Reverse_DCF_Growth_Pct": st.column_config.NumberColumn("Reverse DCF Y1 g (%)", format="%.1f"),
            },
        )

# ============================ RISK & MOMENTUM ===============================
if tab_risk.open:
    with tab_risk:
        st.subheader("📉 Risk & Momentum")
        st.caption(
            f"2-year daily price history · Returns are price returns (dividends excluded) · "
            f"Rf = {rf:.2f}% · QQQ 1Y = {qqq:+.2f}% · data as of {as_of}" if pd.notna(rf) else
            "2-year daily price history; risk-free rate unavailable."
        )
        rr = f.dropna(subset=["Return_1Y_Pct", "Volatility_1Y_Pct"])
        if len(rr):
            fig = px.scatter(
                rr, x="Volatility_1Y_Pct", y="Return_1Y_Pct", size="MarketCap_B", color="Sector",
                hover_name="Ticker",
                hover_data={"Company": True, "Return_1Y_Pct": ":.1f", "Volatility_1Y_Pct": ":.1f",
                            "Max_Drawdown_1Y_Pct": ":.1f", "Beta_QQQ": ":.2f", "Sharpe_1Y": ":.2f",
                            "Quant_Score": ":.1f"},
                labels={"Volatility_1Y_Pct": "Annualized Volatility 1Y (%)",
                        "Return_1Y_Pct": "1Y Price Return (%)"},
            )
            fig.add_hline(y=0, line_color="#57606A", line_width=1)
            fig.update_layout(height=480)
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("Not enough history in the filtered universe.")

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Top 10 — 12-1 Momentum**")
            rm = f.dropna(subset=["Momentum_12_1_Pct"]).nlargest(10, "Momentum_12_1_Pct").sort_values("Momentum_12_1_Pct")
            if len(rm):
                fig = px.bar(rm, x="Momentum_12_1_Pct", y="Ticker", orientation="h",
                             text="Momentum_12_1_Pct", color="Momentum_12_1_Pct", color_continuous_scale="Blues")
                fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
                fig.update_layout(coloraxis_showscale=False, xaxis_title="12-1 momentum (%)",
                                  yaxis_title="", height=380, margin=dict(t=20))
                st.plotly_chart(fig, width="stretch")
        with col2:
            st.markdown("**Top 10 — 1Y Sharpe Ratio** (using Rf)")
            rs = f.dropna(subset=["Sharpe_1Y"]).nlargest(10, "Sharpe_1Y").sort_values("Sharpe_1Y")
            if len(rs):
                fig = px.bar(rs, x="Sharpe_1Y", y="Ticker", orientation="h", text="Sharpe_1Y",
                             color="Sharpe_1Y", color_continuous_scale="Greens")
                fig.update_traces(texttemplate="%{text:.2f}", textposition="outside")
                fig.update_layout(coloraxis_showscale=False, xaxis_title="Sharpe ratio (1Y)",
                                  yaxis_title="", height=380, margin=dict(t=20))
                st.plotly_chart(fig, width="stretch")

        rcols = [c for c in [
            "Ticker", "Company", "Sector", "Return_1M_Pct", "Return_3M_Pct", "Return_6M_Pct",
            "Return_1Y_Pct", "Momentum_12_1_Pct", "Volatility_1Y_Pct", "Max_Drawdown_1Y_Pct",
            "Beta_QQQ", "Sharpe_1Y", "Quant_Score", "Signal",
        ] if c in f.columns]
        st.dataframe(
            f[rcols].sort_values("Momentum_12_1_Pct", ascending=False, na_position="last"),
            width="stretch", height=380, hide_index=True,
            column_config={
                "Return_1M_Pct": st.column_config.NumberColumn("1M (%)", format="%.1f"),
                "Return_3M_Pct": st.column_config.NumberColumn("3M (%)", format="%.1f"),
                "Return_6M_Pct": st.column_config.NumberColumn("6M (%)", format="%.1f"),
                "Return_1Y_Pct": st.column_config.NumberColumn("1Y (%)", format="%.1f"),
                "Momentum_12_1_Pct": st.column_config.NumberColumn("12-1 Mom (%)", format="%.1f"),
                "Volatility_1Y_Pct": st.column_config.NumberColumn("Volatility (%)", format="%.1f"),
                "Max_Drawdown_1Y_Pct": st.column_config.NumberColumn("Max DD (%)", format="%.1f"),
                "Beta_QQQ": st.column_config.NumberColumn("Beta vs QQQ", format="%.2f"),
                "Sharpe_1Y": st.column_config.NumberColumn("Sharpe 1Y", format="%.2f"),
                "Quant_Score": st.column_config.NumberColumn("Quant Score", format="%.1f"),
            },
        )

# ============================ TEARSHEETS ====================================
if tab_tear.open:
    with tab_tear:
        st.subheader("🧾 Research Tearsheets")
        st.caption("Generated Markdown tearsheets — every metric shows period, value, reference/delta, source and Fact/Assumption status.")
        kind = st.radio("Report type", ["Equity Check (quality of earnings)", "DCF Valuation"], horizontal=True)
        folder = DOCS / "tearsheets" if kind.startswith("Equity") else DOCS / "valuation"
        avail = sorted(p.stem for p in folder.glob("*.md") if p.stem != "README") if folder.exists() else []
        if not avail:
            st.info(f"No tearsheets found in `{folder}` yet. Run the pipeline scripts first.")
        else:
            tsel = st.selectbox("Ticker", avail)
            content = (folder / f"{tsel}.md").read_text(encoding="utf-8")
            st.markdown("---")
            st.markdown(content)
        idx = folder / "README.md" if folder.exists() else None
        if idx is not None and idx.exists():
            with st.expander("📑 Tearsheet index"):
                st.markdown(idx.read_text(encoding="utf-8"))

# ============================ DATA AUDIT ====================================
if tab_audit.open:
    with tab_audit:
        st.subheader("✅ Automated Data-Quality Report")
        rp = DOCS / "data_quality_report.md"
        if rp.exists():
            st.markdown(rp.read_text(encoding="utf-8"))
        else:
            st.info("`docs/data_quality_report.md` not found. Run `python scripts/validate_data.py`.")

st.markdown("---")
st.caption(
    "Source: Yahoo Finance TTM snapshot via `yfinance`. For research & education only — "
    "not investment advice. Verify against primary filings (10-K/10-Q)."
)
