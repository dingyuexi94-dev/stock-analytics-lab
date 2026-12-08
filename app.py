"""Streamlit entry point for Beyond the Market."""
from hashlib import sha256
from pathlib import Path
import sys

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from stocklab import data
from stocklab.example import illustrative_csvs
from stocklab.views import valuation_studio, optimizer, market_intelligence, risk_performance

st.set_page_config(page_title="Beyond the Market | Stock & Portfolio Analytics Lab", layout="wide")

st.markdown("""
<style>
.block-container { max-width: 1260px; padding-top: 3.1rem; }
.lab-hero { position: relative; overflow: hidden; background:
  radial-gradient(ellipse at 96% 108%,#246b7a 0,transparent 49%),
  linear-gradient(110deg,#10233a,#16354e);
  color: #f8fafb; padding: 36px 44px 39px; border-radius: 18px; border:1px solid #285269; margin-bottom: 16px; }
.lab-hero:after { content:""; position:absolute; width:340px;height:210px;right:-35px;top:18px;
  background: repeating-radial-gradient(ellipse at 75% 95%,transparent 0 17px,#a8d8db27 18px 19px);
  transform:rotate(-11deg);pointer-events:none; }
.lab-hero > * { position:relative;z-index:1; }
.lab-hero h1 { color:#f8fafb;font-size:clamp(2rem,4.7vw,4rem);letter-spacing:-.045em;line-height:1.08;padding:9px 0 12px; }
.lab-label { font-size:.78rem;font-weight:750;letter-spacing:.15em;color:#eac993;text-transform:uppercase; }
.lab-hero p { margin:0;color:#cbe2ea;font-size:1.02rem;max-width:720px; }
[data-testid="stMetric"] { border:1px solid #d1e1e8;border-radius:12px;background:#eef4f7;padding:12px 16px; }
[data-testid="stMetricValue"] { font-weight:700; }
@media(max-width:640px) { .lab-hero { padding:24px 19px; } }
</style>
<div class="lab-hero">
  <div class="lab-label">Stock &amp; Portfolio Analytics Lab</div>
  <h1>Beyond the Market</h1>
  <p>Explore market data, constrained portfolios, valuation scenarios, and realized risk.</p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.subheader("Data workspace")
    mode = st.radio("Data source", ["Illustrative Example", "Upload CSV"])
    market = dataset_id = None
    if mode == "Upload CSV":
        st.caption("Use a price CSV and an independent exchange session calendar with the same coverage.")
        with st.form("import_data"):
            price_file = st.file_uploader("Prices CSV", type="csv", key="prices_csv")
            calendar_file = st.file_uploader("Session calendar CSV", type="csv", key="calendar_csv")
            did_upload = st.form_submit_button("Validate files", type="primary")
        if did_upload:
            st.session_state.pop("loaded", None)
            st.session_state.pop("import_error", None)
            if price_file is None or calendar_file is None:
                st.session_state["import_error"] = "Upload both CSV files."
            else:
                price_bytes, calendar_bytes = price_file.getvalue(), calendar_file.getvalue()
                try:
                    market = data.validate(data.read_csv(price_bytes), data.read_csv(calendar_bytes))
                    dataset_id = (sha256(price_bytes).hexdigest(), sha256(calendar_bytes).hexdigest())
                    st.session_state["loaded"] = (market, dataset_id)
                except ValueError as error:
                    st.session_state["import_error"] = str(error)
        if "import_error" in st.session_state:
            st.error(st.session_state["import_error"])
        if st.button("Clear imported data", disabled="loaded" not in st.session_state):
            st.session_state.pop("loaded", None)
            st.session_state.pop("replays", None)
            st.session_state.pop("optimized", None)
            st.rerun()
        market, dataset_id = st.session_state.get("loaded", (None, None))
    else:
        a, b = illustrative_csvs()
        market = data.validate(data.read_csv(a), data.read_csv(b))
        dataset_id = "illustrative-v1"
        st.caption("Original mathematical input; contains no quoted securities or historical performance.")
        st.download_button("Example prices CSV", a, "illustrative-prices.csv", "text/csv")
        st.download_button("Example calendar CSV", b, "illustrative-calendar.csv", "text/csv")
    benchmark_name = None
    if market is not None:
        quotes = market.prices
        st.success(f"{len(quotes)} aligned sessions · {len(quotes.columns)} tickers · {market.currency}")
        choices = [None, *quotes.columns.tolist()]
        benchmark_name = st.selectbox("Benchmark ticker", choices, index=choices.index("LAB-BENCH") if dataset_id == "illustrative-v1" else 0,
                                      format_func=lambda item: item if item else "No benchmark", key=f"benchmark_{dataset_id}")
    st.subheader("Annual rate assumptions")
    rf = st.number_input("Effective risk-free rate (%)", min_value=-99., max_value=100., value=0.0, step=.25) / 100
    mar = st.number_input("Effective minimum acceptable return (%)", min_value=-99., max_value=100., value=0.0, step=.25) / 100
    st.caption("Converted to daily equivalents using 252 sessions. Cash in replay earns zero.")

page = st.radio("Dashboard module", ["Market Intelligence", "Portfolio Optimizer", "Valuation Studio",
                                      "Risk & Performance"], horizontal=True, label_visibility="collapsed")
if dataset_id != st.session_state.get("active_dataset"):
    st.session_state.pop("replays", None)
    st.session_state.pop("optimized", None)
    st.session_state["active_dataset"] = dataset_id

if mode == "Illustrative Example":
    st.info("Illustrative mathematical example · generated input series for teaching and testing. All resulting charts are illustrative.")
if page == "Valuation Studio":
    valuation_studio()
elif market is None:
    st.subheader(page)
    st.info("Upload prices and a session calendar, then select Validate files. Valuation Studio can be used without a price upload.")
    st.caption("Price fields: date, ticker, price, currency, price_basis. Calendar fields: date.")
else:
    st.caption(f"Daily close · {market.currency} · {market.basis.replace('_', ' ')} · {quotes.index[0].date()} to {quotes.index[-1].date()}")
    st.caption("Research and teaching tool. Results describe supplied inputs and assumptions.")
    reference = quotes[benchmark_name] if benchmark_name else None
    assets = quotes.drop(columns=[benchmark_name]) if benchmark_name else quotes
    if assets.empty:
        st.warning("Select a different benchmark or upload additional asset prices.")
    elif page == "Market Intelligence":
        market_intelligence(assets, reference)
    elif page == "Portfolio Optimizer":
        optimizer(assets, reference, rf, mar)
    else:
        risk_performance(assets, reference, rf, mar)
