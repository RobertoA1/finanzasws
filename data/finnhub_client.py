from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd

try:
    import finnhub
except Exception:  # pragma: no cover
    finnhub = None


@dataclass
class ETFInfo:
    symbol: str
    name: str
    risk: str  # "bajo" | "medio" | "alto"


ETFS: List[ETFInfo] = [
    ETFInfo("BND", "Vanguard Total Bond Market ETF", "bajo"),
    ETFInfo("SHY", "iShares 1-3 Year Treasury Bond ETF", "bajo"),
    ETFInfo("VOO", "Vanguard S&P 500 ETF", "medio"),
    ETFInfo("VTI", "Vanguard Total Stock Market ETF", "medio"),
    ETFInfo("QQQ", "Invesco QQQ Trust", "alto"),
    ETFInfo("ARKK", "ARK Innovation ETF", "alto"),
]


def _get_api_key() -> Optional[str]:
    # Streamlit users can set st.secrets; fall back to env var
    key = os.getenv("FINNHUB_API_KEY")
    if key:
        return key
    try:
        import streamlit as st  # type: ignore

        return st.secrets.get("FINNHUB_API_KEY")  # type: ignore
    except Exception:
        return None


def _get_client() -> Optional["finnhub.Client"]:
    if finnhub is None:
        return None
    key = _get_api_key()
    if not key:
        return None
    try:
        return finnhub.Client(api_key=key)
    except Exception:
        return None


def candles_to_df(candles: dict) -> pd.DataFrame:
    if not candles or "t" not in candles or len(candles.get("t", [])) == 0:
        return pd.DataFrame()
    df = pd.DataFrame({
        "time": candles["t"],
        "open": candles["o"],
        "high": candles["h"],
        "low": candles["l"],
        "close": candles["c"],
        "volume": candles["v"],
    })
    df["date"] = pd.to_datetime(df["time"], unit="s")
    return df.set_index("date").sort_index()


def get_cagr_for_ticker(ticker: str, years: int = 5) -> Optional[float]:
    client = _get_client()
    if client is None:
        return None
    end = int(time.time())
    start = end - int(years * 365.25 * 24 * 3600)
    try:
        # Weekly candles reduce API weight and are adequate for CAGR
        candles = client.stock_candles(symbol=ticker, resolution="W", _from=start, to=end)
        df = candles_to_df(candles)
        if df.empty:
            return None
        start_price = df["close"].iloc[0]
        end_price = df["close"].iloc[-1]
        years_elapsed = max(1/52, (df.index[-1] - df.index[0]).days / 365.25)
        if start_price <= 0 or end_price <= 0:
            return None
        return (end_price / start_price) ** (1 / years_elapsed) - 1
    except Exception:
        return None


def fetch_etf_cagrs(years: int = 5) -> Dict[str, Optional[float]]:
    results: Dict[str, Optional[float]] = {}
    for etf in ETFS:
        results[etf.symbol] = get_cagr_for_ticker(etf.symbol, years=years)
    return results
