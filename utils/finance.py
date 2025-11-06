from __future__ import annotations

from typing import Literal


def freq_to_periods(freq: Literal[
    "Mensual",
    "Bimestral",
    "Trimestral",
    "Cuatrimestral",
    "Semestral",
    "Anual",
    "mensual",
    "trimestral",
    "semestral",
    "anual",
]):
    mapping = {
        "Mensual": 12,
        "mensual": 12,
        "Bimestral": 6,
        "Trimestral": 4,
        "trimestral": 4,
        "Cuatrimestral": 3,
        "Semestral": 2,
        "semestral": 2,
        "Anual": 1,
        "anual": 1,
    }
    return mapping.get(freq, 12)


def contribution_frequency_to_periods(freq: Literal["Mensual", "Trimestral", "Semestral", "Anual"]):
    mapping = {
        "Mensual": 12,
        "Trimestral": 4,
        "Semestral": 2,
        "Anual": 1,
    }
    return mapping.get(freq, 12)


def effective_rate_per_period(annual_rate: float, periods_per_year: int) -> float:
    # annual_rate is TEA (e.g., 0.08 for 8%)
    return (1 + annual_rate) ** (1 / max(1, periods_per_year)) - 1


def cagr(start_value: float, end_value: float, years: float) -> float:
    if start_value <= 0 or end_value <= 0 or years <= 0:
        return 0.0
    return (end_value / start_value) ** (1 / years) - 1
