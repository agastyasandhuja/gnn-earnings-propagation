# Published analyst-revision signal: bounded feasibility screen

Recorded November 19, 2026 New York time, before opening numeric portfolio returns. The previous network, earnings and ETF tests remain reported. This screen examines **one** published signal, Re1, rather than searching the authors' anomaly library for a winner. It is a feasibility step toward the active profitable-trading-edge goal, not a substitute for an executable strategy or evidence that the goal is achieved.

## Signal and fixed data selection

[Chan, Jegadeesh and Lakonishok's Momentum Strategies](https://www.nber.org/papers/w5375) studies earnings information and delayed forecast adjustment. Use the authors' public implementation documented by [Hou, Xue and Zhang's Global-q testing portfolios](https://global-q.org/testingportfolios.html), July 2026 technical document: **Re1**, analyst earnings forecast revisions with a one-month holding period. Its signal is the six-month average of changes in consensus current-fiscal-year EPS forecasts scaled by the corresponding prior share price, with split/currency and minimum-observation requirements specified by that implementation. This is the authors' published portfolio reconstruction, not our own independently reproduced IBES/CRSP holdings.

Retrieve only `re_1` from the one-way monthly momentum bundle `mom_monthly_2025.zip`. Do not inspect Re6, revenue surprises, price momentum or other strategies in the bundle. Use ranks 10 and 1 as high- and low-revision portfolios. Obtain R_F and market/q-factor benchmarks from the matching official `q5_factors_monthly_2025.csv`. Document actual column names and endpoints; returns are in percent and must be converted once. Reject missing portfolio months or zero constituent counts in a claimed evaluation window. Do not replace the chosen signal or dates after seeing results.

1976–1996, where present, is discovery/context only. Report **1997–2014** as early post-publication validation and **2015–2025** as the fixed recent evaluation, plus all 1997–2025. Report every calendar year. These are newly inspected author-constructed portfolios, not a sealed historical market experiment; prior literature and market regimes are already known, and the source was published before this work. Source backfills, portfolio reconstruction and revisions remain limitations.

## Capital, financing and cost scenarios

Model one dollar of equity with 0.50 long high revisions and 0.50 short low revisions at each monthly formation. The gross security exposure is one, so the pre-cost return contribution is **half** the high-minus-low spread. No leverage, double-sized spread or automatic interest on short-sale proceeds is credited. Start with a self-financing initial entry at the chosen proportional fee. No final forced liquidation is assumed.

The files do not establish actual traded turnover, borrow availability, collateral terms or fills. Show these **conditional scenarios**, never call them measured net implementation returns:

| Scenario | Monthly replacement fraction | Cost per traded side | Annual borrow rate on short market value | Cash-interest credit |
|---|---:|---:|---:|---:|
| Optimistic | 10% | 10 bps | 0.5% | 0 |
| Primary | 25% | 25 bps | 2% | 0 |
| Stress | 100% | 50 bps | 5% | 0 |

The replacement fraction applies to both old gross security value sold/covered and new gross value opened; it is a declared proxy for underlying monthly turnover, not a count inferred from constituent totals. Compute old gross value after the month's stock returns. Charge borrow using the average of opening and closing short notional; the unknown intramonth path makes that an approximation. Solve costs against the after-cost new equity target, so costs cannot be paid by hidden borrowing. In units of previous equity, with high/low returns H,L, fee c, replacement u, and annual borrow b, the next equity factor is:

`[1 + 0.5*(H-L) - b*0.25*(2+L)/12 - c*u*(1+0.5*(H+L))] / (1+c*u)`.

Record any nonpositive equity/ruin explicitly. Monthly returns cannot prove absence of intramonth margin calls or actual short availability. Report monthly drawdown as such, not daily or executable maximum drawdown. A shorted stock may be hard to borrow; a two-percent assumption is not proof that shares could have been borrowed. Treasury-bill investing is the opportunity-cost benchmark, rather than treating any positive nominal spread as alpha. Do not choose the optimistic scenario as an alternative chance to pass.

## Fixed screen and interpretation

Report gross half-spread, each scenario's cumulative capital/CAGR, monthly volatility, monthly drawdown, and excess-over-R_F Sharpe. Compare net modeled monthly returns with R_F, using paired 12-month moving-block bootstrap, seed 17, 5,000 draws. A promising screen requires primary modeled excess mean to have a one-sided 97.5% lower bound above zero in both all-post-publication and recent samples, plus positive recent CAGR above the Treasury-bill comparator. Also report a fixed q-five-factor regression of modeled excess returns, with intercept and paired-block uncertainty; a cash premium is not automatically factor-adjusted alpha. Factor attribution is a diagnostic, not another rule-selection opportunity.

Even a positive screen does not complete the trading goal: individual holdings, actual turnover, borrow/collateral terms, timestamped signal availability, implementation costs, and a genuinely new operational confirmation remain required. A failure cannot authorize changing to Re6, another decile, another time window, a cheaper cost assumption or another anomaly in this bundle. If costs remain unidentified, report that missing information rather than equating gross academic returns or an assumed-cost scenario with verified profits.
