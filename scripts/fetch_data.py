"""
fetch_data.py — Nasdaq-100 (NDX) Data Pipeline
Author: Muhammad Irham (muhamatirham99-collab)

End-to-end reproducible pipeline:
    1. Loads the 101 Nasdaq-100 constituents from data/nasdaq100_constituents.csv
    2. Pulls latest daily OHLCV prices via yfinance (batch download)
    3. Pulls fundamental + quality-of-earnings fields per ticker in a SINGLE
       yfinance `.info` call (no duplicate requests)
    4. Writes:
         data/nasdaq100_latest.csv            — latest price snapshot (101 tickers)
         data/nasdaq100_all_101_extended.csv  — 33-column fundamentals dataset
         data/nasdaq100_quality_metrics.csv   — cash-flow / balance-sheet raw fields + currency metadata
         data/nasdaq100_top30.csv             — top 30 by market capitalization

Missing values are preserved as NaN (never silently coerced to 0).

Usage:
    python scripts/fetch_data.py
"""

from pathlib import Path
import math
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

# Raw cash-flow / balance-sheet fields used by quant_scoring.py, equity_check.py & dcf_valuation.py.
# Values are kept in Yahoo Finance's native USD units.
QUALITY_FIELDS = [
    "totalRevenue", "netIncomeToCommon", "operatingCashflow", "freeCashflow",
    "ebitda", "grossMargins", "ebitdaMargins", "operatingMargins",
    "debtToEquity", "currentRatio", "quickRatio", "totalCash", "totalDebt",
    "sharesOutstanding", "bookValue", "priceToSalesTrailing12Months",
    "enterpriseValue", "enterpriseToEbitda", "enterpriseToRevenue",
    "earningsQuarterlyGrowth", "trailingEps", "forwardEps",
]


def load_constituents() -> pd.DataFrame:
    path = DATA / "nasdaq100_constituents.csv"
    return pd.read_csv(path)


def _num(value):
    """Return a clean float, or None when the field is missing/invalid."""
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def _scale(value, divisor):
    v = _num(value)
    return v / divisor if v is not None else None


def fetch_prices(tickers: list[str]) -> pd.DataFrame:
    """Latest close + daily change for each ticker (last 5 sessions)."""
    data = yf.download(
        tickers=tickers, period="5d", interval="1d",
        group_by="ticker", auto_adjust=False, threads=True, progress=False,
    )
    rows = []
    for t in tickers:
        try:
            if isinstance(data.columns, pd.MultiIndex):
                df_t = data[t].dropna(subset=["Close"]) if t in data.columns.get_level_values(0) else pd.DataFrame()
            else:
                df_t = data.dropna(subset=["Close"])
            if df_t.empty:
                continue
            last = df_t.iloc[-1]
            prev = df_t.iloc[-2] if len(df_t) > 1 else None
            close = float(last["Close"])
            prev_close = float(prev["Close"]) if prev is not None else None
            chg = ((close - prev_close) / prev_close * 100.0) if prev_close else None
            rows.append({
                "Ticker": t,
                "Date": df_t.index[-1].strftime("%Y-%m-%d"),
                "Open": round(float(last["Open"]), 2),
                "High": round(float(last["High"]), 2),
                "Low": round(float(last["Low"]), 2),
                "Close": round(close, 2),
                "Prev_Close": round(prev_close, 2) if prev_close else None,
                "Change_Pct": round(chg, 2) if chg is not None else None,
                "Volume": int(last["Volume"]) if pd.notna(last["Volume"]) else None,
                "Status": "OK",
            })
        except Exception:
            continue
    return pd.DataFrame(rows)


