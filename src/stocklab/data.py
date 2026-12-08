"""Strict common-session validation. The supplied exchange calendar is authoritative."""
from dataclasses import dataclass
from io import BytesIO

import numpy as np
import pandas as pd

COLUMNS = {"date", "ticker", "price", "currency", "price_basis"}
BASES = {"total_return_adjusted", "split_adjusted_price"}
MAX_BYTES = 8_000_000
MAX_ASSETS = 30
SESSIONS_PER_YEAR = 252
CURRENCIES = ("USD", "CAD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "HKD", "SGD",
              "CNY", "SEK", "NOK", "DKK", "INR", "KRW", "TWD", "BRL", "MXN", "ZAR")


@dataclass(frozen=True)
class MarketData:
    prices: pd.DataFrame
    currency: str
    basis: str


def read_csv(data: bytes) -> pd.DataFrame:
    if len(data) > MAX_BYTES:
        raise ValueError("Keep each upload at or below 8 MB.")
    try:
        return pd.read_csv(BytesIO(data), dtype=str, encoding="utf-8-sig", keep_default_na=False)
    except (UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise ValueError("Upload a valid UTF-8 CSV with a header.") from exc


def dates(values: pd.Series) -> pd.Series:
    strings = values.astype(str).str.strip()
    if not strings.str.fullmatch(r"\d{4}-\d{2}-\d{2}").all():
        raise ValueError("Use YYYY-MM-DD session dates.")
    result = pd.to_datetime(strings, format="%Y-%m-%d", errors="coerce")
    if result.isna().any():
        raise ValueError("The input contains an invalid date.")
    return result


def validate(prices: pd.DataFrame, calendar: pd.DataFrame) -> MarketData:
    if not COLUMNS <= set(prices) or "date" not in calendar:
        raise ValueError("Price CSV requires date, ticker, price, currency, price_basis. Calendar CSV requires date.")
    if prices.empty or len(calendar) < 3:
        raise ValueError("Supply prices and at least three daily calendar sessions.")
    sessions = pd.DatetimeIndex(dates(calendar["date"]), name="date")
    if sessions.has_duplicates or not sessions.is_monotonic_increasing or (sessions.dayofweek >= 5).any():
        raise ValueError("Calendar must contain unique, increasing Monday–Friday exchange sessions.")
    data = prices.loc[:, sorted(COLUMNS)].copy()
    data["date"] = dates(data["date"])
    for field in ("ticker", "currency", "price_basis"):
        data[field] = data[field].astype(str).str.strip()
    if not data["ticker"].str.fullmatch(r"[A-Z0-9][A-Z0-9._-]{0,19}").all():
        raise ValueError("Use uppercase ticker identifiers with up to 20 letters, digits, dots, dashes or underscores.")
    if not data["currency"].isin(CURRENCIES).all() or data["currency"].nunique() != 1:
        raise ValueError("All prices, including the benchmark, must use one declared supported currency.")
    if data["price_basis"].nunique() != 1 or not set(data["price_basis"]) <= BASES:
        raise ValueError("Use one consistent price_basis: total_return_adjusted or split_adjusted_price.")
    data["price"] = pd.to_numeric(data["price"], errors="coerce")
    if not np.isfinite(data["price"]).all() or (data["price"] <= 0).any():
        raise ValueError("Prices must be finite and strictly positive.")
    if data.duplicated(["date", "ticker"]).any():
        raise ValueError("Duplicate date/ticker key.")
    if data["ticker"].nunique() > MAX_ASSETS:
        raise ValueError("Use at most 30 tickers, including the benchmark.")
    extra = pd.DatetimeIndex(data["date"].unique()).difference(sessions)
    if not extra.empty:
        raise ValueError(f"Price date outside the supplied trading calendar: {extra[0].date()}.")
    panel = data.pivot(index="date", columns="ticker", values="price").reindex(sessions)
    missing = panel.isna().stack()
    if missing.any():
        day, ticker = missing[missing].index[0]
        raise ValueError(f"Missing price for {ticker} on calendar session {day.date()}. No gaps are filled.")
    return MarketData(panel.astype(float), data["currency"].iloc[0], data["price_basis"].iloc[0])


def simple_returns(prices):
    values = prices.pct_change(fill_method=None).iloc[1:]
    if not np.isfinite(values.to_numpy()).all() or (values.to_numpy() <= -1).any():
        raise ValueError("Price ratios exceed the supported finite return range.")
    return values


def log_returns(prices):
    values = np.log(prices).diff().iloc[1:]
    if not np.isfinite(values.to_numpy()).all():
        raise ValueError("Non-finite log returns.")
    return values
