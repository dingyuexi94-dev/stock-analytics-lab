"""Regression checks for the portfolio presentation math and layout."""
import numpy as np
import pandas as pd
import pytest

from stocklab import charts, metrics, portfolio


@pytest.fixture
def window():
    return pd.DataFrame({
        "LAB-A": [.011, -.008, .005, .018, -.006, .012, .002, .013],
        "LAB-B": [-.004, .013, -.002, .008, .012, .003, -.007, .007],
    })


def test_displayed_diagnostics_follow_daily_excess_definitions(window):
    mu, cov = portfolio.moments(window)
    w = np.array([.4, .6])
    rf, mar = .05, .015
    table = charts.allocation_comparison(window, mu, cov, {"Minimum Variance": w}, rf, mar)
    candidate = table.set_index("Method").loc["Minimum Variance"]
    expected = metrics.performance(pd.Series(np.r_[1., np.cumprod(1 + window.to_numpy() @ w)],
                                   index=pd.bdate_range("2024-01-02", periods=len(window) + 1)), rf, mar)
    assert candidate["LAB-A"] == pytest.approx(.4)
    assert candidate["Annualized arithmetic mean"] == pytest.approx(mu @ w)
    assert candidate["Annualized volatility"] == pytest.approx(expected["Annual volatility"])
    assert candidate["Sharpe"] == pytest.approx(expected["Sharpe"])
    assert candidate["Sortino"] == pytest.approx(expected["Sortino"])
    assert table.iloc[0]["Status"] == "Unavailable"
    assert pd.isna(table.iloc[0]["Sharpe"])


def test_cloud_hover_exposes_real_weights_and_sharpe(window):
    mu, cov = portfolio.moments(window)
    w = np.array([[.4, .6]])
    fig = charts.mark_illustrative(charts.portfolio_cloud(mu, cov, w, w, {}, window.columns, .05))
    point = fig.data[0]
    assert "LAB-A: 40.00%" in point.customdata[0][1]
    assert "LAB-B: 60.00%" in point.customdata[0][1]
    assert float(point.customdata[0][0]) == pytest.approx(
        ((mu @ w[0]) - 252 * metrics.periodic_rate(.05)) / np.sqrt(w[0] @ cov @ w[0]), abs=.00051)
    assert "Annualized volatility" in point.hovertemplate
    assert fig.layout.annotations[0].text == "Illustrative Example"


def test_horizontal_allocation_separates_axis_labels_and_legend(window):
    names = {name: np.array([.4, .6]) for name in portfolio.METHODS}
    fig = charts.allocations_chart(window.columns, names)
    assert all(trace.orientation == "h" and tuple(trace.y) == portfolio.METHODS for trace in fig.data)
    assert fig.layout.xaxis.title.text == "Asset weight"
    assert fig.layout.yaxis.title.text is None
    assert fig.layout.legend.y < -.2
    assert fig.layout.legend.yanchor == "top"
    assert fig.layout.legend.entrywidthmode == "fraction"
    assert fig.layout.margin.b >= 74 + 22
