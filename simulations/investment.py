from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from utils.finance import effective_rate_per_period, contribution_frequency_to_periods


@dataclass
class TaxOption:
    name: str
    rate: float  # as decimal applied to gains each period


TAX_OPTIONS: List[TaxOption] = [
    TaxOption("5% bolsa local", 0.05),
    TaxOption("29.5% fuente extranjera", 0.295),
]


def fv_lump_sum(pv: float, annual_rate: float, years: float) -> float:
    return pv * (1 + annual_rate) ** years


def fv_annuity(pmt: float, rate_per_period: float, periods: int, due: bool = False) -> float:
    if rate_per_period == 0 or periods <= 0:
        return pmt * periods
    fv = pmt * (((1 + rate_per_period) ** periods - 1) / rate_per_period)
    if due:
        fv *= (1 + rate_per_period)
    return fv


def simulate_portfolio(
    current_age: int,
    initial: float,
    contribution: float,
    contribution_freq_label: str,
    years: int,
    annual_rate: float,
    tax_rate: float = 0.0,
    begin_contrib: bool = False,
) -> pd.DataFrame:
    periods_per_year = contribution_frequency_to_periods(contribution_freq_label)
    r_period = effective_rate_per_period(annual_rate, periods_per_year)
    tax_per_period = tax_rate

    n_periods = int(years * periods_per_year)
    balance = initial

    rows = []
    for p in range(1, n_periods + 1):
        start_balance = balance
        if begin_contrib:
            balance += contribution
        # growth
        gain = balance * r_period
        tax = max(0.0, gain) * tax_per_period
        balance += (gain - tax)
        if not begin_contrib:
            balance += contribution
        year = p / periods_per_year
        rows.append({
            "period": p,
            "year": year,
            "balance": balance,
            "contributed": initial + contribution * p,
            "interest": (balance - start_balance - (contribution if not begin_contrib else 0)),
        })

    df = pd.DataFrame(rows)
    # yearly sample for charting
    df_yearly = df.groupby(df["year"].round(6).apply(np.floor)).tail(1).copy()
    df_yearly.rename(columns={"year": "years"}, inplace=True)
    df_yearly["age"] = current_age + df_yearly["years"].astype(int)
    return df_yearly[["age", "years", "balance", "contributed", "interest"]]


def simulate_portfolio_detail(
    current_age: int,
    initial: float,
    contribution: float,
    contribution_freq_label: str,
    years: int,
    annual_rate: float,
    tax_rate: float = 0.0,
    begin_contrib: bool = False,
) -> pd.DataFrame:
    periods_per_year = contribution_frequency_to_periods(contribution_freq_label)
    r_period = effective_rate_per_period(annual_rate, periods_per_year)
    tax_per_period = tax_rate

    n_periods = int(years * periods_per_year)
    balance = initial

    rows = []
    for p in range(1, n_periods + 1):
        start_balance = balance
        if begin_contrib:
            balance += contribution
        # growth
        gain = balance * r_period
        tax = max(0.0, gain) * tax_per_period
        balance += (gain - tax)
        if not begin_contrib:
            balance += contribution
        rows.append({
            "periodo": p,
            "saldo_inicial": start_balance,
            "aporte": contribution,
            "interes_ganado": gain,
            "impuesto": tax,
            "saldo_final": balance,
        })
    df = pd.DataFrame(rows)
    df["edad"] = current_age + (df["periodo"] / periods_per_year).apply(np.floor)
    return df


def blended_rate(allocations: Dict[str, float], annual_rates: Dict[str, float]) -> float:
    total_w = sum(allocations.values()) or 1.0
    r = 0.0
    for s, w in allocations.items():
        r += w / total_w * annual_rates.get(s, 0.0)
    return r


def simulate_diversified(
    current_age: int,
    initial: float,
    contribution: float,
    contribution_freq_label: str,
    years: int,
    allocations: Dict[str, float],
    annual_rates: Dict[str, float],
    tax_rate: float,
) -> pd.DataFrame:
    r = blended_rate(allocations, annual_rates)
    return simulate_portfolio(
        current_age=current_age,
        initial=initial,
        contribution=contribution,
        contribution_freq_label=contribution_freq_label,
        years=years,
        annual_rate=r,
        tax_rate=tax_rate,
    )


def simulate_diversified_detail(
    current_age: int,
    initial: float,
    contribution: float,
    contribution_freq_label: str,
    years: int,
    allocations: Dict[str, float],
    annual_rates: Dict[str, float],
    tax_rate: float,
) -> pd.DataFrame:
    r = blended_rate(allocations, annual_rates)
    return simulate_portfolio_detail(
        current_age=current_age,
        initial=initial,
        contribution=contribution,
        contribution_freq_label=contribution_freq_label,
        years=years,
        annual_rate=r,
        tax_rate=tax_rate,
    )


def retirement_projection(
    final_balance: float,
    mode: str,  # "retiro_unico" | "pension_mensual"
    retirement_annual_rate: float,
    years_horizon: int = 30,
    tax_on_gains: float = 0.0,
    initial_principal: float = 0.0,
) -> dict:
    """
    Returns dict with keys:
    - capital_bruto
    - ganancia
    - impuesto
    - capital_neto
    - pension_mensual (if mode == pension_mensual)
    """
    capital_bruto = final_balance
    ganancia = max(0.0, final_balance - initial_principal)
    impuesto = ganancia * tax_on_gains
    capital_neto = capital_bruto - impuesto
    if mode == "retiro_unico":
        return {
            "capital_bruto": capital_bruto,
            "ganancia": ganancia,
            "impuesto": impuesto,
            "capital_neto": capital_neto,
        }
    elif mode == "pension_mensual":
        r_month = effective_rate_per_period(retirement_annual_rate, 12)
        n_months = years_horizon * 12
        if r_month == 0:
            pension = capital_neto / n_months
        else:
            pension = capital_neto * r_month / (1 - (1 + r_month) ** -n_months)
        return {
            "capital_bruto": capital_bruto,
            "ganancia": ganancia,
            "impuesto": impuesto,
            "capital_neto": capital_neto,
            "pension_mensual": pension,
        }
    else:
        raise ValueError("mode must be 'retiro_unico' or 'pension_mensual'")
