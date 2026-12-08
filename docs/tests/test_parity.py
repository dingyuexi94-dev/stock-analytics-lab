"""Independent browser optimizer vs the existing NumPy/SciPy implementation."""
from pathlib import Path
import json
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from stocklab import backtest, data, metrics, portfolio, valuation
from stocklab.example import illustrative_csvs


@pytest.fixture(scope="module")
def checked():
    node = shutil.which("node")
    if not node:
        pytest.fail("Node.js 22+ is required for the JavaScript parity suite.")
    price_data, calendar = illustrative_csvs()
    full = data.validate(data.read_csv(price_data), data.read_csv(calendar)).prices
    benchmark = "LAB-BENCH"
    frame = full.drop(columns=benchmark)
    rf, mar = .021, .013
    session = {"dates": full.index.strftime("%Y-%m-%d").tolist(), "prices": full.to_numpy().tolist(),
               "tickers": full.columns.tolist(), "currency": "USD", "basis": "split_adjusted_price"}
    source = data.simple_returns(frame)
    rng = np.random.default_rng(429)
    second = pd.DataFrame(rng.normal(0, .008, size=(85, 4)) + np.array([.002, .003, .0023, .0015]))
    # Fixed-width bounds, active boundary, asymmetric bounds, and different hurdle rates.
    specs = [(source.tail(60), [0, 0, 0], [.65, .65, .65]),
             (source.iloc[15:101], [.12, .20, .06], [.47, .56, .65]),
             (second, [.05, .10, .05, .05], [.44, .52, .51, .64])]
    payload = {"panel": session, "assets": frame.columns.tolist(), "benchmark": benchmark,
               "lower": [0, 0, 0], "upper": [.65, .65, .65], "rf": rf, "mar": mar,
               "batches": [{"rows": r.to_numpy().tolist(), "lower": lo, "upper": hi, "rf": rf, "mar": mar}
                           for r, lo, hi in specs]}
    run = subprocess.run([node, str(Path(__file__).with_name("numeric_bridge.mjs"))],
                         input=json.dumps(payload), capture_output=True, text=True, check=True, timeout=90)
    return json.loads(run.stdout), specs, full, frame, rf, mar


@pytest.mark.parametrize("batch", range(3))
def test_constrained_optimizers_frontier_and_volatility_contributions_match(checked, batch):
    actual, specs, _, _, rf, mar = checked
    rows, lo, hi = specs[batch]
    bounds = portfolio.Bounds.make(lo, hi)
    mu, cov = portfolio.moments(rows)
    estimate = actual["batches"][batch]
    np.testing.assert_allclose(estimate["stats"]["mu"], mu, atol=1e-12)
    np.testing.assert_allclose(estimate["stats"]["cov"], cov, atol=1e-12)
    for name, got in zip(portfolio.METHODS, estimate["solved"]):
        expected = portfolio.solve(rows, bounds, name, rf, mar)
        assert "error" not in got, got
        w = np.array(got["w"])
        assert bounds.contains(w)
        np.testing.assert_allclose(w, expected, atol=8e-6, rtol=0)
        np.testing.assert_allclose(got["contribution"], portfolio.risk_contributions(expected, cov), atol=1.5e-6, rtol=0)
    frontier = portfolio.frontier(mu, cov, bounds)
    javascript = np.asarray(estimate["frontier"])
    assert all(bounds.contains(w) for w in javascript)
    np.testing.assert_allclose(javascript @ mu, frontier @ mu, atol=1e-7, rtol=0)
    for got, expected in zip(javascript, frontier):
        assert got @ cov @ got == pytest.approx(expected @ cov @ expected, abs=4e-9)


def compare_replay(actual, expected):
    assert actual["dates"] == expected.nav.index.strftime("%Y-%m-%d").tolist()
    np.testing.assert_allclose(actual["nav"], expected.nav, atol=2e-6, rtol=0)
    np.testing.assert_allclose(actual["benchmark"], expected.benchmark, atol=1e-10, rtol=0)
    np.testing.assert_allclose(actual["positions"], expected.holds, atol=1.3e-5, rtol=0)
    assert [trade["execution"] for trade in actual["trades"]] == expected.trades.index.strftime("%Y-%m-%d").tolist()
    assert [trade["signal"] for trade in actual["trades"]] == expected.trades["Signal close"].dt.strftime("%Y-%m-%d").tolist()
    np.testing.assert_allclose([t["fee"] for t in actual["trades"]], expected.trades["Cost (NAV units)"], atol=1e-7, rtol=0)


def test_replay_weights_nav_benchmark_costs_and_risk_match(checked):
    actual, _, full, frame, rf, mar = checked
    bounds = portfolio.Bounds.make([0, 0, 0], [.65, .65, .65])
    reference = full["LAB-BENCH"]
    expected_sma = backtest.sma_replay(frame.iloc[:, 0], 10, 30, frame.index[90], 10, reference)
    compare_replay(actual["sma"], expected_sma)
    for idx, method in enumerate(portfolio.METHODS):
        expected = backtest.rolling_replay(frame, bounds, method, 60, 20, 10, rf, mar, reference)
        compare_replay(actual["rolling"][idx], expected)
        if method == "Minimum Variance":
            values = metrics.performance(expected.nav, rf, mar, .95)
            for js, py in [("cagr", "CAGR"), ("maxDrawdown", "Maximum drawdown"), ("sharpe", "Sharpe"),
                           ("sortino", "Sortino"), ("var", "Historical VaR"), ("es", "Expected shortfall")]:
                assert actual["risk"][js] == pytest.approx(values[py], abs=2e-5)


def test_mathematical_input_and_valuations_match(checked):
    actual, _, full, _, _, _ = checked
    assert actual["sample"]["dates"] == full.index.strftime("%Y-%m-%d").tolist()
    np.testing.assert_allclose(actual["sample"]["prices"], full, atol=1e-10, rtol=0)
    expected = valuation.dcf([100, 110, 120], .1, .02, 80, 200, 50, "USD", "USD")
    assert actual["dcf"]["enterprise"] == pytest.approx(expected["enterprise"])
    assert actual["dcf"]["value"] == pytest.approx(expected["per_share"])
    assert actual["npv"]["value"] == pytest.approx(valuation.npv([-100,50,60], .10))
    assert actual["capm"]["value"] == pytest.approx(valuation.capm(.03,1.2,.05))
    assert actual["ddm"]["value"] == pytest.approx(valuation.ddm(2,.09,.03))
