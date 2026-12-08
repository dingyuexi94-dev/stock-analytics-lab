"""Deterministic, original classroom inputs. No market or course data."""
import numpy as np
import pandas as pd


def illustrative_csvs() -> tuple[bytes, bytes]:
    days = pd.bdate_range("2024-01-02", periods=155)
    t = np.arange(len(days))
    changes = {
        "LAB-A": .0009 + .009 * np.sin(t * .35) + .003 * np.cos(t * .17),
        "LAB-B": .0007 + .006 * np.sin(t * .21 + 1) + .004 * np.cos(t * .31),
        "LAB-C": .00065 + .005 * np.sin(t * .45 + 2) + .004 * np.cos(t * .11),
        "LAB-BENCH": .0007 + .006 * np.sin(t * .27) + .002 * np.cos(t * .14),
    }
    columns = {"date": days.strftime("%Y-%m-%d")}
    prices = pd.concat([
        pd.DataFrame({**columns, "ticker": ticker, "price": 100 * np.exp(np.cumsum(path)),
                      "currency": "USD", "price_basis": "split_adjusted_price"})
        for ticker, path in changes.items()
    ], ignore_index=True)
    return prices.to_csv(index=False).encode(), pd.DataFrame(columns).to_csv(index=False).encode()
