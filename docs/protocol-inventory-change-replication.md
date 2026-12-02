# One published inventory-change signal: fixed feasibility screen

Recorded before opening the selected inventory portfolio returns or computing results. The active goal remains a profitable trading edge. Prior earnings, network, revision and revenue failures remain in the record. This test considers exactly one independently motivated inventory signal; it is not a scan of the anomaly library or a retuning of the consumed 42-report Walmart panel.

## Signal and source

[Thomas and Zhang's Inventory Changes and Future Returns](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=295247), published in 2002, studies inventory changes and subsequent returns and discusses demand shifts and profitability reversals. Use **Ivc only** from the authors' Global-q July2026 testing-portfolio reconstruction. Section2.3.13 of the cached technical document defines annual inventory change divided by average total assets, excludes firms with no inventory in the two relevant years, sorts at June-end and holds the resulting deciles from July through the following June. This is distinct from inventory percentage growth Ivg; do not inspect Ivg returns or substitute another signal.

The official [download index](https://global-q.org/testingportfolios.html) identifies `inv_monthly_2025.zip`. Download that investment bundle and extract only the exact Ivc monthly CSV after inspecting names and column headers. Inspect no other signal's numeric returns. Use **long decile1, short decile10**, following the documented negative inventory-change relation. Use value-weighted returns and require positive constituent counts for every selected month/rank. Retain all names/counts and source hashes. Reuse the previously captured same-release `q5_factors_monthly_2025.csv`; verify its frozen source hash. Convert percent returns to decimal exactly once.

Fix the first observation to **July2003**, allowing time after the 2002 publication and a complete subsequent annual formation. Report July2003–December2014 as earlier post-publication context, January2015–December2025 as recent evaluation, and July2003–December2025 as all-post-publication evaluation. Report every calendar year, identifying the initial partial year. Reject missing months or invalid returns; do not change periods or ranks after inspection. The reconstruction is revised academic history, not immutable original holdings or a sealed holdout.

## Fixed capital and cost assumptions

Use the unchanged independently audited capital/cost functions from the earlier revision screen: one dollar equity, 0.50 long low-inventory-change stocks and0.50 short high-inventory-change stocks, rebalanced monthly at the two-sleeve level. Gross security exposure is one; the gross return contribution is **half** the low-minus-high return spread. Credit no interest to cash or short proceeds. Charge the initial full-gross entry fee at the start of the full series. Recent-period statistics describe the continuing strategy, not a newly charged 2015 entry.

Reuse all three declared scenarios unchanged, including the primary assumptions, rather than lowering costs after earlier failures:

| Scenario | Monthly gross replacement proxy | Cost per traded side | Annual short borrow |
| --- | ---: | ---: | ---: |
| Optimistic | 10% | 10bp | 0.5% |
| Primary | 25% | 25bp | 2% |
| Stress | 100% | 50bp | 5% |

The inventory signal's constituent formation is annual, whereas this account resets the two sleeves monthly. None of these replacement fractions is measured underlying-stock turnover; they are conditional cost scenarios, not implementation estimates or a proof that a failed scenario rules out every feasible implementation. Preserve annual reconstitution, dividends, changing counts, borrow availability and collateral as unresolved implementation questions. Do not choose a cheaper scenario as a second opportunity to pass.

With long return L, short return S, replacement u, side cost c and annual borrow b, use the existing funded-equity equation:

`[1 + 0.5*(L-S) - b*0.25*(2+S)/12 - c*u*(1+0.5*(L+S))] / (1+c*u)`.

Borrow uses average opening/closing short notional. Costs are solved against after-cost new equity; no unrecorded funding is permitted. Retain nonpositive-equity failures. Published monthly returns cannot establish executable stock fills, capacity, daily margin survival or realized borrow costs. Report month-end drawdown as month-end drawdown.

## Evaluation and decision

Report gross half-spread, all three modeled-cost accounts, Treasury bills and the source's market total return. Report capital/CAGR, annualized monthly volatility, excess-over-bills Sharpe and monthly drawdown. Estimate arithmetic excess-return and q-five-factor intercept uncertainty with the unchanged 5,000 paired12-month moving-block draws, seed17. A cash premium alone is not unexplained alpha.

A numerical research candidate requires primary modeled CAGR above bills and one-sided97.5% lower bounds above zero for **both excess mean and q5 intercept in both all-post-publication and recent panels**. Report earlier context without using it to rescue a recent failure. These local diagnostics do not adjust all project-wide hypothesis searching. Independent cash/cost/metric/regression replay is required before interpretation.

Even a passing candidate cannot complete the trading goal. Stock-level holdings, actual traded turnover, borrow/collateral quotes, point-in-time availability and fresh operational validation are still necessary. A failure is preserved without replacing Ivc with another decile, sign, cost setting, date range, industry, Ivg or another signal in the bundle. This is a conditional published-portfolio feasibility screen, not an executable investment recommendation.

Use bounded HTTPS downloads, verified hashes and safe single-member ZIP reads with size/path checks. Keep sources and outputs in the project. Do not export credentials or place orders.
