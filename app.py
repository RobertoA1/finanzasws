from __future__ import annotations

import os
from typing import Dict

import numpy as np
import pandas as pd
import streamlit as st

from data.finnhub_client import ETFS, fetch_etf_cagrs
from data.stocks import TOP_STOCKS, fetch_stock_prices, fetch_usd_pen_rate, build_stock_dataframe
from data.etf_history import fetch_etf_history, build_comparison_df
from data.bonds_list import BONDS, fetch_dividend_status
from data.dividend_yields import get_dividend_yield
from simulations.investment import TAX_OPTIONS, simulate_portfolio, simulate_diversified, simulate_portfolio_detail, simulate_diversified_detail, retirement_projection
from simulations.bonds import BondInput, generate_bond_schedule, bond_present_value
from utils.ui import tooltip, input_with_tooltip
from utils.pdf_export import build_pdf_report
from utils.validation import validate_whole_shares, simulate_whole_shares
from utils.chart_utils import dataframe_to_base64_chart, build_detail_table
from datetime import datetime

st.set_page_config(page_title="Simulador de Jubilación e Inversión", layout="wide")

# --- Session data ---
if "user" not in st.session_state:
    st.session_state.user = {"name": None, "age": None}

with st.sidebar:
    st.title("Panel")
    st.markdown("---")
    name = st.text_input("Nombre", value=st.session_state.user.get("name") or "")
    age = st.number_input("Edad actual", min_value=16, max_value=100, value=int(st.session_state.user.get("age") or 30))
    if st.button("Guardar datos"):
        st.session_state.user = {"name": name.strip(), "age": int(age)}
        st.success("Datos guardados en sesión.")
    if st.button("Reiniciar sesión"):
        st.session_state.clear()
        st.rerun()
    st.markdown("---")

    page = st.radio(
        "Navegación",
        options=[
            "Inicio",
            "Fondos indexados",
            "Bonos",
            "Crecimiento de capital",
            "Diversificación",
            "Proyección de jubilación",
        ],
        index=0,
    )

# Info bar top
col1, col2, col3 = st.columns(3)
with col1:
    st.metric("Usuario", st.session_state.user.get("name") or "—")
with col2:
    st.metric("Edad", st.session_state.user.get("age") or "—")
with col3:
    st.metric("API Finnhub", "OK" if os.getenv("FINNHUB_API_KEY") or (hasattr(st, "secrets") and "FINNHUB_API_KEY" in st.secrets) else "No configurada")

st.markdown("---")

# Helper
risk_map = {e.symbol: e.risk for e in ETFS}
label_map = {e.symbol: f"{e.symbol} • {e.name} ({e.risk})" for e in ETFS}

# Fetch ETF CAGRs lazily
@st.cache_data(ttl=3600)
def load_cagrs(years: int = 5):
    return fetch_etf_cagrs(years=years)


if page == "Inicio":
    st.header("Bienvenido")
    st.write("Completa tu nombre y edad en el panel izquierdo. Usa las secciones para simular escenarios.")
    cagrs = load_cagrs()
    df = pd.DataFrame({"ETF": list(cagrs.keys()), "CAGR_5a": [None if v is None else round(100*v,2) for v in cagrs.values()]})
    st.subheader("Rentabilidad histórica (CAGR 5 años)")
    st.dataframe(df, use_container_width=True)

