"""Streamlit market, portfolio, and risk panels."""
import numpy as np
import pandas as pd
import streamlit as st

from . import backtest, charts, data, metrics, portfolio
from .valuation_view import valuation_studio


def show_chart(container, figure, key):
    if st.session_state.get("active_dataset") == "illustrative-v1":
        charts.mark_illustrative(figure)
    container.plotly_chart(figure, use_container_width=True, key=key)


def market_intelligence(assets, reference):
    st.subheader("Market Intelligence")
    ticker = st.selectbox("Market ticker", assets.columns)
    close = assets[ticker]
    stats = data.simple_returns(assets)
    work = pd.concat([stats[ticker].rename("Simple return"),
                      data.log_returns(assets)[ticker].rename("Log return")], axis=1)
    a, b, c = st.columns(3)
    a.metric("Last close", f"{close.iloc[-1]:,.2f}")
    b.metric("Daily observations", len(work))
    c.metric("Sample daily mean", f"{stats[ticker].mean():.3%}")
    controls = st.columns(3)
    short = controls[0].number_input("Short SMA sessions", min_value=1, max_value=500, value=10)
    long = controls[1].number_input("Long SMA sessions", min_value=2, max_value=1000, value=30)
    window = controls[2].number_input("Volatility window sessions", min_value=2, max_value=1000, value=20)
    priced = pd.DataFrame({"Close": close, f"SMA {short}": close.rolling(short).mean(),
                           f"Long SMA {long}": close.rolling(long).mean()})
    left, right = st.columns(2)
    show_chart(left, charts.lines(priced, "Price"), "market_prices")
    show_chart(right, charts.lines(work, "Daily return", True), "market_returns")
    vol = work["Simple return"].rolling(window).std() * np.sqrt(data.SESSIONS_PER_YEAR)
    show_chart(st, charts.lines(vol.rename("Rolling annualized volatility").to_frame(), "Annualized volatility", True),
                    "market_volatility")
    correlations(stats, "market")
    st.markdown("#### Out-of-sample SMA replay")
    st.caption("Choose a cutoff and fixed SMA windows before replay. A signal computed at one close trades at the next close. Earlier closes only warm up the averages.")
    defaults = close.index[min(len(close) - 2, max(0, int(len(close) * .65)))].date()
    with st.form("sma"):
        begin = st.date_input("First eligible SMA decision date", defaults, min_value=close.index[0].date(),
                              max_value=close.index[-2].date())
        cost = st.number_input("SMA trade cost (bps)", min_value=0., max_value=1000., value=10., step=1.)
        run = st.form_submit_button("Run SMA replay", type="primary")
    signature = (ticker, ref_name(reference), short, long, begin, cost)
    if run:
        st.session_state.pop("sma_display", None)
        try:
            result = backtest.sma_replay(close, short, long, pd.Timestamp(begin), cost, reference)
            save_replay("SMA strategy", result, reference, f"{ticker} · SMA {short}/{long} · {cost:g} bps per risky notional")
            st.session_state["sma_display"] = (st.session_state["active_dataset"], signature)
        except ValueError as error:
            st.error(str(error))
    if st.session_state.get("sma_display") == (st.session_state["active_dataset"], signature) and "SMA strategy" in get_replays():
        render_replay(get_replays()["SMA strategy"][0], "market_replay")


def correlations(returns, key):
    if returns.shape[1] < 2:
        return
    with st.expander("Covariance and correlation"):
        left, right = st.columns(2)
        correlation = returns.corr().fillna(np.nan)
        show_chart(left, charts.heatmap(correlation, "Correlation", center=0), f"{key}_corr")
        show_chart(right, charts.heatmap(returns.cov() * data.SESSIONS_PER_YEAR, "Annual covariance", symmetric=True, spec=".4f"),
                           f"{key}_cov")


def ref_name(reference):
    return reference.name if reference is not None else None


def get_replays():
    return st.session_state.get("replays", {})


def save_replay(label, result, reference, details):
    st.session_state["replays"] = {**get_replays(), label: (result, ref_name(reference), details)}


