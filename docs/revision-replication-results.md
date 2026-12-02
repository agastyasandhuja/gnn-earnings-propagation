# Analyst revision screen: no established trading edge

November 19, 2026. The frozen Re1 test did not pass its reliability criterion. It does not establish profitable trading, and we did not switch signals after seeing the result.

The test uses the [Global-q authors' published portfolios](https://global-q.org/testingportfolios.html), July 2026 release, rather than independently reconstructed analyst holdings. It buys the highest revision decile and shorts the lowest, allocating half of equity to each side. Only Re1 was inspected. The fixed [protocol](protocol-revision-replication.md) specifies periods, financing, cost scenarios and inference before numeric returns were inspected.

| Annual compound return | 1997–2014 | 2015–2025 | 1997–2025 |
|---|---:|---:|---:|
| Gross half-spread | 2.87% | 6.65% | 4.28% |
| Primary assumed-cost model | 0.30% | 4.01% | 1.69% |
| Treasury bills | 2.32% | 1.91% | 2.16% |

The primary model assumes 25% monthly replacement, 25 basis points per traded side and 2% annual short borrow, with no interest credited on cash or short proceeds. These are assumptions, not measured implementation costs. Recent modeled returns exceed bills, but the annualized arithmetic excess-return confidence interval is **−3.94 to +9.80 percentage points**. The full post-publication interval also crosses zero. Even the recent gross result has an interval crossing zero. The fixed screen therefore fails; the shorter positive period is insufficient evidence.

The recent primary model has a 15.37% month-end maximum drawdown. This does not measure intramonth losses or establish that a real margin account survives. The extreme portfolios contain hundreds of stocks. Actual turnover, borrow availability, collateral, source availability timestamps and executable fills remain unverified. The authors' revised historical reconstruction is not a sealed holdout. Costs materially affect results: recent optimistic CAGR is 6.13%, while the stress case is −7.80%.

Outputs: `output/revision_replication_fixed/results.json`, `monthly_scenarios.csv`, and `input_hashes.json`. Independent cash/long/short accounting and factor-regression reconstruction passes for 348 months, three scenarios and nine period panels in `independent_audit.json`. The separate audit imports no evaluation implementation. All 79 project tests passed at this review.

The next distinct lead comes from the team's volatility notes: recent stock volatility reportedly improves forecasts beyond options-implied volatility. That reported forecasting gain has not yet been reproduced here, and it is not option-trading P&L. A public historical option-chain source has been located; its provenance, coverage and contract details require validation before a fixed bid/ask-based experiment can be evaluated.
