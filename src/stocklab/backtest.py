"""Close-to-close replay with lagged decisions and self-financing execution."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from .data import simple_returns
from .portfolio import solve, OptimizationError


@dataclass(frozen=True)
class Replay:
    nav: pd.Series
    holds: pd.DataFrame
    trades: pd.DataFrame
    benchmark: pd.Series | None = None


def replay(prices: pd.DataFrame, decisions: pd.DataFrame, bps: float) -> Replay:
    if not prices.index.is_monotonic_increasing or prices.index.has_duplicates:
        raise ValueError("Price sessions must be unique and chronologically ordered.")
    if not np.isfinite(bps) or not 0 <= bps <= 1000:
        raise ValueError("Trade cost must be between 0 and 1,000 bps.")
    if (list(decisions.columns) != list(prices.columns) or decisions.empty or
            decisions.index.has_duplicates or not decisions.index.isin(prices.index[:-1]).all()):
        raise ValueError("Each decision must use the exact risky asset columns and have a later execution session.")
    desired = decisions.to_numpy(float)
    if not np.isfinite(desired).all() or (desired < -1e-10).any() or (desired.sum(axis=1) > 1 + 1e-9).any():
        raise ValueError("Decisions must be finite, long-only, and leave nonnegative cash.")
    targets = {prices.index[prices.index.get_loc(day) + 1]: (day, np.maximum(row, 0))
               for day, row in zip(decisions.index, desired)}
    first = min(targets)
    start = prices.index.get_loc(first) - 1
    r = simple_returns(prices)
    positions = np.zeros(prices.shape[1])
    cash = 1.
    nav_rows, holdings, trades = [1.], [np.r_[positions, cash]], []
    fee = bps / 10_000
    for date in prices.index[start + 1:]:
        positions *= 1 + r.loc[date].to_numpy()
        before = cash + positions.sum()
        if date in targets:
            decision_date, target = targets[date]
            if target.sum() > 1:
                target = target / target.sum()
            prior = positions.copy()
            prior_cash = cash
            if fee:
                net = brentq(lambda v: v + fee * np.abs(target * v - prior).sum() - before,
                             0., before, xtol=1e-14)
            else:
                net = before
            positions = target * net
            cash = max(0., 1 - target.sum()) * net
            cost = before - net
            traded = float(np.abs(positions - prior).sum())
            turnover = .5 * (np.abs(target - prior / before).sum() +
                              abs(1 - target.sum() - prior_cash / before))
            trades.append({"Execution close": date, "Signal close": decision_date, "Turnover": turnover,
                           "Risky traded / NAV": traded / before, "Cost / NAV": cost / before,
                           "Cost (NAV units)": cost, **{f"Target {ticker}": v for ticker, v in zip(prices.columns, target)}})
        value = cash + positions.sum()
        if not np.isfinite(value) or value <= 0:
            raise ValueError("Replay produced a nonpositive or non-finite NAV.")
        nav_rows.append(value)
        holdings.append(np.r_[positions, cash] / value)
    index = prices.index[start:]
    return Replay(pd.Series(nav_rows, index=index, name="Strategy"),
                  pd.DataFrame(holdings, index=index, columns=[*prices.columns, "Cash"]),
                  pd.DataFrame(trades).set_index("Execution close"))


def _benchmark(result, reference, cost):
    if reference is None:
        return result
    prices = reference.rename("Benchmark").to_frame()
    decision = pd.DataFrame({"Benchmark": 1.}, index=[result.nav.index[0]])
    nav = replay(prices, decision, cost).nav.rename("Benchmark")
    return Replay(result.nav, result.holds, result.trades, nav)


def sma_decisions(series, short, long, start):
    if not 1 <= short < long:
        raise ValueError("Short SMA window must be strictly below the long window.")
    fast, slow = series.rolling(short).mean(), series.rolling(long).mean()
    signal = (fast > slow).astype(float).where(slow.notna()).iloc[:-1]
    eligible = signal.loc[signal.index >= start].dropna()
    if eligible.empty:
        raise ValueError("No eligible decision close after SMA warm-up and before the final session.")
    return eligible[eligible.ne(eligible.shift())].to_frame(series.name)


def sma_replay(series, short, long, start, bps, reference=None):
    result = replay(series.to_frame(), sma_decisions(series, short, long, start), bps)
    return _benchmark(result, reference, bps)


def rolling_decisions(prices, bounds, method, lookback, every, rf=0., mar=0.):
    r = simple_returns(prices)
    if lookback <= prices.shape[1] or every < 1 or len(r) < lookback + 2:
        raise ValueError("Use more lookback returns than assets, with at least two later sessions.")
    rows = []
    for end in range(lookback - 1, len(r) - 1, every):
        window = r.iloc[end - lookback + 1:end + 1]
        try:
            w = solve(window, bounds, method, rf, mar)
        except OptimizationError as exc:
            raise OptimizationError(f"Decision {r.index[end].date()}: {exc}") from exc
        rows.append((r.index[end], w))
    return pd.DataFrame([w for _, w in rows], index=[day for day, _ in rows], columns=prices.columns)


def rolling_replay(prices, bounds, method, lookback, every, bps, rf=0., mar=0., reference=None):
    decisions = rolling_decisions(prices, bounds, method, lookback, every, rf, mar)
    return _benchmark(replay(prices, decisions, bps), reference, bps)
