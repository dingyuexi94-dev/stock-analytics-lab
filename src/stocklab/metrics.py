"""Annualized moments, realized performance and historical loss tails."""
import numpy as np
import pandas as pd

from .data import SESSIONS_PER_YEAR


def periodic_rate(annual: float, periods: int = SESSIONS_PER_YEAR) -> float:
    if not np.isfinite(annual) or annual <= -1 or periods < 1:
        raise ValueError("Annual effective rate must exceed −100%; periods must be positive.")
    return float(np.expm1(np.log1p(annual) / periods))


def drawdown(nav: pd.Series) -> pd.Series:
    if nav.empty or not np.isfinite(nav).all() or (nav <= 0).any():
        raise ValueError("NAV must contain positive finite values.")
    return nav / nav.cummax() - 1


def historical_tail(returns, confidence: float = .95) -> tuple[float, float]:
    """Empirical loss quantile and mean of exactly the worst tail mass."""
    values = np.asarray(returns, dtype=float)
    if values.ndim != 1 or not values.size or not np.isfinite(values).all() or not 0 < confidence < 1:
        raise ValueError("Provide finite daily returns and a confidence level strictly between 0 and 1.")
    losses = np.sort(-values)
    rank = min(len(losses) - 1, int(np.ceil(confidence * len(losses) - 1e-12)) - 1)
    var = losses[max(0, rank)]
    mass = (1 - confidence) * len(losses)
    whole = min(len(losses) - 1, int(np.floor(mass + 1e-12)))
    top = losses[::-1]
    tail_sum = top[:whole].sum() + max(0., mass - whole) * top[whole]
    return float(var), float(tail_sum / mass)


def performance(nav: pd.Series, rf: float = 0., mar: float = 0., confidence: float = .95) -> dict:
    dd = drawdown(nav)
    r = nav.pct_change(fill_method=None).iloc[1:].to_numpy()
    if len(r) < 2:
        raise ValueError("At least two realized returns are required.")
    n = SESSIONS_PER_YEAR
    downside = np.sqrt(np.mean(np.minimum(r - periodic_rate(mar), 0) ** 2))
    sigma = np.std(r, ddof=1)
    elapsed = (nav.index[-1] - nav.index[0]).days
    if elapsed <= 0:
        raise ValueError("NAV must span increasing dates.")
    var, es = historical_tail(r, confidence)
    return {"Total return": nav.iloc[-1] / nav.iloc[0] - 1,
            "CAGR": np.expm1(np.log(nav.iloc[-1] / nav.iloc[0]) * 365.2425 / elapsed),
            "Annual volatility": sigma * np.sqrt(n), "Maximum drawdown": dd.min(),
            "Sharpe": np.sqrt(n) * (r.mean() - periodic_rate(rf)) / sigma if sigma > 1e-12 else None,
            "Sortino": np.sqrt(n) * (r.mean() - periodic_rate(mar)) / downside if downside > 1e-12 else None,
            "Historical VaR": var, "Expected shortfall": es, "Daily observations": len(r)}


def concentration(weights) -> float:
    weights = np.asarray(weights, dtype=float)
    if not np.isfinite(weights).all() or (weights < 0).any() or not np.isclose(weights.sum(), 1):
        raise ValueError("Use fully allocated long-only weights.")
    return float(weights @ weights)


def stress(weights, shocks) -> float:
    w, s = np.asarray(weights, dtype=float), np.asarray(shocks, dtype=float)
    concentration(w)
    if w.shape != s.shape or not np.isfinite(s).all() or (s < -1).any():
        raise ValueError("Provide one finite shock of at least −100% per asset.")
    return float(w @ s)
