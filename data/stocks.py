from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd
import streamlit as st

from data.finnhub_client import ETFS

try:
    import finnhub
except Exception:  # pragma: no cover
    finnhub = None

try:
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None


@dataclass
class StockInfo:
    symbol: str
    name: str


TOP_STOCKS: List[StockInfo] = [
    StockInfo("AAPL", "Apple Inc."),
    StockInfo("MSFT", "Microsoft Corporation"),
    StockInfo("GOOGL", "Alphabet Inc."),
    StockInfo("AMZN", "Amazon.com, Inc."),
    StockInfo("TSLA", "Tesla, Inc."),
    StockInfo("META", "Meta Platforms, Inc."),
    StockInfo("NVDA", "NVIDIA Corporation"),
    StockInfo("JPM", "JPMorgan Chase & Co."),
    StockInfo("JNJ", "Johnson & Johnson"),
    StockInfo("V", "Visa Inc."),
    StockInfo("PG", "Procter & Gamble Co."),
    StockInfo("KO", "Coca-Cola Co."),
    StockInfo("XOM", "Exxon Mobil Corp."),
    StockInfo("PEP", "PepsiCo Inc."),
    StockInfo("T", "AT&T Inc."),
]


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


@st.cache_data(ttl=24*3600)  # cache daily
def fetch_stock_prices() -> Dict[str, Optional[float]]:
    client = _get_client()
    if client is None:
        return {}
    prices: Dict[str, Optional[float]] = {}
    # ETFs (including bond ETFs)
    etf_symbols = [e.symbol for e in ETFS]
    for sym in etf_symbols:
        try:
            quote = client.quote(sym)
            price = quote.get("pc") if quote.get("pc") is not None else quote.get("c")
            prices[sym] = price
        except Exception:
            prices[sym] = None
    # Stocks
    for stock in TOP_STOCKS:
        try:
            quote = client.quote(stock.symbol)
            price = quote.get("pc") if quote.get("pc") is not None else quote.get("c")
            prices[stock.symbol] = price
        except Exception:
            prices[stock.symbol] = None
    return prices


@st.cache_data(ttl=24*3600)
def fetch_usd_pen_rate() -> Optional[float]:
    # Intentar con Finnhub
    client = _get_client()
    if client:
        try:
            quote = client.forex_rates(base="USD", quote="PEN")
            if quote and quote.get("rate"):
                return quote.get("rate")
        except Exception:
            pass
    # Fallback con yfinance
    if yf:
        try:
            ticker = yf.Ticker("PEN=X")
            data = ticker.history(period="1d")
            if not data.empty:
                return float(data["Close"].iloc[-1])
        except Exception:
            pass
    # Fallback fijo
    return 3.40


def build_stock_dataframe() -> pd.DataFrame:
    prices = fetch_stock_prices()
    rows = []
    # ETFs
    for e in ETFS:
        rows.append({
            "Ticker": e.symbol,
            "Nombre": e.name,
            "Tipo": "ETF",
            "Precio cierre (USD)": prices.get(e.symbol),
        })
    # Stocks
    for stock in TOP_STOCKS:
        rows.append({
            "Ticker": stock.symbol,
            "Nombre": stock.name,
            "Tipo": "Acción",
            "Precio cierre (USD)": prices.get(stock.symbol),
        })
    return pd.DataFrame(rows)
