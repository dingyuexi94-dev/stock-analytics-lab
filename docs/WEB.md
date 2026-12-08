# Beyond the Market | Browser edition

The files in this directory are a standalone, static implementation of the Stock & Portfolio Analytics Lab. It opens an explicitly labeled original mathematical illustration. Data, workspaces, and analytics stay in browser memory. Choosing **Upload CSV** reads both files locally without transmitting them.

## Preview and publish

From the repository root:

~~~sh
python -m http.server 8000 --bind 127.0.0.1 --directory docs
~~~

Open `http://127.0.0.1:8000/`. This command only serves files for local preview. Use an HTTP or HTTPS URL when testing module workers.

For GitHub Pages, configure **Settings → Pages → Deploy from a branch**, then select the publishing branch and **/docs**. The entry point is `docs/index.html`; `docs/.nojekyll` preserves the static layout. Resources use relative URLs, so the same files work under a project subpath. The README's Pages URL is pending until the repository owner publishes and verifies the site. [GitHub Pages publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## Calculations and limits

The browser edition follows the [research methodology](methodology.md) and price/calendar schema in the repository's `DATA_SPEC.md`. It uses adjusted closes on the exact supplied calendar, diversified long-only weights, and zero-yield cash between orders. SMA signals and rolling portfolio decisions are made at the current close and trade at the next listed close; transaction costs use risky traded notional. DCF sensitivity varies WACC and perpetual growth around the entered assumptions; invalid spread combinations remain blank.

Optimization, CSV validation, market summaries and chronological replays run in an ES module Web Worker. The JavaScript optimizer uses bounded-simplex projection and converged projected-gradient solves, whereas the Python implementation uses SciPy constrained optimization. For the frontier, a dual search over the return tilt locates independently solved target means; the endpoint minimizes variance on the maximum-return face. For positive Sharpe and Sortino ratios, the solver searches over tilted quadratic variance or squared downside deviation, checking the resulting ratio and feasibility. Infeasible bounds, singular covariance, zero risk denominators, and nonconvergence are reported. The seeded cloud contains feasible sample weights and is not used to fit the frontier.

To keep browser work bounded, this edition supports up to 5,000 sessions, 30 tickers, 8 MB per file, and 150 rolling fits. The numerical suite compares weights, frontier returns and variances, signed risk contributions, all rolling methods, SMA timing, fees, NAV, benchmark, tail risk, and valuation results with the Python implementation on illustrative inputs. The two implementations use different seeded samplers for the cloud; the resulting scatter points need not coincide. Neither edition is investment advice or claims to reproduce course performance.

The bundled Plotly.js 2.35.2 is from the official `plotly.js-dist-min` distribution. Its original license is included at [vendor/LICENSE](vendor/LICENSE). No CDN or data API is used at runtime.

## Verify

With the repository's Python dependencies installed, use Node.js 22 or newer for the parity check:

~~~sh
python -m pytest -q tests docs/tests/test_parity.py
~~~

Install Playwright separately for the browser integration check, and run:

~~~sh
python -m playwright install chromium
python docs/tests/pages_browser.py
~~~

The browser test serves the actual files from a nested project path. It covers the four modules, the worker, original and imported inputs, and a 390 px touch viewport. Use `STOCKLAB_CHROME` to point to an installed Chromium executable. Add `--screenshots` to refresh the display images from the development test session.
