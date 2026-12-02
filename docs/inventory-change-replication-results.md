# Published inventory-change signal fails the fixed screen

The single preselected **Ivc** inventory-change strategy is not a profitable-edge candidate under the fixed test. Its recent gross return is negative before costs, and every declared cost scenario loses money in that period. Do not reverse the signal or substitute another inventory measure after seeing this result.

This is a distinct published stock-return mechanism, not another fit of the consumed six-supplier revenue model. [Thomas and Zhang's original study](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=295247) discusses inventory changes, demand shifts and future profitability. The test uses the **Global-q researchers' later reconstruction**, not original-paper holdings or our own stock-level replication. The July2026 technical document defines Ivc as annual inventory change divided by average total assets, with annual June formation and subsequent July–June decile returns. It is not percentage inventory growth Ivg, and no Ivg return was inspected.

## Results under fixed accounting assumptions

The account allocates half its equity long the low-inventory-change decile and half short the high decile. Gross exposure is one; gross performance is half the low-minus-high spread. Portfolio-level sleeves rebalance monthly. All cost scenarios and the zero cash-interest assumption were fixed before reading this signal's returns; actual stock turnover and borrow costs remain unknown.

| Annual compound return | Jul2003–2014 | 2015–2025 | Jul2003–2025 |
| --- | ---: | ---: | ---: |
| Gross half-spread, before modeled costs | 2.19% | **−2.22%** | 0.01% |
| Optimistic cost scenario | 1.68% | −2.70% | −0.49% |
| Primary cost scenario | −0.36% | **−4.65%** | **−2.49%** |
| Stress cost scenario | −11.70% | −15.52% | −13.59% |
| Treasury-bill benchmark | 1.37% | **1.91%** | **1.63%** |
| Source market total return | 9.53% | 13.23% | 11.33% |

The primary scenario uses a 25% monthly gross-replacement proxy, 25bp cost per traded side and 2% annual borrow on short value. These are conditional assumptions, not measured net implementation returns. Annual constituent formation differs from monthly sleeve rebalancing; the assumed replacement rate must not be passed off as observed holdings turnover. However, the negative recent gross result means the recent failure is not produced solely by these assumed costs.

The recent primary account loses 40.80% cumulatively over 132 months and has a 41.65% month-end drawdown. Its annualized arithmetic excess over bills is −6.35 percentage points, with a 12-month moving-block bootstrap interval of −9.23 to −2.46 points. The source q-five-factor intercept is −6.27 points annually, interval −9.33 to −2.92 points. These are conditional diagnostic estimates, not project-wide multiple-testing-adjusted inference, daily drawdown or live short-account results. Both recent and full-period numerical candidate requirements fail, including the directly reproduced CAGR-below-bills condition.

## Data and independent checks

The [protocol](protocol-inventory-change-replication.md) selected exactly one signal and direction before the new data were opened, and fixed all dates, costs and decision rules before payoff evaluation. The official [Global-q index](https://global-q.org/testingportfolios.html) supplied the investment archive; only `portf_ivc_monthly_2025.csv` was extracted. No other signal's numerical returns were inspected or scored. Sources, download limits, archive/member hashes, the exact header and the pre-evaluation freeze are preserved.

All 270 required months have both selected value-weighted deciles and the same-release factor data. Long-leg portfolios contain 180–500 stocks; short-leg portfolios 204–400. Those broad published portfolios do not supply individual borrow availability, capacity or timestamped original holdings. The observed direction is long rank1 and short rank10, consistently with the fixed inventory-change hypothesis. No post-result sign flip is used.

An independent script imports no evaluation implementation. It verifies source columns and percent-to-decimal scaling, replays each month's cash, long and short marks, pays borrow, and independently solves after-cost budgets by bisection. It reproduces all 810 scenario-month returns, all nine period/scenario compound-return and excess-return summaries, and factor intercepts through separate normal-equation regressions. This audit validates the conditional accounting and the failed screen; it does not independently reconstruct the Global-q stock holdings, establish original data vintages or certify executable profits. Confidence-interval generation uses the frozen previously tested common evaluator; the independent cash audit does not separately regenerate those bootstrap intervals.

The earlier positive gross period does not rescue the recent loss. No reliable inventory-change trading edge is established. Keep the source, numerical failure and cost uncertainty in the research record. The broader project goal remains unmet.

Artifacts: `data/acquired/inventory_change_replication_20261128/` contains source plans, the official download index, the bounded archive, the single selected CSV and the evaluation freeze. `output/inventory_change_replication_fixed/` contains scores, monthly scenario returns and the independent cash/metric audit. The earlier revision and revenue experiments remain unchanged. All new files stay in the project directory.
