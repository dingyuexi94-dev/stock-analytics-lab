# Methodology and limitations

## Market analysis

Daily simple return is $P_t/P_{t-1}-1$. Daily log return is $\log P_t-\log P_{t-1}$. A simple return series compounds as $\prod_t(1+r_t)-1$. SMA is a trailing arithmetic mean of closes. Rolling volatility is the sample standard deviation of daily simple returns in a trailing full window times $\sqrt{252}$. Portfolio covariance uses the sample covariance times 252.

Annual arithmetic mean is 252 times the sample mean. This quantity describes estimation inputs for the portfolio chart; realized CAGR uses final/initial NAV and elapsed calendar days divided by 365.2425. The annual risk-free rate and annual minimum acceptable return (MAR) are effective rates. Their daily equivalent is $(1+r_{\rm annual})^{1/252}-1$. The frequency assumptions are fixed and explicit. Deviations from regular sessions, or serial dependence, limit the interpretation of square-root scaling.

## Portfolio optimization

Weights obey $l_i \le w_i \le u_i$, $0 \le l_i \le u_i \le 1$, and $\sum_i w_i=1$. Feasibility requires $\sum l_i \le 1 \le \sum u_i$. Equal Weight is shown only when the exact equal allocation is feasible.

Given annualized arithmetic means $\mu$ and sample covariance $\Sigma$, expected return is $w^\top\mu$, variance is $w^\top\Sigma w$, and volatility is its square root. The cloud shuffles asset order with seed 4710 and samples each remaining feasible interval before assigning the residual. It is a reproducible visualization, with no claim of uniform sampling or investment probabilities.

The efficient frontier solves a separate constrained minimum-variance problem for each of 28 target-return points between the global minimum-variance portfolio and a linear-programming maximum-return endpoint. A degenerate one-return range is a single point. Solver status and post-solve feasibility are checked. Singular or ill-conditioned sample covariance is rejected, using a smallest/largest eigenvalue threshold of $10^{-10}$. There is no hidden ridge adjustment.

For a ratio objective the daily excess vector is the mean return minus the selected daily hurdle (risk-free for Sharpe; MAR for Sortino). The solver first establishes that a positive numerator is attainable. It then rescales weights to fix a positive numerator and minimizes the risk denominator squared under transformed linear bounds. Sharpe uses covariance; Sortino uses the mean squared negative part of daily returns below MAR, averaged over **all** observations. The solution is normalized back to fully invested weights. If positive excess is infeasible, the ratio denominator is zero, or the solver fails feasibility, the app reports the case. It does not attempt to rank all-negative ratio portfolios.

Asset $i$ contributes $w_i(\Sigma w)_i/\sigma_p$ to annual volatility. Signed contributions sum to portfolio volatility and can be negative for hedging assets. The heatmap and frontier use the displayed estimation window; their moments need not hold in the evaluation sample.

## Chronological evaluation

The SMA windows are fixed by the user before evaluation. The requested first decision date separates indicator warm-up from the replay. Changing those parameters after inspecting the same evaluation window is selection bias. The rolling portfolio engine fits on the fixed number of daily returns ending at decision close t, including information observable at that close, then advances by the specified number of sessions. It stops and reports the date of any failed fit.

The order from close t is executed at close t+1, after the existing portfolio earns the t to t+1 return. The new weights earn returns from t+1 to t+2 onward. Between trades, the holdings drift naturally. Closing post-trade allocations satisfy the bounds; drifting allocations between trades may exceed them. A scheduled rebalance with little or no trade is still a decision record. There is no earlier execution and no forced liquidation at the end.

For pre-trade value $V$, risky holdings $h$, cost rate $c$ and target risky weights $w$, the post-cost value $V'$ solves $V' + c\sum_i |w_i V'-h_i| = V$. The remaining target share is zero-yield cash. The trade table reports turnover as half the sum of absolute changes in pre-trade and target weights, including cash; the actual fee is charged on risky notional only. A selected benchmark enters at the same first execution close, pays its entry fee, and then holds. NAV starts at one at the prior close, so the first realized return includes entry costs.

Adjusted-price returns and next-close fills are simplified accounting. No spread model, taxes, borrowing, financing, market impact, dividends beyond the declared price basis, delisted-ticker correction or point-in-time universe construction is provided. The same instrument can have different adjustment histories across vendors. Import a properly sourced closed universe and interpret the results as retrospective. A future-price perturbation test checks that earlier signals, holdings and NAV do not change.

## Risk and valuation

Drawdown is NAV divided by its running maximum minus one. Sharpe uses average daily excess divided by sample standard deviation, multiplied by $\sqrt{252}$. Sortino uses daily mean return in excess of daily MAR divided by the root mean squared shortfall, also scaled by $\sqrt{252}$. A zero denominator is shown as missing. HHI is the sum of squared allocation shares and can include cash. Stress applies a fixed one-step return shock to each displayed weight, with no rebalancing or correlation inference.

Historical loss is $L=-r$. VaR is the inverse empirical distribution quantile at confidence $\alpha$. Expected shortfall averages precisely the worst $(1-\alpha)$ sample mass, with fractional boundary weight when needed. A negative loss quantile is possible on a sample of gains. These are one-session realized loss descriptions; an entry fee can affect the sample. Small samples, regime changes and ties limit inference.

NPV places the initial cash flow at t=0. CAPM is $r_f+\beta(E[R_m]-r_f)$. The Gordon DDM uses next year's dividend divided by $r-g$. The EPS/P/E grid is the outer product of positive EPS and positive multiples. FCFF is discounted at WACC, with terminal value $FCFF_n(1+g)/(WACC-g)$ at year n. Discount terminal value to t=0, sum it with discounted forecasts, add cash, subtract debt and divide by diluted shares. The app requires positive terminal FCFF and a minimum positive discount-growth spread of 10 bps. It does not calculate WACC, estimate future EPS or convert currencies.

The illustrative series and Notebook are original mathematical examples. They do not represent market performance or recreate a course project. The outputs are research and teaching calculations, not investment recommendations.
