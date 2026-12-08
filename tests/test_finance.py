import numpy as np
import pandas as pd
import pytest

from stocklab import backtest, data, metrics, portfolio, valuation
from stocklab.example import illustrative_csvs


@pytest.fixture()
def example():
    prices, calendar = illustrative_csvs()
    return data.read_csv(prices), data.read_csv(calendar)


@pytest.fixture()
def panel(example):
    market = data.validate(*example)
    return market.prices.drop(columns=["LAB-BENCH"])


def test_simple_log_compounding_and_calendar_cagr():
    dates = pd.to_datetime(["2023-01-02", "2023-06-02", "2024-01-02"])
    nav = pd.Series([100., 110., 99.], index=dates)
    r = data.simple_returns(nav)
    logs = data.log_returns(nav)
    assert list(r) == pytest.approx([.1, -.1])
    assert np.prod(1 + r) == pytest.approx(.99)
    assert np.exp(logs.sum()) == pytest.approx(.99)
    assert metrics.performance(nav)["CAGR"] == pytest.approx(.99 ** (365.2425 / 365) - 1)


def test_rate_conversion_is_effective():
    assert (1 + metrics.periodic_rate(.08)) ** 252 == pytest.approx(1.08)
    assert metrics.periodic_rate(-.1) < 0
    with pytest.raises(ValueError):
        metrics.periodic_rate(-1.)


@pytest.mark.parametrize("case,phrase", [
    ("missing", "Missing price"), ("duplicate", "Duplicate date/ticker"), ("currency", "one declared"),
    ("basis", "consistent price_basis"), ("zero", "strictly positive"), ("weekend", "Monday"),
    ("extra", "outside"), ("bad_date", "invalid date"),
])
def test_csv_validation(example, case, phrase):
    prices, calendar = example
    if case == "missing":
        prices = prices.iloc[1:]
    if case == "duplicate":
        prices = pd.concat([prices, prices.iloc[:1]])
    if case == "currency":
        prices.loc[0, "currency"] = "CAD"
    if case == "basis":
        prices.loc[0, "price_basis"] = "raw"
    if case == "zero":
        prices.loc[0, "price"] = "0"
    if case == "weekend":
        calendar.loc[1, "date"] = "2024-01-06"
        calendar = calendar.sort_values("date")
    if case == "extra":
        calendar = calendar.iloc[1:]
    if case == "bad_date":
        prices.loc[0, "date"] = "2024-02-31"
    with pytest.raises(ValueError, match=phrase):
        data.validate(prices, calendar)


def test_csv_read_and_bom():
    assert list(data.read_csv(b"\xef\xbb\xbfdate\n2024-01-02\n")) == ["date"]
    with pytest.raises(ValueError):
        data.read_csv(b"\xff")


def test_two_asset_minimum_variance_matches_closed_form(panel):
    returns = data.simple_returns(panel.iloc[:, :2])
    _, cov = portfolio.moments(returns)
    expected = (cov[1, 1] - cov[0, 1]) / (cov[0, 0] + cov[1, 1] - 2 * cov[0, 1])
    bounds = portfolio.Bounds.make([0, 0], [1, 1])
    weights = portfolio.solve(returns, bounds, "Minimum Variance")
    assert weights[0] == pytest.approx(np.clip(expected, 0, 1), abs=1e-6)
    contribution = portfolio.risk_contributions(weights, cov)
    assert sum(contribution) == pytest.approx(np.sqrt(weights @ cov @ weights))


def test_cloud_frontier_and_numerical_constraints(panel):
    returns = data.simple_returns(panel).tail(60)
    bounds = portfolio.Bounds.make([.1, .05, 0], [.6, .6, .6])
    mu, cov = portfolio.moments(returns)
    cloud = portfolio.sample_weights(bounds, 130)
    assert np.array_equal(cloud, portfolio.sample_weights(bounds, 130))
    assert all(bounds.contains(row) for row in cloud)
    line = portfolio.frontier(mu, cov, bounds, 15)
    assert len(line) == 15 and all(bounds.contains(row) for row in line)
    assert np.all(np.diff(line @ mu) > 0)
    vol = np.einsum("ij,jk,ik->i", line, cov, line)
    assert np.all(np.diff(vol) > -1e-10)
    for method in portfolio.METHODS:
        assert bounds.contains(portfolio.solve(returns, bounds, method))


