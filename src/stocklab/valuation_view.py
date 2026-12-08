"""Assumption-driven valuation forms."""
import numpy as np
import pandas as pd
import streamlit as st

from . import charts, valuation

from .data import CURRENCIES


def flows(text):
    fields = [part.strip() for part in text.split(",")]
    if not 1 <= len(fields) <= 100:
        raise ValueError("Enter between 1 and 100 comma-separated cash flows.")
    try:
        return [float(field) for field in fields]
    except ValueError as exc:
        raise ValueError("Enter comma-separated numbers without currency symbols or thousands separators.") from exc


def valuation_studio():
    st.subheader("Valuation Studio")
    st.info("Assumption-driven teaching scenarios. Values are conditional estimates; they do not represent market forecasts or realized returns.")
    kind = st.selectbox("Valuation model", ["EPS × P/E", "DDM", "NPV", "CAPM", "FCFF DCF"])
    with st.form(f"valuation_{kind}"):
        cols = st.columns(2)
        if kind == "EPS × P/E":
            low_eps = cols[0].number_input("Low EPS", value=2.)
            high_eps = cols[0].number_input("High EPS", value=5.)
            low_multiple = cols[1].number_input("Low P/E multiple", value=8.)
            high_multiple = cols[1].number_input("High P/E multiple", value=20.)
            currency = cols[0].selectbox("Currency", CURRENCIES)
        elif kind == "DDM":
            dividend = cols[0].number_input("Next-year dividend per share", value=2.)
            currency = cols[0].selectbox("Currency", CURRENCIES)
            discount = cols[1].number_input("Cost of equity (%)", value=9.) / 100
            growth = cols[1].number_input("Perpetual dividend growth (%)", value=3.) / 100
        elif kind == "NPV":
            entered = cols[0].text_input("Cash flows including t=0", "-100, 50, 60")
            currency = cols[0].selectbox("Currency", CURRENCIES)
            discount = cols[1].number_input("Discount rate (%)", value=10.) / 100
        elif kind == "CAPM":
            risk_free = cols[0].number_input("Risk-free rate (%)", value=3.) / 100
            beta = cols[1].number_input("Equity beta", value=1.2)
            premium = cols[0].number_input("Market excess return (%)", value=5.) / 100
        else:
            entered = cols[0].text_input("Annual FCFF (millions)", "100, 110, 120")
            wacc = cols[0].number_input("WACC (%)", value=10.) / 100
            growth = cols[0].number_input("Terminal growth (%)", value=2.) / 100
            currency = cols[0].selectbox("FCFF currency", CURRENCIES)
            cash = cols[1].number_input("Cash (millions)", value=80.)
            debt = cols[1].number_input("Debt (millions)", value=200.)
            shares = cols[1].number_input("Diluted shares (millions)", value=50.)
            bridge = cols[1].selectbox("Cash and debt currency", CURRENCIES)
        submit = st.form_submit_button("Calculate scenario", type="primary")
    if not submit:
        st.caption("Defaults are original mathematical examples. Edit an assumption, then calculate.")
        return
    try:
        if kind == "EPS × P/E":
            if low_eps >= high_eps or low_multiple >= high_multiple:
                raise ValueError("Low endpoints must be strictly below high endpoints.")
            eps, multiple = np.linspace(low_eps, high_eps, 7), np.linspace(low_multiple, high_multiple, 7)
            matrix = pd.DataFrame(valuation.pe_sensitivity(eps, multiple),
                                  index=[f"{x:.3g}" for x in eps], columns=[f"{x:.3g}×" for x in multiple])
            figure = charts.heatmap(matrix, f"{currency} / share")
            figure.update_xaxes(title="P/E multiple")
            figure.update_yaxes(title=f"EPS ({currency} / share)")
            if st.session_state.get("active_dataset") == "illustrative-v1":
                charts.mark_illustrative(figure)
            st.plotly_chart(figure, use_container_width=True, key="pe_grid")
        elif kind == "DDM":
            st.metric("DDM scenario per share", f"{currency} {valuation.ddm(dividend, discount, growth):,.2f}")
            st.caption("Next year's dividend divided by cost of equity minus perpetual growth.")
        elif kind == "NPV":
            st.metric("Net present value", f"{currency} {valuation.npv(flows(entered), discount):,.2f}")
            st.caption("The first amount is at t=0 and is not discounted. Remaining amounts occur at annual period ends.")
        elif kind == "CAPM":
            st.metric("CAPM required return", f"{valuation.capm(risk_free, beta, premium):.2%}")
            st.caption("Annual risk-free rate plus beta times the annual market excess return.")
        else:
            result = valuation.dcf(flows(entered), wacc, growth, cash, debt, shares, currency, bridge)
            st.metric("DCF scenario per share", f"{currency} {result['per_share']:,.2f}")
            periods = [(f"Year {i} PV of FCFF", pv) for i, pv in enumerate(result["pv_flows"], 1)]
            periods.extend([("PV of terminal value", result["pv_terminal"]), ("Enterprise value", result["enterprise"]),
                            ("Add cash", result["cash"]), ("Subtract debt", -result["debt"]), ("Equity value", result["equity"])])
            st.dataframe(pd.DataFrame(periods, columns=["Bridge component", f"{currency} millions"]).round(3), hide_index=True)
            st.caption("Terminal FCFF grows one year at the terminal rate, then is capitalized using WACC minus growth. Equity value divided by diluted shares in millions gives per-share value.")
    except (ValueError, OverflowError) as error:
        st.error(str(error))
