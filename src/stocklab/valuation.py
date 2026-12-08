"""Transparent valuation scenarios with explicit domain guards."""
import numpy as np

from .data import CURRENCIES

SPREAD_MIN = .001


def check_finite(*values):
    if not np.isfinite(values).all():
        raise ValueError("Enter finite inputs.")


def check_spread(rate, growth):
    check_finite(rate, growth)
    if growth <= -1 or rate - growth < SPREAD_MIN - 1e-12:
        raise ValueError("Growth must exceed −100%, and discount rate must exceed growth by at least 0.10 percentage points.")
    if rate <= -1:
        raise ValueError("Discount rate must exceed −100%.")


def same_currency(*currencies):
    if not currencies or any(c not in CURRENCIES for c in currencies) or len(set(currencies)) != 1:
        raise ValueError("Use the same supported currency for every monetary input; no FX conversion is applied.")


def pe_sensitivity(eps, multiple):
    eps, multiple = np.asarray(eps, float), np.asarray(multiple, float)
    if eps.ndim != 1 or multiple.ndim != 1 or not eps.size or not multiple.size:
        raise ValueError("Provide a nonempty EPS range and P/E range.")
    check_finite(eps)
    check_finite(multiple)
    if (eps <= 0).any() or (multiple <= 0).any():
        raise ValueError("P/E scenarios require positive EPS and positive multiples.")
    return np.outer(eps, multiple)


def capm(rf, beta, premium):
    check_finite(rf, beta, premium)
    return rf + beta * premium


def ddm(next_dividend, discount, growth):
    check_finite(next_dividend)
    check_spread(discount, growth)
    if next_dividend < 0:
        raise ValueError("Next-year dividend must be nonnegative.")
    return next_dividend / (discount - growth)


def npv(cash_flows, rate):
    values = np.asarray(cash_flows, float)
    check_finite(values)
    check_finite(rate)
    if values.ndim != 1 or len(values) < 2 or rate <= -1:
        raise ValueError("Provide t=0 and at least one future flow, with rate above −100%.")
    result = np.sum(values / (1 + rate) ** np.arange(len(values)))
    check_finite(result)
    return float(result)


def dcf(fcff, wacc, growth, cash, debt, shares, flow_currency, bridge_currency):
    values = np.asarray(fcff, float)
    check_finite(values)
    check_finite(cash, debt, shares)
    same_currency(flow_currency, bridge_currency)
    check_spread(wacc, growth)
    if values.ndim != 1 or not len(values) or values[-1] <= 0 or min(cash, debt) < 0 or shares <= 0:
        raise ValueError("Use at least one forecast, positive terminal-year FCFF and shares, and nonnegative cash/debt.")
    periods = np.arange(1, len(values) + 1)
    pv_flows = values / (1 + wacc) ** periods
    terminal = values[-1] * (1 + growth) / (wacc - growth)
    pv_terminal = terminal / (1 + wacc) ** len(values)
    enterprise = pv_flows.sum() + pv_terminal
    equity = enterprise + cash - debt
    check_finite(enterprise, equity, equity / shares)
    return {"pv_flows": pv_flows, "terminal_value": terminal, "pv_terminal": pv_terminal,
            "enterprise": enterprise, "cash": cash, "debt": debt, "equity": equity,
            "shares": shares, "per_share": equity / shares}