elif page == "Fondos indexados":
    st.header("Simulación de fondos indexados")

    user_age = st.session_state.user.get("age") or 30

    # Historical comparison
    st.subheader("Comportamiento histórico de ETFs")
    years_hist = st.slider("Años de historial a mostrar", min_value=1, max_value=15, value=10, step=1)
    if st.button("Cargar historial y graficar"):
        comp_df = build_comparison_df(years=years_hist)
        if comp_df is not None and not comp_df.empty:
            st.line_chart(comp_df, height=350)
            st.dataframe(comp_df.round(2).astype(str), use_container_width=True)
        else:
            st.error("No se pudo obtener el historial. Verifica tu API key de Finnhub.")

    st.markdown("---")
    st.subheader("Simular cartera con ETFs seleccionados")

    # ETF selector
    etf_options = [f"{e.symbol} – {e.name} ({e.risk})" for e in ETFS]
    selected_etf_labels = st.multiselect(
        "Selecciona ETFs para tu cartera",
        options=etf_options,
        default=[etf_options[0]],
        help="Elige uno o varios ETFs. Luego asigna porcentajes."
    )
    selected_symbols = [label.split(" – ")[0] for label in selected_etf_labels]

    if selected_symbols:
        st.write("**Asigna porcentajes a los ETFs seleccionados (total flexible)**")
        cols = st.columns(3)
        etf_allocations = {}
        for i, sym in enumerate(selected_symbols):
            with cols[i % 3]:
                pct = st.number_input(f"% {sym}", min_value=0.0, max_value=100.0, value=100.0/len(selected_symbols), step=5.0) / 100.0
                etf_allocations[sym] = pct

    # Inputs
    colA, colB, colC = st.columns(3)
    with colA:
        initial = input_with_tooltip("Monto inicial (USD)", "fund_initial", "Capital inicial que depositas hoy.", min_value=0.0, value=1000.0, step=100.0)
        contribution = input_with_tooltip("Aporte periódico (USD)", "fund_contrib", "Aportes adicionales que harás periódicamente.", min_value=0.0, value=200.0, step=50.0)
    with colB:
        freq = st.selectbox("Frecuencia de aportes", ["Mensual", "Trimestral", "Semestral", "Anual"], index=0, help="Cada cuánto aportas dinero.")
        years = input_with_tooltip("Plazo (años)", "fund_years", "Número de años que mantendrás la inversión.", min_value=1, max_value=60, value=30, step=1)
    with colC:
        tea = input_with_tooltip("TEA (%)", "fund_tea", "Tasa Efectiva Anual esperada.", min_value=0.0, max_value=50.0, value=8.0, step=0.5)
        tax_label = st.selectbox("Tipo de impuesto", [t.name for t in TAX_OPTIONS], index=0, help="Impuesto sobre ganancias.")
    tax = next(t.rate for t in TAX_OPTIONS if t.name == tax_label)

    if st.button("Simular cartera ETF"):
        if not selected_symbols:
            st.error("Selecciona al menos un ETF.")
        else:
            # Use historical CAGR if available, otherwise default
            cagrs = load_cagrs()
            defaults = {"BND": 0.03, "SHY": 0.025, "VOO": 0.08, "VTI": 0.08, "QQQ": 0.11, "ARKK": 0.15}
            annual_rates = {k: (cagrs.get(k) if cagrs.get(k) is not None else defaults.get(k, 0.06)) for k in selected_symbols}
            df_portfolio = simulate_diversified(
                current_age=user_age,
                initial=initial,
                contribution=contribution,
                contribution_freq_label=freq,
                years=int(years),
                allocations=etf_allocations,
                annual_rates=annual_rates,
                tax_rate=tax,
            )
            st.line_chart(df_portfolio.set_index("age")["balance"], height=320)
            st.dataframe(df_portfolio.round(2).astype(str), use_container_width=True)

            # Compare portfolio vs individual ETFs
            st.subheader("Cartera vs ETFs individuales (rendimiento simulado)")
            # Simulate each ETF individually with same inputs
            comp_dfs = {"Cartera": df_portfolio.set_index("age")["balance"]}
            for sym in selected_symbols:
                df_sym = simulate_portfolio(
                    current_age=user_age,
                    initial=initial,
                    contribution=contribution,
                    contribution_freq_label=freq,
                    years=int(years),
                    annual_rate=annual_rates[sym],
                    tax_rate=tax,
                )
                comp_dfs[sym] = df_sym.set_index("age")["balance"]
            comp_df = pd.DataFrame(comp_dfs)
            st.line_chart(comp_df, height=350)
            st.dataframe(comp_df.round(2).astype(str), use_container_width=True)

    st.subheader("ETFs disponibles y CAGR 5 años")
    cagrs = load_cagrs()
    table = []
    for e in ETFS:
        table.append({
            "Ticker": e.symbol,
            "Nombre": e.name,
            "Riesgo": e.risk,
            "CAGR_5a_%": None if cagrs.get(e.symbol) is None else round(cagrs[e.symbol]*100,2),
        })
    st.dataframe(pd.DataFrame(table), use_container_width=True)