def optimizer(assets, reference, rf, mar):
    st.subheader("Portfolio Optimizer")
    if assets.shape[1] < 2:
        st.info("Upload at least two investable assets to construct a portfolio.")
        return
    full = data.simple_returns(assets)
    st.caption("The cloud samples feasible weights with seed 4710. The efficient frontier solves a separate constrained variance problem at each target mean.")
    inputs = st.columns(3)
    lower = inputs[0].number_input("Lower weight bound (%)", 0., 100., 0., key="lower")
    upper = inputs[1].number_input("Upper weight bound (%)", 0., 100., 100., key="upper")
    sample = inputs[2].number_input("Optimization lookback (returns)", min_value=1, max_value=len(full),
                                   value=min(len(full), 60), key="lookback")
    matrix = pd.DataFrame({"Asset": assets.columns, "Lower (%)": lower, "Upper (%)": upper})
    with st.expander("Asset-specific bounds"):
        use_specific = st.checkbox("Use asset-specific bounds")
        if use_specific:
            matrix = st.data_editor(matrix, disabled=["Asset"], hide_index=True, key=f"limits_{assets.columns.tolist()}",
                                    column_config={label: st.column_config.NumberColumn(label, min_value=0., max_value=100.)
                                                   for label in ["Lower (%)", "Upper (%)"]})
    try:
        bounds = portfolio.Bounds.make(matrix["Lower (%)"].to_numpy() / 100, matrix["Upper (%)"].to_numpy() / 100)
    except ValueError as error:
        st.error(str(error))
        return
    window = full.tail(sample)
    signature = (tuple(assets.columns), sample, tuple(bounds.lower), tuple(bounds.upper), rf, mar)
    if st.button("Solve portfolios and frontier", type="primary"):
        st.session_state.pop("optimized", None)
        try:
            mu, cov = portfolio.moments(window)
            envelope = portfolio.frontier(mu, cov, bounds)
            sampled = portfolio.sample_weights(bounds)
            cases, warnings = {}, []
            for method in portfolio.METHODS:
                try:
                    cases[method] = portfolio.solve(window, bounds, method, rf, mar)
                except ValueError as error:
                    warnings.append(f"{method}: {error}")
            st.session_state["optimized"] = (signature, mu, cov, envelope, sampled, cases, warnings)
        except ValueError as error:
            st.error(str(error))
    result = st.session_state.get("optimized")
    if result and result[0] == signature:
        _, mu, cov, envelope, sampled, cases, warnings = result
        st.markdown("#### Risk–Return Portfolio Cloud & Efficient Frontier")
        st.caption(f"Estimation sample: {window.index[0].date()} to {window.index[-1].date()} · {len(window)} returns")
        show_chart(st, charts.portfolio_cloud(mu, cov, sampled, envelope, cases, assets.columns, rf), "cloud")
        st.markdown("#### Allocation comparison")
        st.caption("Current estimation window only. Returns are annualized arithmetic means. Sharpe uses the selected risk-free rate; Sortino uses the selected minimum acceptable return.")
        comparison = charts.allocation_comparison(window, mu, cov, cases, rf, mar)
        for column in [*assets.columns, "Annualized arithmetic mean", "Annualized volatility"]:
            comparison[column] = comparison[column].map(lambda v: f"{v:.2%}" if pd.notna(v) else "—")
        for column in ["Sharpe", "Sortino"]:
            comparison[column] = comparison[column].map(lambda v: f"{v:.3f}" if pd.notna(v) else "—")
        st.dataframe(comparison, hide_index=True, use_container_width=True)
        for warning in warnings:
            st.warning(warning)
        if cases:
            st.markdown("#### Asset weights and volatility contributions")
            left, right = st.columns(2)
            show_chart(left, charts.allocations_chart(assets.columns, cases), "allocation")
            method = right.selectbox("Risk contribution allocation", list(cases))
            weights = cases[method]
            risk = portfolio.risk_contributions(weights, cov)
            table = pd.DataFrame({"Asset": assets.columns, "Weight (%)": 100 * weights,
                                  "Volatility contribution (pp)": 100 * risk,
                                  "Share of volatility (%)": 100 * risk / risk.sum()})
            right.dataframe(table.round(3), hide_index=True, use_container_width=True)
        correlations(window, "optimizer")
    else:
        st.info("Solve the current estimation window to display feasible portfolios, the frontier, and risk contributions.")

    st.markdown("#### Rolling out-of-sample evaluation")
    st.caption("Each fit ends at the decision close. Trades occur at the next close; the resulting allocation earns returns starting with the following session.")
    with st.form("rolling"):
        cols = st.columns(3)
        method = cols[0].selectbox("Rolling allocation method", portfolio.METHODS, index=1)
        interval = cols[1].number_input("Rebalance every (sessions)", min_value=1, max_value=252, value=20)
        cost = cols[2].number_input("Portfolio trade cost (bps)", min_value=0., max_value=1000., value=10., step=1.)
        go = st.form_submit_button("Run rolling evaluation", type="primary")
    roll_sig = (signature, method, interval, cost, ref_name(reference))
    if go:
        st.session_state.pop("rolling_display", None)
        if 1 + max(0, len(full) - sample - 1) // interval > 350:
            st.error("Limit the rolling evaluation to 350 fits by increasing the rebalance interval or shortening the upload.")
        else:
            try:
                with st.spinner("Evaluating chronological allocations…"):
                    replay = backtest.rolling_replay(assets, bounds, method, sample, interval, cost, rf, mar, reference)
                detail = f"{method} · {sample} lookback returns · {interval} sessions · {cost:g} bps per risky notional"
                save_replay("Rolling portfolio", replay, reference, detail)
                st.session_state["rolling_display"] = (st.session_state["active_dataset"], roll_sig)
            except ValueError as error:
                st.error(str(error))
    if st.session_state.get("rolling_display") == (st.session_state["active_dataset"], roll_sig) and "Rolling portfolio" in get_replays():
        render_replay(get_replays()["Rolling portfolio"][0], "optimizer_replay")


