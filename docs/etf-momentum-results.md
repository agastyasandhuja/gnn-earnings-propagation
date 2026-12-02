# Fixed ETF momentum tests

Neither of the two prespecified tests established a trading edge under its full success criterion. Sector momentum was a **promising but inconclusive** candidate in the 2020–November 2026 terminal period: its return and risk-adjusted point estimates beat the fixed risk-matched benchmarks, but its paired block interval included zero and it underperformed during 2016–19 validation. The five-asset moving-average rule did not beat the same-universe risk-matched benchmark on both CAGR and excess-over-BIL Sharpe.

Both rules, their universes, windows and costs were specified before the candidate ETF performance was inspected in the [frozen protocol](protocol-etf-momentum.md). Some market history, including SPY, was already known from previous work; this is not a sealed blind experiment. The assets are real ETF histories, not backfilled index constituents. A 2008–15 development period set only the fixed cash-blend ratios; 2016–19 was validation and 2020–November 19, 2026 was terminal evaluation. November 2026 is a partial month.

## Fixed rules and terminal comparison

The **five-asset trend** rule allocates five 20% slots among SPY, EFA, IEF, VNQ and DBC. A slot holds its asset only when the current month-end adjusted close is above the average of its last ten month-end closes; otherwise that slot holds BIL. The **sector momentum** rule ranks the original nine sector ETFs by `P(t−1)/P(t−12)−1`, skipping the latest month, and holds the top three equally. Signals use month-end closing data and execute at the *next* trading session's close; the preceding holdings earn that next session's return. Both are long-only, unlevered, self-financing approximations. BIL is a real short-Treasury ETF, not a zero-return cash assumption.

The following uses **10 basis points per side on traded notional**, including ETF and BIL rebalances; figures are annualized CAGR and daily excess-over-BIL Sharpe, with peak-to-trough maximum drawdown for the indicated evaluation period.

| 2020–Nov 19, 2026 | CAGR | Excess/BIL Sharpe | Maximum drawdown |
|---|---:|---:|---:|
| Five-asset trend | 5.83% | 0.439 | −9.47% |
| Risk-matched equal-weight five-asset benchmark | 5.72% | 0.459 | −13.76% |
| Risk-matched SPY benchmark | 7.66% | 0.613 | −14.57% |
| Unscaled SPY benchmark | 13.88% | 0.614 | −33.72% |
| Sector momentum | 15.99% | 0.705 | −30.26% |
| Risk-matched equal-weight nine-sector benchmark | 12.57% | 0.584 | −36.22% |
| Unscaled equal-weight nine-sector benchmark | 12.70% | 0.584 | −36.72% |
| Risk-matched SPY benchmark | 13.40% | 0.614 | −32.19% |
| BIL | 2.77% | Undefined against itself | −0.21% |

Risk-matched portfolios blend the stated risky benchmark with BIL using a volatility ratio estimated **only on 2008–15 data** and clipped to prevent leverage. They are a transparent approximation; the realized holdout volatility need not match exactly. The sector strategy's risk-matched benchmark difference was +3.05 percentage points annualized in paired monthly arithmetic return, with a one-sided 97.5% twelve-month moving-block bootstrap lower bound of **−1.93 points**. The interval therefore does not establish positive incremental performance under the two-family criterion. Monthly returns can be serially correlated; the 12-month bootstrap blocks overlap, and the partial final month is included consistently for both portfolios. This inference is historical, not a guarantee.

In 2016–19 validation, sector momentum had 8.66% CAGR and 0.599 excess/BIL Sharpe versus 12.91% and 0.994 for the risk-matched equal-sector benchmark. Five-asset trend had 4.04% and 0.504 versus 4.76% and 0.861 for its matched benchmark. Validation was not used to retune or select a new rule.

## Cost robustness and caveats

| Terminal CAGR | 5 bps | 10 bps | 25 bps |
|---|---:|---:|---:|
| Five-asset trend | 6.04% | 5.83% | 5.20% |
| Its risk-matched same-universe benchmark | 5.74% | 5.72% | 5.68% |
| Sector momentum | 16.27% | 15.99% | 15.17% |
| Its risk-matched same-universe benchmark | 12.59% | 12.57% | 12.51% |

The sector rule traded gross notional of about 4.73 times portfolio NAV per year at 10 bps; trend traded about 3.96 times. This is gross purchases **plus** sales, not one-sided turnover. Costs are charged at every actual rebalance, including initial entry and BIL trades; ETF expenses are embedded in the adjusted prices and are not charged again. No final liquidation, tax, market impact, securities-lending revenue or guaranteed closing-auction fill is assumed. Yahoo adjusted close is a distribution- and split-adjusted proxy; its values can be revised. A rule derived from published stock-level industry momentum is not an exact replication when implemented with nine ETFs.

The recorded development freeze was revised **before opening held-out return summaries** only to enforce source hashes, distinguish risky from BIL exposure, label gross turnover correctly and disclose the partial final month. Both freezes produced identical risk-matching weights; [the chronology](../output/etf_momentum_development_freeze_v2/chronology.json) preserves this. An output field reporting BIL's excess Sharpe against itself was affected by floating-point division near zero and should be treated as undefined, as recorded in [the erratum](../output/etf_momentum_fixed_test/bil_sharpe_erratum.json). It does not affect positions or other portfolio metrics.

[Full results, yearly splits, 5/10/25-bps cases and paired blocks](../output/etf_momentum_fixed_test/results.json), [daily portfolio series](../output/etf_momentum_fixed_test/daily_10bps.csv), [data and source hashes](../output/etf_momentum_fixed_test/input_hashes.json), and [development weights](../output/etf_momentum_development_freeze_v2/freeze.json) are retained. The earlier [earnings-price tests](earnings-trading-results.md) remain separate and failed their own success criteria. A prospective paper allocation using the unchanged sector rule would test whether the terminal-period indication persists; it would not convert this historical result into established alpha or authorize live orders.

An [independent reconstruction audit](../output/etf_momentum_fixed_test/independent_audit.json) checked daily portfolio and cost arithmetic, risk-matching weights, paired bootstrap calculations and source hashes.
