from __future__ import annotations

import base64
import io
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st


def dataframe_to_base64_chart(df: pd.DataFrame, x_col: str, y_col: str, title: str = "") -> str:
    """Genera una gráfica de líneas a partir de un DataFrame y la devuelve en base64 para PDF."""
    plt.figure(figsize=(10, 5))
    plt.plot(df[x_col], df[y_col], marker='o')
    plt.title(title)
    plt.xlabel(x_col)
    plt.ylabel(y_col)
    plt.grid(True)
    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches="tight")
    plt.close()
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode("utf-8")
    return img_base64


def build_detail_table(df: pd.DataFrame, allocations: dict, annual_rates: dict) -> pd.DataFrame:
    """Construye una tabla detallada año a año con porcentajes, destinos, intereses y balances."""
    rows = []
    for _, row in df.iterrows():
        age = row["age"]
        balance = row["balance"]
        contribution = row.get("contribution", 0)
        interest = row.get("interest", 0)
        # Desglose por activo (proporcional a allocations)
        detail = {"Edad": age, "Balance total": round(balance, 2), "Aporte": round(contribution, 2), "Interés ganado": round(interest, 2)}
        for sym, weight in allocations.items():
            rate = annual_rates.get(sym, 0)
            monto = balance * weight
            rendimiento = monto * rate
            detail[f"{sym} (%)"] = f"{weight*100:.1f}%"
            detail[f"{sym} monto"] = round(monto, 2)
            detail[f"{sym} rendimiento"] = round(rendimiento, 2)
        rows.append(detail)
    return pd.DataFrame(rows)
