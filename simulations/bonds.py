from __future__ import annotations

from dataclasses import dataclass
from typing import List

import pandas as pd

from utils.finance import freq_to_periods, effective_rate_per_period


@dataclass
class BondInput:
    face: float
    coupon_rate_annual: float  # TEA as decimal
    pay_freq_label: str  # Mensual, Bimestral, ...
    years: int
    expected_return_annual: float  # TEA as decimal


def generate_bond_schedule(inp: BondInput) -> pd.DataFrame:
    periods_per_year = freq_to_periods(inp.pay_freq_label)
    n = periods_per_year * inp.years
    r_coupon = effective_rate_per_period(inp.coupon_rate_annual, periods_per_year)
    r_reinvest = effective_rate_per_period(inp.expected_return_annual, periods_per_year)

    cash = []
    balance = 0.0
    for p in range(1, n + 1):
        coupon = inp.face * r_coupon
        balance = (balance + coupon) * (1 + r_reinvest)
        year = p / periods_per_year
        cash.append({"period": p, "year": year, "coupon": coupon, "reinvested_balance": balance})

    maturity_value = inp.face + balance
    df = pd.DataFrame(cash)
    df_yearly = df.groupby(df["year"].apply(int)).tail(1).copy()
    df_yearly.rename(columns={"year": "years"}, inplace=True)
    df_yearly["maturity_estimate"] = maturity_value
    return df_yearly[["years", "reinvested_balance", "maturity_estimate"]]


def bond_present_value(
    face: float,
    coupon_rate_annual: float,
    pay_freq_label: str,
    years: int,
    expected_return_annual: float,
) -> pd.DataFrame:
    periods_per_year = freq_to_periods(pay_freq_label)
    n = periods_per_year * years
    r_period = effective_rate_per_period(expected_return_annual, periods_per_year)
    coupon = face * effective_rate_per_period(coupon_rate_annual, periods_per_year)

    rows = []
    pv_sum = 0.0
    for p in range(1, n + 1):
        cf = coupon
        if p == n:
            cf += face
        pv = cf / ((1 + r_period) ** p)
        pv_sum += pv
        rows.append({
            "periodo": p,
            "flujo": cf,
            "factor_descuento": (1 + r_period) ** p,
            "valor_presente": pv,
        })
    df = pd.DataFrame(rows)
    df["valor_presente_acumulado"] = df["valor_presente"].cumsum()
    df["valor_presente_total"] = pv_sum
    return df