elif page == "Bonos":
    st.header("Simulación de bonos")
    col1, col2, col3 = st.columns(3)
    with col1:
        face = input_with_tooltip("Valor nominal (USD)", "bond_face", "Valor al vencimiento del bono.", min_value=100.0, value=1000.0, step=50.0)
        years = input_with_tooltip("Plazo (años)", "bond_years", "Años hasta el vencimiento.", min_value=1, max_value=40, value=10)
    with col2:
        coupon = input_with_tooltip("Tasa cupón (TEA %)", "bond_coupon", "Tasa anual de cupón.", min_value=0.0, max_value=30.0, value=6.0)
        freq = st.selectbox("Frecuencia de pago", ["Mensual", "Bimestral", "Trimestral", "Cuatrimestral", "Semestral", "Anual"], index=5, help="Cada cuánto se paga el cupón.")
    with col3:
        expected = input_with_tooltip("Tasa de retorno esperada (TEA %)", "bond_expected", "Tasa de descuento para valorar el bono.", min_value=0.0, max_value=30.0, value=5.0)

    if st.button("Simular bonos"):
        dfb = generate_bond_schedule(BondInput(
            face=face,
            coupon_rate_annual=coupon/100.0,
            pay_freq_label=freq,
            years=int(years),
            expected_return_annual=expected/100.0,
        ))
        st.line_chart(dfb.set_index("years")["reinvested_balance"], height=300)
        st.dataframe(dfb.round(2).astype(str), use_container_width=True)

    st.subheader("Valoración de bono (valor presente)")
    if st.button("Calcular valor presente"):
        dfpv = bond_present_value(
            face=face,
            coupon_rate_annual=coupon/100.0,
            pay_freq_label=freq,
            years=int(years),
            expected_return_annual=expected/100.0,
        )
        st.write(f"**Valor presente total:** ${dfpv['valor_presente_total'].iloc[-1]:,.2f}")
        st.dataframe(dfpv.round(2).astype(str), use_container_width=True)

elif page == "Crecimiento de capital":
    st.header("Crecimiento del capital")
    user_age = st.session_state.user.get("age") or 30
    tab1, tab2 = st.tabs(["Depósito único", "Depósitos periódicos"])
    with tab1:
        initial = input_with_tooltip("Depósito único (USD)", "lump_initial", "Capital inicial único.", min_value=0.0, value=5000.0, step=100.0)
        tea = input_with_tooltip("TEA (%)", "lump_tea", "Tasa efectiva anual.", min_value=0.0, max_value=50.0, value=7.0, step=0.5)
        years = input_with_tooltip("Años", "lump_years", "Plazo en años.", min_value=1, max_value=60, value=25)
        tax_label = st.selectbox("Impuesto", [t.name for t in TAX_OPTIONS], key="lump_tax", help="Impuesto sobre ganancias.")
        tax = next(t.rate for t in TAX_OPTIONS if t.name == tax_label)
        df = simulate_portfolio(user_age, initial, 0.0, "Anual", int(years), tea/100.0, tax)
        st.area_chart(df.set_index("age")["balance"], height=300)
        st.dataframe(df.round(2).astype(str), use_container_width=True)
    with tab2:
        initial = input_with_tooltip("Inicial (USD)", "per_initial", "Capital inicial.", min_value=0.0, value=1000.0, step=100.0)
        pmt = input_with_tooltip("Aporte (USD)", "per_pmt", "Aporte periódico.", min_value=0.0, value=150.0, step=10.0)
        freq = st.selectbox("Frecuencia", ["Mensual", "Trimestral", "Semestral", "Anual"], index=0, help="Cada cuánto aportas.")
        tea = input_with_tooltip("TEA (%)", "per_tea", "Tasa efectiva anual.", min_value=0.0, max_value=50.0, value=8.0, step=0.5)
        years = input_with_tooltip("Años", "per_years", "Plazo en años.", min_value=1, max_value=60, value=30)
        tax_label = st.selectbox("Impuesto", [t.name for t in TAX_OPTIONS], key="per_tax", help="Impuesto sobre ganancias.")
        tax = next(t.rate for t in TAX_OPTIONS if t.name == tax_label)
        df = simulate_portfolio(user_age, initial, pmt, freq, int(years), tea/100.0, tax)
        st.line_chart(df.set_index("age")["balance"], height=300)
        st.dataframe(df.round(2).astype(str), use_container_width=True)

