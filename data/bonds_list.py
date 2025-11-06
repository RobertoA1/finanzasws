from __future__ import annotations

from dataclasses import dataclass
from typing import List, Dict, Optional

import pandas as pd
import streamlit as st

try:
    import finnhub
except Exception:  # pragma: no cover
    finnhub = None

import os


@dataclass
class BondInfo:
    symbol: str
    name: str
    coupon_rate: float  # TEA as decimal
    years: int
    frequency: str  # e.g., "Anual"


# Sample bonds for demonstration; in real use you could fetch from an API
BONDS: List[BondInfo] = [
    BondInfo("BOND1", "Bonos del Tesoro US 10y", 0.0425, 10, "Anual"),
    BondInfo("BOND2", "Bonos Corporativos AAA 5y", 0.055, 5, "Semestral"),
    BondInfo("BOND3", "Bonos del Tesoro US 30y", 0.038, 30, "Anual"),
    BondInfo("BOND4", "Bonos Corporativos AA 7y", 0.06, 7, "Semestral"),
    BondInfo("BOND5", "Bonos Emergentes 10y", 0.075, 10, "Anual"),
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


@st.cache_data(ttl=24*3600)
def fetch_dividend_status(symbols: List[str]) -> Dict[str, bool]:
    """Usa yield público para determinar si un activo paga dividendos (>0)."""
    from data.dividend_yields import get_dividend_yield
    return {s: get_dividend_yield(s) > 0 for s in symbols}
