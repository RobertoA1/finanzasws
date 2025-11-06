from __future__ import annotations

import os
import time
from typing import Dict, List, Optional

import pandas as pd
import streamlit as st

try:
    import finnhub
except Exception:  # pragma: no cover
    finnhub = None

from data.finnhub_client import ETFS


def _get_client() -> Optional["finnhub.Client"]:
    if finnhub is None:
        return None
    key = os.getenv("FINNHUB_API_KEY")
    if not key:
        try:
            key = st.secrets.get("FINNHUB_API_KEY")  # type: ignore
        except Exception:
            return None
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


@st.cache_data(ttl=24*3600)
def fetch_etf_history(years: int = 10) -> Dict[str, Optional[pd.DataFrame]]:
    client = _get_client()
    if client is None:
        return {}
    end = int(time.time())
    start = end - int(years * 365.25 * 24 * 3600)
    history: Dict[str, Optional[pd.DataFrame]] = {}
    for etf in ETFS:
        try:
            # Weekly candles to reduce API weight
            candles = client.stock_candles(symbol=etf.symbol, resolution="W", _from=start, to=end)
            df = candles_to_df(candles)
            if not df.empty:
                # Normalize to start at 100 for comparison
                first_close = df["close"].iloc[0]
                df["normalized"] = 100 * df["close"] / first_close
                history[etf.symbol] = df[["normalized"]]
            else:
                history[etf.symbol] = None
        except Exception:
            history[etf.symbol] = None
    return history


def build_comparison_df(years: int = 10) -> Optional[pd.DataFrame]:
    hist = fetch_etf_history(years=years)
    dfs = []
    for symbol, df in hist.items():
        if df is not None and not df.empty:
            df_renamed = df.rename(columns={"normalized": symbol})
            dfs.append(df_renamed)
    if not dfs:
        return None
    # Merge on index (date)
    from functools import reduce
    merged = reduce(lambda left, right: pd.merge(left, right, left_index=True, right_index=True, how="outer"), dfs)
    # Forward fill missing values
    merged = merged.ffill()
    return merged