def render_replay(replay, key):
    st.markdown("#### Realized out-of-sample NAV")
    nav = pd.concat([replay.nav, replay.benchmark], axis=1) if replay.benchmark is not None else replay.nav.to_frame()
    show_chart(st, charts.lines(nav, "NAV (starts at 1)"), f"{key}_nav")
    st.caption("NAV starts just before the first execution close. Benchmark enters at the same close, pays entry costs, then holds.")
    st.dataframe(replay.trades.round(6), use_container_width=True)


def risk_performance(assets, reference, rf, mar):
    st.subheader("Risk & Performance")
    available = {k: entry for k, entry in get_replays().items() if entry[1] == ref_name(reference)}
    if available:
        name = st.selectbox("Out-of-sample run", list(available))
        replay, _, details = available[name]
        st.caption(details)
        confidence = st.slider("Historical loss confidence (%)", 80, 99, 95) / 100
        try:
            reports = {"Strategy": metrics.performance(replay.nav, rf, mar, confidence)}
            if replay.benchmark is not None:
                reports["Benchmark"] = metrics.performance(replay.benchmark, rf, mar, confidence)
        except ValueError as error:
            st.error(str(error))
            reports = {}
        if reports:
            values = reports["Strategy"]
            a, b, c, d = st.columns(4)
            a.metric("Cumulative return", f"{values['Total return']:+.2%}")
            b.metric("Maximum drawdown", f"{values['Maximum drawdown']:.2%}")
            c.metric("Historical VaR (daily loss)", f"{values['Historical VaR']:.2%}")
            d.metric("Expected shortfall (daily loss)", f"{values['Expected shortfall']:.2%}")
            table = pd.DataFrame(reports)
            percentage = ["Total return", "CAGR", "Annual volatility", "Maximum drawdown", "Historical VaR", "Expected shortfall"]
            table.loc[percentage] *= 100
            table = table.rename(index={metric: f"{metric} (%)" for metric in percentage})
            st.dataframe(table.round(4), use_container_width=True)
            st.caption(f"Loss = −daily net return; positive values represent losses. In-sample empirical tail of {values['Daily observations']} realized evaluation observations, {replay.nav.index[1].date()} to {replay.nav.index[-1].date()}. No annualization or predictive claim.")
        render_replay(replay, "risk_replay")
        left, right = st.columns(2)
        show_chart(left, charts.lines(metrics.drawdown(replay.nav).rename("Drawdown").to_frame(), "Drawdown", True), "dd")
        show_chart(right, charts.distribution(replay.nav.pct_change(fill_method=None).dropna()), "hist")
        show_chart(st, charts.lines(replay.holds, "Observed closing weights", True), "weight_path")
        activity = replay.trades[["Turnover", "Cost / NAV"]]
        show_chart(st, charts.lines(activity, "Trade-date turnover and cost", True), "trade_path")
        allocation = replay.holds.iloc[-1]
        st.caption("Stress test uses the final observed weights from the selected replay.")
    else:
        st.info("Run an SMA or rolling portfolio evaluation with the current benchmark to populate realized risk charts.")
        allocation = pd.Series(1. / assets.shape[1], index=assets.columns)
        st.caption("Stress test uses an explicitly hypothetical equal-weight allocation until a replay is selected.")
    st.markdown("#### Asset shock stress test")
    hh = metrics.concentration(allocation.to_numpy())
    l, r = st.columns(2)
    l.metric("Concentration (HHI)", f"{hh:.4f}")
    r.metric("Effective holdings (1 / HHI)", f"{1 / hh:.2f}")
    shocks = [st.number_input(f"{ticker} shock (%)", -100., 1000., 0., step=1.,
                              key=f"shock_{ticker}") / 100 for ticker in allocation.index]
    st.metric("Estimated instantaneous impact", f"{metrics.stress(allocation, shocks):+.2%}")
    st.caption("Fixed closing weights multiplied by user-selected shocks; linear, one-step scenario. Cash is included when it is a replay holding.")