def test_constraint_singularity_and_zero_denominators(panel):
    with pytest.raises(portfolio.OptimizationError, match="Infeasible"):
        portfolio.Bounds.make([0, 0, 0], [.2, .2, .2])
    r = data.simple_returns(panel)
    bounds = portfolio.Bounds.make([0, 0, 0], [1, 1, 1])
    with pytest.raises(portfolio.OptimizationError, match="Singular"):
        portfolio.solve(pd.concat([r.iloc[:, :2], r.iloc[:, :1]], axis=1), bounds, "Minimum Variance")
    with pytest.raises(portfolio.OptimizationError, match="Equal Weight"):
        portfolio.solve(r, portfolio.Bounds.make([.5, 0, 0], [1, 1, 1]), "Equal Weight")
    with pytest.raises(portfolio.OptimizationError, match="positive excess"):
        portfolio.solve(r - .05, bounds, "Maximum Sharpe")
    with pytest.raises(portfolio.OptimizationError, match="denominator"):
        portfolio.solve(r + .10, bounds, "Maximum Sortino")


def test_npv_ddm_capm_and_dcf_hand_examples():
    assert valuation.npv([-100, 50, 60], .10) == pytest.approx(-100 + 50/1.1 + 60/1.1**2)
    assert valuation.ddm(2, .10, .02) == pytest.approx(25)
    assert valuation.capm(.03, 1.2, .05) == pytest.approx(.09)
    result = valuation.dcf([100., 110.], .10, .02, 30., 80., 20., "USD", "USD")
    ev = 100/1.1 + 110/1.1**2 + (110*1.02/.08)/1.1**2
    assert result["enterprise"] == pytest.approx(ev)
    assert result["per_share"] == pytest.approx((ev + 30 - 80)/20)
    assert valuation.pe_sensitivity([2, 4], [8, 12]).tolist() == [[16, 24], [32, 48]]


@pytest.mark.parametrize("check", [
    lambda: valuation.ddm(2, .04, .04),
    lambda: valuation.ddm(2, .0405, .04),
    lambda: valuation.pe_sensitivity([-2], [8]),
    lambda: valuation.dcf([100], .10, .02, 0, 0, 0, "USD", "USD"),
    lambda: valuation.dcf([100], .10, .02, 0, 0, 10, "USD", "CAD"),
])
def test_invalid_valuation_inputs(check):
    with pytest.raises(ValueError):
        check()


def test_drawdown_ratios_tail_sign_and_fractional_tail():
    nav = pd.Series([1, 1.1, .99, 1.04], index=pd.bdate_range("2024-01-02", periods=4))
    raw = np.array([.10, -.10, 1.04/.99 - 1])
    rf, mar = .025, .015
    found = metrics.performance(nav, rf, mar, .8)
    assert found["Maximum drawdown"] == pytest.approx(-.1)
    assert found["Sharpe"] == pytest.approx(np.sqrt(252)*(raw.mean()-metrics.periodic_rate(rf))/raw.std(ddof=1))
    downside = np.sqrt(np.mean(np.minimum(raw-metrics.periodic_rate(mar), 0)**2))
    assert found["Sortino"] == pytest.approx(np.sqrt(252)*(raw.mean()-metrics.periodic_rate(mar))/downside)
    assert metrics.historical_tail([-.10, -.04, .01, .03, .04], .8) == pytest.approx((.04, .10))
    assert metrics.historical_tail([-.10, -.04, .01, .03, .04], .7) == pytest.approx((.04, (.10 + .5*.04)/1.5))
    assert metrics.historical_tail([.01, .02, .03], .95) == pytest.approx((-.01, -.01))


