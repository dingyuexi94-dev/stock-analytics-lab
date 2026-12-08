![Beyond the Market — Stock & Portfolio Analytics Lab](assets/banner.svg)

# Beyond the Market

**Live Demo:** [GitHub Pages browser edition](docs/WEB.md) · Pages URL pending publication. [Streamlit Community Cloud edition](#deploy-to-streamlit-community-cloud) · live URL pending.

**Stock & Portfolio Analytics Lab** is a local Streamlit workspace for understanding what prices, portfolio constraints, and financial assumptions imply. It combines day-by-day strategy replay, mathematical optimization, valuation sensitivity, and realized risk review.

This project integrates concepts from financial mathematics, computational finance, portfolio optimization, and investment analysis. It applies return measurement, discounted cash flow valuation, constrained asset allocation, and quantitative risk assessment within an interactive analytical framework. All implementations, illustrative datasets, visualizations, and tests were independently developed. The project does not reproduce historical course results or include proprietary datasets, course materials, or personal investment records.

## Workflow

![Input validation, market analysis, allocation and valuation, and chronological replay](assets/workflow.svg)

| Module | What you can investigate |
| --- | --- |
| **Market Intelligence** | Validate prices against a separate session calendar, inspect simple and log returns, SMA, rolling volatility and cross-asset relationships, then evaluate a lagged SMA rule against a benchmark. |
| **Portfolio Optimizer** | Compare a seeded feasible cloud with an independently solved frontier, review bounded Equal Weight, Minimum Variance, Maximum Sharpe and Maximum Sortino allocations, decompose volatility, and run a rolling evaluation. |
| **Valuation Studio** | Change assumptions in EPS × P/E, DDM, NPV, CAPM or FCFF DCF and inspect scenario values and the enterprise-to-equity bridge. |
| **Risk & Performance** | Review realized NAV, return distribution, benchmark, CAGR, drawdown, ratios, loss tails, traded costs, weight drift and instantaneous asset shocks. |

## Application preview

The default landing view opens the labeled original mathematical example. Switching to **Upload CSV** shows the empty upload workspace. The optimizer, allocation comparison, valuation and risk screenshots are actual application captures using **original illustrative mathematical inputs**. The series do not describe traded securities or actual investment performance.

![Default Market Intelligence view with a labeled mathematical example](assets/app-example.png)

![Upload workspace before importing custom files](assets/app-empty.png)

![Illustrative risk-return allocation cloud and solved efficient frontier](assets/app-optimizer.png)

![Four estimated portfolio allocations and signed volatility contributions](assets/app-allocations.png)

![Illustrative FCFF valuation scenario](assets/app-valuation.png)

![Realized metrics for an illustrative mathematical replay](assets/app-risk.png)

## Timing and assumptions

A signal uses data through its decision close and executes at the **next listed close**. The trade earns no return from the interval that ends at execution. Holding weights drift between trades, and transaction fees are applied to actual risky notional. The benchmark enters at the same first execution close and then holds.

The optimizer uses one common daily panel, annualized arithmetic means and annualized sample covariance. The seeded portfolio cloud samples feasible long-only allocations. Hover over a point to inspect asset weights, annualized arithmetic mean, annualized volatility, and Sharpe. The efficient frontier solves minimum variance independently at each target return. A shared estimation-window table compares Equal Weight, Minimum Variance, Maximum Sharpe, and Maximum Sortino. Signed per-asset contributions sum to portfolio volatility. Figures generated in illustrative mode carry an **Illustrative Example** label. Sharpe uses daily excess over the geometrically converted risk-free rate. Sortino uses all observations in its daily downside-deviation denominator. See the [data specification](DATA_SPEC.md) and [methodology](docs/methodology.md) for formulas, validation details and solver limitations.

## Browser edition on GitHub Pages

The independent static app in `docs/` starts with the original **Illustrative Example** and accepts private, local CSV input. All four modules run in the browser, with bounded optimization and replay on a Web Worker. It uses vendored Plotly.js and needs no Streamlit server, market feed or API key. The Python application remains a separate runnable edition.

In **Settings → Pages**, choose **Deploy from a branch** and the **/docs** folder on your publishing branch. After GitHub reports a successful deployment, replace the Pages placeholder at the top with the verified URL. See the [browser edition guide](docs/WEB.md) for local preview, numeric parity tests and nested-path browser tests.

## Run locally

Python 3.13 was used for verification. From the project directory in PowerShell:

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
~~~

On macOS or Linux activate with `source .venv/bin/activate`. Open the local address printed by Streamlit. Upload a prices CSV and an independent exchange session calendar, then select **Validate files**. The default **Illustrative Example** uses original teaching inputs generated by the app. Choose **Upload CSV** to replace them with your own files. No downloads or API keys are needed. **Valuation Studio** can run independently of the market CSVs.

The stack uses NumPy, pandas and SciPy for calculations, Streamlit and Plotly for the interface, and pytest for tests.

## Deploy to Streamlit Community Cloud

1. Place the release contents in the GitHub repository root. Keep the paths for `app.py`, `requirements.txt`, `src/stocklab/`, and `.streamlit/config.toml` intact.
2. In Community Cloud, choose the repository and branch, and use `app.py` as the main file path. In **Advanced settings**, select **Python 3.13**, the version used for verification.
3. Leave Secrets empty. Community Cloud installs the pinned dependencies from `requirements.txt`. The repository config leaves the listen address and port to the hosting environment.
4. After deployment, verify the labeled example in a fresh session and replace the Live Demo placeholder above with the working app URL. [Official deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## Notebook and tests

Run [financial_methods.ipynb](notebooks/financial_methods.ipynb) with Jupyter in the project environment. Install Jupyter separately if needed. The notebook checks hand-computable compounding, effective rates, portfolio weights, loss tails and valuation inputs. It uses no external datasets and ships without saved outputs.

~~~sh
python -m pytest -q
~~~

The suite covers date and price validation, return compounding, rate conversion, a two-asset minimum-variance solution, bounded samples, loss signs and fractional ES, valuation guards, trade costs, and prefix invariance when future prices change.

Local verification on Python 3.13 passed **30 unit tests** and a Chromium run of all four modules. The browser run checked invalid and valid CSV imports, feasible weights and frontier rendering, both replays, DCF parameter changes, and the risk charts. The independent Notebook also executed successfully without saving outputs.

For optional Chromium verification, start Streamlit on port 8501, install Playwright separately and run `python tests/browser_check.py`. Use `--url` for another loopback port. Set `STOCKLAB_CHROME` to reuse a local Chromium executable, or run `python -m playwright install chromium`. Add `--screenshots` to refresh the illustrated captures.

## Limits and privacy

This is a research and teaching tool. Retrospective replays are sensitive to parameter selection, calendar provenance, corporate-action adjustments, survivorship, and execution assumptions. The suite checks for future-price contamination from the implemented calculations. It cannot detect all biases in uploaded data or in a user's selection of inputs. VaR and ES describe historical one-session losses in the replay; valuation outputs are conditional scenarios. The first release does not include MVSK optimization.

Uploads go to the configured Streamlit server and are held in the session for analysis. In a hosted deployment that server is remote. Use the example on public deployments or run locally for private or licensed inputs. The project includes no independently hosted data feed, persistence service, or account integration.

## Layout

~~~text
app.py / .streamlit/         Interface and loopback configuration
src/stocklab/               Validation, optimization, replay, risk and charts
notebooks/                  Independent mathematical examples
tests/                      Formula tests and optional Chromium checks
assets/                     Original SVGs and application screenshots
DATA_SPEC.md / docs/        Input contracts, methods and limitations
~~~