elif page == "Diversificación":
    st.header("Cartera diversificada por clase de activo")
    user_age = st.session_state.user.get("age") or 30

    # Moneda y conversión
    currency = st.selectbox("Moneda", ["USD", "PEN"], key="div_currency", help="Moneda en que se mostrarán los resultados.")
    if currency == "PEN":
        usd_pen = fetch_usd_pen_rate()
        if usd_pen:
            st.info(f"Tipo de cambio USD/PEN: {usd_pen:.4f}")
        else:
            st.error("No se pudo obtener el tipo de cambio USD/PEN. Usa USD.")
            st.stop()
    else:
        usd_pen = None

    # Asset class percentages (solo bonos y ETFs)
    st.subheader("1. Distribución por clase de activo (para inversión inicial y aportes)")
    col1, col2 = st.columns(2)
    with col1:
        pct_bonds = st.slider("% Bonos", min_value=0, max_value=100, value=20, step=5) / 100.0
    with col2:
        pct_etfs = st.slider("% ETFs", min_value=0, max_value=100, value=80, step=5) / 100.0
    total_pct = pct_bonds + pct_etfs
    if abs(total_pct - 1.0) > 1e-3:
        st.warning(f"La suma actual es {total_pct*100:.1f}%. Ajusta para que sume 100%.")
    else:
        st.success("Distribución suma 100%")

    # Bond selection and distribution
    if pct_bonds > 0:
        st.subheader("2. Distribución dentro de Bonos")
        bond_options = [f"{b.symbol} – {b.name} ({b.coupon_rate*100:.2f}%)" for b in BONDS]
        selected_bonds = st.multiselect("Selecciona bonos", options=bond_options, default=bond_options[:1])
        if selected_bonds:
            st.write("Asigna porcentajes dentro de Bonos")
            cols = st.columns(3)
            bond_alloc = {}
            for i, label in enumerate(selected_bonds):
                sym = label.split(" – ")[0]
                with cols[i % 3]:
                    pct = st.number_input(f"% {sym}", min_value=0.0, max_value=100.0, value=100.0/len(selected_bonds), step=5.0) / 100.0
                    bond_alloc[sym] = pct * pct_bonds  # global weight

    # ETF selection and distribution
    if pct_etfs > 0:
        st.subheader("2. Distribución dentro de ETFs")
        etf_options = [f"{e.symbol} – {e.name} ({e.risk})" for e in ETFS]
        selected_etfs = st.multiselect("Selecciona ETFs", options=etf_options, default=etf_options[:2])
        if selected_etfs:
            st.write("Asigna porcentajes dentro de ETFs")
            cols = st.columns(3)
            etf_alloc = {}
            prices = fetch_stock_prices()
            for i, label in enumerate(selected_etfs):
                sym = label.split(" – ")[0]
                price = prices.get(sym)
                price_str = f"${price:.2f}" if price is not None else "N/A"
                with cols[i % 3]:
                    pct = st.number_input(f"% {sym}", min_value=0.0, max_value=100.0, value=100.0/len(selected_etfs), step=5.0) / 100.0
                    etf_alloc[sym] = pct * pct_etfs  # global weight

    # Stock selection (compra única y/o periódica)
    st.subheader("2. Selección de acciones")
    stock_options = [f"{s.symbol} – {s.name}" for s in TOP_STOCKS]
    selected_stocks = st.multiselect("Selecciona acciones", options=stock_options, default=stock_options[:2])
    stock_shares_initial = {}
    stock_shares_periodic = {}
    stock_cost_initial = 0.0
    stock_cost_periodic = 0.0
    if selected_stocks:
        prices = fetch_stock_prices()
        cols = st.columns(3)
        for i, label in enumerate(selected_stocks):
            sym = label.split(" – ")[0]
            price = prices.get(sym)
            price_str = f"${price:.2f}" if price is not None else "N/A"
            with cols[i % 3]:
                col_a, col_b = st.columns(2)
                with col_a:
                    shares_initial = st.number_input(f"Acciones {sym} (inicial)", min_value=0, step=1, value=0, key=f"stock_shares_initial_{sym}")
                    stock_shares_initial[sym] = shares_initial
                    if price and shares_initial > 0:
                        stock_cost_initial += shares_initial * price
                with col_b:
                    shares_periodic = st.number_input(f"Acciones {sym} por aporte", min_value=0, step=1, value=0, key=f"stock_shares_periodic_{sym}")
                    stock_shares_periodic[sym] = shares_periodic
                    if price and shares_periodic > 0:
                        stock_cost_periodic += shares_periodic * price
        st.info(f"Costo inicial acciones: ${stock_cost_initial:.2f}")
        st.info(f"Costo adicional por aporte de acciones: ${stock_cost_periodic:.2f}")
        if stock_cost_initial > 0:
            st.warning("El costo inicial de acciones es adicional a la inversión inicial y no se considera en los aportes periódicos.")
        if stock_cost_periodic > 0:
            st.info("Las acciones periódicas se sumarán al aporte de ETFs/Bonos en cada período.")

    # Dividend toggles
    st.subheader("3. Dividendos")
    enable_dividends = st.checkbox("Habilitar dividendos para activos seleccionados", help="Añade rendimiento de dividendos anuales estimados.")
    dividend_yields = {}
    if enable_dividends:
        all_symbols = list(etf_alloc.keys()) + list(stock_shares_initial.keys()) + list(stock_shares_periodic.keys())
        if all_symbols:
            for sym in all_symbols:
                y = get_dividend_yield(sym)
                dividend_yields[sym] = y
                if y > 0:
                    st.success(f"- {sym}: yield ~{y*100:.2f}% anual (se incluirá)")
                else:
                    st.info(f"- {sym}: sin dividendos detectados")

    # Inputs
    st.subheader("4. Parámetros de inversión")
    colA, colB, colC = st.columns(3)
    with colA:
        initial = input_with_tooltip("Inicial", "div_initial", "Capital inicial.", min_value=0.0, value=2000.0, step=100.0)
    with colB:
        payment_mode = st.selectbox("Modalidad de aporte", ["Solo inicial", "Aportes periódicos"], help="Elige si solo depositas una vez o aportarás periódicamente.")
        pmt = 0.0
        freq = "Anual"
        if payment_mode == "Aportes periódicos":
            pmt = input_with_tooltip("Aporte periódico", "div_pmt", "Aporte periódico.", min_value=0.0, value=200.0, step=10.0)
            freq = st.selectbox("Frecuencia", ["Mensual", "Trimestral", "Semestral", "Anual"], index=0)
    with colC:
        years = input_with_tooltip("Años", "div_years", "Plazo en años.", min_value=1, max_value=60, value=30)
        tax_label = st.selectbox("Impuesto", [t.name for t in TAX_OPTIONS], help="Impuesto sobre ganancias.")
        tax = next(t.rate for t in TAX_OPTIONS if t.name == tax_label)

    # Convertir a USD si es PEN
    if currency == "PEN" and usd_pen:
        initial_usd = initial / usd_pen
        pmt_usd = pmt / usd_pen if pmt else 0.0
    else:
        initial_usd = initial
        pmt_usd = pmt

    # Prepare allocations and rates (solo ETFs y bonos; acciones son compra única aparte)
    allocations = {}
    annual_rates = {}
    # Bonds
    for sym, w in bond_alloc.items():
        allocations[sym] = w
        bond = next(b for b in BONDS if b.symbol == sym)
        annual_rates[sym] = bond.coupon_rate
    # ETFs
    cagrs = load_cagrs()
    defaults = {"BND": 0.03, "SHY": 0.025, "VOO": 0.08, "VTI": 0.08, "QQQ": 0.11, "ARKK": 0.15}
    for sym, w in etf_alloc.items():
        allocations[sym] = w
        base_rate = cagrs.get(sym) if cagrs.get(sym) is not None else defaults.get(sym, 0.06)
        if enable_dividends:
            base_rate += dividend_yields.get(sym, 0.0)
        annual_rates[sym] = base_rate

    # Resumen de costos
    st.subheader("Resumen de costos")
    st.write(f"- Costo inicial acciones: ${stock_cost_initial:.2f}")
    st.write(f"- Costo adicional por aporte de acciones: ${stock_cost_periodic:.2f}")
    total_initial_needed = initial_usd + stock_cost_initial
    total_contribution_needed = pmt_usd + stock_cost_periodic
    st.write(f"- Inversión inicial (ETFs/Bonos): ${initial_usd:.2f}")
    st.write(f"- Aportes periódicos (ETFs/Bonos): ${pmt_usd:.2f} ({freq})")
    st.info(f"Total requerido al inicio: ${total_initial_needed:.2f}")
    st.info(f"Total requerido por aporte: ${total_contribution_needed:.2f} ({freq})")

    if st.button("Simular cartera diversificada"):
        if not allocations and stock_cost_initial == 0 and stock_cost_periodic == 0:
            st.error("Selecciona al menos un activo o acciones.")
        else:
            # Simular solo ETFs y bonos (y acciones periódicas si se desea)
            df_sim = None
            if allocations:
                # Ajustar aporte periódico para incluir acciones periódicas
                contribution_for_simulation = pmt_usd + stock_cost_periodic
                df_sim = simulate_diversified(
                    current_age=user_age,
                    initial=initial_usd,
                    contribution=contribution_for_simulation,
                    contribution_freq_label=freq,
                    years=int(years),
                    allocations=allocations,
                    annual_rates=annual_rates,
                    tax_rate=tax,
                )
                st.line_chart(df_sim.set_index("age")["balance"], height=350)
                st.dataframe(df_sim.round(2).astype(str), use_container_width=True)
                # Guardar en session_state para PDF
                st.session_state.df_sim = df_sim
                st.session_state.allocations = allocations
                st.session_state.annual_rates = annual_rates
                st.session_state.stock_cost_initial = stock_cost_initial
                st.session_state.stock_cost_periodic = stock_cost_periodic
                st.session_state.initial_usd = initial_usd
                st.session_state.pmt_usd = pmt_usd
                st.session_state.freq = freq
                st.session_state.total_initial_needed = total_initial_needed
                st.session_state.total_contribution_needed = total_contribution_needed
                st.session_state.enable_dividends = enable_dividends
            else:
                st.warning("No hay ETFs ni bonos seleccionados; solo se mostrará el costo de acciones.")
                # Guardar solo datos de costos
                st.session_state.df_sim = None
                st.session_state.stock_cost_initial = stock_cost_initial
                st.session_state.stock_cost_periodic = stock_cost_periodic
                st.session_state.initial_usd = initial_usd
                st.session_state.pmt_usd = pmt_usd
                st.session_state.freq = freq
                st.session_state.total_initial_needed = total_initial_needed
                st.session_state.total_contribution_needed = total_contribution_needed
                st.session_state.enable_dividends = enable_dividends
            # Resumen final
            st.markdown("### Resumen final")
            st.markdown(f"- **Costo inicial acciones**: ${stock_cost_initial:.2f}")
            st.markdown(f"- **Costo adicional por aporte de acciones**: ${stock_cost_periodic:.2f}")
            st.markdown(f"- **Inversión inicial simulada (ETFs/Bonos)**: ${initial_usd:.2f}")
            st.markdown(f"- **Aportes periódicos simulados (ETFs/Bonos)**: ${pmt_usd:.2f} ({freq})")
            st.markdown(f"- **Total requerido al inicio**: ${total_initial_needed:.2f}")
            st.markdown(f"- **Total requerido por aporte**: ${total_contribution_needed:.2f} ({freq})")
            if enable_dividends:
                st.markdown("- **Dividendos**: habilitados (incluidos en el rendimiento)")

    # Exportar a PDF (siempre visible después de simular)
    if st.button("Exportar a PDF"):
        # Recuperar de session_state
        df_sim = st.session_state.get("df_sim")
        allocations = st.session_state.get("allocations", {})
        annual_rates = st.session_state.get("annual_rates", {})
        stock_cost_initial = st.session_state.get("stock_cost_initial", 0.0)
        stock_cost_periodic = st.session_state.get("stock_cost_periodic", 0.0)
        initial_usd = st.session_state.get("initial_usd", 0.0)
        pmt_usd = st.session_state.get("pmt_usd", 0.0)
        freq = st.session_state.get("freq", "")
        total_initial_needed = st.session_state.get("total_initial_needed", 0.0)
        total_contribution_needed = st.session_state.get("total_contribution_needed", 0.0)
        enable_dividends = st.session_state.get("enable_dividends", False)

        sections = [
            {"title": "Resumen de costos", "content": f"Costo inicial acciones: ${stock_cost_initial:.2f}\nCosto adicional por aporte de acciones: ${stock_cost_periodic:.2f}\nInversión inicial (ETFs/Bonos): ${initial_usd:.2f}\nAportes periódicos (ETFs/Bonos): ${pmt_usd:.2f} ({freq})\nTotal requerido al inicio: ${total_initial_needed:.2f}\nTotal requerido por aporte: ${total_contribution_needed:.2f} ({freq})\nDividendos: {'habilitados' if enable_dividends else 'deshabilitados'}"},
        ]
        if df_sim is not None:
            sections.append({"title": "Simulación ETFs/Bonos", "df": df_sim})
            # Agregar gráfica en base64
            chart_b64 = dataframe_to_base64_chart(df_sim, "age", "balance", "Evolución del capital")
            sections.append({"title": "Gráfica de evolución", "chart_base64": chart_b64})
            # Tabla detallada año a año
            detail_df = build_detail_table(df_sim, allocations, annual_rates)
            sections.append({"title": "Detalle año a año", "df": detail_df})
        pdf_bytes = build_pdf_report("Cartera Diversificada", sections)
        st.download_button("Descargar PDF", data=pdf_bytes, file_name="cartera_diversificada.pdf", mime="application/pdf")

