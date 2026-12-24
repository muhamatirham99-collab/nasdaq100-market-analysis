"""
fetch_data.py — Nasdaq-100 (NDX) Data Pipeline
Author: Muhammad Irham (muhamatirham99-collab)

End-to-end reproducible pipeline:
    1. Loads the 101 Nasdaq-100 constituents from data/nasdaq100_constituents.csv
    2. Pulls latest daily OHLCV prices via yfinance (batch download)
    3. Pulls fundamental metrics per ticker (valuation, margins, ROE, FCF, analyst targets)
    4. Writes:
         data/nasdaq100_latest.csv            — latest price snapshot (101 tickers)
         data/nasdaq100_all_101_extended.csv  — full 33-column fundamentals dataset
         data/nasdaq100_top30.csv             — top 30 by market capitalization

Usage:
    python scripts/fetch_data.py
"""

from pathlib import Path
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def load_constituents() -> pd.DataFrame:
    path = DATA / "nasdaq100_constituents.csv"
    return pd.read_csv(path)


def fetch_prices(tickers: list[str]) -> pd.DataFrame:
    """Latest close + daily change for each ticker (last 5 sessions)."""
    data = yf.download(
        tickers=tickers, period="5d", interval="1d",
        group_by="ticker", auto_adjust=False, threads=True, progress=False,
    )
    rows = []
    for t in tickers:
        try:
            df_t = data[t].dropna(subset=["Close"]) if isinstance(data.columns, pd.MultiIndex) else data.dropna(subset=["Close"])
            if df_t.empty:
                continue
            last, prev = df_t.iloc[-1], df_t.iloc[-2] if len(df_t) > 1 else None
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
                "Volume": int(last["Volume"]),
                "Status": "OK",
            })
        except Exception:
            continue
    return pd.DataFrame(rows)


def fetch_fundamentals(tickers: list[str], prices: pd.DataFrame, names: dict) -> pd.DataFrame:
    rows = []
    price_map = prices.set_index("Ticker").to_dict("index")
    for t in tickers:
        try:
            info = yf.Ticker(t).info
        except Exception:
            info = {}
        p = price_map.get(t, {})
        rows.append({
            "Ticker": t,
            "Company": info.get("longName") or names.get(t, t),
            "Sector": info.get("sector", "N/A"),
            "Industry": info.get("industry", "N/A"),
            "MarketCap_B": (info.get("marketCap") or 0) / 1e9,
            "Close": p.get("Close"),
            "Change_Pct": p.get("Change_Pct"),
            "Volume": p.get("Volume"),
            "TrailingPE": info.get("trailingPE"),
            "ForwardPE": info.get("forwardPE"),
            "PEGratio": info.get("pegRatio"),
            "PriceToBook": info.get("priceToBook"),
            "TrailingEPS": info.get("trailingEps"),
            "ForwardEPS": info.get("forwardEps"),
            "DividendYield": info.get("dividendYield"),
            "PayoutRatio": info.get("payoutRatio"),
            "Beta": info.get("beta"),
            "52WeekHigh": info.get("fiftyTwoWeekHigh"),
            "52WeekLow": info.get("fiftyTwoWeekLow"),
            "50DayAvg": info.get("fiftyDayAverage"),
            "200DayAvg": info.get("twoHundredDayAverage"),
            "RevenueGrowth": info.get("revenueGrowth"),
            "EarningsGrowth": info.get("earningsGrowth"),
            "ProfitMargins": info.get("profitMargins"),
            "OperatingMargins": info.get("operatingMargins"),
            "ReturnOnEquity": info.get("returnOnEquity"),
            "ReturnOnAssets": info.get("returnOnAssets"),
            "TotalCash_M": (info.get("totalCash") or 0) / 1e6,
            "TotalDebt_M": (info.get("totalDebt") or 0) / 1e6,
            "FreeCashflow_M": (info.get("freeCashflow") or 0) / 1e6,
            "TargetMeanPrice": info.get("targetMeanPrice"),
            "RecommendationKey": info.get("recommendationKey"),
            "NumberOfAnalystOpinions": info.get("numberOfAnalystOpinions"),
        })
    return pd.DataFrame(rows)


def main():
    constituents = load_constituents()
    tickers = constituents["Ticker"].tolist()
    names = dict(zip(constituents["Ticker"], constituents["Company"]))
    print(f"[1/3] Downloading daily prices for {len(tickers)} tickers...")
    prices = fetch_prices(tickers)
    prices.to_csv(DATA / "nasdaq100_latest.csv", index=False)
    print(f"      -> {len(prices)} tickers saved to nasdaq100_latest.csv")

    print("[2/3] Pulling fundamentals (yfinance .info) — this takes ~1-2 minutes...")
    ext = fetch_fundamentals(tickers, prices, names)
    ext.to_csv(DATA / "nasdaq100_all_101_extended.csv", index=False)
    print(f"      -> {len(ext)} rows x {len(ext.columns)} columns saved")

    print("[3/3] Building Top 30 by market cap...")
    top30 = ext.sort_values("MarketCap_B", ascending=False).head(30)
    top30.to_csv(DATA / "nasdaq100_top30.csv", index=False)
    print(f"      -> Top 3: {', '.join(top30['Ticker'].head(3))}")
    print("Done.")


if __name__ == "__main__":
    main()
