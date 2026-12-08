"""Plotly figures and display-only diagnostics for the research dashboard."""
from html import escape

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .data import SESSIONS_PER_YEAR as N
from .metrics import periodic_rate
from .portfolio import METHODS

PALETTE = ["#147A94", "#A16C27", "#526AB0", "#41826B", "#8D628A", "#334D65"]


def style(figure, height=390, bottom=36):
    figure.update_layout(
        template="plotly_white", paper_bgcolor="#F4F7F9", plot_bgcolor="#F4F7F9",
        font=dict(color="#13283E", size=13), height=height,
        margin=dict(l=24, r=26, t=50, b=bottom),
        legend=dict(orientation="h", x=0, xanchor="left", y=1.04, yanchor="bottom",
                    title_text="", font=dict(size=11)),
        hoverlabel=dict(bgcolor="#F4F7F9", font_color="#13283E", align="left"),
        hovermode="closest",
    )
    figure.update_xaxes(automargin=True, gridcolor="#DDE7ED")
    figure.update_yaxes(automargin=True, gridcolor="#DDE7ED")
    return figure


def mark_illustrative(figure):
    figure.update_layout(margin=dict(t=figure.layout.margin.t + 34))
    figure.add_annotation(xref="paper", yref="paper", x=1, y=1, xanchor="right", yanchor="bottom",
                          xshift=-2, yshift=39, showarrow=False, text="Illustrative Example",
                          bgcolor="#FFF4DC", bordercolor="#D4AC70", borderpad=4,
                          font=dict(size=10, color="#694821"), captureevents=False)
    return figure


def lines(data, ylabel, percentage=False):
    fig = px.line(data, color_discrete_sequence=PALETTE,
                  labels={"value": ylabel, "variable": "Series", "date": "Session"})
    if percentage:
        fig.update_yaxes(tickformat=".1%")
    return style(fig)


def heatmap(frame, label, symmetric=False, center=None, spec=".2f"):
    z = frame.to_numpy()
    if symmetric:
        limit = max(float(np.max(np.abs(np.nan_to_num(z)))), 1e-12)
        low, high = -limit, limit
    else:
        low, high = None, None
    fig = go.Figure(go.Heatmap(z=z, x=list(frame.columns), y=list(frame.index),
                              zmin=low, zmax=high, zmid=center, colorbar=dict(title=label),
                              colorscale=[[0., "#193A60"], [.5, "#DDEAF0"], [1., "#BF8A42"]],
                              hovertemplate=f"%{{y}} × %{{x}}<br>{label}: %{{z:{spec}}}<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    return style(fig)


def portfolio_points(mu, cov, weights, rf):
    volatility = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", weights, cov, weights), 0.))
    annual_mean = weights @ mu
    sharpe = np.divide(annual_mean - N * periodic_rate(rf), volatility,
                       out=np.full_like(volatility, np.nan), where=volatility > np.sqrt(N) * 1e-12)
    return volatility, annual_mean, sharpe


def allocation_comparison(window, mu, cov, allocations, rf, mar):
    """Display the existing allocations using the same estimator and ratio definitions."""
    daily_target = periodic_rate(mar)
    rows = []
    for name in METHODS:
        w = allocations.get(name)
        values = {str(ticker): None for ticker in window.columns}
        row = {"Method": name, "Status": "Unavailable" if w is None else "Calculated", **values,
               "Annualized arithmetic mean": None, "Annualized volatility": None, "Sharpe": None, "Sortino": None}
        if w is not None:
            sigma, annual_mean, sharpe = portfolio_points(mu, cov, w[None, :], rf)
            excess = window.to_numpy() @ w - daily_target
            downside = np.sqrt(np.mean(np.minimum(excess, 0.) ** 2))
            row.update(dict(zip(values, w)))
            row.update({"Annualized arithmetic mean": annual_mean[0], "Annualized volatility": sigma[0],
                        "Sharpe": sharpe[0],
                        "Sortino": np.sqrt(N) * excess.mean() / downside if downside > 1e-12 else None})
        rows.append(row)
    return pd.DataFrame(rows)


def portfolio_cloud(mu, cov, sampled, envelope, allocations, labels=None, rf=0.):
    labels = list(labels) if labels is not None else [f"Asset {i + 1}" for i in range(len(mu))]
    fig = go.Figure()

    def add(weights, name, mode, **options):
        x, y, sharpe = portfolio_points(mu, cov, weights, rf)
        details = [[f"{ratio:.3f}" if np.isfinite(ratio) else "Undefined",
                    "<br>".join(f"{escape(str(label))}: {value:.2%}" for label, value in zip(labels, w))]
                   for ratio, w in zip(sharpe, weights)]
        fig.add_scatter(
            x=x, y=y, name=name, mode=mode, customdata=details,
            hovertemplate=("<b>%{fullData.name}</b><br>Annualized arithmetic mean: %{y:.2%}"
                           "<br>Annualized volatility: %{x:.2%}<br>Sharpe Ratio: %{customdata[0]}"
                           "<br><br><b>Asset weights</b><br>%{customdata[1]}<extra></extra>"),
            **options,
        )

    add(sampled, "Feasible allocations", "markers", marker=dict(size=6, color="#459CAF", opacity=.48))
    add(envelope, "Solved efficient frontier", "lines+markers",
        line=dict(color="#A16C27", width=3), marker=dict(size=4))
    colors = ["#147A94", "#355A81", "#9C6525", "#41826B"]
    for name, w in allocations.items():
        add(w[None, :], name, "markers", marker=dict(size=12, symbol="diamond", color=colors[METHODS.index(name)]))
    fig.update_xaxes(title_text="Annualized volatility", tickformat=".1%")
    fig.update_yaxes(title_text="Annualized arithmetic mean", tickformat=".1%")
    return style(fig, 500)


def allocations_chart(labels, allocations):
    table = pd.DataFrame(allocations, index=labels).T
    fig = go.Figure()
    for (i, asset) in enumerate(table):
        fig.add_bar(name=asset, x=table[asset], y=table.index, orientation="h",
                    marker_color=PALETTE[i % len(PALETTE)],
                    hovertemplate="%{y}<br>%{fullData.name}: %{x:.2%}<extra></extra>")
    fig.update_layout(barmode="stack", bargap=.44)
    fig.update_xaxes(title_text="Asset weight", tickformat=".0%", range=[0, 1.005], dtick=.25)
    fig.update_yaxes(autorange="reversed", title_text=None, automargin=True)
    # Keep a dedicated band below the percentage axis, including room for wrapped assets.
    legend_rows = (len(table.columns) + 1) // 2
    bottom = 74 + 22 * legend_rows
    style(fig, 295 + bottom, bottom=bottom)
    fig.update_layout(legend=dict(y=-.31, yanchor="top", entrywidth=.48,
                                  entrywidthmode="fraction", traceorder="normal"))
    return fig


def distribution(returns):
    fig = px.histogram(x=returns, nbins=24, color_discrete_sequence=[PALETTE[0]], labels={"x": "Daily return"})
    fig.update_xaxes(tickformat=".1%")
    return style(fig)
