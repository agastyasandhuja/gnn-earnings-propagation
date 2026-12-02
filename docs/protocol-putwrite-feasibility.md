# One cash-secured index put-writing feasibility screen

Recorded before downloading or calculating the daily PUT series. Official factsheet and an incidental secondary search result have already exposed some historical summary returns. This is development research, not a sealed holdout. Do not scan other Cboe strategies, expiries or strike rules to rescue a failure.

## Mechanism and sources

Investigate exactly the Cboe S&P 500 PutWrite Index (PUT): monthly at-the-money SPX puts backed by Treasury bills, held to cash settlement. This separately published strategy tests compensation for option downside risk. It is not the reverse of our failed staples straddles and does not establish that our small volatility forecasting improvement transfers to index options.

Use the official [methodology](https://cdn.cboe.com/resources/indices/governance/Cboe_SP_500_PutWrite_Indices_Methodology.pdf) and [daily history](https://cdn.cboe.com/api/global/us_indices/daily_prices/PUT_History.csv). The current methodology says launch June20,2007. Begin monthly returns July2007, requiring a June2007 month-end anchor, and end December2025 to match the cached July2026 Global-q market and Treasury-bill release. Do not score 2026 or prelaunch history. Retain source revisions, original hashes and acquisition dates. Reject missing/duplicate/nonpositive levels and missing months; do not forward-fill.

PUT uses the highest available strike at or below the last index value before11:00ET on the roll date; deemed entry is11:30–12:00 trade VWAP with a bid fallback when there are no trades. Daily marks are quote midpoints. Expiration is the special opening quotation, not an ordinary closing price. These are source index conventions, not verified personal fills. Methodology versions may differ historically; current documentation is not proof of immutable historical rules.

## Fixed comparison

Use July2007–December2014 solely as earlier postlaunch context and beta-training period, January2015–December2025 as the fixed recent period, and July2007–December2025 as all-postlaunch context. Retain2008 and2020 crashes. Build month-end PUT returns from daily levels. Match the cached `q5_factors_monthly_2025.csv` by calendar month, dividing the published percent factors once. Its market benchmark is broad US equity, not exactly S&P500; label this mismatch.

Fit one intercept-plus-market OLS regression of gross PUT-minus-bills on the broad-market excess factor in the training period. Freeze the estimated market coefficient clipped to[0,1] as the monthly-rebalanced stock/cash benchmark weight for all periods; do not refit it after2014. Report unconstrained estimate and clipping. Benchmark return is bills plus this fixed weight times market excess. Also show full market and bills. Neither benchmark includes fund fees, taxes or measured trading friction.

Report source index returns and fixed additional annual wealth haircuts of0.25% (primary) and1.00% (stress), applied each month as `(1+index_return)*(1-annual_haircut)**(1/12)-1`. These are sensitivity assumptions, not measured costs, executable bid fills or actual margin/collateral funding. The published series already includes collateral interest; do not add it again. Cash-secured does not remove major losses. Index fractions ignore whole-contract sizing and account capacity.

For all three periods report CAGR, total return, month-end drawdown, annualized monthly volatility, excess-over-bills Sharpe and every calendar-year return. Report source-index daily drawdown separately. On the recent period use5000 paired12-month moving-block draws, seed17, to estimate annualized mean differences of primary return against bills and the frozen-beta benchmark, and contemporaneous market-regression intercept. One-sided98.3333% lower bounds must all exceed zero (three local comparisons), and primary recent CAGR must beat both benchmarks to become a numerical research candidate. This local adjustment does not cover all project-wide searching. Retain all comparisons and costs, no choosing a cheaper cost case or period.

Independent replay of source monthly returns, beta, wealth and comparison calculations is required. Passing this screen cannot complete the goal: reconstruct actual timestamped option contracts, bid-side premiums, SOQ settlement, collateral, fees, whole contracts and risk exposure first; obtain fresh operational evidence. Failure remains recorded. No broker orders, purchases, credential exports or files in Downloads.

## Safe acquisition

Public fixed HTTPS URLs only, certificate validation and TLS1.3, bounded responses and timeouts, SHA256 provenance, no executable deserialization or embedded credentials. Failed downloads are recorded; no authentication or denial bypass. Keep all source and derived files in the project.