def test_trade_cost_and_close_to_close_execution():
    idx = pd.bdate_range("2024-01-02", periods=5)
    prices = pd.DataFrame({"A": [100., 160., 176., 220., 220.]}, index=idx)
    targets = pd.DataFrame({"A": [1., 0.]}, index=idx[[0, 2]])
    run = backtest.replay(prices, targets, 100)
    assert run.nav.iloc[1] == pytest.approx(1/1.01)
    assert run.nav.iloc[2] == pytest.approx(1.1/1.01)
    assert run.nav.iloc[3] == pytest.approx(1.1*1.25*.99/1.01)
    assert run.trades.iloc[0]["Signal close"] == idx[0]
    assert run.trades.index[0] == idx[1]
    assert run.trades.iloc[0]["Turnover"] == pytest.approx(1)
    assert run.holds.iloc[-1]["Cash"] == pytest.approx(1)
    assert run.holds.sum(axis=1).to_numpy() == pytest.approx(np.ones(len(run.holds)))


def test_future_prices_cannot_change_earlier_signals_weights_or_realized_nav(panel):
    changed = panel.copy()
    cutoff = panel.index[112]
    changed.loc[changed.index > cutoff, "LAB-A"] *= 2
    a, b = panel["LAB-A"], changed["LAB-A"]
    start = panel.index[65]
    left = backtest.sma_decisions(a, 8, 24, start)
    right = backtest.sma_decisions(b, 8, 24, start)
    pd.testing.assert_frame_equal(left.loc[:cutoff], right.loc[:cutoff])
    sma_a = backtest.sma_replay(a, 8, 24, start, 7)
    sma_b = backtest.sma_replay(b, 8, 24, start, 7)
    pd.testing.assert_series_equal(sma_a.nav.loc[:cutoff], sma_b.nav.loc[:cutoff])
    bounds = portfolio.Bounds.make([0, 0, 0], [.7, .7, .7])
    opts = (bounds, "Minimum Variance", 50, 12)
    wa = backtest.rolling_decisions(panel, *opts)
    wb = backtest.rolling_decisions(changed, *opts)
    pd.testing.assert_frame_equal(wa.loc[:cutoff], wb.loc[:cutoff])
    ra = backtest.rolling_replay(panel, *opts, 7)
    rb = backtest.rolling_replay(changed, *opts, 7)
    pd.testing.assert_frame_equal(ra.holds.loc[:cutoff], rb.holds.loc[:cutoff])
    pd.testing.assert_series_equal(ra.nav.loc[:cutoff], rb.nav.loc[:cutoff])


def test_concentration_and_stress():
    assert metrics.concentration([.5, .5]) == pytest.approx(.5)
    assert metrics.stress([.5, .5], [-.2, .1]) == pytest.approx(-.05)


@pytest.mark.parametrize("method", ["Maximum Sharpe", "Maximum Sortino"])
def test_ratio_solver_matches_dense_two_asset_search(panel, method):
    r = data.simple_returns(panel.iloc[:, :2]).tail(60)
    bounds = portfolio.Bounds.make([.15, .15], [.85, .85])
    w = portfolio.solve(r, bounds, method)
    axis = np.linspace(.15, .85, 2001)
    grid = np.column_stack([axis, 1 - axis])

    def ratio(returns):
        if method == "Maximum Sharpe":
            denominator = np.std(returns, axis=0, ddof=1)
        else:
            denominator = np.sqrt(np.mean(np.minimum(returns, 0.) ** 2, axis=0))
        return np.mean(returns, axis=0) / denominator

    actual = ratio(r.to_numpy() @ w)
    brute = ratio(r.to_numpy() @ grid.T).max()
    assert actual >= brute - 1e-7


def test_unknown_currency_is_rejected(example):
    prices, calendar = example
    prices["currency"] = "ZZZ"
    with pytest.raises(ValueError, match="supported currency"):
        data.validate(prices, calendar)
