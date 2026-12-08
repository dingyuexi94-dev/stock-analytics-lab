"""Long-only bounded allocation, ratio optimization and an independent frontier."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linprog, minimize

from .data import SESSIONS_PER_YEAR as N
from .metrics import periodic_rate

METHODS = ("Equal Weight", "Minimum Variance", "Maximum Sharpe", "Maximum Sortino")
TOL = 2e-7


class OptimizationError(ValueError):
    """A portfolio problem cannot produce an auditable allocation."""


@dataclass(frozen=True)
class Bounds:
    lower: np.ndarray
    upper: np.ndarray

    @classmethod
    def make(cls, lower, upper):
        lo, hi = np.asarray(lower, float), np.asarray(upper, float)
        if (lo.ndim != 1 or hi.shape != lo.shape or len(lo) < 2 or
                not np.isfinite(lo).all() or not np.isfinite(hi).all() or
                (lo < 0).any() or (hi > 1).any() or (lo > hi).any() or
                lo.sum() > 1 + 1e-12 or hi.sum() < 1 - 1e-12):
            raise OptimizationError("Infeasible long-only bounds. Each lower bound must be ≤ its upper bound, and the sums must bracket 100%.")
        return cls(lo.copy(), hi.copy())

    def contains(self, w):
        return (np.asarray(w).shape == self.lower.shape and np.isfinite(w).all()
                and abs(sum(w) - 1) <= TOL and (w >= self.lower - TOL).all() and (w <= self.upper + TOL).all())

    def seed(self):
        capacity = self.upper - self.lower
        remaining = 1 - self.lower.sum()
        if capacity.sum() <= 1e-12:
            return self.lower.copy()
        return self.lower + capacity * (remaining / capacity.sum())

    def scipy(self):
        return list(zip(self.lower, self.upper))


def moments(returns: pd.DataFrame):
    values = returns.to_numpy(dtype=float)
    if values.shape[0] <= values.shape[1] or values.shape[1] < 2 or not np.isfinite(values).all():
        raise OptimizationError("Use finite returns for at least two assets and more observations than assets.")
    mu = values.mean(axis=0) * N
    cov = np.cov(values, rowvar=False, ddof=1) * N
    eigen = np.linalg.eigvalsh(cov)
    if eigen[-1] <= 1e-18 or eigen[0] <= eigen[-1] * 1e-10:
        raise OptimizationError("Singular or ill-conditioned covariance. Remove constant or duplicate series, or use a suitable longer sample.")
    return mu, cov


def _maximum_return(coeff, bounds):
    fit = linprog(-coeff, A_eq=np.ones((1, len(coeff))), b_eq=[1.], bounds=bounds.scipy(), method="highs")
    if not fit.success or not bounds.contains(fit.x):
        raise OptimizationError("Could not find a feasible return endpoint.")
    return fit.x


def _minimum_variance(cov, bounds, start, mu=None, target=None):
    scale = np.max(np.diag(cov))
    matrix = cov / scale
    ones = np.ones(len(start))
    constraints = [{"type": "eq", "fun": lambda w: w.sum() - 1, "jac": lambda w: ones}]
    if target is not None:
        unit = max(np.max(np.abs(mu - target)), 1e-12)
        coef = (mu - target) / unit
        constraints.append({"type": "eq", "fun": lambda w: coef @ w, "jac": lambda w: coef})
    fit = minimize(lambda w: w @ matrix @ w, start, jac=lambda w: 2 * matrix @ w,
                   bounds=bounds.scipy(), constraints=constraints, method="SLSQP",
                   options={"ftol": 1e-12, "maxiter": 500})
    if not fit.success or not bounds.contains(fit.x) or target is not None and abs(coef @ fit.x) > 1e-6:
        raise OptimizationError(f"Variance solver failed its status or constraint checks ({fit.message}).")
    return fit.x


def _ratio(returns, cov, bounds, hurdle, downside):
    """Convex scale transformation y = w / scaled positive excess."""
    ordered = returns.to_numpy(float)
    centered = ordered - hurdle
    excess = centered.mean(axis=0)
    best = _maximum_return(excess, bounds)
    maximum = float(excess @ best)
    if maximum <= 1e-10:
        raise OptimizationError("No feasible positive excess return at this hurdle; this positive-ratio solver does not rank negative ratios.")
    coef = excess / maximum
    start = best / (coef @ best)
    ident = np.eye(len(coef))
    lower = ident - bounds.lower[:, None]
    upper = bounds.upper[:, None] - ident
    inequalities = np.vstack((lower, upper))
    constraints = [
        {"type": "eq", "fun": lambda y: coef @ y - 1, "jac": lambda y: coef},
        {"type": "ineq", "fun": lambda y: inequalities @ y, "jac": lambda y: inequalities},
    ]
    if downside:
        matrix = centered / max(np.std(centered), 1e-12)

        def loss(y):
            shortfall = np.minimum(matrix @ y, 0)
            return np.mean(shortfall ** 2), 2 * (matrix.T @ shortfall) / len(shortfall)
    else:
        matrix = cov / np.max(np.diag(cov))

        def loss(y):
            return y @ matrix @ y, 2 * matrix @ y

    fit = minimize(loss, start, jac=True, constraints=constraints, bounds=[(0., None)] * len(start),
                   method="SLSQP", options={"ftol": 1e-11, "maxiter": 700})
    if not fit.success or not np.isfinite(fit.x).all() or fit.x.sum() <= 0 or abs(coef @ fit.x - 1) > 1e-6:
        raise OptimizationError(f"Ratio solver failed its status or normalization checks ({fit.message}).")
    w = fit.x / fit.x.sum()
    if not bounds.contains(w):
        raise OptimizationError("Ratio solution violates the weight constraints.")
    denominator = (np.sqrt(np.mean(np.minimum(centered @ w, 0) ** 2)) if downside
                   else np.sqrt(w @ cov @ w / N))
    if denominator <= 1e-10:
        raise OptimizationError("The optimal ratio has a zero or numerically negligible risk denominator.")
    return w


def solve(returns, bounds, method, rf=0., mar=0.):
    if returns.shape[1] != len(bounds.lower):
        raise OptimizationError("Weight bounds must match the asset columns.")
    if method == "Equal Weight":
        w = np.full(returns.shape[1], 1 / returns.shape[1])
        if not bounds.contains(w):
            raise OptimizationError("Equal Weight is infeasible under these bounds.")
        return w
    _, cov = moments(returns)
    if method == "Minimum Variance":
        return _minimum_variance(cov, bounds, bounds.seed())
    if method == "Maximum Sharpe":
        return _ratio(returns, cov, bounds, periodic_rate(rf), False)
    if method == "Maximum Sortino":
        return _ratio(returns, cov, bounds, periodic_rate(mar), True)
    raise OptimizationError("Unknown allocation method.")


def sample_weights(bounds: Bounds, count=500, seed=4710):
    if count < 1:
        raise ValueError("Cloud needs at least one weight vector.")
    rng = np.random.default_rng(seed)
    rows = np.empty((count, len(bounds.lower)))
    for weights in rows:
        order = rng.permutation(len(weights))
        remaining = 1.
        for i, idx in enumerate(order):
            others = order[i + 1:]
            a = max(bounds.lower[idx], remaining - bounds.upper[others].sum())
            b = min(bounds.upper[idx], remaining - bounds.lower[others].sum())
            weights[idx] = a + max(0., b - a) * rng.random()
            remaining -= weights[idx]
        if not bounds.contains(weights):
            raise OptimizationError("Cloud sampling produced a vector outside tolerance.")
    return rows


def frontier(mu, cov, bounds, points=28):
    """Solve one minimum-variance program per attainable efficient return."""
    start = _minimum_variance(cov, bounds, bounds.seed())
    end = _maximum_return(mu, bounds)
    if abs(mu @ (end - start)) <= 1e-10:
        return start[None, :]
    return np.array([start if t == 0 else _minimum_variance(
        cov, bounds, (1 - t) * start + t * end, mu, mu @ ((1 - t) * start + t * end))
        for t in np.linspace(0., 1., points)])


def risk_contributions(weights, cov):
    w = np.asarray(weights, float)
    variance = w @ cov @ w
    if not np.isfinite(variance) or variance <= 1e-18:
        raise OptimizationError("Risk contribution is undefined at zero volatility.")
    return w * (cov @ w) / np.sqrt(variance)
