"""
dashboard.py — Interactive Nasdaq-100 Quant Screener (Streamlit)
Author: Muhammad Irham (muhamatirham99-collab)

Run locally:
    streamlit run app/dashboard.py
"""

from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

st.set_page_config(page_title="Nasdaq-100 Quant Screener", page_icon="📈", layout="wide")

st.title("📈 Nasdaq-100 Quantitative Screener")
st.caption("101 constituents · Multi-factor scoring · Live fundamentals (Yahoo Finance)")

df = pd.read_csv(DATA / "nasdaq100_all_101_extended.csv")
scores = pd.read_csv(DATA / "quant_scores.csv")
df = df.merge(scores[["Ticker", "Quant_Score", "Signal", "Rank", "FCF_Yield_Pct", "Upside_Pct"]], on="Ticker", how="left")

# ---- Sidebar filters ----
st.sidebar.header("Filters")
sectors = st.sidebar.multiselect("Sector", sorted(df["Sector"].dropna().unique()))
min_cap = st.sidebar.slider("Min Market Cap ($B)", 0, 5000, 0, 50)
min_score = st.sidebar.slider("Min Quant Score", 0, 100, 0, 5)
signals = st.sidebar.multiselect("Signal", ["Strong Buy", "Buy", "Hold", "Underweight", "Avoid"])

f = df.copy()
if sectors:
    f = f[f["Sector"].isin(sectors)]
f = f[f["MarketCap_B"] >= min_cap]
if "Quant_Score" in f and min_score:
    f = f[f["Quant_Score"].fillna(0) >= min_score]
if signals:
    f = f[f["Signal"].isin(signals)]

# ---- KPI cards ----
c1, c2, c3, c4 = st.columns(4)
c1.metric("Constituents shown", len(f))
c2.metric("Total Market Cap", f"${f['MarketCap_B'].sum()/1000:,.2f}T")
c3.metric("Median Forward P/E", f"{f['ForwardPE'].median():.1f}x" if f['ForwardPE'].notna().any() else "N/A")
c4.metric("Avg. Quant Score", f"{f['Quant_Score'].mean():.1f}" if f['Quant_Score'].notna().any() else "N/A")

# ---- Charts ----
col1, col2 = st.columns(2)
with col1:
    st.subheader("Market Cap by Sector")
    sec = f.groupby("Sector")["MarketCap_B"].sum().reset_index().sort_values("MarketCap_B", ascending=False)
    fig = px.pie(sec, names="Sector", values="MarketCap_B", hole=0.45)
    st.plotly_chart(fig, use_container_width=True)

with col2:
    st.subheader("Valuation vs Revenue Growth")
    d = f[(f["ForwardPE"] > 0) & (f["ForwardPE"] < 200) & f["RevenueGrowth"].notna()]
    fig2 = px.scatter(
        d, x="ForwardPE", y="RevenueGrowth", size="MarketCap_B", color="Sector",
        hover_name="Ticker", hover_data={"Company": True, "MarketCap_B": ":.1f"},
        labels={"ForwardPE": "Forward P/E", "RevenueGrowth": "Revenue Growth"},
    )
    fig2.update_yaxes(tickformat=".0%")
    st.plotly_chart(fig2, use_container_width=True)

st.subheader("Top 20 by Composite Quant Score")
top = f.dropna(subset=["Quant_Score"]).sort_values("Quant_Score", ascending=False).head(20)
fig3 = px.bar(
    top.sort_values("Quant_Score"), x="Quant_Score", y="Ticker", color="Signal",
    hover_data={"Company": True, "ForwardPE": True, "ProfitMargins": True, "ReturnOnEquity": True},
    orientation="h", text="Quant_Score",
    color_discrete_map={"Strong Buy": "#1A7F37", "Buy": "#3FB950", "Hold": "#BF8700", "Underweight": "#F0883E", "Avoid": "#CF222E"},
)
fig3.update_traces(texttemplate="%{text:.1f}", textposition="outside")
st.plotly_chart(fig3, use_container_width=True)

st.subheader("Full Screener Table")
show_cols = ["Ticker", "Company", "Sector", "MarketCap_B", "Close", "ForwardPE",
             "TrailingPE", "ProfitMargins", "ReturnOnEquity", "RevenueGrowth",
             "DividendYield", "FreeCashflow_M", "Quant_Score", "Signal"]
st.dataframe(
    f[show_cols].sort_values("Quant_Score", ascending=False),
    use_container_width=True, height=520,
    column_config={
        "MarketCap_B": st.column_config.NumberColumn("Mkt Cap ($B)", format="%.1f"),
        "Close": st.column_config.NumberColumn("Price ($)", format="%.2f"),
        "ForwardPE": st.column_config.NumberColumn("Fwd P/E", format="%.1f"),
        "TrailingPE": st.column_config.NumberColumn("Trail P/E", format="%.1f"),
        "ProfitMargins": st.column_config.NumberColumn("Net Margin", format="%.1%%"),
        "ReturnOnEquity": st.column_config.NumberColumn("ROE", format="%.1%%"),
        "RevenueGrowth": st.column_config.NumberColumn("Rev Growth", format="%.1%%"),
        "DividendYield": st.column_config.NumberColumn("Div Yield", format="%.2f%%"),
        "FreeCashflow_M": st.column_config.NumberColumn("FCF ($M)", format="%.0f"),
        "Quant_Score": st.column_config.NumberColumn("Score", format="%.1f"),
    },
)
