from __future__ import annotations

from typing import Dict

# Rendimientos de dividendos anuales aproximados (yield) para acciones y ETFs
# Fuente: promedios públicos (Yahoo Finance, Morningstar, etc.) a 2024
# Se usará como boost adicional al rendimiento anual si el usuario habilita dividendos
DIVIDEND_YIELDS: Dict[str, float] = {
    # Acciones con dividendos
    "PG": 0.024,      # Procter & Gamble ~2.4%
    "KO": 0.030,      # Coca-Cola ~3.0%
    "JNJ": 0.029,     # Johnson & Johnson ~2.9%
    "PEP": 0.028,     # PepsiCo ~2.8%
    "XOM": 0.038,     # Exxon Mobil ~3.8%
    "T": 0.064,       # AT&T ~6.4%
    "VZ": 0.067,      # Verizon ~6.7%
    "WMT": 0.013,     # Walmart ~1.3%
    "MCD": 0.022,     # McDonald's ~2.2%
    "HD": 0.023,      # Home Depot ~2.3%
    "AAPL": 0.0045,   # Apple ~0.45%
    "MSFT": 0.0075,   # Microsoft ~0.75%
    "INTC": 0.052,    # Intel ~5.2%
    "CSCO": 0.031,    # Cisco ~3.1%
    "IBM": 0.037,     # IBM ~3.7%
    "TXN": 0.023,     # Texas Instruments ~2.3%
    "QCOM": 0.022,    # Qualcomm ~2.2%
    "AMGN": 0.030,    # Amgen ~3.0%
    "GILD": 0.038,    # Gilead ~3.8%
    "BIIB": 0.0,      # Biogen (sin dividendos recientes)
    # ETFs (rendimiento por dividendos)
    "BND": 0.030,     # Vanguard Total Bond ~3.0%
    "SHY": 0.025,     # iShares 1-3 Year Treasury ~2.5%
    "VOO": 0.014,     # Vanguard S&P 500 ~1.4%
    "VTI": 0.014,     # Vanguard Total Stock Market ~1.4%
    "QQQ": 0.0065,    # Invesco QQQ ~0.65%
    "ARKK": 0.0,      # ARK Innovation (sin dividendos)
    # Acciones growth sin dividendos o muy bajos
    "GOOGL": 0.0,
    "AMZN": 0.0,
    "TSLA": 0.0,
    "META": 0.0,
    "NVDA": 0.002,
    "JPM": 0.022,
    "V": 0.0075,
}


def get_dividend_yield(symbol: str) -> float:
    """Retorna el yield anual de dividendos para un símbolo. Si no existe, 0."""
    return DIVIDEND_YIELDS.get(symbol.upper(), 0.0)