def fetch_all(tickers: list[str], prices: pd.DataFrame, names: dict):
    """Fetch fundamentals + quality metrics in one pass (one .info call per ticker)."""
    price_map = prices.set_index("Ticker").to_dict("index") if not prices.empty else {}
    ext_rows, quality_rows = [], []
    for i, t in enumerate(tickers, 1):
        try:
            info = yf.Ticker(t).info or {}
        except Exception:
            info = {}
        p = price_map.get(t, {})
        close = p.get("Close")
        if close is None:
            close = _num(info.get("currentPrice")) or _num(info.get("regularMarketPrice"))

        market_cap = _num(info.get("marketCap"))
        shares = _num(info.get("sharesOutstanding"))
        if market_cap is None and close is not None and shares:
            market_cap = close * shares  # derived fallback when Yahoo omits marketCap

        ext_rows.append({
            "Ticker": t,
            "Company": info.get("longName") or names.get(t, t),
            "Sector": info.get("sector") or "N/A",
            "Industry": info.get("industry") or "N/A",
            "MarketCap_B": market_cap / 1e9 if market_cap is not None else None,
            "Close": close,
            "Change_Pct": p.get("Change_Pct"),
            "Volume": p.get("Volume"),
            "TrailingPE": _num(info.get("trailingPE")),
            "ForwardPE": _num(info.get("forwardPE")),
            "PEGratio": _num(info.get("pegRatio")),
            "PriceToBook": _num(info.get("priceToBook")),
            "TrailingEPS": _num(info.get("trailingEps")),
            "ForwardEPS": _num(info.get("forwardEps")),
            "DividendYield": _num(info.get("dividendYield")),
            "PayoutRatio": _num(info.get("payoutRatio")),
            "Beta": _num(info.get("beta")),
            "52WeekHigh": _num(info.get("fiftyTwoWeekHigh")),
            "52WeekLow": _num(info.get("fiftyTwoWeekLow")),
            "50DayAvg": _num(info.get("fiftyDayAverage")),
            "200DayAvg": _num(info.get("twoHundredDayAverage")),
            "RevenueGrowth": _num(info.get("revenueGrowth")),
            "EarningsGrowth": _num(info.get("earningsGrowth")),
            "ProfitMargins": _num(info.get("profitMargins")),
            "OperatingMargins": _num(info.get("operatingMargins")),
            "ReturnOnEquity": _num(info.get("returnOnEquity")),
            "ReturnOnAssets": _num(info.get("returnOnAssets")),
            "TotalCash_M": _scale(info.get("totalCash"), 1e6),
            "TotalDebt_M": _scale(info.get("totalDebt"), 1e6),
            "FreeCashflow_M": _scale(info.get("freeCashflow"), 1e6),
            "TargetMeanPrice": _num(info.get("targetMeanPrice")),
            "RecommendationKey": info.get("recommendationKey"),
            "NumberOfAnalystOpinions": _num(info.get("numberOfAnalystOpinions")),
        })

        qrow = {"Ticker": t}
        for f in QUALITY_FIELDS:
            qrow[f] = _num(info.get(f))
        # Currency metadata prevents mixing USD prices with non-USD financial statements
        qrow["Currency"] = info.get("currency")
        qrow["FinancialCurrency"] = info.get("financialCurrency")
        quality_rows.append(qrow)

        if i % 20 == 0:
            print(f"      {i}/{len(tickers)} tickers fetched...")

    return pd.DataFrame(ext_rows), pd.DataFrame(quality_rows)


def main():
    constituents = load_constituents()
    tickers = constituents["Ticker"].tolist()
    names = dict(zip(constituents["Ticker"], constituents["Company"]))

    print(f"[1/4] Downloading latest prices for {len(tickers)} tickers...")
    prices = fetch_prices(tickers)
    prices.to_csv(DATA / "nasdaq100_latest.csv", index=False, encoding="utf-8")
    print(f"      -> {len(prices)}/{len(tickers)} price snapshots saved to nasdaq100_latest.csv")

    print("[2/4] Pulling fundamentals + quality metrics (single .info pass per ticker)...")
    ext, quality = fetch_all(tickers, prices, names)
    print(f"      -> extended: {len(ext)} rows x {len(ext.columns)} cols | quality: {len(quality)} rows x {len(quality.columns)} cols")

    print("[3/4] Writing CSV datasets...")
    ext.to_csv(DATA / "nasdaq100_all_101_extended.csv", index=False, encoding="utf-8")
    quality.to_csv(DATA / "nasdaq100_quality_metrics.csv", index=False, encoding="utf-8")

    print("[4/4] Building Top 30 by market cap...")
    top30 = ext.sort_values("MarketCap_B", ascending=False).head(30)
    top30.to_csv(DATA / "nasdaq100_top30.csv", index=False, encoding="utf-8")
    print(f"      -> Top 3: {', '.join(top30['Ticker'].head(3))}")

    print("Missing-value coverage (non-null counts):")
    for label, frame in [("extended", ext), ("quality", quality)]:
        miss = frame.isna().sum()
        miss = miss[miss > 0]
        print(f"  {label}: {len(miss)} columns with gaps -> {miss.to_dict()}")
    print("Done.")


if __name__ == "__main__":
    main()
