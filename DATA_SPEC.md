# Data specification

## Daily prices

Upload a UTF-8 CSV (a BOM is accepted) with a header and the following required columns. The browser sends files only to the running Streamlit server. The project does not include market data, account data or API credentials.

| Field | Contract |
| --- | --- |
| `date` | Exchange-local session date, exactly YYYY-MM-DD. One close per ticker per session. |
| `ticker` | Case-sensitive uppercase identifier, 1–20 characters, using letters, digits, periods, underscores or hyphens. |
| `price` | Finite, strictly positive close or adjusted close using the declared basis. |
| `currency` | Supported currency codes are USD, CAD, EUR, GBP, JPY, CHF, AUD, NZD, HKD, SGD, CNY, SEK, NOK, DKK, INR, KRW, TWD, BRL, MXN and ZAR. All assets and the benchmark must use the same currency because the app performs no FX conversion. |
| `price_basis` | Either `total_return_adjusted` for a consistently sourced, dividend-and-split-adjusted series or `split_adjusted_price` for a split-adjusted series excluding dividend return. Use one basis across all series. Raw, unverifiable and mixed bases are outside the contract. |

Header names are case-sensitive. Additional columns are ignored. A date/ticker pair must be unique. The application sorts the price panel by the independent supplied session order.

## Session calendar

Use a separate UTF-8 CSV with a `date` column, sorted ascending and containing every expected daily session for the exact sample window. Use the relevant exchange's official calendar, including exceptional closures. This release supports a common Monday–Friday session calendar. A market with Sunday trading or a cross-market union of holidays requires a different policy.

Every ticker must contain every listed date and no date outside the calendar. No prices are carried forward, and gaps are not silently dropped. The app cannot independently verify that an omitted date was an exchange holiday or that provided adjustment labels match a vendor's method. A weekday list copied from incomplete quotes is not an independent market calendar. The original classroom illustration uses business weekdays, which it treats as its own synthetic session calendar.

The benchmark is an optional ticker covering the same sessions and price basis. With a selected benchmark, the app excludes it from the investable asset set. If no benchmark is selected, the benchmark plots are omitted. The upload limit is 8 MB per file and 30 tickers including the benchmark.

## Units and clocks

All price observations are closing values. An indicator or fit at date t can use the t close. Any associated trade executes at the next listed close. Exposure from a newly traded position begins after that close. There is no intraday or next-open fill simulation.

Simple returns, ratios and rates are decimals internally. Displays marked (%) scale by 100. A transaction cost of 10 bps is 0.001 per unit of risky traded notional. Cash earns zero in the replay; the risk-free input is used for risk-adjusted evaluation.

Valuation forms have their own currency inputs. FCFF, cash and debt are entered in **millions of a common currency**, diluted share count is in **millions of shares**, and the output is in currency units per share. NPV flows share a user-chosen monetary unit. CAPM, WACC, discount rates and terminal growth percentages are annual.
