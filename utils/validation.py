from __future__ import annotations

from typing import Dict, List, Tuple
import streamlit as st

from data.stocks import fetch_stock_prices
from data.dividend_yields import get_dividend_yield


def validate_whole_shares(
    allocations: Dict[str, float],
    total_amount_usd: float,
    prices: Dict[str, float],
) -> Tuple[bool, str]:
    """
    Valida que para cada acción/ETF se puedan comprar acciones enteras según el porcentaje y el monto.
    Redondea al número entero más cercano comprable.
    Retorna (es_válido, mensaje_error).
    """
    errores = []
    for symbol, weight in allocations.items():
        if weight <= 0:
            continue
        price = prices.get(symbol)
        if price is None or price <= 0:
            errores.append(f"No se pudo obtener el precio de {symbol}.")
            continue
        assigned_amount = total_amount_usd * weight
        shares = round(assigned_amount / price)  # número entero más cercano
        if shares == 0:
            errores.append(f"Con el monto asignado a {symbol} (${assigned_amount:.2f}) no se puede comprar ni 1 acción a ${price:.2f}. Aumenta el monto o el porcentaje.")
        else:
            cost = shares * price
            if cost > assigned_amount * 1.01:  # tolerancia 1%
                errores.append(f"Redondeo: para {symbol} se comprarían {shares} acciones (${cost:.2f}) pero solo se asignaron ${assigned_amount:.2f}.")
    if errores:
        return False, "\n".join(errores)
    else:
        return True, ""


def simulate_whole_shares(
    allocations: Dict[str, float],
    total_amount_usd: float,
    prices: Dict[str, float],
) -> Dict[str, int]:
    """Retorna el número entero de acciones/ETFs a comprar por activo."""
    shares = {}
    for symbol, weight in allocations.items():
        if weight <= 0:
            shares[symbol] = 0
            continue
        price = prices.get(symbol)
        if price and price > 0:
            assigned = total_amount_usd * weight
            shares[symbol] = round(assigned / price)
        else:
            shares[symbol] = 0
    return shares