elif page == "Proyección de jubilación":
    st.header("Proyección de jubilación")
    user_age = st.session_state.user.get("age") or 30

    # Moneda y conversión
    currency = st.selectbox("Moneda", ["USD", "PEN"], key="ret_currency", help="Moneda en que se mostrarán los resultados.")
    if currency == "PEN":
        usd_pen = fetch_usd_pen_rate()
        if usd_pen:
            st.info(f"Tipo de cambio USD/PEN: {usd_pen:.4f}")
        else:
            st.error("No se pudo obtener el tipo de cambio USD/PEN. Usa USD.")
            st.stop()
    else:
        usd_pen = None

    st.subheader("Paso 1: Simular acumulación hasta jubilación")
    colA, colB, colC = st.columns(3)
    with colA:
        initial = input_with_tooltip("Inicial (USD)", "ret_initial", "Capital inicial.", min_value=0.0, value=2000.0, step=100.0)
        pmt = input_with_tooltip("Aporte (USD)", "ret_pmt", "Aporte periódico.", min_value=0.0, value=200.0, step=10.0)
    with colB:
        freq = st.selectbox("Frecuencia", ["Mensual", "Trimestral", "Semestral", "Anual"], index=0, help="Cada cuánto aportas.")
        tea = input_with_tooltip("TEA (%)", "ret_tea", "Tasa efectiva anual.", min_value=0.0, max_value=50.0, value=7.0, step=0.5)
        tax_label = st.selectbox("Impuesto acumulación", [t.name for t in TAX_OPTIONS], help="Impuesto sobre ganancias durante acumulación.")
        tax = next(t.rate for t in TAX_OPTIONS if t.name == tax_label)
    with colC:
        retirement_age = input_with_tooltip("Edad de jubilación", "ret_age", "Edad a la que planeas jubilarte.", min_value=user_age+1, max_value=100, value=65)
        years = retirement_age - user_age

    # Convertir a USD si es PEN
    if currency == "PEN" and usd_pen:
        initial_usd = initial / usd_pen
        pmt_usd = pmt / usd_pen
    else:
        initial_usd = initial
        pmt_usd = pmt

    df_growth = simulate_portfolio(user_age, initial_usd, pmt_usd, freq, years, tea/100.0, tax)
    st.line_chart(df_growth.set_index("age")["balance"], height=300)
    # Convertir a moneda seleccionada para mostrar
    df_display = df_growth.copy()
    if currency == "PEN" and usd_pen:
        df_display["balance"] = df_growth["balance"] * usd_pen
        df_display["contributed"] = df_growth["contributed"] * usd_pen
        df_display["interest"] = df_growth["interest"] * usd_pen
    st.dataframe(df_display.round(2).astype(str), use_container_width=True)

    st.subheader("Paso 2: Proyección de retiro")
    col1, col2, col3 = st.columns(3)
    with col1:
        mode = st.selectbox("Modo de retiro", ["retiro_unico", "pension_mensual"], format_func=lambda x: {"retiro_unico": "Retiro único", "pension_mensual": "Pensión mensual"}[x], help="Elige cómo quieres recibir el dinero.")
        retirement_annual_rate = input_with_tooltip("TEA durante retiro (%)", "ret_tea_ret", "Rentabilidad esperada durante el retiro.", min_value=0.0, max_value=50.0, value=5.0, step=0.5)
    with col2:
        years_horizon = input_with_tooltip("Horizonte de pensión (años)", "ret_horizon", "Años que planeas recibir pensión.", min_value=1, max_value=50, value=30)
        tax_on_gains_label = st.selectbox("Impuesto sobre ganancias al retiro", [t.name for t in TAX_OPTIONS], help="Impuesto sobre ganancias al momento del retiro.")
        tax_on_gains = next(t.rate for t in TAX_OPTIONS if t.name == tax_on_gains_label)
    with col3:
        initial_principal = input_with_tooltip("Capital aportado total (USD)", "ret_principal", "Suma de todos tus aportes para calcular ganancia.", min_value=0.0, value=initial + pmt*12*years, step=100.0)
    if st.button("Calcular proyección de jubilación"):
        final_balance = df_growth["balance"].iloc[-1]
        proj = retirement_projection(
            final_balance=final_balance,
            mode=mode,
            retirement_annual_rate=retirement_annual_rate/100.0,
            years_horizon=int(years_horizon),
            tax_on_gains=tax_on_gains,
            initial_principal=initial_principal,
        )
        st.markdown("### Resumen")
        col1, col2, col3, col4 = st.columns(4)
        # Convertir a moneda seleccionada para mostrar
        if currency == "PEN" and usd_pen:
            moneda_label = "PEN"
            capital_bruto_display = proj['capital_bruto'] * usd_pen
            ganancia_display = proj['ganancia'] * usd_pen
            impuesto_display = proj['impuesto'] * usd_pen
            capital_neto_display = proj['capital_neto'] * usd_pen
            pension_display = proj.get('pension_mensual', 0) * usd_pen
        else:
            moneda_label = "USD"
            capital_bruto_display = proj['capital_bruto']
            ganancia_display = proj['ganancia']
            impuesto_display = proj['impuesto']
            capital_neto_display = proj['capital_neto']
            pension_display = proj.get('pension_mensual', 0)
        col1.metric("Capital bruto", f"{capital_bruto_display:,.2f} {moneda_label}")
        col2.metric("Ganancia", f"{ganancia_display:,.2f} {moneda_label}")
        col3.metric("Impuesto", f"{impuesto_display:,.2f} {moneda_label}")
        col4.metric("Capital neto", f"{capital_neto_display:,.2f} {moneda_label}")
        if mode == "pension_mensual":
            st.markdown(f"### Pensión mensual estimada: **{pension_display:,.2f} {moneda_label}**")
        else:
            st.markdown("### Retiro único: recibirás el capital neto en un solo pago.")
        # Guardar en session_state para PDF
        st.session_state.df_growth = df_growth
        st.session_state.proj = proj
        st.session_state.user_age = user_age
        st.session_state.retirement_age = retirement_age
        st.session_state.mode = mode
        st.session_state.enable_dividends = False
        st.session_state.final_balance = final_balance
        st.session_state.currency = currency
        st.session_state.usd_pen = usd_pen

    # Exportar PDF (visible siempre después de simular)
    if "df_growth" in st.session_state and "proj" in st.session_state:
        if st.button("Exportar a PDF"):
            df_growth = st.session_state.df_growth
            proj = st.session_state.proj
            user_age = st.session_state.get("user_age", 30)
            retirement_age = st.session_state.get("retirement_age", 65)
            mode = st.session_state.get("mode", "")
            enable_dividends = st.session_state.get("enable_dividends", False)
            final_balance = st.session_state.get("final_balance", 0.0)
            currency = st.session_state.get("currency", "USD")
            usd_pen = st.session_state.get("usd_pen")
            # Convertir a moneda seleccionada si es PEN
            if currency == "PEN" and usd_pen:
                moneda_label = "PEN"
                capital_bruto = proj.get("capital_bruto", 0) * usd_pen
                capital_neto = proj.get("capital_neto", 0) * usd_pen
                pension = proj.get("pension_mensual", 0) * usd_pen
            else:
                moneda_label = "USD"
                capital_bruto = proj.get("capital_bruto", 0)
                capital_neto = proj.get("capital_neto", 0)
                pension = proj.get("pension_mensual", 0)
            sections = [
                {"title": "Resumen de proyección", "content": f"Edad actual: {user_age}\nEdad de jubilación: {retirement_age}\nCapital final: {final_balance:,.2f} {moneda_label}\nModo: {mode}\nDividendos: {'habilitados' if enable_dividends else 'deshabilitados'}"},
                {"title": "Simulación de acumulación", "df": df_display if currency == "PEN" and usd_pen else df_growth},
            ]
            # Gráfica de acumulación
            chart_b64 = dataframe_to_base64_chart(df_growth, "age", "balance", "Acumulación hasta jubilación")
            sections.append({"title": "Gráfica de acumulación", "chart_base64": chart_b64})
            # Tabla detallada año a año
            detail_df = df_display.copy() if currency == "PEN" and usd_pen else df_growth.copy()
            detail_df.rename(columns={"balance": "Balance total", "contributed": "Aporte", "interest": "Interés ganado"}, inplace=True)
            sections.append({"title": "Detalle año a año", "df": detail_df})
            if proj:
                sections.append({"title": "Resultados de jubilación", "content": f"Retiro único neto: {capital_neto:,.2f} {moneda_label}\nPensión mensual neta: {pension:,.2f} {moneda_label}"})
            pdf_bytes = build_pdf_report("Proyección de Jubilación", sections)
            st.download_button("Descargar PDF", data=pdf_bytes, file_name="proyeccion_jubilacion.pdf", mime="application/pdf")

st.markdown("---")
st.caption("Demo educativa. No constituye asesoría financiera.")
